# 项目定位、脚本格式与核心架构

返回 [AGENTS.md](../../AGENTS.md)。游戏流程细节见 [game-flow.md](game-flow.md)，座位/UI/私聊细节见 [ui-and-sessions.md](ui-and-sessions.md)，角色索引见 [role-index.md](role-index.md)，函数入口见 [function-navigation.md](function-navigation.md)。

## 1. 项目定位与优先级

- 项目是《星际争霸 II》地图“血染钟楼 / Blood on the Clocktower”的真人说书辅助地图，由一名说书人在同一房间内组织游戏。
- 物理玩家槽位用于 SC2 会话；玩家 1 通常是说书人，玩家 2..13 是参与者。换座位后说书人可位于任意物理座位。
- 当前所有玩家均为真人，AI 说书模式已废弃：不要再恢复 AI 说书入口、电脑玩家 9/10 或 AI 自动选人/夜晚决策。
- 地图逻辑使用 Galaxy 脚本和 XML UI，构建器直接修改 MPQ 地图包。
- 第一验收标准是：满员房间、完整一局、无 ScriptError、关键操作与 UI 可用。
- 所有文案、角色名、按钮和日志优先使用简体中文。
- 当前代码按开源协作方式维护，不能把本机路径、账号或私有依赖写入公开脚本。

## 2. 当前脚本状态

- 主脚本：`scripts/BOTC.galaxy`。
- 本次整理时为 **119,055 行、7,592,144 字节**，约 11.9 万行、7.6 MB（2026-12-15 统计）。这是会变化的快照；需要精确数字时重新统计，不要再沿用“约 2 MB”或把快照当成长期常量。
- 基础地图：`base/BOTC.SC2Map`；正式构建采用分离脚本模式，详见 [workflow.md](workflow.md)。
- 角色索引当前已显式定义 `0..178`；178 为革命者。不同角色表的容量和扫描上限并不统一，详见 [role-index.md](role-index.md)。
- 板号规则 `1–50 / 51–100 / 101–150`：1–50 为官方剧本，51–100 为半原创角色 DLC，101–150 为完全原创角色 DLC（101 = 「西西里街」），其余板号无效；18 为「毕业考试」；最大板号 150，判合法用 `BOTC_BoardValid()`，详见 [game-flow.md](game-flow.md)。
- 当前地图包成员、依赖和 UI 资源的实际情况以 `tools/botc.cmd inspect` 输出为准，不沿用旧的成员数量。
- `BOTC_DevPlayer` 只用于本地开发，不应影响正式座位和真人权限判断。

## 3. 文件格式（必须保持）

`scripts/BOTC.galaxy` 必须维持以下格式，否则编辑器或编译器可能报错：

1. 编码：UTF-8 **带 BOM**。
2. 换行：**CRLF**（`\r\n`）。
3. 缩进：4 个空格。
4. 花括号：K&R 风格，例如：

```galaxy
void Example() {
    if (x) {
        Foo();
    } else {
        Bar();
    }
}
```

5. 局部变量必须声明在函数体最前面；Galaxy 不支持在执行语句之后首次声明局部变量。
6. 字符串中的中文不能被破坏；修改后检查乱码和意外替换。
7. 不得整文件转换换行、编码或格式化。
8. 源文件中的自定义区段标记必须保留，构建器依赖：

```galaxy
// Custom Script: BOTC_Init()
// Custom Script Initialization
```

9. 默认分离构建时，包内 `MapScript.galaxy` 必须为 UTF-8 无 BOM、CRLF；`BOTC_CustomLogic.galaxy` 由源脚本去除 BOM、统一换行为 CRLF 后以 UTF-8 无 BOM 写入。

Galaxy 语法与运行时还必须遵守：

