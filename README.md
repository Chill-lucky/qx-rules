# 多端分流规则

在 [rules.json](rules.json) 统一维护分类、策略与上游。九种客户端及内核共用这套规则。需要从头配置时，用本机工作台生成完整文件。已有节点、策略组和 DNS 时，也可以只合并[分流片段](dist/snippets/)。[最近变更](dist/report.json) · [自动构建](https://github.com/Chill-lucky/qx-rules/actions/workflows/rules.yml)

## Quantumult X 懒人配置

复制下表中的链接，通过 QX 的「配置文件」从 URL 下载，导入后添加自己的节点订阅，刷新节点和分流资源，再使用规则分流模式。两份公开版都不含节点、密码、第三方解析脚本或证书。导入整份配置会替换当前设置，请先备份。

| 版本 | 适合的使用方式 |
| --- | --- |
| [跟随工作台](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/profiles/qx.conf) | 使用各分类的远程策略，适合多端集中维护。 |
| [常用服务独立](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/profiles/qx-services.conf) | ChatGPT、Claude、Gemini、Telegram、Google、YouTube、GitHub 和媒体刮削各有独立选择器。默认沿用工作台生成时的策略，可在 QX 中单独改出口。「广告开关」默认拦截，可临时改为直连排查误拦。 |

两版都支持手动选择、自动测速和故障转移，按香港、台湾、日本、新加坡、美国五个地区筛选节点。自动选择在使用时按 600 秒间隔测速，容差为 80 毫秒。故障转移按顺序取可用节点。地区依据节点名称识别。AI 默认优先美国节点，如果订阅没有匹配项，请在「美国节点」组选择「自动选择」或「全部节点」。本地节点按导出时的名称分组，缺少的地区不生成空测速组。

**带节点导出**　打开[本机工作台](http://127.0.0.1:17863/#profiles)，选择 Quantumult X。可以填写 1 至 6 条 HTTPS 节点订阅，或提供原生节点，再点「下载完整配置」。也可选择「稍后添加」。在「服务分组」里选择「全部 AI 与常用服务独立」，可为每家 AI 服务单独选节点。独立模式用 `force-policy` 绑定相应服务，规则内容随远程订阅更新，工作台调整这些策略后需要重新生成完整配置。去广告只拦截匹配的域名，不安装证书或启用 HTTPS 解密。

**网络设置**　默认保留系统 DNS，增加两个公共 DNS。可在导出时改用 DoH 或只用系统 DNS。局域网域名交给系统解析，保留 SSDP 投屏发现。禁用 QUIC 和第三方订阅解析默认都关闭。原生节点行中的独立测速参数统一移除，继承全局设置。遇到旧版第 2 行 `malformed server check URL`，重新导出或改用 `server_check_url = http://www.gstatic.com/generate_204`。HTTP 仅用于网络探测和节点测速，节点订阅及分流资源使用 HTTPS。

**参考和依赖**　配置结构参照 [QX 官方示例](https://github.com/crossutility/Quantumult-X/blob/master/sample.conf)、[墨鱼](https://github.com/ddgksf2013/ddgksf2013)、[Orz-3](https://github.com/Orz-3/QuantumultX/blob/master/Orz-3.conf) 和 [Repcz](https://github.com/Repcz/Tool/blob/X/QuantumultX/QuantumultX.conf)。图标来自 [Koolson/Qure](https://github.com/Koolson/Qure)，可关闭。需要转换非原生节点订阅时，可在本机导出时启用 [KOP-XIAO 资源解析器](https://github.com/KOP-XIAO/QuantumultX/blob/c89e7dc772d1dae4197a3991a33da16877a4045c/Scripts/resource-parser.js)。脚本会在 QX 中接触订阅内容，仅在信任该版本时启用。

## 直接生成完整配置

1. 在项目根目录运行 `python3 server.py --open`，进入[完整配置](http://127.0.0.1:17863/#profiles)。如果工作台已启动，直接点左侧「完整配置」。
2. 选择目标客户端，填入该客户端兼容的节点订阅地址，或选择「原生节点」导入文件、粘贴节点。工作台只提取相应的节点列表，不会沿用文件里的旧规则、脚本或 DNS。不同客户端的节点格式不能直接混用。
3. 点「下载完整配置」。将下载的 `routing-*` 文件导入目标客户端，刷新远程资源，确认节点可用。文件已包含常规设置、DNS、节点来源、策略组或出站、分流分类和一条兜底规则。地区按节点名称识别，导入后请核对「美国节点」和「AI 专用」的实际出口，候选为空时可选「自动选择」。

| 目标 | 可用节点来源 | 下载文件 |
| --- | --- | --- |
| Quantumult X | HTTPS 订阅、`[server_local]` 节点行或稍后添加 | `routing-qx.conf` |
| Clash / Mihomo、Stash | 对应客户端支持的 HTTPS 订阅或 YAML 中的 `proxies` | `routing-clash.yaml`、`routing-stash.yaml` |
| Loon、Surge | 对应客户端的 HTTPS 节点订阅或 `[Proxy]` 节点行 | `routing-loon.conf`、`routing-surge.conf` |
| Egern | HTTPS 订阅或 Egern 原生 `proxies` | `routing-egern.yaml` |
| Shadowrocket | 复用首页节点或导入 `[Proxy]` 节点行 | `routing-shadowrocket.conf` |
| sing-box 1.12+、V2Ray | 各自 JSON 中的独立代理 `outbounds` | `routing-singbox.json`、`routing-v2ray.json` |

**隐私**　节点只在浏览器和本机服务之间传递，工作台不访问节点订阅地址，不写入规则草稿、日志或 GitHub。浏览器使用项目内置的 [js-yaml](third_party/js-yaml-LICENSE.txt) 解析 YAML。下载文件可能含订阅令牌和节点密码，请妥善保管。公开目录 `dist/snippets/` 只提供分流片段。

**同步**　生成时使用最近一次保存的规则。若修改了规则，先确认已发布，再刷新客户端的远程规则。八种格式引用远程规则集，客户端按各自设置更新域名和网段。V2Ray 完整配置内嵌规则，无需另装 `.dat`，更新规则后需重新导出。新增或删除分类、改变顺序或策略组时，请重新生成受影响的完整配置。内嵌节点变动后也需重新生成。

## 将分流片段合并到已有配置

1. 先备份原配置。复制下方对应客户端的分流片段，保留自己的节点、DNS 和其他设置。各客户端必须已有表中的策略组或出站标签，否则把片段中的名称换成本机对应名称。QX 也可给分类单独指定 `force-policy`。
2. 迁移时移除旧的 `global-ai`、`ai.list`、`grok.list`、`openai-codex.list` 及重复的混合 AI 订阅，改用新版片段中的独立服务。原 [IBKR 直连订阅](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/ibkr-trading.list) 继续有效。检查其他来源的旧规则，尤其是本地 AI 固定 IP 和宽泛代理规则。
3. 按片段顺序合并各分类。保留需要的个人例外，确保只有一条最终规则，放在末尾。刷新远程资源后检查命中记录。域名或网段变化随订阅更新，改变分类、顺序或策略名后需重新合并片段。

## 默认顺序

| 分类 | 策略 | 覆盖范围 |
| --- | --- | --- |
| IBKR / 嘉信 | DIRECT | 原有 21 条直连规则与订阅地址保持不变 |
| 去广告 | REJECT | 拦截独立广告域名及部分跟踪请求，优先于 YouTube、Google 和国内站点 |
| AI 服务（独立分类） | AI 专用 | 按公司或服务分别生成规则，支持逐个更改策略和启停 |
| YouTube / Music | 国际媒体 | 播放、音乐、缩略图、嵌入与专用 API |
| GitHub | 美国节点 | 仓库、API、Raw、Release、Pages、GHCR |
| 媒体刮削 | 全球加速 | TMDB、TVDB、IMDb、Fanart、Trakt、Plex 元数据、字幕、音乐与动漫资料 |
| Google | 全球加速 | 搜索、账号、Gmail、Drive、Play、地图和公共资源 |
| Telegram | 全球加速 | 网站、客户端、短链、API 及[官方双栈网段](https://core.telegram.org/resources/cidr.txt) |
| 局域网 / 本机 | DIRECT | 本机、内网、组播、Plex 本地发现和常用路由器域名 |
| 国内网站 | DIRECT | 国内站点及豆瓣、Bangumi 等资料来源 |
| 国内网段 | DIRECT | 中国大陆 IPv4 / IPv6 网段 |
| 最终匹配 | 兜底分流 | 未被前面规则匹配的流量 |

AI 的专用子域先于 Google 和 GitHub 通用后缀。同一域名下不同 URL 的流量无法靠域名规则拆分。建议为「AI 专用」选择稳定的可用节点。若媒体刮削运行在 NAS 上，请确保 NAS 的请求也经过对应分流。

## 独立 AI 订阅

在左侧展开「AI 服务」查看各家的规则。在「分类与策略」里可以分别设定策略组，在「分流片段」里可以按客户端复制单条链接。默认共用「AI 专用」出口。迁移旧配置时，请确认本机已设置这个策略组，或者替换成已有组名。

| 分类 | 文件名（不含扩展名） | 说明 |
| --- | --- | --- |
| OpenAI | `ai-openai` | ChatGPT、Codex、Sora、API 及相关资源 |
| Anthropic | `ai-anthropic` | Claude、Claude Code 及 API |
| Google AI | `ai-google` | Gemini、AI Studio、NotebookLM、Google AI 接口 |
| xAI | `ai-xai` | Grok、xAI API |
| Microsoft AI | `ai-microsoft` | Microsoft Copilot 和 Azure AI |
| GitHub Copilot | `ai-github` | 独立于普通 GitHub 与 Microsoft Copilot |
| Perplexity | `ai-perplexity` | 搜索和文件资源 |
| Cursor | `ai-cursor` | 客户端、接口与资源 |

另外分别提供 Meta AI、Mistral AI、Poe、OpenRouter、Groq、Hugging Face、Cohere、Midjourney、ElevenLabs、Suno、Runway、Windsurf、Replicate 和 Character.AI。完整地址见[客户端配置片段](dist/snippets/)。OpenAI、Anthropic、Google AI、xAI、GitHub Copilot 各自接入独立上游，其余 AI 分类由手工规则维护。

## 去广告

去广告采用域名拦截，不需要安装 HTTPS 证书。保留 YouTube 的播放域名，无法保证去除[与正片共用域名的广告](https://adguard-dns.io/en/blog/dns-content-blocking-at-scale.html)。遇到误拦，在「上游与排除」中排除实际命中的规则，重新发布后刷新订阅。排除精确域名不能抵消仍然存在的父级后缀规则。

## 客户端配置片段

| 客户端 | 可复制的配置片段 | 接入位置 |
| --- | --- | --- |
| Quantumult X | [qx.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/qx.conf) | 分别合并 `[filter_remote]` 和 `[filter_local]`。原有 `force-policy` 会覆盖清单内的策略。 |
| Loon | [loon.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/loon.conf) | 合并到 `[Remote Rule]`，检查 `policy`，开启资源自动更新。将 `FINAL` 放在 `[Rule]` 末尾。 |
| Clash / Mihomo | [clash.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/clash.yaml) | 合并 `rule-providers`，将 `RULE-SET` 条目放在相关宽泛规则及 `MATCH` 之前。推荐 Mihomo 1.19.13 及以上版本。 |
| Surge | [surge.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/surge.conf) | 合并到 `[Rule]`，只保留一个 `FINAL`，刷新间隔为 24 小时。 |
| Shadowrocket | [shadowrocket.conf](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/shadowrocket.conf) | 合并到 `[Rule]`，只保留一个 `FINAL`，并开启规则集自动更新。 |
| Stash | [stash.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/stash.yaml) | 合并 `rule-providers` 和 `rules`，保留 `classical` 和 `text` 设置，将规则放在 `MATCH` 之前。 |
| Egern | [egern.yaml](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/egern.yaml) | 将 `rule_set` 条目合并到 `rules`，放在兜底规则前。 |
| sing-box | [singbox.json](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/singbox.json) | 使用 1.11 及以上版本。合并 `route.rule_set` 和 `route.rules`，核对 `direct` 等出站标签。远程 JSON 每 24 小时刷新。 |
| V2Ray | [v2ray.json](https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/dist/snippets/v2ray.json) | 按片段中的文件名下载 [.dat 数据文件](dist/v2ray/) 到 V2Ray 资源目录。合并 `routing.rules` 并核对 `outboundTag`。 |

前八种可按客户端设置刷新远程规则。V2Ray 使用[本地扩展数据](https://www.v2fly.org/config/routing.html)，更新对应 `.dat` 后重新加载内核。自动下载取决于客户端。首次增加或移除某一类域名、网段时也请检查数据文件引用。

## 本机管理与定时更新

本机生成完整配置只需 Python 3.9+ 和项目文件。页面仅监听 `127.0.0.1:17863`。同步需要 Git，发布还需用 GitHub CLI 登录仓库所有者账号。默认仓库为 `Chill-lucky/qx-rules`，复刻后可通过 `GITHUB_REPOSITORY` 指定自己的仓库。

- 「分流规则」编辑手工条目，切换「合并预览」可查询上游条目。「分类与策略」可更改顺序、策略名和兜底策略。
- 「保存草稿」只写本机。核对「规则检查」和「变更记录」后点「发布到 GitHub」。仓库公开，只填写可公开的域名、网段和上游链接。请勿上传私人配置、机场订阅或令牌。
- GitHub Actions 在规则源或编译器变动时构建，并计划在每天北京时间 06:17 重新拉取已启用的上游。上游读取或校验失败时继续保留上次生成的文件。手工分类只随手动更新变化。
- 本机可执行 `python3 -B -m unittest discover` 进行离线测试，执行 `python3 -B build.py` 联网重建。单个分类去重和排除后统一导出，各客户端的本地规则、DNS 和缓存会影响最终命中。

## 规则来源

[MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat/tree/meta/geo) 提供 AI 专项、YouTube、广告、国内站点和国内网段上游。派生清单经过格式转换、合并、去重和排除，保留原数据的[许可文件](third_party/MetaCubeX-GPL-3.0.txt)。使用的上游地址和排除项见 [rules.json](rules.json)。Telegram 地址段取自[官方清单](https://core.telegram.org/resources/cidr.txt)。

专项规则核对资料包括 [OpenAI 网络要求](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps)、[Claude Code 网络要求](https://code.claude.com/docs/en/network-config)、[Gemini API](https://ai.google.dev/gemini-api/docs/quickstart)、[GitHub Copilot 服务地址](https://docs.github.com/en/copilot/reference/copilot-allowlist-reference)、[GitHub 服务地址](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)、[Jellyfin 元数据](https://jellyfin.org/docs/general/server/metadata/) 和 [TMDB 图片服务](https://developer.themoviedb.org/docs/image-basics)。
