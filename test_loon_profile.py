"""Offline Loon profile checks. Only synthetic nodes and URLs are used."""
import unittest

from loon_profile import render_loon


def example(policies, final="兜底分流"):
    groups = [dict(id=str(i), policy=p, enabled=True) for i, p in enumerate(policies)]
    lines = ["[Remote Rule]"] + [
        f"https://example.org/{i}.list, policy={p}, tag=测试{i}, enabled=true"
        for i, p in enumerate(policies)
    ]
    if final:
        lines += ["", "[Rule]", f"FINAL,{final}"]
    return {"groups": groups, "final_policy": final}, "\n".join(lines) + "\n"


class LoonProfileTests(unittest.TestCase):
    def setUp(self):
        self.inputs = example(["DIRECT", "REJECT", "AI 专用", "AI 专用", "美国节点", "国际媒体", "全球加速"])
        self.url = "https://example.org/subscribe?client=loon&token=synthetic"
        self.node = 'US-01 = Trojan,node.example.com,443,"test,x",sni=node.example.com,udp=true'

    def test_subscription_and_rules(self):
        data = render_loon(*self.inputs, subscription=self.url)
        self.assertIn("dns-server = system", data)
        self.assertIn("节点订阅 = " + self.url + ",parser-enabled=false", data)
        self.assertIn("美国候选 = NameRegex,节点订阅,", data)
        self.assertIn("美国节点 = fallback,美国候选,自动选择,", data)
        self.assertIn("AI 专用 = select,美国节点,", data)
        self.assertEqual(data.count("AI 专用 = "), 1)
        self.assertIn("兜底分流 = select,全球加速,", data)
        self.assertNotIn("\nREJECT =", data)
        self.assertNotIn("\nDIRECT =", data)
        self.assertTrue(data.endswith(self.inputs[1]))
        self.assertEqual(data.count("FINAL,"), 1)

    def test_local_provider(self):
        node = '台北 01 = Shadowsocks,192.0.2.1,443,aes-128-gcm,"test",udp=true'
        text = f"[Proxy]\n# ignore\n{self.node}\n{node}\n"
        data = render_loon(*self.inputs, nodes=text)
        self.assertIn(self.node, data)
        self.assertIn(node, data)
        self.assertIn("美国节点 = url-test,US-01,", data)
        self.assertIn("台湾节点 = url-test,台北 01,", data)
        self.assertIn("国际媒体 = select,全球加速,", data)
        self.assertNotIn("NameRegex", data)

    def test_custom_policy_with_no_us_match(self):
        cfg, snippet = example(["自选媒体", "AI 专用", "新策略"], "")
        cfg["groups"].append({"id": "optional", "policy": "忽略", "enabled": False})
        data = render_loon(cfg, snippet, nodes=[self.node.replace("US-01", "Europe")])
        self.assertIn("未找到美国节点", data)
        self.assertIn("美国节点 = select,自动选择,Europe", data)
        self.assertIn("自选媒体 = select,自动选择,", data)
        self.assertIn("新策略 = select,自动选择,", data)
        self.assertNotIn("忽略", data)
        self.assertTrue(data.endswith("FINAL,自动选择\n"))

    def test_conflicts_and_private_errors(self):
        for value in [
            {}, {"subscription": self.url, "nodes": [self.node]},
            {"subscription": "http://example.org/synthetic"}, {"subscription": self.url + "\n[Script]"},
            {"subscription": self.url + ",parser-enabled=true"}, {"nodes": ["[Script]"]},
            {"nodes": [self.node, self.node]}, {"nodes": [self.node.replace("US-01", "AI 专用")]},
            {"nodes": [self.node.replace("US-01", "自动选择")]}, {"nodes": ["not-a-node"]},
            {"nodes": [self.node + "\n[Script]"]}, {"nodes": [self.node.replace("443", "99999")]},
        ]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as err:
                    render_loon(*self.inputs, **value)
                self.assertNotIn("synthetic", str(err.exception))
                self.assertNotIn("node.example.com", str(err.exception))

    def test_mismatched_sections(self):
        config, src = self.inputs
        for bad in [src + "[Script]", src.replace("policy=美国节点", "policy=错误"), src + "FINAL,DIRECT\n"]:
            with self.assertRaises(ValueError):
                render_loon(config, bad, subscription=self.url)