- 数组维度写在类型后，例如 `int[14] g_vote;`；全局变量集中在文件开头，后定义函数必须先声明。
- `if`、`&&`、`||` 的条件必须为 `bool`；不支持三元表达式 `条件 ? A : B`。
- `string` 与 `text` 不能隐式混算；界面文字通常需要 `StringToText(...)`，`PlayerName()` 返回 `text`。
- 字符串分隔符使用直引号，中文内容内使用「」【】。
- 高频逻辑不得在 `BOTC_Tick_Func()` 或每次魔典重绘中遍历全部能力来源。
- 大段静态文本表（角色详情 `g_tipLine`、名词 `g_wikiLine`、传奇 `g_artLine` 等）使用 `string[]` 常量数组，颜色直接写 `<c val="RRGGBB">…</c>`；禁止初始化时用 `StringToText("...")` 批量填充 `text[]`，以免耗尽 Galaxy 对象引用名额。只有传 `text` 参数时才在使用处转换一次，新增角色文案同样遵守。

## 4. 座位与玩家真值

核心原则：**座位号、真实玩家槽位、UI 索引是三个不同概念，禁止混用。**

- 物理座位：SC2 玩家号，用于名字、`PlayerGroupSingle`、踢人、Bank、投票和会话。
- 游戏格：魔典上的 `1..13`；格子 1 是说书人格，格子 `2..13` 显示玩家 `[1]..[12]`。
- `g_who[格]` 表示该格当前由哪个物理玩家操作；`g_lab[格]` 是显示编号，换位时不动。
- `g_seatOn` 记录物理槽位有没有真人，不得随座位交换。
- UI 列表索引可能从 `0` 开始，也可能是控件编号或 `(观察者 * 14) + 格`，必须显式转换。
- 身份与 token 按观察者分别保存；游戏判定只读当前说书人的真值行 `(g_teller * 14)`。
- 换位后必须同步 `g_who`、观察者角色/token 行、角色目标、持续效果、夜晚行动、提示 token、私聊、投票/提名和 UI 绑定，并统一调用 `BOTC_AfterSeatChange()`。
- 【局内换座位】（2026-12-25 恢复）是一次原子操作：`BOTC_SeatSwap(x, y)` 只接受两名玩家格（`2..13`），
  ① 列对调 `g_mark` / `g_tokOn`（身份、token 跟着人走，旧格不残留）；② 行对调两人"知道什么"；
  ③ 逐格状态（死亡 / 离场 / 夜间标记）对调，`BOTC_SwapPerSeatRuntime()` 补齐全部 `[SEAT]` 数组；
  ④ `g_who` 对调；⑤ 用 `BOTC_SeatSwapTextRebind()` 把已存日志 / 公聊 / 私聊里的 `玩家N` 占位名互换；
  ⑥ `BOTC_AfterSeatChange()` 重绑身份可见性（非说书人只看得到自己那一格）并重刷全部面板。
  不跟着换的：`g_lab`（编号属于格子）、`g_seatOn` / `g_seatColor` / 槽位列表（属于物理槽位）、
  玩家名 / 皮肤 / 称号 / 积分 / Bank / 会话（属于物理玩家）、UI 控件句柄（属于界面）。
  派生缓存 `g_pairRole` / `g_pairSubImp` 直接作废重算，`g_grimSnapMark` 快照按列对调。
- 技能目标应通过当前逻辑格与物理玩家转换定位，不得缓存旧的真实玩家槽位；`BOTC_NameStr()` 接收逻辑格，`BOTC_SayToken()` 接收物理座位。

完整座位/换位、点击区域、退出和 UI 规则见 [ui-and-sessions.md](ui-and-sessions.md)。

## 5. 身份与能力层

- 身份由 `g_role[]`、`g_roleTeam[]`、`g_roleAlign[]`、`g_isTownsfolk[]` 等表共同表达；角色名称、阵营和显示信息以初始化表与角色规格为准。
- 角色能力分被动、首次夜晚、其他夜晚、白天公开能力、处决/死亡触发和特殊胜利条件，不应全部塞进一个按钮回调。
- 角色转变、身份复制和外来者/爪牙/恶魔变化必须走统一状态清理与刷新，避免旧角色 token、夜晚标记和目标残留。
- `g_philoRole`、`g_butlerMaster`、`g_barberFrom` 等是跨角色的关键真值，不能在其他角色重置时误清空。
- 角色是否在板子中，应以 `g_boardRole[]`、当前板子角色集合和 `BOTC_RoleOnBoard()` 等实际查询为准，不能凭角色名称或固定索引猜测。
- 新角色必须同步角色表、角色规格、夜序、目标表、图标、文本、板子/自定义池和重置逻辑。

