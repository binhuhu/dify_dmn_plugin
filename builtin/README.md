# JSON 决策工具 0.5.48-rc1（单人串行维护）

这是同一仓库的独立 JSON 安装包 `hu8627/dmn_json`。原有 `hu8627/dmn` 外部 XML 插件和其他已安装插件保留，不卸载、不替换。新建“内置 JSON 决策表 / evaluate_json_table”节点无需 Key、引擎地址或外部服务。现有外部工具仍通过原插件配置 Node 服务，未配置时返回 INVALID_CONFIGURATION。两个包的模型格式和语义不能互换。

采用独立包是为保留旧凭据接口：Dify 1.11.1 对任何非空 credentials_schema 都要求授权，required:false 不能解除；daemon 0.5.1 解码多个 provider 文件时仅保留最后一个。因此不在单包内伪装两套授权模式。JSON 包不自动迁移旧 XML 节点。已有 JSON companion 后续版本可按相同身份升级。

## 节点决策与受控查询

支持 execute_query 与 evaluate_decision；保留以下三个旧工具的语义。新节点合同、可信查询配置、参考宿主和未完成生产验收见 [RC说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.34/docs/dsl-v0.4.md)。纯决策免 Key；受控查询无连接配置时 BLOCKED，不以 synthetic 冒充成功。

## 保留 0.3.0 工具

同一 `hu8627/dmn_json` 身份新增 `query_local`（仅 SYNTHETIC mock 查询）和 `execute_json_plan`（本地 LOCATE / P1–P5），三个工具均无需凭据。完整合同、JSON 示例、策略差异与测试方法见 [0.3.0 合同](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/builtin-0.3.0.md)。旧 XML/FEEL 计划必须显式转换；P1/FEATURE UNIQUE 与 PRIORITY FEEL 不被 FIRST/COLLECT 自动等价替代。

## 调用

静态配置 `table_json`，绑定 `inputs_json`；均接受原生对象或严格 JSON 对象字符串。可填写 `expected_sha256` 固定模型内容。生产 Workflow 固定已审核的 table_json 与摘要，避免模型由 LLM 动态生成。

```json
{"format":"json-table-v1","id":"routing","version":"1.0.0","hit_policy":"FIRST","rules":[{"id":"adult","when":[{"path":["age"],"op":"gte","value":18}],"output":{"advice":"adult"}},{"id":"fallback","when":[],"output":{"advice":"minor"}}]}
```

输入 `{"age":20}` 返回 SUCCEEDED/MATCHED、结果 `{"advice":"adult"}`、selected_rule_ids=["adult"]、所有规则条件轨迹与 table_sha256。

## 明确的有限语义

自定义 json-table-v1，不是完整 DMN，不接收 XML，不解释 FEEL、脚本、表达式、模板、函数或 URL，也不联网。output 是原样 JSON 数据，绝不执行或插值。支持 FIRST 与无聚合 COLLECT（无 COUNT/SUM 等）。每个规则 when 为 AND，空 when 为真；所有规则都会求值并追踪。FIRST 选择首个真规则，COLLECT 返回全部真规则的输出列表，保留顺序、不合并。

path 是逐级对象键数组，不解析点表达式、数组索引或代码。exists 检查字段是否存在（null 仍存在），is_null 只检查显式 null。缺失参与其他比较为 UNKNOWN。eq/ne 为 JSON 类型敏感相等，数字 1 与1.0 相等，true 与1不同；in 使用相同等值。lt/lte/gt/gte 只比较数字与数字或字符串与字符串，其他类型为 UNKNOWN；字符串按 Unicode 码点比较，不做日期/金额转换。

AND 中 FALSE 优先于 UNKNOWN。FIRST 的已选规则之前存在 UNKNOWN 或 COLLECT 任一规则 UNKNOWN 时，返回 WAITING_INPUT/UNKNOWN，result=null、selected_rule_ids=[]，不泄露部分决策为最终结果。FIRST 在已确定命中后的 UNKNOWN 仅记录。无命中返回 SUCCEEDED/NO_MATCH；FIRST result=null，COLLECT result=[]。显式输出 null 的命中通过 outcome/selected_rule_ids 区分。

