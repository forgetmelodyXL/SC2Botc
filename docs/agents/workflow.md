# 工具、构建、修改安全与发布

返回 [AGENTS.md](../../AGENTS.md)。角色 DSL、接入和文本规范见 [roles.md](roles.md)；回归清单见 [regression.md](regression.md)。

## 1. 正式文件与环境

### 1.1 正式文件

- 正式脚本：`scripts/BOTC.galaxy`。
- 当前基础地图：`base/BOTC.SC2Map`。
- UI 依赖源：由 `BOTC_UI_MOD` 指定。
- 可提交素材：`assets/source/` 保存原图，`assets/game/` 保存自动注入地图的运行素材。
- 仅本地素材：`data/local_assets/`。
- 本地化字符串 `zhCN.SC2Data/LocalizedData/GameStrings.txt`（含加载屏文字 `LoadingScreen/Title`、`LoadingScreen/TextBody`）已从二进制包导出为独立可入库文件 `assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt`。日后改加载屏文字或地图名、PatchNote 等本地化内容，只改这份 txt，不要在 SC2 编辑器里直接改 `base/BOTC.SC2Map` 内部的同名成员——否则下次 build 会被这份 `assets/game/` 文件覆盖回去。
- 加载屏进度条上方的提示语不在地图的 `MapInfo` 里，来自暴雪内置提示池：`Liberty.SC2Mod/Base.SC2Data/GameData/GameUIData.xml` 的 `CGameUI id="Dflt"` 登记了 60 条 `LoadingScreenHelp`（指向 `LoadingScreen/Help00..Help59`），`Swarm.SC2Mod` 再追加 `Help60..Help62`，加载屏每次从依赖链合并后的池里随机抽一条。地图用 `assets/game/Base.SC2Data/GameData/GameUIData.xml` 覆盖：**地图级 `<CGameUI>` 对数组是按 `index` 合并，不是整组替换**，只写 3 条不带 `index` 的条目时其余内置条目仍会保留。所以该文件显式占住 `index="0..2"`（`Help11` / `Help12` / `Help13`），并把 `index="3..64"` 逐条写成 `removed="1"`（覆盖 Liberty 的 60 条、Swarm 追加的 3 条并留余量），加载屏最终只剩三条。三条中文文案由上面那份 `assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt` 覆盖同名 key；调整提示池改前者，改文案改后者，两者都由 build 注入，不要改 `base/BOTC.SC2Map`。
- 构建输出：由 `BOTC_BUILD_DIR` 指定，默认 `work/`。
- 工具目录：仓库内的 `tools/`；完整说明见 [tools/README.md](../../tools/README.md)。
- 脚本检查器：`tools/vendor/galaxy_checker`（galaxy-checker 0.1.0，GPL-3.0）；官方库精简集在 `tools/vendor/galaxy_libs/98370`，可用 `BOTC_GALAXY_LIBS` 覆盖。
- 黑名单句柄列表直接写在主脚本 `scripts/BOTC.galaxy` 的 `BOTC_Init()` 末尾（`g_banHandle` / `g_banHandleN`），由 `BOTC_BanCheck()` 开局遍历真人座位命中即踢出；最多 32 条、子串匹配、区分大小写。观察者名单（`g_obsHandle` / `g_obsHandleN`，同一套写法与上限）紧挨其后，由 `BOTC_ObsCheck()` 只通报并打标记、不踢出。

### 1.2 固定环境

- Python：优先使用 `BOTC_PYTHON`，否则使用 `py -3` 或 `python`。
- MPQ 写入：`tools\vendor\StormLib.dll`，固定 v9.40 x64。
- 星际 II：由 `BOTC_SC2_ROOT` 指定，默认使用标准安装目录。
- ModKit：必须通过 `MODKIT_PATH` 明确指定，不得依赖未确认的默认路径。
- 游戏日志与测试地图目录由 `tools/botc_config.py` 按当前用户目录解析。

### 1.3 常用命令

