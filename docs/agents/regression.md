# 重点防回归清单

长期不变量，单次事故过程不复制；能自动检查的项目由 `tools/galaxy_check.py` 和单元测试覆盖，其余必须人工回归。

返回 [AGENTS.md](../../AGENTS.md)。修改具体系统时同时阅读 [ui-and-sessions.md](ui-and-sessions.md)、[game-flow.md](game-flow.md) 和 [roles.md](roles.md)。

## 静态检查覆盖

`tools/botc.cmd check --fast` 除既有的 BOM/CRLF、数组容量、前向声明、回调签名等规则外，还执行下列长期防回归检查；单元测试位于 `tools/tests/test_regression_checks.py`。

| 检查函数 | 自动守住的不变量 |
| --- | --- |
| `find_static_text_initialization_errors()` | `g_tipLine`、`g_wikiLine`、`g_artLine` 不得在静态表初始化时批量调用 `StringToText()`；使用处按需转换。 |
| `find_guard_order_regression_errors()` | `BOTC_WakeApply()` 必须先 `BOTC_WakeActionPanelsClose(q)` 再清除 `g_awake[q]`；`BOTC_WinRestart()` 必须先 `BOTC_ClearLeftSeats()` 再 `BOTC_GameStartCancel()`；`BOTC_CustomSyncBoardRoles()` 必须保留 `BOTC_CustomRoleVisible(r)` 过滤；`BOTC_MaidWokeOne()` 必须先用 `BOTC_LiveCorpseTokOn(q)` 提前返回 0 再读 `g_wokeTonight[q]`；`BOTC_LiveCorpseTokOn()` 必须同时检查活尸 token 148 与 192；`BOTC_TrueNumAns()` 的侍女分支必须两名目标都走 `BOTC_MaidWokeOne()`，神谕者分支必须把活尸算作死亡并按 `BOTC_SeatAlign(i) == 1` 统计邪恶。 |
| `find_array_capacity_errors()`、`find_literal_array_index_errors()`、`find_loop_index_array_errors()` | 板子槽位、角色表和循环下标不得越过已声明容量。 |
| `find_forward_call_errors()`、`find_called_undefined_errors()` | 后定义函数必须先声明，调用符号必须存在。 |
| `agents lint` | 文档大小预算、相对链接、显式 `BOTC_*()` 符号和工具命令必须有效。 |

静态检查只能防止已知结构再次被改坏，不能替代游戏内的多人座位、弹窗并发、夜间取消和实际画面验收。下方没有列入自动检查的条目仍须按影响范围人工回归。

## 座位、换位与每日状态

- 换座位后不得漏技能目标、每日状态、一次性状态和死亡 token。
- 卡扎力“面板能开但选不了人”优先检查跨换位绑定。
- 模式 3 不得恢复 55..63 原始槽位映射。
- 造谣者、精神病患者的每日限制使用随换位迁移、随新局归零的日期戳。

## 提名流程（说书人发起提名 / 全体指认）

- 说书人提名必须与玩家版同一个【发起提名】按钮、同一套资格校验（阶段 1、今日次数、自由倒计时、超时冷却），
  `BOTC_NomWant()` 本身不得被改动成说书人分支；说书人只能在 `g_phase == 1` 且非暴乱日进入选人。
- 说书人没有座位：`g_nomFrom` 恒为 0 并由 `g_nomByTeller` 标记，选人期间借用 `g_nomPickBy = 1`；
  不得把提名者写成 1（会误触贞洁者、公主、女巫等按座位 1 判定的分支），也不得写 `g_nomUsed`。
- 说书人提名与玩家提名走同一条状态机，不得复制第二套流程：`BOTC_TellerNomPick()` 落地后 `BOTC_PhaseSet(3)`
  进入 60 秒「说书人陈述提名理由」，`BOTC_SpeechAdvance()`（【强制下一阶段】或 `g_tSpeech` 到点）再进阶段 4
  的 60 秒反驳，之后才是 10 秒投票；60 秒时长、前 5 秒跳过锁、投票与处决结算顺序都不得改动。
- 说书人陈述阶段 `g_nomFrom == 0`：提示行必须走 `BOTC_NomFromStr()`（「说书人」），
  公聊发言限制只放行说书人（`g_nomByTeller` 分支），玩家提名仍按 `g_nomFrom` 那一格放行。
- 说书人魔典不显示【结束发言】（`BOTC_NomUI` 在玩家侧显隐之后对说书人格强制隐藏，点击分发不留说书人分支），
  推进只走【强制下一阶段】；玩家侧阶段 3 归提名者、阶段 4 归被提名者的显隐必须保持不变。
- 公告 / 统计 / 标题必须走 `BOTC_NomFromStr()` 与 `BOTC_NomHeadStr()` 的说书人分支；
  `BOTC_NomTally()` 里不得再出现 `BOTC_NameStr(g_nomFrom)`。
- 说书人提名计入 `g_nomDayCount`，次数用尽走同一条 `BOTC_NomFullNotice()`；提名公告后不可撤销，
  同一座位当天仍受 `g_nomTargeted` 约束，说书人不能提名自己。
- 贞洁者 / 女巫 / 公主 / 恐惧之灵 / 精神病患者 / 城镇公告员钩子对说书人提名必须保持「不触发」，
  不得为它新增裁定窗或特权。
- `g_nomByTeller` / `g_nomTellerPick` 必须在跨天、开环节、收环节、投票结算、选人超时与手动取消全部清回，
  否则下一轮提示行与新入口会串状态。
- 【全体指认】只在 `g_started`、白天且 `g_chatMode == 2`（公聊阶段）、`g_phase` 为 0 或 1、且没有炸弹人 / 教派 / 另一轮指认在进行时开始；
  夜间或白天私聊阶段点说书人工具里的按钮必须只提示「只在白天的公聊阶段使用」，不得开始倒计时（2026-12-23）。
  重复点击只提示，不得重起倒计时或清掉已点好的票。
- 【5 秒公聊预告】（2026-12-26）：点【全体指认】先 `BOTC_PubAnnounce()` 播
  「5 秒后开始全体指认，请在魔典上选择你指认的玩家座位」，`g_pointWaitSec = 10`，
  由挂在 0.5 秒 tick 上的 `BOTC_PointWaitTick()` 逐拍递减，数完才由 `BOTC_PointBegin()`
  进 10 秒倒计时；预告期间不得打开魔典、不得接受点选、不得起 `g_tVote`，重复点击不得重置预告或重复播公聊；
  预告期间入夜 / 进提名 / 起炸弹人 / 小提琴比赛 / 教派投票，数完后必须作废并提示「条件已变化」，
  不留 `g_pointOn`、不打开任何面板；`g_pointWaitSec` 由 `BOTC_NomReset()` 跨天与新局清零。
- 指认期间点座位必须走 `BOTC_ClickDo` 的 `g_pointOn` 分支（排在炸弹人分支之前），`BOTC_VoteTimer_Func()` 里
  `BOTC_PointEnd()` 也必须排在 `BOTC_BoomVoteEnd()` 之前；顺序颠倒会把指认当成炸弹人结算。
- 公聊那一行只能按得票数从高到低公布、0 票不显示、不得出现「谁投给谁」；明细（每个玩家投给谁）
  只进 `BOTC_VoteLogAdd()` 与说书人私聊。
- 结束后必须只把**原本没在看魔典**的玩家关回去：`g_pointGrim[座位]` 要在打开魔典之前记录，
  提名阶段（魔典强制打开）不得替玩家关闭；说书人自己那一格不由指认开关。
- 换座与退出按座位实时计算：结束统计时重新读 `g_seatOn`，已退出的目标票作废；全员 0 票只播一句提示。
- `g_pointOn` / `g_pointVote` / `g_pointCount` / `g_pointGrim` 由 `BOTC_NomReset()` 跨天与新局清零，
  第二局不得残留「N 票」或上一轮的魔典显隐快照。

### 说书人工具面板 · 四点调整（2026-12-26）

- 【伪造魔典】始终可见：`BOTC_FakeBtnRender()` 只看说书人是否在座与 `g_boardOpen`，
  **不得**再出现 `BOTC_BoardHasRole(18) / (75)` 条件；`BOTC_FakeOpen()` 同一条门槛一并删除。
  面板进入收件人 / 发送子模式（`g_specMode != 0`）时仍随整排隐藏，回到主面板要重新显示。
- 【锁定胜负】只停自动结算：`BOTC_ShowWin()` 的闸门是 `g_winLocked && !g_manualWin`；
  `BOTC_WinAdminClick()` 里【善良胜利】/【邪恶胜利】/【平局】锁定期间必须照常封盘（先置
  `g_manualWin` 再调 `BOTC_ShowWin()`），不得再出现「先点【解锁】」的拒绝提示；
  自动判胜路径（恶魔全灭 / 只剩 2 人 / 镇长 / 圣徒 / 教派 / 特殊胜利）继续被 `g_winLocked` 拦下，
  只私聊说书人一条「本次自动判胜被阻止」，不封盘、不记场次。
- 按钮读序（`BOTC_BuildSpec`）：自定义文本 → 玩家号 + 身份 → 发送互认 → 快捷发送互认 →
  赋予能力 → 伪造魔典（`x = 315`）→ 锁定胜负（`x = 885`）→ 添加传奇角色 → 博学小助手 →
  全体指认；【关闭】仍在 `940 × 790`。
- 回归守卫：`tools/tests/test_teller_tools_panel_layout.py`（伪造魔典恒显与子模式隐藏、
  锁定期间手动宣布照常封盘、自动判胜仍被拦、按钮读序与坐标）。
- 【赋予能力】选能力面板（2026-12-26）：默认仍是当前剧本角色列表（mode 34）；底部【全部角色】切到
  mode 65 的全角色分类面板（`BOTC_GridBuildGrantAll()` + `BOTC_GrantRolePickable()`，与全员追忆同一套
  分类布局），同一格在 65 显示【本剧本】切回 34；两模式都不显示【禁言】/【踢出玩家】。
  内置 172 / 174 / 179 / 180 / 181 必须可选；143..146 占位、传奇 team 4、奇遇 team 5、未分配编号、
  301..500 自定义角色、501..1000 DLC 不得出现在全角色面板。点自定义角色只提示「没有自动化能力」并
  留在面板，`BOTC_GrantApply()` 对自定义角色单独提示，不再并到「先选择一个」。换剧本 / 换说书人 /
  第二局后 `g_pickGrantAllBtn` 显隐只能由 `BOTC_PickFilter()` 按模式 34 / 65 决定。
  回归守卫：`tools/tests/test_grant_role_all_panel.py`。

## 身份、登记与通用能力

- 其他角色改身份不得错误清空 `g_philoRole`。
- 魔术师不得在邪恶名单末尾固定追加；`BOTC_MagicianSeatNow()` 还必须经过 `BOTC_AbilityWorks(m, 136)`，中毒 / 醉酒 / 失去能力时不得改写恶魔与爪牙的互认口径（2026-12-24）。
- 骑士和杂技演员不得重新加入自定义剧本隐藏名单。
- 限次角色选否后不得消耗机会。
- 利维坦局处决陌客必须由说书人弹窗判定，不得恢复成自动排除；否 / X / 进入夜晚未作答一律不计入。
- 赌徒猜陌客（15）在登记值为陌客/爪牙/恶魔、猜间谍（18）在登记值为间谍/镇民/外来者时，必须交给说书人弹窗判定；其他组合仍由脚本自动判定，能力失效时不得弹窗。
- 食人魔中毒或醉酒时能力仍生效，必须读取客观登记层，不能叠加观察者“看错阵营”滤镜。
- 食人魔角色能力文案三处一致（2026-12-24）：规格 `roles/role_148_ogre.json` 的 `text`、能力表 `g_tipAbility[148]`、详情页 `g_tipLine`（3671 / 4193 / 17461）都包含「你始终与挚友同阵营」，改动时不得只改其中一处。
- 科学怪人不能把食人魔能力赋予恶魔，嵌套获得的哲学家能力也不得再选择食人魔。
- 落难少女的间谍/寡妇相克只认真正进场历史，不得使用 `BOTC_RoleOnBoard()` 把板子可选池误当成在场。
- 多份异端分子（101）能力必须按生效份数反复对调：`BOTC_HereticOn()` 只在奇数份时返回真，偶数份自动抵消；不得改回“任意一份就只对调一次”。
- 哲学家复制异端分子（101）后死亡，仍然保留这份能力：`BOTC_PhiloKeepsHereticOnDeath()` 必须在 `BOTC_SourceGoneCleanup()` 清 token 70 / `g_philoRoleBy` **之前**判，`g_hereticKeptFromBorrow` 快照要被 `BOTC_HereticCount()` 计入；死亡瞬间中毒 / 醉酒 / 224 时不保留。哲学家复制其它角色死亡后仍按原语义收回，不得把快照扩到 101 之外。复活、换身份、第二局都要清掉快照，换座跟随座位对调。
- 角色被换成其他身份时（理发师、麻脸巫婆等）必须清掉原座位上的「无法提名」token 101，包括借来的魔像能力；不得让新身份继续背着旧限制。
- 面板点击不得只接在 `BOTC_ClickDo` 的一段上（2026-12-23）：说书人判定【是 / 否】、赌徒【死亡 / 存活 / X】、修行者两选一（含 X）、
  猎手 / 贞洁者 / 魔像（含 X）、戏法师面板、灵言师关键词确认【是 / 否】都在 `BOTC_ClickPanelShared()` 里只接一次，
  并在 `if (g_phase != 0)` 分段之前调用。夜间（`g_phase == 0`）点赌徒必须写回结论并收起面板；
  提名阶段打开戏法师面板时玩家点【确定 / 取消 / 类型行】必须响应；没有待判定状态时该函数返回 `false`，不得吞无关点击。

## 角色专项

### 戏法师、维齐尔与召唤师

- 戏法师的恶魔和爪牙猜测都必须支持多个目标，并按每名玩家的当前真实角色类型判断。
- 戏法师与维齐尔同时在场时，不公开维齐尔身份。
- 维齐尔立即处决（2026-12-24 定稿）：一次提名有善良玩家投票且场上存在生效的 `141` 能力时，
  `BOTC_VizierAfterVote()` 只弹说书人二次确认框（`BOTC_VizierAskOpen()`），不再只提示；
  说书人点【是】后 `BOTC_VizierAskAnswer(1)` 置 `g_execUsedToday = true` 并走 `BOTC_ExecApplyKill()`，
  占用当天处决次数、按普通处决显示、不写维齐尔专属播报；点【否】则按普通提名流程继续。
  已入夜、今天已处决过、维齐尔中毒 / 醉酒 / 被传教士压制、被提名者已死亡时都不得执行。
- 随机配板抽到召唤师时，初始恶魔位替换为一名镇民，不得把恶魔改成爪牙；召唤师只按爪牙抽取，不会被抽成恶魔，配板阶段仍按 1 恶魔 + mc 名爪牙生成，替换只改恶魔位、爪牙数量不变；含召唤师的剧本按 5% 概率抽取召唤师，不再必出；有恶魔 + 有召唤师仍被开局校验拦下。
- 召唤师等待召唤时不得触发小怪宝开局检测；只有实际召唤出小怪宝时，才通过 `BOTC_SummonerLmCheck()` 进入小怪宝结算。
- 召唤师第二夜可召唤普卡并替代第三夜；只有这一种情况允许第二夜行动。
- 召唤师从全部有效恶魔角色中选择，不限制为当前板子已经登记的角色。
- 召唤师选角不再挡「在场恶魔」（2026-12-25）：任何恶魔角色都可选、允许与场上已有恶魔重复，选定即写身份并消耗召唤；同名恶魔共存时按 `BOTC_SummonerAliveDemonN()` ≥ 2 进入「生死无常」。
- 召唤成功后只要场上存活恶魔 ≥ 2 就进入「生死无常」（先阻止恶魔死亡、再说书人造成额外死亡两轮面板），不要求麻脸巫婆在场，判定只看存活恶魔数（`BOTC_SummonerAliveDemonN()` / `BOTC_SummonerDeathJudge()`）。
- 召唤师与麻脸巫婆同夜各自造出新恶魔时合并成一次判定、一轮面板：`g_hagJudgeNight` 记当前夜次，`BOTC_HagPhase1Open()` 开口即记账，同一夜再有人造恶魔只记私聊、不重复弹窗；跨夜由 `BOTC_NightSkillReset()` 清零。
- 首夜「不在场身份」面板：场上只有召唤师、没有恶魔时，原【发送给所有恶魔】改发召唤师（`BOTC_BluffSummonerMode()` / `BOTC_BluffSendToDemons()`），面板右上按钮文案由 `BOTC_BluffSendBtnText()` 按实际接收对象给出：只有一个接收对象时写「发送给所有恶魔」/「发送给召唤师」，有爪牙 / 疯子 / 隐士任一项时固定写「打开发送不在场角色面板」（不再拼多角色长串、不出现省略号）；无召唤师或场上已有恶魔时保持原行为，3 个身份的校验与回执不变。
- 「所有恶魔」接收集合只认真身（`BOTC_SeatTrueRole()`）：疯子认知的隐士（174）、悟道者 / 提线木偶的假恶魔不得混进这一批，隐士只走【发放给所有隐士】那一路，同一批 3 个身份不会重复收两份；真恶魔与小怪宝带宝者照旧。
- 召唤师把已死亡玩家变成僵怖时，保留公开的假死外观，但 `g_zombFake` 必须为真、内部按存活处理，清除旧死亡 token / 日期 / 待公布状态，并且首次假死已经消耗；不得因为暂时没有“存活恶魔”而立即判善良胜。
- 召唤失败即判善良胜（2026-12-24 定稿）：第三夜中毒 / 醉酒、或被圣洁之魂挡下而没能创造恶魔时，`BOTC_SummonerFail()` 先清掉待召唤状态，再经 `BOTC_ShowWin()` 判善良胜并播报「召唤师没能创造出恶魔」；召唤师在成功创造恶魔前死亡 / 离场时，`BOTC_SummonerWaiting()` 不再阻止「场上没有恶魔」判定，由 `BOTC_CheckWin()` 用召唤师口径播报，不得再落到「处决了所有恶魔」的文案。毕业考试（18）仍只由说书人手动宣布（`BOTC_ShowWin()` 静默拦下，进入剧本时 `BOTC_GraduationIntroHints()` 随另外两条提示只说明一次）。
- 配板 / 发牌阶段不播报召唤师「无初始恶魔」说明（2026-12-24）：`BOTC_SummonerInitialSetup()` 只保留「恶魔位换镇民」与待召唤标记，随机配板 `BOTC_Deal()`、手动配板 `BOTC_RsApply()`、确认发放 `BOTC_ConfirmDeal()`（后两条经 `BOTC_SetupAdjustRun()` 共用）都不再写这条规则解释；「配置调整：移除初始恶魔 / 找不到可替换的镇民」两条动作回执保留。召唤师「无初始恶魔 / 第三夜前不因无恶魔判善良胜」的判断仍在 `BOTC_SummonerWaiting()`，召唤失败判胜与局内播报仍按上一条 `BOTC_SummonerFail()` / `BOTC_CheckWin()` 的口径，本次只删播报。回归脚本：`tools/tests/test_summoner_150.py`（含 `BOTC_SummonerWaiting()` 四种状态的行为用例）。
- 反方向同理：麻脸巫婆（`BOTC_HagApplyReal` → `BOTC_SetSeatRole`）、理发师或说书人把假死中的僵怖换成另一种恶魔时，必须保留 `g_zombFake` 与 token 58（只清已真死座位的 `g_zombUsed`）：新恶魔照常被 `BOTC_CanWakeAt` 唤醒、击杀与使用能力，`BOTC_SeatRegDead` 仍按已死登记；只有真正再死一次（`BOTC_MarkDeadPlainCore` / `BOTC_MarkDeathRowTokCore` 落账前）才撤掉假死并计入 `BOTC_SettledDead`。
- 相克 · 炼金术士（95）× 七个爪牙（2026-12-25）：寡妇 `18` / 间谍 `75` / 亡魂 `180` / 提线木偶 `93` / 主谋 `42` / 街头风琴手 `140` / 蛊雕 `162`。① 配板抽人：`BOTC_AlcJinxDealPrepare()` 从剧本爪牙池抽「本应获得的能力」，命中即相克局（召唤师那条优先，设置阶段型分支次之，三者不互相覆盖）；`BOTC_AlcJinxForceMinion()` 让第一个爪牙名额直接发相克角色（仍占爪牙名额，人数与阵营配比不变），主谋相反由 `BOTC_AlcJinxBanMastermind()` 在 `BOTC_PickBoardRoleKind()` 三处与 `BOTC_PickBoardLastResort()` 一处跳过 `42`；剧本只剩主谋一名爪牙时不排除（要能发牌）。② 配板收尾 `BOTC_AlchemistJinxEnsure()` 命中相克时不得写借用记录 / token 123 / 魔典标记：本局没有任何借用能力，首夜第 7 位由 `BOTC_AlchemistInfoNight()` 只发「你本应获得XXX的能力」，不得出现「没有获得」「在场」「不在场」等字样；未命中则固定抽到的能力，并在同一位置告知「你得知XXX」。③ 首夜选能力面板（旧 `BOTC_AlcBorrowOpen` / 模式 21）已整块删除：自动与手动唤醒都不再有选择框，也没有改选入口，说书人要改只能手动改身份标记。④ 寡妇 / 间谍 / 亡魂 / 蛊雕：处决后存活炼金术士只能公开猜测命中的那一只，猜对后恶魔当晚必须选择该角色；主谋 / 提线木偶 / 街头风琴手三条点击声称要提示「本局没有可以公开猜测的角色」。⑤ 街头风琴手：两人都清醒 → 双方都打通用「醉酒」token 24；已醉酒 / 中毒的一方不得被额外叠加；风琴手死亡则不处理。⑥ 黑名单：这 7 只只在配板抽能力时由 `BOTC_AlcJinxIsRole()` 判成相克局；说书人面板与模式 21 已删除，不得再补回。⑦ 换座位 / 第二局：`g_alcJinx*` 全部清空，重新配板再抽一次；第一局留下的借用记录、token 123、醉酒 token 不得带进第二局。回归脚本：`tools/tests/test_alchemist_jinx_7roles.py`。
- 炼金术士（95）· 设置阶段型爪牙能力（2026-12-25）：剧本含 95 且同时含 20 / 39 / 126 / 147 之一时，配板阶段 `BOTC_AlchemistStagePick()` 等概率四选一（教父方向同时掷定），`BOTC_SetupAdjustRun()` 收尾的 `BOTC_AlchemistStageEnsure()` 按 `BOTC_AlchemistStageCompose()` 把数量效果落到座位（男爵 +2 外来者 / -2 镇民、教父 ±1、赶尸人 -1 / +1、限按 0/1/2/3 概率表取绝对值并抑制其它 ± 修正；军团 / 无神论 / 卡扎力 / 堤丰 / 真限局不叠加），再由 `BOTC_AlchemistStageGrant()` 写借用记录 + token 123 + 魔典标记；首夜第 7 位由 `BOTC_AlchemistInfoNight()` 告知本人（配板阶段不再私聊本人），首夜不再弹选择面板。开局 `BOTC_StartCompCheck()` 必须与配板结果一致（`BOTC_AlchemistStageHas()`），与真身同名角色按两份叠加；剧本同时含 95 与 150 时本分支整体让位给召唤师相克；酒鬼 / 提线木偶 / 悟道者的假炼金术士不获得能力、不改配比。回归脚本：`tools/tests/test_alchemist_stage_ability.py`。
- 相克 · 炼金术士（95）× 召唤师（150）（2026-12-25 · 三条纠偏后定稿）：剧本同时含 95 与 150 时，随机配板 `BOTC_PickBoardRoleKind()` / `BOTC_PickBoardLastResort()` 四处抽取一律跳过 150；配板收尾 `BOTC_AlchemistSummonerEnsure()`（排在 `BOTC_SummonerInitialSetup()` 之前、幂等）把真身 95 的能力固定为召唤师（借用记录 150、token 123、魔典标记 150，首夜第 7 位由 `BOTC_AlchemistInfoNight()` 告知本人）；**开局与召唤师同一口径 0 恶魔**（`BOTC_SummonerInitialSetup()` 不提前返回，`BOTC_LmStartErr()` / `BOTC_LmDetectNoDemon()` 用 `BOTC_AlcSummonerJinx()` 放行），前两天无恶魔不结束；首夜选能力面板已删除，不存在任何选择入口；**不获得伪装**（`BOTC_BluffSummonerMode()` 返回假、`BOTC_BluffSendToDemons()` 跳过该座位）；第三夜只选恶魔角色、不选玩家（面板隐藏目标1、确认不要求目标），由说书人改身份决定目标；**合法选择一律消耗** —— 中毒 / 醉酒、所选恶魔已在场都「不生效但消耗」；之后按通用无恶魔口径判胜：天亮时没有存活恶魔 → `BOTC_CheckWin()` 用通用文案判善良胜，有恶魔存活则不判；「选择完成前确定死亡 → 邪恶胜」（`BOTC_AlcSummonerDeathJudge()`）保留且先于通用判胜。回归脚本：`tools/tests/test_alchemist_summoner_jinx.py`。
- 炼金术士（95）· 普通随机借用改成配板定死（2026-12-25）：剧本含 95、没有相克与设置阶段型角色时，`BOTC_AlcJinxDealPrepare()` 在随机配板抽一次爪牙能力，`BOTC_AlchemistJinxEnsure()` 收尾写 `g_alcBorrowBy` + 说书人真值行 + token 123「是炼金术士」。① 说书人魔典：该座位显示借来的爪牙角色标记并挂 token 123；② 玩家自己那份魔典：`BOTC_ConfirmDeal()` 一律按 `BOTC_SeatTrueRole()` 回读 95，只显示炼金术士，不得出现借来的爪牙；③ 首夜第 7 位：`BOTC_NonWakeOrderStep()` 的 `BOTC_AlchemistInfoNight()` 节点只私聊告知本人「你得知XXX」，不唤醒、不占唤醒位，同一夜仍按借来爪牙的夜序被唤醒行动；手动唤醒路径由 `BOTC_WakeApply()` 补一次（`g_alcInfoDone` 幂等，不重复私聊）；④ 之后按那只爪牙的首夜 / 其他夜晚位次唤醒，能力按真实持有生效；⑤ 镇民底线：不进恶魔 / 爪牙互认名单，不计入爪牙数量，不能被小恶魔传位选中（`BOTC_PromoteOpen` / `BOTC_ImpPromote` 经 `BOTC_SeatIsMinion` 排除），不能被梼杌献祭，小怪宝选照看者与活着的爪牙名单也不列他；⑥ 换座：`g_alcBorrowBy` 与 `g_alcSummonerSeat` / `g_alcJinxSeat` / `g_alcStageSeat` 一起对调；死亡 / 换身份：借用记录、token 123 与魔典标记一起清理；第二局全部重置。回归脚本：`tools/tests/test_alchemist_deal_fixed.py`。

