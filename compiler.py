"""Compile all client subscriptions from the same set of effective rules."""

import ipaddress
import re
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

import cores


QX_TYPES = {
    "DOMAIN": "HOST",
    "DOMAIN-SUFFIX": "HOST-SUFFIX",
    "DOMAIN-KEYWORD": "HOST-KEYWORD",
    "DOMAIN-WILDCARD": "HOST-WILDCARD",
    "IP-CIDR": "IP-CIDR",
    "IP-CIDR6": "IP6-CIDR",
}
ALIASES = {value: key for key, value in QX_TYPES.items()}
LEGACY = {"ibkr-trading": ("ibkr-trading",)}
TELEGRAM_CIDR = "https://core.telegram.org/resources/cidr.txt"
MAX_SOURCE_BYTES = 2 * 1024 * 1024
RAW_URL = re.compile(
    r"https://raw\.githubusercontent\.com/[\w.-]+/[\w.-]+/[\w.-]+/[\w.!+@/-]+", re.ASCII
)


def canonical(line):
    """Validate a two-column rule. Never accept policies from a local rule."""
    if not isinstance(line, str) or not line.isprintable() or len(line) > 512:
        raise ValueError("每条规则须为不含控制字符的单行文本，最多 512 个字符")
    fields = line.split(",")
    if len(fields) != 2:
        raise ValueError("规则请使用「类型,内容」格式，例如 DOMAIN-SUFFIX,example.com")
    kind, value = (field.strip() for field in fields)
    kind = ALIASES.get(kind.upper(), kind.upper())
    value = value.lower()
    if kind not in QX_TYPES:
        raise ValueError(f"不支持的规则类型「{kind}」")
    if kind in ("IP-CIDR", "IP-CIDR6"):
        try:
            if "/" not in value or "%" in value:
                raise ValueError
            address = ipaddress.ip_network(value)
            if address.version != (4 if kind == "IP-CIDR" else 6):
                raise ValueError
        except ValueError:
            raise ValueError(f"请填写匹配 {kind} 的网络地址和前缀长度「{value}」") from None
        value = str(address)
    elif kind == "DOMAIN-KEYWORD":
        if not re.fullmatch(r"[a-z0-9_.-]{1,253}", value) or not re.search("[a-z0-9]", value):
            raise ValueError(f"域名关键词无效「{value}」")
    else:
        try:
            value = value.removesuffix(".").encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ValueError(f"域名编码无效「{value}」") from None
        wildcard = kind == "DOMAIN-WILDCARD"
        label_pattern = r"[a-z0-9_*?-]{1,63}" if wildcard else r"[a-z0-9_-]{1,63}"
        labels = value.split(".")
        if (len(value) > 253 or (len(labels) < 2 and kind != "DOMAIN-SUFFIX") or labels[-1].isdigit()
                or any(not re.fullmatch(label_pattern, label) or label.startswith("-")
                       or label.endswith("-") for label in labels)
                or (wildcard and not any(c in value for c in "*?"))):
            raise ValueError(f"域名无效「{value}」")
    return f"{kind},{value}"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _download(url):
    deadline = time.monotonic() + 15
    data = bytearray()
    try:
        with build_opener(NoRedirect).open(url, timeout=10) as response:
            if response.status != 200:
                raise ValueError("上游响应异常")
            while chunk := response.read1(64 * 1024):
                data.extend(chunk)
                if len(data) > MAX_SOURCE_BYTES or time.monotonic() > deadline:
                    raise ValueError("上游超过 2 MiB 或下载超时")
            length = response.headers.get("Content-Length")
            if length is not None and str(len(data)) != length:
                raise ValueError("上游文件传输不完整")
        return data.decode("utf-8-sig")
    except (OSError, HTTPException, UnicodeError):
        raise ValueError("上游读取失败，请检查网络、文件地址和 UTF-8 编码") from None


