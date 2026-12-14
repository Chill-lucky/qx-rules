"""Generate a private download in memory. No node-source fetches or file writes."""
from urllib.parse import urlsplit

from build import SNIPPETS, subscriptions
from core_profiles import render_core

URL_CLIENTS = {"qx", "clash", "loon", "surge", "stash", "egern"}
TEXT_CLIENTS = {"qx", "loon", "surge", "shadowrocket"}


def _https(raw):
    invalid = "请填写该客户端兼容的单条 HTTPS 节点订阅地址。"
    if (not isinstance(raw, str) or len(raw) > 8192 or not raw.isprintable()
            or any(ch.isspace() or ch in '\\<>"' for ch in raw)):
        raise ValueError(invalid)
    try:
        url = urlsplit(raw)
        if url.scheme != "https" or not url.hostname or url.username is not None or url.port == 0:
            raise ValueError
    except ValueError:
        raise ValueError(invalid) from None
    if url.hostname == "raw.githubusercontent.com" and "/dist/" in url.path:
        raise ValueError("此处需要节点订阅地址，请勿填写分流清单链接。")
    return raw


def _source(client, body):
    mode = body.get("mode")
    if mode == "later" and client == "qx" and not (body.get("nodes") or body.get("subscription")):
        return {"later": True}
    if mode == "pool" and client == "shadowrocket" and not (body.get("nodes") or body.get("subscription")):
        return {}
    if mode == "url" and client in URL_CLIENTS and not body.get("nodes"):
        return {"subscription": _https(body.get("subscription"))}
    if mode != "nodes" or body.get("subscription"):
        raise ValueError("请选择与该客户端兼容的节点来源。")
    nodes = body.get("nodes")
    expected = str if client in TEXT_CLIENTS else dict
    if not isinstance(nodes, list) or not nodes or not all(isinstance(x, expected) for x in nodes):
        raise ValueError("请导入该客户端的原生节点列表。")
    return {"nodes": nodes}


def make_profile(config, report, body):
    client = body.get("client")
    if not isinstance(client, str) or client not in SNIPPETS:
        raise ValueError("请选择支持的客户端。")
    if not any(g["enabled"] for g in config["groups"]):
        raise ValueError("请先在「分类与策略」中启用需要的分流分类。")
    source = _source(client, body)
    if client == "qx":
        extras = body.get("extra_subscriptions", [])
        if not isinstance(extras, list) or len(extras) > 5 or (extras and body.get("mode") != "url"):
            raise ValueError("仅在订阅模式下可填写额外的地址，最多支持 6 条节点订阅。")
        source["extra_subscriptions"] = [_https(url) for url in extras]
        source["qx"] = body.get("qx")
    elif body.get("extra_subscriptions") or body.get("qx"):
        raise ValueError("QX 选项只可用于 Quantumult X。")
    # A complete profile must have an explicit fallback, even if the user
    # omitted the final rule in fragments meant for an existing profile.
    profile = dict(config, final_policy=config.get("final_policy") or "全球加速")
    _, snippets = subscriptions(profile, report=report)
    snippet = snippets[client]
    if client == "loon":
        from loon_profile import render_loon
        text = render_loon(profile, snippet, **source)
    elif client in TEXT_CLIENTS:
        from apple_profiles import render_apple
        text = render_apple(client, profile, snippet, **source)
    elif client in ("clash", "stash", "egern"):
        from yaml_profiles import render_yaml
        text = render_yaml(client, profile, snippet, **source)
    else:
        text = render_core(client, profile, snippet, report, source["nodes"])
    return {"filename": "routing-" + SNIPPETS[client], "content": text}