模型 id/version 为作者声明；table_sha256 是 RFC8785 规范化完整模型的 SHA256，包括 version、规则顺序与输出，不包含输入。等价对象/字符串得到同一摘要。摘要用于内容绑定，不代表签名或可信来源。

输入/模型各最多256KiB UTF-8；最多128规则，每规则32条件，路径16层；共用严格 JSON 校验（64层、重复键拒绝、危险键拒绝、有限安全数字、禁止 tuple/custom对象/非字符串键/循环/无效 Unicode）。完整返回最多2MiB，超限失败；错误信息不回显输入。results 对象变量与 JSON 消息一致。

## 构建与验收

从仓库根目录运行 `python scripts/stage-builtin.py /tmp/dmn-json-0.5.48-rc1`，然后用已安装的官方 Dify CLI：`dify plugin package /tmp/dmn-json-0.5.48-rc1 -o hu8627-dmn_json-0.5.48-rc1.difypkg`。没有 CLI 时 staging 目录不是安装包，不用普通 zip 冒充 difypkg。不重试已拒绝的下载/API，不修改旧 Release。包未签名，遵循平台签名策略。

依赖沿用仓库固定 requirements.txt；首次安装仍需要平台正常解析 Python 依赖。免 Key/无外部决策服务指工具调用路径，不是离线安装保证。目标 UI 安装与真实调用仍需验收。

## 场景、方案和路由配置

受理路由表在插件里改，存插件存储（打开 `storage` 权限），改了不用重发受理路由流程。evaluate_decision 遇到 `PLUGIN_STORAGE` 存储引用时，运行时取表编译，回执外形不变。0.5.24 起路由编辑端点须配置维护应用 `store_app_id`；共享编辑口令已停用，未配置维护应用时写入失败关闭。

v2 表（`dmn-json.route-table/v2`）自带场景目录和方案登记，支持方案应用、转接或无方案；知识库路由由外部配置管理，不写入 v2 表。交付链五张表（`target.scene.entity`、`triage.scene.acceptance`、`triage.supplement.requirements`、`triage.dispatch.route`、`triage.dispatch.resource` 及其旧名）在 SIGNED 模式下通过钉定维护应用签名，先保存草稿，再按协议提交 gate report 与 release reference 发布；SIGNED 不允许直接保存生效。0.5.28 的 OPEN 模式允许维护应用无签名直接保存，跳过 gate report、release reference 和 FAIL 门禁审批。每张表只有一份服务端共享草稿，所有作者及旧名、标准名共用，不提供每位作者独立草稿。工具 `invoke_solution`（调用方案）按 app_id 调本工作空间里已登记的方案应用，需要「调用应用」权限（`app`）。合同、约束、实测步骤和上线顺序见 [route-table-editing.md](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/route-table-editing.md)。目标宿主安装、升级、真实业务 API 与生产验收仍为 **NOT_RUN**。

0.5.25：v3 路由表里 `CURRENT` 方案只要求请求合同，`topics` / `intents` 可空（路由按场景）；下游流程若仍按这两个列表判适用，先改下游再清空列表。表已按 `M_` 场景号存储时，全为旧写法的保存被拒（`SCENE_SPELLING_REGRESSION`），确需回滚时请求里写 `scene_spelling_rollback: true`。见 [0.5.25 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.25.md)。

0.5.26：`op=writers` 对维护应用列出每个写手口令的短指纹 `key_fp`（单向，不是口令），`scripts/sign-store-request.py --fingerprint` 打印本机口令的同一指纹；改写手登记后先对指纹再签名（宿主可能按节点缓存旧的登记）。见 [0.5.26 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.26.md)。

0.5.27：写手登记 `writers` 改成普通明文设置，用于避开秘密输入缓存路径，但不清除旧缓存，不保证重发后立即撤权。能查看维护配置或取得 DSL 导出的人可获取全部写手密钥；具备维护应用调用权限时可冒用任意登记写手。宿主快照、日志和备份也可能保留明文，回滚不会收回已暴露密钥。目标宿主升级、密钥轮换与撤权尚未验收。见 [0.5.27 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.27.md)。

