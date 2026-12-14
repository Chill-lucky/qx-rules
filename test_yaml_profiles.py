"""In-memory profile tests. No node list is downloaded or written to disk."""
import json
import unittest

from build import subscriptions
from yaml_profiles import render_yaml


def groups(text, client):
    key = "policy_groups" if client == "egern" else "proxy-groups"
    chunk = text.split("\n" + key + ":\n", 1)[1].split("\n\n", 1)[0]
    rows = [json.loads(line.removeprefix("  - ")) for line in chunk.splitlines()]
    if client == "egern":
        rows = [next(iter(row.values())) for row in rows]
    return {row["name"]: row for row in rows}


class YamlProfileTests(unittest.TestCase):
    clients = ("clash", "stash", "egern")

    def setUp(self):
        self.config = {"final_policy": "兜底分流", "groups": [
            {"id": f"group-{i}", "name": f"group-{i}", "policy": policy,
             "enabled": True, "rules": [f"DOMAIN,host{i}.example.org"]}
            for i, policy in enumerate(("DIRECT", "REJECT", "AI 专用", "美国节点", "自定义出口"))
        ]}
        self.nodes = [{"name": name, "type": "trojan", "server": "proxy.example.org",
                       "password": "001 # test\nthis-is-data: true", "port": 443}
                      for name in ("JP 01", "US 02")]

    def profile(self, client, **kwargs):
        snippet = subscriptions(self.config, "demo/rules")[1][client]
        return render_yaml(client, self.config, snippet, **kwargs)

    def test_subscription_included_once_with_unique_fallback(self):
        url = 'https://example.org/provider?key=123&fmt=test#abc'
        for client in self.clients:
            with self.subTest(client=client):
                text = self.profile(client, subscription=url)
                self.assertEqual(text.count(url), 1)
                self.assertIn("\ndns:\n", text)
                self.assertNotIn("external-controller", text)
                self.assertEqual(text.count("  - default:" if client == "egern" else "MATCH,"), 1)
                self.assertIn("group-4", text)
                data = groups(text, client)
                key = "policies" if client == "egern" else "proxies"
                self.assertEqual(data["AI 专用"][key][0], "美国节点")
                self.assertEqual(data["兜底分流"][key][0], "全球加速")
                self.assertEqual(data["自定义出口"][key][0], "全球加速")
                for g in data.values():
                    for target in g.get(key, []):
                        self.assertIn(target, data)
                self.assertNotIn("DIRECT", data)
                self.assertNotIn("REJECT", data)

    def test_native_proxies_keep_user_data_separate_from_sections(self):
        for client in self.clients:
            with self.subTest(client=client):
                nodes = self.nodes
                if client == "egern":
                    nodes = [{"trojan": {k: v for k, v in n.items() if k != "type"}} for n in nodes]
                text = self.profile(client, nodes=nodes)
                body = text.split("\nproxies:\n", 1)[1].split("\n\n", 1)[0]
                self.assertEqual([json.loads(line[4:]) for line in body.splitlines()], nodes)
                self.assertNotIn("\nthis-is-data:", text)
                if client != "egern":
                    self.assertEqual(groups(text, client)["美国节点"]["proxies"], ["US 02", "JP 01"])
                    only_jp = self.profile(client, nodes=nodes[:1])
                    self.assertEqual(groups(only_jp, client)["美国节点"]["proxies"], ["JP 01"])

    def test_default_when_fragment_has_no_fallback(self):
        self.config["final_policy"] = ""
        for client in self.clients:
            text = self.profile(client, subscription="https://example.org/nodes")
            self.assertEqual(text.count("  - default:" if client == "egern" else "MATCH,"), 1)
            self.assertIn("全球加速", text.strip().splitlines()[-1])

    def test_bad_inputs_fail_without_disclosing_private_fields(self):
        bad = [{"nodes": []}, {"subscription": "file:///tmp/x"},
               {"subscription": "https://example.org/secret\nmore"},
               {"nodes": self.nodes, "subscription": "https://example.org/secret"},
               {"nodes": self.nodes * 2}, {"nodes": [dict(self.nodes[0], name="AI 专用")]},
               {"nodes": [dict(self.nodes[0], port=0)]}, {"nodes": [dict(self.nodes[0], password="")]}]
        for kwargs in bad:
            with self.assertRaises(ValueError) as caught:
                self.profile("clash", **kwargs)
            self.assertNotIn("secret", str(caught.exception))
            self.assertNotIn("001 #", str(caught.exception))
        with self.assertRaises(ValueError):
            self.profile("egern", nodes=self.nodes)
