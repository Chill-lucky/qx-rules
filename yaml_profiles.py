"""Render complete native YAML profiles, entirely in memory and without fetching nodes."""
import hashlib
import json
import re
from urllib.parse import urlsplit


_TEST = "https://www.gstatic.com/generate_204"
_US = r"(?i)🇺🇸|美国|美國|美西|美东|美東|洛杉矶|洛杉磯|圣何塞|西雅图|纽约|United States|Los Angeles|Seattle|San Jose|New York|(?:^|[^a-z])usa?(?:$|[^a-z])"
_AUTO, _GLOBAL, _USA, _MANUAL = "自动选择", "全球加速", "美国节点", "手动选择"
_BUILTINS = {"DIRECT", "REJECT"}
_DNS = ["https://dns.alidns.com/dns-query", "https://doh.pub/dns-query"]


def _dump(value):
    # JSON flow-style values are valid YAML. This also quotes credential strings
    # like "001", regexes, and URLs containing '#' without manual interpolation.
    try:
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        raise ValueError("节点包含无法导出的字段") from None
    return raw.replace("\x85", "\\u0085").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _section(key, values):
    """Top-level YAML sequence, one flow mapping per item."""
    return key + ":\n" + "\n".join("  - " + _dump(v) for v in values)


def _validate_source(client, nodes, subscription, policies):
    if subscription is not None:
        if nodes is not None or not isinstance(subscription, str):
            raise ValueError("请在订阅地址和静态节点中选择一种")
        try:
            address = urlsplit(subscription)
            valid = (address.scheme == "https" and address.hostname and address.port != 0
                     and not re.search(r"[\s\\\x00-\x1f\x7f]", subscription))
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("请填写有效的 HTTPS 节点订阅地址")
        return []
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("请提供节点订阅或至少一个可用的原生节点")
    names = []
    taken = {*policies, _AUTO, _GLOBAL, _USA, _MANUAL, *_BUILTINS,
             "GLOBAL", "PASS", "REJECT-DROP", "COMPATIBLE"}
    for i, node in enumerate(nodes, 1):
        if not isinstance(node, dict):
            raise ValueError(f"第 {i} 个节点需要使用客户端原生的 YAML 对象")
        if client == "egern":
            if len(node) != 1 or not isinstance(next(iter(node.values())), dict):
                raise ValueError(f"第 {i} 个节点需要使用 Egern 的协议名和嵌套参数")
            protocol, fields = next(iter(node.items()))
        else:
            protocol, fields = node.get("type"), node
        name, server, port = (fields.get(k) for k in ("name", "server", "port"))
        if not isinstance(name, str) or not name.strip() or not name.isprintable():
            raise ValueError(f"第 {i} 个节点缺少有效名称")
        if name in taken or name != name.strip():
            raise ValueError(f"第 {i} 个节点的名称重复、与策略组冲突或带有首尾空白")
        if (not isinstance(protocol, str) or not protocol.strip()
                or not isinstance(server, str) or not server.strip()
                or not str(port).isascii() or not str(port).isdigit()
                or len(str(port)) > 5 or not 1 <= int(port) <= 65535):
            raise ValueError(f"请检查第 {i} 个节点的协议、服务器地址和端口")
        required = {
            "trojan": ("password",), "ss": ("password", "cipher"),
            "shadowsocks": ("password", "method"), "anytls": ("password",),
            "vmess": ("user_id" if client == "egern" else "uuid",),
            "vless": ("user_id" if client == "egern" else "uuid",),
        }
        if any(not fields.get(k) for k in required.get(protocol.lower(), ())):
            raise ValueError(f"第 {i} 个节点缺少协议所需的认证参数")
        taken.add(name)
        names.append(name)
    return names


def _choices(policies):
    for policy in policies:
        if policy in (_AUTO, _USA, _GLOBAL, _MANUAL):
            continue
        first = [_USA, _GLOBAL] if policy == "AI 专用" else [_GLOBAL, _USA]
        yield policy, [*first, _AUTO]