0.5.28：写手登记留空（默认）或只写一个词 OPEN = 开放模式：不要签名，五张表重新直接存，能在 AgentHub 里运行维护应用的人都能写（写入五张表仍只认维护应用；带签名的请求和编辑端点不收；插件不记改动人）；缺失或仅注释也算 OPEN，误删全部写手会自动开放。宿主 Web App/API 若允许匿名调用，调用者同样可能修改五张表；登记里有写手 = 签名模式，同 0.5.24–0.5.27。方案层四张表名 `solution.search.fact` / `fact.feature` / `feature.reality` / `reality.strategy` + `.<场景号>`，声明可不写 role（表名即角色）；旧名 `disposal.strategy` / `disposal.status` 照收。见 [0.5.28 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.28.md)。

0.5.29：对成功保存、草稿、发布、撤销和草稿删除尝试记录旁路归属，失败不改变业务写入结果；宿主 user_id 与 via 均不独立认证，只有 writer_verified 表示 HMAC 已核验。历史身份字段仅向钉定维护应用返回；撤销/删除记录为独立操作，不改原版本作者。详见 [0.5.29 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.29.md)。

0.5.48-rc1（打好包，未发、未装）：开放模式的写表（save、undo、draft_save、draft_discard、publish）也进进程内锁，锁内读头版、比版次、写；expected_version 比对收成一处，不符照旧回 ROUTE_TABLE_STALE（409）；cases_save 可带 expected_version（可选，不带回答不变）。不带 expected_version 的调用回答一条不变；同一进程同时到的两个写同一张表的请求改成排队，后到的带旧版次回 409。锁只管一个进程：宿主多进程或多副本时跨进程仍可能覆盖，要宿主给。另带外部评审 0.5.47 迭代六件（不改回答）：共享底座 core.py、模块分层闸、route_table_store 的 op 一处登记（工具说明补列 writers、cases、cases_check、cases_save）、变异脚本旧红、ruff format、拒码登记意思改成话；限额表副本照合同头重拷（插件只读的三格不变）。全链路无影响闸（老树 = 现网 0.5.47-rc1 的打包源）8295 条逐字节同，已认差异清单为空。见 docs/releases/v0.5.48.md。回退：装回 GitHub 预发布 v0.5.47-rc1 的资产。

0.5.47-rc1（GitHub 预发布，11-27 20:02 已装；含 0.5.46-rc2 的方案行不写号）：存哪张表都先拒业务模式段后又跟角色段的场景号（SCENE_ID_MODE_ROLE_SPELLING）；路由表带安全转接场景的方案行拒、场景与话题表把还有方案行的场景改成安全转接也拒（SAFETY_SCENE_SOLUTION_ROUTED）；新工具 evaluate_stored_table_batch（一张存表、一种读法、一个钉，一次求一列输入，每项与单独调 evaluate_stored_table 的 result_json 逐字相同）；插件拒码登记 docs/refusal-codes.v1.json；离线 psn 出图闸（节点类型 type 八类、标题「号 · 类名 · 名称」、出图闸各码、第三种结果「核不了」；存量清单照原样读协调的节点类型存量清单，清单内只报、清单外判红；插件自家工具的 kind 照 Dify 技术种类，求值的是 DECISION、读表的 route_table_store 是 TOOL；整表读能力表与经场景目录读场景与话题表认作「读」，op 或表名看不出的照实报核不了）；v2 决策表算式与上下文（白名单 FEEL 子集、判不了两层、回执写算式代入值与结果、导出为 DMN context；时刻原值在算式里显式写 date and time(…)）；路由表降方案两句拒存话改说删行并写 retire_solutions；路由表 v3 方案登记收 accepts_optional_blocks（进线关系 / 对象详情 / 补充，至多 3 项不重复；op=vocabulary 同步多一格）；scripts/check.sh 设上两份合同原件路径、找不到判红。另带 0.5.46-rc2 的唯一一件（资源去向表终形方案行可不写 agent_app_id），是现网 0.5.46-rc2 的超集；限额表副本照合同头重拷（插件只读的三格不变）。全链路无影响闸（老树 = 现网 0.5.46-rc2）照随版的已认差异清单判（docs/releases/v0.5.47.no-impact-accepted.json，清单外任何差异判红，清单只认 op=vocabulary 多一格那一条）；闸的种子一步没存进表，读已存表的回答没有比到（闸的老问题，0.5.46 那一趟也一样）。读数与有意改了回答的几处见 docs/releases/v0.5.47.md 第二、四节。回退：装回 GitHub 预发布 v0.5.46-rc2 的资产。

