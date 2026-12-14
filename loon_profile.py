"""Render a Loon profile in memory, without fetching or saving private nodes."""
import re
from urllib.parse import urlsplit


_CHECK = "url=https://www.gstatic.com/generate_204,interval=600"
_REGIONS = {
    "美国节点": r"美国|美國|美西|美东|洛杉矶|旧金山|纽约|西雅图|🇺🇸|United States|Los Angeles|(?:^|[^a-z])usa?(?:$|[^a-z])",
    "台湾节点": r"台湾|臺灣|台灣|台北|🇹🇼|Taiwan|Taipei|(?:^|[^a-z])tw(?:$|[^a-z])",
    "香港节点": r"香港|🇭🇰|Hong ?Kong|(?:^|[^a-z])hk(?:$|[^a-z])",
    "日本节点": r"日本|东京|大阪|🇯🇵|Japan|Tokyo|Osaka|(?:^|[^a-z])jp(?:$|[^a-z])",
    "狮城节点": r"新加坡|狮城|🇸🇬|Singapore|(?:^|[^a-z])sg(?:$|[^a-z])",
}
_BUILTINS = {"DIRECT", "REJECT", "REJECT-DROP"}
_PROTOCOLS = {
    "shadowsocks", "shadowsocksr", "http", "https", "socks5", "vmess", "vless",
    "trojan", "hysteria2", "anytls", "snell", "opensnell", "mieru",
}


def _name(value):
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or value.startswith(("#", ";", "//")) or any(c in value for c in ',="\r\n')):
        raise ValueError("Loon 的节点或策略名称无效，请检查逗号、引号、等号和换行")
    return value


def _subscription(value):
    invalid = "请提供单条 Loon 兼容的 HTTPS 节点订阅地址"
    if (not isinstance(value, str) or not value.isprintable()
            or any(c.isspace() or c in ',\\"' for c in value)):
        raise ValueError(invalid)
    try:
        parts = urlsplit(value)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.port == 0 or parts.fragment):
            raise ValueError
    except ValueError:
        raise ValueError(invalid) from None
    return value


def _local_nodes(nodes, reserved):
    if isinstance(nodes, str):
        nodes = nodes.splitlines()
    if not isinstance(nodes, (tuple, list)):
        raise ValueError("请粘贴 Loon 原生 [Proxy] 节点行")
    result = {}
    for number, line in enumerate(nodes, 1):
        invalid = f"第 {number} 行不是可用的 Loon 原生节点，请检查协议、地址和端口"
        if not isinstance(line, str) or "\n" in line or "\r" in line:
            raise ValueError(invalid)
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith(("#", ";", "//")) or line.lower() == "[proxy]":
            continue
        name, equal, spec = line.partition("=")
        fields = [field.strip() for field in spec.split(",", 3)]
        if (not equal or line.startswith("[") or not line.isprintable() or len(fields) < 3
                or fields[0].lower() not in _PROTOCOLS or not fields[1]
                or not re.fullmatch("[0-9]{1,5}", fields[2]) or not 0 < int(fields[2]) <= 65535
                or (fields[0].lower() not in {"http", "https", "socks5"}
                    and (len(fields) < 4 or not fields[3]))):
            raise ValueError(invalid)
        name = _name(name.strip())
        if name.casefold() in reserved:
            raise ValueError(f"第 {number} 行节点重名或与策略名称冲突，请为节点改名")
        reserved.add(name.casefold())
        result[name] = line
    if not result:
        raise ValueError("没有可用的 Loon 节点")
    return result


def _rules(config, snippet):
    """Only accept the routing sections produced by the shared compiler."""
    enabled = [_name(g["policy"]) for g in config["groups"] if g["enabled"]]
    final = _name(config.get("final_policy") or "自动选择")
    lines = [s.strip() for s in snippet.splitlines() if s.strip()]
    invalid = "Loon 分流片段与当前分类不一致，请重新生成"
    if not enabled or not lines or lines[0] != "[Remote Rule]":
        raise ValueError(invalid)
    urls = lines[1:len(enabled)+1]
    if len(urls) != len(enabled):
        raise ValueError(invalid)
    for url, policy in zip(urls, enabled):
        if (not url.startswith("https://") or (", policy=" + policy + ",") not in url):
            raise ValueError(invalid)
    tail = lines[1+len(enabled):]
    if tail and tail != ["[Rule]", "FINAL," + final]:
        raise ValueError(invalid)
    rules = ["[Remote Rule]", *urls, "", "[Rule]", "FINAL," + final]
    return list(dict.fromkeys(enabled + [final])), rules


def render_loon(config, snippet, *, nodes=None, subscription=None):
    """Use one HTTPS subscription or literal names and lines from Loon's [Proxy]."""
    if bool(nodes) == bool(subscription):
        raise ValueError("请选择一种节点来源，填写订阅地址或原生节点")
    policies, rules = _rules(config, snippet)
    custom = [p for p in policies if p.upper() not in _BUILTINS]
    if len({p.casefold() for p in custom}) != len(custom):
        raise ValueError("Loon 策略组仅大小写不同，请改名")
    reserved = {p.casefold() for p in [*_BUILTINS, *custom, *_REGIONS, "自动选择", "全球加速"]}

    def internal(name):
        while name.casefold() in reserved:
            name += "_"
        reserved.add(name.casefold())
        return name

    local, remote, filters = {}, [], []
    if subscription:
        source = internal("节点订阅")
        remote.append(f"{source} = {_subscription(subscription)},parser-enabled=false,"
                      "skip-cert-verify=false,enabled=true")
        pool = [source]
    else:
        local = _local_nodes(nodes, reserved)
        pool = list(local)

    groups = ["自动选择 = url-test," + ",".join(pool) + "," + _CHECK + ",tolerance=50"]
    regions = []
    for group, pattern in _REGIONS.items():
        if subscription:
            key = internal(group[:-2] + "候选")
            filters.append(f'{key} = NameRegex,{source},FilterKey="(?i)({pattern})"')
            groups.append(f"{group} = fallback,{key},自动选择,{_CHECK},max-timeout=5000")
        else:
            matches = [name for name in pool if re.search(pattern, name, re.I)]
            if matches:
                groups.append(f"{group} = url-test,{','.join(matches)},{_CHECK},tolerance=50")
            elif group in custom or group == "美国节点":
                groups.append(f"# 未找到{group}，此组默认使用自动选择。")
                groups.append(f"{group} = select,自动选择,{','.join(pool)}")
            else:
                continue
        regions.append(group)
    choices = ["自动选择", *regions, *pool]
    for policy in dict.fromkeys(["全球加速", *custom]):
        if policy == "自动选择" or policy in regions:
            continue
        preferred = {"AI 专用": "美国节点", "国际媒体": "全球加速", "兜底分流": "全球加速"}.get(policy)
        first = [preferred] if preferred in regions or preferred == "全球加速" else []
        members = dict.fromkeys(first + choices)
        groups.append(f"{policy} = select,{','.join(members)}")

    result = [
        "# 本机生成，含私人节点或订阅信息，请勿公开。",
        "[General]", "dns-server = system", "ip-mode = dual", "allow-wifi-access = false",
        "skip-proxy = localhost,*.local,127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
        "udp-fallback-mode = REJECT", "", "[Proxy]", *local.values(), "",
        "[Remote Proxy]", *remote, "", "[Remote Filter]", *filters, "", "[Proxy Group]",
        "# 地区根据节点名识别。订阅中对应地区不可用时回落到自动选择。",
        *groups, "", *rules, "",
    ]
    return "\n".join(result)
