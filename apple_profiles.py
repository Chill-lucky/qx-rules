"""Standalone Apple profiles. Input comes only from explicit export arguments."""
import re
from urllib.parse import urlsplit

_URL = "https://www.gstatic.com/generate_204"
_US = r"(?i)(美国|美國|美西|美东|洛杉矶|西雅图|纽约|旧金山|🇺🇸|United States|Los Angeles|(?:^|[^a-z])usa?(?:$|[^a-z]))"
_BUILTINS = {"DIRECT", "REJECT", "REJECT-DROP"}
_PROTOCOLS = {
    "qx": {"http", "socks5", "shadowsocks", "vmess", "vless", "trojan", "anytls",
           "hysteria2", "mieru"},
    "surge": {"http", "https", "socks5", "socks5-tls", "ss", "vmess", "trojan",
              "snell", "hysteria2", "tuic", "tuic-v5", "anytls"},
    "shadowrocket": {"http", "https", "socks5", "socks5-tls", "ss", "vmess", "vless",
                     "trojan", "hysteria", "hysteria2", "tuic", "juicity", "snell", "wireguard"},
}


def _valid_name(name):
    return (isinstance(name, str) and bool(name) and name == name.strip()
            and name.isprintable() and not name.startswith(("[", "#", ";", "//"))
            and not any(c in name for c in ',="'))


def _subscription(url):
    error = "请提供单条目标客户端兼容的 HTTPS 节点订阅，空格、逗号等特殊字符请先进行 URL 编码"
    if (not isinstance(url, str) or not url.isprintable()
            or any(x.isspace() or x in ',\\"' for x in url)):
        raise ValueError(error)
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username is not None or parts.port == 0:
            raise ValueError
    except ValueError:
        raise ValueError(error) from None
    return url


def _nodes(client, nodes, reserved):
    if isinstance(nodes, str):
        nodes = nodes.splitlines()
    if not isinstance(nodes, (list, tuple)):
        raise ValueError("请按行提供该客户端的原生节点")
    local = {}
    for index, line in enumerate(nodes, 1):
        bad = f"第 {index} 行无法识别，请检查原生协议、节点名称、服务器、端口和参数"
        if not isinstance(line, str) or "\n" in line or "\r" in line:
            raise ValueError(bad)
        line = line.lstrip("\ufeff").strip()
        header = "[server_local]" if client == "qx" else "[proxy]"
        if not line or line.lower() == header or line.startswith(("#", ";", "//")):
            continue
        left, sep, spec = line.partition("=")
        if not sep or not line.isprintable() or line.startswith("["):
            raise ValueError(bad)
        fields = [part.strip() for part in spec.split(",")]
        if client == "qx":
            proto = left.strip().lower()
            host, _, port = fields[0].rpartition(":")
            tags = [v.split("=", 1)[1].strip() for v in fields[1:] if re.match(r"tag\s*=", v, re.I)]
            name = tags[0] if len(tags) == 1 else ""
            args = fields[1:]
        else:
            if len(fields) < 3:
                raise ValueError(bad)
            name = left.strip()
            proto, host, port = fields[0].lower(), fields[1], fields[2]
            args = fields[3:]
        if (not _valid_name(name) or proto not in _PROTOCOLS[client] or not host
                or re.search(r'[\s,/"=]', host) or not re.fullmatch("[0-9]{1,5}", port)
                or not 1 <= int(port) <= 65535):
            raise ValueError(bad)
        if proto not in {"http", "https", "socks5", "socks5-tls"} and not any(
                arg and not re.match(r"tag\s*=", arg, re.I) for arg in args):
            raise ValueError(bad)
        if name.casefold() in reserved:
            raise ValueError(f"第 {index} 行节点与已有节点或策略重名，请修改名称")
        reserved.add(name.casefold())
        local[name] = line
    if not local:
        raise ValueError("未找到可用的原生节点行")
    return local


def _routing(client, config, snippet):
    enabled = [g["policy"] for g in config["groups"] if g["enabled"]]
    final = config.get("final_policy") or "全球加速"
    if not all(_valid_name(p) for p in enabled + [final]):
        raise ValueError("策略名称无效")
    qx = client == "qx"
    header = "[filter_remote]" if qx else "[Rule]"
    lines = [s.strip() for s in snippet.splitlines() if s.strip()]
    invalid = "分流片段与启用的分类不一致，请重新生成"
    if not enabled or not lines or lines[0] != header:
        raise ValueError(invalid)
    entries = lines[1:len(enabled)+1]
    if len(entries) != len(enabled):
        raise ValueError(invalid)
    for row, policy in zip(entries, enabled):
        if qx:
            if not row.startswith("https://") or ", tag=" not in row:
                raise ValueError(invalid)
        elif not row.startswith("RULE-SET,https://") or row.split(",")[2:3] != [policy]:
            raise ValueError(invalid)
    end = ["[filter_local]", "final,"+final] if qx else ["FINAL,"+final]
    if lines[1+len(enabled):] not in ([], end):
        raise ValueError(invalid)
    custom = list(dict.fromkeys(p for p in enabled+[final] if p.upper() not in _BUILTINS))
    if len(set(p.casefold() for p in custom)) != len(custom):
        raise ValueError("策略名称仅有大小写差异，请修改")
    return custom, [header, *entries, *([""] if qx else []), *end]