0.5.46-rc2（GitHub 预发布，11-27 07:44 装，20:02 由 0.5.47-rc1 接替）：在 0.5.46-rc1 上只改一处——资源去向表终形里只由方案题（route_target = SOLUTION_APP）走到的方案行，tier3.pick = AGENT_APP 可以不写 agent_app_id（应用号取命中的路由行）；别的 AGENT_APP 行、旧形（带资源编号）的表照旧要写。见 docs/releases/v0.5.46.md 第六节。

0.5.46-rc1（GitHub 预发布，11-25 装、11-27 由 rc2 接替；含 0.5.45）：场景与话题表行上可选外部键 external_keys（问题树号、智能 qid，只放号）；存场景关联实体表时核候选筛选格与「要什么对象」两格 topic_objects / issue_type_objects；资源去向表终形（不带资源编号，按路由答案种类 × 场景状态 × 场景 × 类型 × 阶段 × 渠道配）；路由表终形闸：资源、转接去向与 resource_table 只留只删不新加，降方案＝删行、请求带 retire_solutions 逐行列出；品类表结论键 mode + product_type；能力表原值类型加时刻 datetime。不用新功能时现网读写逐字节同 0.5.44-rc4（全链路无影响闸 8295 条全同）；回退先撤场景与话题表第 4 版（外部键），见 docs/releases/v0.5.46.md 第三节。

0.5.44-rc4（候选，未发布）：rc3 没发，在它之上加一件——最终名流程 trigger. 下新立的表按类认：trigger.<对象>.<判断> 只按写法认作决策表，主人是定位（插件配置 target_app_id），第一张是品类与业务模式表 trigger.product.business_mode（DMN 标准 2.0.84，M7）；accept. 下新立的表照旧不收。另加：品类与业务模式表角色 BUSINESS_MODE 与声明来源 info:<原值号>、能力表 infos 可选取值名 names（DMN 2.0.87）；新增：情形概述 rows.<rule_id>.cases（DMN 2.0.88）。修 rc3 没跟上配置的用例与夹具（运行时代码不改）。

0.5.44-rc3（候选，没发，由 rc4 接替）：rc2 没发，在它之上只改一件——「路由表维护」、定位 TARGET、分诊 TRIAGE 三个应用号改由插件配置读（工具提供方的凭据 maintenance_app_id / target_app_id / triage_app_id，装好后在「工具 → 内置 JSON 决策表 → 授权」里填），不再写在代码里；没填或写错，写入闸关门、target. / triage. 下的决策表存时拒。填的与 0.5.43 写死的相同时回答逐字节不变。

0.5.44-rc2（候选，没发，由 rc3 接替）：在 rc1 之上并进五件——PSN 编号段表（离线模块）、条件上限 32 → 128、能力表原值级 call_ref、三级资源去向表可空资源编号（唯一一处「为空」接住，那一种情形只写这一条条件）、表停用与恢复（op=deactivate / reactivate / lifecycle，表只能停用不能删）。不用新功能时读写同 0.5.43；回退先恢复停用表、收回原值级 call_ref，再装回 0.5.43-rc2。

0.5.44-rc1（候选，未发布）：主链路策略表的写入只认「路由表维护」应用，按表的类别判、不按旧五张名单判。交付的触发、受理、分配、处理各段的表（存名 target. / triage. / handle.，最终名 trigger. / accept.）存、撤销、草稿与发布都只认维护应用；问题受理表、能力表、新资源去向表 triage.assignment.resource 收进来。场景与话题表照旧只走受控入口；方案层、别的任务类型、试验名的表照旧哪个应用都能存。不写新键，回退装回 0.5.43-rc2。