身份能力、角色转变和特殊胜利的详细规则见 [game-flow.md](game-flow.md)；角色接入清单见 [roles.md](roles.md)。

## 6. 角色索引

角色编号是存档、板子、夜序、图标、技能和日志的共同键。当前索引已到 178，但历史上“上限 173 / 数组 174”的结论已不能整体套用：

- 角色索引数组统一按 `0..1000` 扩容（长度 1001）：`g_roleName`、`g_roleTeam`、`g_roleAlign`、`g_roleTag`、`g_roleAct`、`g_roleTargets`、`g_roleInfoClass`、`g_roleDeathTok`、`g_legacyOn`、`g_csel`、`g_cRole*`、`g_rsPick`、`g_bfA` / `g_bfB`、`g_scrUsed`、`g_noAllFirst` / `g_noAllOther` 都是 1001；`g_cAdjTeam` / `g_cAdjDelta` 是 1001×6 = 6006，`g_cForce` 是 1001×8 = 8008。单个数组必须 < 65536。
- 角色 ID 区间：内置（官方 + 华灯初上 + 山雨欲来，含旅行者 / 传奇 / 奇遇）`0..300`，玩家自定义角色 `301..500`，原创 DLC `501..1000`；0 基语义不变（0=洗衣妇…178=革命者）。
- 已停用的旧夜序表（`g_nightOrderFirst` / `g_nightOrder`）和 `g_roleKey` 仍是 176，只能覆盖 0..175；现役夜序表与角色表已扩到 1001。
- 普通初始化、板子或卡池循环中仍可见 `i <= 172` / `i < 173`，目标/行动等扫描中也可见 `i < 179`；这些边界用途不同，不能统一替换成同一个数。
- Rs 普通角色由 `BOTC_RsStandardRole()` 统一判定为 `0..172 + 174`；173 和 175 以上不因此进入普通 Rs，`301..500` 自定义角色仍由 `BOTC_RoleIsCustom()` 单独放行。
- 剧本角色池由 `BOTC_RoleAllowedOnBoard(b, r)` 统一校验：官方剧本 1–50 只用 `0..300`；自定义剧本 7 可用 `0..500`；DLC 51–150 只用 `0..300` + `501..1000`，不能用 `301..500`。开局前 `BOTC_BoardPoolAudit()` 越界即报错并拒绝开局。
- 全员追忆仍使用 `0..172` 初始化并跳过 `i >= 151`，所以 174 不进入追忆；不要把 Rs 的范围推广到其他系统。
- 173 以上包含奇遇、实验/特殊身份和传奇角色，是否应进入某个池子或循环，必须按该系统的业务规则判断。

新增索引必须以 `g_roleName` 等实际表长、对应扫描上限和角色规格为准，同步全部相关表、循环、板子、资源、存档/重置与回归测试。完整索引见 [role-index.md](role-index.md)。

## 7. 板子系统

- 板子数据按 `256` 个角色槽位一块存放；`g_boardRole[38656]` 对应 151 个板号（`0..150`），**直接按板号索引**。三个区间连续，所以不需要槽位映射；`g_boardRole` 的 151 × 256 = 38656 必须 < 65536（Galaxy 单数组上限，见 [regression.md](regression.md)）。扩到 256 个板号就会越界，届时必须拆表。
- 当前源码已有板子 `1–18` 与 `101`：1–6 为官方剧本，7 为自定义，8–12 为后续剧本，13 为全员追忆，14–17 为新增剧本，18 为「毕业考试」（民间剧本，25 个内置角色），101 为完全原创角色 DLC（`g_boardRoleN[101] = 0`，角色清单待接入）；旧 200 由 `BOTC_BoardRemapLegacy()` 映射到 101，旧 18 不再映射。
- 每个板子的角色数量、角色顺序、特殊配置和选板 UI 必须一起维护。
- 最大板号 150（`BOTC_BoardMax()`），板号不连续（7 为自定义、13 为全员追忆、18 为毕业考试）；判合法必须用 `BOTC_BoardValid()`，判断 DLC 用 `BOTC_BoardIsDlc()`，不要用单一上限做上下界。修改板子数量、投票循环、分页或容量时，必须核对 `BOTC_BoardMax()` / `BOTC_BoardValid()`、`BOTC_BoardName()`、实际初始化、选板映射和 `g_boardVote` 等固定数组；`g_boardVote[15]` 是投票者 / 座位索引，不随最大板号扩容。
- 新增板号前必须扩容 `g_boardRole`（当前 `g_boardRole[38656]` = 151 板 × 256）及相关容量（`g_boardRoleN[151]`、`g_boardLegacy[1208]`、`g_boardLegacyN[151]`）、`BOTC_BoardMax()` 与区间函数，并同步检查器；单个数组声明必须 < 65536。

