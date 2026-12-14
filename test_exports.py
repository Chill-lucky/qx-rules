"""Offline regression checks for the nine client exports."""
import ipaddress
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from build import FORMATS, SNIPPETS, render, write_files


def group(slug, policy, rules, enabled=True):
    return dict(id=slug, name=slug, policy=policy, rules=rules, enabled=enabled)


class ExportTests(unittest.TestCase):
    def setUp(self):
        # Ignore comments on previously published subscriptions.
        legacy = patch("compiler._legacy_text", return_value="# fixture\n")
        legacy.start()
        self.addCleanup(legacy.stop)
        self.mixed = [
            "DOMAIN,app.example.org", "DOMAIN-SUFFIX,example.net", "DOMAIN-KEYWORD,true",
            "DOMAIN-WILDCARD,*.v?.example.com", "IP-CIDR,192.0.2.0/24", "IP-CIDR6,2001:db8::/32",
        ]
        self.config = {"groups": [
            group("ai", "DIRECT", ["DOMAIN,one.example.org"]),
            group("openai-codex", "Optional", ["DOMAIN,two.example.org"], enabled=False),
            group("ibkr-trading", "REJECT", ["IP-CIDR,198.51.100.0/24"]),
            group("mixed", "Test", self.mixed),
        ]}
        self.files, self.report = render(self.config, repo="demo/rules")

    def test_group_links_and_priority(self):
        clients = {"qx", "clash", "loon", "surge", "shadowrocket", "stash", "egern", "singbox", "v2ray"}
        self.assertEqual(set(FORMATS), clients)
        for client, extension in FORMATS.items():
            with self.subTest(client=client):
                snippet = self.files["dist/snippets/" + SNIPPETS[client]]
                positions = []
                for item in self.config["groups"]:
                    slug = item["id"]
                    path = f"dist/{client}/{slug}.{extension}"
                    self.assertIn(path, self.files)
                    ref = f"https://raw.githubusercontent.com/demo/rules/main/{path}"
                    if client == "v2ray":
                        ref = f"ext:{slug}."
                    if item["enabled"]:
                        positions.append(snippet.index(ref))
                    else:
                        self.assertNotIn(ref, snippet)
                self.assertEqual(positions, sorted(positions))

    def test_mixed_rule_syntax(self):
        for client in ("loon", "surge", "stash"):
            self.assertEqual(self.files[f"dist/{client}/mixed.list"].splitlines(), self.mixed)
        self.assertIn("IP-CIDR,2001:db8::/32", self.files["dist/shadowrocket/mixed.list"])
        self.assertIn("IP6-CIDR,2001:db8::/32,Test", self.files["dist/qx/mixed.list"])
        self.assertIn("HOST-WILDCARD,*.v?.example.com,Test", self.files["dist/qx/mixed.list"])
        self.assertIn("'DOMAIN-WILDCARD,*.v?.example.com'", self.files["dist/clash/mixed.yaml"])
        self.assertIn("domain_keyword_set:\n  - 'true'", self.files["dist/egern/mixed.yaml"])
        self.assertIn("ip_cidr6_set:\n  - '2001:db8::/32'", self.files["dist/egern/mixed.yaml"])
        rules = json.loads(self.files["dist/singbox/mixed.json"])["rules"]
        self.assertIn({"ip_cidr": ["192.0.2.0/24", "2001:db8::/32"]}, rules)
        self.assertIn({"domain_regex": [r"^.*\.v.\.example\.com$"]}, rules)

    def test_v2ray_separate_domain_and_ip_conditions(self):
        routes = json.loads(self.files["dist/snippets/v2ray.json"])["routing"]["rules"]
        self.assertEqual([r["outboundTag"] for r in routes], ["direct", "block", "Test", "Test"])
        self.assertEqual(routes[2]["domain"], ["ext:mixed.geosite.dat:MIXED"])
        self.assertEqual(routes[3]["ip"], ["ext:mixed.geoip.dat:MIXED"])
        for route in routes:
            self.assertNotEqual("domain" in route, "ip" in route)
            ref, = route.get("ip") or route["domain"]
            _, name, tag = ref.split(":")
            self.assertIn(tag.encode(), self.files["dist/v2ray/" + name])
        domains = [(3, b"app.example.org"), (2, b"example.net"), (0, b"true"),
                   (1, rb"^.*\.v.\.example\.com$")]
        for kind, value in domains:
            # The short synthetic protobuf records all use one-byte lengths.
            record = bytes([0x08, kind, 0x12, len(value)]) + value
            self.assertIn(record, self.files["dist/v2ray/mixed.geosite.dat"])
        for address, prefix in (("192.0.2.0", 24), ("2001:db8::", 32)):
            record = ipaddress.ip_address(address).packed + bytes([0x10, prefix])
            self.assertIn(record, self.files["dist/v2ray/mixed.geoip.dat"])

    def test_stale_files_when_group_changes_or_disappears(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_files(folder, self.files)
            self.config["groups"][-1]["rules"] = self.mixed[:1]
            domain_only, report = render(self.config, self.report)
            write_files(folder, domain_only)
            self.assertFalse((folder / "dist/v2ray/mixed.geoip.dat").exists())
            self.assertTrue((folder / "dist/v2ray/mixed.geosite.dat").exists())
            self.config["groups"].pop()
            remaining, _ = render(self.config, report)
            write_files(folder, remaining)
            self.assertFalse(list(folder.rglob("mixed.*")))