def _clash(client, policies, names, subscription):
    stash = client == "stash"
    parts = ["mode: rule", "log-level: warning", "ipv6: true", "allow-lan: false"]
    dns = {"default-nameserver": ["223.5.5.5", "119.29.29.29"], "nameserver": _DNS,
           "nameserver-policy": {"+.lan": ["system"], "+.local": ["system"]}}
    if not stash:
        parts += ["mixed-port: 7890", "bind-address: 127.0.0.1"]
        dns.update({"enable": True, "ipv6": True, "enhanced-mode": "fake-ip",
                    "fake-ip-filter": ["+.local", "+.lan", "+.home.arpa", "+.plex.direct"]})
    parts += ["dns:"] + [f"  {key}: {_dump(value)}" for key, value in dns.items()]
    if subscription:
        # Keep unrelated subscription caches separate without putting the URL in paths.
        key = "nodes-" + hashlib.sha256(subscription.encode()).hexdigest()[:12]
        provider = {"url": subscription, "interval": 86400, "path": f"./providers/{key}.yaml"}
        if stash:
            provider["benchmark-url"] = _TEST
        else:
            provider.update({"type": "http", "health-check": {
                "enable": True, "url": _TEST, "interval": 600, "lazy": True,
            }})
        parts.extend(["", "proxy-providers:", f"  {key}:"])
        parts.extend(f"    {k}: {_dump(v)}" for k, v in provider.items())
        source = {"use": [key]}
        # Multiple filters separated by a backtick try US-labelled nodes first
        # and retain all other nodes. A US-only filter can leave an empty group.
        american = {**source, "filter": _US + "\x60.*"}
    else:
        source = {"proxies": names}
        american = {"proxies": sorted(names, key=lambda n: not re.search(_US, n))}
    test = {"interval": 600, "lazy": True}
    if not stash:
        test["url"] = _TEST
    groups = [
        {"name": _AUTO, "type": "url-test", "tolerance": 80, **test, **source},
        {"name": _USA, "type": "fallback", **test, **american},
        {"name": _MANUAL, "type": "select", **source},
    ]
    for policy, first in [(_GLOBAL, [_AUTO, _USA]), *_choices(policies)]:
        groups.append({"name": policy, "type": "select", **source, "proxies": first + names})
    return parts, _section("proxy-groups", groups)


def _egern(policies, names, subscription):
    parts = ["ipv6: true", "allow_external_connections: false",
             "http_port: 3080", "socks_port: 3090", "dns:",
             "  bootstrap: [system]", "  upstreams:", "    secure: " + _dump(_DNS),
             "  forward:", '    - domain_suffix: {match: "local", value: bootstrap}',
             '    - domain_suffix: {match: "lan", value: bootstrap}',
             '    - wildcard: {match: "*", value: secure}']
    # Define the remote source just once. The two automatic groups flatten
    # its members so their algorithms operate on individual nodes.
    source = ({"urls": [subscription], "update_interval": 86400}
              if subscription else {"policies": names})
    groups = [
        {"select": {"name": _MANUAL, **source}},
        {"auto_test": {"name": _AUTO, "policies": [_MANUAL], "flatten": True,
                       "interval": 600, "tolerance": 80}},
        {"smart": {"name": _USA, "policies": [_MANUAL], "flatten": True,
                   "priorities": {_US: 0}}},
    ]
    for policy, first in [(_GLOBAL, [_AUTO, _USA]), *_choices(policies)]:
        groups.append({"select": {"name": policy, "policies": first + (names or [_MANUAL])}})
    return parts, _section("policy_groups", groups)


def render_yaml(client, config, snippet, *, nodes=None, subscription=None):
    """Combine the project's trusted routing snippet and one private native input."""
    if client not in ("clash", "stash", "egern"):
        raise ValueError("请选择 Clash / Mihomo、Stash 或 Egern")
    final = config.get("final_policy") or _GLOBAL
    requested = [g["policy"] for g in config["groups"] if g["enabled"]] + [final]
    policies = list(dict.fromkeys(p for p in requested if p not in _BUILTINS))
    if client != "egern" and set(policies).intersection({"GLOBAL", "REJECT-DROP", "PASS", "COMPATIBLE"}):
        raise ValueError("策略组名称与客户端保留名称冲突")
    names = _validate_source(client, nodes, subscription, policies)
    if client == "egern":
        parts, groups = _egern(policies, names, subscription)
        fallback = "  - default:\n      policy: " + _dump(final)
    else:
        parts, groups = _clash(client, policies, names, subscription)
        fallback = "  - " + _dump("MATCH," + final)
    if nodes:
        parts += ["", _section("proxies", nodes)]
    rules = snippet.strip() or "rules:"
    if not snippet.strip() or not config.get("final_policy"):
        rules += "\n" + fallback
    return "\n".join([*parts, "", groups, "", rules, ""])
