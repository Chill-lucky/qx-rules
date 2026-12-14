# QX Rules · 多端分流

在 [rules.json](rules.json) 维护一份分流规则，自动生成下表中 9 种客户端和内核的规则集及配置片段。已有 QX 用户可以继续使用原来的订阅地址。`grok.list` 和 `ai.list` 指向相同内容，订阅其中一份即可。

### 接入客户端

下面的文件是配置片段。将里面的条目合并进当前配置的同名区域，保留客户端原有的节点、策略组、DNS 和兜底规则。预设将 IBKR / 嘉信设为 `DIRECT`，海外 AI 指向 `Grok`。使用其他策略组时请按本机名称调整。OpenAI / Codex 专项与海外 AI 有重叠，作为可选订阅提供。

| 客户端 | 可复制的配置片段 | 接入位置 |
| --- | --- | --- |
| Quantumult X | [qx.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/qx.conf) | 合并到 `[filter_remote]`。清单内含策略，已有的 `force-policy` 会覆盖它。 |
| Loon | [loon.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/loon.conf) | 合并到 `[Remote Rule]`，检查 `policy` 并开启资源自动更新。通配符需要 build 1008 及以上版本。 |
| Clash / Mihomo | [clash.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/clash.yaml) | 合并 `rule-providers`，将 `RULE-SET` 条目放在相关宽泛规则及 `MATCH` 之前。推荐 Mihomo 1.19.13 及以上版本。 |
| Surge | [surge.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/surge.conf) | 合并到 `[Rule]`，放在 `FINAL` 之前，刷新间隔为 24 小时。 |
| Shadowrocket | [shadowrocket.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/shadowrocket.conf) | 合并到 `[Rule]`，放在 `FINAL` 之前，并开启规则集自动更新。 |
| Stash | [stash.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/stash.yaml) | 合并 `rule-providers` 和 `rules`，保留 `classical` 和 `text` 设置，将规则放在 `MATCH` 之前。 |
| Egern | [egern.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/egern.yaml) | 将 `rule_set` 条目合并到 `rules`，放在兜底规则前。 |
| sing-box | [singbox.json](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/singbox.json) | 使用 1.11 及以上版本。合并 `route.rule_set` 和 `route.rules`，核对 `direct` 等出站标签。远程 JSON 每 24 小时刷新。 |
| V2Ray | [v2ray.json](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/v2ray.json) | 按片段中的文件名下载 [.dat 数据文件](dist/v2ray/) 到 V2Ray 资源目录。合并 `routing.rules` 并核对 `outboundTag`。 |

前 8 种客户端的域名和网段随订阅刷新生效。V2Ray 使用[本地扩展数据文件](https://www.v2fly.org/config/routing.html)，自动下载取决于所用客户端。更新文件后请重新加载内核。某个分类首次加入或移除全部域名或 IP 时，请同步检查该分类引用的 `.geosite.dat` 和 `.geoip.dat` 文件。

新增、删除、启停分类，调整优先级或更换策略组后，再次合并相应的配置片段。各客户端的本地规则也会影响匹配结果。

### 管理规则

使用 Python 3.9+、Git 和已登录仓库所有者账号的 GitHub CLI，在仓库根目录运行 `python3 server.py --open`。管理页面仅监听本机 `127.0.0.1:17863`。默认仓库为 `Chill-lucky/qx-rules`，复刻后可通过 `GITHUB_REPOSITORY` 设置自己的 `用户名/仓库名`。

1. 在「分流规则」里增删域名和 IP，或在「分类与策略」设置顺序、策略和配置片段中的分类。单独的订阅链接会一直生成，直至删除相应分类。
2. 在「上游与排除」按需启用公开 GitHub Raw 清单。支持纯域名、CIDR、两列规则、QX 清单及每行一条的简单 `payload` 列表。纯域名按完整域名匹配，`+.` 前缀按域名后缀匹配。排除项按规则类型与内容精确匹配，适用于合并后的清单。
3. 「保存草稿」只写入本机。检查「变更记录」和「规则检查」，再点「发布到 GitHub」。发布会将规则源、上游链接和九端产物一同写入公开仓库，只适合放可公开的内容。
4. 在「订阅配置」按客户端复制片段或单条链接。需要载入其他设备发布的版本时，使用顶部的同步按钮。

[GitHub Actions](https://github.com/Chill-lucky/qx-rules/actions/workflows/rules.yml) 在规则源变动时构建，每天北京时间 06:17 另有一次定时任务，拉取已启用的上游。若上游不可用、内容无法识别或分类为空，构建会停止并保留上次发布的清单。可以通过 [变更报告](dist/report.json) 和 [提交历史](https://github.com/Chill-lucky/qx-rules/commits/main/) 核对增删。需要手工维护时请编辑 `rules.json`，构建会重新生成 `dist/` 和根目录下的兼容订阅。

## 早期 QX 订阅说明

## IBKR / thinkorswim direct routing

Subscription URL:

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/ibkr-trading.list
```

This list is optimized for mainland China users who want IBKR / thinkorswim / Schwab related traffic to bypass proxy rules.

Policy used by this list:

- `DIRECT`

## OpenAI Codex / ChatGPT / Gemini proxy routing

Subscription URL:

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/openai-codex.list
```

Recommended Quantumult X `[filter_remote]` entry:

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/openai-codex.list, tag=🤖 OpenAI & Gemini, force-policy=OpenAI, update-interval=86400, opt-parser=true, enabled=true
```

This list keeps Codex model streaming, secure WebSocket traffic, authentication,
static assets, uploads, Google Gemini, and required shared dependencies on the
same proxy path.
It is intended for profiles that already define an `OpenAI` policy group.
It includes OpenAI's current published network destinations plus dedicated
legacy, CAPTCHA, CDN, asset, and LiveKit compatibility hosts. It intentionally
excludes volatile IP/ASN rules and broad shared-service suffixes that could
reroute unrelated apps.

This list can replace existing generic OpenAI and Gemini remote filters. After
updating remote resources, disable the old filters, restart ChatGPT/Codex and
Gemini, and verify sign-in, model streaming, file uploads, and voice before
removing the old entries.

Policy used by this list:

- `OpenAI`

## International AI proxy routing

The `ai.list` subscription covers Grok, ChatGPT, Codex, Claude, Gemini,
NotebookLM, Microsoft Copilot, GitHub Copilot, Cursor, Perplexity, and other
international AI services for search, coding, media generation, and model APIs.

Recommended Quantumult X `[filter_remote]` entry

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/ai.list, tag=海外 AI, force-policy=Grok, update-interval=86400, enabled=true
```

The default policy is `Grok`. Set `force-policy` to your AI policy name to use
another group. If `openai-codex.list` or another overlapping subscription is
enabled, assign the same policy to both resources or disable the duplicate.

The list matches shared cloud services by product host or service pattern. It
covers the Grok subdomain on X and keeps general X/Twitter traffic outside
this subscription. Review Quantumult X's request log for any feature that
also connects to a shared sign-in or asset domain.

Sources include [ddgksf2013's AI rules](https://ddgksf2013.top/filter/Ai.yaml) and
the provider documentation linked in `ai.list`.

The previous [`grok.list`](grok.list) URL mirrors `ai.list` for existing subscribers.