### 熊孩子

- 熊孩子的“捣蛋”只标记真实拥有所选镇民角色的玩家，不标记借用能力者。
- 熊孩子的目标数为 0，但被唤醒后仍必须自动打开镇民角色网格，不能只按 `g_roleTargets > 0` 判断是否显示技能面板。
- 熊孩子从说书人格 `p=1` 发动时，状态同步与黄昏清理也必须包含座位 1；仅允许在座位 1 保存动作，实际“捣蛋”token 仍只能落到真实玩家座位 2..13。
- 熊孩子的 token 170 与涡流的 token 84 独立存在，不得互相覆盖。
- 熊孩子选完角色后必须向说书人明说「捣蛋」落在哪些座位；选中的角色不在场时明确提示「场上没有持牌者、暂无人获得捣蛋」，不得只写「持有该角色的玩家获得」。

### 传奇 / 奇遇面板（2026-12-25）

- 文案：局内说书人工具面板的按钮是【添加传奇角色】`g_specLegacyBtn`（不带「奇遇」，局内不能改奇遇），
  面板标题「添加传奇角色（可中途添加）」；赛前右上角浮钮 `g_legBtn` 仍是【添加传奇/奇遇角色】、
  标题「添加传奇 / 奇遇角色（本板子带的）」，因为赛前确实还能配奇遇（板子自带的 173 / 175、
  自定义剧本 7 里勾选的奇遇）。
- 列表取值统一走 `BOTC_LegListCount()` / `BOTC_LegListRole()`（面板与 ▲▼ 翻页共用，别各写一份）：
  局内 = 中途白名单（177 + 183）；赛前板 18 = 只有 182；其它剧本 = 本剧本的 `g_boardLegacy`。
- 骗人精（182）全剧本口径：只能开局前添加或取消；局内不进中途列表，行里万一出现也只提示
  「【骗人精】只能开局前添加或取消，正式开局后不能中途加入或关闭。」，加 / 删都不改 `g_legacyOn`。
- 不回归：183 小提琴手局内仍可中途加入（`BOTC_FiddlerStart()`）、177 天使仍走
  `BOTC_AngelMidToggle()`、113 等普通传奇行开关照旧；称号侧「局中开传奇算污染」
  （`BOTC_TitleLegacyPollute()`）口径不变。
- 覆盖见 `tools/tests/test_legend_panel_rules.py`。

### 首夜固定信息（爪牙 / 恶魔互认）

- 触发入口：自动链 `BOTC_AutoWakeEvilStep()`（首夜第 11 / 13 / 15 / 17 / 19 位）+ 【手动唤醒】补发 `BOTC_EvilInfoManualTopUp()`（2026-12-23）。**阶段判断**必须按「游戏正式开始后（`g_started`）+ 本局还没发过（`g_evilInfoDone`）」，不得再写 `g_nightNum == 1`（准备阶段入夜时夜号是 0）或 `g_nightNum > 1`（夜号编号异常时会把整段静默跳过）——说书人没有任何提示、恶魔与爪牙也收不到互认私聊（2026-12-22 / 2026-12-23 两次报障）。
- 手动唤醒补发（2026-12-23 报障「邪恶互认没有通知」，自定义剧本 / 自定义角色必现）：整夜只点【手动唤醒】而不走【唤醒下一个】时，`BOTC_WakeManualAt()` 必须按 11 / 17 位次补发爪牙 / 恶魔信息并写说书人回执；`g_evilMinionSent` / `g_evilDemonSent` 保证与自动链混用不重复、自动链已起步（`g_evilStep > 0`）时不越位；【毕业考试（18）】与第二夜不补发。
- 一局一次：走完整段（`g_evilStep` 到 5）即置 `g_evilInfoDone`；只有「夜号 > 1 且天号 > 0」才视为真的过了首夜并记成已发。`BOTC_AutoWakeReset()` 无条件把 `g_evilStep` 归零（整段只会在正式开始后执行，不会被正式开始前的入夜 / 换夜打断）；新开一局由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 清零。
- 第二夜起不再发：真正的第二夜（天号 > 0）直接记成已发并返回 false，不得补发首夜互认；首夜清单 `BOTC_WakeListHint()` 里要能看到「爪牙与恶魔互相得知」这一项。
- 单人测试（电脑 / 假座位）（2026-12-23）：没有真人客户端的座位由 `BOTC_InfoSend()` 调用 `BOTC_TestSeatSink()`；即使没开测试模式，带 `srcTag` 的信息也必须给说书人留一条「没有真人客户端（电脑 / 假座位），内容：…」的审计回执，否则首夜互认看起来像完全没发。
- 测试模式入口（2026-12-23）：`BOTC_TestSoloOn()` 只按当前在场人数（含说书人）判定——不足 6 人开启、6 人及以上关闭，没有【测试模式】开关；`BOTC_TestModeSync()` 在 tick、正式开局和重开一局各重算一次，人数补到 6 人时收起代理面板并清空 `g_proxySeat`，不残留上一局状态。
- 假座位不再被脚本自动行动（2026-12-26 报障：哲学家唤醒后「是否发动能力（选择一个善良角色）」停在魔典上）：测试模式假座位在引擎层面就是电脑玩家，`BOTC_SeatIsComputer()` 会让「电脑座位脚本替他选目标」与说书人代理面板同时命中同一格——询问刚发给说书人，脚本已经替他随机选了酒鬼并完成身份转变 / 醉酒 token，`g_limitedAsk[]` 还留着，询问框因此不关。先新增 `BOTC_SeatAutoPlay()`，自动行动改用这个闸门；随后确认「唤醒后自动选目标」那支已不可达（正常局电脑座位不进魔典、不会被唤醒，测试模式假座位由说书人代点），把它与只被它使用的随机角色兜底、连同 `BOTC_WakeApply()` / `BOTC_BarberOpen()` 里的调用块一并删除，脚本不再替任何座位随机选目标。剩下四处自动行动（`BOTC_OrganOpen()` / `BOTC_HdStep()` / `BOTC_GudiaoOpen()` / `BOTC_BoffinNestedOpen()`）仍走 `BOTC_SeatAutoPlay()`；正常局（≥ 6 人、电脑座位不进魔典）行为不变，「只报真人」的读点仍用 `BOTC_SeatIsComputer()`。覆盖见 `tools/tests/test_testmode_autoplay_guard.py`。
- 测试模式代理投递（2026-12-26）：假座位的面板 / 询问统一走 `BOTC_SeatPid()` / `BOTC_SeatGroup()`，不得再直接 `g_who[格]` 投递——饕餮（154）圆桌多选（`BOTC_TaotieOpen()` 的 `cp` 同时是 `g_taotiePick[]` / `g_taotieOrder[]` 的客户端下标，点击入口 `BOTC_SkillPickSeat()` 与收回 `BOTC_WakeActionPanelsClose()` 同口径；麻脸巫婆复用同一块面板，靠 `g_taotieActor[cp] == 1` 认领）、赌徒（27）身份网格（`BOTC_ComboRoleOpen()`）、间谍 / 寡妇的魔典展示（`BOTC_SpyPeekShow()` / `BOTC_SpyPeekEnd()` / `BOTC_CopyAskAnswer()` / `BOTC_GrimClose()` 与 `BOTC_GrimRender()` 的偷看 token 白名单）。变脸师（117）的选能力面板本来就只有说书人点（`cp = g_teller`），无需改动。饕餮的结果回执改走 `BOTC_InfoSeat()`，假座位镜像进说书人日志。
- 测试模式不建私聊（2026-12-26）：`BOTC_TellerPmTo()` 遇到「测试模式 + 没有真人客户端」的座位直接返回，不再 `BOTC_CreateSess()` 建一条只有说书人的空会话；镜像信息仍由 `BOTC_TestSeatSink()` 写进说书人日志，正常局 / 真人座位行为不变。
- 询问框标题带座位号（2026-12-26）：新增 `BOTC_ProxySeatTag()`（测试模式假座位返回「座位 N · 」，其余返回空串），用于 `BOTC_LimitedAskText()`（限次角色 / 珀的「是否发动能力」）、`BOTC_GudiaoOpen()`、`BOTC_OrganOpen()`、`BOTC_HdStep()`，说书人代点时不用再靠私聊判断是谁在问；正常局与真人座位不带前缀。
- 覆盖见 `tools/tests/test_testmode_proxy_delivery.py`（30 条：私聊跳过 / 饕餮 / 赌徒 / 变脸师 / 间谍寡妇魔典 / 标题前缀 / 死代码缺失）。
- 说书人工具入口精简（2026-12-24）：工具面板不再有【代理座位】与【小提琴手】两颗按钮——`g_specProxyBtn` / `g_proxyPick` / `BOTC_TestProxyArm` / `BOTC_TestSoloRender` 及相关点击、渲染分支一并删除；代理假座位仍由 `BOTC_WakeApply()` / `BOTC_SkillOpen()` 自动写 `g_proxySeat`，`BOTC_SkillPickerForPlayer()` 照旧按代理格结算。小提琴手（183）只从【添加传奇角色】面板的 183 行进入（`BOTC_LegMidRole()` 白名单仍是 177 + 183），中途加入流程与 `BOTC_FiddlerStart()` 不变；称号污染规则本身未改（`BOTC_TitleLegacyPollute()` 仍按 `g_legacyOn` 现算），但删除工具面板直开入口后，183 只剩传奇面板这一条路，因此中途加入都会打污染标记（原工具面板直开不打）。
- 边界：剧本没有爪牙、爪牙 / 恶魔没入座时不报错、不发给不存在的座位，且说书人仍要看到回执（`BOTC_SendFirstNightMinionInfo()` 的「本局没有可通知的爪牙」、`BOTC_SendFirstNightDemonInfo()` 的「场上没有可通知的恶魔」）；提线木偶（93）不写进爪牙名单。
- 更早的角色（哲学家 56 / 炼金术士 95 / 科学怪人 132 / 自定义角色插入的早位次）必须先行动，`BOTC_FirstNightInfoHasEarlierWake(ord)` 让位而不是抢跑；位次排在互认之后的自定义角色不得挡住互认。
- 覆盖见 `tools/tests/test_first_night_evil_info.py`（24 条：正常首夜 / 夜号 0 / 第二夜不重复 / 一局一次 / 让位 / 自定义位次 / 无爪牙 / 未入座 / 提线木偶 / 内置剧本手动唤醒补发 / 自定义剧本手动唤醒补发 / 补发幂等 / 补发让位 / 毕业考试不补发 / 自动与手动不重复 / 接线守卫）。

### 疯子 × 认知偏差隐士 · 按座位逐个发放（2026-12-23）

- 场上同时有疯子（38）与「以为自己是恶魔」的隐士（174）时，两者都要被认知为恶魔：各自一套假疯子 / 假爪牙 / 假提线木偶，逐个弹窗、逐个发送；不得只发给其中一个、也不得把同一份内容群发（`BOTC_LunBiasScan()` / `BOTC_LunBiasFakeNext()` / `BOTC_LunBiasMarionetteNext()`）。
- 记录全部按座位：`g_lunMin[(seat*4)+k]`、`g_lunFake[seat]`、`g_lunFakeKillNight[seat]`；换座位由 `BOTC_SwapPerSeatRuntime()` 跟着搬，新局由 `BOTC_ResetGameVars()` 清零。
- 单人场景：只有疯子时照旧一套；只有隐士（没有真疯子牌）时，2026-12-24 起也照常走这一整套（`BOTC_LunBiasAnySeat()` 放行），与真疯子共用同一处夜序分发。
- 哲学家（56）借来的疯子从 2026-12-27 起进首夜链，但**只限首个夜晚就拿到**（`g_seatFirstNight <= 1`）；之后某一夜才选疯子的哲学家不执行整条首夜链（假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王全都不弹，也不发身份行），夜间疯子行动照旧。
- 食人族（74）借到疯子**完全不参与首夜链**（`g_cannLun`）：假爪牙 / 假提线木偶 / 假书生 / 假国王 / 不在场身份 / 「X 是疯子」身份行一条都不发；夜间按疯子行动、`BOTC_LunaticPickNotify()` 私聊恶魔目标保留。
- 不在场身份（`BOTC_BluffSendToAllLunatics()`）只发 `BOTC_LunaticRealSeat()` 为真的座位（真身 38）；哲学家 / 食人族等借来的一个都不发。
- 隐士判定只看座位状态（真身 174 + 魔典认知卡是恶魔），内置剧本与自定义剧本同一口径；悟道者 / 提线木偶的假隐士（真身 118 / 93）不算。
- 三种假身份座位互斥（2026-12-24）：假疯子 / 假爪牙 / 假提线木偶统一走 `BOTC_LunFakeSeatClean()`，排除疯子本人座位与已发过的另一种假身份；假爪牙多格逐格清洗、少发的格子按空位处理。
- 【唤醒下一个】提前收起假疯子弹窗时由 `BOTC_LunBiasSkipRest()` 一并跳过剩余座位，不补弹新框盖住下一位的唤醒面板。
- 覆盖见 `tools/tests/test_lunatic_hermit_bias.py`。

### 哲学家借疯子 · 首夜完整链路（2026-12-27）

- 只有「首个夜晚就拿到疯子能力」的哲学家进链：`BOTC_PhiloBelieve()` 会在选角当夜把 `g_seatFirstNight[p] = g_nightNum`，首夜链据此判定；之后某一夜才选疯子的哲学家不执行（夜间行动侧保留）。
- 食人族借到疯子一律不进首夜链（`g_cannLun`，旧标记「是食人族」97 也排除）；它的夜间疯子行动与目标私聊不变。
- 首夜链内容：假疯子（23）→ 假爪牙（0，框数走 `BOTC_LunaticMinionMax()`，堤丰之首 111 / 魔术师 136 各 +1）→ 假提线木偶（15）→ 假书生（16）→ 假国王（21）；四个多座位环节都按座位逐个弹窗（`BOTC_LunBiasMarionetteNext()` / `BOTC_LunBiasPedantNext()` / `BOTC_LunBiasKingNext()`），答完一个再问下一个。
- 不在场身份**不发给哲学家**：`BOTC_BluffSendToAllLunatics()` 只发 `BOTC_LunaticRealSeat()` 为真的座位。
- 真疯子 + 首夜哲学家同场时两人各弹各的窗（4×23 / 4×0 / 7×23 / 7×0，书生 / 国王同样 4 → 7），内容不串座、记录不互相覆盖。
- 175 开启：第一步每个首夜疯子座位各发一条「你得知 X 是疯子」给真爪牙（真疯子 + 首夜哲学家共两条），第二步假爪牙 / 假提线木偶按座位分别同步；关闭时两条链都只发本人。恶魔永远不收假爪牙 / 假提线木偶座位。这两条身份行不判能力是否生效（`BOTC_LunIdentityToMinions()` 只看座位，不看中毒 / 醉酒），与下面「恶魔按座位逐条」的醉酒闸门口径不同。
- 恶魔身份通知按座位逐条：哲学家借到疯子能力时，`BOTC_PhiloDrunkTargetFor()` 会把「疯子」这个角色的真正持有者判成醉酒（`BOTC_PhiloDrunkSync()` 打 90），所以同场的真疯子一定是被醉酒的 —— 恶魔只收哲学家那一条（文案只写「疯子」，不出现「哲学家」/ 56），不得出现真疯子的座位号（`test_same_board_with_drunk_real_lunatic_sends_only_one_line`）。
- 真疯子未被醉酒的边界（说书人手动接管醉酒 `g_philoDrunkManual`、哲学家中毒等）才会发两条，顺序按座位（`test_both_lines_only_when_the_real_lunatic_is_not_drunk`）；哲学家本人不收自己那条（`BOTC_LunInfoDemonsExcept()`）。
- 每晚目标：哲学家按疯子夜序行动后照常私聊所有真恶魔（文案「【信息】疯子选择了X。」）；真疯子被弄醉时仍不发他的目标（`BOTC_LunaticPickNotify()` / `BOTC_SkillWorks()` 的醉酒闸门不变）。
- 板 7 自定义与板 18 毕业考试同一口径（判定不读板号）；食人族借到疯子走同一条路径。
- 军团支线（疯子以为自己是军团）与实际疯子链共用同一份「疯子是谁」文案与同一个代表座位（`BOTC_LegionLunatic()` / `BOTC_LegionRecognize()` 都取 `BOTC_LunBiasActSeat()`）。
- 覆盖见 `tools/tests/test_philosopher_lunatic_full_chain.py`（67 条：入口 / 整链 / 175 开关 / 真疯子+首夜哲学家（含「同场且真疯子醉酒 → 恶魔只收一条」）/ 首夜与非首夜哲学家 / 食人族不参与 / 哲学家+食人族 / 隐士不被挤掉 / 板号与框数 / 假书生假国王逐座位 / 不在场身份只发真疯子 / 每晚目标 / 军团 / 接线守卫）。

### 疯子助手（175）· 收件人与投递顺序（2026-12-26）

- 首夜顺序固定为三步、不得合并成一条：① 全场真爪牙（提线木偶除外）先收到「你得知 X 是疯子」，X 取这一条链自己的疯子座位（`BOTC_LunBiasSeatOk()`，真疯子 / 哲学家 / 食人族各一条），绝不能说书人填的假疯子座位；② 这些爪牙再收到「疯子得知「…是爪牙 / 是提线木偶」」；③ 恶魔不再收任何假爪牙 / 假提线木偶座位。
- 恶魔在正常夜序里由 `BOTC_NotifyDemonsLunatic()` 按座位逐条得知「谁是疯子」（只写「疯子」），属于原有环节，开后门 / 三步口径都不得改写或删除它。
- 收件人统一走 `BOTC_LunInfoMinionSeat()`：team=2、非提线木偶（93）、非疯子本人 / 认知偏差隐士；说书人填的假疯子（kind 23）只经 `BOTC_LunInfoSeatSend()` 发给疯子本人，不得转发给爪牙与恶魔。
- 一局一次由 `g_lunIdentityToMinions` 收口（`BOTC_ResetGameVars()` 清零）；军团支线也补调 `BOTC_LunIdentityToMinions()`，多余调用不会重发。
- 转发文案只剥一层（2026-12-26）：`BOTC_LunInfoShareText()` 必须用 `StringLength("【信息】你得知")` 这类字节长度比前缀，不能写死字符数切口；输出只能是「【信息】疯子得知「…」。」，出现「疯子得知「【信息】你得知…」」双层包装即回归。
- 覆盖见 `tools/tests/test_lunatic_hermit_bias.py` 的 `LunaticHelperRecipientTests` / `LunaticHelperShareTextTests` / `LunaticHelperWiringTests`。

### 不在场身份 · 发放给所有隐士（2026-12-23）

- 目标弹窗第 4 项「所有隐士」只在「剧本含疯子 38 + 隐士 174 且场上有真身 174 的隐士」时出现（`BOTC_BluffHermitBtnOn()`），其余情况隐藏；点击走 `BOTC_BluffSendToAllHermits()`，按 `BOTC_SeatTrueRole(q) == 174` 收集目标，悟道者 / 提线木偶的假隐士不算。
- 3 个身份的校验、文案、去重与「最新一份覆盖旧的」沿用 `BOTC_BluffGiveTo()`；空位口径与其它发送端一致（至少 1 个身份）。
- 覆盖见 `tools/tests/test_bluff_hermit_target.py` 与 `tools/tests/test_bluff_roll.py`。

### 书生

- 书生不进入普通唤醒链；只有带激活 token 171 的恶魔在夜序 70 触发一次额外行动，行动后或来源当晚中毒、醉酒时移回该能力者，黎明不清除。
- 书生首夜顺位 20 的告知属于被动步骤，不得因此把书生角色加入普通唤醒位。
- 书生的 token 171 在游戏结束或对应能力者换身份、离场时按来源独立清除；能力者死亡后仍保留能力和标记，恶魔仍能猜测他。token 172 的死亡不得改为恶魔攻击。

### 狐媚娘

- 狐媚娘首夜顺位 45 选择一名玩家；能力失效时不泄露信息，恢复后自动补发。
- 狐媚娘因处决死亡后的下一夜顺位 35，将仍为善良的受选者改为邪恶并移除魅惑标记。
- 非处决死亡、来源离场或新局必须清除狐媚娘的魅惑状态。

### 洗脑师（66）与狐媚娘（153）· 疯子目标二次确认（2026-12-21）

- 只有这两个角色、且目标真身为疯子 38（`BOTC_SeatTrueRole()`）才弹 `BOTC_JudgeAsk(35)`；表面是疯子但真身是酒鬼 / 提线木偶 / 悟道者的不弹，其他角色与普通目标也不弹。
- 说书人确认 → 恢复这一次选择并重入 `BOTC_SkillConfirmCore()`，洗脑 / 魅惑照原逻辑结算（含中毒 / 酒鬼失效分支与洗脑师 × 恶魔目标那条既有判定）。
- 说书人取消 → 本次不生效、不消耗能力，清掉目标（洗脑师连角色槽一起清）后由 `BOTC_SkillOpen()` 重新打开选择面板，不叠加第二个面板。
- 面板文案写明「目标是疯子，是否确认」且只发给说书人；玩家侧只收到「说书人不同意这次选择」，不得出现「疯子」字样。
- 等待确认期间玩家重复点确认直接忽略；重复点面板按钮只结算一次（`g_lunAskOn` 先清再分支）。
- 换座（发起人或目标）、换说书人、切阶段、第二局都调用 `BOTC_LunaticAskClose()`，不残留 `g_lunAskOn` / `g_lunAskSeat` / `g_lunAskTarget` / `g_lunAskPass`。

### 饕餮

- 饕餮使用紧凑确认面板，但通过正常点击圆桌座位选目标：`g_roleTargets[154] = 1` 只是启用主动技能的哨兵值，不得改回三目标槽或十二行长按钮。所选目标角色类型有重复时无人死亡；否则按点击顺序逐一经过 `BOTC_DemonStrike()`，并使用专属 token 175「死亡（饕餮）」。选择时必须触发莽夫、悟道者等正常目标选择联动。

### 酿酒师

- 选择镇民角色后，预写面板的字段、选项和校验必须与该角色给说书人的原面板一致；角色 `0`、未选哨兵 `-1`、小精灵的 1-based 角色值不得混淆，也不能把脚本真实答案或说书人辅助内容发给酿酒师。
- 目标角色当夜唤醒并打开原面板后，先询问是否使用预写。【使用预写】只恢复结构化内容，仍须由说书人核对、修改并点击原确认或答案按钮，完整经过原校验、token、数学家核对和私聊发送；【自行填写】、否、X 只恢复原面板，不得再次调用 `BOTC_WakeApply()` 或自动发送。
- 筑梦师、贵族、小精灵、修行者、店小二、阴阳师等非普通四输入框面板要分别验收。店小二采用预写后只走双座位发送，不得被当前醉酒 / 熟客标记覆盖。炼金术士（95）不再提供预写：能力改成配板阶段定死、首夜第 7 位只告知本人，说书人面板（原模式 21）已删除，因此 `BOTC_BrewerRoleAllowed()` 不列 95。
- 预写记录在未被消费前跨夜保留：对应角色之后哪一夜唤醒并打开原面板都可询问使用，不再要求同一夜；没有被询问、目标死亡 / 离场 / 失去 172 能力或换座后不得采用旧记录。记录仍按逻辑座位和物理来源隔离并可连续询问；天亮只清 `g_brewRecOffered` 与询问框（`BOTC_BrewerRecNightReset()`），点否 / X 不消费、同一夜不重复弹窗，只有点【使用预写】才清掉这一次的记录；收回唤醒、身份变化、换座照旧清理，整份清空只发生在 `BOTC_Deal()` 换局与 `BOTC_GrimInitData()` 新图，重复刷新原面板也不得重复弹询问或盖回询问框。

### 梼杌（167）

- `BOTC_TaowuMinionNoAbility()` 把红唇女郎（19）/ 主谋（42）/ 镜像双子（64）视作「不具有能力」；`BOTC_TaowuCanSacrifice()` 与 `BOTC_TaowuExecPick()` 都不得把这三者当作可献祭的爪牙，其余存活且有能力的爪牙照旧。

### 掮客、钦天监与狸猫（2026-12-24）

- 掮客（159）`BOTC_BrokerSelect()` 的角色范围按 `BOTC_RoleIdValid()` 判定，隐士（174）/ 公主（179）/ 自定义角色（301+）都能正常形成熟客，不得写死 `> 172`。
- 钦天监（165）`BOTC_QinDist()` / `BOTC_QinAdjEvil()` 按 `BOTC_SeatAlign(c) >= 1` 统计「最近邪恶」，与 `BOTC_WudPickerEvil()` 同口径；不得改回 `BOTC_SeatTeam(c) >= 2` 只看真身阵营。
- 狸猫（170）`g_limaoTarget` 每夜由 `BOTC_NightSkillReset()` 清空，某夜没选人时上一夜目标不得在下一夜误触发交换。

### 酒保（160）

- 随机抽取保留：`BOTC_BartenderSetup()` 仍用 `RandomInt(1, 2)` 在左右两名合法邻座（善良、非旅行者）里选一名，不弹说书人面板。
- 说书人手动改目标（2026-12-24 定稿）：在 token 面板把 196「醉酒（酒保）」挪到另一名合法邻座 → `BOTC_BartenderSync()` 以 196 的实际位置为准，走 `BOTC_BartenderApply()` 同步 `g_bartenderDrunk`、触发与魔典展示；撤掉 196 → 只清醉酒目标（私聊说明）、保留酒保座位，不重新随机；放到非邻座、非善良 / 旅行者座位或多出来的 196 会被 `BOTC_BartenderManualSeat()` 静默撤掉。酒保非处决死亡、中毒 / 醉酒 / 失去能力时仍按原逻辑清掉。

### 理发师（62）

- 硬校验（2026-12-24 定稿）：`BOTC_BarberSwap()` 在拿到双方真身后先调 `BOTC_BarberSwapAllowed(p, a, b, ra, rb)`，除被唤醒的恶魔 `p` 本人外，另一方是真身恶魔（`BOTC_RoleTeam(ra/rb) == 3`）时拒绝交换、提示「不能与另一名恶魔互换」，不写身份、不消耗当晚理发。
- 多恶魔场景由说书人手动选择：`BOTC_BarberOpen()` 统计存活、非疯子的恶魔数，`> 1` 时只保留「今晚理发」标记并私聊提示，不自动打开第一只恶魔的交换面板；说书人手动唤醒要交换的那只后，`BOTC_SkillOpen()` 的理发师兜底补记 `g_barberFrom` 并打开两目标面板。单恶魔仍由 `BOTC_FindDemon()` 自动打开。

