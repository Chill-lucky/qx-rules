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
            group("ai-openai", "DIRECT", ["DOMAIN,one.example.org"]),
            group("optional", "Optional", ["DOMAIN,two.example.org"], enabled=False),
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

    def test_vendor_policies_can_change_independently(self):
        self.config["groups"].extend([
            group("ai-alpha", "AI 专用", ["DOMAIN,alpha.example.com"]),
            group("ai-beta", "AI 专用", ["DOMAIN,beta.example.com"]),
        ])
        initial, report = render(self.config)
        self.config["groups"][-1]["policy"] = "Other"
        updated, _ = render(self.config, report)
        for client, extension in FORMATS.items():
            left = f"dist/{client}/ai-alpha.{extension}"
            right = f"dist/{client}/ai-beta.{extension}"
            self.assertEqual(initial[left], updated[left])
            self.assertNotIn("beta.example.com", initial[left])
            self.assertNotIn("alpha.example.com", initial[right])
            snippet = updated["dist/snippets/" + SNIPPETS[client]]
            self.assertIn("ai-alpha", snippet)
            self.assertIn("ai-beta", snippet)
            if client == "qx":
                self.assertIn(",Other", updated[right])
            else:
                self.assertIn("AI 专用", snippet)
                self.assertIn("Other", snippet)

    def test_fallback_and_priority(self):
        self.config["final_policy"] = "兜底分流"
        self.config["groups"].append(group("general", "Test", ["DOMAIN-SUFFIX,example.org"]))
        files, report = render(self.config)
        self.assertTrue(all(c["ordered"] for c in report["conflicts"]))
        def snippet(key):
            return files["dist/snippets/" + SNIPPETS[key]]
        for key in SNIPPETS:
            self.assertEqual(snippet(key).count("兜底分流"), 1, key)
        self.assertTrue(snippet("qx").endswith("[filter_local]\nfinal,兜底分流\n"))
        self.assertTrue(snippet("clash").endswith("'MATCH,兜底分流'\n"))
        self.assertEqual(json.loads(snippet("singbox"))["route"]["final"], "兜底分流")
        self.assertEqual(json.loads(snippet("v2ray"))["routing"]["rules"][-1]["network"], "tcp,udp")
        self.config["groups"].insert(0, self.config["groups"].pop())
        _, report = render(self.config)
        self.assertTrue(any(not c["ordered"] for c in report["conflicts"]))

    @patch("compiler._download", return_value="149.154.160.0/20\n2001:b28:f23d::/48\n")
    def test_official_cidrs_and_same_policy_deduplication(self, download):
        tg = group("telegram", "Test", ["DOMAIN,web.telegram.org", "DOMAIN-SUFFIX,telegram.org"])
        source = dict(url="https://core.telegram.org/resources/cidr.txt", enabled=True)
        tg["sources"] = [source]
        self.config["groups"].append(tg)
        files, report = render(self.config)
        self.assertEqual(report["groups"][-1]["count"], 3)
        self.assertIn("dist/v2ray/telegram.geoip.dat", files)
        download.return_value = "149.154.160.0/20\n"
        with self.assertRaises(ValueError):
            render(self.config)
        source["url"] += "?extra=1"
        with self.assertRaises(ValueError):
            render(self.config)
        self.assertEqual(download.call_count, 2)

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