def _source_rules(data):
    """Read plain lists, or a single YAML payload with one scalar per line."""
    rules = []
    for number, raw in enumerate(data.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith(("//", ";")) or line == "payload:":
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if len(line) >= 2 and line[0] in ("'", '"') and line[0] == line[-1]:
            line = line[1:-1]
        fields = line.split(",")
        if len(fields) == 3 and fields[0].strip().upper() in ALIASES:
            # Only the category defines the output policy, never a remote filter.
            line = ",".join(fields[:2])
        elif len(fields) == 1:
            if line.startswith("+."):
                line = "DOMAIN-SUFFIX," + line[2:]
            elif "/" in line:
                line = ("IP-CIDR6," if ":" in line else "IP-CIDR,") + line
            else:
                line = "DOMAIN," + line
        try:
            rules.append(canonical(line))
        except ValueError as exc:
            raise ValueError(f"上游第 {number} 行：{exc}") from None
    if not rules:
        raise ValueError("上游文件没有有效规则")
    return rules


def _label(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 64 or value.strip() != value:
        raise ValueError("分类名和策略名应为 1 至 64 个字符，首尾不要留空格")
    if not re.fullmatch(r"[\w .&()+/·\-\u2600-\u27bf\ufe0f\U0001f000-\U0001faff]+", value):
        raise ValueError("分类名或策略名包含不支持的字符")
    return value


def _urls(group):
    if not all(isinstance(group.get(k, []), list) for k in ("rules", "exclude", "sources")):
        raise ValueError("规则、排除项和上游应为列表")
    for source in group.get("sources", []):
        if not isinstance(source, dict) or not isinstance(source.get("enabled"), bool):
            raise ValueError("上游格式或开关无效")
        url = source.get("url")
        if (not isinstance(url, str) or len(url) > 1024 or not (RAW_URL.fullmatch(url) or url == TELEGRAM_CIDR)
                or any(part in ("", ".", "..") for part in url[8:].split("/"))
                or re.search(r"(?:gh[pousr]_|github_pat_)[a-zA-Z0-9_]{12,}", url)):
            raise ValueError("仅接受无凭证的 GitHub Raw 文件或 Telegram 官方 CIDR 清单")
        if source["enabled"]:
            yield url


def _fetch(url):
    try:
        rules = _source_rules(_download(url))
        if url == TELEGRAM_CIDR:
            versions = {r.split(",")[0] for r in rules}
            if versions != {"IP-CIDR", "IP-CIDR6"}:
                raise ValueError("Telegram 上游缺少 IPv4 或 IPv6 网段")
        return rules
    except ValueError as exc:
        raise ValueError(f"{url.rsplit('/', 1)[-1]} · {exc}") from None


def _collect(group, cache):
    rules = [canonical(item) for item in group.get("rules", [])]
    exclude = {canonical(item) for item in group.get("exclude", [])}
    for url in _urls(group):
        rules.extend(cache[url])
    unique = dict.fromkeys(rules)
    included = [line for line in unique if line not in exclude]
    if not included:
        raise ValueError("分类没有有效规则，请添加规则或检查排除项")
    excluded = len(unique) - len(included)
    if group["id"] not in LEGACY:
        # Eliminate subdomains already covered by a suffix in this same
        # category. Never collapse across policies or touch the original IBKR list.
        suffixes = {r.split(",", 1)[1] for r in included if r.startswith("DOMAIN-SUFFIX,")}
        def redundant(rule):
            kind, value = rule.split(",", 1)
            if kind not in ("DOMAIN", "DOMAIN-SUFFIX"):
                return False
            labels = value.split(".")
            start = 1 if kind == "DOMAIN-SUFFIX" else 0
            return any(".".join(labels[i:]) in suffixes for i in range(start, len(labels)))
        included = [r for r in included if not redundant(r)]
    return included, len(rules) - excluded - len(included), excluded


def _overlaps(groups):
    """Find identical rules, parent domain suffixes and containing networks."""
    owners = {}
    for group in groups:
        for rule in group["rules"]:
            owners.setdefault(rule, set()).add(group["id"])
    # Two CIDR blocks overlap only when one contains the other. Index
    # observed prefix lengths so a large feed needs no pairwise comparisons.
    networks = {4: {}, 6: {}}
    ranges = {}
    for rule, ids in owners.items():
        if rule.startswith(("IP-CIDR,", "IP-CIDR6,")):
            net = ipaddress.ip_network(rule.split(",")[1])
            shift = net.max_prefixlen - net.prefixlen
            address = int(net.network_address)
            ranges[rule] = net.version, address, shift
            networks[net.version].setdefault(shift, {})[address >> shift] = ids
    conflicts = []
    for rule, ids in owners.items():
        kind, value = rule.split(",")
        matched = ids.copy()
        if kind in ("DOMAIN", "DOMAIN-SUFFIX"):
            labels = value.split(".")
            for index in range(len(labels) - 1):
                matched.update(owners.get("DOMAIN-SUFFIX," + ".".join(labels[index:]), ()))
        elif rule in ranges:
            family, address, shift = ranges[rule]
            for parent, by_prefix in networks[family].items():
                if parent > shift:
                    matched.update(by_prefix.get(address >> parent, ()))
        if len(matched) > 1:
            priority = [g["id"] for g in groups if g["id"] in matched]
            conflicts.append({"rule": rule, "groups": priority,
                              "ordered": len(ids) == 1 and priority[0] in ids})
    return conflicts


def _legacy_text(slug, rows, policy):
    """Keep the existing hand-authored headers on subscriptions already in use."""
    path = Path(__file__).with_name(slug + ".list")
    if not path.exists():
        return "\n".join(rows) + "\n"
    original = path.read_text(encoding="utf-8")
    notes = {}
    pending = []
    old_rows = []
    for line in original.splitlines():
        if not line or line.startswith("#"):
            pending.append(line)
        else:
            old_rows.append(line)
            if pending:
                notes[line.rsplit(",", 1)[0]] = pending
                pending = []
    if old_rows == rows:
        return original
    result = []
    for row in rows:
        for note in notes.get(row.rsplit(",", 1)[0], ()):
            if note.startswith("# Policy:"):
                note = "# Policy: " + policy
            if not note.startswith("# Updated:"):
                result.append(note)
        result.append(row)
    return "\n".join(result).lstrip("\n") + "\n"


def _egern(rules):
    # Keep scalars quoted. A leading '*' denotes an alias in unquoted YAML.
    fields = {}
    for rule in rules:
        kind, value = rule.split(",")
        key = kind.lower().replace("-", "_") + "_set"
        fields.setdefault(key, []).append(value)
    lines = []
    for key, values in fields.items():
        lines.append(key + ":")
        lines.extend(f"  - '{value}'" for value in values)
    return "\n".join(lines) + "\n"


def build(config, previous=None):
    """Return a mapping of paths to text or bytes and a report, without writing files."""
    groups = config.get("groups") if isinstance(config, dict) else None
    if not isinstance(groups, list) or not 1 <= len(groups) <= 100:
        raise ValueError("请配置 1 至 100 个分类")
    ids = set()
    if not all(isinstance(g, dict) for g in groups):
        raise ValueError("分类格式无效")
    urls = list(dict.fromkeys(url for g in groups for url in _urls(g)))
    if len(urls) > 20:
        raise ValueError("最多同时读取 20 个上游")
    with ThreadPoolExecutor(max_workers=6) as pool:
        cache = dict(zip(urls, pool.map(_fetch, urls)))
    files = {}
    reports = []
    for group in groups:
        slug = group.get("id") if isinstance(group, dict) else None
        if not isinstance(slug, str) or not re.fullmatch("[a-z0-9][a-z0-9_-]{0,47}", slug):
            raise ValueError("分类 ID 仅限小写字母、数字、短横线及下划线，须以字母或数字开头，最多 48 位")
        if slug in ids:
            raise ValueError(f"分类 ID 重复「{slug}」")
        ids.add(slug)
        if not isinstance(group.get("enabled"), bool):
            raise ValueError(f"分类「{slug}」开关无效")
        name = _label(group.get("name"))
        policy = _label(group.get("policy"))
        try:
            rules, duplicates, excluded = _collect(group, cache)
        except ValueError as exc:
            raise ValueError(f"「{name}」{exc}") from None

        qx = []
        for rule in rules:
            kind, value = rule.split(",")
            qx.append(f"{QX_TYPES[kind]},{value},{policy}")
        files[f"dist/qx/{slug}.list"] = "\n".join(qx) + "\n"
        text_list = "\n".join(rules) + "\n"
        for client in ("loon", "surge", "stash"):
            files[f"dist/{client}/{slug}.list"] = text_list
        # Shadowrocket accepts both address families under IP-CIDR.
        files[f"dist/shadowrocket/{slug}.list"] = text_list.replace("IP-CIDR6,", "IP-CIDR,")
        files[f"dist/clash/{slug}.yaml"] = "payload:\n" + "".join(f"  - '{r}'\n" for r in rules)
        files[f"dist/egern/{slug}.yaml"] = _egern(rules)
        core_files = cores.export(slug, rules)
        files.update(core_files)
        if slug in LEGACY:
            legacy = _legacy_text(slug, qx, policy)
            for alias in LEGACY[slug]:
                files[alias + ".list"] = legacy
        before = set((previous or {}).get(slug, []))
        current = set(rules)
        reports.append({
            "id": slug, "count": len(rules), "rules": rules, "duplicates": duplicates,
            "excluded": excluded, "added": sorted(current - before), "removed": sorted(before - current),
            "v2ray_files": [Path(path).name for path in core_files if path.endswith(".dat")],
        })
    warnings = []
    if any(r.startswith("DOMAIN-WILDCARD,") for g in reports for r in g["rules"]):
        warnings.append("域名通配符需要 Loon build 1008 或更新版本，Mihomo 建议使用 1.19.13 及以上版本。")
    return files, {"groups": reports, "conflicts": _overlaps(reports), "warnings": warnings}