详细板子规则和全员追忆过滤见 [game-flow.md](game-flow.md)。

## 8. 昼夜、死亡与胜利

- 游戏阶段、昼夜、提名和处决状态由 `g_gamePhase`、`g_dayCount`、`g_nightCount`、`g_nightStep` 等全局状态驱动。
- 夜晚按夜序逐步唤醒；每个步骤必须能处理“无需唤醒 / 已死亡 / 能力已使用 / 角色已转变 / 玩家退出”等跳过条件。
- 死亡不等于简单把 HP 置零：还要处理死亡标记、技能禁用、提名/投票资格、token、私聊和胜利判定。
- 统一死亡入口负责死亡状态、讣告、死亡标记和相关触发；角色专属死亡效果不得绕过公共清理。
- 胜利判定要考虑恶魔数量、特殊角色（如圣徒、猩红女郎、恶魔替换、召唤师）以及“无恶魔时不得提前判好人胜利”等例外。

详细规则见 [game-flow.md](game-flow.md)，回归项见 [regression.md](regression.md)。

## 9. Bank 与战绩

- Bank 存档按玩家槽位和 key 保存；读取时必须区分本地文件、异步回调和内存快照。
- `BOTC_MyBank()` 等入口只处理当前玩家的数据；不得假设所有玩家共享同一 Bank。
- 战绩快照必须在关键结算/退出时机生成，保存失败不能阻塞游戏主流程。
- 新局和退出必须清理内存中的战绩与异步保存状态，避免把上一局数据写入下一局。
- 【本地完整性 · P0】（2026-12-17）：`BOTCSave2` 内新增 `acct` 段记录版本 / 序号 / 弱校验和 / 校验状态 / 备份摘要；
  写盘点统一「先 `BOTC_AcctSeal()`、再 `BankSave()`」，进图快照时由 `BOTC_AcctCheck()` 校验一次。
  不一致只降 `acct/vfy` 并写 `acct/a0..a7` 审计，不删档、不扣积分、不回收商品、不阻断开局；老档按收养处理。
  地图脚本随图公开、存档在本机明文可改，**地图不是信任边界**，这一层只提高门槛与留痕；
  权威账本必须在地图外（服务端 / 伴生程序），见 [game-flow.md](game-flow.md) 第 4.1 节。
- 【场次 match · P2 本地部分】（2026-12-17）：`match` 章节记最近 8 场与场次计数，封盘时用
  `BOTC_MatchSeen()` 按 match id 查重（重复不加场、不发积分）；判定类读点（发牌权重、说书人继任、
  麻脸巫婆 / 提线木偶 / 失忆者门槛、萌新提醒）统一走 `BOTC_TrustStat()` / `BOTC_TrustStatOf()`，
  不可信档（`ver` / `vfy` / `leg` / `sig` 任一不成立）改用 `acct/bt` 备份或钳到 0。
  它能保证「不可信 / 异常快照不生效」，但挡不住会改签名的人，见 [game-flow.md](game-flow.md) 第 4.2 节。

详细规则见 [game-flow.md](game-flow.md)。

## 10. 函数导航

按功能查找 `BOTC_*` 入口时使用 [function-navigation.md](function-navigation.md)。导航只是起点；修改前仍需读取函数体、调用点和相关全局变量，确认符号当前存在。