### 白天咨询（54 博学者 / 57 艺术家 / 79 渔夫）

- 三个角色都由玩家在白天主动私聊说书人发动、说书人手动裁断，脚本不做任何自动化：不发 token、不记内部「已用」标记、不加 UI 入口、不接白天咨询面板；原白天咨询判定函数（旧名 `BOTC_RpDayRole`）已删除，脚本中不得再出现该函数或调用。
- 每局限一次（博学者为每个白天）由说书人自行把关；中毒 / 醉酒只影响说书人给出的内容，不改变发起流程。
- token 69「失去能力（艺术家）」/ 100「失去能力（渔夫）」不参与白天咨询，只作为借能力用掉的通用记账槽保留在 `BOTC_TokGoneWithSource()` 的清理名单里；不要为了「已用」去写这两枚 token，否则会顶掉哲学家 / 食人族借到同一能力后的独立记账。

### 混沌（121）

- 全体善良中毒（token 138）只认「本轮攻击真的杀死了目标」：`BOTC_SkillConfirmCore` 必须在 `BOTC_DemonStrike()` 之前记下目标是否已死（`hdBefore`），再交给 `BOTC_HunDunCheck()` 判定；不得只按出刀后的 `BOTC_SeatDead()` 结果判定。
- 攻击一名已经死亡的邻近镇民时，`BOTC_DemonStrike()` 会直接跳过该刀，此时不得触发中毒，也不得因此覆盖说书人已有的 token。
- 目标被僧侣 / 士兵 / 免死 token / 镇长替死拦下，或僵怖首次假死时，按「这一刀没有造成死亡」处理，不触发中毒。
- 正常击杀邻近镇民仍打 token 138 到下个黄昏，由 `BOTC_HunDunClear()` 清除；混沌死亡 / 离场与第二局都不得残留。
- 中毒按当前阵营实时重算（2026-12-24）：角色页【角色简介】「转变为善良阵营立即中毒，转变为邪恶阵营立即解除中毒」；
  `BOTC_SeatIsPoisoned` 里 138 只在 `BOTC_SeatAlign(q) == 0` 时算中毒，138 不得再和 80 / 81 一起无条件返回；
  效果是否仍在看场上是否还有人带 138，覆盖 `tools/tests/test_chaos_align_poison.py`。

### 角色审计 P0（2026-12-24）

- 管家（13）投票：主人没投票 / 撤票时，管家的票**仍然统计有效**，`BOTC_VoteSet` 不得把 `g_vote[p]` 改成弃权；
  闭眼投票（街头风琴手）才由 `BOTC_ButlerVoteCounts` 按主人票决定是否计票。覆盖 `tools/tests/test_butler_vote_stays.py`。
- 亡骨魔（69）× 主谋（42）：亡骨魔死亡 / 离场时，被它杀死的主谋仍保留「保留能力」79 与被动胜利能力；
  `BOTC_SourceGoneCleanup` 扫到 79 且持有者真身是主谋时跳过清理，81「中毒（亡骨魔）」仍随来源收掉。
  死亡主谋带 79 时 `BOTC_CheckWin` 的加时一夜一天分支必须能触发。覆盖 `tools/tests/test_vigormortis_mastermind.py`。
- 鸩（124）选中自己：只中毒（144）不死亡，次数照常消耗；选中其他在场镇民才中毒并死亡。覆盖 `tools/tests/test_dross_self_pick.py`。
- 小精灵（91）：中毒 / 醉酒 / 提线木偶时仍照常记录 `g_pixieRoleBy` / `g_pixieSeatBy` 并打「疯狂（小精灵）」116，
  只在私聊提示这次信息可以为假。覆盖 `tools/tests/test_pixie_impaired_mark.py`。
- 戏子（改）（169）：本人死亡不解除其他善良玩家的 217；只有中途退出（`BOTC_TargetLeft`）或身份被换走才清。覆盖 `tools/tests/test_actor_death_drunk.py`。
- 哈迪寂亚（87）：「三人都存活」按选择结算后的实际存活判，选「死去」但被 `BOTC_DeathBlocker` 挡住的玩家计入存活，
  并撤掉其 112「选择死」；相克 · 主谋仍按原文「三人都选择存活」判。覆盖 `tools/tests/test_hades_post_resolution_alive.py`。
- 圣洁之魂（89）：初始邪恶基线 = `g_mcTab[g_seatN] + 1`（5～9 人 2、10～12 人 3），再加赏金猎人 / 堤丰之首；
  配板检测 ⑯ 的上限同步为「基线 + 1」，不得再写死 3。覆盖 `tools/tests/test_holy_soul_base_evil.py`。
- 圣洁之魂（89）· 手动改阵营不拦（2026-12-28）：局内说书人把多个座位改成邪恶必须全部生效——
  身份面板「邪恶」勾选（`BOTC_PickAlignToggle`）、选角后写回 15（`BOTC_PickApplyAlign`）、
  手动打「邪恶(15)」（`BOTC_TokToggleAt`）三条入口都不再调 `BOTC_HolySoulBlocks()`；
  同局验证灵言师 / 狐媚娘 / 召唤师 / 赏金猎人 / 逆臣 / 方古 / 革命者共同转邪在名额满时仍被挡下，
  107「禁止邪恶」标记与配板检测 ⑯ 照旧。覆盖 `tools/tests/test_holy_soul_base_evil.py`。

### 邪恶茶会（173）

- 首夜建群成员按说书人真值行的真实角色阵营判定：只有爪牙（2）和恶魔（3）进群，提线木偶（93）排除；不得改读 `BOTC_SeatAlign()`、`g_startEvil` 或「善良(14) / 邪恶(15)」token。
- 被赏金猎人、教派领袖、莽夫、食人魔、灵言师等效果转成邪恶的镇民和外来者不得进群；变脸师（117）临时改写的角色牌不算本人身份，须用 `BOTC_SeatRealRole()` 还原后再判定。
- 互斥条件（小怪宝规则 / 真实小怪宝、罂粟种植者能力者、魔术师能力者、疯子）命中时不建群且不公告；茶会解散、换夜、换局和第二局清理不得残留房间号。

### 小怪宝局判定

- 只有剧本角色池含小怪宝（112）且在场爪牙角色 = 当前人数表基础爪牙 +1（5–9 人 2 名、10–12 人 3 名）时才算小怪宝局：`BOTC_LmSetupOk()` 同时校验 `BOTC_BoardHasRole(112)` 与 `BOTC_LmMinionSlots() == BOTC_LmMinionNeed()`（`BOTC_LmMinionNeed()` = `g_mcTab[g_seatN] + 1`；`BOTC_LmMinionSlots()` 数阵营 2 的座位，手动摆到座位上的 112 / 照看者身上的 134 同样占一个爪牙位）。召唤师（150）在场时 `BOTC_RoleInPlay(150)` 直接把 `BOTC_LmSetupOk()` 判假，即使爪牙数量刚好 +1 也不按小怪宝局处理。
- 不满足时不得判定为小怪宝局：`BOTC_LmDetectNoDemon()` 只私聊说书人可读原因，不设 `g_lmOn`；`BOTC_StartCompCheck()` 以「场上没有恶魔」原因进入确认下发后的配板提醒（2026-12-27 起只提醒、不拦截开局），自定义剧本（板 7）也只保留这一条。
- 随机配板抽到小怪宝（`demonPick == 112`）时，`g_lmOn` 按「基础爪牙 + 恶魔那一格 = 基础爪牙 +1」预先标记；爪牙数量不符时由确认下发后的配板提醒给出当前爪牙数量。
- 召唤师（150）等待召唤、无神论者（83）在场、说书人手动把爪牙改成普通恶魔（`BOTC_SetSeatRole` 退出小怪宝状态）都不得被这条判定误拦。

### 毕业考试（18）内置板

- `BOTC_BoardValid(18)` 为真，选板页「民间剧本」第 10 格（slot 9）可点；`BOTC_BoardRemapLegacy(18)` 返回 18（旧 18 不再映射到 101），`200` 仍映射到 101。
- 角色池 25 个：镇民 13 / 外来者 4 / 爪牙 4 / 恶魔 4；`解密大师` 用内置 `109 解谜大师`，不出现别名。
- 封面 `botc_board_byks.dds` 为 256×256 未压缩 BGRA、262272 字节。
- 本板【唤醒下一个】与【手动唤醒】都只提示并拒绝：两条系统提醒都让说书人改用【发起私聊】选人；`BOTC_WakeManualAt()` / `BOTC_WakeApply()` 在本板不写 `g_awake` / `g_wokeTonight`、不开面板、不发信息、不建私聊；换到其他板或新开一局后唤醒恢复。
- 本板所有死亡触发能力的自动化都关掉：月之子 / 呆瓜死亡选择、心上人、理发师、帽匠、贤者、农夫、报丧女妖、瘟疫医生、罂粟种植者不得弹面板、不得自动结算，也不得向说书人私聊播报「【毕业考试】… 的死亡触发能力 …」（逐条与汇总句都不得出现，2026-12-25 起全静默）；`BOTC_BoardManualOnly()` 闸门必须仍排在自动化调用之前。其他板子必须仍走原分支并保留原有角色播报（如 `BOTC_DeathChoiceStart()` 照常弹面板、`BOTC_SweetDeath()` 照常提示醉酒选人）。
- 本板白天【声称 / 猜测】与死后条目**入口保留、只停自动判定**（2026-12-26）：存活玩家与已公开死亡的玩家都点同一个【声称/猜测】按钮、开同一个面板，正常选身份 → 点头像选座位 → 公聊声称；冷却、每日次数、按钮可见性、座位号与死亡状态校验一律照常。只有各入口末尾的自动判定被 `BOTC_ClaimManualSkip()`（内部 `BOTC_BoardManualOnly()`）静默跳过：不自动结算、不自动判胜、不发 token、不给结果（猎手判定框、精神病患者驳回询问与结算、月之子 / 呆瓜的死亡选择结算、猜书生 / 猜醉酒 / 猜落难 / 戏法师 / 炼金术士 / 杂耍艺人 / 维齐尔的自动统计、哥布林自动判胜、异教领袖 20 秒全员投票都不出现），并给说书人一条私聊「…（本剧本需手动处理）」。`BOTC_PickChoose()` 的 mode 3 不再按板号提前收口，`BOTC_DeclareClick()` 不提前 return；旧的「只发公聊声明」函数 `BOTC_ClaimManualDeclare` 已整块删除，只剩 `BOTC_ClaimManualSkip()` 一道闸门。其他板子照常走原来的猎手 / 造谣者 / 月之子等完整分支（弹判定、自动结算）。用例见 `tools/tests/test_graduation_claim_manual.py`。
- 声称面板**单入口 / 单面板**（2026-12-26）：删除独立【死后声称】入口（`g_dclaimBtn`）与独立面板（`g_dcSlotBtn[0..5]` / `g_dcSlotRole` / 旧的 `BOTC_DClaim*` 一组函数）；月之子 / 呆瓜 / 带保留能力标记的精神病患者 / 猜落难 / 想要死亡并入 `BOTC_DeclareOpen()` 的同一个面板，按公开生死状态（`BOTC_PublicDead()` = `g_deadShown`）决定这一次列哪些条目。`BOTC_DeclareRender()` 只写 `g_declareBtn` 一个句柄，不再按生死切换整套面板；`BOTC_PickChoose()` 的死后条目统一先走 `BOTC_DeathClaimEntryOK()`：公开死亡才放行，已死但未公开宣布 / 仍存活各自给明确提示。回归脚本：`tools/tests/test_graduation_claim_entry.py`。
- 声称 / 猜测入口**白天常驻 + 点击提示、夜间整段隐藏**（2026-12-26）：① 默认只列本剧本实际存在的角色；失忆者（73）在场或自定义剧本（板 7）时 `amne` 为真，全部入口都列。② 白天阶段（提名 / 投票 / 小提琴手讨论期）、状态（已死亡）、冷却（15 秒）、每日与每局次数一律**不再隐藏入口**，点击时由 `BOTC_PickChoose()` 的 mode 3 分支、`BOTC_DamselClick()`、`BOTC_GuessRoleOpen()`、`BOTC_VizierClaim()`、`BOTC_DWOpenSelf()` 给出原因。③ 夜间整段隐藏`g_declareBtn`：魔典上【声称 / 猜测】与【手动唤醒】是同一个矩形，夜间说书人那一格要摆【手动唤醒】；对局未开始与选座模式（`BOTC_PmPickApply()`）同样收起。④ 全脚本只有一个声称入口 `g_declareBtn` 和一个面板 `BOTC_DeclareOpen()`：已公开死亡的玩家点同一个按钮，面板改列死后条目；独立【死后声称】按钮 / 面板（`g_dclaimBtn` / `BOTC_DClaim*`）已全部删除。死后条目同样只按剧本角色列出，精神病患者（84）缺亡骨魔保留能力 token 79 时在点击时提示。回归脚本：`tools/tests/test_claim_buttons_visible.py`。
- 本板锁定自动胜负：`BOTC_ShowWin()` 在 `g_manualWin` 为假时**静默拦下**（2026-12-25 起不再播 kind 11 逐次提醒，`g_winLocked` 不参与，避免连说书人自己的【宣布胜负】一起挡掉）；「本局胜负必须由说书人手动宣布」与称号获取、本剧本纯手动三条一起，改由**进入剧本**（取名结束 / 跳过取名 → `BOTC_EnterScript()` → `BOTC_GraduationIntroHints()`）私聊说书人各一次，正式入夜不再补发；一局只发一次（`g_gradIntroHinted`），重开 / 重新进入剧本由 `BOTC_BoardOpen()` 清回假，换局 / 取消正式开始由 `BOTC_ResetGameVars()`、新图由 `BOTC_GrimInitData()` 清零。说书人手动宣布善良胜 / 邪恶胜 / 平局照常封盘。用例见 `tools/tests/test_graduation_intro_hints.py`。
- 本板进入剧本的三条提示（2026-12-25）：`BOTC_GraduationIntroHints()` 只按 `BOTC_BoardManualOnly()`（`g_board == 18`）放行，三条都只走 `BOTC_PmStore(g_teller, ...)`（说书人私聊，不进公聊、不进字幕）：① 称号获取（12 名真人 / 全程不开启传奇奇遇 / 第 3 天及以后封盘存活 ≤ 3 / 手动宣布胜利 / ≥ 6 人打 5 分，骗人精要先在【添加传奇角色】关掉）；② 胜负必须手动宣布；③ 本剧本为纯手动说书（不自动唤醒 / 不弹判定与结算面板 / 不自动分配 token / 局内说书人工具面板不可用，改用【发起私聊】）。选板页 `BOTC_BoardSelect()` 不再弹称号本地提示，避免同一条出现两次；其它剧本进入剧本时一条都不发。正式入夜残留的板 18 专属提示只剩 `BOTC_TitleGameBegin()` 的三条「不具备称号资格」说明（依赖开局快照，本批未改动）。
- 本板不自动分配 token（2026-12-25）：`BOTC_OpeningMarkSync()`（占卜师干扰项 6 / 半兽人失足 127 / 解谜大师醉酒 129 / 水手·痢蛭·茶艺师·弄臣·酒保·暴风捕手·涡流·隐士常驻标记）、`BOTC_FirstNightMarkerSetup()` 的三段被动标记（落难少女中毒 7 / 村夫醉酒 126 / 暴风捕手免死 133 / 占卜师假干扰项 6）、开局那一刻的 `BOTC_NoDashiiSync()`（中毒 80）/ `BOTC_DxeSetup()`（熟客 135 / 醉酒 136）和 `BOTC_ActorSync()`（醉酒 217）在本板都不执行、不播报，全部改由说书人手动放；其它剧本照旧。「开局前阵营 token 已改变」提醒只是转述说书人自己打过的 token，保留。
- 本板不发「首夜不在场身份」汇总提醒（`BOTC_BluffFirstNightReminder()` 直接返回）；弹窗 `BOTC_BuildBluffAsk()` 与【发送】（`BOTC_BluffSendStart()` / `BOTC_BluffSendToDemons()` / `BOTC_BluffAskSend()`）的实际发放流程一行未改，仍然照旧发放。
- 本板夜间夜序提醒（`BOTC_WakeListHint()` 与非唤醒节点 `BOTC_WakeHintNonWakeNodes()`）整段不发说书人私聊；其他剧本照常逐条发。
- 本板点说书人自己的座位只提示「无法使用技能」，不打开使用技能面板、不给座位 1 赋临时角色（`BOTC_TellerCastOpen()` / `BOTC_TellerCastRole()`）。
- 本板局内说书人工具**入口级关闭**（2026-12-25 收紧）：点【说书人工具】由 `BOTC_SpecOpen()` 第一句直接拒绝，只提示「本剧本不使用说书人工具，请手动处理。」，不摊开面板、不进入收件人 / 等待状态；面板的其余还原点（`BOTC_SpecSeatShow()` / `BOTC_PickChoose()` / `BOTC_TellerPickBack()`）都是入口下游，在本板不可达。按钮级兜底 `BOTC_ToolPanelBlocked()` 仍挂在 `BOTC_ClickDo()` 顶部（排在 `BOTC_ClickPanelShared()` 与提名 / 自由两段分发之前），拦【自定义文本】【玩家号 + 身份】【发送互认】【快捷发送互认】【赋予能力】【伪造魔典】【锁定胜负】【添加传奇角色（可中途添加）】【博学小助手】【全体指认】与【发送特定信息】子模式的身份卡 /【清空全部】/【发送给他】，点下去只提示同一句、不改 `g_specMode` / `g_grantOn` / `g_winLocked` 等任何状态；入口 `g_specBtn` **不得**再留在兜底拦截里（入口已源头拒绝，留着就是走不到的死判断），面板【关闭】必须照常可用，入口按钮照常显示且点击有反馈。其它 12 块板（0 / 1 / 2 / 7 / 11 / 13 / 17 / 19 / 20 / 21 / 101 / 150）点同一批按钮必须完全照旧；赛前【添加传奇/奇遇角色】浮钮、选剧本页、手动配板 / 随机配板、【游戏正式开始】与【宣布胜负】面板不受影响。用例见 `tools/tests/test_board18_no_teller_tools.py`。
- 本板赛前传奇面板只列骗人精（2026-12-25）：赛前【添加传奇/奇遇角色】面板在板 18 必须只有 182，天使 177 / 革命者 178 / 邪恶茶会 173 不出现（`BOTC_LegListRole()` 过滤）；`g_boardLegacy` 数据表不得改动（称号侧仍按数据表判定），182 仍可在赛前关掉。局内点传奇行一律拒绝并提示「【毕业考试】本剧本的传奇角色只能开局前设定，局内不能中途加入或取消。」，已在场的 182 也关不掉；该闸门必须排在天使 / 革命者 / 小提琴手三条专用分支之前。用例见 `tools/tests/test_legend_panel_rules.py`。
- 本板不提供随机配板：魔典【随机配板】（`BOTC_Deal()`）与手动配板面板的【随机选择】（`BOTC_RsRandom()`）只给提示「不提供随机配板，请逐个角色打勾后【发给座位】」；手动打勾 `BOTC_RsToggle()`、`BOTC_RsApply()`、【确认发放】`BOTC_ConfirmDeal()` 必须照常可用。
- 本板不做配板检测：`BOTC_StartCompCheck()` 直接返回空串（召唤师×恶魔、配比、重复角色、认知偏差、提线木偶、堤丰之首、卡扎力、小怪宝都不报），`BOTC_StartCompRemind()` 的克星互斥段被 `BOTC_BoardManualOnly()` 跳过；只保留「每个座位都要有身份」（本板提示不说【随机配板】）与「必须先点【确认发放】」两条必要步骤。其他剧本（含板 7 的小怪宝放行、召唤师×恶魔提醒）保持原样。
- 以上限制全部由 `BOTC_BoardManualOnly()` 按 `g_board == 18` 实时判定，提醒去重表 `g_manualHint` 由 `BOTC_GrimInitData()` 清零，没有会残留的独立开关。其他板子的手动唤醒必须仍走原 `BOTC_WakeApply()` 完整分支（含内置角色面板与信息位自动统计）。
- 召唤师（150）按普通爪牙参与随机配板、抽到后仍按无恶魔局把初始恶魔替换为镇民，且不得被 `BOTC_LmSetupOk()` 判成小怪宝局；随机配板里召唤师只有 5% 概率被抽到，不会被抽成恶魔，爪牙数量不变；小怪宝 +1 爪牙、方古 +1 外来者、亡骨魔 −1 外来者仍按既有引擎结算。

### 小怪宝恶人频道

- 建群成员只收真实身份为爪牙（阵营 2）的玩家：恶魔、镇民、外来者一律不进频道；不得改读 `g_startEvil`、`BOTC_SeatAlign()` 或「善良(14) / 邪恶(15)」token。
- 小怪宝照看者身上的 134「是恶魔（小怪宝）」只是覆盖：按魔典原本角色重判，爪牙照看者保留在频道里，镇民 / 外来者照看者不得进群；提线木偶（93）仍排除（与互认 / 帽匠 / 邪恶茶会同一口径）。
- 每次走到小怪宝夜序位重开频道时按当时真实身份重新收集：新变成爪牙的座位自动补进，失去爪牙身份的座位不再收集；1 分钟提醒只发给当前频道成员及说书人。
- 换人（`BOTC_LmCarryApply()` 挪 token 134）在频道建立之后执行，不得因此把新照看者拉进频道或让旧照看者残留；频道解散、换夜、换局和第二局清理不得残留房间号。

### 小怪宝照看者告知

- 正式开局前禁止手动打 134「是恶魔（小怪宝）」：`BOTC_TokToggleAt()` 入口在 `g_started` 为假时直接拒绝，不写 token、不改 `g_lmSeat`，只给说书人一条「正式开局前不能放小怪宝标记」提示；此时私聊频道仍可用，提示只进说书人私聊。
- 局中切回选板 / 取名页（`BOTC_PmOff()` 为真）同样拒绝打 134，不能落到「只记账 / 不私聊」；这两类页面私聊会降级成 `BOTC_PubAnnounce`，提示只走说书人本人的 `UIDisplayMessage` 提示条，不发任何玩家可见信息。进入正式对局且不在选板 / 取名页时，手动打 134 正常生效并私聊照看者本人。
- 入殓师接手、舞蛇人交换导致 134 挪位、召唤师把 112 召唤到某人身上三条路径，除挪 token / 改 `g_lmSeat` 外都要通过 `BOTC_LmCarryNotice()` 私聊新照看者一次；文案与 `BOTC_LmCarryApply()` 一致，私聊频道关闭时不发。
- 局前白名单额外放行「是隐士」179（2026-12-19）：随机配板页面（选板页 `g_boardOpen`）与正式开局前的配板阶段，说书人可以在 token 面板 / 圆桌给座位 2..13 打上或撤掉 179；白名单仍是 8 / 49 / 118 / 140 / 220 / 14 / 15 + 179，其余常驻标记照旧提示「游戏正式开始前只能标记认知偏差、天使的「庇护」、阵营（善良 / 邪恶）和「是隐士」」，134 的局前拒绝一字不动。打上 179 只让 `BOTC_SeatTrueRole()` 读回 174（善良外来者），不改 `g_mark` / `g_boardRole` / `g_hermitMinus` / `g_hermitBelieveRole`，也不替说书人设认知偏差；提示走 `BOTC_PmOff()` 分支：私聊可用进说书人私聊，选板 / 取名页只弹说书人本地提示条，任何情况都不进 `BOTC_PubAnnounce` 公聊。用例见 `tools/tests/test_hermit_token_pregame.py`。

### 小怪宝 × 提线木偶

- 只搬 token、不动座位：`BOTC_MarionetteSeatAlign()` 不再调用换座（`BOTC_MarionetteSwap` / `BOTC_MarionetteCanSwap` 已删除），玩家座位、`g_mark` 镜像行都不改，只把「是提线木偶」118 从原座位挪到接手者身上。2026-12-23 起这次搬 token 不再给说书人写「已由 X 挪到 Y」的提示（搬不动时的「已经相邻」/「没有可接手玩家」两条提示保留），逻辑不变。
- 锚点：普通局取 `BOTC_FindDemon()`；小怪宝局取当前带宝者（`g_lmSeat`，其次 `BOTC_SeatOfRole(112)`，即带 134 的座位），不得退回 `BOTC_SeatOfRole(111)`（堤丰之首）。
- 接手者由 `BOTC_MarionetteTakerOk()` 判定：锚点环上先 `+1` 再 `-1` 找一名**善良**（镇民 / 外来者）活人，跳过已死座位与已带认知 token（8 / 49 / 70 / 97 / 118）的座位；两侧都没有时只私聊说书人「请手动把标记挪到恶魔邻座的善良玩家身上」，不搬。
- 搬法：`BOTC_MarionetteMove()` 撤原座位 118、给接手者 118。接手者真身变 93、认知仍是他原来的善良角色（不另抽假身份）；原座位撤掉 118 后回退成镜像行上那个「不在场」善良角色，不会与场上重复。红鲱鱼重算，说书人魔典重绘，游戏中还要刷新两名当事人的本人魔典。
- 时机：普通局在发牌结束（`BOTC_MarionetteSync()`）一次；小怪宝局在首夜带宝者确认后（`BOTC_LmCarryApply()` 或手动打 134 → `BOTC_LmMarionetteOnce()`）一次。两者共用 `g_marionetteAligned`，锚点还没出现时不计入；落地后换带宝者 / 角色变化都不再搬。
- 告知：搬完之后才 `BOTC_SendMarionetteToDemons()`，带宝者看到的是新座位；`g_marionetteSent` 继续防重复，首夜第 19 位已发过就跳过。
- 开局配板检测第 ⑦ 条：小怪宝局取不到锚点时不得静默，场上有提线木偶就给说书人「带宝者确定后自动处理」提示；普通局仍按真恶魔硬校验，不通过写进确认下发后的配板提醒（2026-12-27 起不拦截开局）。
- 换局 / 第二局：`BOTC_ResetGameVars()` 必须清 `g_marionetteAligned`，否则下一局不会再处理。

### 提线木偶 · 暂不落位（召唤师局 / 小怪宝局，2026-12-23）

