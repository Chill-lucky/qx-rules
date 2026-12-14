"""Generate the subscriptions, import fragments and last change report."""
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import cores
from apple_profiles import render_apple
from compiler import LEGACY, _label, build

ROOT = Path(__file__).resolve().parent
REPO = os.environ.get("GITHUB_REPOSITORY", "Chill-lucky/qx-rules")
FORMATS = {
    "qx": "list", "clash": "yaml", "loon": "list",
    "surge": "list", "shadowrocket": "list", "stash": "list",
    "egern": "yaml", "singbox": "json", "v2ray": "txt",
}
SNIPPETS = {
    "qx": "qx.conf", "clash": "clash.yaml", "loon": "loon.conf",
    "surge": "surge.conf", "shadowrocket": "shadowrocket.conf", "stash": "stash.yaml",
    "egern": "egern.yaml", "singbox": "singbox.json", "v2ray": "v2ray.json",
}


def serialize(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def digest(value):
    return hashlib.sha256(serialize(value).encode()).hexdigest()


def provider_config(groups, urls, *, stash=False):
    providers = ["rule-providers:"]
    rules = ["rules:"]
    for group in groups:
        slug = group["id"]
        key = f"chill-{slug}"
        providers.append(f"  {key}:")
        if not stash:
            providers.append("    type: http")
        providers.extend([
            "    behavior: classical",
            "    format: text" if stash else "    format: yaml",
            f"    url: {urls[slug]}",
        ])
        if not stash:
            providers.append(f"    path: ./ruleset/{key}.yaml")
        providers.append("    interval: 86400")
        rules.append(f"  - 'RULE-SET,{key},{group['policy']}'")
    return providers + [""] + rules


def subscriptions(config, repo=REPO, report=None):
    base = f"https://raw.githubusercontent.com/{repo}/main/dist"
    groups = config["groups"]
    links = {
        client: {g["id"]: f"{base}/{client}/{g['id']}.{suffix}" for g in groups}
        for client, suffix in FORMATS.items()
    }
    # The downloaded assets reflect the effective rules after upstream merges
    # and exclusions. In particular, V2Ray may need domains, networks or both.
    effective = {g["id"]: g["rules"] for g in (report or {}).get("groups", [])}
    active = [dict(g, rules=effective.get(g["id"], g.get("rules", []))) for g in groups if g["enabled"]]
    if not active:
        return links, dict.fromkeys(FORMATS, "")
    parts = {
        "qx": ["[filter_remote]"], "loon": ["[Remote Rule]"],
        "surge": ["[Rule]"], "shadowrocket": ["[Rule]"], "egern": ["rules:"],
        "clash": provider_config(active, links["clash"]),
        "stash": provider_config(active, links["stash"], stash=True),
    }
    for group in active:
        slug = group["id"]
        label = group["name"]
        policy = group["policy"]
        parts["qx"].append(f"{links['qx'][slug]}, tag={label}, update-interval=86400, opt-parser=false, enabled=true")
        parts["loon"].append(f"{links['loon'][slug]}, policy={policy}, tag={label}, enabled=true")
        parts["surge"].append(f"RULE-SET,{links['surge'][slug]},{policy},update-interval=86400")
        parts["shadowrocket"].append(f"RULE-SET,{links['shadowrocket'][slug]},{policy}")
        parts["egern"].extend([
            "  - rule_set:",
            f"      match: '{links['egern'][slug]}'",
            f"      policy: '{policy}'",
            "      update_interval: 86400",
        ])
    final = config.get("final_policy", "")
    if final != "":
        _label(final)
        parts["qx"].extend(["", "[filter_local]", f"final,{final}"])
        parts["loon"].extend(["", "[Rule]", f"FINAL,{final}"])
        for name in ("surge", "shadowrocket"):
            parts[name].append(f"FINAL,{final}")
        for name in ("clash", "stash"):
            parts[name].append(f"  - 'MATCH,{final}'")
        parts["egern"].extend(["  - default:", f"      policy: '{final}'"])
    snippets = {key: "\n".join(lines) + "\n" for key, lines in parts.items()}
    snippets.update(cores.snippets(active, base, final))
    return links, snippets


def output_digest(files):
    checksums = {}
    for path, content in sorted(files.items()):
        data = content if isinstance(content, bytes) else content.encode()
        checksums[path] = hashlib.sha256(data).hexdigest()
    return digest(checksums)


def render(config, previous=None, repo=REPO):
    previous = previous or {}
    before = {g["id"]: g["rules"] for g in previous.get("groups", [])}
    files, report = build(config, before)
    ids = {g["id"] for g in config["groups"]}
    if not set(LEGACY).issubset(ids):
        raise ValueError("请保留现有 IBKR 订阅所需的 ibkr-trading 分类，可关闭片段引用")
    for slug in before.keys() - ids:
        report.setdefault("deleted", {})[slug] = before[slug]
    _, snippets = subscriptions(config, repo, report)
    for name, path in SNIPPETS.items():
        files["dist/snippets/" + path] = snippets[name] or ("{}\n" if path.endswith(".json") else "# 请先启用至少一个分类\n")
    # Public starter profiles contain no server URLs, uploaded nodes or scripts.
    # Only the local, one-time download endpoint accepts private input.
    for path, mode in (("qx.conf", "shared"), ("qx-services.conf", "common")):
        files["dist/profiles/" + path] = (
            render_apple("qx", config, snippets["qx"], later=True, qx={"routes": mode})
            if snippets["qx"] else "# 请先启用至少一个分类\n")
    report["source"] = digest(config)
    report["output"] = output_digest(files)
    if all(previous.get(key) == report[key] for key in ("source", "output", "warnings", "conflicts")):
        report = previous
    else:
        report["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    files["dist/report.json"] = serialize(report)
    return files, report


def read_report(directory):
    path = directory / "dist/report.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def write_files(directory, files):
    # Only remove managed files of categories that have been deleted.
    for client, extension in FORMATS.items():
        folder = directory / "dist" / client
        if directory.resolve() not in folder.resolve().parents or folder.is_symlink():
            raise ValueError("输出目录包含非法路径")
        suffixes = [extension]
        if client == "v2ray":
            suffixes.extend(["geosite.dat", "geoip.dat"])
        for suffix in suffixes:
            for existing in folder.glob("*." + suffix):
                slug = existing.name.removesuffix("." + suffix)
                if (re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", slug)
                        and existing.relative_to(directory).as_posix() not in files):
                    existing.unlink()
    for filename, content in files.items():
        path = directory / filename
        if path.is_symlink() or directory.resolve() not in path.resolve().parents:
            raise ValueError("输出目录包含非法路径")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(content if isinstance(content, bytes) else content.encode())
        temporary.replace(path)


def main():
    config = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
    files, report = render(config, read_report(ROOT))
    write_files(ROOT, files)
    for group in report["groups"]:
        print(group["id"], group["count"])
    for warning in report["warnings"]:
        print(warning)


if __name__ == "__main__":
    main()
