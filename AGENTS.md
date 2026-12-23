# BOTC 说书人地图开发指南

> 本文件只保留最高优先级规则、常用入口和任务路由。开始修改前先读对应专题文档；
> 工具细节见 [tools/README.md](tools/README.md)，角色 DSL 见 [docs/ROLE_DSL.md](docs/ROLE_DSL.md)。

## 1. 项目定位与最高优先级红线

- 本项目是《星际争霸 II》的《血染钟楼》真人说书辅助地图；
  所有玩家均为真人，最终验收以完整一局的实际效果为准。
- 对外使用中文，先说结果，少堆实现细节；代码检查不能替代实机验收。
- AI 说书、电脑玩家自动决策和自动选板均已废弃，不得恢复。
- 每次只处理用户要求的一个功能或缺陷，不顺便重构、整份重排、格式化或恢复停用功能。
- 正式源脚本 `scripts/BOTC.galaxy` 保持 UTF-8 BOM、CRLF、4 空格缩进；
  局部变量必须声明在函数执行语句之前。
- 触发器回调签名、等待后的静态参数和异步状态保存必须遵守 Galaxy 限制；
  不使用三元表达式，`if`、`&&`、`||` 的条件必须为 `bool`。
- 物理 SC2 玩家号、魔典逻辑格 `1..13`、观察者行和 UI 索引不得混用；
  游戏判定使用说书人真值行，不能用显示座位或原生玩家号替代。
- 真实身份、显示身份、认知覆盖、能力来源和中毒/醉酒必须分开；
  身份变化或来源离场时必须同步清理对应能力与状态。
- 角色索引、板子容量、夜序长度和扫描边界不是同一个概念；
  新增索引必须以实际表长、循环和角色规格为准，同步全部相关表、资源与重置逻辑。
- 默认使用分离脚本构建，不得改回内联整图脚本；
  不得把整个包内 `MapScript.galaxy` 直接替换成源脚本。
- 不得提交账号、Cookie、私有 Battle.net 依赖、本机绝对凭据或个人信息；
  开源素材须记录来源和许可证。

## 2. 当前事实（会随开发变化）

- 主脚本约 13.0 万行、8.1 MB；2026-12-24 统计为 130,121 行、8,135,848 字节。需要精确值时重新统计。
- 基础地图为 `base/BOTC.SC2Map`；
  当前包成员、依赖、UI 和资源以 `inspect` 的实际结果为准。
- 角色初始化已定义到 `183`（小提琴手）；各系统边界不同。
  普通 Rs 随机配板范围为 `0..172 + 174`，全员追忆仍排除 `174`；
  `179` 公主已接入首个白天提名 / 处决记账、当晚恶魔击杀拦截与 token 228「没有死亡」，
  `180` 亡魂已接入夜间实时推送与邪恶唤醒临时入聊 / 退聊，
  `181` 暴乱 已实现暴乱日提名链（存活爪牙变身、被提名即死、3 秒内再提名、全灭善良胜；
  当天中毒 / 醉酒 / 失去能力则整日顺延到之后第一个能力有效的白天），
  并接入全部已实现相克（提名即处决、祖母、镇长、国王、无神论者、狸猫、戏子（改）互斥、呆瓜快速选择）；
  三者都不进板池 / 随机配板 / token，只能通过说书人改身份或【赋予能力】验收；
  180 只占一个夜序非唤醒判定节点（首夜第 3 位 / 其他夜晚第 1 位），181 平时不进夜序，
  只有农夫 / 守鸦人 / 贤者 / 报丧女妖 / 狸猫在角色列表时
  才由 `BOTC_RiotSpecialSync()` 临时获得「每夜* 选一名存活善良玩家」的夜间环节。
- `182` 骗人精为传奇角色（team 4），只接元数据 / `g_roleKey` / 详情页 / token 229「失去能力」，
  不自动触发、不改写信息、不放 token，不进夜序 / 唤醒 / 板池 / 随机配板 / 全员追忆；
  板 1–17 / 19–21 不列候选，板 101 不动；自定义剧本 7 可勾选但默认关闭；板 18「毕业考试」默认加入且默认开启；
  自定义角色图标集不列 182；开局后传奇角色面板与所有选角入口都拒绝 182。