- 配板抽到提线木偶、并且本局是召唤师局（`BOTC_SummonerSeat()` 或真身 150 在场）或小怪宝局（`g_lmOn`）时，`BOTC_MarionetteSync()` 先走 `BOTC_MarionetteHoldNow()`：把「是提线木偶」118 从抽到的那一格收回来，只留 `BOTC_MarionetteRoleSync()` 选好的那张「以为自己是」的善良卡，并给说书人一条 `BOTC_NoticeKeep` 提醒（木偶暂不落位、恶魔首次出现时落到邻座）。其他局 `BOTC_MarionetteDeferOn()` 为 false，配板行为与之前完全一致。
- 待落位状态记在 `g_marionettePending` / `g_marionettePendingSeat` / `g_marionettePendingRole`：`BOTC_MarionetteSeatAlign()` 看到这套状态时直接把它当成第一次落位——锚点还没出现（还没有真恶魔 / 还没确定带宝者）就继续等，锚点出现后沿用原有「先 +1 再 -1」的 `BOTC_MarionetteTakerOk()` / `BOTC_MarionetteMove()` 规则落到邻座善良玩家身上；抽到木偶那一格本来就在恶魔旁边时落在原位。两侧都没有可接手座位时只私聊说书人「请手动把标记放到恶魔邻座的善良玩家身上」。落位完成后三个状态清零，`g_marionetteAligned` 置真。
- 说书人在待落位期间改了那一格的牌（`g_mark` 不再等于 `g_marionettePendingRole`）→ 视为木偶被撤掉：不再替他落位，状态清零，也不占「整局只做一次」。
- 锚点落地路径不变：召唤师成功召唤恶魔后（`BOTC_SummonerSummon()` 末尾）与首夜带宝者确认后（`BOTC_LmCarryApply()` / 手动打 134 → `BOTC_LmMarionetteOnce()`）都会调 `BOTC_MarionetteSeatAlign()`；带宝者晚到第二夜以后也能补一次（`BOTC_LmMarionetteOnce()` 的首夜限制只作用于已经落位的常规路径）。
- 开局配板检测：`BOTC_StartCompCheck()` 的那圈统计把待落位座位按一名爪牙计入 `mn` / `evilN`，否则小怪宝局的爪牙数（⑫）与外来者上限会少算一名；`BOTC_MarionetteFakeIs()` 也把这一格当木偶读假身份，巡山人 / 气球驾驶员的设置调整校验才对得上。首夜第 19 位的 `BOTC_SendMarionetteToDemons()` 在待落位时改说「暂不落位」，不再谎报「本局没有提线木偶」。
- 换局 / 第二局：`BOTC_ResetGameVars()` 必须清 `g_marionettePending` / `g_marionettePendingSeat` / `g_marionettePendingRole`。用例见 `tools/tests/test_marionette_defer.py`。

### 革命者

- 已公开配对的两人在公聊、提名和夜晚可直接互相申请私聊，也可申请加入对方所在的二人房；必须分别验证同意、拒绝、15 秒超时、冷却、忙状态、屏蔽、人数上限、成员预审批、房主审批和最终入房复查。第三人的申请不能借革命者例外绕过阶段。
- 房内只有两名同伴，或两名同伴加说书人时，发言、魔典发送和已有邀请接受可走专属例外；说书人可按原规则参与。第三名非说书人加入或被强制拉入后，阶段例外立即消失；说书人夜间退出后，纯二人房可保留，普通三人房仍解散。
- 公聊 / 提名且 `g_pmVisOn == false` 时，外部玩家只看到「革命者房间」；`g_pmVisOn == true` 时显示真名，夜晚无论开关都隐藏。成员和说书人始终可见，说书人在房时仍优先显示 blindEntry。阶段切换必须解散革命者旧房，说书人是房主也不保留；换座、退出和第二局后不得沿用上一对的判定。
- 单独改变一名同伴阵营时，弹窗只能选择取消或两人共同变化：取消必须把两人都恢复为 `g_revAlign` 的旧共同阵营，共同变化必须同时写两人并更新快照，不得只刷新被改者的 Raw 后默认接受。
- 旧共同善良、目标邪恶时核对圣洁之魂剩余名额：不足则在检测或点击共同转邪时强制取消并恢复两人共同善良；同拍两人同时转邪、模式 2/3 共同阵营按钮、共同换牌及其他 `g_revAlign` 更新路径均不能绕过多人容量。名额足够、目标善良、旧共同邪恶和尚未正式开始的情况分别验证。

### 无神论者（83）· 强制不中毒 / 不醉酒（2026-12-20）

- 在场且存活的无神论者被打上任何一枚毒醉 token（中毒 7 / 63 / 80 / 81 / 85 / 96 / 120 / 138 / 169 / 178 / 198；醉酒 24 / 53 / 54 / 55 / 59 / 60 / 61 / 62 / 82 / 90 / 126 / 129 / 136 / 142 / 144 / 164 / 196 / 217）时，`BOTC_SeatIsDrunk` / `BOTC_SeatIsPoisoned` 必须仍然返回 false，`BOTC_SeatImpaired` 也是 false，`BOTC_AtheistOn()` 保持为真 → `BOTC_CheckWin()` 的「无存活恶魔 → 善良胜」不得触发。
- **前提是场上没有存活恶魔**：`BOTC_DemonAliveOn()` 为真（含麻脸巫婆 / 召唤师中途造出的恶魔、小怪宝照看者、181 暴乱、自定义 / DLC 恶魔）时免疫不生效 —— 同样的毒醉 token 必须让无神论者真的中毒 / 醉酒、能力失效，手动放 token 不再被拦、也不再发「自动取消」提示，行为和加这条守卫之前完全一致。恶魔一死（`BOTC_SettledDead` 为真）/ 一离开，免疫立即恢复；同一局内反复出现 / 消失都必须跟着变，不得缓存。
- 同样的 token 落在任何其他存活玩家身上必须照旧生效（含哲学家 / 心上人 / 酒保 / 店小二那几份），不得因为这条守卫变成全员免疫。
- 说书人在 token 面板 / 圆桌手动给无神论者打毒醉 token：`BOTC_AtheistBlockTokAdd()` 拦在写入之前，token 不得出现，说书人收到一条「已按说书人打破规则自动取消」的提示；撤掉已有的同类 token 不受影响，玩家自己那份魔典上的私人标记也不受影响。
- 自动来源（侍臣 / 旅店老板 / 吟游诗人 / 解谜大师 / 水手 / 心上人 / 诺-达鲺 / 店小二等）落在无神论者身上时，0.5 秒 tick 的 `BOTC_AtheistImpairSync()` 只提示一次；同一夜重复施加（多次黄昏 / 多次确认）不得刷屏，下一夜可以再提示一次。自动来源写的 token 保留原样（那是各自的记账），但任何效果都不生效。
- 死亡后不再保护：红叉或死亡 token 亮起后，同样的毒醉标记恢复生效，提示也停止。复活后按「在场且存活」重新保护。
- 中途变成无神论者（麻脸巫婆改造 / 说书人改身份 / 理发师交换）：`BOTC_SetSeatRole()` 在 `BOTC_SeatStateSync()` 之后调 `BOTC_AtheistImpairPurge()`，他身上已有的毒醉标记被清掉并提示说书人一次；非毒醉 token（如 14 / 15 / 70 / 179 / 224）一律不动。
- 提示统一走 `BOTC_AtheistImpairNotice()`（kind 1 自动来源 / 2 手动放 token / 3 变身份清标记），私聊频道关闭的选板页 / 取名页只弹说书人提示条，绝不 `BOTC_PubAnnounce()` 把「有无神论者」播给全场。
- 无神论者其余能力（提名说书人、只剩 2 人时按常规判邪恶胜 / 纯无神论者局不结束、处决说书人的胜负判定）不受这条守卫影响；判断「真无神论者是否在场」的 `BOTC_AtheistTrueSeat()` 仍然以 `BOTC_AbilityWorks()` 为准，被守卫保住的能力自然也算有效。

### 公主（179）

- 首个白天公主本人提名 A、A 当天被处决（死因不限、被免死挡下或已是尸体也算）→ 恶魔座位出现 token 228，当晚 `BOTC_PrincessNoKillNow()` 为真、`BOTC_DemonStrike()` 不落死亡；天亮死亡播报结束后 228 被 `BOTC_PrincessDawnClear()` 移除。
- 非首个白天、提名者不是公主（`g_princessNom[]` 没有这条记录）、没有处决、已触发过、公主已死亡、重复点击处决（`g_execUsedToday`）都不得触发。
- 白天不判中毒 / 醉酒：处决当场照样记账并放 228；当晚由 `BOTC_PrincessNoKillNow()` 取当时状态 —— 白天醉酒、夜里清醒照样拦，白天清醒、夜里醉酒不拦并撤 228（只提示说书人）。
- 公主本人不得收到任何触发提示（`BOTC_PrincessNote()` 只写说书人侧记录）；食人族提名并处决公主、并因此吃到 179 时 `BOTC_PrincessCannTrig()` 直接记当晚免死。
- `BOTC_DemonStrike()` 的公主分支必须在麻脸巫婆候选收集之前；`BOTC_DeathBlocker()` 的公主分支必须在 `ignoreProtect` 之前（恶魔穿透击杀同样被拦），但刺客等 `byDemon == 0` 的非恶魔夜间击杀不得被拦。
- 多名公主 / 多名恶魔：每名恶魔都带 228；其中一名公主死亡只撤她那一份，另一名仍生效时不撤 228、不清 `g_princessNoKill`。
- 公主换身份 / 离场 / 复活 / 换座 / 第二局：首日、触发记账、作用夜、228 和当晚免死都不得残留；复活按地图口径恢复一次性能力并重算首个白天。
- token 228 与通用 224「失去能力」互不影响：不得进入 `BOTC_AbilityLost()` / `BOTC_SkillWorks()` / 限次判定，也不得改 224 的名称或图标。

### 隐士（174）· 认知偏差自动发放与悟道者候选（2026-12-20）

- 触发只看剧本：板子里有酒鬼（14）或疯子（38）时，随机发牌（`BOTC_Deal()`）发到的隐士必须自动打「是隐士」179，并带认知偏差（有酒鬼 → 剧本内镇民；只有疯子 → 剧本内恶魔，`BOTC_HermitCogSync()` 是唯一入口）；手动配板 / 发到座位（`BOTC_RsApply()`）2026-12-24 起改为先弹认知偏差面板由说书人选（见下一节）；固定板 / 说书人手动改身份不经过这两条路，由【游戏正式开始】的 `BOTC_OpeningMarkSync()` 统一补一次（幂等，2026-12-23）。
- 「是隐士」179 自带酒鬼 / 疯子功能（2026-12-23）：剧本存在 14 / 38 且座位带 179 时，`BOTC_HermitCogImpaired()` 让 `BOTC_SeatImpaired()` 为真 —— 该座位拿到的信息可以出错、自身能力（含全部外来者能力）不生效；不再额外打 8 / 49，`BOTC_SeatTrueRole()` 仍读回 174、玩家视角仍显示「以为的角色」。
- 板子里既没有 14 也没有 38：隐士不带认知偏差、不打 179，魔典保持 174；只有 14 时按酒鬼认知，只有 38 时按疯子认知；两者都在时按剧本分流（2026-12-24 起）：21 号板（翻云覆雨）各 50%，其它剧本酒鬼优先。
- 认知卡只在剧本 `g_boardRole` 里取，排除 14 / 38 / 83 / 118 / 174 与 143..146，并优先避开已经发给其他座位的身份；一张都取不到时仍要放 179、魔典保留 174，不得退回剧本外角色。
- 只打 179，不叠「是酒鬼」8 /「是疯子」49，也不改 `g_hermitMinus` / `g_hermitSeeded` 与外来者配比；说书人手动打 / 撤 179 的局前白名单与手动改认知偏差面板都不受影响。
- 魔典上写着 174 但带「是悟道者」140 或「是提线木偶」118 的座位不是真隐士（真身分别是 118 / 93），不得补 179、不得改 `g_hermitSeat`；只有真身确实是 174 的座位才结算认知偏差。
- 提线木偶的假身份是隐士时：`BOTC_SeatTrueRole()` 必须按「是提线木偶」118 读回 93（该分支排在「g_mark 直接写 174」的隐士兜底之前），玩家视角仍显示 174；`BOTC_MarionetteRoleSync()` 的幂等守卫把 174 当作已定假身份，重复配板 / 确认下发不得重掷成别的善良角色。
- 提线木偶的假身份池（`BOTC_MarionetteFakeRole()` 兜底外来者那一层）：剧本含酒鬼（14）或疯子（38）时必须跳过 174（与 `BOTC_WudaoCogHermitOk()` 同口径），只剩隐士可选时返回 -1 并私聊请说书人手选；剧本不含这两张时 174 仍可当假身份。
- 理发师交换（`BOTC_BarberSwap()` → `BOTC_PutCogCover()`）：被换者假身份是 174 时认知整包（魔典卡 + 玩家副本 + 认知 token）必须一起搬过去，173 / 175 以上仍拒绝；174 + 118 搬完真身仍是 93、174 + 140 仍是 118、174 + 179 要写 `g_hermitSeat` / `g_hermitBelieveRole` 并补「是隐士」。
- 幂等：同一座位重复配板 / 重复发牌 / 重复发牌后取消再配不重掷认知卡、不重复打标；先打 179 再点随机配板也不能把认知卡换掉。
- 时机：`BOTC_RsApply()` 里隐士的处理排在悟道者认知外来者抽取之后、`BOTC_GrimResetPerPlayer()` 与 `BOTC_GrimRender()` 之前（2026-12-24 起这条路径改为弹面板，取消即回退普通隐士），【确认下发】时玩家看到的就是「以为的角色」，真身只在说书人魔典（179 读回 174）。
- 换身份 / 离场（`BOTC_SetSeatRole()`）清 179、`g_hermitSeat`、`g_hermitBelieveRole`；第二局（`BOTC_ResetGameVars()`）清空 14×14×256 全部 token 行与隐士记录，换说书人后旧行不得把 179 带进新局。
- 悟道者（118）：剧本含酒鬼 / 疯子时认知外来者候选不含 174（`BOTC_WudaoCogHermitOk()`）；不含时 174 仍可命中，此时 `BOTC_SeatTrueRole()` 必须靠「是悟道者」140 读回 118，不能按 `g_mark = 174` 误读成隐士。其余外来者候选与说书人手选不变，两条自动路径（`BOTC_Deal()` / `BOTC_RsApply()`）过滤口径一致。
- 灯神（176，2026-12-23 / 2026-12-24）：板子带灯神时，`BOTC_LegacyAnnounce()` 在正式开始把 `g_jinxOwner == 176` 且 `BOTC_JinxShown()` 为真的词条逐条播到公聊（板 21 为「灯神 · 隐士 × 酒鬼 / 疯子 / 通用规则」共 3 条，原 155 / 156 重复版已合并）；板子不带灯神或词条里角色不在场 / 不在剧本时不播，同一标题 / 正文不得连播两条。
- 相克表（2026-12-24）：`g_jinxCount = 211`、容量 256，153–155 归属灯神，其余 `g_jinxOwner = -1`；暴乱 181 × 15 / 戏子（改）169 × 21 / 梼杌 167 × 10 / 姑获鸟 168 × 8 / 公主 179 × 2 全部有词条（原版戏子 / 打更人 / 巡察未接入 `g_roleName`，不建条目）。面板仍按 `BOTC_JinxShown()` 过滤、每页 6 条（`BOTC_JinxPageCount()`），A / B 任一不在场且不在剧本时不显示；表内不得出现重复对子。梼杌替死候选要排除红唇女郎 19 / 镜像双子 64 / 主谋 42；梼杌被理发师 / 舞蛇人 / 狸猫换角时（`g_taowuSwapKeep`）只保留失能、不让爪牙立即死亡，只有真的被换成别的角色才立即死亡。
- **认知互斥 · 悟道者（118）**（2026-12-24）：118 是镇民，光靠阵营过滤挡不住，下面每个入口都要单独排 —— 酒鬼 / 提线木偶不能以为自己是悟道者，悟道者不能以为自己是酒鬼 / 疯子，也不能以为自己是「剧本含酒鬼 / 疯子时的隐士 174」；隐士的酒鬼认知（`BOTC_PickCogAllowed` 的 k = 4、模式 16 的 kind = 174 / `BOTC_HagBelieve`）与疯子认知（k = 5 / kind = 175）同样不能再套 118。执行点与预期：`BOTC_PickCogAllowed()`（手动 token + 模式 62 二次校验，放在自定义剧本放行之前）、`BOTC_CogTokenPlaceErr()`（开局校验，旧状态 / 手改状态）、`BOTC_PickModeRoleAllowed()` 模式 9 / 16 共用一条黑名单（含 118 与 174 门）与模式 26、`BOTC_WudOutsiderPick()`、`BOTC_HagBelieve()` 的 118 与 174 / 175 分支（在改身份之前 return）、`BOTC_MarionetteFakeRole()` 兜底池（118 / 73 与主池 `BOTC_BiasRoleTier()` 同口径）、随机发牌酒鬼认知皮抽到 118 时重抽。说书人手动选择仍然可用，只拦上述组合。
- **哲学家借悟道者 × 隐士**（2026-12-24）：哲学家（56）借到悟道者能力、说书人给他选「以为自己是隐士」时只打「是哲学家」70、不打 140，`BOTC_SeatTrueRole()` 的 174 兜底必须再排「70 + 借用记录 `g_philoRoleBy == 119`（悟道者 118 + 1）」，真身读回 56，`BOTC_HasAbility(174)` 与全部外来者能力都为 false；哲学家**正常借到隐士本身**（模式 8，借用记录 175）时仍按 174 读回、全部外来者能力照旧生效，真隐士（179）与「是悟道者」140 两条路径也不受影响。
- **隐士（174）· 借用记录等价真身**（2026-12-25）：食人族吃到隐士、哲学家借到隐士、说书人【赋予能力】给隐士都只写一条借用记录 `g_grantRoleBy = 175`。`BOTC_HasAbility()` 的两条 174 分支（真身 `tr == 174` / 借用记录 `g_grantRoleBy == 175`）共用 `BOTC_HermitOutsiderAbility()`：剧本内全部外来者能力，排除 174 自身与 143..146，剧本里没有的不给，死亡后只保留类别 21 / 22。借用者中毒 / 醉酒 / 失去能力（224）仍由能力层失效；真身读取不变（`BOTC_SeatTrueRole()` 仍返回借用者本人），模式 8 `g_philoRoleBy == 175` 与上面「哲学家借悟道者不得读成 174」两条既有口径必须保持。`BOTC_GrantApply()` 入口在 182 之外同样放行 175。用例见 `tools/tests/test_hermit_174_borrow.py`。
- **戏子（改）（169）× 隐士（174）**（2026-12-25）：169 在场时 `BOTC_RawSeatAlign()` 把 174 与 0..172 同口径锁回善良，隐士身上打「邪恶」15 也不转邪；这是身份判定，与能力是否生效无关（中毒 / 醉酒 / token 224 仍锁善良），175 以上角色不受影响。
- 灯神（176，2026-12-23）：板子带灯神时，`BOTC_LegacyAnnounce()` 在正式开始把 `g_jinxOwner == 176` 且 `BOTC_JinxShown()` 为真的词条逐条播到公聊（板 21 为「灯神 · 隐士 × 酒鬼 / 疯子 / 通用规则」共 4 条）；板子不带灯神或词条里角色不在场 / 不在剧本时不播。
- 占卜师（2026-12-23）：目标明细只由技能确认入口播一条「X 选择了 A B」，`BOTC_FtAnswer()` 里不得再播「X 选择了 A、B」；旧的直接点座位路径 `BOTC_FtPick()` 自己补这一条。
- 夜序预览（2026-12-23）：传奇（team 4）/ 奇遇（team 5）角色，无论内置还是自定义，都不得出现在剧本页夜序预览、游戏内夜序面板与夜序调整列表（`BOTC_NightOrderRoleShown()`）；自定义剧本页的「已插入」列、「＋ 未加入」行与计数三处都要过滤；180 亡魂 / 181 暴乱 / 112 小怪宝照旧显示与结算。

### 隐士（174）· 外来者名额方案 A 与手动放入场的认知偏差（2026-12-24）

- 加法顺序：男爵 +2 / 教父 ±1 / 方古 +1 / 亡骨魔 -1 / 饕餮 +1 / 赶尸人 -1 / 气球驾驶员 +1 / 哨兵 ±1 先全部加总并夹到合法区间，`BOTC_Deal()` 最后才结算隐士：名额 `>= 2` → `oc - 1`、`tc + 1`、`hermitPin`（抽取时 `outR[0] = 174`）；名额 `== 1` → 按 -0，这一格留给隐士本人；名额 `== 0` → 本局没有外来者。
- 截图那条缺陷（基础 1 + 亡骨魔 -1 + 隐士 -1）现在的行为：名额为 0，本局没有外来者；配比提示只写「外来者名额为 0，本局没有外来者」，不得出现「隐士在场」「隐士未登场」等字样。基础 2 + 亡骨魔 + 隐士：按 -0 保留 1 格并正常发出隐士。
- 开局校验 `BOTC_StartCompCheck()` 改按「真身在场（`BOTC_SeatOfRole(174) >= 2`）+ 实际名额」：在场且名额 `>= 2` 才 -1，`== 1` 按 -0，在场但名额为 0 直接判错（旧口径会把「基础 2 + 亡骨魔 + 隐士在场」误判成 0 名外来者而拦下合法配比）。
- 会顶掉已发隐士的三条路径都要跳过 174：自定义角色「-N 外来者」顶人（顶不掉时提示「外来者未减少（没有可顶掉的其他外来者）、镇民不变」，不得假写 -N）、巡山人（77）把外来者换成落难少女、`BOTC_RsRandomSyncOutsiders()` 丢超编。
- 手动配板名额 `BOTC_RsQuotaUpdate()` 补上 174 分支：勾选隐士时名额 `>= 2` 才 -1，只剩 1 格按 -0，卡扎力 / 堤丰之首 / 限局不叠加。
- 手动放入场先问认知偏差：剧本含酒鬼（14）或疯子（38）时，`BOTC_RsApply()` 把隐士发到座位会先弹 `BOTC_CogPickOpen()`（类型见下条）；取消 = 回退普通隐士、不打 179。隐士没被发到座位上时不弹面板、不写隐士提示；剧本不含 14 / 38 时照旧直接落普通隐士。
- 认知偏差类型由 `BOTC_HermitCogKind()` 统一判定（2026-12-24），随机配板 `BOTC_HermitCogSync()` / 手动配板 `BOTC_RsApply()` / 魔典手改身份 `BOTC_PickChoose()` / 麻脸巫婆创造隐士 `BOTC_HagApplyReal()` 四条入口都只调它，不得再各自写优先级：翻云覆雨（21 号板，剧本自带 14 + 38 + 174）用 `RandomInt(1, 2)` 让酒鬼认知（`cogKind = 4`）与疯子认知（`cogKind = 5`）各 50%；其它剧本不掷骰、按剧本里的 14 / 38 直接定（只有酒鬼 → 4；只有疯子 → 5；两者都在仍按酒鬼优先；都没有返回 -1 走普通隐士），`RandomInt(1, 2)` 只写在 `g_board == 21` 分支内，非 21 号板一次随机数都不消耗。两种类型都只打 179、不叠 8 / 49，「以为的角色」分别取剧本内镇民 / 恶魔；麻脸巫婆那条把类型转成 `BOTC_HagBelieveOpen()` 的 kind 174 / 175。
- 隐士拥有当前剧本内**全部外来者能力**（2026-12-24 复核）：`BOTC_HasAbility()` 里先 `tr = BOTC_SeatTrueRole(q)`，读到 174 后对剧本内每个 team 1 角色（`BOTC_BoardHasRole(role)`）放行，排除 174 自身与 143..146 占位；这是能力总闸门而不是逐角色映射，`BOTC_AbilityWorks()` / `BOTC_AbilitySeat()` / `BOTC_AbilityInPlay()` 都建在它之上，所以剧本换角色不需要为隐士单独接线。带 179「是隐士」的玩家照样获得：`BOTC_SeatTrueRole()` 在 179 分支直接返回 174（`g_mark` 写的是「以为的角色」也不影响），未打 179 的普通隐士走 `g_mark - 1 == 174` 兜底，同样读回 174。四条入口（随机配板 `BOTC_HermitCogSync()` / 手动配板 `BOTC_RsApply()` → `BOTC_CogPickOpen()` / 魔典手改 `BOTC_PickChoose()` → `BOTC_CogPickOpen()` / 麻脸巫婆 `BOTC_HagBelieve()`）都写 179 或保留 175，覆盖一致。死亡后只保留「死后能力保留」(21) 与「死亡触发能力」(22) 两类，其余随死亡失去；`BOTC_SeatImpairedCore()` 走中毒 / 醉酒 / 疯子那一层，不影响这里的获得关系。

### 认知偏差 token · 配板阶段不拦截（2026-12-26）

- 配板 / 摆位阶段（`g_started` 为假）对五类认知偏差 token ——「是酒鬼」8 /「是疯子」49 /「是提线木偶」118 /「是悟道者」140 /「是隐士」179 —— 不做合法性拦截：`BOTC_TokToggleAt()` 的手动增删、`BOTC_PickCogToggle()` 的阵营勾选、`BOTC_PickCogApplyPending()` 的先点后选都必须带 `g_started` 守卫；说书人可以先摆牌、后改身份，不弹「只能标记在镇民 / 恶魔 / 外来者 / 善良角色上」。
- 合法性统一前移到 `BOTC_CogTokenPlaceErr()`（`BOTC_StartCompCheck()` 唯一调用一次；2026-12-27 起该检测在点【确认下发身份】之后由 `BOTC_StartCompRemind()` 调用，只提醒不拦截开局）：仍校验四类既有阵营 / 互斥，并补 179 的五项 —— 普通隐士可直接写 174；酒鬼认知必须是镇民（排除 118）；疯子认知必须是恶魔；`179` 不能与 `118` / `140` 同座位；`179` 全场只允许 1 个。同时把原本只在配板阶段拦的两条搬进开局检测：`49` 不能以为自己是小怪宝 `112`，`118` 不能以为自己是酒鬼 `14` / 疯子 `38`。
- 其它角色、其它既有校验不放宽：局中（`g_started` 为真）手动增删认知偏差 token、认知偏差面板二次选择仍即时校验；正式开局前的 token 白名单只放行这五类 + 天使庇护 220 + 阵营 14 / 15；随机配板 / 手动配板不调用 `BOTC_CogTokenPlaceErr()`，确认发放只通过 `BOTC_StartCompRemind()` 走一次。
- 边界：自定义剧本（板 7）与毕业考试（板 18）沿用「`BOTC_StartCompCheck()` 直接放行」的既有策略，本次不额外加 token 校验；四类既有报错文案（「标记有 N 个」「必须是镇民 / 恶魔 / 外来者」）与「不能以为自己是悟道者 / 酒鬼 / 疯子 / 隐士」保持原样。
- 覆盖见 `tools/tests/test_cog_token_defer_start.py`（17 条：179 普通 / 镇民 / 恶魔合法、179 叠酒鬼 / 悟道者 / 118 / 140 与复数报错、49→112、118→14 / 38、四类旧报错与 174 门不回归、三处配板入口的 `g_started` 守卫、开局唯一调用点）。

