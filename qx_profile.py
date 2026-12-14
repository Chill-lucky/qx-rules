"""Quantumult X profiles. The two public templates never take private inputs."""
import re

# QX uses HTTP HEAD for these probes. HTTPS URLs are rejected on import by
# some builds, even though subscriptions, DoH and icons should use HTTPS.
_CHECK = "http://www.gstatic.com/generate_204"
_NETWORK = "http://www.apple.com/library/test/success.html"
_QURE = ("https://raw.githubusercontent.com/Koolson/Qure/"
         "b16b260625f873266f6a6a9b88710132774997b8/IconSet/Color/")
_PARSER = ("https://raw.githubusercontent.com/KOP-XIAO/QuantumultX/"
           "c89e7dc772d1dae4197a3991a33da16877a4045c/Scripts/resource-parser.js")
_DEFAULTS = dict(routes="shared", dns="standard", icons=True, quic=False, parser=False)
_REGIONS = {
    "香港节点": ("Hong_Kong", r"🇭🇰|香港|Hong[ -]?Kong|\bHK(?![a-z])"),
    "台湾节点": ("Taiwan", r"🇹🇼|台湾|台灣|臺灣|台北|臺北|Taiwan|Taipei|\bTW(?![a-z])"),
    "日本节点": ("Japan", r"🇯🇵|日本|东京|東京|大阪|Japan|Tokyo|Osaka|\bJP(?![a-z])"),
    "新加坡节点": ("Singapore", r"🇸🇬|新加坡|狮城|獅城|Singapore|\bSG(?![a-z])"),
    "美国节点": ("US", r"🇺🇸|美国|美國|美西|美东|美東|洛杉矶|洛杉磯|旧金山|纽约|西雅图|圣何塞|United States|Los Angeles|Seattle|San Jose|New York|\bUSA?(?![a-z])"),
}
# Do not test quota or expiry notices sometimes returned as dummy servers.
_SKIP = r"剩余流量|流量剩余|到期时间|套餐到期|重置时间|官网地址|订阅说明|更新订阅|Traffic Left|Expire Date"
_COMMON = {
    "ai-openai": ("ChatGPT", "ChatGPT"), "ai-anthropic": ("Claude", "AI"),
    "ai-google": ("Gemini", "AI"), "youtube": ("YouTube", "YouTube"),
    "telegram": ("Telegram", "Telegram"), "google": ("Google", "Google"),
    "github": ("GitHub", "GitHub"), "media-metadata": ("媒体刮削", "Emby"),
}
_ICONS = {"全球加速": "Global", "国际媒体": "Streaming", "AI 专用": "AI", "兜底分流": "Final"}
_BUILTINS = {"direct", "reject", "reject-drop", "proxy"}
RESERVED = {*_REGIONS, "自动选择", "全部节点", "故障转移", "美国候选", "全球加速"}


def _settings(options, urls):
    if options is None:
        options = {}
    bad = "请选择工作台提供的 QX 配置选项。"
    if not isinstance(options, dict) or options.keys() - _DEFAULTS.keys():
        raise ValueError(bad)
    opt = {**_DEFAULTS, **options}
    if (opt["routes"] not in ("shared", "common", "all")
            or opt["dns"] not in ("standard", "system", "doh")
            or any(type(opt[k]) is not bool for k in ("parser", "quic", "icons"))):
        raise ValueError(bad)
    if opt["parser"] and not urls:
        raise ValueError("第三方订阅解析仅适用于节点订阅链接。")
    return opt


def _general(opt):
    rows = [
        "[general]", "server_check_url = " + _CHECK, "network_check_url = " + _NETWORK,
        "server_check_timeout = 5000", "fallback_udp_policy = reject",
        "# 保留局域网设备发现、局域网真实地址和运营商一键登录。",
        "excluded_routes = 239.255.255.250/32",
        "dns_exclusion_list = localhost, *.local, *.lan, *.home.arpa, *.plex.direct, "
        "*.cmpassport.com, *.jegotrip.com.cn, *.icitymobile.mobi, id6.me, open.e.189.cn, mdn.open.wo.cn",
    ]
    if opt["quic"]:
        rows.append("udp_drop_list = QUIC")
    if opt["icons"]:
        rows.extend(["# 策略图标来自 github.com/Koolson/Qure",
                     "profile_img_url = " + _QURE + "Quantumult_X.png"])
    if opt["parser"]:
        rows.extend(["# 已选择使用 KOP-XIAO 解析节点订阅，分流清单始终用原生格式。",
                     "resource_parser_url = " + _PARSER])
    rows.extend(["", "[dns]"])
    if opt["dns"] == "doh":
        rows.append("doh-server = https://dns.alidns.com/dns-query, https://doh.pub/dns-query")
    elif opt["dns"] == "standard":
        rows.extend(["server = 223.5.5.5", "server = 119.29.29.29"])
    rows.extend("server = /" + suffix + "/system"
                for suffix in ("*.local", "*.lan", "*.home.arpa", "*.localdomain", "*.internal"))
    return rows


