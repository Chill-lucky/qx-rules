# QX Rules

Quantumult X rule lists.

## Hongguo Short Drama ad blocking

Subscription URL:

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/hongguo-adblock.list
```

Recommended Quantumult X `[filter_remote]` entry:

```text
https://raw.githubusercontent.com/Chill-lucky/qx-rules/main/hongguo-adblock.list, tag=Hongguo AdBlock, update-interval=86400, opt-parser=true, enabled=true
```

Do not set `force-policy` for this list because it contains both a required
`DIRECT` exception and `REJECT` rules. It targets Hongguo ad resource hosts
without rejecting the entire `qznovelvod.com` domain used by normal playback.

Policies used by this list:

- `DIRECT`
- `REJECT`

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
