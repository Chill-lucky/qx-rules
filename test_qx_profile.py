"""Offline tests for QX import constraints, policy graphs and private inputs."""
import re
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import build
from profiles import make_profile


def sections(text):
    parts = {}
    for row in text.splitlines():
        if not row or row.startswith("#"):
            continue
        if row.startswith("["):
            key = row[1:-1]
            if key in parts:
                raise AssertionError("duplicate section")
            parts[key] = []
        else:
            parts[key].append(row)
    return parts


class QXProfileTests(unittest.TestCase):
    def setUp(self):
        # A user's edits to the live rules must not invalidate fixed fixtures.
        self.config = {"final_policy": "兜底分流", "groups": [
            dict(id=slug, name=name, policy=policy, enabled=True, rules=["DOMAIN,example.test"])
            for slug, name, policy in [
                ("ibkr-trading", "IBKR", "DIRECT"), ("adblock", "去广告", "REJECT"),
                ("ai-openai", "OpenAI", "AI 专用"), ("ai-google", "Google AI", "AI 专用"),
                ("ai-perplexity", "Perplexity", "AI 专用"), ("telegram", "Telegram", "全球加速"),
                ("github", "GitHub", "美国节点"), ("china-ip", "国内网段", "DIRECT"),
            ]
        ]}
        self.report = {"groups": self.config["groups"]}
        self.active = [g for g in self.config["groups"] if g["enabled"]]
        self.url = "https://nodes.example/sub?token=test-only"

    def export(self, mode="later", **extra):
        body = dict(client="qx", mode=mode, **extra)
        return make_profile(self.config, self.report, body)["content"]

    def check_profile(self, text):
        parts = sections(text)
        self.assertEqual(set(parts), {"general", "dns", "policy", "server_local", "server_remote",
                                      "filter_remote", "filter_local"})
        general = dict(row.split(" = ", 1) for row in parts["general"])
        # Regression: the previous HTTPS server_check_url failed import on line 2.
        for key in ("server_check_url", "network_check_url"):
            probe = urlsplit(general[key])
            self.assertEqual(probe.scheme, "http")
            self.assertTrue(probe.hostname)
        self.assertTrue(0 < int(general["server_check_timeout"]) <= 5000)
        self.assertNotIn("server_check_url", "".join(parts["server_local"]))
        for row in parts["server_remote"] + parts["filter_remote"]:
            self.assertTrue(row.startswith("https://"))
        self.assertEqual(len(parts["filter_remote"]), len(self.active))
        self.assertEqual(sum(r.startswith("final,") for r in parts["filter_local"]), 1)
        final = self.config.get("final_policy") or "全球加速"
        self.assertEqual(parts["filter_local"][-1], "final," + final)

        # References are emitted in dependency order. Resolving only earlier
        # groups also rules out cycles and self-references.
        targets = {"proxy", "direct", "reject", "reject-drop"}
        nodes = {re.search(r"tag=([^,]+)", row)[1] for row in parts["server_local"]}
        for row in parts["policy"]:
            kind, data = row.split(" = ", 1)
            name, *items = data.split(", ")
            self.assertNotIn(name.lower(), targets)
            self.assertNotIn(name, nodes)
            self.assertIn(kind, {"static", "url-latency-benchmark", "available"})
            members = [item for item in items if "=" not in item]
            attrs = dict(item.split("=", 1) for item in items if "=" in item)
            self.assertTrue(members or attrs.get("server-tag-regex"))
            if "server-tag-regex" in attrs:
                re.compile(attrs["server-tag-regex"])
            if kind == "url-latency-benchmark":
                self.assertGreaterEqual(int(attrs["check-interval"]), 600)
            for m in members:
                self.assertTrue(m in nodes or (kind == "static" and m.lower() in targets), (name, m))
            targets.add(name.lower())
        for group, row in zip(self.active, parts["filter_remote"]):
            self.assertIn("/dist/qx/" + group["id"] + ".list,", row)
            self.assertIn("opt-parser=false", row)
            opts = dict(item.split("=", 1) for item in row.split(", ")[1:])
            self.assertIn(opts.get("force-policy", group["policy"]).lower(), targets)
        self.assertIn(final.lower(), targets)
        return parts

    def test_private_link_and_public_profiles(self):
        for routes in ("shared", "common", "all"):
            for mode, params in [
                ("later", {}),
                ("url", dict(subscription=self.url)),
                ("nodes", dict(nodes=[
                    "http=test.example:443, over-tls=true, server_check_url=https://bad.example, tag=US01",
                    "socks5=test.example:1080, tag=HK 01",
                ])),
            ]:
                with self.subTest(routes=routes, mode=mode):
                    text = self.export(mode, qx={"routes": routes}, **params)
                    parts = self.check_profile(text)
                    self.assertNotIn("bad.example", text)
                    self.assertNotIn("resource_parser_url", text)
                    if mode == "later":
                        self.assertEqual(parts["server_local"] + parts["server_remote"], [])
                    if mode == "nodes":
                        self.assertIn("over-tls=true, tag=US01", text)
                        self.assertNotIn("server-tag-regex", text)
                    if routes == "shared":
                        self.assertNotIn("force-policy=", text)
                    else:
                        self.assertIn("static = 广告开关, reject, direct", text)
                        self.assertIn("static = ChatGPT, AI 专用,", text)
                        self.assertIn("force-policy=Telegram,", text)
                        for row in parts["filter_remote"]:
                            if "ibkr-trading.list" in row or "china-ip.list" in row:
                                self.assertNotIn("force-policy", row)
                        if routes == "all":
                            self.assertIn("force-policy=Perplexity,", text)
                        else:
                            self.assertNotIn("force-policy=Perplexity,", text)

    def test_regions_and_quota_notices(self):
        rows = sections(self.export())["policy"]
        for name, sample in [("美国候选", "US01"), ("日本节点", "JP 07"), ("香港节点", "HK01"),
                             ("新加坡节点", "SG-B"), ("台湾节点", "台北 2")]:
            row = next(r for r in rows if r.startswith("url-latency-benchmark = " + name + ","))
            regex = row.split("server-tag-regex=")[1].split(",")[0]
            self.assertRegex(sample, regex)
            self.assertNotRegex("剩余流量 " + sample, regex)
            self.assertNotRegex("Russia 1", regex)
        self.assertIn("static = 美国节点, 自动选择", self.export("nodes", nodes=["http=a.test:80, tag=JP01"]))

    def test_opt_in_parser_and_dns(self):
        other = ["https://example.org/" + str(i) for i in range(5)]
        text = self.export("url", subscription=self.url, extra_subscriptions=other,
                           qx=dict(icons=False, quic=True, parser=True, dns="doh"))
        parts = self.check_profile(text)
        self.assertIn("resource_parser_url = https://raw.githubusercontent.com/KOP-XIAO/", text)
        self.assertEqual(sum("opt-parser=true" in s for s in parts["server_remote"]), 6)
        self.assertIn("udp_drop_list = QUIC", text)
        self.assertIn("doh-server = https://", text)
        self.assertIn("server = /*.lan/system", text)
        self.assertNotIn("Koolson/", text)
        self.assertNotIn("223.5.5.5", text)
        self.assertNotIn("223.5.5.5", self.export(qx=dict(dns="system")))
        for url in [self.url] + other:
            self.assertEqual(text.count(url), 1)

    def test_bad_options_and_unsafe_sources(self):
        for options in [
            dict(qx={"routes": "invalid"}), dict(qx={"icons": 1}), dict(qx={"url": self.url}),
            dict(extra_subscriptions=[self.url]), dict(extra_subscriptions=["http://private.example"]),
            dict(extra_subscriptions=["https://example.org/test"] * 6),
            dict(extra_subscriptions=["https://example.org/test, opt-parser=true"]),
        ]:
            with self.assertRaises(ValueError) as ctx:
                self.export("url", subscription=self.url, **options)
            self.assertNotIn("test-only", str(ctx.exception))
        with self.assertRaises(ValueError):
            self.export(qx={"parser": True})
        with self.assertRaises(ValueError):
            self.export("later", subscription=self.url)

    def test_private_settings_do_not_enter_public_build(self):
        self.export("url", subscription=self.url, qx=dict(parser=True, routes="all"))
        with patch("build.build", return_value=({}, {"groups": [], "warnings": [], "conflicts": []})):
            files, _ = build.render(self.config)
        for name, mode in [("qx", "shared"), ("qx-services", "common")]:
            data = files[f"dist/profiles/{name}.conf"]
            self.assertEqual(data, self.export(qx={"routes": mode}))
            self.assertNotIn(self.url, data)
            self.assertNotIn("resource_parser_url", data)
            self.assertNotIn("[mitm]", data)

    def test_workbench_edits_and_builtin_policies(self):
        self.config["groups"][0]["policy"] = "PROXY"
        self.config["groups"][1]["enabled"] = False
        self.config["groups"][2]["policy"] = "ChatGPT"
        self.active = [g for g in self.config["groups"] if g["enabled"]]
        text = self.export(qx={"routes": "common"})
        self.check_profile(text)
        self.assertNotIn("static = PROXY,", text)
        self.assertNotIn("广告开关", text)
        self.assertIn("static = ChatGPT分流, ChatGPT,", text)
