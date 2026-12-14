"""Compile canonical rules for sing-box and V2Ray without external packages."""
import ipaddress
import json
import re


# V2Fly app/router/routercommon/common.proto: Domain.Type values.
# Each row describes the sing-box key, text prefix and protobuf enum.
DOMAIN_TYPES = {
    "DOMAIN": ("domain", "full:", 3),
    "DOMAIN-SUFFIX": ("domain_suffix", "domain:", 2),
    "DOMAIN-KEYWORD": ("domain_keyword", "keyword:", 0),
    "DOMAIN-WILDCARD": ("domain_regex", "regexp:", 1),
}


def _json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _varint(number):
    """Encode the unsigned lengths and prefix lengths used by the two schemas."""
    result = bytearray()
    while number >= 128:
        result.append(128 | (number & 127))
        number >>= 7
    result.append(number)
    return bytes(result)


def _field(number, payload):
    # All embedded messages, strings and bytes use protobuf wire type 2.
    return _varint((number << 3) | 2) + _varint(len(payload)) + payload


def _database(slug, records):
    # GeoSiteList and GeoIPList each contain one entry here: an uppercase
    # category name in field 1 followed by Domain or CIDR messages in field 2.
    entries = b"".join(_field(2, record) for record in records)
    return _field(1, _field(1, slug.upper().encode()) + entries)


def export(slug, rules):
    """Return a remote sing-box source, V2Ray text and native V2Fly databases."""
    by_field = {}
    lines = []
    domains = []
    networks = []
    for rule in rules:
        kind, value = rule.split(",", 1)
        if kind in ("IP-CIDR", "IP-CIDR6"):
            key = "ip_cidr"
            net = ipaddress.ip_network(value)
            # CIDR.ip = 1, CIDR.prefix = 2 (wire type 0).
            networks.append(_field(1, net.network_address.packed) + b"\x10" + _varint(net.prefixlen))
            lines.append(value)
        else:
            key, prefix, domain_type = DOMAIN_TYPES[kind]
            if kind == "DOMAIN-WILDCARD":
                pattern = re.escape(value).replace(r"\*", ".*").replace(r"\?", ".")
                value = "^" + pattern + "$"
            # Domain.type = 1 (wire type 0), Domain.value = 2.
            domains.append(b"\x08" + _varint(domain_type) + _field(2, value.encode()))
            lines.append(prefix + value)
        by_field.setdefault(key, []).append(value)

    # One headless rule per matcher makes the alternatives explicit. The
    # supported fields only need the original source schema (sing-box 1.8+).
    headless = [{key: values} for key, values in by_field.items()]
    files = {
        f"dist/singbox/{slug}.json": _json({"version": 1, "rules": headless}),
        f"dist/v2ray/{slug}.txt": "\n".join(lines) + "\n",
    }
    if domains:
        files[f"dist/v2ray/{slug}.geosite.dat"] = _database(slug, domains)
    if networks:
        files[f"dist/v2ray/{slug}.geoip.dat"] = _database(slug, networks)
    return files


def snippets(groups, base, final=""):
    """Use the enabled groups in order, after source merging and exclusions."""
    remote = []
    routes = []
    v2ray = []
    for group in groups:
        slug = group["id"]
        policy = group["policy"]
        outbound = {"DIRECT": "direct", "REJECT": "block"}.get(policy.upper(), policy)
        tag = f"chill-{slug}"
        remote.append({
            "type": "remote", "tag": tag, "format": "source",
            "url": f"{base}/singbox/{slug}.json", "update_interval": "24h",
        })
        if policy.upper() == "REJECT":
            routes.append({"rule_set": tag, "action": "reject"})
        else:
            routes.append({"rule_set": tag, "action": "route", "outbound": outbound})

        # A V2Ray field rule ANDs domain and IP conditions. Keep them in
        # distinct rules so a domain or an address alone can select the route.
        for key, category in (("domain", "geosite"), ("ip", "geoip")):
            if any(rule.startswith(key.upper()) for rule in group["rules"]):
                reference = f"ext:{slug}.{category}.dat:{slug.upper()}"
                v2ray.append({"type": "field", key: [reference], "outboundTag": outbound})

    sing_route = {"rule_set": remote, "rules": routes}
    if final:
        outbound = {"DIRECT": "direct", "REJECT": "block"}.get(final.upper(), final)
        if final.upper() == "REJECT":
            routes.append({"network": ["tcp", "udp"], "action": "reject"})
        else:
            sing_route["final"] = outbound
        v2ray.append({"type": "field", "network": "tcp,udp", "outboundTag": outbound})
    return {
        "singbox": _json({"route": sing_route}),
        "v2ray": _json({"routing": {"rules": v2ray}}),
    }