0.5.43-rc2（候选，未发布）：在 rc1 之上只改存前自动闸的「回滚」认定（协调定 347，换号窗口第 20–27 件要能退回上一版内容）。存的整份内容（表名、说明与存储元数据除外）等于头版之前 3 版以内的一版才算回滚（rc1 是 2 版，且按内容摘要认）；回滚时 `SCENE_NOT_IN_CATALOG`、`ROUTE_TABLE_SOLUTION_LOST` 两码照报为警告（带 `restore`、`restored_version`），另报一条 `TABLE_RESTORE`，回执 `auto_gate.restore` 写回到哪一版、放了哪几码；其余拒存码照拦，新内容、窗口外的旧版照拦。见[发布说明](docs/releases/v0.5.43.md)第十六节。

0.5.43-rc1（候选，未发布）：交付链六张表改五段最终名——`trigger.scene.topic`、`trigger.scene.entity`、`trigger.supplement.requirements`、`trigger.capability.catalog`、`accept.scene.acceptance`、`accept.issue.acceptance`（路由、资源去向两张不变）。照 0.5.20 的首存：窗口那天把现存名的头版原样存成最终名、版本号沿用、能 `op=undo`；首存之前按最终名读就读到现存名那张表（回执 `alias_of`），首存之后前面每个名（含 0.5.20 的旧名）都读到最终名的表（回执 `read_as`）且只读（`STORED_TABLE_ALIAS_READ_ONLY`，说该用的名）。按旧名的读按名按天计数，`op=alias_reads` 读回。不带最终名的调用回答与 0.5.42 逐字节相同（按 0.5.20 旧名的读多记一个计数键）。见仓库 docs/releases/v0.5.43.md。

0.5.42（发版准备，未发布）：存表自动闸——开放模式下存表只加自动闸、不加人工闸（全链路评审 2-5）：① 随表用例（存表请求可带 `cases`，照读方原路跑、这一版改了用例的答案就拒，漂移与 2 版内回滚只报黄；`op=cases` / `cases_check` / `cases_save`）；② 7 张交付表新引入的场景号要在场景与话题表里、声明了 `fact:` 来源的受理事实要有供给方（能力表是新写法 infos 时只报黄）；③ 路由表改动过、存后能调用的方案读已发布开始变量核登记入参，只拒变坏。7 张交付表的存表回执多 `auto_gate` 与黄项。按号判的两种 v2 表（原值 → 事实、事实 → 特征）每个号可以写没中时的结论（`ids.<号>.default = {state, value, gap?}`，对应 DMN 的默认输出）：这个号一条规则都没成立、也没有判不了的时照它给，回执 `filled: DEFAULT`；没写的照旧未知。新写法 v2 的方案层表存表时核读的请求的号（条件里的 `request` 号与查询表 bindings 的 `request:<号>`）在不在合同 v5 的请求的号清单里（请求结构线生成的那份，39 个号加关联对象、关联要求两个模板；`身份.主体uid` 只给查询表），不在回 400 `STORED_TABLE_REQUEST_ID_UNKNOWN`（v1 与读表、求值不核）；缺口的 `gap.assoc_id` 写法同补充要求表的关联组。另：节点里试跑的表回执不带版次、不能当存表回执接进下游（`INLINE_RECEIPT_REFUSED`）；表文档 `schema` 写成列表或对象回 400（原 503）；`convert_dmn_xml` 导入线 4 MiB、导回的表按存表线 1 MiB 核，v1 UNIQUE 表拆行导成 ANY。其余调用形状的回答与 0.5.41 逐字节相同。见仓库 docs/releases/v0.5.42.md。

