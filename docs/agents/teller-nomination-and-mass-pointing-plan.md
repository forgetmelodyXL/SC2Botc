# 说书人发起提名 / 全体玩家同时指认（方案稿 · 已落地）

返回 [AGENTS.md](../../AGENTS.md)。相关现状见 [architecture.md](architecture.md)、[game-flow.md](game-flow.md)、
[ui-and-sessions.md](ui-and-sessions.md)、[regression.md](regression.md)、[function-navigation.md](function-navigation.md)。

> **状态：已落地（2026-12-22，分支 `feat/teller-nomination-and-mass-pointing`）。**
> 基线：`origin/main` = `736b9de`（2026-12-22）。文内行号均以该提交为准，实现前须重新定位
> （主脚本约 12.8 万行，行号会漂移；以函数名为准）。
> 需求方在实现时给出的口径见 §9「落地状态」；本文其余部分保留当时的调研与选项，不再单独维护。

## 0. 结论摘要

| 项 | 结论 | 关键依据 |
| --- | --- | --- |
| 功能一（说书人发起提名） | **可做，改动集中在「提名者 = 无人」这一条新分支**：复用 `BOTC_NomPick` 之后的发言 / 投票 / 统计 / 待处决整套链路，不新建投票 UI | 现有 `g_phase` 状态机与 `BOTC_NomPick`（[L121676](../../scripts/BOTC.galaxy#L121676)）已覆盖 phase 4/5/结算 |
| 功能一最大障碍 | 现有实现默认「提名者一定是一名在座玩家」（`g_nomFrom` 处处当座位号用）；`g_nomFrom = 0` 会在 4 处产生空名字 / 无人可发言 | §3.4 列出全部 52 处 `g_nomFrom` 引用中必须处理的 6 处 |
| 功能二（全体同时指认） | **推荐方案 b（玩家侧点选 + 系统统计）**，理由是已有「炸弹人 10 秒指向投票」这条完整先例可复用，且能自动出票与留痕 | `BOTC_BoomVoteStart/Pick/End`（[L52174](../../scripts/BOTC.galaxy#L52174) / [L52202](../../scripts/BOTC.galaxy#L52202) / [L52220](../../scripts/BOTC.galaxy#L52220)） |
| 功能二不该照抄的点 | 炸弹人投票结束后**没有恢复**被强制打开的魔典（`g_grimOn` 未复位），新功能必须记录并恢复原显隐 | `BOTC_BoomVoteEnd` 全程未清 `g_grimOn`（对比 [L52194](../../scripts/BOTC.galaxy#L52194)） |
| 两功能的共同前提 | 处决始终由说书人手动点【处决标记】落地，票数只是「待处决」标记，**不得为这两个功能新增自动处决** | `BOTC_ExecToggleAt`（[L44481](../../scripts/BOTC.galaxy#L44481)），`g_todoSeat` 仅用于座位下标记（[L121086](../../scripts/BOTC.galaxy#L121086)） |
| 需要用户决策 | 8 组共 14 个问题（计入上限、是否跳过陈述、能否撤销、指认结果公开口径、入口位置等） | §8 |

## 1. 目标与范围

### 1.1 需求拆解

| 编号 | 需求原文要点 | 拆成可独立验收的功能点 |
| --- | --- | --- |
| F1 | 说书人主动发起一次提名，点名被提名人，随后进入现有投票 / 处决流程 | F1-a 入口按钮与选人弹窗；F1-b 无提名者的提名落地（阶段推进）；F1-c 与既有提名记账 / 相克 / 上限的边界；F1-d 取消与撤销 |
| F2 | 全体玩家同时指认，做进说书人工具里 | F2-a 发起与时长；F2-b 玩家点选收集；F2-c 结束统计与公布口径；F2-d 记录与复位 |

### 1.2 本次纳入

- F1：一个新入口、一个新流程分支，复用现有 phase 4/5/结算与处决。
- F2：说书人工具面板一个新按钮、一组新状态、复用魔典座位点击与 10 秒投票计时。
- 文档：本方案 + 实机验收清单（实现阶段再写进 `CHANGELOG` 与专题文档）。

### 1.3 本次不纳入

- 不新增投票 UI、不改现有投票按钮位置、不改 `BOTC_NomUI` 的整体排版（只加必要的显隐分支）。
- 不改票数门槛算法（`need = (alive + 1) / 2`，[L120824](../../scripts/BOTC.galaxy#L120824)）、平票规则、幽灵票规则。
- 不做自动处决、不做 AI 说书 / 自动决策（项目已废弃）。
- 不改动 179 公主 / 180 亡魂 / 181 暴乱的角色实现（只在边界处禁用或跳过）。
- 不重构炸弹人投票；F2 与炸弹人共用基础设施但不合并状态变量（见 §4.4）。

## 2. 现有实现调研

### 2.1 提名—投票—处决的真实状态机

`g_phase` 定义在 [L463-L466](../../scripts/BOTC.galaxy#L463-L466)，注释写 0..6，但**代码里 `BOTC_PhaseSet(6)` 从未出现**，
只有 3 处读取 `g_phase == 6`（[L17569](../../scripts/BOTC.galaxy#L17569)、[L121013](../../scripts/BOTC.galaxy#L121013)、
[L121830](../../scripts/BOTC.galaxy#L121830)）。真实循环是 `1 → 2 → 3 → 4 → 5 → 1`：

| 阶段 | 含义 | 进入方式 | 离开方式 | 计时器 |
| --- | --- | --- | --- | --- |
| 0 | 自由活动（白天） | `BOTC_NomCloseEx` → `BOTC_PhaseSet(0)`（[L121478](../../scripts/BOTC.galaxy#L121478)） | 说书人点【进入提名环节】 | — |
| 1 | 提名环节已开、无人正在提名 | `BOTC_NomOpen` → `PhaseSet(1)`（[L121383](../../scripts/BOTC.galaxy#L121383)） | 玩家点【发起提名】 | `g_tNomFree` 30 秒自由提名倒数；`g_tNomSelf` 开局 10 秒禁自提名 |
| 2 | 等待某玩家点座位选目标 | `BOTC_NomWant`（[L121672](../../scripts/BOTC.galaxy#L121672)）或 `BOTC_ForceNomSubmit`（[L44261](../../scripts/BOTC.galaxy#L44261)） | 点座位 → `BOTC_NomPick`；10 秒未选自动退回 1（[L124144-L124156](../../scripts/BOTC.galaxy#L124144-L124156)） | `g_nomPickSec`（0.5 秒一拍，20 拍） |
| 3 | 提名者陈述 60 秒 | `BOTC_NomPick` 末尾（[L121784](../../scripts/BOTC.galaxy#L121784)） | 【结束发言】或 60 秒到（`g_tSpeech`） | `g_tSpeech`、`g_speechLock` |
| 4 | 被提名者反驳 60 秒 | `BOTC_SpeechAdvance`（[L121811](../../scripts/BOTC.galaxy#L121811)） | 同上 | 同上 |
| 5 | 投票 10 秒 | `BOTC_SpeechAdvance`（[L121803-L121820](../../scripts/BOTC.galaxy#L121803-L121820)） | 到点 `BOTC_VoteTimer_Func` 或说书人提前结束 | `g_tVote` |
| 结算 | `BOTC_VoteDone`：写 `g_nomVotes` / `g_todoSeat`，`BOTC_NomTally` 播报，回 phase 1 | [L121937](../../scripts/BOTC.galaxy#L121937) | — | — |

关键点：**phase 6「说书人判定」名存实亡**。`BOTC_VoteDone` 直接回 phase 1（[L122064](../../scripts/BOTC.galaxy#L122064)），
说书人随后自己点【处决标记】→ 点座位（`BOTC_ExecToggleAt`），一天只允许一次（`g_execUsedToday`，
[L1889](../../scripts/BOTC.galaxy#L1889)，写入点 [L44580](../../scripts/BOTC.galaxy#L44580) / [L44661](../../scripts/BOTC.galaxy#L44661)）。

### 2.2 关键状态变量

| 变量 | 行号 | 含义 / 影响 |
| --- | --- | --- |
| `g_phase` | [L466](../../scripts/BOTC.galaxy#L466) | 0..6，见 §2.1 |
| `g_nomFrom` / `g_nomTo` | [L467-L468](../../scripts/BOTC.galaxy#L467-L468) | 本次提名的**魔典逻辑座位**：提名者 / 被提名者。两者都是 1..13，1 = 说书人格 |
| `g_nomFromOf[14]` | [L470](../../scripts/BOTC.galaxy#L470) | 今天这个座位是谁提的名（0 = 没人），恐惧之灵 / 丧葬师 / 精神病患者读它 |
| `g_nomPickBy` | [L471](../../scripts/BOTC.galaxy#L471) | 正在选目标的座位（phase 2 的唯一合法点击者） |
| `g_nomUsed[14]` | [L474](../../scripts/BOTC.galaxy#L474) | 今天已经发起过提名（每座位每天一次） |
| `g_nomTargeted[14]` | [L475](../../scripts/BOTC.galaxy#L475) | 今天已经被提名过（每座位每天一次） |
| `g_nomPickSec[14]` / `g_nomPickCool[14]` | [L477-L479](../../scripts/BOTC.galaxy#L477-L479) | 选人 10 秒倒数 / 超时后 5 秒冷却 |
| `g_vote[14]` | [L483](../../scripts/BOTC.galaxy#L483) | 0 未投 / 1 赞成 / 2 弃权（本场提名共用；教派投票、暴乱×无神论者投票也复用它） |
| `g_nomVotes[14]` / `g_nomPass[14]` | [L484-L486](../../scripts/BOTC.galaxy#L484-L486) | 各座位历史得票 / 是否待处决（座位下方「N 票」与勾） |
| `g_todoSeat` / `g_todoVotes` / `g_todoNew` | [L491-L493](../../scripts/BOTC.galaxy#L491-L493) | 当前待处决座位；仅在「唯一最高且达标」时写入（[L122017-L122047](../../scripts/BOTC.galaxy#L122017-L122047)） |
| `g_deadVoteUsed[14]` | [L1748](../../scripts/BOTC.galaxy#L1748) | 死人票一局一次；**真的记进票数才算用掉**（[L120798-L120806](../../scripts/BOTC.galaxy#L120798-L120806)） |
| `g_voteWasDead[14]` | [L1751](../../scripts/BOTC.galaxy#L1751) | 投出这一票时是否已死，统计只吃这一口径 |
| `g_nomDayCount` / `g_nomFullSaid` | [L429-L430](../../scripts/BOTC.galaxy#L429-L430) | 今日已发起提名数 / 上限提醒是否已发 |
| `g_nomSelfLockSec` | [L428](../../scripts/BOTC.galaxy#L428) | 开局 10 秒禁自提名（独立计时，phase ≥ 2 时暂停，[L121195-L121203](../../scripts/BOTC.galaxy#L121195-L121203)） |
| `g_execUsedToday` | [L1889](../../scripts/BOTC.galaxy#L1889) | 今天是否已处决过 |
| `g_boomVoteOn` / `g_boomVote[14]` / `g_boomCount[14]` / `g_boomResult` / `g_boomTellerBtn` | [L1536-L1543](../../scripts/BOTC.galaxy#L1536-L1543) | 炸弹人「全体指向」的状态组，F2 的直接先例 |
| `g_fnA[13]` / `g_fnB[13]` | [L1466-L1467](../../scripts/BOTC.galaxy#L1466-L1467) | 【强制玩家发起提名】弹窗里两个列表的可选座位快照 |

### 2.3 规则矩阵（谁能做什么，代码口径）

| 问题 | 当前实现 | 代码位置 |
| --- | --- | --- |
| 谁可以发起提名 | 在座、未退出、未登记死亡、今天未发起过、未带「无法提名 101」、`g_nomPickCool` 为 0；报丧女妖有豁免；说书人自己不发起 | 显示条件 [L120989-L120998](../../scripts/BOTC.galaxy#L120989-L120998)，兜底校验 `BOTC_NomWant` [L121626-L121674](../../scripts/BOTC.galaxy#L121626-L121674) |
| 谁可以被提名 | 2..13 任意**在座**座位（**含已死亡玩家**），今天未被提名过；1（说书人）仅当板上有无神论者（83）或自定义剧本 | [L121699-L121720](../../scripts/BOTC.galaxy#L121699-L121720)、强制提名目标列表 [L44208-L44213](../../scripts/BOTC.galaxy#L44208-L44213) |
| 谁能投票 | 除说书人外全部在座玩家（含死者，死者一局只有一张，弃权不消耗） | 按钮显隐 [L121025-L121035](../../scripts/BOTC.galaxy#L121025-L121035)，死人票 [L121871-L121887](../../scripts/BOTC.galaxy#L121871-L121887) |
| 特殊投票修正 | 管家（主人先投才计）、报丧女妖（计 2 票）、天使追责（强制弃权）、狂热者（不能改弃权）、街头风琴手（票数保密）、教派投票（死人可投且不消耗） | `BOTC_ButlerVoteCounts` [L52533](../../scripts/BOTC.galaxy#L52533)、`BOTC_BansheeVoteWeight` [L48180](../../scripts/BOTC.galaxy#L48180)、`BOTC_AngelVoteBlocked` [L72994](../../scripts/BOTC.galaxy#L72994)、[L121861-L121921](../../scripts/BOTC.galaxy#L121861-L121921) |
| 达标门槛 | `need = (存活人数 + 1) / 2`，最低 1 | [L120823-L120827](../../scripts/BOTC.galaxy#L120823-L120827)、[L122004-L122008](../../scripts/BOTC.galaxy#L122004-L122008) |
| 每日提名上限 | `BOTC_NomDayMax()` = 存活人数 / 2，最少 4；剧本含自定义角色（301–500）时返回 9999（不限） | [L121290-L121300](../../scripts/BOTC.galaxy#L121290-L121300) |
| 重复提名同一人 | 被阻止（`g_nomTargeted`） | [L121717-L121720](../../scripts/BOTC.galaxy#L121717-L121720) |
| 处决 | 说书人手动：点【处决标记】→ 点座位；一天一次；票数不自动处决 | `BOTC_ExecMode` [L44156](../../scripts/BOTC.galaxy#L44156)、`BOTC_ExecToggleAt` [L44481](../../scripts/BOTC.galaxy#L44481) |

### 2.4 说书人工具面板结构（新增入口要动的地方）

三块面板，新增入口按用途三选一：

| 面板 | 构建函数 | 结构 | 现状占位 |
| --- | --- | --- | --- |
| 魔典顶部按钮行 | `BOTC_BuildGrim`（[L38980](../../scripts/BOTC.galaxy#L38980)） | y=9 一行：`g_fnBtn` 222..462（[L39004](../../scripts/BOTC.galaxy#L39004)）、`g_execBtn` 468..630、`g_deadBtn` 635..797、`g_grimStart` 803..1026，**已排满** | y=54 行：`g_wakeBtn` 18..198、`g_wakeManualBtn` 207..387、`g_declareBtn` 207..447（互斥），387..830 为空（说书人格 841 起） |
| 说书人工具面板 | `BOTC_BuildSpec`（[L36993](../../scripts/BOTC.galaxy#L36993)） | 1170×860；四列三行：y=126 四个发送入口、y=196 赋予能力 / 伪造魔典 / 锁定胜负、y=266 传奇 / 博学 / 测试 / 代理 | 第三行已排满，第四行（y≈336）可用 |
| 强制提名弹窗 | `BOTC_BuildGrim` 内联（[L39007-L39018](../../scripts/BOTC.galaxy#L39007-L39018)） | 700×380，两个列表 + 发起/取消/X | 改为三列表或复用一个列表都需要改布局 |

点击分发唯一入口 `BOTC_ClickDo`（[L12953](../../scripts/BOTC.galaxy#L12953)）：
控件句柄逐个 `if (c == g_xxx)` 比对，玩家号 `p` 与逻辑格 `BOTC_PosOf(p)` 必须分开用
（例：`g_fnBtn` [L13187](../../scripts/BOTC.galaxy#L13187)、`g_nomStart` [L13820](../../scripts/BOTC.galaxy#L13820)、
`g_voteYes/No` [L13862-L13869](../../scripts/BOTC.galaxy#L13862-L13869)）。
新增按钮 = 建控件 + 在 `BOTC_ClickDo` 加分发 + 在 `BOTC_NomUI`（[L120905](../../scripts/BOTC.galaxy#L120905)）里补显隐，三处缺一不可。

### 2.5 三个必须参考的先例

**① 强制玩家发起提名（说书人指定「谁提名谁」）** — [L44172-L44272](../../scripts/BOTC.galaxy#L44172-L44272)

- `BOTC_ForceNomOpen`：只在 `g_phase == 1` 可用；遍历 `BOTC_BuildSeatList()`，目标1 = 今天未发起提名的活人（或仍可提名的报丧女妖），
  目标2 = 今天未被提名过的任意在座座位（含死者）；列表下标 1 基，取出要 `-1`（[L44238-L44241](../../scripts/BOTC.galaxy#L44238-L44241)）。
- `BOTC_ForceNomSubmit`：清 `g_vote`/`g_voteWasDead` → `g_nomPickBy = a` → `PhaseSet(2)` → `BOTC_NomPick(a, b, true)`；
  失败则退回 phase 1。说明**强制提名不经过 `BOTC_NomWant`，但仍然要求有一个真实提名者 `a`**。
- 官方限制不变：`force=true` 只跳过每日上限（[L121690-L121698](../../scripts/BOTC.galaxy#L121690-L121698)），其余全部照常。

**② 暴乱日说书人代提名** — `BOTC_RiotNom(p, q, byTeller)`（[L122811](../../scripts/BOTC.galaxy#L122811)）

- `byTeller = true` 的语义是「说书人**替当前座位 p** 选目标」，**不是**「说书人自己是提名者」：
  调用点 `BOTC_RiotNom(g_riotWait, seat, true)`（[L122778](../../scripts/BOTC.galaxy#L122778)），`p` 仍是玩家座位。
- 三种播报分支在 [L122862-L122870](../../scripts/BOTC.galaxy#L122862-L122870)：`p == 1` 时播「说书人提名 X」，
  `byTeller` 时播「说书人代 X 提名 Y」，否则播「X 提名 Y」。
  **`p == 1` 那一支在现有流程里是死代码**（普通流程 `p` 恒 ≥ 2，暴乱链 `g_riotWait` 恒 ≥ 2）——F1 正好可以把它变成活路径。
- 结论：F1 的「说书人主动提名」在正常白天**没有任何现成实现**，只有这一处可借用的文案与语义。

**③ 炸弹人 10 秒指向投票（全体同时指认的现成实现）** — [L52174-L52281](../../scripts/BOTC.galaxy#L52174-L52281)

| 环节 | 实现 | 备注 |
| --- | --- | --- |
| 发起 | `BOTC_BoomVoteStart`：清 `g_boomVote`/`g_boomCount` → `g_boomVoteOn = true` → 开 `g_cdDlg` 倒计时 → 屏幕正中「选择一名玩家或说书人」→ 显示全员可见的【指向说书人】→ 对每个在座玩家打开魔典（`DialogSetVisible(g_grimDlg, ...)` + `g_grimOn`）→ `TimerStart(g_tVote, 10.0, false)` | [L52174](../../scripts/BOTC.galaxy#L52174) |
| 点选 | `BOTC_BoomVotePick(p, q)`：座位号经 `BOTC_PosOf` 转逻辑格；拒绝未在座；`q == 1` 允许指说书人；写 `g_boomVote[seat]`，私聊提示「已指向 X，可改选」 | [L52202](../../scripts/BOTC.galaxy#L52202) |
| 分发 | `BOTC_ClickDo` 里 `if (g_boomVoteOn)` 优先拦截座位点击与【指向说书人】 | [L13406-L13418](../../scripts/BOTC.galaxy#L13406-L13418) |
| 结算 | `BOTC_BoomVoteEnd`：累加 `g_boomCount` → `g_boomResult = true` → `BOTC_NomUI()` 在座位下显示「N 票」→ 说书人唯一最高票则直接按处决说书人结算，其余只私聊提示手工裁定 | [L52220](../../scripts/BOTC.galaxy#L52220) |
| 计时复用 | `BOTC_VoteTimer_Func` 第一支就是 `if (g_boomVoteOn) { BOTC_BoomVoteEnd(); return; }` | [L122968-L122975](../../scripts/BOTC.galaxy#L122968-L122975) |
| 倒计时显示 | `BOTC_CdRender` 有独立的 `g_boomVoteOn` 分支，按 `g_tVote` 真实剩余秒数画图 | [L120717-L120726](../../scripts/BOTC.galaxy#L120717-L120726) |

**魔典不会泄露身份**：`BOTC_GrimRender` 对第 `ob` 号玩家读的是 `g_mark[(ob * 14) + q]`，
非说书人那一行除自己的座位（个人笔记）外为空（[L40144-L40163](../../scripts/BOTC.galaxy#L40144-L40163)）。
所以「为全体打开魔典」本身不泄露角色，只暴露「现在在做一次集体动作」。

### 2.6 白天阶段时序

- 第 1–2 天：私聊 4 分钟 → 公聊 3 分钟 → 说书人开提名环节；第 3 天起：公聊 4 分钟 → 提名（脚本头注释 [L1062-L1063](../../scripts/BOTC.galaxy#L1062-L1063)）。
- 进提名环节：`BOTC_NomOpen` 强制关掉所有弹窗与声称（`BOTC_PhaseUiForceClose` / `BOTC_DeclareCancelAll`）、
  强制打开全体魔典并锁住关闭（[L120917](../../scripts/BOTC.galaxy#L120917)、[L121396](../../scripts/BOTC.galaxy#L121396)）、
  播 30 秒自由提名倒数（`BOTC_NomFreeSet`，[L121337](../../scripts/BOTC.galaxy#L121337)）。
- 自由提名倒数只在 `g_phase == 1` 时递减（[L121514-L121516](../../scripts/BOTC.galaxy#L121514-L121516)），到 0 只私聊提醒说书人（[L121518-L121542](../../scripts/BOTC.galaxy#L121518-L121542)）。
- 收环节：`BOTC_NomCloseEx(false)` 只收环节不入夜；暴乱链进行中禁止收环节（[L121460-L121464](../../scripts/BOTC.galaxy#L121460-L121464)）。

## 3. 功能一：说书人发起提名

### 3.1 交互流程

```
[说书人] 白天 · phase 1
   └─ 点【说书人发起提名】（魔典第二行空位 / 说书人工具面板，位置见 §8-Q7）
        └─ 弹窗：被提名人单选列表（过滤规则见 §3.3）
             ├─ 点【取消】/ X → 关闭，不改任何状态
             └─ 点【发起提名】
                  ├─ 公告：【提名】说书人 提名 X（公聊 + 字幕）
                  ├─ 记账：g_nomTargeted[X] = true；g_nomFromOf[X] = 0（无人）
                  ├─ 推进：phase 3（说书人陈述提名理由 60 秒；他点【强制下一阶段】或到点）
                  ├─ 推进：phase 4（被提名者反驳 60 秒；结束发言 / 60 秒到 / 说书人【强制下一阶段】）
                  ├─ phase 5：投票 10 秒（沿用现有投票按钮，除说书人外全员可投）
                  ├─ BOTC_VoteDone：写 g_nomVotes / g_todoSeat，BOTC_NomTally 播报，回 phase 1
                  └─ [说书人] 点【处决标记】→ 点 X → 现有处决链路（BOTC_ExecToggleAt）
```

### 3.2 状态机与数据结构

不新增阶段值，只新增一个「本次提名没有提名者」的标记与一个入口状态：

| 新增项 | 类型 | 语义 |
| --- | --- | --- |
| `g_nomByTeller` | `bool` | 本次提名由说书人发起（`g_nomFrom` 无意义，恒 0） |
| `g_nomFrom = 0` | 复用 | 0 = 无人提名（现有语义里 0 已表示「没有」：`BOTC_NomHeadStr` 判 `g_nomFrom > 0`，[L120666](../../scripts/BOTC.galaxy#L120666)） |
| `g_tsNomBtn` / `g_tsNomDlg` / `g_tsNomList` / `g_tsNomOk` / `g_tsNomCancel` / `g_tsNomX` / `g_tsNomSeat[13]` / `g_tsNomN` | int | 入口按钮与弹窗控件（命名待定，避免与 `g_fn*` 冲突） |

为什么用 `g_nomFrom = 0` 而不是 `g_nomFrom = 1`（说书人格）：`g_nomFrom = 1` 会激活一批把座位 1 当玩家的分支——
`BOTC_VirginCheck(1, q)` 会走进「处决提名者」的问询（[L60084](../../scripts/BOTC.galaxy#L60084) 起）、
`BOTC_NomHeadStr` 会播「说书人 提名 X」（文案正确但语义混淆）、
`BOTC_SeatGroup(g_nomFrom)` 会把【结束发言】发给说书人格；
而 `g_nomFrom = 0` 在 `BOTC_VirginCheck(0, q)`（首行 `nomFrom < 2` 直接返回 false）、
`BOTC_PrincessNomHook(0, q)`（[L44431](../../scripts/BOTC.galaxy#L44431)）、
`BOTC_WitchNomCheck(0)`（[L83778](../../scripts/BOTC.galaxy#L83778)）三处天然安全，代价只有 4 处显示/发言要补分支。
（用户在 §8-Q1 也可以选「复用 `g_nomFrom = 1`」，那样改动点更少但语义更脏。）

### 3.3 与现有规则的衔接

| 规则面 | 建议口径（待 §8 确认） | 现有实现依据 |
| --- | --- | --- |
| 谁可被提名 | 与玩家提名完全一致：2..13 在座、今天未被提名过、**允许已死亡玩家**；说书人默认不能提名自己（`q = 1` 仍只对无神论者 / 自定义剧本开放，而这一条本来就是「玩家提名说书人」的规则） | [L121699-L121720](../../scripts/BOTC.galaxy#L121699-L121720) |
| 谁能投票 | 不变：除说书人外所有在座玩家；死人一局一张、弃权不消耗；管家 / 报丧女妖 / 天使 / 狂热者 / 街头风琴手 / 教派规则全部照旧 | §2.3 |
| 处决 | 不变：票数只产生「待处决」标记，说书人自己点【处决标记】；一天一次 | [L44481](../../scripts/BOTC.galaxy#L44481) |
| 幽灵票 | 不变：`g_deadVoteUsed` 只在票真的计入时消耗，`BOTC_NomTally` 里统一处理 | [L120798-L120806](../../scripts/BOTC.galaxy#L120798-L120806) |
| 每日提名上限 | 建议**不计入** `g_nomDayCount`（该上限的公告文字就是「玩家自行发起」，[L121422](../../scripts/BOTC.galaxy#L121422)），改由独立的「每个白天说书人可发起 N 次」限制（N 默认 1，见 §8-Q2） | [L121290](../../scripts/BOTC.galaxy#L121290) |
| 提名者相关相克 | 因无提名者，一律不触发：贞洁者、女巫诅咒、公主记账、城镇公告员 token、魔像一次限制、报丧女妖二次提名、恐惧之灵、精神病患者（`psyOpp` 保持 -1 即「说书人替提名方猜拳」，[L44668-L44671](../../scripts/BOTC.galaxy#L44668-L44671)） | 各钩子入口见 §3.4 |
| 被提名者相关相克 | 全部照旧：反驳发言、处决时的弄臣 / 圣徒 / 旅店老板 / 镇长等，都走 `BOTC_ExecToggleAt` 与死亡链 | [L44688](../../scripts/BOTC.galaxy#L44688) |
| 重复发起 | 同一座位当天只能被提名一次（`g_nomTargeted`）；说书人重复对同一人发起要给出提示 | [L121717](../../scripts/BOTC.galaxy#L121717) |
| 取消 | 弹窗阶段取消 = 无副作用；已公告后取消见 §8-Q3（推荐：仅允许在 phase 4 撤销，回滚 `g_nomTargeted` 与次数计数；进入 phase 5 后只能靠说书人结束投票） | 现无「撤销提名」实现，`BOTC_NomCloseEx` 只清 `g_nomFrom/g_nomTo/g_nomPickBy`（[L121469-L121471](../../scripts/BOTC.galaxy#L121469-L121471)） |
| 暴乱日 | `g_riotDay` 为真时**禁用**该入口：提名链的语义是「玩家提名即死 + 3 秒内再提名」，说书人插入一次普通提名会打断链 | [L121460-L121464](../../scripts/BOTC.galaxy#L121460-L121464)、[L122815-L122846](../../scripts/BOTC.galaxy#L122815-L122846) |
| 教派投票 / 猜拳进行中 | 沿用开环节的互斥检查（`g_cultOn`、`g_rpsOn` 时不允许进入） | [L15047-L15053](../../scripts/BOTC.galaxy#L15047-L15053) |

### 3.4 函数级改动点清单

全部 `g_nomFrom` 引用共 52 处（`grep -n g_nomFrom`），其中**必须处理**的只有下表 8 项；其余（`g_nomFrom` 与 `g_nomTo` 同置 0 的地方、
重置处）天然安全。

| # | 位置 | 函数 / 变量 | 改动 | 风险 |
| --- | --- | --- | --- | --- |
| 1 | [L467](../../scripts/BOTC.galaxy#L467) 附近 | 全局 | 新增 `g_nomByTeller`、入口控件与 7 个弹窗控件 | 低 |
| 2 | [L39004](../../scripts/BOTC.galaxy#L39004) 之后 / [L37025](../../scripts/BOTC.galaxy#L37025) 之后 | `BOTC_BuildGrim` / `BOTC_BuildSpec` | 建按钮 +（如用弹窗）建列表、发起 / 取消 / X；位置见 §8-Q7 | 低（魔典顶部第一行已满，只能进第二行或工具面板） |
| 3 | [L13187](../../scripts/BOTC.galaxy#L13187) 附近 | `BOTC_ClickDo` | 新增按钮与弹窗控件分发，全部 `if (p == g_teller)` 守卫 | 中：分发顺序必须在通用座位点击之前 |
| 4 | 新增（建议放 [L44272](../../scripts/BOTC.galaxy#L44272) 之后） | `BOTC_TellerNomOpen/Close/Submit` | 打开列表（过滤条件同 §3.3）、提交校验、清上一轮 `g_vote`/`g_voteWasDead` | 中：列表下标 1 基，照抄 `BOTC_ForceNomSubmit` 的 `-1` 处理 |
| 5 | 新增（建议放 [L121785](../../scripts/BOTC.galaxy#L121785) 之后） | `BOTC_TellerNomPick(<参数>)` | 落地无提名者的提名：`g_nomByTeller = true`；`g_nomFrom = 0`；`g_nomTo = q`；`g_nomFromOf[q] = 0`；`g_nomTargeted[q] = true`；公告；`g_speechLock = 10`；`PhaseSet(3)`（60 秒陈述，与玩家版同一条链路）；可选 `PhaseSet(5)`（见 §8-Q4） | 高：这一段与 `BOTC_NomPick`（[L121676-L121785](../../scripts/BOTC.galaxy#L121676-L121785)）重复度高，必须逐条比对，别漏 `g_vizierSeat`（[L121724](../../scripts/BOTC.galaxy#L121724)）等 |
| 6 | [L120665](../../scripts/BOTC.galaxy#L120665) / [L120672](../../scripts/BOTC.galaxy#L120672) | `BOTC_NomHeadStr` / `BOTC_NomHintStr` | 加 `g_nomByTeller` 分支：「说书人 提名 X」/「X 反驳（最多 60 秒）」；phase 3 且 `g_nomFrom == 0` 时不出现空名字 | 中：提示行每 0.5 秒重写，`g_cdHintLast` 缓存要跟着走（[L120710-L120714](../../scripts/BOTC.galaxy#L120710-L120714)） |
| 7 | [L121002](../../scripts/BOTC.galaxy#L121002) / [L17558](../../scripts/BOTC.galaxy#L17558) | `BOTC_NomUI` / 聊天与发言限制 | phase 3 若保留：`g_nomFrom == 0` 时【结束发言】只给说书人，聊天限制不因 `BOTC_PosOf(p) != g_nomFrom` 把所有人禁言 | 高：漏改会造成「全员被禁言 60 秒」 |
| 8 | [L120829](../../scripts/BOTC.galaxy#L120829) / [L120882](../../scripts/BOTC.galaxy#L120882) / [L122088](../../scripts/BOTC.galaxy#L122088) | `BOTC_NomTally` / `BOTC_NomReset` | 统计与摘要文案改为「说书人 提名 X」；重置清 `g_nomByTeller`（`BOTC_NomOpen` [L121372-L121374](../../scripts/BOTC.galaxy#L121372-L121374) 与 `BOTC_NomCloseEx` [L121469-L121471](../../scripts/BOTC.galaxy#L121469-L121471) 同样要清） | 中：三处重置少一处会串到下一轮 |
| 9 | [L121749](../../scripts/BOTC.galaxy#L121749) | 城镇公告员 token（52） | `BOTC_RoleTeam(BOTC_SeatTrueRole(p))` 前加 `p >= 2` 守卫，避免 `p = 0` 查表 | 中：`BOTC_SeatTrueRole(0)` 的返回未验证 |

### 3.5 边界与冲突

- **与【强制玩家发起提名】并存**：两者都占魔典按钮区、都只在 phase 1 可用。要么各占一格（需要挪现有按钮），
  要么合并成一个弹窗的两个模式（改动更大但不用挤位置）。见 §8-Q7。
- **与自由提名倒数**：说书人提名期间 `g_phase >= 2`，`g_tNomFree` 自动暂停、结束后按 `BOTC_VoteDone`
  的规则重设（[L122065-L122080](../../scripts/BOTC.galaxy#L122065-L122080)），无需额外处理。
- **与「今日提名次数用完」提醒**：若 F1 不计入 `g_nomDayCount`，则上限用尽后说书人仍能发起（与现有
  「说书人仍可强制提名」的提示一致：`BOTC_NomOpen` 的私聊文案 [L121428](../../scripts/BOTC.galaxy#L121428)）。
  但该文案目前只提到【强制玩家发起提名】，需同步改成同时提到新入口。
- **与自定义剧本**：含 301..500 角色的剧本上限为 9999（[L121292-L121294](../../scripts/BOTC.galaxy#L121292-L121294)），
  这条分支对 F1 无影响。
- **与夜晚**：入口只在 `g_phase == 1`，`g_isNight` 时按钮不显示（照抄 `g_nomBtnDlg` 的判据 [L120976](../../scripts/BOTC.galaxy#L120976)）。

## 4. 功能二：全体玩家同时指认

### 4.1 两种取向

| | 方案 a：仅说书人侧 | 方案 b：玩家侧系统收集 |
| --- | --- | --- |
| 玩法 | 说书人点【全体指认】→ 选时长 → 开始（正中大字 + 公聊公告 + 倒计时）→ 结束公告；玩家在游戏内**物理指认**（不用点界面） | 说书人点【全体指认】→ 选时长 → 开始：向所有在座玩家打开魔典并提示「点一个座位」→ 每人点选、可改选 → 倒计时结束统计票数 |
| 结果记录 | 说书人肉眼判定；若要留痕，说书人手动点座位逐票 +1（a2 变体），或只记「最高票目标」这一条 | 系统自动累加，座位下方显示「N 票」（复用提名票数区），可写进投票日志 |
| 主要成本 | 一个入口 + 一个时长选择 + 倒计时/公告 + 复位（**不碰玩家 UI**） | 一个入口 + 时长选择 + 一组新状态 + 3 个函数 + 点击分发 + `NomUI`/`CdRender` 两个渲染分支 + 魔典显隐记忆与恢复 |
| 信息泄露 | 极低。只有公聊公告暴露「发生了一次指认」；谁说谁、指向谁全靠语音/画面，系统不留痕也**不给任何玩家额外信息** | 中。① 强制打开全体魔典会打断玩家当前界面（他们可能正在看笔记/私聊）；② 若公开票数，等于把「谁被指认最多」公告全场，可能改变后续发言与伪装；③ 私聊「已指向 X」只发给本人，不泄露。魔典本身不泄露身份（§2.5③） |
| 可玩性 | 流程自然（现实桌面就是这么做的），但完全依赖语音与说书人判断；**统计易错、不可复现、并列/弃权无法自动处理** | 一次点选、可改选、自动过关卡（空位/退出过滤），结果可复现、可回看日志；但玩家多一步操作，且被强制开面板 |
| 实现风险 | 低 | 中：与炸弹人投票共用 `g_tVote`/`CdRender`/`NomUI` 三个共享设施，插入分支时要保证互斥 |
| 复用度 | 低（几乎全新） | 高（`BoomVote` 是已验证的同构实现） |

### 4.2 推荐

**推荐方案 b**，并把两个争议点做成参数而不是写死：

1. **公布口径**（§8-Q9）：`仅说书人` / `公开票数` / `公开最高票目标名单`。默认跟随场景需要，建议默认「仅说书人」。
2. **是否强制打开魔典**（§8-Q10）：方案 b 需要玩家能点座位；替代做法是只给玩家一个精简面板
   （「指向说书人」那样的一排按钮），但那等于重做一套玩家选人 UI，成本高于复用魔典。
   建议默认「打开魔典 + 结束后恢复原显隐」，并记录每个玩家打开前的状态。

理由：可复现、可留痕、能自动处理并列与空位，且炸弹人投票已经把「全体同时点选 + 倒计时 + 座位下方票数」
这条路走通了一次；方案 a 的统计错误在真人局里无法事后纠正（说书人一旦看错，整局结论错）。
方案 a 保留为降级手段：若 Q10 选择「不得打开魔典」，则退回 a1（只计时 + 公布，不统计）。

### 4.3 推荐方案的数据结构与改动点

| # | 位置 | 内容 | 说明 |
| --- | --- | --- | --- |
| 1 | [L1536](../../scripts/BOTC.galaxy#L1536) 区块之后 | 新增状态：`g_pointOn`、`g_pointSec`、`g_pointVote[14]`、`g_pointCount[14]`、`g_pointResult`、`g_pointPublish`、`g_pointGrim[14]`（打开前是否已在看魔典）、`g_pointDlg` / `g_pointDurBtn[3]` / `g_pointStart` / `g_pointEnd` | **不复用** `g_boom*`：炸弹人有 `g_boomPending` / `g_boomBlastOn` 等一整套爆炸流程状态，混用会把两套流程绑死 |
| 2 | [L37025](../../scripts/BOTC.galaxy#L37025) 之后 | `BOTC_BuildSpec` 第四行（y≈336）新增【全体指认】按钮 + 小面板（时长 5/10/15 秒、公布口径、开始/结束） | 说书人工具面板第三行已满，只能用第四行；面板高度 860，y≈336 不与其他控件冲突 |
| 3 | [L13406](../../scripts/BOTC.galaxy#L13406) 之前 | `BOTC_ClickDo` 新增：`if (g_pointOn)` 拦截 `g_grimSeat[q]` 与（可选）说书人格 `g_saySeatBtn` | 必须排在炸弹人分支**之后**、技能选人 / 声称之前；两者理论上互斥，仍要加互斥守卫 |
| 4 | 新增 | `BOTC_PointStart(<参数>)` / `BOTC_PointPick(<参数>)` / `BOTC_PointEnd(...)` / `BOTC_PointTick(...)` | 结构照抄 [L52174-L52281](../../scripts/BOTC.galaxy#L52174-L52281)，差异见 #5~#8 |
| 5 | [L52194](../../scripts/BOTC.galaxy#L52194) 同位置 | 打开魔典前先记 `g_pointGrim[i] = g_grimOn[g_who[i]]`，结束时只恢复**原本没看**的那些 | 修掉炸弹人「结束后不恢复」的遗留（[L52220-L52281](../../scripts/BOTC.galaxy#L52220-L52281) 全程未复位） |
| 6 | [L122968](../../scripts/BOTC.galaxy#L122968) | `BOTC_VoteTimer_Func` 在 `g_boomVoteOn` 分支**之前**加 `if (g_pointOn) { BOTC_PointEnd(...); return; }` | 顺序错会把指认当成炸弹人结算 |
| 7 | [L120717](../../scripts/BOTC.galaxy#L120717) | `BOTC_CdRender` 加 `g_pointOn` 分支（同 `g_boomVoteOn` 的写法） | 否则倒计时不显示 |
| 8 | [L121081](../../scripts/BOTC.galaxy#L121081) | `BOTC_NomUI` 的 `g_boomResult` 分支旁加 `g_pointResult`：按 `g_pointPublish` 决定写「N 票」还是留空 | 公开口径在这里落地 |
| 9 | [L8070](../../scripts/BOTC.galaxy#L8070) / [L8152](../../scripts/BOTC.galaxy#L8152) | 结束时用 `BOTC_PubVoteLine(s, 0/2)` 播报、`BOTC_VoteLogAdd(s)` 留痕 | 与提名投票日志同一条链路；保密场景走 kind 2 |
| 10 | [L122088](../../scripts/BOTC.galaxy#L122088) | `BOTC_NomReset` 清 `g_point*`（含 `g_pointGrim`） | 跨天 / 新局必须复位，否则第二局带残留票数 |
| 11 | [L35822](../../scripts/BOTC.galaxy#L35822) | 复用 `BOTC_BuildSeatList()` 生成可选座位，过滤 `g_seatOn` / `g_leftKeepP` | 与强制提名同一口径 |

### 4.4 边界与冲突

- **与炸弹人指向投票**：两者都用「打开魔典 + 点座位 + 10 秒 `g_tVote`」。必须互斥：
  `g_boomVoteOn` 为真时不允许开始指认，反之亦然；`BOTC_PointPick` 首行判 `!g_boomVoteOn`。
- **与提名环节**：建议只允许在 `g_phase == 0`（白天自由活动）或 `g_phase == 1` 使用；
  提名进行中（phase 2..5）不许开始，避免与投票按钮抢座位点击。见 §8-Q11。
- **与夜晚**：`g_isNight` 时禁止（夜间唤醒流程会占用魔典与点击）。
- **与玩家当前面板**：玩家可能正开着角色表 / 笔记 / 私聊面板。方案 b 只切魔典显隐，
  不关闭其他面板；若玩家的魔典本来被关闭（`g_grimOn == false`），结束后要关回去。
- **与退出 / 换座**：`g_pointVote` 按逻辑格记，换座后 `BOTC_PosOf` 结果变化的问题与 `g_boomVote` 同源，
  本次沿用同一口径（选人时即换算成逻辑格），换座中途发生则按已记录的格子统计，见 §8-Q12。

## 5. 测试与回归点

> 静态检查只能证明语法与类型；两个功能都必须靠完整一局实机验收（AI 说书已废弃，不能用自动流程替代）。

### 5.1 F1 说书人发起提名

1. **正常**：8 人局第 1 天，说书人发起提名 → 被提名者反驳 → 5 票赞成（门槛 4）→ 座位下「5 票 + 勾」→ 说书人处决 → 红叉与死亡播报正确。
2. **未达标**：赞成票不足 → 无待处决标记 → 说书人可再发起下一次（或结束环节）。
3. **重复**：对同一座位二次发起 → 被 `g_nomTargeted` 拦住并提示。
4. **同座两位被提名**：座位 A、B 各一次提名，票数不同 → 待处决落在唯一最高票者；并列 → 不标记（[L122017-L122047](../../scripts/BOTC.galaxy#L122017-L122047)）。
5. **被提名者是死人**：允许；被提名者不可发言但仍走反驳阶段（或按 Q4 直接投票）。
6. **被提名者是贞洁者**：不触发「处决提名者」，只给说书人一条提示（若要保留裁定权，见 Q5）。
7. **幽灵票**：死者投票一次后 `g_deadVoteUsed` 置真，红叉变黑叉；弃权后仍可再投。
8. **与每日上限**：玩家提名用尽上限后，说书人入口仍可用（或按 Q2 的口径提示）。
9. **暴乱日**：`g_riotDay` 为真时按钮不可见 / 点了被拒，提名链不受影响。
10. **取消**：弹窗取消无副作用；phase 4 撤销后 `g_nomTargeted` 与次数回滚（若 Q3 允许）。
11. **重置**：换天 / 第二局后 `g_nomByTeller` 为假，入口不残留、提示行不出现空名字。
12. **说书人换人**（`g_teller` 变化）：入口跟 `g_teller` 走（照 `g_fnBtn` 的写法），不跟物理玩家号走。

### 5.2 F2 全体同时指认

1. **正常**：6 人局，说书人开始 10 秒指认 → 6 人各点一人（含迟到者）→ 结束 → 票数按 Q9 口径显示 → 日志一条。
2. **改选**：同一玩家改点两次，只记最后一票。
3. **空位 / 退出**：空位与已退出座位不出现在可选列表，点了被告知无效。
4. **魔典恢复**：原本关着魔典的玩家结束后魔典回到关闭；原本开着的保持开着。
5. **互斥**：炸弹人投票进行中点【全体指认】被拒；指认进行中点炸弹人流程不应打断（以代码守卫为准）。
6. **时段**：夜晚 / 提名进行中不可开始。
7. **保密口径**：Q9 选「仅说书人」时，座位下方不出现票数，只有说书人私聊收到明细。
8. **第二局**：`BOTC_NomReset` 后票数、`g_pointGrim` 全部清零，无残留「N 票」。
9. **超时无人点**：结束时不报错，只提示「本轮无人指认」。

### 5.3 回归（两功能共用）

- `tools/botc.cmd check`（提交前完整跑，不用 `--fast` 代替）；
- `tools/botc.cmd agents lint`（本文与链接）；
- 角色相关回归：`BOTC_NomPick` 被新分支绕过后，报丧女妖二次提名、魔像一次提名、公主记账、恐惧之灵、精神病患者猜拳
  在**普通玩家提名**路径上必须保持不变（逐条对照 [L121676-L121785](../../scripts/BOTC.galaxy#L121676-L121785)）；
- 174/179/180/181 已实现角色不受影响（尤其 181 的 `g_riotDay` 分支）；
- 默认不构建；若用户要求实测，再 `build` + `inspect` 并核对自定义脚本与初始化函数仍在。

## 6. 分阶段实施建议

| 阶段 | 范围 | 交付判定 | 依赖 |
| --- | --- | --- | --- |
| P0 | 本方案（当前） | 用户对 §8 的问题给出结论 | — |
| P1 | F1 最小可用：入口按钮 + 选人弹窗 + 无提名者落地（phase 4 → 5 → 结算）+ 公告与提示文案 | 一局内能完整走完「说书人提名 → 投票 → 待处决 → 手动处决」 | Q1、Q2、Q4、Q7 |
| P2 | F1 收尾：取消 / 撤销回滚、相克提示（贞洁者、城镇公告员守卫）、重置与上限提示同步 | 取消与重置场景无残留 | Q3、Q5 |
| P3 | F2 推荐方案 b：入口 + 时长 + 点选 + 统计 + 私聊明细（先只做「仅说书人」公布） | 走完一次指认，说书人拿到准确票数 | Q8、Q9、Q10 |
| P4 | F2 收尾：公开口径、日志留痕、魔典显隐恢复、第二局复位 | 保密 / 公开两种口径都验证过 | Q11、Q12 |
| P5 | 文档收尾：`ui-and-sessions.md`（新入口与显隐）、`game-flow.md`（无提名者提名）、`function-navigation.md`（新函数） | `agents lint` 通过 | — |

不建议把 F1 与 F2 合到一个版本：两者都动`BOTC_ClickDo` 与魔典显隐，同一版里出问题难以定位。

## 7. 风险

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| `g_nomFrom = 0` 漏改一处显示 / 发言分支 | 空名字、全员被禁言、按钮消失 | §3.4 表逐项核对；实现后专门过一遍 52 处引用 |
| 新入口挤占魔典按钮区 | 按钮重叠 / 省略号 / 遮挡说书人格 | 只用第二行 387..830 空位或工具面板第四行；`agents lint` 不覆盖像素，必须实机看 |
| 说书人误触发 | 半途取消留下 `g_nomTargeted` 记账，导致该玩家当天无法再被提名 | 撤销路径必须回滚；或在投票开始后才记账（Q3） |
| 与暴乱 / 贞洁者 / 无神论者的交互被新分支绕过 | 规则错误且难以在实机发现 | 入口直接禁用暴乱日；贞洁者 / 公主 / 女巫钩子保留并在私聊提示「本次无提名者，未触发」 |
| F2 强制打开魔典 | 打断玩家正在看的笔记面板，或让玩家误以为要出牌 | 记录并恢复显隐；开始时逐人私聊说明（照 `BOTC_BoomVoteStart` 的 `BOTC_Notice`，[L52192](../../scripts/BOTC.galaxy#L52192)） |
| F2 公开票数泄露 | 指认结果本应保密时改变了局面 | 公布口径做成参数，默认仅说书人 |
| `BOTC_VoteTimer_Func` 分支顺序 | 指认被当成炸弹人结算，或反之 | 分支顺序固定：`g_pointOn` → `g_boomVoteOn` → `g_cultOn` → 普通投票 |
| 票数门槛算法与官方口径的差异（偶数存活时 `(alive+1)/2`） | 待处决标记可能比官方更容易达标 | **本次不改**，仅记录；确需修正另开一个独立改动，并单列回归 |
| 静态检查通过≠可玩 | 两个功能都是多面板并发场景 | 必须完整一局实机验收，不接受只跑 `check` |

## 8. 待拍板问题（请逐项选择，本文不预设答案）

| 编号 | 问题 | 选项 | 影响 / 备注 |
| --- | --- | --- | --- |
| Q1 | 「没有提名者」在数据上怎么表示 | A. `g_nomFrom = 0` + `g_nomByTeller`（本文推荐）<br>B. 复用 `g_nomFrom = 1`（说书人格）<br>C. 新增独立 `g_phase = 7` 分支 | A 语义干净但要补 8 处显示 / 发言分支；B 改动少但会误触贞洁者等按座位 1 判定的分支；C 改动最大且要动投票渲染 |
| Q2 | 说书人提名是否计入每日提名上限 | A. 不计入，另设「每白天最多 N 次」（N 默认 1）<br>B. 计入 `g_nomDayCount`（与玩家共用上限）<br>C. 不设任何次数限制 | 直接影响 `BOTC_NomDayMax` 公告文案与「次数用完」提示 |
| Q3 | 已公告的提名能否撤销 | A. 只能弹窗阶段取消，公告后不可撤销（最简）<br>B. phase 4（未投票）可撤销并回滚 `g_nomTargeted` 与次数<br>C. 任何时候说书人都能撤销，含投票后 | B 需要在 `BOTC_NomTargeted` 与次数上做反向记账，现无先例 |
| Q4 | 无提名者时是否保留「提名者陈述」60 秒 | A. 跳过 phase 3，直接 phase 4 反驳<br>B. 保留 phase 3，由说书人自己说明理由<br>C. 跳过 3 与 4，直接投票 | A 最贴近「说书人点名」的语义；B 需要改发言限制；C 节奏最快但剥夺被提名者发言权 |
| Q5 | 被提名者恰是贞洁者时怎么处理 | A. 不触发，只私聊提示说书人<br>B. 弹出裁定窗，由说书人决定是否按「提名者被处决」结算（此时无提名者，需自选一人）<br>C. 禁止说书人提名贞洁者 | A 最省；B 需要说书人额外选人，语义仍不自然 |
| Q6 | 说书人能否提名**自己**（q=1） | A. 不能（推荐）：`q = 1` 仍只对无神论者剧本的玩家提名开放<br>B. 可以，并进入现有「处决说书人」判定 | B 等价于说书人主动触发无神论者结局，容易被误用 |
| Q7 | 入口按钮放哪 | A. 魔典第二行空位（x≈470, y=54）<br>B. 说书人工具面板第四行<br>C. 并入现有【强制玩家发起提名】弹窗做成第三模式 | A 最易发现但与【声称/猜测】同排，需确认不冲突；B 改动最小但藏得深；C 不新增按钮但弹窗要改成三列 |
| Q8 | F2 时长 | A. 固定 10 秒（与投票一致）<br>B. 5 / 10 / 15 秒三选（默认 10）<br>C. 由说书人手动开始与结束，无固定倒计时 | B 最灵活；C 需要新的「结束」按钮且在战斗中容易被忘 |
| Q9 | F2 结果公布口径 | A. 仅说书人（私聊明细）<br>B. 公开各座位「N 票」<br>C. 公开最高票目标（并列则公布并列名单） | A 适合保密场景；B 复用 `NomUI` 现成渲染；C 需要新的文案模板 |
| Q10 | F2 是否可以强制打开全体魔典 | A. 可以，结束后恢复原显隐（推荐）<br>B. 不可以，退回方案 a（仅说书人计时 + 公告，不统计）<br>C. 只对部分玩家打开（需额外选人） | 选 B 等于放弃自动统计；选 C 会引入新的选人流程 |
| Q11 | F2 允许在哪些阶段使用 | A. 仅白天自由活动（`g_phase == 0`，非夜晚）<br>B. 白天自由活动 + 提名环节待发（phase 1）<br>C. 白天任意阶段（含投票中） | B 最实用；C 会与投票按钮、发言阶段抢点击 |
| Q12 | F2 过程中有人换座 / 退出 | A. 沿用炸弹人口径（按点选时换算的逻辑格统计，换座不回改）<br>B. 换座后作废该玩家这一票并私聊提示<br>C. 结束统计时重新按当前座位映射 | A 改动最小但换座后票可能落到「新座位」名下，需确认可接受 |
| Q13 | 两功能是否共用同一个「集体动作」框架 | A. 各自独立状态与函数（本文推荐，符合「一次只改一个功能」）<br>B. 抽象成通用的「计时点选」框架，F1/F2/炸弹人共用 | B 是重构，超出本次范围，且会牵连炸弹人已验证流程 |
| Q14 | 是否需要在文档外同步更新 | A. 仅本方案 + 代码（默认）<br>B. 实现后同步 `CHANGELOG.md` 与腾讯文档<br>C. 现在就把方案要点写进 `ui-and-sessions.md` / `game-flow.md` | 按项目规则：改正文并在用户要求提交时才更新日志；方案阶段默认 A |

## 9. 落地状态（2026-12-22，分支 `feat/teller-nomination-and-mass-pointing`）

需求方在实现阶段直接给出的口径如下，与 §8 的选项对应；未列出的条目按推荐项落地。

| 编号 | 采用口径 | 落地位置 |
| --- | --- | --- |
| Q1 | A：`g_nomFrom = 0` + `g_nomByTeller` | `g_nomByTeller` / `g_nomTellerPick`，`BOTC_NomFromStr()` |
| Q2 | B：计入 `g_nomDayCount`，与玩家共用每日上限与「次数已用完」提醒 | `BOTC_TellerNomPick()` / `BOTC_NomFullNotice()` |
| Q3 | A：弹窗（选人）阶段可取消，公告后不可撤销 | `BOTC_TellerNomPick()` 不提供回滚分支 |
| Q4 | A：跳过阶段 3，直接阶段 4 反驳 → 阶段 5 投票 | `BOTC_TellerNomPick()` 末尾 `BOTC_PhaseSet(4)` |
| Q5 | A：不触发，按「提名者 p < 2」自然不生效 | `BOTC_VirginCheck(0, q)` 首行返回 false |
| Q6 | A：说书人不能提名自己（点说书人格给提示，留在选人状态） | `BOTC_TellerNomPick()` 的 `q < 2` 分支 |
| Q7 | **改为「与玩家版同一个按钮」**：魔典右下角【发起提名】对说书人开放（需求方明确要求同一按钮 / 同一面板） | `BOTC_NomUI()` 的 `g_nomStart` 显隐 + `BOTC_ClickDo` 的 `p == g_teller` 分支 |
| Q8 | A：固定 10 秒（无时长选择） | `BOTC_PointStart()` 的 `TimerStart(g_tVote, 10.0, false, ...)` |
| Q9 | 折中 B + 明细：公聊**只公布各座位得票数（从高到低、0 票不显示、不说谁投给谁）**，每个玩家投给谁只写进投票日志与说书人私聊 | `BOTC_PointEnd()`：`BOTC_PubVoteLine()` / `BOTC_VoteLogAdd()` / `BOTC_PmStore()` |
| Q10 | A：可以强制打开魔典，结束后只把原本没看的关回去 | `g_pointGrim[14]` + `BOTC_PointEnd()` 的恢复分支（同时修掉炸弹人不恢复的遗留） |
| Q11 | B：白天自由活动（阶段 0）与自由提名阶段（阶段 1）可用 | `BOTC_PointStart()` 的阶段守卫 |
| Q12 | A + C 折中：点选时按逻辑格记账，结束统计时再按当前 `g_seatOn` 过滤（已退出的目标票作废） | `BOTC_PointEnd()` 的统计循环 |
| Q13 | A：两套状态与函数各自独立，不复用炸弹人的 `g_boom*` | `g_point*` 独立一组 |
| Q14 | B：本次按需求同步 `CHANGELOG.md`、`game-flow.md`、`regression.md` 与本文 | 见对应文件 |

补充说明（与方案稿不一致或方案稿未覆盖的地方）：

- **跳过「提名者陈述」**：需求方明确「没有提名者时跳过提名者陈述，直接进入被提名者辩护与投票」，
  实现按跳过处理（阶段 3 不出现），因此「与玩家版完全一致」在这一点上是有意偏离的。
- 说书人提名**不计入** `g_nomUsed`（说书人没有座位），也没有「死亡 / 魔像一次提名」这条校验，
  其余校验（阶段、每日次数、自由倒计时、超时冷却）与玩家版逐条一致。
- 全体指认**不复用**提名票数渲染：座位下方不显示任何票数，避免把「谁被指认最多」直接贴在魔典上；
  只有公聊那一行按得票数从高到低公布。
- 自动化用例：`tools/tests/test_teller_nomination.py`（27 条）、`tools/tests/test_mass_pointing.py`（32 条）。
- 本分支**未构建、未实机验收**；按项目规则须由说书人完整跑一局确认按钮位置、倒计时画面与魔典恢复效果。