### 开局配板检测 · 只提醒不拦截（2026-12-27）

- 触发点：检测从【游戏正式开始】`BOTC_GameStart()` 挪到【确认下发身份】`BOTC_ConfirmDeal()` 末尾的 `BOTC_StartCompRemind()`；`BOTC_GameStart()` 不得再调用 `BOTC_StartCompCheck()` / `BOTC_StartCompRemind()`，也不得保留三段克星互斥的拦截分支，只保留「每个座位都要有身份」与「必须先点【确认发放】」两条必要步骤。
- 拦截行为：`BOTC_StartCompCheck()` 改为返回原因字符串（空串 = 合规），自己不再 `BOTC_NoticeKeep`、不再返回 bool；检测项（配比 / 外来者数量 / 重复角色 / 认知偏差 / 巡山人 × 落难少女 / 提线木偶邻座 / 堤丰之首 / 卡扎力 / 召唤师 × 恶魔 / 小怪宝 / 邪恶人数上限）与原因文案原样保留；赏金猎人不再要求提前有「邪恶」token（转化改到首夜黄昏）。
- 提醒范围：`BOTC_StartCompRemind()` 只把结果汇总成一条 `BOTC_NoticeKeep(g_teller, …)` 私聊说书人，不发公聊、不写玩家；说书人可以无视提醒，直接点【游戏正式开始】进入第一夜。克星互斥（异端分子 × 痢蛭、异端分子 × 男爵 / 麻脸巫婆 / 教父 / 间谍 / 寡妇、戏子（改））并入同一条提醒，不再单独拦截。
- 去重：开始入口只有 `g_grimStart` → `BOTC_GameStart()` 一个，提醒只在确认下发之后触发一次；座位还没发满时 `BOTC_StartCompRemind()` 直接跳过（正式开局那头仍会提示「还有座位没发牌」）。
- 板 18（毕业考试）继续整段放行：`BOTC_StartCompCheck()` 直接返回空串，`BOTC_StartCompRemind()` 的克星互斥段被 `BOTC_BoardManualOnly()` 跳过。
- 覆盖见 `tools/tests/test_start_comp_remind.py`（12 条：合法配板零提醒、非法配比仍给原因、提醒只发说书人、克星互斥合并成一条、座位未发满不提醒、正式开始不咨询检测仍进倒计时、触发点与唯一入口结构断言）。

### 赏金猎人（90）· 首夜黄昏转化（2026-12-28）

- 配板阶段不再自动转：`BOTC_SetupAdjustRun()` 不调用赏金猎人转化，旧的配板自动转化与随机挑人函数已删除；配板检测 ⑰ 不再要求开局前有「邪恶」token 15。
- 触发时机：`BOTC_FirstNightDuskBegin()` 在革命者（178）/ 天使（177）行动之后调用 `BOTC_BountyFirstDuskBegin()`；`BOTC_AutoWakeNext()` 在天使首夜步骤之后补触发。面板开着时 `g_mdAsk` 分支拦住【唤醒下一个】，不能越过。
- 目标与结算：面板只接受其他存活镇民（`BOTC_BountyEvilSeatAllowed`），排除赏金猎人本人与革命者同伴；确认后挂「邪恶」15、清「善良」14，`BOTC_TellAlignChange()` 当场私聊本人，说书人侧写来源记录与 `BOTC_PeriodRecord()`；圣洁之魂上限命中时不转并收口。
- 只触发一次与提示：`g_bountyDuskDone` 覆盖转化 / 取消 / 无目标 / 非赏金局 / 卡扎力 / 无神论；取消与无目标都有明确提示，不自动随机。换局由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 复位。
- 覆盖见 `tools/tests/test_bounty_first_dusk.py`（15 条：黄昏触发顺序、非赏金局 / 无目标 / 相克 / 无神论 / 已转化、确认 token 与私聊、拒绝本人、取消提示、只触发一次、结构接线）。

### 亡魂（180）

- 规格 `roles/role_180_wraith.json` 的 text / lore / 说明（2026-12-24 复核）按游戏内现有代码口径回写：没有「睁眼」这个概念，也不是把亡魂作为唤醒对象弹面板，而是夜序固定判定后实时推送 / 入聊；规格内不得再出现「睁眼 / 闭眼 / 开关眼」表述。脚本内旧文案本轮按要求不改。

- 夜序一次判定：夜序表里 180 只占**非唤醒节点**（`g_noAllFirst[180] = 3` 卡扎力之后 / 科学怪人之前；`g_noAllOther[180] = 1` 黄昏之后第一个），排序分 `BOTC_WraithStepScore()` = 位次 × 100 − 1，严格小于本位次的唤醒分（内置 +50 / 疯子 +0 / 自定义插入 10..90），首夜顺序为「卡扎力（2）→ 亡魂判定（3）→ 科学怪人（4）」、其他夜晚为「亡魂判定（1）→ 失忆者（5）→ 哲学家（6）」（堤丰之首 111 有位次但永不自动唤醒，也不进预览）；`BOTC_AutoWakeNext()` 在 `BOTC_NonWakeOrderStep(stepOrd)` 之前、并且排在 `BOTC_CultChoiceStep()` / `BOTC_AmneFirstNightStep()` / `BOTC_LunFakeStep()` 之前调 `BOTC_WraithStep(stepOrd)`：到点对每名持有 180 能力、本夜未判定过的座位用 `BOTC_WraithJudgeTonight()` 判一次（死亡 / 中毒 / 醉酒 / 座位无人 → 不能），写入 `g_wraithCanSee[]`、置 `g_wraithStepDone[]`，并私聊告知本人「今晚可以看到……」或「今晚中毒或醉酒，看不到……」。只在场上真有 180 能力（改身份 / 赋予能力）时占位；不唤醒本人、不弹技能面板、不写 `g_roleAct`。
- 结论固定：之后整晚不再实时查能力状态。夜序时正常 → 之后被下毒 / 醉酒（**含当夜投毒者下的毒**，因为判定在投毒者之前）仍要能入聊、能收到唤醒 / 目标 / 答案推送；夜序时已中毒 / 醉酒 → 之后即使恢复也仍然不能参与、收不到任何信息。
- 不做玩家自主开关眼、也不需要任何指令：真实阵营邪恶的玩家被唤醒时，`BOTC_WakeApply()` 自动调 `BOTC_WraithJoinChat()` 把亡魂加进该玩家与说书人的私聊；`BOTC_ChatDo` 里不得出现 `-睁眼` / `-闭眼` 之类的亡魂指令。
- 加入与推送共用同一个判定：`BOTC_WraithJoinChat()` / `BOTC_WraithGroupWake()` / `BOTC_WraithPush()` 只读 `BOTC_WraithSeesTonight()`（夜序固定标记 + 未死亡）；善良玩家被唤醒只推送、不入聊；军团「想要死亡」的集体唤醒由 `BOTC_DWLegionOpen()` → `BOTC_WraithGroupWake()` 同步入聊。
- 死亡的亡魂不能参与：`BOTC_MarkDeadPlainCore()` 与 `BOTC_MarkDeathRowTokCore()`（红叉死亡 / 夜间死亡 token 两条落账路径）都调 `BOTC_WraithDeath()`：把 `g_wraithCanSee[q]` 改回 false 并 `BOTC_WraithLeaveAll()` 退出所有私聊，之后不再被加入。
- 说书人结束这次唤醒（`BOTC_WakeApply()` 收回分支 / 唤醒下一个）时，`BOTC_WraithWakeEnd()` → `BOTC_WraithLeaveChat()` 必须把整个唤醒专用房解散：说书人、该邪恶玩家、亡魂一起结束会话，不保留 1:1 房间；房里有别的成员（恶人频道 / 茶会等）时只撤亡魂，不拆别人的会话。房间已解散、人已不在、座位越界都静默跳过，不报错。
- 所有玩家（善良 + 邪恶）的每次唤醒都推送「谁被唤醒」；每次确认目标都推送本次目标（读当前 `g_skillT1/T2/T3`，多阶段 / 多次确认按顺序各推一条，只有与上一条完全相同的目标才去重）；玩家点【取消】时由 `BOTC_SkillCancel()` → `BOTC_WraithNoteCancel()` 单独推一条「谁取消了技能」，同一次唤醒只报一次；`BOTC_PmInfo()` 的【信息】/【结果】即时推送答案原文；不做夜间结束合并。
- 身份格式只用 `BOTC_NameStr()`（座位号 + 玩家名），不得出现 `g_mark` / `BOTC_SeatTrueRole` / `BOTC_SeatRoleStr` 的角色名，也不发角色卡；换座后推送里的姓名必须跟着变。
- 同一座位同一夜重复唤醒由 `g_wraithAwakeNow` 去重；同一目标 `g_wraithLastTgt`、同一答案 `g_wraithLastAns`、重复取消 `g_wraithCancelTold` 去重；夜序判定由 `g_wraithStepDone` 每夜一次去重。
- `BOTC_WraithReset()` 在入夜、`BOTC_ResetGameVars()` 与 `BOTC_GrimInitData()` 清空九个状态数组（含 `g_wraithCanSee` / `g_wraithStepDone`）；换局、取消开局、第二局不得残留上一夜的判定、去重与私聊记账。
- 相克：瘟疫医生把 180 当「改为爪牙获得」；炼金术士不能借用 180，改为亡魂一定在场、炼金术士本局无借用能力（见上方「相克 · 炼金术士（95）× 七个爪牙」条目）；姑获鸟对 180 不获得（亡魂保留能力）；戏子（改）与亡魂互斥；魔术师的「处决后公开猜测、猜对则恶魔当晚必须选择亡魂」由 `BOTC_ExecToggleAt()` → `BOTC_WraithExecRemind()` 提示说书人手工结算；炼金术士那条已接入自动猜测（`BOTC_AlcGuessRole()` 只允许猜亡魂，猜对由 `BOTC_SkillConfirmCore()` 卡恶魔当晚必须选择该角色）。
- 夜序让位（2026-12-22 QA）：`BOTC_WraithBeforeOrd(ord)` 为真时，首夜邪恶信息链（11/13/15/17/19）、`BOTC_PreGrantStep()`、首夜赏金提醒、`BOTC_BoffinFirstWakeStep()`（按 132 自己的第 4 位）、`BOTC_StormEvilStep()` 都必须先让位 —— 无论场上有没有哲学家（6）/ 炼金术士（7），顺序都是「亡魂判定 → 哲学家 / 炼金术士行动」；判定完成后（`g_wraithStepDone`）邪恶信息链立刻恢复；死亡的亡魂不占让位。测试见 `tools/tests/test_wraith_180.py::WraithBeforeEvilChainTests`。
- 显示（2026-12-22 QA）：`BOTC_NightOrderShowSet()` 的显示集合覆盖内置 0..300，夜序面板 / 剧本页预览必须出现「亡魂·第 3 位（首夜）/ 第 1 位（其他夜晚）」；`BOTC_WakeHintNonWakeNodes()` 的入夜提示必须出现「【非唤醒节点·第 … 位】…（亡魂）：判定今晚能否发动，并私聊告知本人」；死亡的亡魂不列。测试见 `tools/tests/test_wraith_180.py::WraithDisplayTests`。

### 暴乱（181）

- 每天【进入提名环节】时，`BOTC_NomOpen()` 开头必须调用 `BOTC_RiotDayBegin()`（官方口径：提名阶段开始时才变身，第三夜结束 / 黎明不变身）；只把存活、未退出、真身阵营为爪牙（2）的座位改成 181，已死爪牙、已退出玩家、143..146 占位身份和暴乱本体不变身；暴乱不在场、`g_dayNum < 3`、游戏已结束或已经变过身时不启动；`BOTC_NightGo()` 里不得再出现 `BOTC_RiotDawnCheck` / `BOTC_RiotDayBegin`。
- 中毒 / 醉酒顺延：`BOTC_RiotDayBegin()` 必须先调 `BOTC_RiotWorksSeat()`，只有活着且 `BOTC_AbilityWorks(q, 181)` 的暴乱才算有效；无效当天不变身、不置 `g_riotDay`、不开链，提名 / 投票 / 处决按普通白天进行（顺延当天仍可被提名、被处决），说书人只收到一次顺延提醒（`g_riotDeferDay`）；之后每个白天重新判定，第一个有效的白天整条暴乱日才生效；顺延日 `BOTC_RiotDuskCheck()` 不结算，暴乱在顺延期间死亡则不再触发。
- 链生效当天第一次提名允许自提名；被提名过（今天已被提名 / 已经死亡）的玩家不能再借自提名绕过「每天只能被提名一次」；目标必须存活、在场、今天未被提名过；已经发起过提名的玩家被提名后仍必须收到下一次 3 秒窗口。
- 链生效当天每次提名都不进入普通发言 / 投票：被提名者立即死亡（白天死亡、非处决）；`BOTC_RiotNom()` 必须先问 `BOTC_DeathBlocker(q, 2, 0, false)`，弄臣（`BOTC_FoolSave()` 消耗首次免死）与茶艺师（间谍 / 陌客能力者由说书人裁定）被提名时不会死亡，但公屏要播「并没有死亡；他仍然必须在 3 秒内再次提名」并照常打开 3 秒窗口。随后 0.5 秒 tick 显示 3 → 2 → 1；超时置 `g_riotStPick`，由说书人点座位代提名，不随机；链已开始时点【结束提名环节】必须被拒绝。
- 【暴乱 × 呆瓜 / 月之子】被提名致死的座位如果正在做死亡选择，`BOTC_RiotNom()` 先记 `g_dcRiotSeat` 并 return，不立刻开 3 秒提名倒数；该选择按 3 秒窗口（6 拍）走，确认 / 超时后说书人代选结束，再由 `BOTC_DeathChoiceEnd()` → `BOTC_RiotResumeAfterChoice()` 接回 3 秒提名倒数；选择期间判负 / 无目标时仍按暴乱口径收尾。
- 所有暴乱死亡 → 善良胜；没有可提名对象或仍有暴乱存活且无法继续 → 邪恶胜；链生效当天点【进入夜晚】时 `BOTC_RiotDuskCheck()` 仍存活暴乱 → 邪恶胜并 return，不进入下一天。
- 非暴乱日（含顺延日）、暴乱不在场或 `g_riotDay` 为假的局：普通提名、投票、每日提名上限、自由提名倒计时、发言跳过锁的行为完全不变。
- `BOTC_CheckWin`、`BOTC_GoodWinNow`、`BOTC_IsDemonSeat`、`BOTC_AbilitySeat`、`BOTC_DemonGoneCheck`、`BOTC_SeatRoleStr` 的旧 `<=172` / `<=174` / `>174` 守卫已放宽到 181；181 按恶魔计入胜负与能力查询、说书人面板显示「暴乱」而不是「未定」，普通 0..174 恶魔 / 爪牙判定不回归；`g_riotDay` 为真时红唇女郎接位 / 传位不得接管暴乱。
- 181 仍不在任何 `g_boardRole` 板子、Rs 随机配板、全员追忆、夜序表与 token 表；2026-12-22 起身份标记、【赋予能力】（mode 34）与 token 面板统一只列当前剧本角色，`BOTC_GridAddRiotManual` 注入已删除 —— 剧本里没有暴乱时角色列表与 token 列表都不能出现暴乱，手工给 181 补 token 槽也会被 `BOTC_TokHidden()` 挡住；剧本含 181（自定义剧本勾选）时照常出现；玩家声称与其他技能面板不受影响；剧本含 181 时【赋予能力】`g_grantRoleSel == 182` 放行，换身份收回提示正常。
- 角色 / token 选择入口边界（2026-12-22）：`BOTC_PickModeGrantsAbility()` 覆盖 8/9/21/32/33/34/35/36/39/40/47/48/52/57/60/61/63，这些模式拒绝剧本外角色但保留剧本内合法目标；46 失忆者首夜仍走 `BOTC_GridBuildAmne()` 全角色池（角色规则例外），`g_testSelfOn` 测试与 `g_tokFake` 伪造魔典不受影响。
- 身份标记面板（`BOTC_PickOpen()`，mode 0）候选边界（2026-12-22）：`BOTC_PickModeRoleAllowed()` 对 mode 0 追加 `BOTC_BoardHasRole(r)`，面板只列当前剧本 `g_boardRole` 的角色；剧本里选了但本局没发出去的角色仍可标记（沿用既有语义），自定义剧本 301..500 照旧放行，token 面板不受影响。
- `BOTC_NomReset()` → `BOTC_RiotReset()` 清掉 `g_riotDay` / `g_riotOn` / `g_riotWait` / `g_riotAsk` / `g_riotStPick` / `g_riotSec` / `g_riotTick`；跨天、入夜、新局和第二局不残留。
- 已接入：弄臣（首次免死消耗一次）、茶艺师（间谍 / 陌客能力者由说书人裁定）被提名时不会死亡，但仍然必须再次提名。
- 相克（2026-12-18）：驱魔人 25 / 旅店老板 26 / 僧侣 7 / 士兵 11 / 和尚 161 在「暴乱本人提名并处决」时分别按上夜选择 / 保护记录、士兵本人、和尚死亡前邻座预判判善良胜；免死挡下不触发。祖母 22 的孙子 token 30 死于处决且暴乱在场 → 邪恶胜（暴乱链与普通处决都走 `BOTC_RiotGrandchildJinx()`）。镇长 12 在暴乱日任意时刻可通过【声称】面板槽位 50「停止暴乱提名链」（`BOTC_RiotMayorStopByPlayer`），存活暴乱 = 1 → 善良胜、否则邪恶胜；旧的 `BOTC_RiotMayorAsk`（`BOTC_JudgeAsk(33)`）仍作为被提名时的便捷入口。无神论者 83 局提名说书人走真实票型（`g_riotVoteOn` + phase 5 + `g_vote` + 10 秒 `g_tVote`），`BOTC_RiotAtheistVoteDone` 严格过半 → `BOTC_ExecToggleAt(1, -1)`，未过半 → 说书人重新发起提名；没有无神论者的剧本仍拒绝提名说书人。国王 104 在暴乱在场且至少死过一人时每晚得知一个存活角色。戏子（改）169 与 181 不能同时在场 / 同时被选 / 同时被交换。打更人 / 巡察 / 原版戏子未实现，不做机制。
- 相克夜间环节（2026-12-18）：只有农夫 80 / 守鸦人 8 / 贤者 59 / 报丧女妖 131 在角色列表里（活着、有能力、未失去）且场上有活着的真身 181 时，`BOTC_RiotSpecialSync()` 才把 `g_roleTargets[181]` / `g_roleAct[181]` 置 1 / 2，`BOTC_NoOtherOf(181)` 返回 14；否则归零、181 完全不进夜序（普通板子行为不回归）。狸猫 170 另走独立步骤：第二夜起、活着的真身 181 + 活着的狸猫时，`BOTC_AutoWakeNext()` 在 `BOTC_NightOrder(170) * 100 + 7`（狸猫 20 之后、21 之前）插入一次「选太子」，置 `g_riotTanukiActing`；位次 14 的四人步骤不变。面板只接受存活善良、排除 `g_riotTargetNight` 里之前夜晚选过的人（同夜两步互不排除）；守鸦人醒来后失去能力，贤者 / 农夫触发后失去能力，报丧女妖死亡并触发能力，狸猫的太子交换且不死亡；中毒 / 醉酒只记录选择不触发。
- 呆瓜 63 / 月之子 36（2026-12-18，合并后口径）：被暴乱提名致死时不开「独立的暴乱呆瓜窗口」，而是走统一死亡选择 —— `BOTC_KlutzCheck()` / `BOTC_MoonChildCheck()` 收到 `srcRole == 181` 后由 `BOTC_DeathChoiceStart()` 只开 3 秒（6 拍）窗口；`BOTC_RiotNom()` 见 `g_dcOn[q] || g_dcSt[q]` 只记 `g_dcRiotSeat` 并 return，选择结束（本人确认 / 超时说书人代选）后由 `BOTC_DeathChoiceEnd()` → `BOTC_RiotResumeAfterChoice()` 重新开始 3 秒提名倒数；中毒 / 醉酒照常弹窗，只判结果无效；普通（非暴乱）死亡仍是 60 秒窗口。

### 骗人精（182）

- 角色只存在于传奇候选：`g_roleName[182] = "骗人精"`、`g_roleTeam[182] = 4`、`g_roleAlign[182] = 0`，`g_roleTag` / `g_roleTargets` / `g_roleAct` 均为 0；没有 `g_noAllFirst[182]` / `g_noAllOther[182]`，不进夜序、不唤醒、不弹能力面板、不参与 Rs 随机配板与全员追忆。
- 能力文本与详情页取钟楼百科原文「每局游戏限一次，一名善良玩家可能会得知“有问题”的信息。」；`g_roleKey[182]` 与能力类别（18 能力效果干扰 / 26 限次能力）已登记，关键词沿用既有 `BOTC_KeyColor`，不得另写上色。token 229「失去能力（骗人精）」绑定 182，`g_tokIcon[229] = ""` 只显示文字，系统不自动放置、不参与限次判定。
- 板子归属（合并后）：只挂在板 18「毕业考试」的传奇候选里并**默认开启**（`g_boardLegacyN[18] = 1` + `g_boardLegacy[(18 * 8) + 0] = 182`，`BOTC_LegacyApply()` 只在 `b != 18` 时把 `g_legacyOn[182]` 关回 false）；预设板 1–17 / 19–21 不列候选，板 101 不动；自定义剧本 7 的「传奇/奇遇」可勾选 182，选中后 `g_boardLegacy[7]` 有它但默认关闭，由说书人自行开启。创建自定义角色的图标选择入口不得列出 182（传奇/奇遇候选由 `BOTC_CIconLegendSourceRole()` 白名单生成，只有 130 / 176，182 不在白名单）。
- token 可见性：`BOTC_TokHidden(229)` / `BOTC_IsHiddenTok(229)` 走 `BOTC_BoardLegacyHas(182) || BOTC_RoleInPlay(182)`；板 101 或自定义剧本未选 182 时不可见，剧本有 182 时可见，不得绕过剧本边界常驻。
- 中途加入：`BOTC_RoleInScript(182)` 永远为假（182 不进 `g_boardRole`）；`BOTC_PickModeRoleAllowed()` 额外拦「team 4 且剧本外」；传奇角色面板 `BOTC_LegacyRowToggle()` 对 182 在**任何剧本**的 `g_started` 后一律只提示「【骗人精】只能开局前添加或取消，正式开局后不能中途加入或关闭。」，加 / 删都不改 `g_legacyOn`（182 也不在 `BOTC_LegMidRole()` 白名单里，局内列表不出现）；巫婆 `role > 174`、召唤师 team 3 两道旧边界仍然挡住 182。改身份 / 赋予能力 / 巫婆 / 哲学家 / 召唤师都不得把 182 变成座位身份或让其能力生效。
- 容量：15 个 `g_tip*` / `g_tipAbility*` 数组为 184（`0..183`），`g_roleKey` 为 184，`g_roleAbilCat` 为 `5704`（`184 × 31`），`BOTC_AbilCatMark` 放宽到 `183`；`tools/botc.cmd role index --check`、`role audit --all` 与 `tools/tests/test_fibbin_182.py` 覆盖（容量断言按最新脚本索引推导）。

### 小提琴手（183）

- 元数据：`g_roleName[183] = "小提琴手"`、`g_roleTeam[183] = 4`、`g_roleAlign[183] = 0`，`g_roleTag` / `g_roleTargets` / `g_roleAct` 均为 0，`g_legacyOn[183] = false`；没有 `g_noAllFirst[183]` / `g_noAllOther[183]`，不进夜序、唤醒、能力面板、Rs 随机配板与全员追忆；不新增 token（`g_tokRole` 不得出现 183）。
- 板子：不登记任何板子的传奇候选，`g_boardRole` / `g_boardLegacy` 都不写 183，`BOTC_LegacyApply()` 对全部板号强制 `g_legacyOn[183] = false`；开局前传奇角色选择列表不出现 183（板 18 不默认开启、其它内置板默认关闭、自定义剧本 7 也不列候选）。
- 中途加入：所有剧本（内置 1–17、18–21、自定义剧本、空板）都能通过说书人工具里的【添加传奇角色】面板（局内标题「添加传奇角色（可中途添加）」）的 183 行加入，中途入口不按剧本过滤；白名单 `BOTC_LegMidRole()` 为 177 天使 + 183 小提琴手，182 骗人精不进白名单、局内一律不改（只能开局前添加或取消）；板 18 例外，本板局内整块拒绝增删；玩家侧传奇角色表扫描上限同步到 `i < 184`。
- 加入流程：只在正式开局后、白天公聊阶段、自由活动 / 自由提名阶段可用；说书人先指定一名在座且存活的恶魔，假死状态的僵怖（`g_zombFake`）不可选；选人阶段再点【小提琴手】或列表【已添加】= 取消，撤销 `g_legacyOn[183]` 并清空全部状态，不消耗次数。
- 恶魔选对手：只给被指定的恶魔玩家打开选人面板，只能选一名对立阵营（`BOTC_SeatAlign` 相反）的在座玩家（可含死者），不能选自己；其他玩家看不到面板，公聊不提前泄露。
- 讨论与表决：选定后公聊宣布两人比赛（不宣布角色），进入 2 分钟讨论（`g_tFid`）；比赛流程激活期间 `BOTC_SkillOpen()` 按 `g_fidStage != 0` 拦截，其他角色的能力面板不再打开；讨论期间声称 / 猜测入口保持可见（2026-12-26 起 `BOTC_DeclareRender()` 不再隐藏），`BOTC_DeclareOpen()` / `BOTC_DeclareClick()` 都按 `g_fidStage == 3` 拒绝并提示；到点自动进入 10 秒表决（`g_tVote` + `g_fidVote`），全体在座玩家含死者可点两名参赛者之一，可改选、每人只计一票，不消耗死人票、不写 `g_vote`、不受管家 / 报丧女妖等投票权重影响。
- 结算：得票高者所属阵营获胜，平票（含双方 0 票）邪恶胜；只走 `BOTC_ShowWin()`，可被异端分子（101）与戏子（改）（169）对调，不得写 `g_manualWin`；票数与逐人明细只私聊说书人并写投票日志。成功结算后 `g_fidUsed = true`；选人取消、参赛者离场作废不消耗次数；新一局由 `BOTC_FiddlerReset()` 清零。
- 自动化回归：`tools/tests/test_fiddler_183.py` 覆盖元数据、详情页、图标、板子/中途白名单、取消撤销、2 分钟讨论禁声称、自动进入 10 秒表决、平票邪恶胜、统一胜负出口与换局清理。