- `183` 小提琴手为传奇角色（team 4），只允许开局后中途加入：不登记任何板子候选、开局前列表不出现，唯一入口是说书人工具第四行【小提琴手】与中途白名单（177 + 183，182 仍拒绝）；说书人选存活恶魔（假死僵怖不可选）→ 恶魔秘密选对立阵营玩家 → 公聊宣布 → 2 分钟讨论禁声称 → 自动 10 秒二选一表决（含死者、不消耗死人票）。
  得票高者阵营胜、平票邪恶胜，走 `BOTC_ShowWin()`，可被 101 / 169 对调，不设 `g_manualWin`，无 token、每局一次、取消 / 离场作废不消耗、换局由 `BOTC_FiddlerReset()` 清理。
- 角色 ID 区间：内置（官方 + 华灯初上 + 山雨欲来，含旅行者、传奇、奇遇）`0–300`，玩家自定义角色 `301–500`（原 `1000..1199`，读 Bank / 读自定义剧本时自动迁移），原创 DLC `501–1000`；0 基语义不变（0=洗衣妇 … 183=小提琴手）。
  角色索引数组统一 1001（单个数组仍须 < 65536）。
- 剧本角色池由 `BOTC_RoleAllowedOnBoard(b, r)` 校验：官方 1–50 只用 `0..300`；
  自定义剧本 7 可用 `0..500`；DLC 51–150 只用 `0..300` + `501..1000`（禁止 `301..500`）。
  开局前 `BOTC_BoardPoolAudit()` 越界即报错并拒绝开局。
- 板号规则 `1–50 / 51–100 / 101–150`：1–50 为官方剧本，51–100 为半原创角色 DLC，
  101–150 为完全原创角色 DLC；18 为「毕业考试」（旧 200 映射到 101，旧 18 不再映射），
  最大板号 150，判合法用 `BOTC_BoardValid()`、取上限用 `BOTC_BoardMax()`，
  不要把编号上限当可选总数（101 为 DLC「西西里街」，角色清单待接入；
  民间剧本页 13 个剧本按 12 格分页，槽位 9 = 18 毕业考试、10 = 19 环首奇景、
  11 = 20 长夜险恶、12 = 21 翻云覆雨（第 13 个剧本自动进第二页）），入口和分页仍以实际映射为准。
- `BOTC_DevPlayer()` 固定关闭；
  【赋予能力】和【发送特定信息】是保留的说书人工具。
- `BOTCSave2` 内的 `acct` 段是 P0 本地完整性记录（`ver` / `seq` / `sig` / `vfy` / `leg` / `bk` /
  `bq` / `bt` / `bp` / `as` / `ax` / `a0..a7`）：写盘点统一「先 `BOTC_AcctSeal()`、再 `BankSave()`」，
  进图快照由 `BOTC_AcctCheck()` 校验一次，不一致只降 `vfy` 并写审计，不毁档、不扣积分、不回收商品；
  离线审计用 `python tools/bank_audit.py "<BOTCSave2.SC2Bank>"`，细节见
  [game-flow.md](docs/agents/game-flow.md) 第 4.1 节。
- `match` 章节是 P2 本地部分（最近 8 场 + 场次计数）：封盘用 `BOTC_MatchSeen()` 按 match id 查重，
  重复不加场、不发积分；判定类读点（发牌权重、说书人继任、麻脸巫婆 / 提线木偶 / 失忆者门槛、萌新提醒）
  一律走 `BOTC_TrustStat()` / `BOTC_TrustStatOf()`，不可信档用 `acct/bt` 备份或钳到 0，
  细节见 [game-flow.md](docs/agents/game-flow.md) 第 4.2 节。

座位和能力模型见 [architecture.md](docs/agents/architecture.md)，
完整角色表见 [role-index.md](docs/agents/role-index.md)。

## 3. 常用命令

在仓库根目录使用：

```powershell
tools/botc.cmd check
tools/botc.cmd check --fast
tools/botc.cmd build
tools/botc.cmd inspect "<构建出的地图.SC2Map>"
tools/botc.cmd selftest
tools/botc.cmd index
tools/botc.cmd agents lint
tools/botc.cmd role audit --all
tools/botc.cmd role index --check
python tools/bank_audit.py "<BOTCSave2.SC2Bank>"
```

