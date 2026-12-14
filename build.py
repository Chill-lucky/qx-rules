"""Generate the subscriptions, import fragments and last change report."""
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from compiler import LEGACY, build

ROOT = Path(__file__).resolve().parent
REPO = os.environ.get("GITHUB_REPOSITORY", "Chill-lucky/qx-rules")
FORMATS = {"qx": "list", "loon": "list", "clash": "yaml"}
SNIPPETS = {"qx": "qx.conf", "loon": "loon.conf", "clash": "clash.yaml"}


def serialize(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def digest(value):
    return hashlib.sha256(serialize(value).encode()).hexdigest()


def subscriptions(config, repo=REPO):
    base = f"https://raw.githubusercontent.com/{repo}/main/dist"
    groups = config["groups"]
    links = {
        client: {g["id"]: f"{base}/{client}/{g['id']}.{suffix}" for g in groups}
        for client, suffix in FORMATS.items()
    }
    qx = ["[filter_remote]"]
    loon = ["[Remote Rule]"]
    providers = ["rule-providers:"]
    rules = ["rules:"]
    for group in groups:
        if not group["enabled"]:
            continue
        slug = group["id"]
        label = group["name"]
        policy = group["policy"]
        qx.append(f"{links['qx'][slug]}, tag={label}, update-interval=86400, opt-parser=false, enabled=true")
        loon.append(f"{links['loon'][slug]}, policy={policy}, tag={label}, enabled=true")
        key = f"chill-{slug}"
        providers.extend([
            f"  {key}:",
            "    type: http",
            "    behavior: classical",
            "    format: yaml",
            f"    url: {links['clash'][slug]}",
            f"    path: ./ruleset/{key}.yaml",
            "    interval: 86400",
        ])
        rules.append(f"  - 'RULE-SET,{key},{policy}'")
    if len(rules) == 1:
        return links, dict.fromkeys(FORMATS, "# 请先启用至少一个分类\n")
    parts = {"qx": qx, "loon": loon, "clash": providers + [""] + rules}
    return links, {key: "\n".join(lines) + "\n" for key, lines in parts.items()}


def render(config, previous=None, repo=REPO):
    previous = previous or {}
    before = {g["id"]: g["rules"] for g in previous.get("groups", [])}
    files, report = build(config, before)
    ids = {g["id"] for g in config["groups"]}
    if not set(LEGACY).issubset(ids):
        raise ValueError("请保留兼容订阅所需的 ai、ibkr-trading 和 openai-codex 分类，可关闭片段引用")
    for slug in before.keys() - ids:
        report.setdefault("deleted", {})[slug] = before[slug]
    _, snippets = subscriptions(config, repo)
    for name, path in SNIPPETS.items():
        files["dist/snippets/" + path] = snippets[name]
    report["source"] = digest(config)
    report["output"] = digest(files)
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
        for existing in (directory / "dist" / client).glob("*." + extension):
            if (re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", existing.stem)
                    and existing.relative_to(directory).as_posix() not in files):
                existing.unlink()
    for filename, content in files.items():
        path = directory / filename
        if path.is_symlink() or directory.resolve() not in path.resolve().parents:
            raise ValueError("输出目录包含非法路径")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(content, encoding="utf-8")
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