### 自定义传奇 / 奇遇图标白名单（2026-12-24）

- 候选：`BOTC_CIconCatalogBuild()` 的传奇 / 奇遇两类只从 `BOTC_CIconLegendSourceRole()` 取，固定
  130 私货商人 + 176 灯神；不再扫描 0..178 后逐个排除，新增传奇 / 奇遇（182、183、184…）默认不进候选。
- 共用：图标选择弹窗 `BOTC_CIconPickOpen()` / `BOTC_CIconPickRender()` 与配板「强制入场角色」
  `BOTC_CForcePickRender()` 都重建同一份 `BOTC_CIconCatalogBuild()`；只改白名单即可同时生效。
- 匹配：`BOTC_CRoleIconMatchTeam()` 对 team 4/5 只认白名单，旧存档里 88/89/113/173/175/177/178 等
  基底在读档 / 切阵营时回落到默认 130；镇民 / 外来者 / 爪牙 / 恶魔仍只用 0..3 类图标。
- 自动化：`tools/tests/test_custom_icon_whitelist.py` 锁住「候选只有 130 / 176、新角色默认不进、
  两个入口共用一份表」；`test_legend_miracle_merge.py` 与 `test_fibbin_182.py` 同步。

### 无神论者（83）

- 处决说书人 + **真无神论者在场** → 善良胜：真身 83、哲学家（70）借的、食人族（97）吃的、【赋予能力】、麻脸巫婆中途创造都算；`BOTC_AtheistTrueSeat()` 只认 `BOTC_AbilityWorks(q, 83)`，**已死亡仍然算在场**（角色卡「即使你已死亡」），函数体里不得再加 `BOTC_SeatDead` / `BOTC_SettledDead` 过滤。
- 处决说书人但真无神论者**不在场** → 邪恶胜：中毒 / 醉酒、token 224「失去能力」、只是剧本里挂了 83、酒鬼（14）/ 提线木偶（93）的伪装，任何一种都必须落到邪恶胜，不得判善良（死亡 + 能力被移除 / 死亡 + 中毒醉酒同样落这一支）。
- 处决说书人只结算胜负：不复活、不移动、不改任何玩家（含中途创造的邪恶）的存活与阵营；说书人（格子 1）不加阵营归属、不进获胜名单。
- 「只剩两人」：普通局与「有邪恶」的无神论者局都照常判邪恶胜；纯无神论者局（`BOTC_EvilTotalAll() == 0`）不结束游戏，只私聊说书人一条提示，继续到有人处决说书人。
- 不再有 side 2「说书人胜」：`BOTC_CheckWin` 里不得再出现 `BOTC_ShowWin(2`，说书人不跟随任何一方获胜。
- 说书人可被提名的条件保持现状：`BOTC_NomPick()` 仍是「剧本含 83 或自定义剧本」才放开，其余剧本照旧拒绝。
- 政客（97）：善良胜时善良阵营的落败政客可由说书人转为邪恶并获胜（写 token 15），邪恶胜时反向（token 14）；中毒 / 醉酒 / 提线木偶 / 悟道者不弹窗，多名落败只单选一名。
- 整队结算：`BOTC_StatsRecord()` 按 `al == winSide` 发 100 积分（死活同口径），`BOTC_CongratsText()` 按 `BOTC_WinAlignOf()` 列获胜名单，都不得按死亡过滤或把说书人算进去。
- 「说书人胜利」：判负出口（`BOTC_ShowWin()` 与 `BOTC_WinFinalize()`）统一调 `BOTC_WinSideForDisplay()` —— 结算时 `BOTC_EvilTotalAll() == 0` 而结果是善良落败（side 1）→ 改 side 2：面板标题「说书人胜利」、公屏「说书人胜利」、说书人单独获胜、所有玩家按落败发 50 积分、不弹政客转阵营。有邪恶玩家时 side 1 保持不变；善良胜（0）与平局（3）不受影响。典型场景：处决说书人但真无神论者不在场（能力被移除 / 中毒 / 醉酒 / 伪装 / 仅剧本挂名）且整局没有邪恶玩家。
- 异端分子（101）与戏子（改）（169）的对调口径不变：戏子（改）在无神论者局仍不反转；异端分子仍按现有「自动结算全部对调」口径处理，未按本次规则改动。
- 随机配板提示（2026-12-24）：无神论局发给说书人的配板提示只有一条「【配比】无神论者本局在场 → 随机配板不抽恶魔与爪牙，全部座位发放善良角色。」；钉入 83 与把邪恶座位换成善良角色仍然照做，但不得再各发一条私聊，重开一局也不得残留旧的重复行。
- 善良角色可以不唯一（2026-12-28）：无神论局允许重复善良角色。`BOTC_PickBoardGood(allowDup)` 先返回剧本里还没发出去的善良角色，全部发出去之后才返回已发出的善良角色（`allowDup = true`，只有 `BOTC_SetupAdjustRun()` 的无神论分支传 true）；`BOTC_DealRoleSingleton()`（83 无神论者 / 73 失忆者 / 93 提线木偶 / 72 / 135 / 150 / 160）任何情况下都不参与替换，非无神论局传 false，只认不在场的善良角色、找不到返回 -1（唯一性口径不变）。`BOTC_SetupAdjustRun()` 的无神论清理循环据此保证「有善良角色就一定换掉每一格爪牙 / 恶魔」；剧本里一个能用的善良角色都没有时 `BOTC_PmStore` 私聊说书人点名该格（「没有可替换的善良角色，请在魔典上手动改成善良身份」），`BOTC_StartCompCheck()` 的「无神论者在场时不能有邪恶角色」照旧会提醒。自动用例：`tools/tests/test_atheist_duplicate_good.py`（12 条：优先未使用、无神论重复、非无神论仍唯一、唯一角色不兜底、邪恶角色不返回、无邪恶残留、只有一个善良角色时重复、非无神论座位不动、没有可用善良角色时告知说书人、接线与顺序）。
- 自动用例：`tools/tests/test_atheist_win.py`（43 条）。

## 夜间、唤醒与状态清理

- 手动唤醒与自动唤醒的私聊一致（2026-12-22）：`BOTC_WakeManualApply()` 在 `!was && g_awake[q]` 成立后
  必须调用 `BOTC_TellerPmTo(q)`，不得再按 `BOTC_RoleIsCustom()` 跳过 —— 自定义角色（301..500）与
  内置角色的手动唤醒都要建立说书人 ↔ 该玩家的 1:1 私聊并把说书人的聊天切到私聊。
  `BOTC_TellerPmTo()` 对座位越界、`g_who` 无效（未入座）与 `g_leftDeadP` 已退出的座位不建会话；
  收回唤醒、以及被 `BOTC_WakeApply()` 拒绝的死亡 / 离场 / 未入座唤醒不得误建私聊；
  `BOTC_AutoWakeNext()` 的 `BOTC_TellerPmTo(chatTo)` 行为保持不变。覆盖见
  `tools/tests/test_manual_wake_pm.py`。

- 中毒 / 醉酒哲学家的假能力（2026-12-22）：`BOTC_NightOrderOf()` 的 `g_philoLostRole` 分支里，
  `g_roleAct == 5` 的「首个夜晚一次」类只在**选择当夜**唤醒一次（第 2 夜及以后选中的走信息位锚点 94、
  寡妇 75 / 提线木偶 93 走爪牙主动锚点 30），次夜与第三夜必须返回 0，不得每晚弹【小精灵】这类面板
  或重复发「你得知一个在场的镇民角色」；`g_roleAct == 1` 的每夜行动类（共情者 4 / 占卜师 5）仍按
  自己的其他夜位次唤醒，效果照旧不生效。真复活（`g_seatFirstNight > 1`）、真正的游戏首夜，以及
  变脸师 / 科学怪人 / 【赋予能力】的 `act == 5` 闸门行为不变。覆盖见
  `tools/tests/test_philo_fake_ability_once.py`。
- 科学怪人 × 疯子的假能力（2026-12-22）：剧本角色列表含科学怪人（132）且场上有疯子时，
  `BOTC_LunFakeStep()` 在首夜 132 的位次（第 4 位）之后插一次选角色面板（132 不在场也照插），
  同一夜只弹一次，`BOTC_BoffinSetRecipient()` 末尾不得再调 `BOTC_LunFakeAbilAsk()`；
  选角范围是善良阵营（镇民 / 外来者，在场与不在场都可以），相克清单与 `BOTC_BoffinRoleBanned()`
  共用（14 / 38 / 62 / 74 / 80 / 91 / 97 / 101 / 117 / 118 / 124 / 148 / 169）。
  之后每夜先弹判定 36「是否继续欺骗」：点「是」当夜才按假能力位次唤醒（效果不生效），
  点「否」与首夜【跳过】都走 `BOTC_LunFakeCancel()`，此后不再提示、`BOTC_LunFakeNightOrder()` 恒为 0；
  判定 36 被其它判定顶掉按未答处理（只清 `g_lunFakeAskNight`，不得静默取消假能力）；
  玩家侧文案：恶魔 `【信息】你被赋予了「X」的能力`、
  科学怪人 `【信息】你赋予了恶魔「X」的能力`，两份各自点名角色且互不相同，
  都不出现「科学怪人」「额外拥有」这类来源分句；疯子假能力与恶魔那句**逐字相同**
  （`MessageParityHarness` 用例锁定，说书人侧回执不变）；
  `g_roleAct == 5`（祖母 22 / 灵言师 85 等）只在发放当夜演一次，不得每夜重复唤醒。
  覆盖见 `tools/tests/test_lunatic_fake_ability.py`。
- 理发师交换来源 `g_barberFrom` 只在理发师夜序之后补记；`BOTC_BarberOpen()` 在 `g_barberWait` 仍为真时不得直接返回，`BOTC_SkillBtnRender()` 不得关闭理发师正在用的面板。
- 开局前阵营 token：正式开局前的「善良(14) / 邪恶(15)」只允许由说书人放置，`BOTC_TokToggleAt()` 与
  `BOTC_PickApplyAlign()` 都只能写 `g_alignFlipPend[物理玩家]` 记账，绝不能给目标玩家发私聊；
  提醒只由首夜的 `BOTC_AlignTokenFirstNightNotice()` 发一次（先清标记再发）。
  四种组合照旧：爪牙 / 恶魔标善良、镇民 / 外来者标邪恶 → 提醒；爪牙 / 恶魔标邪恶、
  镇民 / 外来者标善良 → 不提醒。撤掉 token、改回一致阵营、取消正式开始与第二局都不许残留提醒或重复私聊。
- 收回唤醒必须先调用 `BOTC_WakeActionPanelsClose(q)` 再关技能面板；不得对模式 0（改身份）调用身份网格取消，否则会把座位身份清空。
- 赏金猎人：镇民转邪恶的「邪恶」token（15）只在随机配板收尾自动放置一次，确认发放和游戏正式开始都不再补放；缺 token 时点【确认下发身份】后的配板提醒必须列出并提示说书人手动放好（`BOTC_BountyEvilSeat()`），不拦截正式开始。首夜最早一步不唤醒、不自动转人，只私聊告知被转的玩家其阵营已变为邪恶；夜序第 71 位才正常唤醒并告知一名邪恶玩家的座位。酒鬼 / 提线木偶的「假赏金」不占设置调整这一步（`BOTC_SeatOfRole(90)` 读真实身份）。失忆者（73）与哲学家（56）获得赏金猎人能力时都走 `BOTC_BountyEvilAsk()` 弹窗（kind 30），由说书人亲手指定一名在场镇民（候选排除借能力者本人），`BOTC_BountyEvilApply()` 挂 token 15 并清 token 14；点【取消】/ X / 收回唤醒走 `BOTC_BountyEvilCancel()`，不挂任何 token；原自动随机挑人的借能力逻辑已删除。
- 失忆者可选能力黑名单：戏子（改）169 与酒鬼 14 / 疯子 38 等一样由 `BOTC_AmneCanPickRole()` 统一排除，首夜选择网格与【失忆角色表】共用同一套规则，其他角色可选性不变。
- 投毒 token 只允许在真投毒者离场或换身份时清除，`BOTC_SourceGoneCleanup` 必须跳过 token 7，换座位时同步重映射 `g_nightPoison` / `g_poisonFrom`。
- `BOTC_WakeApply` 的送葬者自动唤醒判断必须是角色索引 `6`，不得写成僧侣 `7`；守鸦人为 `8`，二者共同判断处保持 `6 || 8`。
- 侍女（24）选中的目标身上带「活尸」token（赶尸人 148 / 画皮 192）时，无论当夜有没有被唤醒（说书人手动唤醒、自动轮到他、或根本没醒），都不能算作「因自身能力唤醒」：`BOTC_MaidWokeOne()` 必须先 `BOTC_LiveCorpseTokOn(q)` 提前返回 0，再读 `g_wokeTonight[q]`；活尸是真实死亡、只对外显示存活，不可能因自身能力行动。
- 神谕者（53）的「死去的邪恶玩家数」必须把带活尸 token 的座位算作死人（`BOTC_SeatDead()` 对来源有效的活尸返回假，需补 `BOTC_LiveCorpseTokOn(i)`），邪恶判定按真实阵营 `BOTC_SeatAlign(i) == 1`：邪恶活尸计入、善良活尸不计入；没有活尸时口径不变。
- 牙噶巴卜（133）白天没在公聊公开说出秘密短语时，夜间跳过其夜序不得静默：`BOTC_WakeListHint()`
  必须按僵怖 / 教父 / 驱魔人同一通道，在说书人私聊的夜序提示里写明「今日未公开说出关键词 →
  本夜不唤醒、不结算死亡」；首夜发短语那一步（`g_nightNum <= g_seatFirstNight[q]`）不得误报跳过。
  提示只读当天次数（`g_yaggaDay == g_dayNum`），不能提前清零 `g_yaggaSay`，否则后续
  `BOTC_YaggaNightReport()` 读不到次数、死亡选人窗与状态说明一起失效。
- 造谣者（28）未在当天公开声明过造谣时同样不提醒，但牙噶巴卜的区别是「关键词说了才结算」，
  不得把两者合成一条判据，也不得让牙噶巴卜的跳过提示只在整局第一次出现。
- 灵言师（85）关键词：检测窗口是「这一格拿到关键词、并且这一格夜序的唤醒收回（`g_awake` 脱落）之后」，
  之后白天和夜晚都持续检测（公聊 + 含说书人的私聊），不得再加白天限定；不含说书人的私聊房间一律不检测。
  关键词与记录按格隔离（`g_mezeWord / g_mezeSay / g_mezeSayNight / g_mezeDone[14]`），
  唤醒闸门、记录、结算与 token 104 都按实际发词的那一格走，不得再用 `BOTC_AbilitySeat(85)` 反查。
  发词弹窗去首尾空白后至少 2 个字符、不得纯空白 / 纯数字；匹配前对消息与关键词都去颜色标签和空白
  （「苹 果」必须算命中），公聊用去色后的文本。同一格已有说出记录 / 已用掉能力时重发不覆盖并提示说书人，
  同一夜换词要提示；未开局 / 已封盘（`g_started` / `g_gameOver`）不再检测、不发提示。
  私聊路径与公聊同一套禁言口径（`g_muteP`），但私聊内容照发。到灵言师夜序不再自动转邪恶：
  `BOTC_MezeNightStep()` 弹「是 / 否」确认框（`BOTC_BuildMezeAsk`），是 = 转邪恶并落 token 15 / 103 / 104，
  否 = 无事发生；两者都消耗这一格的关键词，确认框没答完不得推进夜序。结算前灵言师死亡不再让记录失效
  （说出即成立），能力被移除 / 换身份仍然作废。能力失效（中毒 / 醉酒）时按【规则细节】当次即消耗关键词
  并补落 token 104，不得再顺延到清醒的夜晚。覆盖见 `tools/tests/test_meze_keyword.py` 与
  `tools/tests/test_meze_consume_on_fail.py`。
- 夜序表只有 `BOTC_GrimInitData()` 里那一张，同一索引不得被赋值两次（`role audit --all`
  在初始化函数内发现重复赋值即报错）；改位次只改那一条，不得再追加「覆盖表」。
  规格里的 `first_night_order` / `other_night_order` 必须等于脚本最后一次赋值（运行时生效值），
  且 `night_order.first/other` 必须与它们一致。
- `BOTC_WakeListHint()` 必须覆盖三类内容：可唤醒顺序、非唤醒节点（造谣者 28 / 军团 94 /
  小怪宝 112 / 牙噶巴卜 133 / 农夫 80 / 限 147 / 罂粟种植者 86 / 灵言师 85 / 异教领袖 106 /
  失忆者 73 / 书生 152，写明位次与到点会发生什么）、有位次但今夜不唤醒（用
  `BOTC_WakeBlockStr()` 给理由）。任一角色都不得同时在两处被过滤掉而彻底消失。

## UI、点击、判定框与文本

- 【开始说书后的选剧本页锁】（2026-12-23）：点过【开始说书】后，【换说书人】按钮立即隐藏，
  且 `BOTC_SwapApply` / `BOTC_SwapAnswer` / 说书人主动选人列表必须硬拒绝（`BOTC_BoardStartLocked()`）；
  `BOTC_BoardStart()` 调用 `BOTC_SwapRejectAll()` 清空队列 / 正在应答的队首并公聊提示，
  取消说书或开局失败后恢复按钮与分页。锁定期点【上一页】/【下一页】必须由
  `BOTC_BoardStartNavBlocked()` 提示「已经开始说书，不能再翻页」，不得静默。正式开局后
  `BOTC_TellerHandover` 自身也拒绝，自动交接仍只在 `!g_started` 时发生。
  回归脚本：`tools/tests/test_board_start_lock.py`（22 条）。
- 技能网格不得重新显示底部取消按钮。
- 技能选目标的座位点击必须用 `BOTC_PosOf(p)` 解出逻辑格，覆盖物理座位 1..13；不得保留 `p >= 2` 的旧条件，否则说书人换座后 1 号位玩家的占卜师点座位无响应。
- 玩家 + 角色面板不得在选角后直接发动。
- 公聊系统信息行首统一为 `【角色或事件】`：七类类目词与角色名 / 事件名都可直接作首标签
  （`【小提琴手】…`、`【结果】…`），不得再降级成 `【信息】角色名：正文` 的双层前缀；
  标签后不加空格、不加冒号，同义事件名由 `BOTC_SysTagCanon()` 折成一种，
  正文内部的角色 / 按钮标记不得误删。
- 猎手 / 精神病患者的判定弹窗只有 15 秒（`g_slayAskSec` 30 拍），说书人未作答自动按【否】；弹窗未收起时其他玩家不得发起同类声称（`BOTC_SlayAskBusy()`），魔像 / 贞洁者不占位。
- 【精神病患者 · 说书人驳回重选】（2026-12-25）：判定 37 是**循环**，不是一次性询问。每次声称都照常公聊播报（`BOTC_PsyPick()` 里只有一处 `BOTC_PubAnnounce`），播报完再说书人问；不驳回 / 10 秒超时 → 按该目标结算结束；驳回 → 补播「说书人要求他重新选择一名玩家」（不透露最终选择）→ 他再声称 → **必须**再播一次、再问一次，可多轮直到说书人不驳回。炼金精神病患者选定目标后必弹，驳回后必须换人（重复点原目标只提示、不算数）；真身精神病患者只要剧本里同时有炼金术士与精神病患者就弹（不要求场上存在炼金精神病患者），保留原目标也算一次正常声称，同样重新播报、重新追问。多轮沿用声称冷却与当天 `g_psyLockDay`，不得额外消耗次数；`g_psyRedoFrom` / `g_psyRedoMust` 随换位迁移、随取消声称 / 跨天 / 新局清空，不得卡掉下一次声称。
- 【炼金借用 · 疯狂标记 / 镜像双子】（2026-12-25）：token 71 的小字按来源座位显示「要疯狂成的角色」（伪造魔典 / 快照仍显示「疯狂」）；炼金借到 64 时当场弹配对面板，候选与 `BOTC_TwinPair()` 只按 `BOTC_SeatAlign()` 的双方有效阵营取反，不得假设「炼金=善良」：炼金被赏金猎人转成邪恶 + 借到 64 时必须能配一名善良对立双子，且被处决的善良一方判邪恶胜。
- 猎手用过即扣能力（2026-12-24 定稿）：命中、未命中、说书人点【否】、自动判定失效与超时，全部消耗本局这一次声称机会。
  扣能力统一走 `BOTC_SlaySpendAbility()`（只扣真猎手或魔典上写着猎手的座位），命中分支在 `BOTC_SlayKill()`、未命中分支在
  `BOTC_SlayAnswer()` 的【否】出口各调一次，`BOTC_Tick_Func` 的超时分支不得再单独扣，避免同一次声称重复记账。
- 说书人格测试角色即使使用专用身份网格、`g_roleTargets` 为 0，也必须显示【使用技能】按钮；熊孩子不得被通用“目标数 > 0”条件隐藏按钮。
- 公聊 / 私聊换行不得改回按字节或按字符数切分：必须走 `BOTC_WrapCut()` 的可见宽度口径，否则中文会提前断行、英文会溢出，`@@` / `玩家N` / `说书人：` 占位符也可能被切成两半。
- 正式开局后的公共公告、私聊、通知、字幕、时段和投票记录，行首必须是 `【角色或事件】`，
  标签后无空格；同一文本重复经过多个出口不得叠加前缀，归一化必须幂等。
- 标点与数字单位由 `BOTC_SysPunct()` / `BOTC_SysUnitFix()` 收口：句末缺句号补「。」，
  半角 `, ; ! ?` 与 `／` 折成全角、` / `，重复标点去重；数字与单位间固定一个半角空格
  （`3 票`、`15 秒`、`2 分钟`）。`----` 结构分隔线、多行文本、含颜色标签的行不改写；
  玩家公聊 / 私聊 / 邪恶频道发言不得套用系统前缀。
- 句末句读必须按**完整字符**判断（2026-12-24）：Galaxy 的 `StringLength` / `StringSub` 按
  UTF-8 字节算，取「最后一个字节」跟 `。` 比较永远不相等，正文自带句读的播报会被再补一个
  「。」变成「。。」，`BOTC_Notice()` 这类「先归一化再进私聊」的双次收口还会叠成「。。。」。
  `BOTC_SysPunct()` 的折半角、去重复标点、补句末句号一律借助 `BOTC_TextUnitEnd()` 按完整单元
  走，重复标点由 `BOTC_SysIsPunctUnit()` 判定，不得改回逐字节比较；行尾颜色 / 样式标签不覆盖
  「最后一个可见单元」，`正文。</c>` 不补。收口幂等：同一文本反复经过公告、通知、
  私聊、字幕入口只留一个句读，不得用省略号代替句读。回归脚本：
  `tools/tests/test_sys_punct.py`（含全脚本播报字面量静态扫描）。
- 选板、取名、自定义剧本、赛前统计在 `g_started = false` 时必须保持原文和原颜色；取消开局、
  胜负结算后到重开前以及第二局开始时分别核对门控，不得把赛前文本改成正式系统格式。
- 长公告续行只能按首行前缀宽度缩进，不能重复加前缀；私聊换行前后也不得重复归一化。
- 计数题（厨师 3 / 共情者 4 / 钟表匠 47 / 数学家 50 / 神谕者 53）的数字框必须走 `BOTC_NumCountText()`：空值、非数字、负数、越界、空格 / 符号 / 前导零都不能发送；不得恢复 `n > 12 → n = 9` 或把 `StringToInt("abc")` 的 0 直接发出去。共情者（4）只能是 0 / 1 / 2，酿酒师预写面板同样拦截 3~12。`BOTC_ManInfoOk()` 通用数字题路径同样不得再把越界静默改成 9：越界、空值、负数都留在面板提示重填，不发送、不落账；女祭司（125）的 1~12 座位分支保持不变。回归 `tools/tests/test_maninfo_range_guard.py`。
- 贤者（59）的两个座位必须经 `BOTC_SageSeatCheck()`：两座都填、互不相同、`g_seatOn` 为真（在场）、不能是贤者自己；不限制存活，活死均可；任一不满足都留在面板提示，不得只发一名玩家或静默关闭。
- token 面板底部固定是一排 9 个等宽按钮：全部、镇民、外来者、爪牙、恶魔、其他、已标记、
  清除全部、关闭；顶部不得再出现关闭按钮或残留热区，「常用」按钮已删除。
  点击「全部」写入筛选值 7，其余七个筛选用 `BOTC_TokTabFilter()` 的格号映射，
  不得按按钮序号直接当筛选值；改坐标时必须由布局代码统一算宽度，保证文字不截断、点击区不重叠。
- 16:10（1920×1200）可视区：自定义剧本页三颗入口（自定义角色 / 分享码 / 夜序预览）必须整颗落在
  1920 内且同一行不重叠，点击仍由 `BOTC_CustomClick()` 按句柄命中；右侧已选标题两行、
  分组标题、一行 8 格的已选列（图标与名字标签）右边缘都不得超 1920；开局 15 秒倒计时走
  `c_anchorTopRight`，1920 下完整显示。改这几处布局时同步跑
  `tools/tests/test_ui_viewport_1610.py`，不要只为 4:3 重排列宽或分组表。
- 入场播报（积分商店）彩名标签：只写开标签 `<c val="RRGGBB">` 必须能保存，落盘前由
  `BOTC_ShopIntroColorClosed()` 栈式补齐 `</c>`；已闭合的正文不得被改写或重复补，再次打开编辑框
  看到的仍是补齐后的文本。非法 6 位十六进制、没有对应开标签的多余 `</c>`、标签名大写 / 单引号 /
  多余空格、颜色标签以外的 `<…>` 与 `@` 仍按格式错误拒绝（`BOTC_ShopIntroCheck()` 返回 4，
  提示文案与预览不可用文案不变）；未购【彩色名称】时仍静默去色，补齐不得绕过颜色门。
  改动后跑 `tools/tests/test_shop_intro.py`。
- 原生同步帧白名单：`BOTC_LeaderPanelSuppress()` 在 0..39 里只显式放开 31 ConsolePanel
  （指令卡，巡逻 P）与 36 ArmyButton（F2 选择全部军队），其余帧（含 32 IdleWorkerButton、
  35 StatusUI）继续 `UISetFrameVisible(..., false)`；旧版全关已经下发过，重开一局时也要把这两帧
  放回来。APM 隐藏不得靠恢复「0..39 全关」重新实现；F2 仍选不中时先查底图单位数据是否带
  `Army Select` 标记与巡逻指令，不要再动这里。改这处跑 `tools/tests/test_native_ui_frames.py`。