```powershell
tools/botc.cmd check
tools/botc.cmd check --fast
tools/botc.cmd build
tools/botc.cmd inspect "构建出的地图.SC2Map"
tools/botc.cmd selftest
tools/botc.cmd index
tools/botc.cmd agents lint
tools/botc.cmd test "构建出的地图.SC2Map"
tools/botc.cmd design prompt "一句话角色描述"
tools/botc.cmd design validate 角色DSL.json
tools/botc.cmd design compile 角色DSL.json --out 角色计划.md
tools/botc.cmd role list
tools/botc.cmd role audit 角色规格.json
tools/botc.cmd role audit --all
tools/botc.cmd role index --check
tools/botc.cmd build --private-mode release
tools/botc.cmd build --private-mode test
```

`selftest` 运行 `tools/tests` 下的单元测试；`index` 生成或更新导航索引；`agents lint` 校验智能体/技能文档入口与规则链接。后两者以当前工作树中实际提供的命令行为准。

## 2. 标准开发与自检闭环

1. 按 [AGENTS.md](../../AGENTS.md) 的技能与智能体规则加载本次任务所需的一个项目技能及必要的 API 参考，明确任务和验收范围。
2. 精确搜索函数名和关键字符串，只读取命中位置附近的必要代码。
3. 确认本次只处理一个功能或一个 Bug，不顺便恢复已停用功能。
4. 对正式脚本做最小定向修改，不整份重排或格式化。
5. 运行 `tools/botc.cmd check`。语法、类型和语义检查由内置 galaxy-checker 完成，项目专有规则（BOM/CRLF、板子数组容量、`TriggerCreate` 回调签名、空格补齐损坏）由 `tools/galaxy_check.py` 保留；只需快速回归时可加 `--fast`。
6. 涉及角色时，先维护角色规格，再运行 `role audit`；批量改动运行 `role audit --all`，并运行 `role index --check` 核对脚本索引、`roles/` 规格与 `docs/wiki/BOTC角色页索引.md` 三方一致。`role audit` 不传 `--map` 时跳过地图资源核对，构建后补一次。
7. 默认不运行 `tools/botc.cmd build`，不自动创建测试地图；只有用户明确要求构建、实测或发布时才构建。
8. 已按要求构建时，再检查本次构建地图：运行 `tools/botc.cmd inspect "构建出的地图.SC2Map"`，核对：
   - `MapScript.galaxy` 存在且大小合理。
   - 自定义脚本首尾标记和初始化函数存在。
   - 只保留预期的依赖。
   - 内嵌 UI 文件和资源存在。
   - galaxy-checker 整图检查没有 error（`inspect` 末尾的 `check` 行）。
9. 让匹配的智能体结合相关技能复核本次差异及实际 `check` 结果；如已执行 `build` / `inspect`，一并复核其结果。主执行者核实发现的问题后，只处理本次任务范围内的缺陷。
10. 不自动创建测试地图或启动游戏：日常修改默认只做到 `check` 等静态检查，不得自行运行 `build` / `tools/botc.cmd test` 或拉起星际 II 客户端；只有在用户明确要求时才执行对应操作。
11. 用户要求验证时运行 `tools/botc.cmd test`，并人工确认实际画面。
12. 检查最新 `ScriptError.txt`、`Alerts.txt`、`UI.txt` 和 `Text.txt`。
13. 确认没有自动创建备份，也没有更新项目记忆。
14. 如已构建，确认输出 `DocumentInfo` 只保留虚空之遗战役依赖，没有遗留的私有 `bnet:` 或 `file:Mods\...` 依赖。
15. 日常代码修改到此完成，不自动更新 Changelog 或腾讯文档；该环节延后到用户明确要求 Git 提交 / 推送时，按本节末尾的“提交 / 推送时的更新日志”执行。

`test` 报告 `ALIVE` 只表示进程存活且没有新 `ScriptError`，不等于地图已成功显示。网易账号登录页、Battle.net 未登录或线上依赖未解析时，必须由用户手动确认。

### 提交 / 推送时的更新日志

