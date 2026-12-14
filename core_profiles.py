"""Complete sing-box and V2Ray profiles assembled from native, private outbounds."""
import json
import re

from cores import export

_US = re.compile(r"美国|美國|美西|美东|洛杉矶|旧金山|纽约|西雅图|🇺🇸|United States|Los Angeles|(?:^|[^a-z])usa?(?:$|[^a-z])", re.I)
_SING = {"socks", "http", "shadowsocks", "vmess", "vless", "trojan", "tuic",
         "hysteria", "hysteria2", "anytls", "shadowtls"}
_V2 = {"http", "socks", "shadowsocks", "vmess", "vless", "trojan"}


def _valid_endpoint(host, port):
    return (isinstance(host, str) and bool(host.strip()) and host.isprintable()
            and not any(c.isspace() for c in host) and isinstance(port, int)
            and not isinstance(port, bool) and 0 < port <= 65535)


def _nodes(client, items):
    # Discard routing helpers when extracting node objects from an existing profile.
    sing = client == "singbox"
    result, names = [], set()
    for index, node in enumerate(items, 1):
        if not isinstance(node, dict):
            raise ValueError("请提供原生出站对象数组。")
        kind = node.get("type" if sing else "protocol")
        if not isinstance(kind, str):
            raise ValueError(f"第 {index} 个出站协议名称无效。")
        if kind in ({"selector", "urltest", "direct", "block", "dns"} if sing else
                    {"freedom", "blackhole", "dns", "loopback"}):
            continue
        if kind not in (_SING if sing else _V2):
            raise ValueError(f"第 {index} 个出站协议不受支持，请只提供独立的原生代理出站。")
        tag = node.get("tag") or f"节点 {index}"
        if not isinstance(tag, str) or not tag.isprintable() or not tag.strip() or tag in names:
            raise ValueError("节点名称需要唯一且可读，请检查 tag。")
        if sing:
            if not _valid_endpoint(node.get("server"), node.get("server_port")):
                raise ValueError(f"请检查第 {index} 个出站的 server 和 server_port。")
            if node.get("detour") or node.get("domain_resolver"):
                raise ValueError("仅支持独立节点，请去掉依赖其他配置的 detour 或 domain_resolver。")
            required = {"vless": "uuid", "vmess": "uuid", "trojan": "password",
                        "shadowsocks": "method", "tuic": "uuid", "anytls": "password"}.get(kind)
            if required and not node.get(required):
                raise ValueError(f"第 {index} 个出站缺少 {required}。")
        else:
            settings = node.get("settings")
            key = "vnext" if kind in {"vless", "vmess"} else "servers"
            servers = settings.get(key) if isinstance(settings, dict) else None
            if not isinstance(servers, list) or not servers or not all(
                isinstance(s, dict) and _valid_endpoint(s.get("address"), s.get("port"))
                for s in servers
            ):
                raise ValueError(f"请检查第 {index} 个出站 settings.{key} 的地址和端口。")
            if node.get("proxySettings") or (node.get("streamSettings", {}).get("sockopt", {}) or {}).get("dialerProxy"):
                raise ValueError("仅支持独立出站，请检查节点是否使用链式代理。")
        names.add(tag)
        result.append(dict(node, tag=tag))
    if not result:
        raise ValueError("没有找到可用的代理出站，请提供含真实节点的 outbounds。")
    return result


def _singbox(outbounds, policies, route):
    tags = [n["tag"] for n in outbounds]
    collisions = set(tags) & (set(policies) | {"direct", "block", "自动选择"})
    if collisions:
        raise ValueError("节点 tag 与生成的策略组重名，请更改节点名称。")
    us = [tag for tag in tags if _US.search(tag)]
    auto = {"type": "urltest", "tag": "自动选择", "outbounds": tags,
            "url": "https://www.gstatic.com/generate_204", "interval": "5m", "tolerance": 80}
    groups = []
    for name in policies:
        if name == "自动选择":
            continue
        preferred = []
        if name == "AI 专用" and "美国节点" in policies:
            preferred = ["美国节点"]
        elif name == "美国节点":
            preferred = us
        elif name == "兜底分流" and "全球加速" in policies:
            preferred = ["全球加速"]
        choices = list(dict.fromkeys(preferred + ["自动选择"] + tags))
        groups.append({"type": "selector", "tag": name, "outbounds": choices, "default": choices[0]})
    route["default_domain_resolver"] = "local-dns"
    return {
        "log": {"level": "warn"},
        "dns": {"servers": [{"type": "local", "tag": "local-dns"}], "final": "local-dns"},
        "inbounds": [{"type": "mixed", "tag": "local-in", "listen": "127.0.0.1", "listen_port": 7890}],
        "outbounds": groups + [auto, {"type": "direct", "tag": "direct"}] + outbounds,
        "route": route,
    }


def _v2ray(outbounds, policies, config, report):
    # Each balancer selector is a prefix. The numbered namespace prevents
    # "US 1" from accidentally also selecting "US 10".
    prefixes, us = [], []
    for i, node in enumerate(outbounds, 1):
        prefix = f"node-{i}/"
        prefixes.append(prefix)
        if _US.search(node["tag"]):
            us.append(prefix)
        node["tag"] = prefix + node["tag"]
    balancers = []
    for name in policies:
        pool = prefixes
        if name in ("AI 专用", "美国节点"):
            pool = (us or prefixes)[:1]
        balancers.append({"tag": name, "selector": pool, "strategy": {"type": "random"}})

    def destination(policy):
        if policy.upper() in ("DIRECT", "REJECT"):
            return {"outboundTag": "direct" if policy.upper() == "DIRECT" else "block"}
        return {"balancerTag": policy}

    effective = {g["id"]: g["rules"] for g in report["groups"]}
    routes = []
    for group in config["groups"]:
        if not group["enabled"]:
            continue
        slug = group["id"]
        # Inline the compiled domains and CIDRs so the exported profile is
        # portable without an assets directory or a companion geodata file.
        lines = export(slug, effective[slug])[f"dist/v2ray/{slug}.txt"].splitlines()
        domains, networks = [], []
        for row in lines:
            (domains if row.startswith(("domain:", "full:", "keyword:", "regexp:")) else networks).append(row)
        for key, entries in (("domain", domains), ("ip", networks)):
            if entries:
                routes.append({"type": "field", key: entries, **destination(group["policy"])})
    routes.append({"type": "field", "network": "tcp,udp", **destination(config["final_policy"])})
    return {
        "log": {"loglevel": "warning"},
        "dns": {"servers": ["localhost"]},
        "inbounds": [
            {"listen": "127.0.0.1", "port": 10808, "protocol": "socks", "settings": {"udp": True}},
            {"listen": "127.0.0.1", "port": 10809, "protocol": "http", "settings": {}},
        ],
        "outbounds": outbounds + [{"protocol": "freedom", "tag": "direct"},
                                  {"protocol": "blackhole", "tag": "block"}],
        "routing": {"domainStrategy": "IPOnDemand", "balancers": balancers, "rules": routes},
    }


def render_core(client, config, snippet, report, nodes):
    outbounds = _nodes(client, nodes)
    selected = [g["policy"] for g in config["groups"] if g["enabled"]] + [config["final_policy"]]
    policies = list(dict.fromkeys(p for p in selected if p.upper() not in ("DIRECT", "REJECT")))
    if client == "singbox":
        result = _singbox(outbounds, policies, json.loads(snippet)["route"])
    else:
        result = _v2ray(outbounds, policies, config, report)
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