- 初始单位指令卡（2026-12-24）：`assets/game/Base.SC2Data/GameData/UnitData.xml` 构建时整份替换
  底图 `UnitData`，Zergling 只允许声明 `move,Patrol`（索引 4，Row 0 Column 3）与
  `BurrowZerglingDown,Execute`（索引 6，Row 2 Column 3）两条；`Move` / `Stop` / `Hold` / `Attack` /
  `Baneling` 不得写入，否则等于把依赖默认指令卡覆盖成自定义卡，会丢 A / M 等现有按键。
  也不能留下没有 `AbilCmd` 的 AbilCmd 按钮（旧 `qiehuan` 按钮就是这类残留，会让指令卡不完整，
  巡逻 P 因此没有按钮）；观察者五条标记、桥视野、Zergling 武器移除三项必须原样保留，
  否则整份替换会丢底图配置。改这处跑 `tools/tests/test_unit_card_patrol.py`。
- 隐士配比（2026-12-23 改口）：隐士照常参与随机配板，抽到就在场；`g_hermitMinus` 掷到「-1」时只减少**其他**外来者（`BOTC_Deal` 先统计剧本内除 174 / 38 外的外来者，>0 才 -1），剧本里只有隐士一个外来者时按「-0」处理，外来者数量不变；不再出现「本局不带隐士」分支，`BOTC_PickBoardRoleKind` / 补位 / outPoolN 均不排除 174。`BOTC_StartCompCheck()` ① 也按同一剧本角色池口径计入 -0/-1，不能按当前座位是否还有其他外来者临时改判。
- 外来者校验提示（2026-12-23）：`BOTC_StartCompCheck()` 不再逐条列出教父 ±1 / 气球 0/+1 等角色修正，只报「允许开始游戏的外来者数量为 X 名，当前为 Y 名」（X 为 `BOTC_OutsiderSetupMatch` 枚举出的全部可开局数量，含基础表为 0 时的 +1 分支）。
- 原生界面不露出（2026-12-23）：31 / 36 只负责热键，`ConsoleUIContainer` 与
  `ConsoleUIContainer/ArmyButton` 在 `BotcChatHide.SC2Layout` 里必须用 `Alpha=0` + 锚点挪出屏幕，
  不得写 `Visible val="false"`（会连 F2 / A / P 一起关掉）；F2 按钮、底部指令卡、状态栏都不应在画面上出现。
- 旧角色能力表面板（2026-12-24）：`g_abDlg` / `g_abListDlg` 两套面板已整体删除，脚本里不得再出现
  `g_abDlg`、`g_abListDlg`、`g_abListIcon`、`g_abTitle`、`g_abImg`、`g_abPrev`、`g_abNext`、`g_abClose`、
  `BOTC_BuildAbility`、`BOTC_AbilityRender`、`BOTC_BuildRoleList`、`BOTC_RoleListEntry`、`BOTC_RoleListRender`。
  剧本角色表只走按玩家创建的 `g_abNewDlg` + `BOTC_AbNewRender()`；`g_abPage` / `g_jinxPage` 初值
  在 `BOTC_BuildAbNew()` 的建表循环里。回归脚本：`tools/tests/test_tools.py` 的 `DeadPanelCleanupTests`。
- 选板页时段投票残留（2026-12-24 收尾）：`BOTC_BvCount` / `BOTC_BvWinner` / `BOTC_BvReset`、
  `g_bvPm` / `g_bvPub` / `g_bvNom` 与只写不读的 `g_setPmMin` / `g_setPubMin` / `g_setNomSec`
  必须为 0 引用；回归脚本：`tools/tests/test_tools.py` 的
  `DeadPanelCleanupTests.test_board_open_has_no_setting_vote_leftovers`。
- 【局内换座位 · 恢复】（2026-12-25）：入口【换座位】按钮 + `BOTC_SeatAskStart` / `Send` / `Answer` /
  `Timeout`，交互沿用旧版（点座位 → 对方 15 秒内同意），`BOTC_ReqTick()` 必须继续递减 `g_askSec`。
  必须逐条覆盖：
  ① 窗口：进入剧本、取名结束洗完座之后可用；10 秒倒计时（`g_startPending`）一出现，点按钮只提示
  「开场倒计时开始后不能换座位」，并 `BOTC_SeatSwapClearAll()` 清掉选座 / 待应答 / 请求框；
  正式开局后按钮收起。确认发放不再关闭换座（`BOTC_ConfirmDeal` 不得调用 `BOTC_SwapCancelAll`）。
  ② 硬限制：只有玩家 ↔ 玩家直接互换。两端都必须是有效玩家座位（`2..13` 且在座真人）；
  说书人座位（格子 1）、空位、假座位一律拦下并提示，说书人本人也不能发起；不得提供移动 / 复制 /
  单向换位等其它形态。
  ③ 连续多次换座：`g_who` 始终是 `1..13` 的双射，`g_lab` 不随人搬（编号属于格子）。
  ④ 身份可见性：换座后除说书人真值行外，每名玩家只看到自己那一格的身份（`BOTC_AfterSeatChange`
  整行清零 + 自己那一格重绑），不得看到别人身份；说书人视角不受影响。
  ⑤ 魔典标记：身份 / token / 死标 / 阵营 / 状态挂在格子上，换座后随人迁移、旧格不残留；
  所有 `[SEAT]` 数组必须出现在换位函数里（`tools/botc.py check` 的换位 lint 兜底）。
  ⑥ 日志与座位号：`BOTC_SeatSwapTextRebind()` 把 `g_pmLog` / `g_chatLines` / `g_pubLog` 里两个
  `玩家N` 占位名互换，历史记录仍指向同一个人、只换成新座位号（`BOTC_SeatLabelSwapText` 按「玩家 +
  完整数字」解析，不能用两次子串替换）。
  ⑦ 聊天序号：公聊 / 私聊前缀、投票、发言顺序都按 `g_lab[当前格]` 取号，跟着换座走。
  ⑧ 清态：换局 / 重开（`BOTC_ResetGameVars`）、退回剧本选择（`BOTC_BoardOpen`）、进入剧本
  （`BOTC_BoardFinish`）、切阶段（`BOTC_SwapCancelAll`）都不得残留换座状态。
  ⑨ 说书人工具与换说书人交接不受影响：`BOTC_SeatSwap` 不切板、不碰格子 1，
  `BOTC_TellerHandover` 仍走专用通道。
  ⑩ 与【游戏配置 · 是否开启换座位】联动：开关只有一份 `g_swapOn`，存储字段沿用 `opts/swp`
  （缺 key 默认开启）。关闭时局内不显示【换座位】按钮，`BOTC_SeatAskStart` / `BOTC_SeatAskSend`
  只回「换座位功能未开启。」且点座位不写 `g_askFrom`；换座进行中关闭开关，
  `BOTC_SwapCfgClick` 立即 `BOTC_SeatSwapClearAll()` 清掉选座 / 待应答 / 请求框。
  回归脚本：`tools/tests/test_seat_swap_restore.py`（36 条）。
- 教派投票写入点 `BOTC_CultVoteAt()` 虽然当前 UI 入口不可见，仍是角色 106 规格与 `role audit` 的必需函数，
  只能随角色 106 一起调整，不得当作死代码删除。

- 阵营配色（2026-12-24）：六类阵营色只在 `BOTC_TeamRgb()` 上方的 `c_teamRgb*` 常量区定义；
  `BOTC_RoleTeamColor()` / `BOTC_RoleHtml()` / `BOTC_KeyColor()` / 板面信息行都从调色板取色。
  分类标题传的是阵营下标，别再传分类里第一个角色的下标——否则「邪恶阵营·爪牙」「邪恶阵营·恶魔」
  和传奇 / 奇遇标题会显示成天蓝。板面信息行与私聊 / 频道里的角色名必须与阵营色一致；
  改这处跑 `tools/tests/test_team_palette.py`（含 173 / 175 / 182 / 183 四个新登记角色名与
  `g_tipLine` 静态色号锁定）。
  详情页正文（`g_tipLine`）里的角色名同样按阵营取色：20 个邪恶角色名原先写成天蓝，已全部改为
  爪牙 `FF4500` / 恶魔 `FF0000`，测试按 `FIXED_TIPLINE_BLUE_EVIL_ROLES` 逐条断言，
  新增或回写成天蓝会直接失败；外来者与镇民同为天蓝属有意统一，不算错色。
- 自定义角色名上色（2026-12-24）：六类自定义角色名（镇民 / 外来者 / 爪牙 / 恶魔 / 传奇 / 奇遇）
  在聊天、日志、提示里必须显示所属阵营的调色板色；候选由 `BOTC_KwCustomRebuild()` 重建，
  只在角色库读档、切换剧本、改名 / 删除 / 改阵营后触发生效，渲染时不得重新扫描 301..500。
  ① 长词优先：自定义「疯子助手二号」必须整体按奇遇色显示，单独的「疯子」仍是外来者天蓝；
  ② 内置优先：自定义名与内置同名、或是内置关键词的子串（如「小恶」对「小恶魔」）时不参与，
  内置角色配色完全不变；③ 没有自定义角色时 `g_kwN == 0`，静态关键词表不增长；
  ④ 重复读档 / 重复重建不重复追加，同名自定义角色只保留角色 ID 最小的一个；
  ⑤ 完全由颜色标签字符集组成的名字（如「c」「val」）必须跳过，`<c val="RRGGBB">` 不得被拆坏；
  ⑥ 改名、删除、改阵营后旧名字立即退出、新名字按新阵营色生效。
  回归脚本：`tools/tests/test_custom_keycolor.py`（真实函数体 + 字符串原生函数桩）。
- 【图书管理员 · 没有外来者取消键】（2026-12-26）：首夜信息面板（`g_miRole == 61`）的【取消】/ 右上角 X
  按官方「0」分支处理，`BOTC_MiUserCancelApply()` 必须转给 `BOTC_MiFnNoOutsider()` 私聊
  「【信息】你得知没有外来者。」，不得当成「放弃、不发信息」。这一分支没有候选座位，不打
  外来者（2）/ 错误（3）token，并先 `BOTC_FirstInfoTokensClearSource(seat, 1)` 撤掉本能力者
  上一轮自动放置的标记再重绘魔典；洗衣妇（0）/ 调查员（2）/ 祖母（22）/ 双子配对 / 麻脸巫婆 /
  洗脑师的面板仍不得出现取消键，收回唤醒等自动清理走 `BOTC_MiCancelApply()` 不得发这条信息。
  回归脚本：`tools/tests/test_librarian_no_outsider.py`（10 条）。

## 私聊与加入审批

- 维齐尔无能力且无人声称时不得产生投票私聊播报。
- 私聊加入两阶段审批的 `g_joinAskFrom` / `g_joinAskSess` 必须与 `g_joinPending` / `g_joinWho` / `g_joinTell` 同步清理：任何解挂房间的路径（`BOTC_JoinVoid()`、强制关闭、解散、离开、屏蔽、新局重置）都要收掉成员预审批框，`BOTC_ReqTick()` 的逐拍校验负责兜底；漏清会让房间永久卡在「正在处理加入」。

## 玩家管理（观察者 / 禁言 / 踢出投票）

- 观察者名单（`g_obsHandle` / `g_obsP`）与黑名单（`g_banHandle` / `g_banKicked`）互不影响：
  同一个人可以只在一边，观察者不踢出、黑名单照旧踢出；两边的通报顺序必须是黑名单在前
  （`BOTC_Init()` 里 `BOTC_BanCheck()` 早于 `BOTC_ObsCheck()`），被黑名单踢出的座位不得再出观察者通报。
- 观察者被任何玩家（含说书人）点【踢出玩家】都必须跳过投票并弹 `BOTC_ObsKickAskOpen()` 二次确认：
  取消后什么都不发生（不记冷却、不发公告、不踢人）；确认后立即踢出，且开局前 / 开局后的座位清理
  与投票通过完全一致（`BOTC_KickRemove()` 唯一出口）。`-kick` 选座入口同样生效。
- 普通玩家的踢出投票：发起人默认是赞成票，自己那份【是】/【否】不再出现；票数与门槛、
  60 秒超时、提名阶段拦截、按目标累计冷却都保持原样。发起人被踢目标就是自己时不记默认票。
- 说书人的【禁言】只在 `g_started` 为真（10 秒倒计时走完）后可用，倒计时内点击只提示；
  下拉默认 1 分钟、可选 2 / 3 / 4 / 5 分钟，确认后公聊播「说书人禁言了某玩家」，
  禁言期内该玩家公聊被 `BOTC_MuteAllow()` 拦下并收到剩余秒数提示，到点自动恢复；
  禁言不影响私聊、提名发言权、屏蔽关系与说书人本人。换局清零，第二局不带过去。
- 观察者确认框与禁言下拉的点击由 `BOTC_PlayerAdminClick()` 在阶段锁之前分发，提名阶段也能用；
  两个弹窗都只对本人可见，第二局统一收起，不残留待确认状态。

## 死亡、胜利、退出与新局

- 召唤师成功创造恶魔前，场上无恶魔不得直接判善良胜；召唤失败才由善良阵营获胜。
- 召唤师未成功召唤、死亡或失去能力时不自动判胜，只提示说书人并交由说书人手动裁定。
- 【呆瓜（63）/ 月之子（36）· 死亡选择】死亡公开后无论是否中毒 / 醉酒都必须自动弹面板：普通死亡 60 秒（120 拍）内由本人选择，暴乱链生效当天的被提名致死按 3 秒（6 拍）；超时关闭玩家面板并转说书人点座位代选（不能静默跳过）。中毒 / 醉酒只让本次选择无效（私聊说书人标明「本次公开选择无效」），弹窗与流程仍要走完；复活、跨天、入夜、换座与新局不得残留 `g_dcOn` / `g_dcSt` / `g_dcSec` / `g_dcStSeat` / `g_dcRiotSeat`。
- 【认知偏差 · 死亡触发选择】悟道者（118）/ 提线木偶（93）以为自己是呆瓜（63）/ 月之子（36）时，死亡公开后同样自动弹面板、同样计时、同样超时转说书人代选，但选择结果不产生真身效果：不判胜负（呆瓜选到邪恶不结束游戏）、不击杀（月之子天亮不杀人）、不打标记；说书人私聊带「认知偏差·」前缀，玩家侧文案与真身一致。真呆瓜 / 真月之子仍只走一条路（不重复弹窗）；认知身份不是这两张卡（例如以为自己是镇民 / 隐士 / 圣徒 / 瘟疫医生）时不触发；换座、复活、跨天、入夜与新局后 `g_dcCog` 必须清空。
- 【呆瓜（63）· 判胜口径】（2026-12-24）：`BOTC_KlutzTargetEvil()` 只读目标的真实阵营（`BOTC_SeatAlign()`：身份自带阵营 + 善良 14 / 邪恶 15 token + 革命者共同阵营），唯一例外是目标带半兽人（107）的「失足」127 时视为邪恶；陌客 / 间谍的伪装登记（`g_pairAlign`）、蛊雕蛊毒 198、灵言师「转为邪恶」103 等被视作邪恶的链路一律不参与判胜。命中「失足」时说书人私聊提示写明「目标带半兽人「失足」标记 → 视为邪恶」，公聊 / 提名队列的玩家侧文案仍只有「公开选择 X」，不得泄露身份或阵营。回归脚本：`tools/tests/test_klutz_win_align.py`。
- 第二局不得残留死亡、票、token、面板状态或上一夜技能状态。
- 死亡、复活、处决、提名 / 投票结果、胜负、身份 / 阵营转换和重要技能结果除字幕或点击反馈外，
  还必须核对原有公共公告、私聊留档、时段或投票日志未丢失；普通点击提示仍可只显示而不进正式日志。
- 中途退出玩家的座位在正式开局后必须保留到说书人点【重新开始】；`BOTC_WinRestart()` 调用 `BOTC_ClearLeftSeats()` 之后 `BOTC_BuildSeatList()` 才允许把他从座位表里去掉。已死亡者退出必须把红叉改成蓝叉，活着退出补蓝叉；两者都不再显示「（已退出）」后缀。
- 说书人退出的交接与封盘：正式开始前由 `BOTC_TellerLeftHandover()` 按 `stats.s` 自动交给在场真人（并列取玩家号较小者），必须走 `BOTC_TellerHandover()` 并调用 `BOTC_HideSeatRelease()`，不得只改 `g_teller`；正式开始后不再交接，改为平局封盘（`g_winDraw`），不记场次 / 积分、不弹评分、禁止【重新开始】。
- 牙噶巴卜死亡 token（133 / 槽位 158）不得回写共享死亡类型表 `g_deathKind` / `g_deathByDemon`：
  白天记的那一份只在本次落账里按「白天 / 非恶魔杀」处理，夜间记的仍是「夜间 · 恶魔杀」。
  白天打上后不得触发镇长替死弹窗，夜间打上仍要拦截；否则白天一次击杀会把槽位永久改成
  白天死因，之后夜里打 token 只剩一枚亮着的标记、不落账也不在 `BOTC_DawnResolve()` 补结算。
- 镇长替死（`BOTC_MayorVictimAt()`）后原目标座位不得残留死亡 token 和 `g_deadPending`：
  手动点亮「死亡（牙噶巴卜）」再替死时，原目标并没有死，标记必须撤回，下次天亮也不得被
  `BOTC_DawnResolve()` 当成「挂着死亡标记但没登记」补公布成假死。
- 镇长替死的目标限制（既定规则，2026-12-24 复核）：只能选「今晚必死」的玩家；
  带无敌 / 免死而不会死亡的目标（士兵、僧侣、旅店老板、水手等）由
  `BOTC_NightDeathSure(v, true)` 预检拦下并提示换人，不得为了让镇长活下来把死亡转给不会死的人。

## 脚本、数组与自定义板

- `BOTC_NomPick()` 新增循环前先声明局部变量 `i`。
- `BOTC_CustomSyncBoardRoles()` 调用后定义的 `BOTC_CustomRoleVisible()`；必须保留前置原型，否则整个自定义脚本（分离构建下为包内成员 `BOTC_CustomLogic.galaxy`）编译失败、所有脚本不运行。
- 新角色索引必须同步全部表、循环、资源、板子和重置逻辑；具体表长和扫描边界以 [role-index.md](role-index.md) 为准，不得套用统一的“173/174”旧结论。
- **实验性角色 174 的扫描放行**：隐士在限（147）初始外来者计数、戏子（改）169 善良判定、食人族自动获得、入殓师 × 小怪宝接管与死亡 token 来源五处按 `r == 174 || r <= 172` 显式包含；改这些函数时不得图省事写成 `<= 174`，否则 173 奇遇和 175 以上会一起被带进来。详情页 `g_tipRoleAt[174]`（28 行，`g_tipP2At[174] = 21351`）、关键词 `g_roleKey[174]`、`g_roleAbilCat` 的 `175×31` 容量与 `botc_tk174.dds` 由 `tools/tests/test_hermit_completion.py` 守卫。
- **隐士（174）规则回归**（2026-12-18）：① 剧本里没有的外来者、174 自身、143..146 不得被隐士获得，外来者 5 名以上时仍全部拥有；② 隐士死亡后只剩类别 21「死后能力保留」（15 / 101 / 83）与类别 22「死亡触发能力」（137 / 16 / 63 / 61 等），其余外来者能力查询返回 false，且隐士死亡时的瘟疫医生 × 红唇女郎相克仍照常结算；③ 隐士照常参与随机配板，掷到「-1」时只减少剧本内其他外来者，没有可减对象时按「-0」；未被抽进场时仍能作为不在场身份发给恶魔；④ 角色列表有异端分子（101）时麻脸巫婆不能创造隐士；⑤ 酒鬼 / 疯子认知下玩家仍只看到「以为的角色」，其他外来者能力照常。改 `BOTC_HasAbility()`、`BOTC_PickBoardRoleKind()` 或 `BOTC_HagApply()` 时必须重跑这五条。
- **随机配板与手动配板口径一致**（2026-12-24，审计 15 条收口）：
  ① 随机一键发牌（`BOTC_Deal()`）与手动【随机选择】（`BOTC_RsRandom()` / `BOTC_RsApply()`）的阵营名额只能来自
  `BOTC_CompPlanBuild()`；手动配板选堤丰之首（111）时爪牙 +1 并重排邪恶段、选无神论者（83）时 0 邪恶、
  选巡山人（77）自动补落难少女（82）、选唱诗男孩（108）自动补国王（104）、选隐士（174）按本局掷到的 -1 扣外来者，
  上述任一条不得只在随机一键路径生效；
  ② 每条设置调整的播报与实际名额一致：出现「男爵 / 气球驾驶员 / 隐士在场」时该角色必须真的发出去；
  夹断（善良座位上限、剧本外来者池不足）与「未生效」必须写明；收尾链路只留一条配比汇总
  「【配比】实际发放：…」（按座位真身重数），不得再出现「【配比】最终：…」，调整提示也不能连带消失；
  毕业考试（18）例外：`BOTC_BoardManualOnly()` 为真时 `BOTC_CompPlanFlush()` / `BOTC_CompFinalActual()`
  直接返回，手动配板零配比播报（计算与夹断不变）；
  ③ 军团局（94）的善良座位数按 `n - 军团人数` 计算，不得被 `n - mc - 1` 覆盖；
  ④ 外来者兜底不得绕过 `g_scrUsed` 去重、100/101 与戏子（改）互斥、无神论 5% 限制；
  ⑤ 自定义角色「+N 爪牙」真正多出一名爪牙（善良发座起点 `pos` 同步前移），「±N 未生效」时提示写明未生效；
  ⑥ 提线木偶（93）移动时交换两格真实身份（`g_mark` 互换 + 118 / 179 随行），真实牌组不增不减；
  ⑦ 抽不到恶魔 / 爪牙 / 镇民时魔典回滚并提示「本次发牌未完成」，不留下半成品；
  ⑧ 线上剧本池窄于配比时，随机一键与实际发牌都按池收敛，开局校验不再因外来者数量不符而无法开始；
  ⑨ 教父（39）的 ±1 方向只在剧本真的含 39 时掷（`BOTC_RsOpen()` 的 `BOTC_BoardHasRole(39)` 闸门），
  打开【手动配板】不再播报方向；板 18（毕业考试）角色表无 39，纯手动配板零教父提示，
  教父真被勾进本局后由 `BOTC_CompPlanFlush()` 播「教父在场 → 外来者 ±1」，与随机一键同口径。
  回归脚本：`tools/tests/test_deal_comp_consistency.py`（29 条，含旧缺陷复现）、
  `tools/tests/test_godfather_manual_hint.py`（10 条）。