- 角色改动必须同时通过 `role audit --all`（规格逐条对照源码）和
  `role index --check`（脚本索引、规格、`docs/wiki/BOTC角色页索引.md` 三方一致）；
  `role audit` 不传 `--map` 时跳过地图资源核对，构建后再补一次。

- `check` 包含 Galaxy 语法、类型、语义检查和项目专有规则；
  `--fast` 只用于快速迭代，交付前仍须运行完整 `check`。
- **默认不自动构建地图**：代码修改后不执行 `build`、不生成测试地图；
  只有用户明确要求构建、实测或发布时，才执行相应的 `build` / `inspect` / `test`。
- **测试地图只保留当天**：`build`（`work/`）、`test`（`work/test/`）和
  `tools/quick_sync.ps1`（`Maps\Test`）每次生成测试地图后，
  由 `tools/map_cleanup.py` 清理同一受管目录中日期早于今天、
  且命中 `血染钟楼_build_` / `botc-test-` / `BOTC_sync_` 前缀加
  `yyyyMMdd-HHmmss.SC2Map` 命名的旧测试地图；目录与命名必须同时命中，
  先打印待清理清单、再打印删除数量与失败项，当天地图保留，
  `base/`、源码、正式地图和用户手放的文件一律不动。
- `selftest` 运行工具单元测试；`index` 生成函数定义索引；
  `agents lint` 检查本文行数、必需文档、链接、命令和导航符号。
- `python tools/bank_audit.py` 是离线存档审计（纯标准库，读 `.SC2Bank` 明文 XML）：
  输出键值、不变式、版本 / 序号 / 校验状态、异常项与建议；`--fix` 只做补齐与对齐，
  原档先备份为 `*.orig`，不动余额与权益。它不属于 `botc.cmd` 子命令。
- 涉及角色规格时另运行
  `tools/botc.cmd role audit <角色规格.json>`；
  DSL、设计和发布命令见 [workflow.md](docs/agents/workflow.md)。

## 4. 任务路由、技能与审查

开始提出方案、修改代码或审查差异前，只选择一个最匹配的 `botc-*` 项目技能，
并阅读其 `SKILL.md`。不要同时加载多个 `botc-*` 技能；
确需其他领域细节时阅读对应专题文档。`galaxy-*`、`sc2data-*`
和 `sc2-localization-and-text` 等通用技能只用于查询 Galaxy/SC2 API、语法、
数据格式或本地化规则，不无差别全部加载；本文件和项目规则优先于通用建议。

| 任务 | 只选一个项目技能 | 优先阅读 |
| --- | --- | --- |
| 座位、换座、身份/能力层、来源离场、退出、第二局清理 | `botc-core-state` | [architecture.md](docs/agents/architecture.md)、[ui-and-sessions.md](docs/agents/ui-and-sessions.md) |
| 新角色、角色索引/DSL、token、夜序、相克、角色规格 | `botc-role-change` | [roles.md](docs/agents/roles.md)、[role-index.md](docs/agents/role-index.md) |
| 夜晚唤醒、行动取消、死亡/复活、黎明、特殊胜利 | `botc-night-death` | [game-flow.md](docs/agents/game-flow.md)、[regression.md](docs/agents/regression.md) |
| 魔典、技能网格、点击映射、聊天、私聊、面板并发和显隐 | `botc-ui-chat` | [ui-and-sessions.md](docs/agents/ui-and-sessions.md) |
| 板子、自定义池、全员追忆、配板发牌、开局和重开 | `botc-board-deal` | [game-flow.md](docs/agents/game-flow.md) |
| 检查、构建、inspect、依赖素材、日志、发布和文档收尾 | `botc-build-release` | [workflow.md](docs/agents/workflow.md) |

需要专项复核时，按改动选择 `botc-role-reviewer`、`botc-state-reviewer`
或 `botc-ui-reviewer`。当前环境不能直接调用某个智能体时，
必须读取对应的 `.github/agents/*.agent.md` 并由主执行者按其流程完成；
不能直接调用技能时同样读取对应 `SKILL.md`，不得因入口缺失而跳过。
智能体结论不能替代工具检查，也不能作为扩大改动范围的理由。