def _policies(custom, local, opt):
    """Keep QX dynamic groups flat. Only static groups select other policies."""
    rows, regions = [], []
    names = list(local)
    effective = [n for n in names if not re.search(_SKIP, n, re.I)] or names
    reserved = {s.casefold() for s in (*custom, *names, *RESERVED, *_BUILTINS)}

    def add(kind, name, members, icon):
        fields = [name, *dict.fromkeys(members)]
        if kind == "url-latency-benchmark":
            fields.extend(["check-interval=600", "alive-checking=false", "tolerance=80"])
        if opt["icons"]:
            fields.append("img-url=" + _QURE + icon + ".png")
        rows.append(kind + " = " + ", ".join(fields))

    def auto(label, candidates, icon):
        add("url-latency-benchmark", label, candidates, icon)

    rows.append("# 手动选择、按延迟优选、按订阅顺序选首个可用节点。")
    match = "server-tag-regex=(?i)^(?!.*(" + _SKIP + ")).+"
    add("static", "全部节点", names or ["server-tag-regex=."], "Static")
    auto("自动选择", effective or [match], "Auto")
    add("available", "故障转移", effective or [match], "Available")
    rows.extend(["", "# 地区按节点名称匹配。若订阅没有美国候选，请在美国节点中选自动选择。"])
    for region, (icon, pattern) in _REGIONS.items():
        matches = [n for n in effective if re.search(pattern, n, re.I)]
        if names and not matches:
            if region == "美国节点" or region in custom:
                rows.append("# 未识别出" + region + "，默认使用自动选择。")
                add("static", region, ["自动选择", "全部节点", "故障转移", "proxy"], icon)
                regions.append(region)
            continue
        if region == "美国节点" and names:
            # Static first choice avoids switching an AI session mid-conversation.
            add("static", region, [*matches, "自动选择", "全部节点", "故障转移", "proxy"], icon)
        else:
            target = "美国候选" if region == "美国节点" else region
            regex = "server-tag-regex=(?i)^(?!.*(" + _SKIP + ")).*(" + pattern + ")"
            auto(target, matches or [regex], icon)
            if target != region:
                add("static", region, [target, "自动选择", "全部节点", "故障转移", "proxy"], icon)
        regions.append(region)

    rows.extend(["", "# 首项为默认出口。全部节点可手动固定一条线路。"])
    choices = ["自动选择", "故障转移", "全部节点", *regions, "proxy"]
    add("static", "全球加速", choices, "Global")
    for key in custom:
        if key == "美国候选":
            raise ValueError("「美国候选」是 QX 内置的测速组名称，请修改自定义策略名。")
        if key in RESERVED or key.casefold() in _BUILTINS:
            continue
        preferred = ["美国节点", "全球加速"] if key == "AI 专用" else ["全球加速"]
        add("static", key, preferred + choices, _ICONS.get(key, "Proxy"))

    def separate(label, policy, icon, ad=False):
        # A service selector must never refer to itself, a duplicate or a node.
        name = label
        while name.casefold() in reserved:
            name += "分流"
        reserved.add(name.casefold())
        members = ["reject", "direct"] if ad else [policy, "全球加速", *choices]
        add("static", name, members, icon)
        return name

    return rows, separate


def _filters(config, rules, routes, separate):
    active = [g for g in config["groups"] if g["enabled"]]
    body = []
    for group, row in zip(active, rules[1:]):
        slug, policy = group["id"], group["policy"]
        if not row.startswith("https://") or not row.split(",", 1)[0].endswith("/qx/" + slug + ".list"):
            raise ValueError("QX 远程清单与分类顺序不一致。")
        override = None
        if routes != "shared":
            if slug == "adblock" and policy.lower() == "reject":
                override = separate("广告开关", policy, "AdBlack", ad=True)
            elif policy.lower() not in ("direct", "reject", "reject-drop"):
                service = _COMMON.get(slug)
                if routes == "all" and slug.startswith("ai-") and not service:
                    service = (group["name"], "AI")
                if service:
                    override = separate(service[0], policy, service[1])
        if override:
            row = row.replace(", update-interval=", ", force-policy=" + override + ", update-interval=", 1)
        body.append(row)
    return ["[filter_remote]", *body, *rules[len(active)+1:]]


def _native(row):
    # Per-node check URLs override the global probe and can reintroduce the
    # HTTPS import failure. Preserve the rest of the native line verbatim.
    return re.sub(r",\s*server[_-]check[_-]url\s*=[^,]*", "", row, flags=re.I)


def render_qx(config, custom, rules, local, urls, options):
    opt = _settings(options, urls)
    groups, separate = _policies(custom, local, opt)
    filters = _filters(config, rules, opt["routes"], separate)
    sources = []
    for number, url in enumerate(urls, 1):
        tag = "节点订阅" + (str(number) if number > 1 else "")
        parser = "true" if opt["parser"] else "false"
        sources.append(f"{url}, tag={tag}, update-interval=86400, opt-parser={parser}, enabled=true")
    if not (local or urls):
        sources.append("# 导入后在「节点资源」添加订阅，刷新节点与分流资源，再使用规则分流模式。")
    rows = [
        *_general(opt), "", "[policy]", *groups, "", "[server_remote]", *sources,
        "", "[server_local]", *map(_native, local.values()), "", *filters,
    ]
    return "\n".join(rows) + "\n"