- 新角色已加入当前自定义板时，必须同步进入 `g_boardRole[7]` 和【赋予能力】；不得出现“板子上有、赋予窗口没有”的板子缓存不同步。
- **自定义剧本分享码**（2026-12-20，2026-12-22 修订）：① 仅内置角色（镇民 / 外来者 / 爪牙 / 恶魔）的剧本能生成 87 字符以内的码，收发往返后角色集合一致；② 含 `301..500` 自定义角色时导出必须提示「该剧本带有自定义角色，无法分享」且不显示码；含 173 / 175 奇遇或 176..178 传奇时**不再阻断**，导出自动跳过这些角色、其余照常生成，状态栏报出忽略个数，导入端仍拒收这些 ID；③ 实机导出的旧码（2026-12-20 首版，校验和按 `StringFind` 1 基下标计算）必须仍能导入，例如 `B7A2X22232425262728292A2F2G2J2K2M2N2P2Q2R2S2T3E3G6F6H7E7N7T7V8W`（28 个角色），不得再误报「必须以 B7 开头」；④ 导入端改坏校验和、混入 `0/O/1/I/L`、超 87 字符、角色数不足 3、没有恶魔、重复角色、超分类上限、未知 ID、含自定义 / 传奇奇遇 ID 都必须报出对应原因，且 `g_shareParsedN` 保持 0、槽位内容不变；⑤ 目标槽位已有角色时第一次点【导入到槽位】只提示，同一个码再点一次才覆盖，换码后重新进入确认；⑥ 导入成功后剧本名默认为「分享剧本 + 日期」、私货商人规则被清空、bank 已落盘，关闭面板再打开同一槽位内容一致；⑦ 关闭自定义剧本页时分享码面板一并收起，不残留可点击控件。回归脚本：`tools/tests/test_share_code.py`。
- **自定义角色夜序插入**（2026-12-20，方案 A+B+C）：① 自定义剧本页【夜序预览】只有说书人能开，打开期间点击不穿透到底层编辑器，关面板 / 退剧本页一并收起；② 两栏「首个夜晚 / 其他夜晚」只显示名字，内置行灰显固定，自定义行可选中、上移 / 下移 / 移出；③ 同一数字位次的内置角色是整组，自定义角色只能整组前 / 后插入，上移一次跨过整组、不会落进组内两人之间；④ 放入后默认在该侧最底部，首夜与其他夜各自独立、互不影响；⑤ 「恢复默认」= 各侧已插入的自定义角色回到底部并保持插入，不是清空；⑥ 只有当前剧本已勾选且可见的自定义角色能插入，读档 / 存档 / 清理同口径过滤，取消勾选或删除角色会清掉它的插入键；⑦ 没有插入键的自定义角色不自动唤醒、也不出现在夜序面板与入夜提示里，由说书人从魔典手动唤醒（旧 `nm` / `ab` 已删除，升级后需要重新插入）；⑧ 插好后的顺序必须与游戏内夜序面板、入夜提示、自动唤醒顺序一致（统一 `base × 100 + sub`）；⑨ 切换剧本槽位 / 第二局 / 换说书人不残留上一份插入位置；⑩ 自定义剧本备份机制已永久取消，本次不得为插入位置新增任何备份键或恢复分支。回归脚本：`tools/tests/test_custom_night_order.py`（57 条）。
- **夜序预览长列表与尺寸**（2026-12-20 追加）：① 面板必须是 `1560×1000` 以内的 `c_anchorCenter` 居中弹窗（偏移 `(0,-20)`），任何分辨率（4:3 1600 / 16:9 1920 / 16:10 2133，内部 UI 高固定 1200）下底排按钮（恢复默认 / 关闭并保存）都在屏内，不允许再出现旧的 `1900×1300 @ topLeft(370,106)`；② 两栏一屏 14 行、行高 50，超出部分只用 ▲ 上一页 / ▼ 下一页 按整页翻页（2026-12-22 起
两侧竖直滚动条已删除）；③ `BOTC_CPvPages()` / `BOTC_CPvPageStart()` / `BOTC_CPvPage()` 保证
页首行对齐 14 的整数倍、首页 / 末页点到头不动、两栏各自独立、所有行都至少出现在一页里
（末页不足 14 行时下方留空）；④ 本版本没有原生滚轮事件，代码里不得出现 `MouseWheel` 绑定；⑤ 【关闭并保存】只有 `g_cPvDirty` 为真才写盘，写盘走 `BOTC_CustomSaveBank()` → `BOTC_CustomInsSave()`（只写 `nv` / `nf{ID}` / `no{ID}`）并用 `BOTC_CustomInsVerifySaved()` 回读校验，失败提示「保存失败」且面板不关；没改过时等同关闭、不写盘；没选槽位时提示且不写；⑥ 保存后重新进槽位读档（`BOTC_CustomInsLoad()`）的顺序与保存前完全一致；⑦ 尺寸自检：`c_pvW ≤ 1560`、`c_pvH ≤ 1120`、`DialogCreate` 必须使用 `c_anchorCenter`、所有控件 `y < c_pvH`。回归脚本：`tools/tests/test_custom_night_order.py`（`PagingTests` / `SaveCloseTests` / `SaveLoadRoundTripTests` / `PreviewLayoutTests`）。
- **夜序预览四个实机问题 → 删除滚动条**（2026-12-22，`fix/custom-night-order-preview-bugs` 后由 `feature/custom-night-order-preview-paging` 收口）：① **两侧竖直滚动条整体删除**——轨道 / 滑块 / 三枚透明点击区（`g_cPvTrack` / `g_cPvThumb` / `g_cPvThumbBtn` / `g_cPvPageUp` / `g_cPvPageDn`）、拖动状态（`g_cPvDrag` / `g_cPvDragY0` / `g_cPvDragShift0`）、已删除的 `BOTC_NewClickZone` / `BOTC_CPvThumbH` / `BOTC_CPvThumbTop` / `BOTC_CPvShiftAt` / `BOTC_CPvScrollDrag` / `BOTC_CPvTrackX`，与 `DlgDrag` 里的滚动条分支全部不得再出现；翻页只走 ▲ 上一页 / ▼ 下一页，`BOTC_CPvPages()` 算总页数（空列表 1 页）、`BOTC_CPvPageStart()` 对齐整页并夹 0..末页、`BOTC_CPvPage()` 首页 / 末页原地不动，`BOTC_CPvPageRender()` 刷新「第 X / Y 页」并给到头的按钮置灰；② 翻页按钮从 130 加宽到 170（`x + 384` / `x + 560`，右边缘 `x + 730` 不越栏宽），文字不得被省略号截断；③ **上移一次跨过内置整组后必须还能下移回来**——`BOTC_CInsMove()` 与整组交换时 `g_ordMoveRole` 和 `g_ordMoveBase` 一起换，只换角色会让整组带走自定义角色的旧位次，导致「只能上移、无法下移」；到顶 / 到底 / 该角色还没放进这一栏时都要私聊提示说书人，不能静默；④ 底排删除 `关闭` / `放入首个夜晚` / `放入其他夜晚`，只留 `恢复默认` + `关闭并保存`（唯一的保存出口，没改动时等同关闭），放入某栏改成点该栏「＋ …（未加入，点击放入）」的行。回归脚本：`tools/tests/test_custom_night_order.py`（`PagingTests`、`PreviewClickTests.test_page_buttons_route_per_column`、`PreviewLayoutTests.test_scrollbar_removed_without_dead_code` / `test_page_buttons_wider_after_scrollbar_removal` / `test_page_label_sits_in_column_header` / `test_page_label_and_button_state_follow_page` / `test_bottom_row_keeps_only_default_and_save` / `test_move_buttons_report_boundary`）。
- **自定义角色 · 允许公开声称 P0**（2026-12-24）：① 编辑器【允许公开声称】`g_cMgrClaimBtn` 只在自定义角色且 team 0..3 显示，切到传奇 / 奇遇自动复位并隐藏，默认关闭；② Bank 键 `cl{角色ID}`，无键按关闭处理，清空槽位 / 删除角色 / 旧槽位迁移都删除该键，重名新角色不会继承幽灵开关；③ 手工改 Bank 给传奇 / 奇遇开开关时，读档 / 渲染 / 点击 / 保存统一按 `BOTC_CustomRoleClaimable()` 收敛为关闭；④ 同一剧本最多 10 个，编辑器第 11 次勾选拒绝并提示「本剧本最多 10 个自定义角色可开放声称，请先取消一个」；绕过编辑器最多只显示角色 ID 升序前 10 条并给说书人一次提示；⑤ 声称面板第三行独立控件（Y=338、一行 10 格 `g_cClaimBtn`），不复用固定槽 50..63 与身份网格 0..49，其它身份网格打开前 `BOTC_PickFilter()` 按玩家藏掉这一行；⑥ 标题固定「声称一个身份（内置 a 项 / 自定义 b 项）」，a / b 取实际显示条数，均为 0 时显示「本局没有可以公开声称的角色」；⑦ 一次点击直接公开声明，公聊 + 字幕 + 说书人私聊各一行，不写魔典、不发 token、不动身份与能力层；⑧ 每人每角色每天一次（`g_cClaimDay` 比对 `g_dayNum`，次日自动清零，不同角色各算各的），每次声明都走 15 秒声称冷却（`BOTC_DeclareCdSet()` 30 拍）；⑨ 提名阶段 `g_phase` 1..6 照常可用（与猎手同口径），毕业考试 / 夜晚 / 小提琴手讨论期沿用现有拦截；⑩ 失忆者（73）在场只放开内置入口；重名时显示 / 播报为「角色名（自定义 角色ID）」，否则统一「角色名（自定义）」。回归脚本：`tools/tests/test_custom_role_claim.py`。
- **单数组声明必须 < 65536**：Galaxy 运行时按 16 位截断超限数组，`BOTC_Init` 清空时直接报「数组索引越界」，初始化中断、所有自定义按钮不出现（2026-11-26 实机事故；当时私聊日志 14×5000=70000）。现在 `find_array_capacity_errors()` 会对声明长度 >= 65536 直接报错，加数组前先跑 `check`。板子表按连续板号单表存放：`g_boardRole[38656]`（151 板 × 256）、`g_boardRoleN[151]`、`g_boardLegacy[1208]`、`g_boardLegacyN[151]`，直接按板号索引；板号超过 150 或再扩区间时必须重新核算 256 倍后的长度，超过 65536 就必须拆表。
- **角色 ID 区间与旧档迁移**（2026-12-16）：内置 `0..300`、玩家自定义 `301..500`、原创 DLC `501..1000`，角色索引数组统一 1001。改号或扩容后必须验：① 旧 Bank（旧键 `n0..n199` 对应角色 `1000..1199`）读回后角色名 / 图标 / 能力文本 / 配板修正 / 强制入场角色齐全，旧键已删除且不再复活；② 旧自定义剧本 `custom{1..12}` 里的 `r{i}` 与强制入场 ID 迁移到新号；③ 官方 1–50、自定义 7、DLC 51–150 三段角色池各自放行 / 拒绝正确，`BOTC_BoardPoolAudit()` 越界拒绝开局；④ 第二局重开后自定义角色仍可用、无残留。回归脚本：`tools/tests/test_role_id_ranges.py`。
- **Galaxy 对象引用池**：运行时创建的 `text` / 对话框对象共享引擎引用池，超限时 `ScriptError.txt` 报 `Galaxy目标引用数溢出`，所有触发器一起失效（按钮全死，2026-12-03 事故：常驻约 2 万条角色详情 text，清日志时再建 4200 个 text 顶爆）。静态文案一律用 `string` 常量数组，不要开局批量 `StringToText`；日志容量（公聊 5000 / 每人私聊 900 / 投票 500）按该池余量定，扩容前先核对运行时对象数。

- **自定义 token 定义与分配 V2**（2026-12-26，只存不用）：① 编辑器【自定义 token】只在选中自定义角色时可见，
  弹窗 3 行「名称 + 能力循环 + 删除」，名称留空行不启用，每角色最多 3 枚（第 4 行输入不生效）；
  ② 删掉中间一枚后保存，剩余两枚序号重排、重开编辑器不出现幽灵 token；③ 存盘键固定
  `tk{ID}` / `tkn{ID}_{i}` / `tks{ID}_{i}` / `tkk{ID}_{i}`，与角色库现有 `t{ID}` / `tip{ID}` 按整键名区分；
  清空角色名（删除角色）后该 ID 的 `tk*` 键全部消失，重开不会复活；④ 旧存档无 `tk*` 键 = 没有自定义 token，
  不迁移、不报错；手工把数量写成 7 / 能力写成 9，读档后数量钳到 3、能力钳到「无」；⑤ 板 7 且剧本含该角色时
  `g_cTokN` 等于有效 token 数，`g_tokRole` / `g_tokBindRole` 落在 `301..500`、槽位落在 `256..447`，
  图标取 `BOTC_IconName(角色)`；⑥ 板 1 / 6 / 18 / 101 等非板 7 一律 `g_cTokN == 0`，256..511 元数据全空；
  ⑦ 剧本自定义 token 总数超过 192 时按 `g_boardRole[7]` 顺序分配前 192 枚，说书人收到一条截断提示且只发一次；
  ⑧ 重复调用 `BOTC_CustomTokSync()` 结果一致，分配没变时已放置的标记不被清掉；定义 / 剧本变化导致分配变化时才重建；
  ⑨ 换板 / 换局 / 取消正式开始由 `BOTC_GrimClearAllRows()` 调 `BOTC_CustomTokRelease()` 清空台账；
  ⑩ 本版**零行为变化**：`BOTC_SeatDead` / `BOTC_PendingRevive` / `BOTC_TokIsImpairTok` 未接入，
  没有面板分类页、没有放置入口、伪造魔典与抄录快照仍不显示自定义 token。
  回归脚本：`tools/tests/test_custom_token_persist.py`、`tools/tests/test_custom_token_alloc.py`。

- **自定义 token 面板分类页与放置 V3**（2026-12-26，只展示 + 说书人手动放）：
  ① 板 7 且 `g_cTokN > 0` 时 token 面板底部出现第 8 页签【自定义】，板 1 / 6 / 18 / 101 与非板 7 一律不出现；
  伪造魔典面板也不出现；页签消失时筛选值自动退回「全部」；底部 10 个按钮等宽排开，不与翻页行重叠；
  ② 说书人在自定义页点一格 → 该座位出现对应 token；再点一次 = 撤销；同一座位放 2 枚不同角色的自定义 token
  互不顶掉；③ 一页 35 格，翻到第 2 页再翻回来、来回切分类、改搜索词，点到的永远是当前页画出来的那一枚
  （`g_tokCellTok` 整表重建，空格恒为 -1，换局 / 换板由 `BOTC_GrimClearAllRows()` 清空）；
  ④ 玩家（非说书人）切到自定义页点格子只收到「仅说书人可放置 / 撤销自定义 token。」提示，
  不写标记、不发私聊、不重绘魔典；⑤ 未分配槽位（`g_cTokN` 之外）、DLC 预留 448..511、内置 0..255
  一律不响应自定义入口；⑥ kind 0 的 token **完全不影响**生死 / 复活 / 中毒醉酒 / 唤醒 / 胜负，
  kind 1..3 在 V3 同样只写标记（自动化留到 V4–V6）；⑦ 魔典 4 小格与「查看座位」文本都能看到已放置的
  自定义 token，图标取绑定角色图标、短名取自定义短名（空则角色名前 4 字）；伪造魔典与抄录快照仍不显示；
  ⑧ 与内置 token 共存：同一座位同时有内置标记与自定义 token 时互不覆盖，撤销自定义不动内置；
  ⑨ 【清除全部】把该座位的自定义 token 一起清掉，只剩自定义 token 时不再误报「没有可以清除的标记」。
  回归脚本：`tools/tests/test_custom_token_panel_v3.py`。

- **自定义 token 死亡自动化 V4**（2026-12-26，只接 kind 1）：
  ① 夜间给存活玩家放死亡类自定义 token → 当夜不再被【唤醒下一个】列出（`act == 4` 的守鸦人 / 报丧女妖
  这类死亡触发能力仍唤醒），天亮统一播报死讯 + 红叉，且同一格只播一次；
  ② 白天放 → 当场公开死亡（红叉 + 音效 + 公屏），声称面板立刻切死后条目；再次落账不重复播报；
  ③ 死亡后胜负计数、提名、投票一律按已死（`BOTC_SeatDead` / `BOTC_SeatRegDead` / `BOTC_SettledDead`）；
  夜晚 pending 阶段只登记不计数，天亮公开后才计入胜负；
  ④ 与内置死亡 token 互斥：先内置后自定义、先自定义后内置两种顺序都只保留一枚，
  另一块的那一格被自动撤掉；撤掉自定义死亡 token 等于复活（死亡记录、pending、红叉一起清）；
  ⑤ 死因归因看 token 绑定的自定义角色（2026-12-27 口径，见 `BOTC_CustomTokBoundDemon`）：
  绑定角色阵营 = 恶魔（3）→ `byDemon = 1`，按「恶魔能力造成」记，报丧女妖 / 贤者 / 唱诗男孩「国王被恶魔杀」/
  祖母联动照常触发；非恶魔绑定 → `byDemon = 0`（夜间「夜间 · 其他」、白天「白天 · 非恶魔」），
  这些恶魔击杀派生一律不触发。`g_deadType` 固定 `-1`（不写任何内置死因行 / 内置死亡标记 11 / 56 / 57），
  所以内置「小恶魔那一刀」闸门（`g_deathImp[g_deadType]`）永远不会为自定义死亡打开；
  ⑥ 【硬约束】自定义角色本身没有「小恶魔传位」和「僵怖假死」能力：**即使 `byDemon = 1` 也不传位、不进假死**。
  击杀小恶魔只记一次死亡（`g_deadType = -1`、不弹传位面板、不判胜负），击杀僵怖直接落账
  （`g_zombFake` 保持 false、不消耗「已用过假死」、不写假死待公布）；
  ⑦ 保护（2026-12-27 口径）：僧侣（9）/ 士兵（11）**只在绑定自定义恶魔时生效**（挡住 → 标记自动撤掉、不落死亡）；
  非恶魔绑定不被它们保护；其它免死 / 保护沿用内置死亡 token 口径只提示、不硬拦；
  ⑧ 镇长（12）替死（2026-12-27 口径）：夜间死因走 `BOTC_MayorTakeOver`，与内置死亡 token 同一条通道 ——
  答【是】把同一枚自定义标记原样转移到替死者再落账，答【否】按同一归因重放自定义落账；
  白天死亡不弹镇长；
  ⑨ 换座后死亡记录与来源标记跟着人走，换说书人只出现在真值行；换局 / 换板 / 第二局全部清空；
  角色 / 板子变化导致分配重建时（局中）已由自定义死亡 token 记下的死亡一并撤销，不留没有标记支撑的死讯；
  挂起中的镇长替死（`g_mayorAskCTok`）随 `BOTC_MayorClear()` / `BOTC_CustomTokRelease()` 一起清回；
  ⑩ kind 0 / 2 / 3 仍然只写标记（复活留 V5、醉酒中毒留 V6）。
  回归脚本：`tools/tests/test_custom_token_death.py`。

- **自定义 token 复活自动化 V5**（2026-12-26，只接 kind 2）：
  ① 夜间给已公开死亡的玩家放复活类自定义 token → 当夜按存活（可被唤醒、可被选为目标、
  胜负死亡数先不算），天亮自动复活：红叉撤掉、只播一次、一次性能力恢复（限次能力可再用）；
  ② 白天给已公开死亡的玩家放 → 立即复活（与 113 白天分支同一段收口），红叉无残留；
  ③ 放在没死的座位上 → 天亮静默撤标，无公屏播报、无说书人私聊、不改生死；
  ④ 与内置 42 / 43 / 113 并存 → 只复活一次、只播一次，两边标记一起清干净；
  ⑤ 与自定义死亡 token 同座：已公开死亡时复活优先（死亡 pending 被 `BOTC_ClearDeath()` 清掉，
  不重复播报）；还没公开死亡时队列 ① 先撤复活标记，队列 ③ 照常公布死亡，V4 死亡链路不失效；
  ⑥ 撤销复活 token 只撤标记、不改生死；换局 / 换板 / 角色变化（分配释放）后不留任何复活状态；
  ⑦ kind 0 / 3 仍然只写标记（醉酒中毒留 V6）。
  回归脚本：`tools/tests/test_custom_token_revive.py`。

- **自定义 token 醉酒中毒自动化 V6**（2026-12-26，只接 kind 3，合并档）：
  ① 给存活玩家放「醉酒 / 中毒」类自定义 token → 该座位立刻能力失效（信息可错、主动 / 被动技能都不生效），
  夜间仍会被唤醒（面板照开）；判定收口是既有的 `BOTC_TokIsImpairTok` / `BOTC_SeatHasImpairMark` /
  `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsPoisonedOther`，不新增结算；
  ② 撤掉同一枚 → 同一拍内 `BOTC_SeatImpaired` 回到 false，能力恢复（毒醉状态只存在 `g_cTokOn`，无第二份记账）；
  ③ 在场存活的无神论者被拦在写入之前（提示与内置毒醉同一句、`kind = 2`），撤掉照常放行；
  有存活恶魔时不拦；自定义毒醉落在无神论者身上一律不算中毒 / 醉酒 / 失去能力；
  ④ 哲学家同步不误清：`BOTC_PhiloDrunkSync` 只维护 token 90，不读写自定义块；
  哲学家本人被自定义毒醉弄失效时，他选的角不再被算作醉酒（与内置来源同口径），恢复后自动回来；
  ⑤ 与 230 / 231 并存：230 只算中毒、231 只算醉酒，自定义那枚两者都算；撤掉自定义不改变 230 / 231 的结论；
  ⑥ 与 V4 / V5 共存：kind 1 / 2 放置不产生任何毒醉判定，kind 3 也不被死亡 / 复活扫描认成自己那一档；
  ⑦ 换局 / 换板（`BOTC_CustomTokRelease()`）清掉标记即等于没有毒醉，第二局无残留；
  ⑧ kind 0 仍只写标记（不改变生死、毒醉、唤醒任何结论）。
  回归脚本：`tools/tests/test_custom_token_impair.py`。

## Bank 本地完整性（`acct` 段 · P0）

- 每个 `BankSave()` 之前必须先调用 `BOTC_AcctSeal()`：顺序反了 `acct/bk`（上一份自洽摘要）会记录成新值，
  回退目标失效。`tools/tests/test_bank_audit.py::ScriptSealGuardTests` 逐行守卫，新增写盘点漏接会直接失败。
- 老档（无 `acct/ver`）第一次进图必须走收养：写 `ver = 1 / seq = 1 / sig`，**不改任何 `stats/*`、`shop/*` 值与键**；
  不变式不自洽只置 `acct/leg = 1` 并记一条 `adopt` 审计，之后不再重复报警。
- 手改 `stats/pt`、`stats/t`、`stats/g/e/s`、`shop/color`、`opts/*` 后进图：说书人私聊出现一条不点名的提示，
  对应账号 `acct/vfy = 0`、`acct/a0..a7` 有记录；**积分、场次、商品、开局流程全部不变**，不得清档或扣分。
- 用旧备份整份覆盖：`seq` 小于 `acct/bq` 时判 S2；只覆盖成更旧但自洽的档时 P0 判通过（本地路线的已知边界，不误伤）。
- 只读保护：`acct/ver` 高于当前脚本版本时不覆盖、不重算，只在审计里记 `newer`。
- 第二局重开：`acct` 状态按账号保留，不随 `BOTC_ResetGameVars()` 清空；重开后不得重复计一次校验或重复写审计。
- 掉线 / 已退出座位（`PlayerStatus == 2`）不校验、不写盘，沿用现有「不在 tick 里 `BankWait`」约定。
- 离线审计：`python tools/bank_audit.py <存档>` 对上述样本的结论必须与脚本一致（`--fix` 只补齐与对齐，
  原档备份为 `*.orig`，余额与权益不动）。

## 场次 match 与可信门控（P2 本地部分）

- 同一局封盘后，玩家与说书人的 `match/r0..r7` 各多一条记录、`match/n` 各 +1；
  再次用同一份档回放同一局（相同 match id）→ **场次与积分都不增加**，`acct/a0..a7` 出现 `dup_mid`，
  说书人私聊提示一次，不点名、不阻断。
- 手改 `stats/t` 到 999 后进图：`acct/vfy` 降 0，发牌权重 / 说书人继任 / 麻脸巫婆 ≥20 /
  提线木偶 ≥10 / 失忆者 ≥20 / 萌新 <10 全部改按 `acct/bt` 备份（不超过现值）判定，`stats/s` 视为 0。
- `acct/leg = 1`（老档容差档）同样按不可信处理；拷贝一份签名正确但 `vfy = 0` 的档也是同样结果。
- `acct/bt` 大于当前 `stats/t` 时取 `stats/t`（备份不能当加成）。
- 老档（无 `acct` / `match` 段）第一次进图：收养后 `match/n = 0`，`match/n <= stats/t` 判通过，不误报。
- 判定读点不得回退成直接读 `stats/t` / `stats/s` / `g_statSnapT`；
  `tools/tests/test_bank_audit.py::ScriptMatchGuardTests` 对 5 个函数做源码守卫。
- `--fix` 不写 `match` 章节、不新增场次；有 L2 信号时保持 `acct/vfy = 0`。

## 称号系统（P0「完美毕业」/ P1 切换入口）

- 显示：只在选剧本页（`g_boardOpen`）公聊说话人前缀出现「完美毕业 张三」/「[说书人] 完美毕业 张三」；
  进入剧本（取名 / 准备 / 对局 / 结算）、名册、顶部「称号：」、【玩家配置】、场次播报、换说书人列表、
  魔典 / 面板标题、弹条、结算与复盘一律不得带称号。`BOTC_PlayerNameText()` 本体不得被改来带称号。
- 存储：`BOTCSave2` 的 `title` 段（`n` + `t0..t15` + `c{id}` + `sel`）按账号跨局保留，**不并入** `acct` 的
  14 键校验和；`tools/bank_audit.py` 的 `KNOWN_KEYS["title"]` 必须同步，否则正常档会刷「未登记键」。
  旧档缺段 = 无称号；`n` 越界 / 负数按 0 读，未知称号 id 跳过，不报错、不毁档。
- 切换（P1）：入口只在【玩家配置】面板里，不另加选剧本页独立按钮。
  ① 只列自己已获得的称号 + 一项「不显示称号」，没有称号的玩家整块隐藏；按钮数量随
  `title` 槽位数扩展，界面不得写死「完美毕业」。② 只能改自己的：点击者 `p` 就是写盘账号，
  说书人没有代改别人的入口，说书人自己的称号也在自己那份面板里改。
  ③ 点一下立即写 `title/sel` → `BOTC_AcctSeal()` → `BankSave()`，再 `g_chatVer += 1` 让公聊前缀当场刷新，
  不需要重开面板或重进地图。④ 老档缺 `sel` 按「显示第一个已获得称号」处理；显式选 0 = 不显示，
  不得再回退到第一个；`sel` 指向的称号已不在身上时按不显示处理。⑤ 局中（`g_boardOpen` 为假）
  整块隐藏，收到点击也只提示「称号只能在选剧本页切换」，不得能点但没反馈。
- 判定（缺一不可）：① 板号 = 18；② 局内 12 名玩家全部是真人（`BOTC_SeatHasHuman()`，无机器人 / 空位）；
  ③ 开局 `g_legacyOn` 里没有任何 team 4/5（板 18 默认开启的 182 骗人精算「开启了传奇」，必须开局前在
  【添加传奇角色】里关掉；不得改板 18 的 `g_boardLegacy` 数据；开局就带小提琴手 183 同样算），
  且局中只要在 `BOTC_LegacyRowToggle()` 打开过任一 team 4/5 就打「已污染」（开了又关也判不合格）；
  唯一例外是局中**中途加入**的小提琴手（183），由 `BOTC_TitleMidJoinExempt()` 免污染，
  开启 / 取消都不影响称号；④ 封盘冻结的 `g_titleDayFinal`（取自 `g_dayNum`）`>= 3`；
  ⑤ 封盘那一刻 `BOTC_AliveCountTrue() <= 3`（隐蔽死亡算死、僵怖假死按活算）；⑥ 说书人**手动**宣布
  善良或邪恶阵营胜利（平局不算）。
- 手动胜利必须在 `BOTC_WinAdminClick()` 的点击回调里记 `g_titleManualWin`：`BOTC_ShowWin()` 返回后
  `g_manualWin` 立刻被置回假，封盘时再读永远是假。
- 评分：`BOTC_RateSubmit()` 写盘成功后，`v == 5` 且被评人 = 封盘时记录的 `g_titleTellerPid` 才 +1；
  至少 6 名玩家各提交 5 分（按人数，不按平均、不要求全员参与）；说书人本人与重复提交仍由
  `g_teller` / `g_rateTeller` / `g_ratedP` 拦掉。结算后实时累计，不弹新窗、不跨局累计。
- 授予时机：封盘（`BOTC_TitleFinalize()`）只冻结硬条件（`g_titleAliveFinal` / `g_titleDayFinal` /
  `g_titleTellerPid`），**不等【重新开始】**；之后每次 5 分到达，`BOTC_TitleAwardTry()` 立刻判定，
  第 6 个到位且条件全满足即当场授予并公聊公告一条。同一局只处理一次（`g_titleAwarded` 在写盘前置真），
  第 7 / 8 个 5 分零播报零写盘。评分只有 5/6 时必须保持判定中，不得提前把 `g_titleLive` 置假。
- 【重新开始】的 `BOTC_TitleAwardOnRestart()` 只是兜底（判一次后置假），自己不发公告；
  不得再出现「封盘前授予一次 + 重开再公告一次」的两条公告路径。
- 作废：局中任一真人（含说书人）退出 / 被踢（`BOTC_LeftCheck` / `BOTC_KickRemove` /
  `BOTC_TellerLeftHandover`），或本局发生过换说书人（`BOTC_TellerHandover`），整局不发称号；
  这两个标记跨发牌 / 取消开始保留，只在 `BOTC_BoardOpen()`（新一轮选板）清零。
- 告知：封盘时把 6 项条件与 5 分进度（0/6 起）逐条私聊说书人；首次授予公屏告知所有人；
  重复获得**完全静默**——不公聊、不私聊、不字幕、不再提示「已拥有」，只累计 `title/c{id}`。
  称号名上限 4 个汉字，超长在 `BOTC_TitleCutName()` 按 UTF-8 字符边界截断。
- 回归脚本：`tools/tests/test_title_perfect_graduation.py`（条件矩阵、评分计数与去重、
  第 6 个 5 分即授予且公告一条、重复获得零播报、重开不重复公告、条件不满足不授予、
  Bank 缺段 / 越界 / 满槽、审计未知键、只 boardOpen 显示、截断、流程接线）；
  `tools/tests/test_title_menu_p1.py`（切换入口 35 条：有 / 无称号、切到不显示、写档与刷新、
  老档缺 `sel` 回退、说书人不能改他人、局中不可用、列表随称号数量扩展、审计 `sel`）。