## 5. 标准修改闭环

1. 明确任务和验收范围，加载一个匹配技能，阅读对应专题文档。
2. 精确搜索函数名、角色索引或界面文字，只读取函数体、调用点和必要全局状态；
   不整份读取主脚本。
3. 用函数边界做最小定向修改；批量替换后重新定位插入点，
   检查括号层级、变量声明和中文完整性。
4. 涉及角色时先维护角色规格，再接入数据表、能力、token、夜序、文本、图标、
   板子和重置逻辑。
5. 运行完整 `tools/botc.cmd check`；失败时先读首个错误及上下文，修复后重跑。
6. 默认不执行 `build`，不自动创建测试地图；只有用户明确要求构建或发布时，
   才运行 `tools/botc.cmd build`，并对本次构建产物运行
   `tools/botc.cmd inspect`。
7. 已构建时核对自定义脚本和初始化函数仍在、依赖符合预期、UI/资源齐全，
   整图检查没有 error；未构建时在报告中明确写未执行。
8. 复核本次差异和相关调用点，按 [regression.md](docs/agents/regression.md)
   覆盖受影响的正常、失效、边界、换位和第二局场景。
9. 工具入口、路径、容量、业务规则或函数导航变化时，
   同步更新对应专题文档、有效链接和实际存在的函数名。

### 完成定义（DoD）

- 只改动任务范围内的文件；没有整文件换行/编码转换、无关格式化或意外资源变更。
- `check` 和必要的单元测试/`role audit` 已通过，并如实报告结果；
  未擅自执行 `build`。用户明确要求构建时，`build`、`inspect` 已通过。
- 已核对相关回归项；没有实机验证时不得声称“已实测”或“视觉验收通过”。
- 新增或移动的 Markdown 相对链接有效；
  函数导航中显式列出的函数都能在主脚本中找到定义或声明。
- 最终说明变更内容、验证结果、未验证项和仍需人工确认的问题。

## 6. 运行边界、日志与收尾

- **不自动创建测试地图、不自动启动游戏**：日常修改默认只做 `check` 等静态检查，
  不得自行运行 `build` / `test` 或拉起星际 II；只有用户明确要求时才构建、启动和实测。
- 用户要求实测后，按时间检查新产生的 `ScriptError.txt`、`Alerts.txt`、
  `UI.txt` 和 `Text.txt`；`ALIVE` 只表示进程存活且无新脚本错误，
  不代表地图已成功显示。登录页或线上依赖未解析时由用户手动确认。
- **不自动创建备份，不更新项目记忆**；备份由用户管理，
  项目上下文以当前仓库和本文件为准。
- 日常代码或文档修改完成后，不立即更新 `CHANGELOG.md` 或腾讯文档。
  用户明确要求 Git 提交或推送时，才在提交前审查本次待提交差异，
  将需要记录的变化在 `CHANGELOG.md` 当日分类中统一整理一次并随代码提交；
  推送成功后，再把同日新增或调整的条目增量同步到腾讯文档
  「星际血染钟楼更新日志」，不要整篇覆盖。同一批改动不按单次修改重复追加，
  发布流程另按发布要求执行。只读分析、纯聊天和未改正文的任务不更新。
- 用户当次明确要求立即更新日志，或明确限定“不改 CHANGELOG、不做外部同步、
  不提交”时，以当次指令为准，并在完成报告中说明执行情况；不得自行提交 Git。
- 发布、开源素材和版本记录的完整要求见
  [workflow.md](docs/agents/workflow.md)。

## 7. 详细规则索引

- [工具、构建、修改安全、日志与发布](docs/agents/workflow.md)
- [项目架构、文件格式、座位真值、能力层与容量](docs/agents/architecture.md)
- [角色 DSL、夜序、接入清单与文本规范](docs/agents/roles.md)
- [完整角色索引、阵营状态、表长与扫描边界](docs/agents/role-index.md)
- [座位、魔典、UI、聊天、私聊、退出与声望](docs/agents/ui-and-sessions.md)
- [身份能力、板子、全员追忆、昼夜死亡与 Bank](docs/agents/game-flow.md)
- [长期人工/自动回归清单](docs/agents/regression.md)
- [按功能查找实际函数入口](docs/agents/function-navigation.md)
