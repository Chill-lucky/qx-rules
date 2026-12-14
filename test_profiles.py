"""End-to-end checks for the private, in-memory export path."""
import copy
import json
import unittest
from unittest.mock import patch

import server
from profiles import make_profile, URL_CLIENTS


class PrivateProfileTests(unittest.TestCase):
    def setUp(self):
        self.config = {"final_policy": "兜底分流", "groups": [
            dict(id=key, name=key, policy=policy, enabled=key != "disabled", rules=[rule])
            for key, policy, rule in [
                ("direct", "DIRECT", "DOMAIN,bank.example"),
                ("ai", "AI 专用", "DOMAIN-SUFFIX,ai.example"),
                ("us", "美国节点", "DOMAIN,cdn.example"),
                ("ads", "REJECT", "DOMAIN,ads.example"),
                ("disabled", "Other", "DOMAIN,omit.example"),
            ]
        ]}
        self.report = {"groups": copy.deepcopy(self.config["groups"])}
        self.report["groups"][1]["rules"] += ["DOMAIN,upstream.example", "IP-CIDR,192.0.2.0/24"]

    def build(self, client, nodes):
        response = make_profile(self.config, self.report,
                                dict(client=client, mode="nodes", nodes=nodes))
        return json.loads(response["content"])

    def test_private_request_cannot_change_or_publish_rules(self):
        state = {"config": self.config, "report": self.report, "revision": "r"}
        original = copy.deepcopy(state)
        url = "https://provider.example/sub?key=not-a-real-token"
        with patch.object(server, "workspace", state, create=True), \
                patch.object(server, "persist", side_effect=AssertionError), \
                patch.object(server, "publish", side_effect=AssertionError), \
                patch("compiler._download", side_effect=AssertionError):
            for client in sorted(URL_CLIENTS):
                req = dict(revision="r", client=client, mode="url", subscription=url)
                result = server.update("profile", req)
                self.assertEqual(result["content"].count(url), 1)
                self.assertIn("AI 专用", result["content"])
                self.assertNotIn("omit.example", result["content"])
                self.assertIn("routing-", result["filename"])
            self.assertEqual(server.workspace, original)

    def test_singbox_rebuilds_policy_chain_and_uses_native_outbounds(self):
        data = self.build("singbox", [
            {"type":"selector", "tag":"remove"},
            {"type":"direct", "tag":"old-direct"},
            {"type":"socks", "tag":"US #1", "server":"proxy.example", "server_port":1080},
        ])
        groups = {o["tag"]:o for o in data["outbounds"]}
        self.assertNotIn("remove", groups)
        self.assertNotIn("old-direct", groups)
        self.assertEqual(groups["AI 专用"]["default"], "美国节点")
        self.assertEqual(groups["美国节点"]["default"], "US #1")
        self.assertIn(data["route"]["final"], groups)
        self.assertEqual(data["inbounds"][0]["listen"], "127.0.0.1")
        self.assertEqual(len(data["route"]["rule_set"]), 4)
        self.assertIn("dns", data)
        for rule in data["route"]["rules"]:
            if rule["action"] == "route":
                self.assertIn(rule["outbound"], groups)

    def test_v2ray_portable_json_uses_published_inventory(self):
        data = self.build("v2ray", [
            {"protocol":"socks", "tag":"US #1", "settings":{"servers":[{"address":"proxy.example","port":1080}]}},
            {"protocol":"freedom", "tag":"old-direct"},
        ])
        self.assertIn("full:upstream.example", str(data))
        self.assertIn("192.0.2.0/24", str(data))
        self.assertNotIn("ext:", str(data))
        self.assertNotIn("omit.example", str(data))
        routing = data["routing"]
        self.assertEqual(routing["rules"][-1]["balancerTag"], "兜底分流")
        tags = {b["tag"] for b in routing["balancers"]}
        for rule in routing["rules"]:
            if "balancerTag" in rule:
                self.assertIn(rule["balancerTag"], tags)
            else:
                self.assertIn(rule["outboundTag"], {"direct", "block"})
        for inbound in data["inbounds"]:
            self.assertEqual(inbound["listen"], "127.0.0.1")

    def test_malformed_inputs_do_not_leak(self):
        for body in [
            dict(client="qx",mode="url",subscription="https://provider.example/private\n[general]"),
            dict(client="clash",mode="url",subscription="file:///private"),
            dict(client="surge",mode="url",subscription="https://raw.githubusercontent.com/a/b/main/dist/qx/a.list"),
            dict(client="loon",mode="url",subscription="https://example.org/private",nodes=["other"]),
            dict(client="singbox",mode="nodes",nodes=[{"type":"direct","tag":"private"}]),
            dict(client="v2ray",mode="url",subscription="https://provider.example/private"),
            dict(client="singbox",mode="nodes",nodes=[{"type":"socks","server":"private","server_port":0}]),
            dict(client="clash",mode="pool"),
        ]:
            with self.assertRaises(ValueError) as error:
                make_profile(self.config, self.report, body)
            self.assertNotIn("private", str(error.exception))
