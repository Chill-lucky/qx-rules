"""No network or personal profile is required to validate generated sections."""
import unittest

from apple_profiles import render_apple
from build import subscriptions


class AppleProfileTests(unittest.TestCase):
    def setUp(self):
        self.cfg = {"final_policy": "兜底分流", "groups": [
            dict(id=key, name=key, policy=policy, enabled=key != "disabled",
                 rules=["DOMAIN,example.test"])
            for key, policy in [("direct", "DIRECT"), ("ads", "REJECT"),
                                ("ai-openai", "AI 专用"), ("ai-google", "AI 专用"),
                                ("media", "国际媒体"), ("us", "美国节点"),
                                ("team", "自定义出口"), ("disabled", "未启用")]
        ]}
        self.sub = "https://subscription.example.test/feed?token=private&format=native"

    def render(self, client, **sources):
        _, snippets = subscriptions(self.cfg, repo="demo/rules")
        return render_apple(client, self.cfg, snippets[client], **sources)

    def test_standalone_from_static_nodes(self):
        for client in ("qx", "surge", "shadowrocket"):
            with self.subTest(client=client):
                nodes = (["http=a.example.test:443, over-tls=true, tag=HK 01",
                          "http=b.example.test:443, over-tls=true, tag=US 01"]
                         if client == "qx" else
                         ["HK 01 = https, a.example.test, 443", "US 01 = https, b.example.test, 443"])
                text = self.render(client, nodes=nodes)
                for node in nodes:
                    self.assertEqual(text.count(node), 1)
                self.assertIn("223.5.5.5", text)
                self.assertIn("119.29.29.29", text)
                self.assertEqual(text.count("https://raw.githubusercontent.com/demo/rules/"), 7)
                self.assertLess(text.index("/ai-openai."), text.index("/ai-google."))
                self.assertNotIn("未启用", text)
                self.assertNotIn("[MITM]", text.upper())
                self.assertEqual(text.lower().count("final,兜底分流"), 1)
                for name, first in [("美国节点", "US 01"), ("AI 专用", "美国节点"),
                                    ("国际媒体", "全球加速"), ("兜底分流", "全球加速"),
                                    ("自定义出口", "全球加速")]:
                    prefix = f"static = {name}" if client == "qx" else f"{name} = select"
                    self.assertEqual(text.count(f"{prefix}, {first}"), 1)

    def test_native_subscription(self):
        qx = self.render("qx", subscription=self.sub)
        self.assertIn("[server_remote]\n"+self.sub+", tag=节点订阅", qx)
        self.assertIn("url-latency-benchmark = 自动选择, server-tag-regex=", qx)
        self.assertIn("available = 故障转移, server-tag-regex=", qx)
        self.assertNotIn("resource-tag-regex=", qx)
        self.assertIn("[filter_local]\nfinal,兜底分流", qx)
        surge = self.render("surge", subscription=self.sub)
        self.assertIn("policy-path="+self.sub, surge)
        self.assertIn("include-other-group=全部节点", surge)
        self.assertIn("allow-wifi-access = false", surge)
        for result in (qx, surge):
            self.assertEqual(result.count(self.sub), 1)
            self.assertIn("美国候选", result)
            self.assertNotIn("skip-cert-verify=true", result)
        sr = self.render("shadowrocket")
        self.assertIn("全部节点 = select, PROXY", sr)
        with self.assertRaises(ValueError):
            self.render("shadowrocket", subscription=self.sub)

    def test_fallback_without_us_match_or_explicit_final(self):
        self.cfg["final_policy"] = ""
        for client in ("qx", "surge", "shadowrocket"):
            node = "http=a.test:80, tag=JP" if client == "qx" else "JP = http, a.test, 80"
            text = self.render(client, nodes=[node])
            self.assertIn("未识别出美国节点", text)
            self.assertTrue(text.lower().endswith("final,全球加速\n"))

    def test_malformed_input_does_not_leak_credentials(self):
        for client, cases in [
            ("qx", [{}, {"subscription": self.sub+", tag=override"},
                    {"subscription": self.sub+"\n[mitm]"}, {"subscription": "http://invalid.test"},
                    {"nodes": ["http=example.test:443"]},
                    {"nodes": ["http=example.test:443, tag=AI 专用"]}]),
            ("surge", [{"nodes": ["US = ss,example.test,443,password=private\n[Rule]"]},
                       {"subscription": self.sub, "nodes": ["A = http, a.test, 80"]},
                       {"nodes": ["A = http, a.test, 80", "a = http, b.test, 90"]}]),
            ("shadowrocket", [{"nodes": ["US = socks5,example.test,99999"]},
                              {"nodes": ["[General]"]}]),
        ]:
            for case in cases:
                with self.assertRaises(ValueError) as caught:
                    self.render(client, **case)
                self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
