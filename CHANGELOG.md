# Changelog

## [1.0.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.19.1...cartesia-mcp-v1.0.0) (2026-12-20)


### ⚠ BREAKING CHANGES

* manage the full Managed Agents lifecycle from the MCP ([#156](https://github.com/cartesia-ai/cartesia-mcp/issues/156))

### Features

* accept accent on instant voice clone ([#114](https://github.com/cartesia-ai/cartesia-mcp/issues/114)) ([50799a8](https://github.com/cartesia-ai/cartesia-mcp/commit/50799a8a84502c612440d4aee2d139ca92b33b52))
* accept file_id on speech, voice change, and clone ([#105](https://github.com/cartesia-ai/cartesia-mcp/issues/105)) ([6e6fc7a](https://github.com/cartesia-ai/cartesia-mcp/commit/6e6fc7a587919b4c701ea90299e927e2a61145d0))
* add agent traffic allocation tools ([#209](https://github.com/cartesia-ai/cartesia-mcp/issues/209)) ([f73eea1](https://github.com/cartesia-ai/cartesia-mcp/commit/f73eea1b51b6090430ce05d65c3d8740f1cf5735))
* add an inline player for text_to_speech ([#164](https://github.com/cartesia-ai/cartesia-mcp/issues/164)) ([a6d626c](https://github.com/cartesia-ai/cartesia-mcp/commit/a6d626c6a572eb5b15dcceba11858ca097a25eb7))
* add batch and stream modes to speech_to_text ([#38](https://github.com/cartesia-ai/cartesia-mcp/issues/38)) ([1b94f48](https://github.com/cartesia-ai/cartesia-mcp/commit/1b94f489a5a67e8366f52fb44c832a35df1bf077))
* add case_sensitive on pronunciation dict items ([#90](https://github.com/cartesia-ai/cartesia-mcp/issues/90)) ([f2303fb](https://github.com/cartesia-ai/cartesia-mcp/commit/f2303fb12456cff968058e49d4fa8d79a47251fa))
* add Claude directory tool annotations and fix OAuth resource URL ([#46](https://github.com/cartesia-ai/cartesia-mcp/issues/46)) ([ac9e470](https://github.com/cartesia-ai/cartesia-mcp/commit/ac9e470c899973daa1c570bef4176dec3d527c67))
* add group_by to get_credit_usage MCP tool ([#58](https://github.com/cartesia-ai/cartesia-mcp/issues/58)) ([ce846d4](https://github.com/cartesia-ai/cartesia-mcp/commit/ce846d4e0d0b1692e02a15ee4907430ae3c867b6))
* add language and search filters to list_voices ([#21](https://github.com/cartesia-ai/cartesia-mcp/issues/21)) ([73d908d](https://github.com/cartesia-ai/cartesia-mcp/commit/73d908de545013f110e07532e581a850a6fab63d))
* add list_accents MCP tool ([#117](https://github.com/cartesia-ai/cartesia-mcp/issues/117)) ([e87ffb0](https://github.com/cartesia-ai/cartesia-mcp/commit/e87ffb062944b2e0a09ce36c56cb438f83da5d82))
* add list_agent_models MCP tool for Managed Agents LLMs ([#137](https://github.com/cartesia-ai/cartesia-mcp/issues/137)) ([8cc0d0d](https://github.com/cartesia-ai/cartesia-mcp/commit/8cc0d0d8f34e94116bc8085b01142744147bf46c))
* add list_models MCP tool for GET /models ([#124](https://github.com/cartesia-ai/cartesia-mcp/issues/124)) ([58cb285](https://github.com/cartesia-ai/cartesia-mcp/commit/58cb2850782f6e8fbc33ad19bbdf56cedf1bb5c8))
* add MCP tools for files API ([#50](https://github.com/cartesia-ai/cartesia-mcp/issues/50)) ([8f00d76](https://github.com/cartesia-ai/cartesia-mcp/commit/8f00d76d6a21d515a09f69003cfe21978521e99c))
* add optional CARTESIA_ADMIN_API_KEY for admin-only tools ([#27](https://github.com/cartesia-ai/cartesia-mcp/issues/27)) ([69a4722](https://github.com/cartesia-ai/cartesia-mcp/commit/69a47223086428903b238e20d7fc3ca582695b83))
* add optional CARTESIA_ADMIN_API_KEY for admin-only tools ([#27](https://github.com/cartesia-ai/cartesia-mcp/issues/27)) ([89cc2d4](https://github.com/cartesia-ai/cartesia-mcp/commit/89cc2d4b1259e68ecbdf51262df1e718c2b7dac1))
* add send_feedback tool for hosted feedback ([#207](https://github.com/cartesia-ai/cartesia-mcp/issues/207)) ([8c69d4c](https://github.com/cartesia-ai/cartesia-mcp/commit/8c69d4cd7aec779524ae2c4045e8115575cf3535))
* add STT, pronunciation dicts, credit usage, and TTS controls ([#23](https://github.com/cartesia-ai/cartesia-mcp/issues/23)) ([d6398b3](https://github.com/cartesia-ai/cartesia-mcp/commit/d6398b3f1ceca3d4976ce2ae7f67d5092e309256))
* add voice accent attach and detach tools ([#87](https://github.com/cartesia-ai/cartesia-mcp/issues/87)) ([05c2e5f](https://github.com/cartesia-ai/cartesia-mcp/commit/05c2e5f39a372eb1e5b42fe54348dbe6bbb4250f))
* add whoami tool ([#196](https://github.com/cartesia-ai/cartesia-mcp/issues/196)) ([bdd369b](https://github.com/cartesia-ai/cartesia-mcp/commit/bdd369b1c73fbbf2359f3ebd9bb5ac54190cc4f8))
* advertise Cartesia icon and use cartesia as the client name ([#85](https://github.com/cartesia-ai/cartesia-mcp/issues/85)) ([5a658db](https://github.com/cartesia-ai/cartesia-mcp/commit/5a658db9767cc805b23deb6db12539578354b0dd))
* allow antigravity oauth callbacks ([#198](https://github.com/cartesia-ai/cartesia-mcp/issues/198)) ([d875958](https://github.com/cartesia-ai/cartesia-mcp/commit/d875958d9bc2b9f916504a60f9217952d2ad042e))
* allow Cloudflare MCP server portal OAuth callback ([#182](https://github.com/cartesia-ai/cartesia-mcp/issues/182)) ([22b0585](https://github.com/cartesia-ai/cartesia-mcp/commit/22b05850c8ca36bb20fd01b1adcfa795d6b147cd))
* allow Viktor hosted MCP OAuth callback ([#255](https://github.com/cartesia-ai/cartesia-mcp/issues/255)) ([c6db83e](https://github.com/cartesia-ai/cartesia-mcp/commit/c6db83e8794de9d903df03f20edf79c325baed34))
* allowlist Devin HTTPS OAuth callback for hosted MCP ([#139](https://github.com/cartesia-ai/cartesia-mcp/issues/139)) ([d74c4a4](https://github.com/cartesia-ai/cartesia-mcp/commit/d74c4a429080a003cd069cbe1f63aea972d89179))
* bump cartesia SDK to 5.6 and wire new surfaces ([#230](https://github.com/cartesia-ai/cartesia-mcp/issues/230)) ([c03c278](https://github.com/cartesia-ai/cartesia-mcp/commit/c03c27832bed0e095bea35742a233d7b5fc4783b))
* bump cartesia SDK to 5.7.0 for per-language initial messages ([#245](https://github.com/cartesia-ai/cartesia-mcp/issues/245)) ([443ce32](https://github.com/cartesia-ai/cartesia-mcp/commit/443ce32653d9b0ca5615d473f4e4d40c16ce32ff))
* Cartesia/mcp User-Agent for API attribution ([c474568](https://github.com/cartesia-ai/cartesia-mcp/commit/c4745688378dc24b827743029488522854addfb5))
* check the Cloudflare origin secret on MCP and OAuth routes ([#194](https://github.com/cartesia-ai/cartesia-mcp/issues/194)) ([d477b8b](https://github.com/cartesia-ai/cartesia-mcp/commit/d477b8bcf80061b998957344d62cdeeeda4436d9))
* classify streamed tool results and time every tool call ([#238](https://github.com/cartesia-ai/cartesia-mcp/issues/238)) ([468c4ce](https://github.com/cartesia-ai/cartesia-mcp/commit/468c4cef6841c207402332de11e63a5ae5d521c7))
* count activated and daily active orgs, and report first calls for Mixpanel ([#240](https://github.com/cartesia-ai/cartesia-mcp/issues/240)) ([c039509](https://github.com/cartesia-ai/cartesia-mcp/commit/c039509eb6823989a7f2b16516715977fb40d983))
* count Cartesia API failures behind tool calls ([#239](https://github.com/cartesia-ai/cartesia-mcp/issues/239)) ([f16afa8](https://github.com/cartesia-ai/cartesia-mcp/commit/f16afa8757a4c29f0b429980f3d4fb575ef366e6))
* count hosted /mcp responses as mcp.http.requests ([#237](https://github.com/cartesia-ai/cartesia-mcp/issues/237)) ([71a52a1](https://github.com/cartesia-ai/cartesia-mcp/commit/71a52a1cc4b8d96d4e6bc2c70f54938627bc88e1))
* default Cartesia-Version to 2026-08-14 ([#78](https://github.com/cartesia-ai/cartesia-mcp/issues/78)) ([a2d54b3](https://github.com/cartesia-ai/cartesia-mcp/commit/a2d54b3706742264bdf93feb05cfd1bcf3110916))
* default TTS and infill to sonic-3.5 ([#19](https://github.com/cartesia-ai/cartesia-mcp/issues/19)) ([fbaa311](https://github.com/cartesia-ai/cartesia-mcp/commit/fbaa311f1d6f65f15bcd21ca9ff933d7a4108bb5))
* describe tool parameters in JSON schema and drop request_options ([#144](https://github.com/cartesia-ai/cartesia-mcp/issues/144)) ([36c026f](https://github.com/cartesia-ai/cartesia-mcp/commit/36c026f06731433bda34f81201533aebc06d8b2f))
* encrypt stored MCP credentials at rest ([#185](https://github.com/cartesia-ai/cartesia-mcp/issues/185)) ([54ecffc](https://github.com/cartesia-ai/cartesia-mcp/commit/54ecffcb12b47585a19f077d4fb83f94f8285d67))
* expand MCP OAuth redirect allowlist for major clients ([#169](https://github.com/cartesia-ai/cartesia-mcp/issues/169)) ([2344be5](https://github.com/cartesia-ai/cartesia-mcp/commit/2344be5d038bd63e42254f51706ed718ddb45769))
* expire idle MCP OAuth client registrations ([#71](https://github.com/cartesia-ai/cartesia-mcp/issues/71)) ([d2d8e95](https://github.com/cartesia-ai/cartesia-mcp/commit/d2d8e95b8625a8310a2b045e623008b4125638cf))
* expose pending OAuth session metadata for Connect UI ([#69](https://github.com/cartesia-ai/cartesia-mcp/issues/69)) ([e024e8a](https://github.com/cartesia-ai/cartesia-mcp/commit/e024e8ada1ef0faff63c82ba47a7ca04afe8bf97))
* hide admin-only MCP tools without admin credential ([#48](https://github.com/cartesia-ai/cartesia-mcp/issues/48)) ([7c23dc4](https://github.com/cartesia-ai/cartesia-mcp/commit/7c23dc4197c21466dd3762c1a9235e28fb734a10))
* hosted Streamable HTTP MCP with OAuth ([#43](https://github.com/cartesia-ai/cartesia-mcp/issues/43)) ([3315acf](https://github.com/cartesia-ai/cartesia-mcp/commit/3315acf0ba7b6fe318659e8fd91af83b11de6416))
* instrument hosted HTTP with Datadog APM ([#89](https://github.com/cartesia-ai/cartesia-mcp/issues/89)) ([20a7314](https://github.com/cartesia-ai/cartesia-mcp/commit/20a7314f614b7384cb49e0977ca18c60d5a39b64))
* keep hosted MCP sessions idle for 30 minutes ([#108](https://github.com/cartesia-ai/cartesia-mcp/issues/108)) ([7412e09](https://github.com/cartesia-ai/cartesia-mcp/commit/7412e096eef7332bb596bb36ae9231142a8c69a9))
* log hosted file_path decisions by class ([#158](https://github.com/cartesia-ai/cartesia-mcp/issues/158)) ([c760995](https://github.com/cartesia-ai/cartesia-mcp/commit/c7609959b5b8fa98178b68997bec76ecf1b69f38))
* log hosted MCP tool name and outcome ([#109](https://github.com/cartesia-ai/cartesia-mcp/issues/109)) ([eebe6d6](https://github.com/cartesia-ai/cartesia-mcp/commit/eebe6d66c53b7a4017c60243c710c4a35dc86837))
* log hosted OAuth steps and count them as mcp.oauth.steps ([#233](https://github.com/cartesia-ai/cartesia-mcp/issues/233)) ([28428c4](https://github.com/cartesia-ai/cartesia-mcp/commit/28428c4bc2044b2d6da46c408796e36ae9487dac))
* log MCP host clientInfo on hosted /mcp requests ([#166](https://github.com/cartesia-ai/cartesia-mcp/issues/166)) ([1f76b7c](https://github.com/cartesia-ai/cartesia-mcp/commit/1f76b7ca57003b470964565239f99103ca04bbd9))
* log origin secret and CDN presence on MCP requests ([#188](https://github.com/cartesia-ai/cartesia-mcp/issues/188)) ([a262224](https://github.com/cartesia-ai/cartesia-mcp/commit/a262224575c78fbe4fdf2b3fba0c8136f87db898))
* log owner and JSON-RPC method on hosted /mcp ([#81](https://github.com/cartesia-ai/cartesia-mcp/issues/81)) ([80d9590](https://github.com/cartesia-ai/cartesia-mcp/commit/80d9590aff61f9f2b2c6b7da66e923552eed8a03))
* make Cartesia icon discoverable by favicon scrapers ([#140](https://github.com/cartesia-ai/cartesia-mcp/issues/140)) ([4bd5246](https://github.com/cartesia-ai/cartesia-mcp/commit/4bd5246dc61bfc209331bce7f51a438b599284b0))
* manage the full Managed Agents lifecycle from the MCP ([#156](https://github.com/cartesia-ai/cartesia-mcp/issues/156)) ([682b4da](https://github.com/cartesia-ai/cartesia-mcp/commit/682b4da2d20705a126c9961ec0f4d731ce63fe91))
* **models:** describe supported synthesis languages ([#134](https://github.com/cartesia-ai/cartesia-mcp/issues/134)) ([b3afcd1](https://github.com/cartesia-ai/cartesia-mcp/commit/b3afcd18ac9588495e004bd0de0c15e675de53e4))
* move event webhook tools to the v1 webhooks api and remove create_event_webhook ([f2ac7b3](https://github.com/cartesia-ai/cartesia-mcp/commit/f2ac7b3a538d078f9b37bc43d68112259fec0c0e))
* persist hosted OAuth tokens in Redis with refresh ([#60](https://github.com/cartesia-ai/cartesia-mcp/issues/60)) ([02718c3](https://github.com/cartesia-ai/cartesia-mcp/commit/02718c38076a9513b8de4f960cbbd2dcc4e7425a))
* persist TTS to cloud and return download URLs ([#52](https://github.com/cartesia-ai/cartesia-mcp/issues/52)) ([da432cd](https://github.com/cartesia-ai/cartesia-mcp/commit/da432cdc35805ebff09e530ab1a8c6bc2d1c98b3))
* pool SDK HTTP connections and add workflow prompts ([#147](https://github.com/cartesia-ai/cartesia-mcp/issues/147)) ([5fa2c4f](https://github.com/cartesia-ai/cartesia-mcp/commit/5fa2c4f39473c5c7995dde7228948527dcaac074))
* publish to the MCP Registry as ai.cartesia/mcp ([#200](https://github.com/cartesia-ai/cartesia-mcp/issues/200)) ([8a0f045](https://github.com/cartesia-ai/cartesia-mcp/commit/8a0f04511081c840f08a8ebf48c601f645febd8b))
* publish to the official MCP Registry ([#146](https://github.com/cartesia-ai/cartesia-mcp/issues/146)) ([a846633](https://github.com/cartesia-ai/cartesia-mcp/commit/a846633be1dc7f10c24021f9b3bb899c1e38da7f))
* rate-limit hosted Streamable HTTP /mcp ([#80](https://github.com/cartesia-ai/cartesia-mcp/issues/80)) ([b6df5da](https://github.com/cartesia-ai/cartesia-mcp/commit/b6df5dab381639687f7d62f10d2047deafe40e99))
* rate-limit MCP OAuth dynamic client registration ([#70](https://github.com/cartesia-ai/cartesia-mcp/issues/70)) ([b8f4cdb](https://github.com/cartesia-ai/cartesia-mcp/commit/b8f4cdbbae682503cd6a6b6e67abdbbf95602af8))
* remove the agent prompts that the agent skills replace ([#174](https://github.com/cartesia-ai/cartesia-mcp/issues/174)) ([d9a2d31](https://github.com/cartesia-ai/cartesia-mcp/commit/d9a2d31b78975ad1d8a91fa972a865757f3bf502))
* reuse a stored API key when the same MCP client reconnects ([#136](https://github.com/cartesia-ai/cartesia-mcp/issues/136)) ([8cdb800](https://github.com/cartesia-ai/cartesia-mcp/commit/8cdb8002090337dd641c34f4e44df8aebc009929))
* send client attribution headers on API requests ([0373b8f](https://github.com/cartesia-ai/cartesia-mcp/commit/0373b8f10e4f325b3fe3b3e5db6dd0ce9492eb3e))
* serve cartesia skills through list_skills and get_skill tools ([#217](https://github.com/cartesia-ai/cartesia-mcp/issues/217)) ([2fd7513](https://github.com/cartesia-ai/cartesia-mcp/commit/2fd751317f1919d9e9069ce48baa2f89dce853d6))
* serve OpenAI Apps domain-verification challenge ([#170](https://github.com/cartesia-ai/cartesia-mcp/issues/170)) ([b76bb24](https://github.com/cartesia-ai/cartesia-mcp/commit/b76bb24b307f89493edc699c792eb04c599f483d))
* serve the claude directory toolset on /mcp-claude ([#181](https://github.com/cartesia-ai/cartesia-mcp/issues/181)) ([9a001d3](https://github.com/cartesia-ai/cartesia-mcp/commit/9a001d379ccde75f1bdc8b1539510fc4474e0967))
* stream speech_to_text over STT WebSocket ([#36](https://github.com/cartesia-ai/cartesia-mcp/issues/36)) ([3675425](https://github.com/cartesia-ai/cartesia-mcp/commit/3675425955799239989c79b97a8eed148c6169bf))
* tell missing from invalid tokens on hosted /mcp 401s ([#234](https://github.com/cartesia-ai/cartesia-mcp/issues/234)) ([2a3a515](https://github.com/cartesia-ai/cartesia-mcp/commit/2a3a51536913925622c49dc588ef7062783fcdc0))
* trim output schemas, smoke-test the built wheel, pre-1.0 breaking bumps ([#153](https://github.com/cartesia-ai/cartesia-mcp/issues/153)) ([1adf2c9](https://github.com/cartesia-ai/cartesia-mcp/commit/1adf2c9d555e26b8b2cd46ffbcef1d39481bb4b1))
* upgrade cartesia-mcp to cartesia-python v3 ([#41](https://github.com/cartesia-ai/cartesia-mcp/issues/41)) ([edeb67a](https://github.com/cartesia-ai/cartesia-mcp/commit/edeb67ad7823d4798a0de46d4fd519464a5bd7b2))
* use SDK localize language, gender, and dialect types ([#65](https://github.com/cartesia-ai/cartesia-mcp/issues/65)) ([79d47e8](https://github.com/cartesia-ai/cartesia-mcp/commit/79d47e81dbd56fe28fbad71c21f153fb33a0d678))
* write text_to_speech audio to a local output_path ([#130](https://github.com/cartesia-ai/cartesia-mcp/issues/130)) ([437ec96](https://github.com/cartesia-ai/cartesia-mcp/commit/437ec962f3d3f5fbf02dd92f12063efcf247efe3))


### Bug Fixes

* address Codex plugin review findings ([#175](https://github.com/cartesia-ai/cartesia-mcp/issues/175)) ([4eee800](https://github.com/cartesia-ai/cartesia-mcp/commit/4eee800ff31a1d7522ea2f9d48e699f244723fce))
* allow Cursor, Claude.com, and VS Code Web OAuth redirects ([#73](https://github.com/cartesia-ai/cartesia-mcp/issues/73)) ([c33db71](https://github.com/cartesia-ai/cartesia-mcp/commit/c33db71ef76c0997a6975a7a3ce4aa005ddc3023))
* attribute stateless MCP clients in hosted request logs ([#215](https://github.com/cartesia-ai/cartesia-mcp/issues/215)) ([cfbfce5](https://github.com/cartesia-ai/cartesia-mcp/commit/cfbfce5f5c0c18e1dce69c286c51c458988e500f))
* cap hosted MCP sessions and tighten initialize rate limits ([#84](https://github.com/cartesia-ai/cartesia-mcp/issues/84)) ([fc80fc3](https://github.com/cartesia-ai/cartesia-mcp/commit/fc80fc31baabfb2f47c6240b44dee13dd8de3667))
* claude directory tool annotations and voice_id param ([#57](https://github.com/cartesia-ai/cartesia-mcp/issues/57)) ([830d701](https://github.com/cartesia-ai/cartesia-mcp/commit/830d701f64c2eaf39eef0bae3c2d419e6b464026))
* coerce null voice locales to an empty list ([#104](https://github.com/cartesia-ai/cartesia-mcp/issues/104)) ([9853f5f](https://github.com/cartesia-ai/cartesia-mcp/commit/9853f5fc7f8db92a69e42c1eeff7dc87e1f75181))
* correct tool safety annotations and clarify metadata ([#172](https://github.com/cartesia-ai/cartesia-mcp/issues/172)) ([95fb93c](https://github.com/cartesia-ai/cartesia-mcp/commit/95fb93ccbb91ab66aa6eeefd733640a95385db7a))
* count MCP session evictions only at idle cap ([#122](https://github.com/cartesia-ai/cartesia-mcp/issues/122)) ([fb7cdd0](https://github.com/cartesia-ai/cartesia-mcp/commit/fb7cdd0397d7ea7ee31e963a815120a42d84f405))
* **deps:** bump certifi to 2026.10.19 and pin uv 0.13.4 (eMudhra CA compromise) ([#126](https://github.com/cartesia-ai/cartesia-mcp/issues/126)) ([48ceb17](https://github.com/cartesia-ai/cartesia-mcp/commit/48ceb17c03ec6f2cc08d35271de4a2491d893262))
* **deps:** bump python-multipart past CVE-2026-24486 ([#94](https://github.com/cartesia-ai/cartesia-mcp/issues/94)) ([2a4e220](https://github.com/cartesia-ai/cartesia-mcp/commit/2a4e2207f855e2b7fa79cca027fe1af31c8282ab))
* **deps:** burn down 41 of 42 vulnerability findings ([#163](https://github.com/cartesia-ai/cartesia-mcp/issues/163)) ([a607787](https://github.com/cartesia-ai/cartesia-mcp/commit/a60778783724b08b6bb4a210dbf03f41d3b1b082))
* **deps:** pin cartesia Python SDK to v2 (compat with MCP server) ([c2814fe](https://github.com/cartesia-ai/cartesia-mcp/commit/c2814fe937fb88e0a9673b02e21812da6ffecf58))
* **deps:** pin cartesia SDK to v2 until MCP server migrates to v3 API ([59eb044](https://github.com/cartesia-ai/cartesia-mcp/commit/59eb044a6d3c55b6164c1ca78e3f057df843dba4))
* do not count 2026-07-28 requests as new MCP sessions ([#112](https://github.com/cartesia-ai/cartesia-mcp/issues/112)) ([fa283bf](https://github.com/cartesia-ai/cartesia-mcp/commit/fa283bf19346e5641cad6de497d0932eae94a19e))
* escape file IDs in Files API URLs ([#231](https://github.com/cartesia-ai/cartesia-mcp/issues/231)) ([a5cff18](https://github.com/cartesia-ai/cartesia-mcp/commit/a5cff18781da3a1482acc939dbd3a6227e1dbc55))
* evict idle or same-client MCP sessions at cap ([#96](https://github.com/cartesia-ai/cartesia-mcp/issues/96)) ([3d67f47](https://github.com/cartesia-ai/cartesia-mcp/commit/3d67f478ca995b4f3ee69467aaf920d84f41fe9e))
* evict oldest MCP sessions at cap instead of rejecting auth ([#93](https://github.com/cartesia-ai/cartesia-mcp/issues/93)) ([eb5f27d](https://github.com/cartesia-ai/cartesia-mcp/commit/eb5f27d5e7964120797e48efb45a14bbb3b9f8b3))
* give listed tool params an explicit type when they were $ref-only ([#190](https://github.com/cartesia-ai/cartesia-mcp/issues/190)) ([e4b500d](https://github.com/cartesia-ai/cartesia-mcp/commit/e4b500d985c8147bc57891a8438c86f4cc147efa))
* honor per-request retry limits in HTTP tools ([#121](https://github.com/cartesia-ai/cartesia-mcp/issues/121)) ([31e1630](https://github.com/cartesia-ai/cartesia-mcp/commit/31e163052f92c7b1efe9de775fb2d5a7297f3145))
* keep event webhook secrets out of tool inputs ([#180](https://github.com/cartesia-ai/cartesia-mcp/issues/180)) ([4a34bec](https://github.com/cartesia-ai/cartesia-mcp/commit/4a34becf24462a7adbb1faf76c5ef775dfdc832d))
* keep hosted Streamable HTTP sessions stateful ([#82](https://github.com/cartesia-ai/cartesia-mcp/issues/82)) ([8df1ac0](https://github.com/cartesia-ai/cartesia-mcp/commit/8df1ac012c6d4e0acc64e12018216e67ddae5f29))
* keep one live MCP session per client bucket ([#97](https://github.com/cartesia-ai/cartesia-mcp/issues/97)) ([1dce186](https://github.com/cartesia-ai/cartesia-mcp/commit/1dce186d217330543f972964ba1f318419db832b))
* log one JSON object per hosted log record ([#223](https://github.com/cartesia-ai/cartesia-mcp/issues/223)) ([8c061bd](https://github.com/cartesia-ai/cartesia-mcp/commit/8c061bdb9bf5d3c83123a95287a75da779738abf))
* make MCP structured output schemas allow null optionals ([#62](https://github.com/cartesia-ai/cartesia-mcp/issues/62)) ([e7c4679](https://github.com/cartesia-ai/cartesia-mcp/commit/e7c4679b7b7b7a4f920cde910d1c511589dfda86))
* MCP tool return types and smoke test for all tools ([c2e2ffd](https://github.com/cartesia-ai/cartesia-mcp/commit/c2e2ffd57c468c74ef32c3bcd6c45e2b4ce99b90))
* offload sync MCP tools off the uvicorn event loop ([#75](https://github.com/cartesia-ai/cartesia-mcp/issues/75)) ([d650a95](https://github.com/cartesia-ai/cartesia-mcp/commit/d650a95ce84d6cff5433c4d6f696cab008debf85))
* pass say_verbatim through agent tools and document per-call voicemail messages ([#242](https://github.com/cartesia-ai/cartesia-mcp/issues/242)) ([baefcde](https://github.com/cartesia-ai/cartesia-mcp/commit/baefcdeedd86efb049f6428b14a9706d0033d077))
* raise hosted /mcp request rate limits ([#250](https://github.com/cartesia-ai/cartesia-mcp/issues/250)) ([feb14ac](https://github.com/cartesia-ai/cartesia-mcp/commit/feb14ac05c92efd4966e5647c4a7ffb6d3111f1c))
* remove the sunset voice changer tool ([#111](https://github.com/cartesia-ai/cartesia-mcp/issues/111)) ([cb7409a](https://github.com/cartesia-ai/cartesia-mcp/commit/cb7409a58663f2809f501af793e358c9a373f305))
* restrict hosted file_path inputs to the output directory ([#143](https://github.com/cartesia-ai/cartesia-mcp/issues/143)) ([0444ee8](https://github.com/cartesia-ai/cartesia-mcp/commit/0444ee8f5886c2cc3a31ce00d2b058ddc36f9891))
* restrict MCP OAuth redirect URIs to an allowlist ([#67](https://github.com/cartesia-ai/cartesia-mcp/issues/67)) ([7ea3bac](https://github.com/cartesia-ai/cartesia-mcp/commit/7ea3bac8db38b4fd1019b78055526883347a8397))
* return actionable errors for missing hosted file_path ([#129](https://github.com/cartesia-ai/cartesia-mcp/issues/129)) ([8b93fe0](https://github.com/cartesia-ai/cartesia-mcp/commit/8b93fe0ebf5b82a051263b0b280880b6356011a1))
* return bad tool inputs as tool errors and fix STT word timestamps ([#221](https://github.com/cartesia-ai/cartesia-mcp/issues/221)) ([1126d3f](https://github.com/cartesia-ai/cartesia-mcp/commit/1126d3f24477251398ccaa87a31b3618c66cdf2d))
* scope hosted file_path inputs to the calling account ([#157](https://github.com/cartesia-ai/cartesia-mcp/issues/157)) ([b4ea85f](https://github.com/cartesia-ai/cartesia-mcp/commit/b4ea85fab0cf9c4cf77d07c2db08080777a01b52))
* serve hosted MCP statelessly so any replica can answer ([#235](https://github.com/cartesia-ai/cartesia-mcp/issues/235)) ([42c6c58](https://github.com/cartesia-ai/cartesia-mcp/commit/42c6c58f51634e9b913b3b0ad69c974e63b47b9d))
* start plain-text hosted log messages with their level ([#227](https://github.com/cartesia-ai/cartesia-mcp/issues/227)) ([957aa2a](https://github.com/cartesia-ai/cartesia-mcp/commit/957aa2aeadf5070a54ca74f7afdce9216e4a7d85))
* stop hosted MCP from filling ephemeral disk with audio files ([#132](https://github.com/cartesia-ai/cartesia-mcp/issues/132)) ([ccc12b0](https://github.com/cartesia-ai/cartesia-mcp/commit/ccc12b0bb1374ae541d4ff7f7242127a695828a7))
* surface Cartesia API errors in tool responses ([#213](https://github.com/cartesia-ai/cartesia-mcp/issues/213)) ([acffe6c](https://github.com/cartesia-ai/cartesia-mcp/commit/acffe6c06cdcc5221da9b937cd79da6de2d5b75f))
* tag metrics with the service name the logs use ([#246](https://github.com/cartesia-ai/cartesia-mcp/issues/246)) ([b7fefc8](https://github.com/cartesia-ai/cartesia-mcp/commit/b7fefc8c092af1e797e99f89a0f12a0fd5339fa3))
* upgrade node to 26.15.1 ([#249](https://github.com/cartesia-ai/cartesia-mcp/issues/249)) ([cef3348](https://github.com/cartesia-ai/cartesia-mcp/commit/cef3348e595ed3bace0d3a856980fbf8429cf70f))
* use a full-bleed square MCP icon ([#192](https://github.com/cartesia-ai/cartesia-mcp/issues/192)) ([528eef0](https://github.com/cartesia-ai/cartesia-mcp/commit/528eef0d03e054f17e75d5b9b97405059de4e712))


### Documentation

* add local development setup for MCP client testing ([#54](https://github.com/cartesia-ai/cartesia-mcp/issues/54)) ([1d560e6](https://github.com/cartesia-ai/cartesia-mcp/commit/1d560e628e2f4d3a48f1aa452854ba8da0dd2a52))
* add PyPI version badge to README ([c300a42](https://github.com/cartesia-ai/cartesia-mcp/commit/c300a423afa375afa4a739b6d640b33e1c8b9245))
* document hosted MCP session-creation limits ([#106](https://github.com/cartesia-ai/cartesia-mcp/issues/106)) ([277885f](https://github.com/cartesia-ai/cartesia-mcp/commit/277885f80ffca9b4815b4fe2ecce501c47e0f992))
* quick install with Cursor deeplink and add-mcp ([#34](https://github.com/cartesia-ai/cartesia-mcp/issues/34)) ([71e2cca](https://github.com/cartesia-ai/cartesia-mcp/commit/71e2cca1f2443e3d52ae8fa6cc416b84201da0ca))
* **readme:** expand Cursor config and tools reference ([fcce146](https://github.com/cartesia-ai/cartesia-mcp/commit/fcce146cffb3176f4047dc414313c52aa82b1b09))
* **readme:** expand Cursor config and tools reference ([e6dc507](https://github.com/cartesia-ai/cartesia-mcp/commit/e6dc5074a6567433cc36fd898cd2cc3f068ac3a6))
* **readme:** prerequisites, Mintlify link, pip/uvx install, MCP JSON ([8b7d11c](https://github.com/cartesia-ai/cartesia-mcp/commit/8b7d11cd0292ba1ca48010eed3da3b02c3ec5219))
* **readme:** Python 3.13, docs link, pip and uvx installs, valid MCP JSON ([f97f4c2](https://github.com/cartesia-ai/cartesia-mcp/commit/f97f4c254f75cc7c3dae56fbb4760bff0d58c719))
* **readme:** remove redundant Python version badge ([f3f5d2d](https://github.com/cartesia-ai/cartesia-mcp/commit/f3f5d2de4fed21dbe1bbc2c237a37032940144fb))
* **readme:** remove redundant Python version badge ([0c199f7](https://github.com/cartesia-ai/cartesia-mcp/commit/0c199f7039bc9fb45635773ca093f889628f8abe))
* **readme:** simplify setup to uv-only quick start ([82e9693](https://github.com/cartesia-ai/cartesia-mcp/commit/82e9693922fb42d959eef299c5c22576d036ac6e))
* **readme:** simplify setup to uv-only quick start ([e7567ed](https://github.com/cartesia-ai/cartesia-mcp/commit/e7567ed28bc2604e5b11b1ccc9f4d998962eba4a))
* recommend hosted MCP in the README ([#99](https://github.com/cartesia-ai/cartesia-mcp/issues/99)) ([f2690c1](https://github.com/cartesia-ai/cartesia-mcp/commit/f2690c1dd86c6dbd33fc3ffab82c7a22bf54c178))


### Refactors

* use Cartesia/mcp User-Agent for API attribution ([c28e9aa](https://github.com/cartesia-ai/cartesia-mcp/commit/c28e9aa12e826dd78276feff3e5f70c81b6c60fe))


### Chores

* set the next release to 1.0.0 ([c75b3ce](https://github.com/cartesia-ai/cartesia-mcp/commit/c75b3cedda9e7cf0dc16eeace0a9c22373c12ef2))

## [1.19.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.19.0...cartesia-mcp-v1.19.1) (2026-12-18)


### Bug Fixes

* raise hosted /mcp request rate limits ([#250](https://github.com/cartesia-ai/cartesia-mcp/issues/250)) ([feb14ac](https://github.com/cartesia-ai/cartesia-mcp/commit/feb14ac05c92efd4966e5647c4a7ffb6d3111f1c))

## [1.19.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.18.0...cartesia-mcp-v1.19.0) (2026-12-18)


### Features

* classify streamed tool results and time every tool call ([#238](https://github.com/cartesia-ai/cartesia-mcp/issues/238)) ([468c4ce](https://github.com/cartesia-ai/cartesia-mcp/commit/468c4cef6841c207402332de11e63a5ae5d521c7))
* count activated and daily active orgs, and report first calls for Mixpanel ([#240](https://github.com/cartesia-ai/cartesia-mcp/issues/240)) ([c039509](https://github.com/cartesia-ai/cartesia-mcp/commit/c039509eb6823989a7f2b16516715977fb40d983))
* count Cartesia API failures behind tool calls ([#239](https://github.com/cartesia-ai/cartesia-mcp/issues/239)) ([f16afa8](https://github.com/cartesia-ai/cartesia-mcp/commit/f16afa8757a4c29f0b429980f3d4fb575ef366e6))
* count hosted /mcp responses as mcp.http.requests ([#237](https://github.com/cartesia-ai/cartesia-mcp/issues/237)) ([71a52a1](https://github.com/cartesia-ai/cartesia-mcp/commit/71a52a1cc4b8d96d4e6bc2c70f54938627bc88e1))


### Bug Fixes

* tag metrics with the service name the logs use ([#246](https://github.com/cartesia-ai/cartesia-mcp/issues/246)) ([b7fefc8](https://github.com/cartesia-ai/cartesia-mcp/commit/b7fefc8c092af1e797e99f89a0f12a0fd5339fa3))
* upgrade node to 26.15.1 ([#249](https://github.com/cartesia-ai/cartesia-mcp/issues/249)) ([cef3348](https://github.com/cartesia-ai/cartesia-mcp/commit/cef3348e595ed3bace0d3a856980fbf8429cf70f))

## [1.18.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.17.0...cartesia-mcp-v1.18.0) (2026-12-18)


### Features

* bump cartesia SDK to 5.7.0 for per-language initial messages ([#245](https://github.com/cartesia-ai/cartesia-mcp/issues/245)) ([443ce32](https://github.com/cartesia-ai/cartesia-mcp/commit/443ce32653d9b0ca5615d473f4e4d40c16ce32ff))

## [1.17.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.16.0...cartesia-mcp-v1.17.0) (2026-12-17)


### Features

* bump cartesia SDK to 5.6 and wire new surfaces ([#230](https://github.com/cartesia-ai/cartesia-mcp/issues/230)) ([c03c278](https://github.com/cartesia-ai/cartesia-mcp/commit/c03c27832bed0e095bea35742a233d7b5fc4783b))
* log hosted OAuth steps and count them as mcp.oauth.steps ([#233](https://github.com/cartesia-ai/cartesia-mcp/issues/233)) ([28428c4](https://github.com/cartesia-ai/cartesia-mcp/commit/28428c4bc2044b2d6da46c408796e36ae9487dac))

## [1.16.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.15.4...cartesia-mcp-v1.16.0) (2026-12-16)


### Features

* tell missing from invalid tokens on hosted /mcp 401s ([#234](https://github.com/cartesia-ai/cartesia-mcp/issues/234)) ([2a3a515](https://github.com/cartesia-ai/cartesia-mcp/commit/2a3a51536913925622c49dc588ef7062783fcdc0))


### Bug Fixes

* serve hosted MCP statelessly so any replica can answer ([#235](https://github.com/cartesia-ai/cartesia-mcp/issues/235)) ([42c6c58](https://github.com/cartesia-ai/cartesia-mcp/commit/42c6c58f51634e9b913b3b0ad69c974e63b47b9d))

## [1.15.4](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.15.3...cartesia-mcp-v1.15.4) (2026-12-16)


### Bug Fixes

* escape file IDs in Files API URLs ([#231](https://github.com/cartesia-ai/cartesia-mcp/issues/231)) ([a5cff18](https://github.com/cartesia-ai/cartesia-mcp/commit/a5cff18781da3a1482acc939dbd3a6227e1dbc55))

## [1.15.3](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.15.2...cartesia-mcp-v1.15.3) (2026-12-15)


### Bug Fixes

* start plain-text hosted log messages with their level ([#227](https://github.com/cartesia-ai/cartesia-mcp/issues/227)) ([957aa2a](https://github.com/cartesia-ai/cartesia-mcp/commit/957aa2aeadf5070a54ca74f7afdce9216e4a7d85))

## [1.15.2](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.15.1...cartesia-mcp-v1.15.2) (2026-12-15)


### Bug Fixes

* log one JSON object per hosted log record ([#223](https://github.com/cartesia-ai/cartesia-mcp/issues/223)) ([8c061bd](https://github.com/cartesia-ai/cartesia-mcp/commit/8c061bdb9bf5d3c83123a95287a75da779738abf))

## [1.15.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.15.0...cartesia-mcp-v1.15.1) (2026-12-14)


### Bug Fixes

* return bad tool inputs as tool errors and fix STT word timestamps ([#221](https://github.com/cartesia-ai/cartesia-mcp/issues/221)) ([1126d3f](https://github.com/cartesia-ai/cartesia-mcp/commit/1126d3f24477251398ccaa87a31b3618c66cdf2d))

## [1.15.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.14.2...cartesia-mcp-v1.15.0) (2026-12-14)


### Features

* serve cartesia skills through list_skills and get_skill tools ([#217](https://github.com/cartesia-ai/cartesia-mcp/issues/217)) ([2fd7513](https://github.com/cartesia-ai/cartesia-mcp/commit/2fd751317f1919d9e9069ce48baa2f89dce853d6))

## [1.14.2](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.14.1...cartesia-mcp-v1.14.2) (2026-12-10)


### Bug Fixes

* attribute stateless MCP clients in hosted request logs ([#215](https://github.com/cartesia-ai/cartesia-mcp/issues/215)) ([cfbfce5](https://github.com/cartesia-ai/cartesia-mcp/commit/cfbfce5f5c0c18e1dce69c286c51c458988e500f))

## [1.14.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.14.0...cartesia-mcp-v1.14.1) (2026-12-10)


### Bug Fixes

* surface Cartesia API errors in tool responses ([#213](https://github.com/cartesia-ai/cartesia-mcp/issues/213)) ([acffe6c](https://github.com/cartesia-ai/cartesia-mcp/commit/acffe6c06cdcc5221da9b937cd79da6de2d5b75f))

## [1.14.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.13.0...cartesia-mcp-v1.14.0) (2026-12-10)


### Features

* move event webhook tools to the v1 webhooks api and remove create_event_webhook ([f2ac7b3](https://github.com/cartesia-ai/cartesia-mcp/commit/f2ac7b3a538d078f9b37bc43d68112259fec0c0e))

## [1.13.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.12.0...cartesia-mcp-v1.13.0) (2026-12-10)


### Features

* add agent traffic allocation tools ([#209](https://github.com/cartesia-ai/cartesia-mcp/issues/209)) ([f73eea1](https://github.com/cartesia-ai/cartesia-mcp/commit/f73eea1b51b6090430ce05d65c3d8740f1cf5735))

## [1.12.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.11.0...cartesia-mcp-v1.12.0) (2026-12-09)


### Features

* add send_feedback tool for hosted feedback ([#207](https://github.com/cartesia-ai/cartesia-mcp/issues/207)) ([8c69d4c](https://github.com/cartesia-ai/cartesia-mcp/commit/8c69d4cd7aec779524ae2c4045e8115575cf3535))

## [1.11.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.10.0...cartesia-mcp-v1.11.0) (2026-12-05)


### Features

* publish to the MCP Registry as ai.cartesia/mcp ([#200](https://github.com/cartesia-ai/cartesia-mcp/issues/200)) ([8a0f045](https://github.com/cartesia-ai/cartesia-mcp/commit/8a0f04511081c840f08a8ebf48c601f645febd8b))

## [1.10.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.9.0...cartesia-mcp-v1.10.0) (2026-12-05)


### Features

* allow antigravity oauth callbacks ([#198](https://github.com/cartesia-ai/cartesia-mcp/issues/198)) ([d875958](https://github.com/cartesia-ai/cartesia-mcp/commit/d875958d9bc2b9f916504a60f9217952d2ad042e))

## [1.9.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.8.0...cartesia-mcp-v1.9.0) (2026-12-04)


### Features

* add whoami tool ([#196](https://github.com/cartesia-ai/cartesia-mcp/issues/196)) ([bdd369b](https://github.com/cartesia-ai/cartesia-mcp/commit/bdd369b1c73fbbf2359f3ebd9bb5ac54190cc4f8))

## [1.8.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.7.2...cartesia-mcp-v1.8.0) (2026-12-01)


### Features

* check the Cloudflare origin secret on MCP and OAuth routes ([#194](https://github.com/cartesia-ai/cartesia-mcp/issues/194)) ([d477b8b](https://github.com/cartesia-ai/cartesia-mcp/commit/d477b8bcf80061b998957344d62cdeeeda4436d9))

## [1.7.2](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.7.1...cartesia-mcp-v1.7.2) (2026-12-01)


### Bug Fixes

* use a full-bleed square MCP icon ([#192](https://github.com/cartesia-ai/cartesia-mcp/issues/192)) ([528eef0](https://github.com/cartesia-ai/cartesia-mcp/commit/528eef0d03e054f17e75d5b9b97405059de4e712))

## [1.7.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.7.0...cartesia-mcp-v1.7.1) (2026-12-01)


### Bug Fixes

* give listed tool params an explicit type when they were $ref-only ([#190](https://github.com/cartesia-ai/cartesia-mcp/issues/190)) ([e4b500d](https://github.com/cartesia-ai/cartesia-mcp/commit/e4b500d985c8147bc57891a8438c86f4cc147efa))

## [1.7.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.6.0...cartesia-mcp-v1.7.0) (2026-12-01)


### Features

* log origin secret and CDN presence on MCP requests ([#188](https://github.com/cartesia-ai/cartesia-mcp/issues/188)) ([a262224](https://github.com/cartesia-ai/cartesia-mcp/commit/a262224575c78fbe4fdf2b3fba0c8136f87db898))

## [1.6.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.5.0...cartesia-mcp-v1.6.0) (2026-12-01)


### Features

* encrypt stored MCP credentials at rest ([#185](https://github.com/cartesia-ai/cartesia-mcp/issues/185)) ([54ecffc](https://github.com/cartesia-ai/cartesia-mcp/commit/54ecffcb12b47585a19f077d4fb83f94f8285d67))

## [1.5.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.4.1...cartesia-mcp-v1.5.0) (2026-11-30)


### Features

* serve the claude directory toolset on /mcp-claude ([#181](https://github.com/cartesia-ai/cartesia-mcp/issues/181)) ([9a001d3](https://github.com/cartesia-ai/cartesia-mcp/commit/9a001d379ccde75f1bdc8b1539510fc4474e0967))

## [1.4.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.4.0...cartesia-mcp-v1.4.1) (2026-11-30)


### Bug Fixes

* keep event webhook secrets out of tool inputs ([#180](https://github.com/cartesia-ai/cartesia-mcp/issues/180)) ([4a34bec](https://github.com/cartesia-ai/cartesia-mcp/commit/4a34becf24462a7adbb1faf76c5ef775dfdc832d))

## [1.4.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.3.0...cartesia-mcp-v1.4.0) (2026-11-30)


### Features

* allow Cloudflare MCP server portal OAuth callback ([#182](https://github.com/cartesia-ai/cartesia-mcp/issues/182)) ([22b0585](https://github.com/cartesia-ai/cartesia-mcp/commit/22b05850c8ca36bb20fd01b1adcfa795d6b147cd))


### Bug Fixes

* **deps:** burn down 41 of 42 vulnerability findings ([#163](https://github.com/cartesia-ai/cartesia-mcp/issues/163)) ([a607787](https://github.com/cartesia-ai/cartesia-mcp/commit/a60778783724b08b6bb4a210dbf03f41d3b1b082))

## [1.3.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.2.0...cartesia-mcp-v1.3.0) (2026-11-26)


### Features

* remove the agent prompts that the agent skills replace ([#174](https://github.com/cartesia-ai/cartesia-mcp/issues/174)) ([d9a2d31](https://github.com/cartesia-ai/cartesia-mcp/commit/d9a2d31b78975ad1d8a91fa972a865757f3bf502))


### Bug Fixes

* address Codex plugin review findings ([#175](https://github.com/cartesia-ai/cartesia-mcp/issues/175)) ([4eee800](https://github.com/cartesia-ai/cartesia-mcp/commit/4eee800ff31a1d7522ea2f9d48e699f244723fce))

## [1.2.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.1.0...cartesia-mcp-v1.2.0) (2026-11-24)


### Features

* add an inline player for text_to_speech ([#164](https://github.com/cartesia-ai/cartesia-mcp/issues/164)) ([a6d626c](https://github.com/cartesia-ai/cartesia-mcp/commit/a6d626c6a572eb5b15dcceba11858ca097a25eb7))
* expand MCP OAuth redirect allowlist for major clients ([#169](https://github.com/cartesia-ai/cartesia-mcp/issues/169)) ([2344be5](https://github.com/cartesia-ai/cartesia-mcp/commit/2344be5d038bd63e42254f51706ed718ddb45769))
* serve OpenAI Apps domain-verification challenge ([#170](https://github.com/cartesia-ai/cartesia-mcp/issues/170)) ([b76bb24](https://github.com/cartesia-ai/cartesia-mcp/commit/b76bb24b307f89493edc699c792eb04c599f483d))


### Bug Fixes

* correct tool safety annotations and clarify metadata ([#172](https://github.com/cartesia-ai/cartesia-mcp/issues/172)) ([95fb93c](https://github.com/cartesia-ai/cartesia-mcp/commit/95fb93ccbb91ab66aa6eeefd733640a95385db7a))

## [1.1.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v1.0.0...cartesia-mcp-v1.1.0) (2026-11-21)


### Features

* log MCP host clientInfo on hosted /mcp requests ([#166](https://github.com/cartesia-ai/cartesia-mcp/issues/166)) ([1f76b7c](https://github.com/cartesia-ai/cartesia-mcp/commit/1f76b7ca57003b470964565239f99103ca04bbd9))

## [1.0.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.34.1...cartesia-mcp-v1.0.0) (2026-11-18)


### ⚠ BREAKING CHANGES

* manage the full Managed Agents lifecycle from the MCP ([#156](https://github.com/cartesia-ai/cartesia-mcp/issues/156)). Requires the Cartesia SDK 5.1.0.

### Features

* manage the full Managed Agents lifecycle from the MCP ([#156](https://github.com/cartesia-ai/cartesia-mcp/issues/156)) ([682b4da](https://github.com/cartesia-ai/cartesia-mcp/commit/682b4da2d20705a126c9961ec0f4d731ce63fe91))

This is the first stable release of the Managed Agents tools. From the MCP you can build an agent and run it: create and update the agent, attach tools, a knowledge base, a webhook, metrics, and a phone number, place calls, and read the transcript, logs, and metric results. `create_agent` and `get_agent` return a Playground link.

* Knowledge documents come from text, a `file_id`, or a local `file_path` on the machine running the MCP. The hosted server takes text or a `file_id`.
* Tools that dial a person or buy a number are marked open-world and ask the client to confirm the target first. Webhook and tool secrets are write-only.

## [0.34.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.34.0...cartesia-mcp-v0.34.1) (2026-11-18)


### Bug Fixes

* scope hosted file_path inputs to the calling account ([#157](https://github.com/cartesia-ai/cartesia-mcp/issues/157)) ([b4ea85f](https://github.com/cartesia-ai/cartesia-mcp/commit/b4ea85fab0cf9c4cf77d07c2db08080777a01b52))

## [0.34.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.33.0...cartesia-mcp-v0.34.0) (2026-11-17)


### Features

* log hosted file_path decisions by class ([#158](https://github.com/cartesia-ai/cartesia-mcp/issues/158)) ([c760995](https://github.com/cartesia-ai/cartesia-mcp/commit/c7609959b5b8fa98178b68997bec76ecf1b69f38))

## [0.33.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.32.0...cartesia-mcp-v0.33.0) (2026-11-14)


### Features

* trim output schemas, smoke-test the built wheel, pre-1.0 breaking bumps ([#153](https://github.com/cartesia-ai/cartesia-mcp/issues/153)) ([1adf2c9](https://github.com/cartesia-ai/cartesia-mcp/commit/1adf2c9d555e26b8b2cd46ffbcef1d39481bb4b1))

## [0.32.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.31.0...cartesia-mcp-v0.32.0) (2026-11-14)


### Features

* describe tool parameters in JSON schema and drop request_options ([#144](https://github.com/cartesia-ai/cartesia-mcp/issues/144)) ([36c026f](https://github.com/cartesia-ai/cartesia-mcp/commit/36c026f06731433bda34f81201533aebc06d8b2f))
* pool SDK HTTP connections and add workflow prompts ([#147](https://github.com/cartesia-ai/cartesia-mcp/issues/147)) ([5fa2c4f](https://github.com/cartesia-ai/cartesia-mcp/commit/5fa2c4f39473c5c7995dde7228948527dcaac074))
* publish to the official MCP Registry ([#146](https://github.com/cartesia-ai/cartesia-mcp/issues/146)) ([a846633](https://github.com/cartesia-ai/cartesia-mcp/commit/a846633be1dc7f10c24021f9b3bb899c1e38da7f))


### Bug Fixes

* restrict hosted file_path inputs to the output directory ([#143](https://github.com/cartesia-ai/cartesia-mcp/issues/143)) ([0444ee8](https://github.com/cartesia-ai/cartesia-mcp/commit/0444ee8f5886c2cc3a31ce00d2b058ddc36f9891))

## [0.31.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.30.0...cartesia-mcp-v0.31.0) (2026-11-13)


### Features

* allowlist Devin HTTPS OAuth callback for hosted MCP ([#139](https://github.com/cartesia-ai/cartesia-mcp/issues/139)) ([d74c4a4](https://github.com/cartesia-ai/cartesia-mcp/commit/d74c4a429080a003cd069cbe1f63aea972d89179))
* make Cartesia icon discoverable by favicon scrapers ([#140](https://github.com/cartesia-ai/cartesia-mcp/issues/140)) ([4bd5246](https://github.com/cartesia-ai/cartesia-mcp/commit/4bd5246dc61bfc209331bce7f51a438b599284b0))

## [0.30.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.29.0...cartesia-mcp-v0.30.0) (2026-11-07)


### Features

* add list_agent_models MCP tool for Managed Agents LLMs ([#137](https://github.com/cartesia-ai/cartesia-mcp/issues/137)) ([8cc0d0d](https://github.com/cartesia-ai/cartesia-mcp/commit/8cc0d0d8f34e94116bc8085b01142744147bf46c))

## [0.29.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.28.1...cartesia-mcp-v0.29.0) (2026-11-05)


### Features

* **models:** describe supported synthesis languages ([#134](https://github.com/cartesia-ai/cartesia-mcp/issues/134)) ([b3afcd1](https://github.com/cartesia-ai/cartesia-mcp/commit/b3afcd18ac9588495e004bd0de0c15e675de53e4))
* reuse a stored API key when the same MCP client reconnects ([#136](https://github.com/cartesia-ai/cartesia-mcp/issues/136)) ([8cdb800](https://github.com/cartesia-ai/cartesia-mcp/commit/8cdb8002090337dd641c34f4e44df8aebc009929))

## [0.28.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.28.0...cartesia-mcp-v0.28.1) (2026-10-30)


### Bug Fixes

* stop hosted MCP from filling ephemeral disk with audio files ([#132](https://github.com/cartesia-ai/cartesia-mcp/issues/132)) ([ccc12b0](https://github.com/cartesia-ai/cartesia-mcp/commit/ccc12b0bb1374ae541d4ff7f7242127a695828a7))

## [0.28.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.27.1...cartesia-mcp-v0.28.0) (2026-10-27)


### Features

* write text_to_speech audio to a local output_path ([#130](https://github.com/cartesia-ai/cartesia-mcp/issues/130)) ([437ec96](https://github.com/cartesia-ai/cartesia-mcp/commit/437ec962f3d3f5fbf02dd92f12063efcf247efe3))


### Bug Fixes

* return actionable errors for missing hosted file_path ([#129](https://github.com/cartesia-ai/cartesia-mcp/issues/129)) ([8b93fe0](https://github.com/cartesia-ai/cartesia-mcp/commit/8b93fe0ebf5b82a051263b0b280880b6356011a1))

## [0.27.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.27.0...cartesia-mcp-v0.27.1) (2026-10-23)


### Bug Fixes

* **deps:** bump certifi to 2026.10.19 and pin uv 0.13.4 (eMudhra CA compromise) ([#126](https://github.com/cartesia-ai/cartesia-mcp/issues/126)) ([48ceb17](https://github.com/cartesia-ai/cartesia-mcp/commit/48ceb17c03ec6f2cc08d35271de4a2491d893262))

## [0.27.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.26.1...cartesia-mcp-v0.27.0) (2026-10-20)


### Features

* add list_models MCP tool for GET /models ([#124](https://github.com/cartesia-ai/cartesia-mcp/issues/124)) ([58cb285](https://github.com/cartesia-ai/cartesia-mcp/commit/58cb2850782f6e8fbc33ad19bbdf56cedf1bb5c8))

## [0.26.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.26.0...cartesia-mcp-v0.26.1) (2026-10-08)


### Bug Fixes

* count MCP session evictions only at idle cap ([#122](https://github.com/cartesia-ai/cartesia-mcp/issues/122)) ([fb7cdd0](https://github.com/cartesia-ai/cartesia-mcp/commit/fb7cdd0397d7ea7ee31e963a815120a42d84f405))
* honor per-request retry limits in HTTP tools ([#121](https://github.com/cartesia-ai/cartesia-mcp/issues/121)) ([31e1630](https://github.com/cartesia-ai/cartesia-mcp/commit/31e163052f92c7b1efe9de775fb2d5a7297f3145))

## [0.26.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.25.0...cartesia-mcp-v0.26.0) (2026-09-30)


### Features

* add list_accents MCP tool ([#117](https://github.com/cartesia-ai/cartesia-mcp/issues/117)) ([e87ffb0](https://github.com/cartesia-ai/cartesia-mcp/commit/e87ffb062944b2e0a09ce36c56cb438f83da5d82))

## [0.25.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.24.1...cartesia-mcp-v0.25.0) (2026-09-30)


### Features

* accept accent on instant voice clone ([#114](https://github.com/cartesia-ai/cartesia-mcp/issues/114)) ([50799a8](https://github.com/cartesia-ai/cartesia-mcp/commit/50799a8a84502c612440d4aee2d139ca92b33b52))

## [0.24.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.24.0...cartesia-mcp-v0.24.1) (2026-09-29)


### Bug Fixes

* do not count 2026-07-28 requests as new MCP sessions ([#112](https://github.com/cartesia-ai/cartesia-mcp/issues/112)) ([fa283bf](https://github.com/cartesia-ai/cartesia-mcp/commit/fa283bf19346e5641cad6de497d0932eae94a19e))

## [0.24.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.23.0...cartesia-mcp-v0.24.0) (2026-09-29)


### Features

* keep hosted MCP sessions idle for 30 minutes ([#108](https://github.com/cartesia-ai/cartesia-mcp/issues/108)) ([7412e09](https://github.com/cartesia-ai/cartesia-mcp/commit/7412e096eef7332bb596bb36ae9231142a8c69a9))
* log hosted MCP tool name and outcome ([#109](https://github.com/cartesia-ai/cartesia-mcp/issues/109)) ([eebe6d6](https://github.com/cartesia-ai/cartesia-mcp/commit/eebe6d66c53b7a4017c60243c710c4a35dc86837))


### Bug Fixes

* remove the sunset voice changer tool ([#111](https://github.com/cartesia-ai/cartesia-mcp/issues/111)) ([cb7409a](https://github.com/cartesia-ai/cartesia-mcp/commit/cb7409a58663f2809f501af793e358c9a373f305))

## [0.23.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.22.3...cartesia-mcp-v0.23.0) (2026-09-29)


### Features

* accept file_id on speech, voice change, and clone ([#105](https://github.com/cartesia-ai/cartesia-mcp/issues/105)) ([6e6fc7a](https://github.com/cartesia-ai/cartesia-mcp/commit/6e6fc7a587919b4c701ea90299e927e2a61145d0))


### Bug Fixes

* coerce null voice locales to an empty list ([#104](https://github.com/cartesia-ai/cartesia-mcp/issues/104)) ([9853f5f](https://github.com/cartesia-ai/cartesia-mcp/commit/9853f5fc7f8db92a69e42c1eeff7dc87e1f75181))


### Documentation

* document hosted MCP session-creation limits ([#106](https://github.com/cartesia-ai/cartesia-mcp/issues/106)) ([277885f](https://github.com/cartesia-ai/cartesia-mcp/commit/277885f80ffca9b4815b4fe2ecce501c47e0f992))

## [0.22.3](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.22.2...cartesia-mcp-v0.22.3) (2026-09-21)


### Documentation

* recommend hosted MCP in the README ([#99](https://github.com/cartesia-ai/cartesia-mcp/issues/99)) ([f2690c1](https://github.com/cartesia-ai/cartesia-mcp/commit/f2690c1dd86c6dbd33fc3ffab82c7a22bf54c178))

## [0.22.2](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.22.1...cartesia-mcp-v0.22.2) (2026-09-21)


### Bug Fixes

* keep one live MCP session per client bucket ([#97](https://github.com/cartesia-ai/cartesia-mcp/issues/97)) ([1dce186](https://github.com/cartesia-ai/cartesia-mcp/commit/1dce186d217330543f972964ba1f318419db832b))

## [0.22.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.22.0...cartesia-mcp-v0.22.1) (2026-09-17)


### Bug Fixes

* **deps:** bump python-multipart past CVE-2026-24486 ([#94](https://github.com/cartesia-ai/cartesia-mcp/issues/94)) ([2a4e220](https://github.com/cartesia-ai/cartesia-mcp/commit/2a4e2207f855e2b7fa79cca027fe1af31c8282ab))
* evict idle or same-client MCP sessions at cap ([#96](https://github.com/cartesia-ai/cartesia-mcp/issues/96)) ([3d67f47](https://github.com/cartesia-ai/cartesia-mcp/commit/3d67f478ca995b4f3ee69467aaf920d84f41fe9e))

## [0.22.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.21.0...cartesia-mcp-v0.22.0) (2026-09-09)


### Features

* add case_sensitive on pronunciation dict items ([#90](https://github.com/cartesia-ai/cartesia-mcp/issues/90)) ([f2303fb](https://github.com/cartesia-ai/cartesia-mcp/commit/f2303fb12456cff968058e49d4fa8d79a47251fa))
* instrument hosted HTTP with Datadog APM ([#89](https://github.com/cartesia-ai/cartesia-mcp/issues/89)) ([20a7314](https://github.com/cartesia-ai/cartesia-mcp/commit/20a7314f614b7384cb49e0977ca18c60d5a39b64))


### Bug Fixes

* evict oldest MCP sessions at cap instead of rejecting auth ([#93](https://github.com/cartesia-ai/cartesia-mcp/issues/93)) ([eb5f27d](https://github.com/cartesia-ai/cartesia-mcp/commit/eb5f27d5e7964120797e48efb45a14bbb3b9f8b3))

## [0.21.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.20.0...cartesia-mcp-v0.21.0) (2026-08-27)


### Features

* add voice accent attach and detach tools ([#87](https://github.com/cartesia-ai/cartesia-mcp/issues/87)) ([05c2e5f](https://github.com/cartesia-ai/cartesia-mcp/commit/05c2e5f39a372eb1e5b42fe54348dbe6bbb4250f))

## [0.20.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.19.0...cartesia-mcp-v0.20.0) (2026-08-20)


### Features

* advertise Cartesia icon and use cartesia as the client name ([#85](https://github.com/cartesia-ai/cartesia-mcp/issues/85)) ([5a658db](https://github.com/cartesia-ai/cartesia-mcp/commit/5a658db9767cc805b23deb6db12539578354b0dd))
* log owner and JSON-RPC method on hosted /mcp ([#81](https://github.com/cartesia-ai/cartesia-mcp/issues/81)) ([80d9590](https://github.com/cartesia-ai/cartesia-mcp/commit/80d9590aff61f9f2b2c6b7da66e923552eed8a03))
* rate-limit hosted Streamable HTTP /mcp ([#80](https://github.com/cartesia-ai/cartesia-mcp/issues/80)) ([b6df5da](https://github.com/cartesia-ai/cartesia-mcp/commit/b6df5dab381639687f7d62f10d2047deafe40e99))


### Bug Fixes

* cap hosted MCP sessions and tighten initialize rate limits ([#84](https://github.com/cartesia-ai/cartesia-mcp/issues/84)) ([fc80fc3](https://github.com/cartesia-ai/cartesia-mcp/commit/fc80fc31baabfb2f47c6240b44dee13dd8de3667))
* keep hosted Streamable HTTP sessions stateful ([#82](https://github.com/cartesia-ai/cartesia-mcp/issues/82)) ([8df1ac0](https://github.com/cartesia-ai/cartesia-mcp/commit/8df1ac012c6d4e0acc64e12018216e67ddae5f29))

## [0.19.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.18.2...cartesia-mcp-v0.19.0) (2026-08-14)


### Features

* default Cartesia-Version to 2026-08-14 ([#78](https://github.com/cartesia-ai/cartesia-mcp/issues/78)) ([a2d54b3](https://github.com/cartesia-ai/cartesia-mcp/commit/a2d54b3706742264bdf93feb05cfd1bcf3110916))

## [0.18.2](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.18.1...cartesia-mcp-v0.18.2) (2026-07-31)


### Bug Fixes

* offload sync MCP tools off the uvicorn event loop ([#75](https://github.com/cartesia-ai/cartesia-mcp/issues/75)) ([d650a95](https://github.com/cartesia-ai/cartesia-mcp/commit/d650a95ce84d6cff5433c4d6f696cab008debf85))

## [0.18.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.18.0...cartesia-mcp-v0.18.1) (2026-07-25)


### Bug Fixes

* allow Cursor, Claude.com, and VS Code Web OAuth redirects ([#73](https://github.com/cartesia-ai/cartesia-mcp/issues/73)) ([c33db71](https://github.com/cartesia-ai/cartesia-mcp/commit/c33db71ef76c0997a6975a7a3ce4aa005ddc3023))

## [0.18.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.17.1...cartesia-mcp-v0.18.0) (2026-07-25)


### Features

* expire idle MCP OAuth client registrations ([#71](https://github.com/cartesia-ai/cartesia-mcp/issues/71)) ([d2d8e95](https://github.com/cartesia-ai/cartesia-mcp/commit/d2d8e95b8625a8310a2b045e623008b4125638cf))
* expose pending OAuth session metadata for Connect UI ([#69](https://github.com/cartesia-ai/cartesia-mcp/issues/69)) ([e024e8a](https://github.com/cartesia-ai/cartesia-mcp/commit/e024e8ada1ef0faff63c82ba47a7ca04afe8bf97))
* rate-limit MCP OAuth dynamic client registration ([#70](https://github.com/cartesia-ai/cartesia-mcp/issues/70)) ([b8f4cdb](https://github.com/cartesia-ai/cartesia-mcp/commit/b8f4cdbbae682503cd6a6b6e67abdbbf95602af8))

## [0.17.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.17.0...cartesia-mcp-v0.17.1) (2026-07-24)


### Bug Fixes

* restrict MCP OAuth redirect URIs to an allowlist ([#67](https://github.com/cartesia-ai/cartesia-mcp/issues/67)) ([7ea3bac](https://github.com/cartesia-ai/cartesia-mcp/commit/7ea3bac8db38b4fd1019b78055526883347a8397))

## [0.17.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.16.1...cartesia-mcp-v0.17.0) (2026-07-23)


### Features

* use SDK localize language, gender, and dialect types ([#65](https://github.com/cartesia-ai/cartesia-mcp/issues/65)) ([79d47e8](https://github.com/cartesia-ai/cartesia-mcp/commit/79d47e81dbd56fe28fbad71c21f153fb33a0d678))

## [0.16.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.16.0...cartesia-mcp-v0.16.1) (2026-07-15)


### Bug Fixes

* make MCP structured output schemas allow null optionals ([#62](https://github.com/cartesia-ai/cartesia-mcp/issues/62)) ([e7c4679](https://github.com/cartesia-ai/cartesia-mcp/commit/e7c4679b7b7b7a4f920cde910d1c511589dfda86))

## [0.16.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.15.0...cartesia-mcp-v0.16.0) (2026-07-14)


### Features

* persist hosted OAuth tokens in Redis with refresh ([#60](https://github.com/cartesia-ai/cartesia-mcp/issues/60)) ([02718c3](https://github.com/cartesia-ai/cartesia-mcp/commit/02718c38076a9513b8de4f960cbbd2dcc4e7425a))

## [0.15.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.14.1...cartesia-mcp-v0.15.0) (2026-07-14)


### Features

* add group_by to get_credit_usage MCP tool ([#58](https://github.com/cartesia-ai/cartesia-mcp/issues/58)) ([ce846d4](https://github.com/cartesia-ai/cartesia-mcp/commit/ce846d4e0d0b1692e02a15ee4907430ae3c867b6))

## [0.14.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.14.0...cartesia-mcp-v0.14.1) (2026-07-09)


### Bug Fixes

* claude directory tool annotations and voice_id param ([#57](https://github.com/cartesia-ai/cartesia-mcp/issues/57)) ([830d701](https://github.com/cartesia-ai/cartesia-mcp/commit/830d701f64c2eaf39eef0bae3c2d419e6b464026))


### Documentation

* add local development setup for MCP client testing ([#54](https://github.com/cartesia-ai/cartesia-mcp/issues/54)) ([1d560e6](https://github.com/cartesia-ai/cartesia-mcp/commit/1d560e628e2f4d3a48f1aa452854ba8da0dd2a52))

## [0.14.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.13.0...cartesia-mcp-v0.14.0) (2026-07-06)


### Features

* persist TTS to cloud and return download URLs ([#52](https://github.com/cartesia-ai/cartesia-mcp/issues/52)) ([da432cd](https://github.com/cartesia-ai/cartesia-mcp/commit/da432cdc35805ebff09e530ab1a8c6bc2d1c98b3))

## [0.13.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.12.0...cartesia-mcp-v0.13.0) (2026-07-06)


### Features

* add MCP tools for files API ([#50](https://github.com/cartesia-ai/cartesia-mcp/issues/50)) ([8f00d76](https://github.com/cartesia-ai/cartesia-mcp/commit/8f00d76d6a21d515a09f69003cfe21978521e99c))

## [0.12.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.11.0...cartesia-mcp-v0.12.0) (2026-07-02)


### Features

* hide admin-only MCP tools without admin credential ([#48](https://github.com/cartesia-ai/cartesia-mcp/issues/48)) ([7c23dc4](https://github.com/cartesia-ai/cartesia-mcp/commit/7c23dc4197c21466dd3762c1a9235e28fb734a10))

## [0.11.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.10.0...cartesia-mcp-v0.11.0) (2026-07-02)


### Features

* add Claude directory tool annotations and fix OAuth resource URL ([#46](https://github.com/cartesia-ai/cartesia-mcp/issues/46)) ([ac9e470](https://github.com/cartesia-ai/cartesia-mcp/commit/ac9e470c899973daa1c570bef4176dec3d527c67))

## [0.10.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.9.0...cartesia-mcp-v0.10.0) (2026-06-30)


### Features

* hosted Streamable HTTP MCP with OAuth ([#43](https://github.com/cartesia-ai/cartesia-mcp/issues/43)) ([3315acf](https://github.com/cartesia-ai/cartesia-mcp/commit/3315acf0ba7b6fe318659e8fd91af83b11de6416))

## [0.9.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.8.0...cartesia-mcp-v0.9.0) (2026-06-29)


### Features

* upgrade cartesia-mcp to cartesia-python v3 ([#41](https://github.com/cartesia-ai/cartesia-mcp/issues/41)) ([edeb67a](https://github.com/cartesia-ai/cartesia-mcp/commit/edeb67ad7823d4798a0de46d4fd519464a5bd7b2))

## [0.8.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.7.0...cartesia-mcp-v0.8.0) (2026-06-24)


### Features

* add batch and stream modes to speech_to_text ([#38](https://github.com/cartesia-ai/cartesia-mcp/issues/38)) ([1b94f48](https://github.com/cartesia-ai/cartesia-mcp/commit/1b94f489a5a67e8366f52fb44c832a35df1bf077))

## [0.7.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.6.1...cartesia-mcp-v0.7.0) (2026-06-24)


### Features

* stream speech_to_text over STT WebSocket ([#36](https://github.com/cartesia-ai/cartesia-mcp/issues/36)) ([3675425](https://github.com/cartesia-ai/cartesia-mcp/commit/3675425955799239989c79b97a8eed148c6169bf))

## [0.6.1](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.6.0...cartesia-mcp-v0.6.1) (2026-06-03)


### Documentation

* quick install with Cursor deeplink and add-mcp ([#34](https://github.com/cartesia-ai/cartesia-mcp/issues/34)) ([71e2cca](https://github.com/cartesia-ai/cartesia-mcp/commit/71e2cca1f2443e3d52ae8fa6cc416b84201da0ca))

## [0.6.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.5.0...cartesia-mcp-v0.6.0) (2026-06-02)


### Features

* Cartesia/mcp User-Agent for API attribution ([c474568](https://github.com/cartesia-ai/cartesia-mcp/commit/c4745688378dc24b827743029488522854addfb5))
* send client attribution headers on API requests ([0373b8f](https://github.com/cartesia-ai/cartesia-mcp/commit/0373b8f10e4f325b3fe3b3e5db6dd0ce9492eb3e))


### Refactors

* use Cartesia/mcp User-Agent for API attribution ([c28e9aa](https://github.com/cartesia-ai/cartesia-mcp/commit/c28e9aa12e826dd78276feff3e5f70c81b6c60fe))

## [0.5.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.4.0...cartesia-mcp-v0.5.0) (2026-06-01)


### Features

* add optional CARTESIA_ADMIN_API_KEY for admin-only tools ([#27](https://github.com/cartesia-ai/cartesia-mcp/issues/27)) ([69a4722](https://github.com/cartesia-ai/cartesia-mcp/commit/69a47223086428903b238e20d7fc3ca582695b83))
* add optional CARTESIA_ADMIN_API_KEY for admin-only tools ([#27](https://github.com/cartesia-ai/cartesia-mcp/issues/27)) ([89cc2d4](https://github.com/cartesia-ai/cartesia-mcp/commit/89cc2d4b1259e68ecbdf51262df1e718c2b7dac1))

## [0.4.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.3.0...cartesia-mcp-v0.4.0) (2026-05-29)


### Features

* add STT, pronunciation dicts, credit usage, and TTS controls ([#23](https://github.com/cartesia-ai/cartesia-mcp/issues/23)) ([d6398b3](https://github.com/cartesia-ai/cartesia-mcp/commit/d6398b3f1ceca3d4976ce2ae7f67d5092e309256))

## [0.3.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.2.0...cartesia-mcp-v0.3.0) (2026-05-29)


### Features

* add language and search filters to list_voices ([#21](https://github.com/cartesia-ai/cartesia-mcp/issues/21)) ([73d908d](https://github.com/cartesia-ai/cartesia-mcp/commit/73d908de545013f110e07532e581a850a6fab63d))

## [0.2.0](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.12...cartesia-mcp-v0.2.0) (2026-05-29)


### Features

* default TTS and infill to sonic-3.5 ([#19](https://github.com/cartesia-ai/cartesia-mcp/issues/19)) ([fbaa311](https://github.com/cartesia-ai/cartesia-mcp/commit/fbaa311f1d6f65f15bcd21ca9ff933d7a4108bb5))

## [0.1.12](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.11...cartesia-mcp-v0.1.12) (2026-05-29)


### Bug Fixes

* MCP tool return types and smoke test for all tools ([c2e2ffd](https://github.com/cartesia-ai/cartesia-mcp/commit/c2e2ffd57c468c74ef32c3bcd6c45e2b4ce99b90))

## [0.1.11](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.10...cartesia-mcp-v0.1.11) (2026-05-29)


### Documentation

* **readme:** simplify setup to uv-only quick start ([82e9693](https://github.com/cartesia-ai/cartesia-mcp/commit/82e9693922fb42d959eef299c5c22576d036ac6e))
* **readme:** simplify setup to uv-only quick start ([e7567ed](https://github.com/cartesia-ai/cartesia-mcp/commit/e7567ed28bc2604e5b11b1ccc9f4d998962eba4a))

## [0.1.10](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.9...cartesia-mcp-v0.1.10) (2026-05-29)


### Documentation

* **readme:** remove redundant Python version badge ([f3f5d2d](https://github.com/cartesia-ai/cartesia-mcp/commit/f3f5d2de4fed21dbe1bbc2c237a37032940144fb))
* **readme:** remove redundant Python version badge ([0c199f7](https://github.com/cartesia-ai/cartesia-mcp/commit/0c199f7039bc9fb45635773ca093f889628f8abe))

## [0.1.9](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.8...cartesia-mcp-v0.1.9) (2026-05-29)


### Documentation

* **readme:** expand Cursor config and tools reference ([fcce146](https://github.com/cartesia-ai/cartesia-mcp/commit/fcce146cffb3176f4047dc414313c52aa82b1b09))
* **readme:** expand Cursor config and tools reference ([e6dc507](https://github.com/cartesia-ai/cartesia-mcp/commit/e6dc5074a6567433cc36fd898cd2cc3f068ac3a6))

## [0.1.8](https://github.com/cartesia-ai/cartesia-mcp/compare/cartesia-mcp-v0.1.7...cartesia-mcp-v0.1.8) (2026-05-29)


### Bug Fixes

* **deps:** pin cartesia Python SDK to v2 (compat with MCP server) ([c2814fe](https://github.com/cartesia-ai/cartesia-mcp/commit/c2814fe937fb88e0a9673b02e21812da6ffecf58))
* **deps:** pin cartesia SDK to v2 until MCP server migrates to v3 API ([59eb044](https://github.com/cartesia-ai/cartesia-mcp/commit/59eb044a6d3c55b6164c1ca78e3f057df843dba4))


### Documentation

* add PyPI version badge to README ([c300a42](https://github.com/cartesia-ai/cartesia-mcp/commit/c300a423afa375afa4a739b6d640b33e1c8b9245))
* **readme:** prerequisites, Mintlify link, pip/uvx install, MCP JSON ([8b7d11c](https://github.com/cartesia-ai/cartesia-mcp/commit/8b7d11cd0292ba1ca48010eed3da3b02c3ec5219))
* **readme:** Python 3.13, docs link, pip and uvx installs, valid MCP JSON ([f97f4c2](https://github.com/cartesia-ai/cartesia-mcp/commit/f97f4c254f75cc7c3dae56fbb4760bff0d58c719))