0.5.41（GitHub 预发布）：方案层新写法 v2（`dmn-json.decision-table/v2`）——查询拆成查询 → 原值 `search.info`、原值 → 事实 `info.fact` 两张表，一个方案五张表、每张一个决策；输入按位置固定（请求、算出的量、原值三组，事实、特征、现实三张上游表），条件按号取 `[parameters, 输入, key, 号, 部分]`，原值 → 事实与事实 → 特征按号判（一个号判不了只这个号未知）；存表两头核（读的号要在上游定义里、上游删号改类型要没人在读）。头版是旧写法 v1 的表名照收 v1、可单向改存 v2；**没有头版的方案层表名只收 v2**。所有表一套安全线，1 MiB 体积线是真正的边界（规则与结果模板 2048、一条规则的情形与一个 in 的取值 1024，只会让原来拒的表能存）。能力表新名下 facts / infos 两种行形都收，改存 infos 后单向。旧写法停收开关 `op=setting`（`solution.v1_writes`，默认照收），新写法词表 `op=v2_vocabulary`；`convert_dmn_xml` 导出 v2。v1 的存表检查、求值、摘要、回执与 0.5.40 相同，`op=vocabulary` 逐字节不变。见仓库 docs/releases/v0.5.41.md。

0.5.40（GitHub 预发布）：存表分两类——场景与话题表 `target.scene.topic` 是场景目录与场景定义的正本，只收受控入口签名的写入（81 存表入口 `ops-store-entry` 的 RSA 公钥随发布带，在 `plugin/dmn_client/controlled_tables.json`），开放模式直存、整包发布与回滚、删历史版次一律回 403 `STORED_TABLE_CONTROLLED_ENTRY_REQUIRED`；其余存表都是策略配置，照常直接配。能力表改四段表名 `support.target.capability.catalog`（旧名只读），种类、业务模式与适用角色 `roles` 在表里配，插件只核写法。新读法 `op=scene_catalog`（场景轻目录）、`op=capability_vocabulary`。别的线：新工具 `convert_dmn_xml`（标准 DMN XML 互转），`evaluate_json_table` 收内嵌存表结构。0.5.39 跳过。见仓库 docs/releases/v0.5.40.md。

0.5.38：交付以外的任务类型（监控、质检、标注、迭代、评测、上线）可以存自己的决策表，表名四段 `<任务类型>.<流程>.<对象>.<判断>`（流程 = trigger / triage / solution / handle，每类流程第一步都是触发 trigger；任务类型在最前，照 10-30「定三段命名」和 11-02 五个新名合起来的写法），主人是读这张表的流程应用（插件现在不核是哪个应用）；其中 `<任务类型>.triage.<对象>.resource` 是资源去向，和交付同一套三级决策表（`role: RESOURCE`），只收决策表、不收旧的目标清单。交付的处理流程也有了表名位置：`handle.<对象>.<判断>`（全名 `support.handle.<对象>.<判断>`），和其余六类的 `<任务类型>.handle.<对象>.<判断>` 是同一个位置、只是照交付的写法省掉任务类型；主人同样是读这张表的流程应用，只收决策表。交付（任务类型 support）的表仍按现在的名字存，同时可以写全名 `support.<现在的名字>`（如 `support.triage.dispatch.route`），两种写法是同一张表、同一套规则，不重存、不搬表；已有的表不用迁移；装之前要先核现网有没有这五种表，有就别装（详见发布说明）：① 路由表、② 资源清单的名字以「任务类型.流程.」、`support.<流程>.` 或 `handle.` 开头；③ 任何资源清单的 `route_tables` 里列了这类名字的路由表；④ 表名字面就存成 `support.<流程>.` 开头；⑤ 参数的 `from_table` 或声明里的来源 `table:<表名>` 以 `support.<流程>.` 开头。表里引用别的表（`resource_table`、`route_tables`、`from_table`、声明里的来源 `table:<表名>`）要写存表名，写全名会被拒。见仓库 docs/releases/v0.5.38.md。

0.5.37（候选，未发布）：资源去向的执行者加「用户自助」（`SELF_SERVICE`，挑法 `SELF_ENTRY` 带入口应用 `entry_app_id`）；写手登记加只进草稿的 `AGENT`，签名模式下场景与话题表、受理条件表的直接存也要写手签名，存表与发布的回执带一行台账行 `ledger_row`，另有只读的 `op=ledger`；建场景整包写入（新工具 `scene_bundle`，也挂在 `route_table_store` 的 `bundle_*` 上：一个场景在六张表里的行一次核对、存草稿、发布、回滚，不是事务）；只读的 `op=catalog`（从头版现算的轻目录：问题类型对照，可选场景名单，带来源表版次与摘要）。默认仍是开放模式，开放模式下原有操作与 0.5.36 相同；存储键与原有表的格式不变。详见 [v0.5.37](../docs/releases/v0.5.37.md)。

