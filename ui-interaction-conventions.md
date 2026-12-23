# 界面与交互约定（界面交互工程师知识库）

> 适用范围：XML UI 与原生界面屏蔽、Galaxy 侧对话框与回调、魔典 / 技能网格 / 聊天 / 私聊审批的层级与显隐、多面板并发、简体中文文案、重绘与回调性能。
> 依据：2026-12-15 对当前工作树的静态阅读（Linux 环境，未 build、未实机）。主脚本实测 [BOTC.galaxy](scripts/BOTC.galaxy) 共 **119,055 行 / 7,592,144 字节**，与 [AGENTS.md](AGENTS.md) 里 112,367 行的快照不同，引用具体行号前请重新确认。
> 标记约定：**【事实】**＝代码或文档可直接核对；**【推断】**＝我根据代码模式归纳、代码中没有明文规定；待定项统一放 [第 12 节](#12-待确认清单不替团队定规则)。

---

## 1. 与现有文档的分工

现有文档已经覆盖了大量**业务规则**，本文不重复，只补充界面实现层的结构与约定：

| 现有文档 | 已覆盖内容 | 本文的处理 |
| --- | --- | --- |
| [docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) | 座位/观察者真值、私聊房主制与两阶段审批、阶段切换、聊天换行、系统信息类别、判定弹窗与唤醒面板 | 只引用条目，补充其**实现位置与代码结构** |
| [docs/agents/architecture.md](docs/agents/architecture.md) | 文件格式、座位三口径、脚本格式硬约束（BOM/CRLF/局部变量前置） | 直接引用，不重复 |
| [docs/agents/regression.md](docs/agents/regression.md#L114-L136) | UI / 点击 / 判定框 / 文本 / 私聊审批的人工回归项 | 作为验收入口引用，不复制清单 |
| [docs/agents/workflow.md](docs/agents/workflow.md) | check / build / inspect / test 边界 | 说明这些工具**查不到**哪些界面问题 |
| [tools/README.md](tools/README.md) | 工具链、黑名单、角色流程 | 只引用检查能力 |

【事实】`tools/botc.cmd check` 的项目专有规则集中在 [galaxy_check.py](tools/galaxy_check.py)：BOM/CRLF、板子数组容量、`TriggerCreate` 回调签名（[L533-L564](tools/galaxy_check.py#L533-L564)）、保留字 `actor` 不能当变量名（[L516-L530](tools/galaxy_check.py#L516-L530)）。**没有**任何规则检查对话框坐标、控件重叠、显隐状态或图层顺序。

【推断】因此"界面没被盖住 / 按钮点得到 / 面板不串玩家"这类问题只能靠人工回归，不能因为 `check` 通过就认为界面正确。

---

## 2. XML UI 结构与控件命名

### 2.1 仓库内只有一份 Layout，且只用于屏蔽原生 UI

**【事实】** 除 `tools/vendor/` 的官方库外，仓库内 `.SC2Layout` 只剩一份：

1. [BotcChatHide.SC2Layout](assets/game/Base.SC2Data/UI/Layout/BotcChatHide.SC2Layout) —— 只保留不对应同步帧类型的覆写（聊天区、日志面板、盟友/资源对话框本体、小地图 Ping 标记、控制台 Stub 尺寸与 3D Model）。MenuBar、盟友/资源按钮、PingPanel、Idle/Pylon 按钮、资源栏等同步帧由脚本 `BOTC_LeaderPanelSuppress()` 在初始化时按白名单关闭，不再逐帧兜底：**31 ConsolePanel（指令卡，巡逻 P）与 36 ArmyButton（F2 选择全部军队）自 2026-12-23 起显式放开**，其余帧（含 32 IdleWorkerButton、35 StatusUI）仍全关。

**【事实】** 游戏内所有业务面板（魔典、技能、日志、笔记、身份网格等）都不是 XML 自定义 Frame，而是在 Galaxy 里用 `DialogCreate` + `DialogControlCreate` 运行时创建（例如 [37611-37617](scripts/BOTC.galaxy#L37611-L37617) 建魔典）。【推断】这套工程把 XML 层限定为"改原生界面"，业务 UI 全部走脚本，因此改 UI 基本等于改 `BOTC.galaxy`，不存在独立的 UI 描述文件。

### 2.2 Layout 写法上可复用的约定

以下都是从 [BotcChatHide.SC2Layout](assets/game/Base.SC2Data/UI/Layout/BotcChatHide.SC2Layout) 直接读出的做法，属于该文件的既定约定：

- **全路径 name + 固定 file**：Frame 的 `name` 写完整路径（`GameUI/UIContainer/FullscreenUpperContainer/...`），`file="GameUI"`（L10-L19 的注释明确写了这一点；实例见 L24、L56、L78）。
- **父级和子级都要补一遍**：注释说明"父级藏了子级也照样补"（L21-L23），因此 MenuBar 藏掉后，MenuButton / SocialButton / ChatButton / HelpButton 各自再写一次（L28-L46）。
- **只写 `Visible=false` 不够**：引擎运行时会重新设为可见，所以再叠 `Alpha=0` 或把锚点挪出屏幕（L51-L59、L75-L81、L93-L101 三处注释都记录了同一类问题与同一种补救）。
- **注释格式**：`【日期】现象 → 原因 → 处理方式`，便于回溯（L21、L51、L75、L93）。【推断】这是本仓库对"原生 UI 补丁"的事实上的变更记录规范。
- **尺寸压缩用子帧 Height=0**：`InfoStub` / `CommandStub` / `MinimapStub` 改高度（L116-L124），而不是隐藏父容器。

### 2.3 Galaxy 侧控件命名

**【事实】** 控件句柄一律是 `int`（原生声明 [natives.galaxy#L1386](tools/vendor/galaxy_libs/98370/TriggerLibs/natives.galaxy#L1386) `native int DialogCreate`），全局变量按后缀区分用途：

| 后缀 | 含义 | 示例 | 数量级 |
| --- | --- | --- | --- |
| `...Dlg` | 对话框本身 | [g_grimDlg 1147](scripts/BOTC.galaxy#L1147)、[g_pickDlg 3035](scripts/BOTC.galaxy#L3035) | 127 个声明 |
| `...Btn` | 按钮 | [g_grimOpenBtn 1144](scripts/BOTC.galaxy#L1144) | 203 个声明 |
| `...Lbl` | 文本标签 | [g_reqLabel 17282](scripts/BOTC.galaxy#L17282) | 55 个声明 |
| `...List` | 列表框 | [g_sessList 17273](scripts/BOTC.galaxy#L17273) | 28 个声明 |
| `...Edit` | 输入框 | [g_brewerEdit 1190](scripts/BOTC.galaxy#L1190) | — |
| `...Icon` / `...Hit` / `...Check` | 图标 / 透明点击区 / 勾选 | [g_abNewIcon 18716](scripts/BOTC.galaxy#L18716)、[g_abNewHit 18714](scripts/BOTC.galaxy#L18714) | — |

（数量为 `grep` 统计的声明条数，只作命名趋势参考。）

**【推断】** 命名后缀是弱约定而非强制：存在 `g_grimSeat`（座位按钮）、`g_reqYes` / `g_reqNo`（请求框按钮）、`g_sayBtnP`（公共聊天开关）等不带标准后缀的名字，新增代码时"跟随同面板已有命名"比"套后缀表"更安全。

### 2.4 每玩家状态与 `[PLAYER]` 标记

**【事实】** 按物理玩家分别保存的数组使用长度 14（下标 1..13 有效，0 段保留），并在声明上方统一标注 `// [PLAYER] 按物理玩家/客户端记，不随换座位对调`。全脚本共 **277 处**该标记，例如 [L171-L203](scripts/BOTC.galaxy#L171-L203)、[L1131-L1136](scripts/BOTC.galaxy#L1131-L1136)。多槽位数组用 `p * N + slot` 展开，如私聊行 `14 行 × 14 玩家`（[g_pmRow 1135](scripts/BOTC.galaxy#L1135)）、身份网格 `64 格 × 14 玩家`（[g_pickSlotRole 3050](scripts/BOTC.galaxy#L3050)）、笔记 `p * 8 + 行号`（[L173](scripts/BOTC.galaxy#L173)）。

**【推断】** `[PLAYER]` 是给后续维护者的显式提示：换座（交换 `g_who`）时这些数组**不要**跟着换，否则会把 A 的界面状态送给 B。

---

## 3. 创建方式、坐标与尺寸体系

### 3.1 五个创建辅助函数

**【事实】** 面板内部控件统一走这五个封装，而不是散写 `DialogControlCreate`：

| 函数 | 位置 | 关键行为 |
| --- | --- | --- |
| `BOTC_NewLabel` | [6298-6301](scripts/BOTC.galaxy#L6298-L6301) | 左对齐标签，透明背景，字号 2.0 |
| `BOTC_NewLabelC` | [6303-6307](scripts/BOTC.galaxy#L6303-L6307) | 居中标签 |
| `BOTC_NewEdit` | [7005-7010](scripts/BOTC.galaxy#L7005-L7010) | 输入框 |
| `BOTC_NewButton` | [7012-7017](scripts/BOTC.galaxy#L7012-L7017) | 按钮，文本走 `StringToText(label)` |
| `BOTC_NewImageItem` | [7019-7026](scripts/BOTC.galaxy#L7019-L7026) | 图片，默认 `SetDialogItemAcceptMouse(false)` |
| `BOTC_NewList` | [7028-7033](scripts/BOTC.galaxy#L7028-L7033) | 列表框 |

**【事实】** 图片控件默认不接鼠标（[7023](scripts/BOTC.galaxy#L7023)），文本标签在会挡住点击的位置也会显式 `SetDialogItemAcceptMouse(false)`，例如魔典标题（[37620-37621](scripts/BOTC.galaxy#L37620-L37621)）、剧本角色表标题（[18706](scripts/BOTC.galaxy#L18706)）。角色表的图标则"叠在按钮上面、且不接鼠标，点下去穿到按钮"（[18686](scripts/BOTC.galaxy#L18686)）。

**【推断】** 本项目的点击模型是"透明按钮当命中区 + 图片/文字当皮"，任何后加的装饰控件都应默认 `AcceptMouse(false)`，否则会把下面按钮的点击吃掉。

### 3.2 坐标系：以 1200 高为基准

**【事实】** 拖动命中的注释明确写了内部 UI 分辨率：高度固定 1200，宽度随比例变化（16:9 = 2133、16:10 = 1920、4:3 = 1600），并同时兼容 1920×1080；命中判定对四种组合各试一次（[9161-9205](scripts/BOTC.galaxy#L9161-L9205)）。

**【事实】** 锚点用 `c_anchorTopLeft` / `c_anchorTopRight` / `c_anchorBottomLeft` / `c_anchorRight` / `c_anchorCenter`，坐标是相对锚点的像素；面板整体位置在 `DialogCreate(w, h, anchor, x, y, false)` 给定（如左侧面板 500×298 @ topLeft(10,20)，[17241-17243](scripts/BOTC.galaxy#L17241-L17243)）。

**【推断】** 新增面板必须按 1200 高设计，横坐标在 4:3（1600 宽）下仍要能放下；`BOTC_DlgTopHit` 的写法可作为"我的面板是否也需要多分辨率兜底"的参考。

### 3.3 圆桌（魔典）几何

**【事实】** 12 个座位按 `g_ringX/g_ringY` 环形表摆放，再乘 0.9 缩放、y 以 520 为中线翻转（[35115-35123](scripts/BOTC.galaxy#L35115-L35123)）；每个座位相关控件的偏移固定为：座位按钮/图标 ±56、死亡叉 -58/-61、名字 +31、身份 -50、token 按钮 +59/-27、投票/标记/待办标签 ±50~79（[35126-35139](scripts/BOTC.galaxy#L35126-L35139)）。座位命中按钮 112×112（[37746](scripts/BOTC.galaxy#L37746)），最多显示 4 个 token 小格（[38812-38830](scripts/BOTC.galaxy#L38812-L38830)）。

**【推断】** 这些偏移是"以座位中心为原点"的局部排版，改圆桌半径只动环形表，不要逐个改控件坐标。

### 3.4 尺寸没有统一 token

**【事实】** 同类按钮存在多种尺寸：左侧面板小按钮 84×22、私聊按钮 160×30、底部入口 120×26 / 200×26、技能按钮 216×45、大面板底部 200×40、座位 112×112、角色图标 85×85（[17248-17350](scripts/BOTC.galaxy#L17248-L17350)、[17370-17389](scripts/BOTC.galaxy#L17370-L17389)、[18714](scripts/BOTC.galaxy#L18714)、[35130](scripts/BOTC.galaxy#L35130)）。

**【推断】** 尺寸是按面板手调的，没有全局常量；但有一条硬要求：按钮宽度必须容得下完整文案，不得出现省略号（注释见 [37634-37635](scripts/BOTC.galaxy#L37634-L37635)；聊天开关同理见 [docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 4 节）。

---

## 4. 图层、显隐与面板共存

### 4.1 图层 = 创建顺序

**【事实】** `BOTC_Init` 里有一整段定稿注释：对话框按创建先后分层，后建的在上；顺序为 数据 → 汉字预热 → 黑布 → 公聊/私聊窗 → …其余面板… → 选板子页/自定义剧本（[115582-115600](scripts/BOTC.galaxy#L115582-L115600)）。具体约束包括：

- 公聊/私聊黑底必须**先于**聊天窗创建，否则盖住文字（[115594-115596](scripts/BOTC.galaxy#L115594-L115596)、[23075-23078](scripts/BOTC.galaxy#L23075-L23078)）。
- 左侧面板留在魔典**下面**，避免挡圆桌点击（[115607-115610](scripts/BOTC.galaxy#L115607-L115610)）。
- 日志要建在魔典与时段计时**之后**，从而压在它们上面（[115615-115620](scripts/BOTC.galaxy#L115615-L115620)）。
- 夜间顺序 → 剧本角色表 → 游戏帮助 → 规则百科 → 笔记 依次后建，形成 笔记 > 帮助 > 角色表 的层级（[115683-115690](scripts/BOTC.galaxy#L115683-L115690)）。
- 菜单按钮最后建，保证永远点得到（[115699](scripts/BOTC.galaxy#L115699)）。

**【推断】** 想调某面板的前后关系，正确做法是调整 `BOTC_Init` 里的创建顺序，而不是运行时反复 `SetVisible`；把面板挪到别的创建位置会同时改变它与所有重叠面板的关系。

### 4.2 显隐：状态标志 + 按玩家可见性

**【事实】** 每个可开合面板都有"每人一份"的打开标志，显隐时同时改标志和对话框：`g_grimOn[14]`（[1146](scripts/BOTC.galaxy#L1146)）、`g_logOpen`、`g_abOpen`、`g_noteOn`、`g_tipOpen`、`g_pmPick` 等。打开/收起统一走 [BOTC_PanelToggle 18611-18641](scripts/BOTC.galaxy#L18611-L18641) 与 [BOTC_PanelOpen 18643-18680](scripts/BOTC.galaxy#L18643-L18680)：同一个按钮再点一次 = 收起，否则按类型打开。

**【事实】** 共享句柄只能用 `PlayerGroupSingle(p)` 控制单个人，禁止用 `PlayerGroupAll()` 隐藏某个玩家的界面（注释见 [84812-84817](scripts/BOTC.galaxy#L84812-L84817)）；`BOTC_HideAllUI` 对共享的私聊窗/黑底正是逐玩家设置，对独占的按钮容器则用 `PlayerGroupAll()`（[84804-84850](scripts/BOTC.galaxy#L84804-L84850)）。

**【事实】** 面板共存关系写在代码分支里：日志与魔典**不再互斥**（日志在魔典之上、角色表之下）；帮助与日志/魔典互斥；角色表（含夜序视图）不与日志/魔典/帮助/笔记互斥；笔记与所有页面共存（[18643-18645](scripts/BOTC.galaxy#L18643-L18645)、[18651-18653](scripts/BOTC.galaxy#L18651-L18653)）。打开魔典时若正处于"发起私聊选人"模式，会重新执行一次选人模式的控件收敛（[18662-18664](scripts/BOTC.galaxy#L18662-L18664)）。

**【推断】** 共存矩阵只存在于 `BOTC_PanelOpen` 的 if 分支和注释中，没有集中表；新增面板要自己决定跟谁互斥，并在 `BOTC_HideAllUI` / `BOTC_PhaseUiForceClose` 里补清理。

---

## 5. Galaxy 回调与点击映射

### 5.1 事件注册

**【事实】** 界面事件在 `BOTC_Init` 末尾统一注册（[115721-115735](scripts/BOTC.galaxy#L115721-L115735)）：

- 点击：`TriggerCreate("BOTC_Click_Func")` + `TriggerAddEventDialogControl(..., c_invalidDialogControlId, c_triggerControlEventTypeClick)` —— 注册的是**任意控件**的点击（[115721-115722](scripts/BOTC.galaxy#L115721-L115722)）。
- 聊天输入：`TriggerAddEventChatMessage`（[115724-115725](scripts/BOTC.galaxy#L115724-L115725)）。
- Tab 热键：`c_hotkeySubgroupNext`（"选择英雄 1"槽位），另有地图触发器里的"单位使用技能 qiehuan"调用 `BOTC_HotSwitch`（[115726-115738](scripts/BOTC.galaxy#L115726-L115738)）。
- 拖动：鼠标左键按下 / 抬起 + 鼠标移动三个事件（[115730-115735](scripts/BOTC.galaxy#L115730-L115735)）。

**【事实】** 所有通过 `TriggerCreate` 注册的回调签名必须是 `bool (bool testConds, bool runActions)`，检查器会逐条校验（[galaxy_check.py#L533-L564](tools/galaxy_check.py#L533-L564)）。历史事故记录：日志 tick 曾写成 `void ()`，导致该定时器实际不跑、日志不补画、公聊/私聊切换冷却永远停住（[8142-8144](scripts/BOTC.galaxy#L8142-L8144)）。

### 5.2 点击分发：句柄比较 + 早退消费

**【事实】** `BOTC_Click_Func` 只是包一层"点击中"标记后调用 `BOTC_ClickDo`（[15843-15851](scripts/BOTC.galaxy#L15843-L15851)）；`BOTC_ClickDo` 的模型是：

1. 取 `p = EventPlayer()`、`c = EventDialogControl()`（[12365-12366](scripts/BOTC.galaxy#L12365-L12366)）。
2. 一长串 `if (c == g_xxx)` 判断，命中后调用具体处理函数并 `return true`（消费掉这次点击）。
3. 未命中继续往下，最后落到通用逻辑（座位点击、聊天面板等）。

**【事实】** 分发**顺序本身是约定**，代码里有明确注释说明为什么某段必须先跑：

- 酿酒师输入询问必须先于原信息面板按钮分发（[12373-12376](scripts/BOTC.galaxy#L12373-L12376)）。
- 技能面板控件必须先按"控件所属逻辑格"处理，再走通用"正在选目标"的座位点击（[12790-12803](scripts/BOTC.galaxy#L12790-L12803)）。
- 说书人的固定 1~3 座信息框在通用座位点击之后单独处理（[12804-12810](scripts/BOTC.galaxy#L12804-L12810)）。

**【事实】** `BOTC_ClickDo` 的主体分成两段：`if (g_phase != 0)` 的提名阶段段，与随后的自由 / 夜晚段；提名阶段段末尾对非说书人 `return true`，说书人会继续落到自由段。**同一块面板只写在其中一段**时，另一个阶段点下去会落到函数末尾：面板不收、结论不写、流程不走（2026-12-23 赌徒夜间【死亡 / 存活】即此原因）。

**【约定】** 白天、夜间、提名阶段都可能出现的面板与说书人工具（说书人判定、赌徒、修行者、猎手 / 贞洁者 / 魔像、戏法师、测试模式 / 代理座位）统一收在 `BOTC_ClickPanelShared()`，由 `BOTC_ClickDo` 在分段之前调用一次；两段分发里不再各写一份，新增同类面板也只加在那里。每块面板保留自己的待判定状态守卫（如 `g_judgeKind != 0`、`g_gblSeat >= 2`），没有待判定时返回 `false`，不吞无关点击。

### 5.3 控件 → 逻辑格 → 权限

**【事实】** 技能面板是每人一套控件（`g_skillBtn[q]`、`g_skillSlotA/B/C[q]`、`g_skillOk[q]`、`g_skillCancel[q]`），点击时先反查控件属于哪个逻辑格：

- `BOTC_SkillControlOwner(c)` 线性扫描 1..13，返回控件所属逻辑格（[72428-72443](scripts/BOTC.galaxy#L72428-L72443)）。
- `BOTC_SkillClickControl(p, c)` 再做权限判定：只对 `p == g_who[q]`（该格现在坐的人）或说书人生效（[72457-72467](scripts/BOTC.galaxy#L72457-L72467)）。
- `BOTC_SkillPickerForPlayer(p)` 反查"这个物理玩家现在坐在哪一格、且那格正在选目标"（[72445-72455](scripts/BOTC.galaxy#L72445-L72455)）。

**【事实】** 魔典上的座位点击也是先转逻辑格：`BOTC_SkillPickSeat(q, b)` 接收"技能行动者逻辑格 + 目标逻辑格"，内部禁止选择已退出玩家（[72927-72946](scripts/BOTC.galaxy#L72927-L72946)）。

**【推断】** 这条链路就是"物理座位 / 逻辑格 / UI 索引三口径"在界面层的具体落地：控件数组用逻辑格，事件给的是物理玩家，权限判定必须用 `g_who` 换算，不能直接比较 `p` 与座位号。

### 5.4 身份网格点击只认快照

**【事实】** 每次布局都会把 64 个格子实际显示的角色写进 `g_pickSlotRole[(p * 64) + j]`（[38235-38237](scripts/BOTC.galaxy#L38235-L38237)、[38354](scripts/BOTC.galaxy#L38354)），点击入口第一步就把它换回角色索引（[40707-40709](scripts/BOTC.galaxy#L40707-L40709)）。声明处注释写明"点击只认这份快照"（[3050](scripts/BOTC.galaxy#L3050)）。

**【推断】** 不允许"用格子号再算一次角色"：过滤条件、页码、类别都在变，重算会与显示不一致。

### 5.5 Tab 与聊天开关

**【事实】** Tab 走 `BOTC_HotKey_Func → BOTC_HotSwitch → BOTC_SayToggle`（[17088-17109](scripts/BOTC.galaxy#L17088-L17109)），鼠标点【聊天：公聊/私聊】也走同一入口。`BOTC_SayToggle` 有 **250 毫秒冷却**（`g_sayCool[p] = 4`，4 拍 × 1/16 秒），注释说明连点/宏会把事件队列拖死，表现为聊天卡住、按钮无响应（[17042-17053](scripts/BOTC.galaxy#L17042-L17053)）。

**【推断】** 任何"每次点击都重绘多行文本"的开关都应加同类限频，否则属于已知的性能陷阱。

### 5.6 拖动与位置记忆

**【事实】** 笔记 / 剧本角色表（含夜序视图）/ 日志支持按住顶部拖动：位置以"相对屏幕中心的偏移"按玩家保存（[g_noteOffX/g_abOffX/g_logOffX 175-203](scripts/BOTC.galaxy#L175-L203)），拖动区高度 46（日志改为 24，避免压住顶部控件），并做四种分辨率的坐标反算（[9161-9205](scripts/BOTC.galaxy#L9161-L9205)）。日志是"全场共用一枚弹窗，但每个客户端独立定位"（[187-193](scripts/BOTC.galaxy#L187-L193)）。

**【推断】** 位置只在本次游戏内记忆，退出地图即重置（注释 [9175-9177](scripts/BOTC.galaxy#L9175-L9177) 区段说明），不写 Bank。

---

## 6. 魔典与技能网格的层级与显隐

### 6.1 魔典：一份对话框，13 个观察者分别渲染

**【事实】** `g_grimDlg` 是**单个**句柄（[1147](scripts/BOTC.galaxy#L1147)），创建一次（[37611-37618](scripts/BOTC.galaxy#L37611-L37618)）；每个观察者看到的内容由 `BOTC_GrimRender(ob)` 按玩家写入（[38630-38832](scripts/BOTC.galaxy#L38630-L38832)），所有文本/贴图/显隐都用 `PlayerGroupSingle(ob)`。显隐由 `g_grimOn[p]` + `DialogSetVisible(g_grimDlg, PlayerGroupSingle(p), ...)` 控制（[18657-18661](scripts/BOTC.galaxy#L18657-L18661)）。

**【事实】** 渲染读取哪一行有三层来源：伪造魔典（`g_grimFakeOn`）优先，其次"看别人那份"（`g_grimViewOn`），其次快照（`g_grimSnapOn`），否则读自己那一行（[38649-38664](scripts/BOTC.galaxy#L38649-L38664)）。自身座位那一格还有"只在真值/认知变化时同步"的特殊规则，避免玩家手填身份被立刻覆盖（[38712-38726](scripts/BOTC.galaxy#L38712-L38726)）。

**【事实】** 座位几何由 `BOTC_GrimRelayout` 统一算一次（[35097-35190](scripts/BOTC.galaxy#L35097-L35190)），渲染与重排分离：布局只动位置/显隐（用 `PlayerGroupAll()`），内容按观察者写。

**【事实】** 魔典不允许在提名阶段关闭（`g_phase != 0` 时强制保持打开并提示，[18570-18580](scripts/BOTC.galaxy#L18570-L18580)）；正在被唤醒行动时也不能关（[18593-18596](scripts/BOTC.galaxy#L18593-L18596)）。

### 6.2 token 显示规则

**【事实】** 每个座位最多 4 个 token 小格，分两轮：先画死亡类 token，再画其它；隐形槽（如 222）不画；`BOTC_TokHidden` 命中的按观察者身份决定是否可见（[38762-38830](scripts/BOTC.galaxy#L38762-L38830)）。死亡叉优先级：中途退出 → 蓝叉，死人票已用 → 黑叉，其余 → 红叉（[35149-35164](scripts/BOTC.galaxy#L35149-L35164)、[38748-38761](scripts/BOTC.galaxy#L38748-L38761)）。

### 6.3 技能面板

**【事实】** 技能按钮和技能面板是**每人一套**：`g_skillBtnDlg[14]`、`g_skillDlg[14]`、`g_skillT1/T2/T3`、`g_skillOk`、`g_skillCancel`（[17365-17391](scripts/BOTC.galaxy#L17365-L17391)、[2010](scripts/BOTC.galaxy#L2010)）。默认只显示【确认】【取消】，目标槽按角色显示 1~3 个（目标 3 只有特定角色出现），【不选】按需显示（[17383-17389](scripts/BOTC.galaxy#L17383-L17389)）。

**【事实】** 选目标期间（`g_skillPicking[格]`）会拦截对魔典的身份标记与 token 操作（[39261-39266](scripts/BOTC.galaxy#L39261-L39266)、[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 6 节）。玩家自己的技能面板**不提供取消**；说书人的信息位/贵族/工程师/农夫/多选面板才有 X（[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 8 节）。

### 6.4 身份网格

**【事实】** 网格固定 64 槽，按类别分块，默认每行 7 个、间距 120×130、图标 85×85（[38208-38213](scripts/BOTC.galaxy#L38208-L38213)、[18714](scripts/BOTC.galaxy#L18714)）；分类页/整页切换状态按玩家分别保存（`g_pickCatPageBy[(p * 4) + t]`，[38183-38190](scripts/BOTC.galaxy#L38183-L38190)），另有单类翻页按钮，页数 > 1 才显示（[38224-38226](scripts/BOTC.galaxy#L38224-L38226)）。两种布局并存：`BOTC_PickLayoutStacked`（四类同页，[38142-38238](scripts/BOTC.galaxy#L38142-L38238)）与 `BOTC_PickLayoutFor`（单类切换，[38240-38244](scripts/BOTC.galaxy#L38240-L38244)），由板子和模式决定（[38160-38168](scripts/BOTC.galaxy#L38160-L38168)）。

---

## 7. 多面板并发

### 7.1 两种句柄模型并存

**【事实】**

| 模型 | 例子 | 显隐方式 |
| --- | --- | --- |
| 单句柄 + 按玩家渲染 | 魔典 [1147](scripts/BOTC.galaxy#L1147)、身份网格 [3035](scripts/BOTC.galaxy#L3035)、日志 [937](scripts/BOTC.galaxy#L937)、剧本角色表旧面板 [298](scripts/BOTC.galaxy#L298)、信息位答题框 [2127](scripts/BOTC.galaxy#L2127) | `DialogSetVisible(handle, PlayerGroupSingle(p), ...)` |
| 每人一份句柄 | 笔记 [168](scripts/BOTC.galaxy#L168)、夜序窗口 [207](scripts/BOTC.galaxy#L207)、新版角色表 [18697](scripts/BOTC.galaxy#L18697)、技能面板 [2010](scripts/BOTC.galaxy#L2010) | 每人的 `DialogSetVisible(g_xxx[p], ...)` |
| 共享句柄但按玩家存槽位 | 私聊窗 [1130](scripts/BOTC.galaxy#L1130)、私聊行 [1135](scripts/BOTC.galaxy#L1135) | 数组各槽位存**同一**句柄，内容与显隐仍按 `PlayerGroupSingle(p)` |

**【事实】** 私聊窗是"全场只创建一套"的典型：`g_pmDlg[p]` 各槽位保存**同一个**句柄，文字/颜色/行显隐仍按玩家设置（[23154-23166](scripts/BOTC.galaxy#L23154-L23166)、[1135](scripts/BOTC.galaxy#L1135)）。夜序窗口则明确"每个玩家一份，拖动位置互不影响"（[207](scripts/BOTC.galaxy#L207)）。

**【推断】** 选择依据看起来是"是否需要独立位置/独立控件层级"：需要独立拖动或独立控件数量不同 → 每人一份；只是内容不同 → 共享句柄。这条没有成文规定，见待确认清单第 1 条。

### 7.2 并发冲突的处理手段

**【事实】**

- **互斥打开**：`BOTC_PanelOpen` 打开日志/魔典前会先关帮助；`BOTC_PanelToggle` 保证同一按钮二次点击 = 收起（[18613-18680](scripts/BOTC.galaxy#L18613-L18680)）。
- **阶段切换强制收尾**：`BOTC_PhaseUiForceClose(keepPanels)` 清掉所有"未完成的选人/审批/点座位"状态（含踢人、邀请、处决、死亡标记等），`keepPanels` 为真时保留阅读类窗口（[34781-34860](scripts/BOTC.galaxy#L34781-L34860)）。
- **收回唤醒按固定顺序收面板**：`BOTC_WakeActionPanelsClose(q)` 必须在关闭技能面板**之前**调用，否则模式 41/12 的取消分支会重新显示技能面板或信息框；模式 0（改身份）与"发送特定信息"绝不走取消（[71531-71542](scripts/BOTC.galaxy#L71531-L71542)、[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 8 节）。
- **退出选人模式**：从右上角打开别的面板时，若正处于"发起私聊选人"会先退出该模式，避免魔典按钮一直锁着（[18647-18650](scripts/BOTC.galaxy#L18647-L18650)）。
- **请求框不许被顶掉**：对方正在处理请求/审批时不再发新请求，只回统一等待文案（[11836-11841](scripts/BOTC.galaxy#L11836-L11841)）。
- **房间状态变化兜底**：每拍校验审批框前提是否仍成立，不成立直接作废收框（[86558-86616](scripts/BOTC.galaxy#L86558-L86616)）。

**【推断】** 并发的核心原则是"任何会改变上下文的操作（换阶段、换座、收唤醒、解散私聊）都必须把所有悬挂的选择态一起收掉"，而不是靠面板自己检测失效。

---

## 8. 聊天与私聊审批的交互流程

### 8.1 两个窗口 + 原生输入

**【事实】** 公聊窗 26 行（900×554 @ bottomLeft(10,10)），私聊窗 14 行（900×302 @ topLeft(10,320)），行高 21，先建 50% 透明底条再建文字（[23129-23169](scripts/BOTC.galaxy#L23129-L23169)）；黑底与黑手边框是**独立对话框**，共用一个句柄（[23079-23112](scripts/BOTC.galaxy#L23079-L23112)）。输入仍用星际原生聊天框，回车发送后由 `BOTC_ChatDo` 决定去处：`g_chatSay[p] == 1` 走私聊，否则走公聊（[16832-16839](scripts/BOTC.galaxy#L16832-L16839)）。

**【事实】** 公聊的发送受阶段限制：私聊时段非说书人不能公聊、提名各阶段只有发言者与说书人能说话（[16840-16877](scripts/BOTC.galaxy#L16840-L16877)）；公聊有 5 秒 5 条→禁言 15 秒的防刷屏（[16884-16888](scripts/BOTC.galaxy#L16884-L16888)）。

### 8.2 发起私聊：按钮 → 开魔典 → 点座位

**【事实】** 点击【发起私聊】进入选人模式（`g_pmPick[p] = true`），若已在模式内则再次点击 = 取消；进入时先做自愈清理（清掉不该存在的技能选目标/声称选人等锁），再打开魔典并只保留【关闭魔典】（[9380-9422](scripts/BOTC.galaxy#L9380-L9422)）。选人模式下魔典上的【正式开始】【处决】【死亡】【唤醒】【随机配板】【确认发放】【发送魔典】和所有 ＋ 都隐藏，并显示常驻提示"点一个座位，向他发起私聊"（[9347-9377](scripts/BOTC.galaxy#L9347-L9377)）。退出时还原各按钮并重排魔典（[9425-9439](scripts/BOTC.galaxy#L9425-L9439)）。

**【事实】** 点座位后进入 `BOTC_RequestChat`：依次检查结算阶段、屏蔽关系、夜晚规则、公聊时段、提名阶段、是否和自己、对方是否已在私聊（已在则转加入请求）、15 秒窗口内是否有人正在处理，最后弹请求框（[10591-10693](scripts/BOTC.galaxy#L10591-L10693)）。请求框就是左侧面板下方那三个控件：`g_reqLabel / g_reqYes / g_reqNo`，文案通过 `BOTC_NameSubst` 换成真名（[8932-8938](scripts/BOTC.galaxy#L8932-L8938)），关闭时清空并隐藏（[8940-8946](scripts/BOTC.galaxy#L8940-L8946)）。

### 8.3 加入审批两阶段

**【事实】** 点房间里某个普通成员 → 先问该成员（`BOTC_JoinMemberYes/No`），成员同意后才 `BOTC_JoinAskOwner` 复用房主审批；成员拒绝/超时静默作废（[11907-11945](scripts/BOTC.galaxy#L11907-L11945)）。点房主本人或从列表加入则直接问房主（[11733-11741](scripts/BOTC.galaxy#L11733-L11741)）。

**【事实】** 审批超时窗口是 15 秒 = 30 拍（`g_reqSec[p] = 30`，[8937](scripts/BOTC.galaxy#L8937)），由逐拍 `BOTC_ReqTick` 递减并在归零时作废（[86609-86615](scripts/BOTC.galaxy#L86609-L86615)）；失败一律静默：`BOTC_PmFailCore` 空实现，发起人不会收到"被拒绝/超时"提示（[8877-8895](scripts/BOTC.galaxy#L8877-L8895)）。

**【事实】** 说书人例外：说书人加入任何房间不需要成员同意（[11797-11802](scripts/BOTC.galaxy#L11797-L11802)），房间人数上限对说书人不生效（[11805-11808](scripts/BOTC.galaxy#L11805-L11808)）。

### 8.4 会话列表与匿名

**【事实】** 会话列表是 `g_sessList[p]` 列表框，每次刷新先 `RemoveAllItems` 再逐条重建（[8948-8967](scripts/BOTC.galaxy#L8948-L8967)）；成员过多时用左右按钮横向翻看（`g_sessXOff`，[17274-17279](scripts/BOTC.galaxy#L17274-L17279)）。含说书人的房间对其他玩家只显示"说书人"，房主与成员不可见（[8982-8985](scripts/BOTC.galaxy#L8982-L8985)）。

---

## 9. 界面文案写法（简体中文）

### 9.1 系统行七类前缀

**【事实】** 正式开局后（`g_started`），公共公告、公聊系统行、私聊存储、`Notice*`、`PmInfo`、字幕、投票日志统一经过 `BOTC_SysNormalize`，行首只能是七类：`【流程】【信息】【提醒】【交互】【警告】【结果】【审计】`，格式为 `【类别】正文`，标签后不加空格；常量定义在 [7039-7045](scripts/BOTC.galaxy#L7039-L7045)，识别函数为 [BOTC_SysCatOfText 7307-7316](scripts/BOTC.galaxy#L7307-L7316)，重写入口为 [BOTC_SysNormalize 7303](scripts/BOTC.galaxy#L7303)。规则全文见 [docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 7 节、[regression.md#L124-L131](docs/agents/regression.md#L124-L131)。

**【事实】** 分类是**按首词猜**的：`BOTC_SysPhraseCat` 用 `StringFind(...) == 1` 匹配开头短语，例如"不能/无法/请先/只能/冷却…"→【警告】，"你得知/你的身份/你选择…"→【信息】，"死亡/复活/处决/获胜…"→【结果】，"天亮了/投票开始/公聊时间…"→【流程】，"请说书人/请唤醒/轮到…"→【提醒】，"请选择/点一个/已向/已加入/私聊…"→【交互】，其余返回 -1 再落默认【信息】（[7076-7128](scripts/BOTC.galaxy#L7076-L7128)、[7065](scripts/BOTC.galaxy#L7065)）。旧标签（如 `【身份】`、`【时段】`、`【配板检测】`）也有一套合并规则（[7131-7178](scripts/BOTC.galaxy#L7131-L7178)）。

**【推断】** 这对写文案有直接影响：**换了开头词就会换分类**。写"请选择一名玩家"会进【交互】，写成"选择一名玩家"就掉进【信息】。新增系统文案时应先想好期望类别，再选开头词，或显式传类别（`BOTC_SysNormalizeCat`）。

### 9.2 哪些文本不走该格式化层

**【事实】** 身份详情、角色百科、按钮、弹窗标题、审批问题、魔典与胜利面板正文不走该层；`g_started` 为假时的选板/取名/自定义剧本/赛前统计保持原样；含 `----` 的结构行不参与归一化；玩家发言不得被当作系统行（[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 7 节，代码门控见 [8797-8807](scripts/BOTC.galaxy#L8797-L8807)）。

### 9.3 提示三件套的选择

**【事实】** `BOTC_Notice`（点击路径只进私聊框不进日志页）、`BOTC_NoticeKeep`（始终留档）、`BOTC_NoticeBox`（只进私聊框）、`BOTC_NoticeSub`（高频反馈合并，连续完全相同只显示一次）四者分工与实现见 [8797-8875](scripts/BOTC.galaxy#L8797-L8875)。`BOTC_NoticeSub` 的去重是**按玩家**保存上一条文本（[g_subLast 942](scripts/BOTC.galaxy#L942)）。

**【推断】** 选错入口的直接后果是"该留档的操作没留档"或"连点把日志刷满"，属于内容层的界面约定，不只是实现细节。

### 9.4 标点、括号与颜色

**【事实】** 中文正文使用全角标点与 `【】`、`「」`（脚本文本大量实例，如 [16468](scripts/BOTC.galaxy#L16468) 的 `…：<s val="ModLeftSize20">爽朗的大笑！</s>`、[37642](scripts/BOTC.galaxy#L37642) 的说明文字）；页码按钮用 ASCII `<` / `>`（[17276-17277](scripts/BOTC.galaxy#L17276-L17277)、[18733-18734](scripts/BOTC.galaxy#L18733-L18734)）——【推断】这是因为字体样式里全角箭头更宽，会影响同尺寸按钮的排布。句末 ASCII `.?!` 只在完整单行末尾转中文标点，且不做机械补句号（[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 7 节）。

**【事实】** 上色统一用 `<c val="RRGGBB">…</c>` 或 `TextWithColor(text, Color)`（[85237](scripts/BOTC.galaxy#L85237)、[23201](scripts/BOTC.galaxy#L23201)）；阵营色由 `BOTC_RoleTeamColor` 集中提供（[6281-6295](scripts/BOTC.galaxy#L6281-L6295)），座位色由 `BOTC_SeatColor` 提供（[4986-5011](scripts/BOTC.galaxy#L4986-L5011)）。玩家输入在显示前统一删掉颜色标签（`BOTC_ChatNoColor`，[9526-9579](scripts/BOTC.galaxy#L9526-L9579)）。

**【推断】** 除上述两个色板函数外没有集中调色板，正文颜色是各面板手写的 RGB；新增配色前先搜同语义色是否已存在。

### 9.5 换行按可见宽度

**【事实】** 公聊/私聊/长公告统一走 `BOTC_WrapCut`（[9987-10032](scripts/BOTC.galaxy#L9987-L10032)），按"全角 2、半角 1、颜色标签 0"的可见宽度计算，优先在标点后断行、遵守行首禁则、不拆英文单词；首行容量 = 容器内容宽度（当前 80 个半角）− 名字/座位号等前缀宽度。禁止按字节或字符数切分（[docs/agents/ui-and-sessions.md](docs/agents/ui-and-sessions.md) 第 7 节、[regression.md#L123](docs/agents/regression.md#L123)）。

### 9.6 本地化边界

**【事实】** 仓库只导出一份本地化文件 [GameStrings.txt](assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt)，内容为加载屏标题与正文（L20-L21）；其余界面文案全部硬编码在 `BOTC.galaxy` 的中文字符串里。【推断】改加载屏文字改这份 txt，改游戏内文案改脚本，两条路径不能混（[docs/agents/workflow.md](docs/agents/workflow.md) 第 1.1 节）。

---

## 10. 重绘与回调性能处理

代码里能看出的六类手法，全部有明确注释说明"为什么"：

| 手法 | 位置 | 解决什么 |
| --- | --- | --- |
| 魔典重绘批处理 + 分帧队列 | [g_grimBatchDepth/Queued 904-906](scripts/BOTC.galaxy#L904-L906)、[38573-38628](scripts/BOTC.galaxy#L38573-L38628) | 一次死亡事件可能嵌套十几次重绘；批内只同步状态并登记，1/16 秒定时器每拍最多补画**一名**玩家 |
| 日志分帧流式读取 | [8133-8197](scripts/BOTC.galaxy#L8133-L8197) | 每拍总预算 320 项；只有一人看日志时全给他（约 2 秒铺满 10000 行），多人同时看按每人 80 分摊，13 拍轮转；魔典有待补画时本拍跳过日志 |
| 聊天上色只算一次 | [7823-7863](scripts/BOTC.galaxy#L7823-L7863) | 原先每条公聊要画 13 人 × 26 行 ≈ 6.6 万次关键词替换；现在写入时算一次存进 `g_chatText`，重画直接复用 |
| 高频反馈去重 | [8865-8875](scripts/BOTC.galaxy#L8865-L8875) | 连点/宏在一小段时间内重复同一条提示，只显示一次 |
| 批量操作标志 | `g_bulkLeave` [16918-16932](scripts/BOTC.galaxy#L16918-L16932)、`g_chatBatch` / `g_pmBatch` [940-941](scripts/BOTC.galaxy#L940-L941) | 批量踢人时不再每个人都重刷 13 份会话列表；批量公告只入缓冲不逐条重画 |
| 同拍去重 | [38581-38586](scripts/BOTC.galaxy#L38581-L38586) | 一次行动会让 13 个观察者各重画一次，食人族状态同步按 `g_tickSeq` 每拍只算一次 |

**【事实】** 节奏常量：主 tick 0.5 秒（`TimerStart(g_tTick, 0.5, ...)`，[115762](scripts/BOTC.galaxy#L115762)），日志/魔典补画 tick 0.0625 秒（[115765-115768](scripts/BOTC.galaxy#L115765-L115768)）。`g_reqSec`、`g_sayCool`、`g_grimShareCd` 等倒计时都以 1/16 秒拍为单位（[8937](scripts/BOTC.galaxy#L8937)、[17053](scripts/BOTC.galaxy#L17053)、[2971](scripts/BOTC.galaxy#L2971)）。

**【事实】** 其它已记录的性能约束：

- 高频逻辑不得在 `BOTC_Tick_Func()` 或每次魔典重绘中遍历全部能力来源（[architecture.md#L62](docs/agents/architecture.md#L62)）。
- 大段静态文案用 `string[]` + `<c>` 颜色标签，禁止初始化时批量 `StringToText` 填 `text[]`，避免耗尽 Galaxy 对象引用名额（[architecture.md#L63](docs/agents/architecture.md#L63)，实例 [g_tipLine 232](scripts/BOTC.galaxy#L232)）。
- 汉字字形预热：建一个透明对话框把所有角色名画一遍，放在黑布之前所以玩家看不见（[115592](scripts/BOTC.galaxy#L115592)、函数体见 `BOTC_BuildGlyphWarm`）。【推断】用于避免首次显示中文时卡顿。
- `BOTC_SayToggle` 250 毫秒限频，注释直指"事件队列被拖死→聊天卡住"（[17046-17053](scripts/BOTC.galaxy#L17046-L17053)）。

**【推断】** 这套工程对 UI 性能的基本判断是：单次绘制成本高、事件回调会被连点塞满。因此新面板应默认"能分帧就分帧、能去重就去重、能一次算完就不逐行算"。

---

## 11. 快速索引（本文引用的主要入口）

| 主题 | 入口 | 行号 |
| --- | --- | --- |
| 点击总入口 | `BOTC_Click_Func` / `BOTC_ClickDo` | [15843](scripts/BOTC.galaxy#L15843) / [12358](scripts/BOTC.galaxy#L12358) |
| 聊天总入口 | `BOTC_Chat_Func` / `BOTC_ChatDo` | [16898](scripts/BOTC.galaxy#L16898) / [16369](scripts/BOTC.galaxy#L16369) |
| 面板打开/收起 | `BOTC_PanelOpen` / `BOTC_PanelToggle` | [18646](scripts/BOTC.galaxy#L18646) / [18613](scripts/BOTC.galaxy#L18613) |
| 魔典 | `BOTC_BuildGrim` / `BOTC_GrimRelayout` / `BOTC_GrimRender` | [37611](scripts/BOTC.galaxy#L37611) / [35097](scripts/BOTC.galaxy#L35097) / [38630](scripts/BOTC.galaxy#L38630) |
| 技能 | `BOTC_BuildSkill` / `BOTC_SkillClickControl` / `BOTC_SkillPickSeat` | [17365](scripts/BOTC.galaxy#L17365) / [72457](scripts/BOTC.galaxy#L72457) / [72927](scripts/BOTC.galaxy#L72927) |
| 身份网格 | `BOTC_PickOpen` / `BOTC_PickChoose` / `BOTC_PickLayoutFor` | [39240](scripts/BOTC.galaxy#L39240) / [40691](scripts/BOTC.galaxy#L40691) / [38244](scripts/BOTC.galaxy#L38244) |
| 私聊发起/审批 | `BOTC_PmPickStart` / `BOTC_RequestChat` / `BOTC_JoinAskOwner` | [9380](scripts/BOTC.galaxy#L9380) / [10591](scripts/BOTC.galaxy#L10591) / [11931](scripts/BOTC.galaxy#L11931) |
| 强制收尾 | `BOTC_PhaseUiForceClose` / `BOTC_WakeActionPanelsClose` / `BOTC_HideAllUI` | [34781](scripts/BOTC.galaxy#L34781) / [71535](scripts/BOTC.galaxy#L71535) / [84802](scripts/BOTC.galaxy#L84802) |
| 系统文案 | `BOTC_SysNormalize` / `BOTC_SysPhraseCat` | [7303](scripts/BOTC.galaxy#L7303) / [7076](scripts/BOTC.galaxy#L7076) |
| 换行 | `BOTC_WrapCut` | [9987](scripts/BOTC.galaxy#L9987) |

---

## 12. 待确认清单（不替团队定规则）

以下问题代码里没有统一答案，或只有局部做法。**需要团队确认后再写入规范**，本文不预设结论。

1. **共享句柄 vs 每人一份句柄的取舍标准。** 现状两种并存（对比 [1147](scripts/BOTC.galaxy#L1147) 与 [1130](scripts/BOTC.galaxy#L1130)、[2010](scripts/BOTC.galaxy#L2010)），只有"是否需要独立拖动"这类局部注释。是否存在统一判定条件？
2. **面板互斥矩阵是否需要集中表。** 目前互斥关系散落在 `BOTC_PanelOpen` 的 if 分支和注释（[18643-18680](scripts/BOTC.galaxy#L18643-L18680)），新增面板时容易漏。是否要维护一张显式矩阵？
3. **UI 打开状态在换座/退出时的归属。** `[PLAYER]` 数组"不随换座位对调"，但 `g_grimOn[p]`、`g_logOpen[p]`、拖动偏移等是跟物理玩家还是跟座位？换说书人后旧说书人的面板状态应清空还是保留？
4. **控件命名是否要收敛。** 现有 `g_grimSeat`、`g_reqYes`、`g_sayBtnP` 等不符合后缀表（见 2.3）。新代码是否强制后缀？
5. **按钮尺寸/字号是否要 token 化。** 同类按钮 84×22 / 160×30 / 200×40 混用（3.4）。是否有设计基准（例如最小点击高度）？
6. **ASCII `<` `>` 当翻页按钮是否长期保留。** 目前页码按钮用半角尖括号（[17276-17277](scripts/BOTC.galaxy#L17276-L17277)），与全角中文标点规范并存，是否有可读性/一致性要求？
7. **文案分类是否应从"首词猜"改为显式传类别。** `BOTC_SysPhraseCat` 的匹配表（[7076-7128](scripts/BOTC.galaxy#L7076-L7128)）对新文案很脆弱：换个开头词就换类别。是否要求新代码一律调用 `BOTC_SysNormalizeCat` 显式指定？
8. **拖动命中的分辨率列表是否要扩展。** 目前写死 16:9 / 16:10 / 4:3 / 1920×1080 四种（[9161-9205](scripts/BOTC.galaxy#L9161-L9205)），21:9 或 2K/4K 下拖动是否可用？未实机验证。
9. **Tab 键依赖链的兼容性。** Tab 绑定在 `c_hotkeySubgroupNext`（"选择英雄 1"槽）并另配地图触发器 `qiehuan`（[115726-115738](scripts/BOTC.galaxy#L115726-L115738)）。若未来改动热键表或技能栏，是否需要同步维护？未在实机确认两条路径是否都生效。
10. **性能预算是否作为硬指标。** 日志 320/80、魔典每拍一人、250 毫秒切换冷却都是经验值（第 10 节），没有文档化的 SLO。新增面板是否必须给出预算？
11. **`base/BOTC.SC2Map` 内是否还有仓库外的 UI/Layout 成员。** Linux 环境无法 `inspect`（需 StormLib + Windows），本文只能按 `assets/game/` 现有文件判断。构建后应核对包内 UI 文件清单（[workflow.md#L59-L64](docs/agents/workflow.md#L59-L64)）。
12. **字体样式与中文字形覆盖。** `assets/game/Fonts/` 提供 BH-CJK / BH-Serif 字体与 NotoSansCJK 授权文件，但脚本只按样式名（`ModLeftSize16/20`、`ObjectiveDisplay`）引用，未看到样式与字体的显式绑定关系；新增字号前需确认字形是否齐全（未实机验证）。

---

## 13. 本次核对范围与未做事项

- 已读：`AGENTS.md`、`docs/agents/*.md`、`tools/README.md`、两份 `.SC2Layout`、`tools/galaxy_check.py` 相关规则段、`assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt`。
- 已读代码：主脚本中界面创建、点击/聊天分发、魔典/技能/身份网格、私聊审批、系统文案、分帧渲染相关函数体（均按函数边界定向读取，未整份通读 11.9 万行）。
- 未执行：`build`、`inspect`、`test`、任何实机或构建产物核对（Linux 环境限制）。
- 未验证：视觉效果、多人同时操作下的真实并发、不同分辨率/宽高比下的实际排版、字体字形覆盖。
