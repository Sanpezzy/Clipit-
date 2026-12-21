# CLIPIT creator tools

## Active changes

- In Discover, choose **Opening style** and **Suggest AI hook**. Auto uses the Performance Lab leader to favor a story or curiosity opening when appropriate. Otherwise it leads with a concrete detail. Suggestions need review before application. The model receives the opening line plus editing instructions. Check accuracy before accepting.
- New automatic highlight titles use the first spoken sentence, shortened to 96 characters. The clip list shows editorial scores separately so the score stays out of new public titles. Existing titles are unchanged.
- Distribution → Performance Lab → Record published video results can read a TryPost snapshot when configured. Check the post URL, choose the matching clip and add missing engagement counts before confirming. This importer reads metrics only. It does not publish or change the native scheduling queue.
- Responses now suppress outgoing referrer details and disable web access to camera, microphone and location. Existing file uploads work independently.

## Optional connections

The default hook provider is the bundled local model. Set options through private server environment variables and restart. Keep secrets out of Git and chat.

| Connection | Settings |
|---|---|
| Ollama | Set CLIPIT_HOOK_PROVIDER=ollama and CLIPIT_HOOK_MODEL to an installed local model. Serve the API at 127.0.0.1 port 11434. Use local models only. |
| OmniRoute | Set CLIPIT_HOOK_PROVIDER=omniroute, CLIPIT_HOOK_MODEL, CLIPIT_OMNIROUTE_KEY and CLIPIT_ALLOW_ROUTED_TEXT=1. The gateway on 127.0.0.1 port 20128 may send the opening to an external provider and incur charges. Enable only with appropriate privacy and billing permissions. |
| TryPost | Set CLIPIT_TRYPOST_KEY to a workspace key with metrics access. The cloud API uses a post UUID. Unsupported metrics remain blank. Views are required. The saved snapshot may lag live counts. |

## Source inventory

Shallow Git checkouts are in /workspace/toolkit under owner--project. Git LFS assets may be pointers. HyperFrames and OpenMontage were already in /workspace/video-repos. Links pin the checked-out revisions. A reference checkout does not install or activate its agent instructions, services or dependencies.

- [Astro-Han/karpathy-llm-wiki](https://github.com/Astro-Han/karpathy-llm-wiki/tree/eafcc77001e496cc43499e4923b663aec722c813) — Community implementation, separate from the original gist.
- [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman/tree/c5fea1e0b4f1a619f1c92f0ca5faa78d746bff97) — Reference checkout.
- [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills/tree/157fc7be3a4b6784821be0b58fa19d69b26990e0) — Reference checkout.
- [STARMEXXX/rip-gpt-6.3-astra](https://github.com/STARMEXXX/rip-gpt-6.3-astra/tree/0a6c583247f7b257ae1b3eb40260bc12d4c97909) — Community project. No model weights installed.
- [ai-boost/awesome-harness-engineering](https://github.com/ai-boost/awesome-harness-engineering/tree/a2839abd793f49f4d1367da589fbf2a0995e19cd) — Assumed match. Testing reference.
- [ayghri/i-have-adhd](https://github.com/ayghri/i-have-adhd/tree/658a9d0ff51e087300d864d8fa3569426337f997) — Reference checkout.
- [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design/tree/95425ddeaa260935288e498ac36f1a8a7cbd90e6) — Reference checkout.
- [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute/tree/4f140e06286efb7f484da297c689d408fefa5ebd) — Optional gateway adapter, disabled by default.
- [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills/tree/90606af73c0848bc7d86e011a2e305c83961e0b3) — Hook examples adapted from the social skill. MIT notice in vendor/marketing.
- [cursor/plugins](https://github.com/cursor/plugins/tree/6e5454d3122958dd6a90e7299668a37cf2440ec3) — Includes Lauren Tan’s pstack in the pstack directory. Development reference.
- [darkzOGx/youtube-automation-agent](https://github.com/darkzOGx/youtube-automation-agent/tree/33900b02ee17389d39e830b4906d90ca61c54fd8) — First-sentence title and truncation adapted for CLIPIT. MIT notice in vendor/shorts.
- [datawhalechina/hello-agents](https://github.com/datawhalechina/hello-agents/tree/8e7cfaac1449512e12d85d8bf10271bfa39a8b9e) — Reference checkout.
- [f/prompts.chat](https://github.com/f/prompts.chat/tree/0b5fb18b0302d9d49e22eb5b7c9ab071885bf468) — Reference checkout.
- [garrytan/gstack](https://github.com/garrytan/gstack/tree/8a43d4fa1dfd212c78f1bd6348a684ee2573a6d7) — Reference checkout.
- [headroomlabs-ai/headroom](https://github.com/headroomlabs-ai/headroom/tree/33b1fbfd908631b030f1267ac5aa5b04977f6bd5) — Reference checkout.
- [mattpocock/skills](https://github.com/mattpocock/skills/tree/6634aff3416b6cd9cc6ac825ab68349096ff35eb) — Reference checkout.
- [microsoft/playwright](https://github.com/microsoft/playwright/tree/ba4fc3602541909f603dd18c3eef8d82c4935b81) — Browser test runner already installed. Added coverage for hook mode and TryPost review.
- [obra/superpowers](https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195) — Reference checkout.
- [ollama/ollama](https://github.com/ollama/ollama/tree/8a71c43b48a2f3adc89651b62d0ee95060f08cea) — Optional local hook API adapter.
- [tigerless-labs/agent-memory](https://github.com/tigerless-labs/agent-memory/tree/fedeb53f9539b2c57f4143d0aaf55cff843b7355) — Assumed match for Agent Memory. Reference only.
- [trycua/cua](https://github.com/trycua/cua/tree/ee4129a045dc7adcfa74ccd992173576047c0bfb) — Reference checkout.
- [trypostit/trypost](https://github.com/trypostit/trypost/tree/ad985872e4c96014d8df3e67873afdacb46b5c97) — Cloud metrics adapter. Server itself not installed.
- [trypostit/trypost-docs](https://github.com/trypostit/trypost-docs/tree/5c6f2d40a7b701ab0a65f402730a9e1dc0b5ccfa) — OpenAPI schema used for the metrics adapter.
- [upstash/context7](https://github.com/upstash/context7/tree/c06841ef69327d3007203e249266ce7597d96f79) — Reference checkout.
- [vercel-labs/skills](https://github.com/vercel-labs/skills/tree/fbf1a44bbc4ba991ba6efdba08580f82dbbb8c75) — Includes skills/find-skills.
- [volcengine/OpenViking](https://github.com/volcengine/OpenViking/tree/695949ef5aedc909b4ed32d3c36b3d756ed13de2) — Reference checkout.
- [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes/tree/a784bad052dde4912725867c09f490ff6160881c) — Reference checkout.
- [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage/tree/4daa0566053be270ee6109dee0b0c940bcce7301) — Reference checkout.

## Partial and unresolved requests

- [Anthropic Cybersecurity Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills/tree/87435c9b130524649ac81fbc06a886d074600ba5) is a community collection. Only the HTTP header audit and secrets management documents plus license were fetched into toolkit/defensive-references. No external security scripts were executed.
- [Karpathy’s original llm-wiki.md](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) was identified through the author’s GitHub account. The raw download failed with HTTP 403 and the revision API returned 502.
- Third, Kuku and Quest need an owner or link to identify the intended projects.