- 用户明确要求 Git 提交或推送时，先审查本次待提交差异，再按当日日期分类（界面与操作 / 角色与机制 / Bug 修复 / 其他）统一整理需要记录的变化。同一批改动只整理一次，合并重复主题；已有准确条目不重复追加。
- 本地 `CHANGELOG.md` 随本次代码一起提交，然后执行用户要求的 Git 提交 / 推送。
- 推送成功后，用 doc-mcp 的 `find_and_replace` / `insert_paragraph_with_text` 将同日新增或调整的 Changelog 条目增量同步到腾讯文档「星际血染钟楼更新日志」，不整篇覆盖；没有可用授权或连接时明确报告未完成。
- 纯聊天、只读分析、未改动 `.galaxy` / `.md` 正文时不单独更新；用户当次明确要求立即更新日志，或明确限定“不改 CHANGELOG / 不做外部同步”时，以当次指令为准，并在完成报告中说明执行情况。

## 3. 解包构建流程

### 3.1 默认路线

- 需要构建时使用 `tools/botc.cmd build`（分离脚本模式；不要改回内联模式）；日常修改不自动执行。
- 构建器复制基础地图，定位 `MapScript.galaxy` 中的：
  - `// Custom Script: BOTC_Init()`
  - `// Custom Script Initialization`
- 只替换两者之间的自定义脚本区段，保留编辑器生成的头尾、触发器初始化和 `InitMap()`。
- 不得把整个 `MapScript.galaxy` 直接替换成脚本源文件。
- 写入后必须回读 `MapScript.galaxy`，确认自定义脚本、`InitCustomScript()` 和 `InitMap()` 都还在。
- 基础地图不得被原地修改；每次输出新的构建地图。
- 默认分离脚本模式：包内 `MapScript.galaxy` 只保留 `include "BOTC_CustomLogic"`，逻辑写入包内成员 `BOTC_CustomLogic.galaxy`。这样不会把新脚本与基础图中残留的旧外部成员混成两份，避免地图载入后整套脚本静默失效。
- `tools/quick_sync.ps1`、CI 同样使用分离脚本模式；如需兼容旧流程，可显式传入 `--inline-script`。分离成员由 `scripts/BOTC.galaxy` 在构建时生成，仓库中没有独立的 `BOTC_CustomLogic.galaxy` 源文件。
- 每次生成测试地图后自动清理当天之前的旧测试地图：`build` 清理输出所在的受管目录（默认 `work/`），`test` 清理 `work/test/`，`tools/quick_sync.ps1` 清理 `Maps\Test`（可用 `BOTC_SYNC_OUTPUT_DIR` 覆盖）。
- 清理只认本工具的固定命名（`血染钟楼_build_` / `botc-test-` / `BOTC_sync_` 前缀加 `yyyyMMdd-HHmmss.SC2Map`）并限定在受管目录内，先打印待清理清单、再报告删除数量与失败项；当天生成的地图保留，`base/`、源码、正式地图和用户手放的文件不动。实现在 `tools/map_cleanup.py`。

### 3.2 UI 与依赖

- `base/BOTC.SC2Map` 已包含构建所需的 UI 文件。
- 公开构建不再读取或修改外部 UI 模块。
- 基础地图只保留虚空之遗战役依赖。
- 修改 UI 时直接更新基线地图，并重新运行构建和实际画面验收。
- 构建产物不附加任何私有 mod；黑名单已内嵌在主脚本中。

### 3.3 编辑器边界

- 编辑器仅用于地形、游戏属性、隐藏属性、资源导入、地图信息和平台发布。
- 大厅侧要手工勾选的玩家属性、游戏变体、`Access`（Unlocked / Locked / Hidden）与队伍布局清单见 [lobby-config.md](lobby-config.md)。
- 采用直写构建后，不要让编辑器保存或 Test Document 覆盖正式构建地图。
- 在编辑器修改基础地图后，应另存为新基础图，再重新运行 `inspect` 和 `build`。
- 直接写入方式无法修改 `(attributes)` 等特殊 MPQ 成员时，仍由编辑器维护基础图。

### 3.4 故障回退

只有以下情况才允许临时回到编辑器粘贴：

- 用户明确要求。
- 解包构建器无法写入当前地图格式。
- 需要验证脚本源文件与编辑器编译器差异。

回退后仍要把最终脚本同步回 `scripts\BOTC.galaxy`，下一次构建继续使用解包路线。

## 4. 修改安全规则

1. 修改前先精确搜索：