0.5.36（候选，未发布）：几次存表交错后留在头版之上的版次（父版不是头版、可能回过成功）不再让表一直存不进：存满 1 小时后，五张交付链表以外的表存表时跳过它往上编号（一次最多 3 版；头版读得前后一致才跳；父版正是读到的头版的那一版不跳），被跳过的那一版原样留在原号上，按版本号、历史、按内容摘要、按存表号都读得到，回包写明跳过了哪几版。清理旧版次不删不在头版父版链上的版次，`keep` 只数链上的版次；历史标出 `off_chain`。用量和清理多看一个版本号。存表没存成时回包说照原内容重存；按存表号读回会核对是不是这张表的这次存表。见 [v0.5.36](../docs/releases/v0.5.36.md)。

0.5.35（已发布，远端标签 v0.5.35）：修 0.5.34 的存储照看。能力表存到一半后有了收拾的办法：旧版次照样不删（被查询 → 事实表钉着），头版之上的半截版次可以收拾（看头版格式，不看表名）。头版之上的版次可能是读到旧头版时的真头版，所以清理默认不删：存满 1 小时、父版正是读到的头版、没有当过头版的迹象、负责人在 `confirm` 里逐版写明的才删，只删版本号那一份；几次存表交错后留在头版之上的版次插件不删，那张表会存不进（见已知限制）；新增只读的 `saved`，按存表号读回整份内容。旧版次也要存满 1 小时才删。五张交付链表以外的表，按版本号读不越过头版、还没有头版的表读不到任何版次；头版缺版本号那一份时，按这一版读到头版，下一次存表读到真头版时先用它补回。清理的 `keep` 上限放到 100000。见 [v0.5.35](../docs/releases/v0.5.35.md)。

0.5.34（预发布）：决策集里的模型可以按先后互读。模型的 table 参数写 `from_table` = 本表表名并标 `in_set: true`（提议，待项目维护者确认），参数名写本表另一个模型的键：插件先求被读的模型，把它的结果按本表回执的形状接给读它的模型，调用方不传这个参数；只点名读它的模型时被读的模型一起求、一起回报。存表拒：读表里没有的模型、读自己、绕成环、读 COLLECT 模型、同名参数在别的模型里另有来源。没标 `in_set` 的参数（含 `from_table` 写本表的）照 0.5.32 的意思，已存的表读法和结果不变。见 [v0.5.34 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.34/docs/releases/v0.5.34.md)。

0.5.34（同一版，存储）：存储报错分两种（空间满回 507）并说清存到一半留下了什么；方案层表存到一半被拒时收回已写的几份；新增 `usage`（一张表占了什么）和 `prune`（先出计划再确认，清理旧版次和半截版次；五张交付链表、能力表不清理）。见[插件存储的照看](../docs/plugin-storage-care.md)。