def _groups(client, custom, names, url):
    qx = client == "qx"
    surge = client == "surge"
    out = []

    def group(name, kind, *members):
        lhs = f"{kind} = {name}" if qx else f"{name} = {kind}"
        out.append(", ".join([lhs, *members]))

    def select(name, *members):
        group(name, "static" if qx else "select", *dict.fromkeys(members))

    if names:
        select("全部节点", *names)
        if qx:
            group("自动选择", "url-latency-benchmark", *names,
                  "check-interval=600", "alive-checking=false", "tolerance=50")
        else:
            group("自动选择", "url-test", *names, "interval=600", "tolerance=50")
        us = [n for n in names if re.search(_US, n)]
        if not us:
            out.append("# 未识别出美国节点，默认使用自动选择，可在全部节点中手动切换。")
        select("美国节点", *us, "自动选择", "全部节点")
    else:
        # Subscriptions are resolved by the client. Never assume a region exists.
        if qx:
            source = "resource-tag-regex=^节点订阅$"
            select("全部节点", source)
            group("自动选择", "available", source)
            group("美国候选", "available", source, "server-tag-regex="+_US)
        elif surge:
            select("全部节点", "policy-path="+url, "update-interval=86400")
            source = "include-other-group=全部节点"
            group("自动选择", "url-test", source, "interval=600", "tolerance=50")
            group("美国候选", "url-test", source, "policy-regex-filter="+_US, "interval=600")
        else:
            out.append("# 使用 Shadowrocket 首页已导入的节点。")
            select("全部节点", "PROXY", "policy-regex-filter=.*")
            group("自动选择", "url-test", "policy-regex-filter=.*", "url="+_URL, "interval=600")
            group("美国候选", "url-test", "policy-regex-filter="+_US, "url="+_URL, "interval=600")
        if surge:
            group("美国节点", "fallback", "美国候选", "自动选择", "interval=600")
        else:
            out.append("# 若美国候选为空，请在美国节点组改选自动选择或全部节点。")
            select("美国节点", "美国候选", "自动选择", "全部节点")
    select("全球加速", "自动选择", "全部节点", "美国节点")
    for name in custom:
        if name in ("自动选择", "全部节点", "美国节点", "全球加速"):
            continue
        if name == "美国候选":
            raise ValueError("请将自定义策略「美国候选」改名以避免与自动分组冲突")
        first = ["美国节点", "全球加速"] if name == "AI 专用" else ["全球加速", "美国节点"]
        select(name, *first, "自动选择", "全部节点")
    return out


def render_apple(client, config, snippet, *, nodes=None, subscription=None):
    """Render entirely in memory. Shadowrocket can also use its existing home-screen pool."""
    if client not in _PROTOCOLS:
        raise ValueError("不支持的配置格式")
    if subscription and client == "shadowrocket":
        raise ValueError("请先在 Shadowrocket 首页导入订阅，或改用原生节点")
    if nodes and subscription:
        raise ValueError("请选择一种节点来源")
    if not nodes and not subscription and client != "shadowrocket":
        raise ValueError("请填写客户端兼容的订阅地址或原生节点")
    custom, rules = _routing(client, config, snippet)
    reserved = {n.casefold() for n in [*custom, *_BUILTINS, "PROXY", "自动选择", "全部节点",
                                        "美国节点", "美国候选", "节点订阅", "全球加速"]}
    local = _nodes(client, nodes, reserved) if nodes else {}
    url = _subscription(subscription) if subscription else None
    groups = _groups(client, custom, list(local), url)
    if client == "qx":
        lines = ["[general]", "server_check_url = "+_URL, "server_check_timeout = 5000",
                 "dns_exclusion_list = localhost, *.local, *.lan",
                 "", "[dns]", "server = 223.5.5.5", "server = 119.29.29.29",
                 "", "[policy]", *groups, "", "[server_remote]"]
        if url:
            lines.append(url+", tag=节点订阅, update-interval=86400, opt-parser=false, enabled=true")
        lines.extend(["", "[server_local]", *local.values()])
    else:
        lines = ["[General]", "dns-server = system, 223.5.5.5, 119.29.29.29",
                 "skip-proxy = 127.0.0.1, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, localhost, *.local"]
        if client == "surge":
            lines.extend(["allow-wifi-access = false", "proxy-test-url = "+_URL])
        lines.extend(["", "[Proxy]", *local.values(), "", "[Proxy Group]", *groups])
    return "\n".join([*lines, "", *rules, ""])