```powershell
rg -n -F -m 20 'BOTC_函数名' scripts\BOTC.galaxy
```

2. 不知道函数名时，先用一个精确界面文字定位，再改用命中函数名搜索。
3. 不整份读取当前约 11 万行、7 MB 的主脚本，只读取函数体及调用点附近片段；规模会变化，以实际文件为准。
4. 用花括号范围定位函数体，不用可能重复出现的文本锚点直接替换。
5. 若需要批量替换，完成所有前置替换后重新测量插入位置。
6. 插入后必须验证：
   - 全文 `{}`、`[]`、`()` 配平。
   - 目标函数行号范围正确。
   - 新代码位于函数体或分支的正确层级。
   - 所有局部变量声明在第一条语句之前。
7. 修改 `if` 条件后打印整行人工核对，不能只看括号总数。
8. 检查字符串和注释外的括号深度，不能只做全文计数。
9. 禁止使用会先清空再写的补丁工具修改正式脚本。
10. 不自动创建备份；用户自行管理备份。
11. 不更新 `BOTC_项目记忆.md`，项目上下文由当前仓库和 AGENTS 维护。
12. 旧版 `BOTC_开发手册.md` 只作历史参考。

## 5. 日志与验收

- `ScriptError.txt`：脚本解析错误和运行期 Galaxy 错误。
- `Alerts.txt`：资源和模型警告。
- `UI.txt`：UI 框架、布局和控件错误。
- `Text.txt`：文本尺寸和字体警告。
- `Graphics.txt`：DirectX 设备重置；历史上可自动恢复，不能单独作为失败依据。
- 检查日志时必须按时间过滤，只分析本次启动之后的新文件。
- 网易账号登录页和“无法运行游戏”不是地图错误；直接启动前必须已有登录态。
- 基础地图的 UI 已经内嵌，不依赖外部 UI 模块。
- 构建成功和脚本无错误不等于界面视觉验收，仍要检查实际画面。

## 6. 开源协作与发布

- 角色原图放入 `assets/source/`，DDS 等运行素材放入 `assets/game/`，并记录来源。
- 不提交 StormLib 之外来源不明的程序二进制；第三方依赖必须附版本、许可证和 SHA256。
- 不提交账号、Cookie、Battle.net 缓存或本机绝对凭据；黑名单已内嵌在主脚本，不再使用私有依赖。
- 新角色必须附带角色规格、能力文本、测试场景、图标和相克说明。
- 一句话生成结果只能作为草稿，不能绕过人工规则审查。
- 发布前至少运行：
  - `tools/botc.cmd check`
  - `python -m unittest discover -s tools\tests -v`（或 `tools/botc.cmd selftest`）
  - `tools/botc.cmd role audit --all`
  - `tools/botc.cmd role index --check`
  - `tools/botc.cmd build`
  - `tools/botc.cmd inspect`
- 最终构建文件名和包内地图名分开管理。
- 每次发布记录版本、主要角色变化、已知问题和实测结果。

## 7. 文档维护

- [AGENTS.md](../../AGENTS.md) 只保留最高优先级红线、常用入口、路由、闭环和收尾要求，保持不超过 200 行（最好 140–180 行）。
- 详细长期规则维护在 `docs/agents/`，不要把单次事故过程、临时任务状态或大段函数清单重新堆回 AGENTS.md。
- 工具入口、正式路径、依赖结构、角色 DSL、座位/会话规则或函数导航改变时，必须同步对应专题文档。
- 历史设计只作参考；当前行为以正式脚本、工具测试和游戏实测为准。
- 历史方案稿与审计稿（正文为当时快照，顶部各有状态说明，现状以脚本与实测为准）：
  [bank-integrity-plan.md](bank-integrity-plan.md)（Bank 篡改防护分期，P0 已落地）、
  [shop-intro-broadcast-plan.md](shop-intro-broadcast-plan.md)（积分商城【入场播报】，已实现）、
  [image-asset-audit.md](image-asset-audit.md)（2026-12-18 图片资源审计）。
- 新增或移动文档后，检查相对 Markdown 链接有效；导航函数必须能在 `scripts/BOTC.galaxy` 中找到定义或声明。