**0.5.34 回退边界**：升级包不自动迁移表或 schema。只有继续使用旧形状表时，回退 0.5.33 才能沿用旧读写；新 `in_set`、能力表及 `SEARCH_CAPABILITY` 声明不受旧版支持（后者的通用 COLLECT 能求值不代表新调用链受支持）。回退前须核对表、固定版本引用与消费流程；`usage` / `prune` 不再可用，已清理历史不会恢复。详见 [升级与回退](../docs/releases/v0.5.34.md#升级与回退)。

0.5.33：只把清单里申请的插件存储配额从 16 MiB 调到 1 GiB，代码没有改（2026-11-11 应急发布，见 [v0.5.33](../docs/releases/v0.5.33.md)）。

0.5.32：v3 路由表的方案行可再挂一个试验方案和比例（`trial {app_id, share, note?}`，比例 0–100 的整数，0 = 挂着不放量，100 = 带分流键的进线全走试验方案；原去向和试验方案都须已登记且为 `CURRENT`，两者不能相同，转接、资源去向的行不能挂）。新求值存根格式 `routing-table/v5` 带可选分流键 `split_key`：按「分流键 + 行」确定性分流，结果多一个 `trial` 字段（落到哪一边、当时比例、有没有挂试验）；没带分流键不分流。既没有试验、也没有 `SOLUTION_SPLIT` 的普通表保持原语义；`routing-table/v2`–`v4` 不分流。**0.5.31 的按份额分流去向（`SOLUTION_SPLIT`）不再支持**：带这种行的表存、读都拒，升级前先改成方案应用去向。装回旧版前先清理当前表的试验段、调整失去路由的方案状态，并把流程换回旧格式；保留的含试验历史或草稿不能在旧版恢复或发布。见 [v0.5.32 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.32/docs/releases/v0.5.32.md)。

0.5.31（已被 0.5.32 取代）：曾提供按份额分流的去向 `SOLUTION_SPLIT`（一行分给 2–4 个方案应用），**0.5.32 起不再支持**，由行上的试验方案取代；同版并入的方案层表名方案段（见 0.5.30）保留。见 [v0.5.31 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.31/docs/releases/v0.5.31.md)。

0.5.30：方案层表名可在场景号后带方案段（方案应用编号的第一段，8 位小写十六进制），如 `solution.fact.feature.M_P_01_01_01.a1b2c3d4`；带方案段的名字只收 `owner.app_id` 第一段与之相同的文档，同一场景的两个方案各存各的表、各有各的版本。不带方案段的名字行为不变；8 位十六进制的第五段一律读作方案段，不再能当分片名；表名仍限 64 个字符，带方案段后留给分片的字符相应变少。0.5.30 本身不含路由按份额分流。见 [v0.5.30 发布说明](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.31/docs/releases/v0.5.30.md)。

本版限定单人按工作空间串行维护，覆盖所有写入、草稿删除、发布和撤销；等待前次结果明确后再执行下一次，不并行使用多个标签页、脚本或自动写入任务。只有 SIGNED 模式保留签名、有效期与普通顺序重放保护；OPEN 不使用这些保护，也不经过签名路径的进程内锁。版本检查不是原子互斥，同进程 OPEN 并发和跨进程并发仍可能双方成功并覆盖状态。即使单人串行，生效版本未变时，旧的无签名 draft_save 请求也可能重新创建已删除的草稿。单人维护不能消除恶意或意外并发重放；插件不强制串行操作，不提供 CAS、事务或跨进程协调。结果不明时停止自动重试，先核验权威新鲜状态。降级 v0.5.23 会恢复共享编辑口令及直接保存，不保留本版签名治理和重放保护，见 [0.5.24 安装与回滚限制](https://github.com/binhuhu/dify_dmn_plugin/blob/v0.5.29/docs/releases/v0.5.24.md#installation-and-rollback)。

## 标准 DMN XML（候选，未发布）

新动作 `convert_dmn_xml`（标准 DMN XML 转换）：一张标准 DMN 决策表（XML，单元格用 FEEL 子集）转成本插件存和求值的决策模型，或把存着的模型转成 DMN 1.3 XML。本地转换，不需要另外的服务，不存表、不求值；存表格式和求值器不变。支持范围、列的写法和已知边界见仓库 docs/dmn-xml.md。它不是完整的 DMN / FEEL 实现。

「内置 JSON 决策表」（`evaluate_json_table`）除早期的 json-table-v1 外，也收存表用的结构（decision-table/v1、decision-set/v1 文档或单个决策模型），校验、求值、入参和回执与「读存储表」相同，回执来源标 `INLINE`。**这条只作试验用**：填在节点里的表没有版本历史、编辑页和台账，改表要重发流程；正式的表存进插件、用「读存储表」读。

## 只读结构展示（RC2）

附带定位／解决 Phase → Step → Node 只读结构页，通过插件 Endpoint 打开；本地 JSON 仅在浏览器内存读取。无工作台、编辑、服务端存储或规则执行。离线真实浏览器验证已完成；这不等于目标宿主 Endpoint 验收。真实业务 API、目标宿主安装及生产验收仍为 **NOT_RUN**。
