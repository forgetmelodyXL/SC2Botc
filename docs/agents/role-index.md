# 角色索引

返回 [architecture.md](architecture.md)；接入流程见 [roles.md](roles.md)，板子过滤见 [game-flow.md](game-flow.md)。

> 下表按 `scripts/BOTC.galaxy` 的 `g_roleName[]` 初始化核对。角色名称、图标、夜序和规格必须保持同一索引。

| 索引 | 角色 |
| --- | --- |
| 0..12 | 洗衣妇、图书管理员、调查员、厨师、共情者、占卜师、送葬者、僧侣、守鸦人、贞洁者、猎手、士兵、镇长 |
| 13..21 | 管家、酒鬼、陌客、圣徒、投毒者、间谍、红唇女郎、男爵、小恶魔 |
| 22..34 | 祖母、水手、侍女、驱魔人、旅店老板、赌徒、造谣者、侍臣、教授、吟游诗人、茶艺师、和平主义者、弄臣 |
| 35..46 | 修补匠、月之子、莽夫、疯子、教父、魔鬼代言人、刺客、主谋、僵怖、普卡、沙巴洛斯、珀 |
| 47..59 | 钟表匠、筑梦师、舞蛇人、数学家、卖花女孩、城镇公告员、神谕者、博学者、女裁缝、哲学家、艺术家、杂耍艺人、贤者 |
| 60..71 | 畸形秀演员、心上人、理发师、呆瓜、镜像双子、女巫、洗脑师、麻脸巫婆、方古、亡骨魔、诺-达鲺、涡流 |
| 72..82 | 气球驾驶员、失忆者、食人族、寡妇、贵族、巡山人、工程师、渔夫、农夫、魔像、落难少女 |
| 83..89 | 无神论者、精神病患者、灵言师、罂粟种植者、哈迪寂亚、哨兵、圣洁之魂 |
| 90..94 | 赏金猎人、小精灵、告密者、提线木偶、军团 |
| 95..102 | 炼金术士、将军、政客、巫师、哥布林、痢蛭、异端分子、恐惧之灵 |
| 103..113 | 传教士、国王、村夫、异教领袖、半兽人、唱诗男孩、解谜大师、狂热者、堤丰之首、小怪宝、暴风捕手 |
| 114..121 | 修行者、店小二、郎中、变脸师、悟道者、逆臣、帽匠、混沌 |
| 122..129 | 骑士、道士、鸩、女祭司、赶尸人、利维坦、守夜人、杂技演员 |
| 130..135 | 私货商人、报丧女妖、科学怪人、牙噶巴卜、奥赫、卡扎力 |
| 136..142 | 魔术师、瘟疫医生、炸弹人、鹰身女妖、街头风琴手、维齐尔、事务官 |
| 143..147 | 失忆的镇民、失忆的外来者、失忆的爪牙、失忆的恶魔、限 |
| 148 | 食人魔 |
| 149 | 戏法师 |
| 150 | 召唤师 |
| 151 | 熊孩子 |
| 152 | 书生 |
| 153 | 狐媚娘 |
| 154 | 饕餮 |
| 155 | 画皮 |
| 156 | 引路人 |
| 157 | 使节 |
| 158 | 半仙 |
| 159 | 掮客 |
| 160 | 酒保 |
| 161 | 和尚 |
| 162 | 蛊雕 |
| 163 | 典狱长 |
| 164 | 阴阳师 |
| 165 | 钦天监 |
| 166 | 入殓师 |
| 167 | 梼杌 |
| 168 | 姑获鸟 |
| 169 | 戏子（改） |
| 170 | 狸猫 |
| 171 | 偃师 |
| 172 | 酿酒师 |
| 173 | 邪恶茶会（原名“私货商人·邪恶茶会”） |
| 174 | 隐士 |
| 175 | 疯子助手（原名“私货商人·疯子助手”） |
| 176 | 灯神 |
| 177 | 天使 |
| 178 | 革命者 |
| 179..181 | 公主、亡魂、暴乱 |
| 182 | 骗人精 |
| 183 | 小提琴手 |

## 状态与阵营约定

- 阵营代码：`0` 镇民、`1` 外来者、`2` 爪牙、`3` 恶魔、`4` 传奇、`5` 奇遇。
- 自定义剧本隐藏未完成的 `123` / `124`；赶尸人 `126` 已取消隐藏。
- 骑士 `122`、杂技演员 `129` 必须可选。
- `143..146` 是全员追忆占位身份，不进入普通角色池。
- `150` 召唤师（爪牙，板 18 / 20）的随机配板、召唤判定与首夜接收对象（2026-12-24 修正口径）：随机配板对 150 按 5% 概率保留（`BOTC_PickBoardRoleKind()` / `BOTC_PickBoardLastResort()`），只从爪牙池抽取，不会被抽成恶魔；抽到后 `BOTC_SummonerInitialSetup()` 仍把初始恶魔替换成一名不在场镇民，`BOTC_StartCompCheck()` 第 ⑪ 条继续拦「有恶魔 + 有召唤师」，所以召唤师局开局无恶魔、由镇民补位，爪牙数量保持 `g_mcTab` 原值。`BOTC_SummonerSummon()` 不再检查所选恶魔是否已在场（2026-12-25 修正：能力描述没有这条限制，任何恶魔角色都可选、允许同名重复，选定即写身份并消耗）；召唤成功后 `BOTC_SummonerDeathJudge()` 只看「存活恶魔 ≥ 2」就复用麻脸巫婆的「生死无常」两轮面板，不需要麻脸巫婆在场；两者共用 `g_hagNoDemonKill` / `g_hagPhase` / `g_hagJudgeNight`，同一夜只判定一次。首夜「不在场身份」面板在「有召唤师、无恶魔」时把【发送给所有恶魔】换成发给召唤师（`BOTC_BluffSummonerMode()` / `BOTC_BluffSendBtnText()`），文案按实际接收对象列出召唤师 / 爪牙 / 疯子。与炼金术士（95）的相克见下一条（本局把能力固定在炼金术士身上、召唤师不入爪牙池，开局同样 0 恶魔）。
- `151..172` 是后续新增角色，板子归属以 `g_boardRole[]` 为准：`149` 在板 17，`151..154` 在板 14「成双成对」，`155..163` 主要在板 15「移花接木」，`164..166` 在板 16「各怀鬼胎」，`168..172` 在板 17「牵丝戏」；`148` 食人魔、`167` 梼杌不在任何固定板子，`150` 召唤师在板 18「毕业考试」与板 20「长夜险恶」。这些角色不加入全员追忆。
- 【相克 · 炼金术士（95）× 召唤师（150）】（用户 2026-12-25 · 三条纠偏后定稿）：**只有剧本同时含 95 与 150 才成立** —— 现在没有任何内建板子同时含这两个角色（95 只在板 8「横行霸道」，150 只在板 18 / 20，且板 18 不提供随机配板），所以这条相克目前只在自定义剧本（板 7，角色池 `0..500`）里能被触发；内建板是否要把 95 加进板 18 / 20 待用户拍板，本次未改任何板子角色清单。口径：① 随机配板阶段 `BOTC_AlcSummonerDealPrepare()` 记下相克局，`BOTC_PickBoardRoleKind()` / `BOTC_PickBoardLastResort()` 的四处抽取一律跳过 150（召唤师不在场）；② 配板收尾 `BOTC_AlchemistSummonerEnsure()`（在 `BOTC_SetupAdjustRun()` / `BOTC_ConfirmDeal()` 里排在 `BOTC_SummonerInitialSetup()` 之前，幂等）把真身 95 的能力固定为召唤师：`g_alcBorrowBy` 写 150、打 token 123、魔典标记改成 150、直接私聊告知本人「你得知召唤师」；③ **开局与召唤师本人同一口径（0 恶魔）**：`BOTC_SummonerInitialSetup()` 不再为这条相克提前返回，照常移除初始恶魔、补一名镇民、置 `g_summonerPending`；`BOTC_LmStartErr()` / `BOTC_LmDetectNoDemon()` 把 `BOTC_AlcSummonerJinx()` 与「有无神论者 / 150 在场」并列放行 0 恶魔；④ 首夜 `BOTC_WakeApply()` 两处 `BOTC_AlcBorrowOpen()` 都被 `!BOTC_AlcSummonerForced()` 拦下，说书人不再挑能力；**他不获得伪装**：`BOTC_BluffSummonerMode()` 在相克局返回假、`BOTC_BluffSendToDemons()` 跳过该座位，首夜提醒只留一条说明；⑤ 能力使用走 `BOTC_ComboResolve()` 的 150 分支 → `BOTC_AlcSummonerPickResolve()`：只选恶魔角色、不选玩家（`BOTC_SkillRender()` 隐藏目标1 槽、`BOTC_SkillConfirmCore()` 不要求目标），选定后由说书人在魔典上决定哪名玩家变成邪恶恶魔；**任何恶魔角色都可选**（允许与场上恶魔重复，不按「已在场」挡）：选定即生效并消耗，只有中毒 / 醉酒才不生效（但仍消耗）；⑥ 判胜全部走通用口径：前两天 `BOTC_SummonerWaiting()` 拦住「无恶魔 → 善良胜」；第三个夜晚之后能力已消耗（`g_summonerPending` 清零、`g_summonerDone` 置真），天亮时 `BOTC_CheckWin()` 的「场上没有活着的恶魔」分支直接判善良胜（通用文案），若进入白天时场上有恶魔存活则不判；⑦ `BOTC_CheckWin()` 入口的 `BOTC_AlcSummonerDeathJudge()`：他在选择完成之前「确定死亡」→ 判邪恶阵营获胜（保留，且先于通用无恶魔判胜）。
- 【相克 · 炼金术士（95）× 七个爪牙】（用户 2026-12-25）：寡妇 `18` / 间谍 `75` / 亡魂 `180` / 提线木偶 `93` / 主谋 `42` / 街头风琴手 `140` / 蛊雕 `162`。① 随机配板 `BOTC_AlcJinxDealPrepare()` 从本剧本爪牙池（去重，与说书人面板同一份清单）抽一次「炼金术士本应获得的爪牙能力」，命中这 7 只就记成相克局；召唤师那条相克优先（`g_alcSummonerDeal` 成立时整段不跑）；设置阶段型分支（20 / 39 / 126 / 147）同样优先 —— 剧本含这四个之一时 `BOTC_AlcJinxDealPrepare()` 开头直接 return，同一局只命中一条、不会先后发两次能力。② 在场约束在**配板抽人时**落地：`BOTC_AlcJinxForceMinion()` 让第一个爪牙名额直接发相克角色（除主谋外 6 只一定在场，仍占爪牙名额，总人数与阵营配比不变），主谋相反 —— `BOTC_AlcJinxBanMastermind()` 在 `BOTC_PickBoardRoleKind()` 三处与 `BOTC_PickBoardLastResort()` 一处跳过 `42`（剧本只剩主谋一名爪牙时不排除，避免发不出牌）；`BOTC_AlchemistMarionetteEnsure()` 的 25% 换牌也不会换掉相克强制的角色。③ 配板收尾 `BOTC_AlchemistJinxEnsure()`（`BOTC_SetupAdjustRun()` / `BOTC_ConfirmDeal()` 里排在 `BOTC_SummonerInitialSetup()` 之前，幂等）命中相克时**不给任何借用能力**：不写 `g_alcBorrowBy`、不打 token 123、不改魔典标记、不留能力入口；首夜只用 `BOTC_InfoSeat()` 告知「你本应获得XXX的能力」，在场 / 不在场 / 醉酒等效果按规则内部处理，不进告知文案；未命中时把抽到的爪牙能力固定并直接告知，首夜不再由说书人挑（`BOTC_AlcJinxFixedSeat()`）。④ 首夜 `BOTC_WakeApply()` 两处 `BOTC_AlcBorrowOpen()`：`BOTC_AlcJinxNoAbility()` 成立时整块不弹（手动唤醒也不弹）；未命中相克且已固定时首夜自动跳过、只有手动唤醒才允许改选。⑤ 寡妇 / 间谍 / 亡魂 / 蛊雕：`BOTC_AlcGuessRole()` / `BOTC_AlcGuessRoleAllowed()` 把公开猜测限制在命中那一只（`BOTC_AlchemistAsk()` 只摆一格，`BOTC_AlchemistPickRole()` / `BOTC_AlchemistGuess()` 同口径），猜对仍沿用 `g_alcGuess` / `g_alcDay` 的强制刀（`BOTC_SkillConfirmCore()` 卡恶魔当晚必须选择该角色）；主谋 / 提线木偶 / 街头风琴手三条不开放猜测。⑥ 街头风琴手：也不真正获得能力；`BOTC_AlcOrganJinxSync()`（配板收尾与 `BOTC_OrganOpen()` 各调一次）在两人都清醒时按通用「醉酒」token 24 给双方各打一枚，与其它醉酒来源正常叠加，已经醉酒 / 中毒的一方不再额外叠加。⑦ 黑名单：`BOTC_AlcJinxBorrowBanned()` 让这 7 只不出现在说书人「给炼金术士选能力」面板（`BOTC_AlcBorrowOpen()` 隐藏按钮、`BOTC_PickChoose()` 模式 21 拒绝落地、`BOTC_PickModeRoleAllowed()` 模式 21 不列候选）。口径差异：`95` 只在板 8「横行霸道」，这 7 只都不在板 8，所以这条相克目前只在自定义剧本（板 7）里能被触发；角色详情页的相克文案（`g_tipLine` 5775..5797 段）本来就是这 7 条，本次只补行为与配板约束。
- 【炼金术士（95）· 设置阶段型爪牙能力】（用户 2026-12-25）：剧本含 95 且同时含男爵 20 / 教父 39 / 赶尸人 126 / 限 147 之一时，**配板阶段**就随机固定他本局获得哪一个（`BOTC_AlchemistStagePick()`，四选一；教父的 ±1 方向同时掷定），不再等首夜由说书人挑。数量效果真正落到座位上（`BOTC_AlchemistStageCompose()` → `BOTC_AlchemistStageSeatSync()`，多退少补并同步 `g_scrUsed`）：男爵外来者 +2 / 镇民 -2、教父外来者 ±1、赶尸人外来者 -1 / 镇民 +1、限按 `BOTC_KazOutsiderRoll()` 的 0 / 1 / 2 / 3 概率表取**绝对值**（其它 ± 修正本局不再叠加）。发放走 `BOTC_AlchemistStageGrant()`：`g_alcBorrowBy` 写该爪牙、打 token 123、魔典标记改成该爪牙、直接私聊告知本人，首夜 `BOTC_WakeApply()` 不再弹「选择借到的爪牙」面板（魔典标记不再是 95，`r == 95` 自然不成立）。真实持有按能力层生效：教父的首夜外来者信息与「外来者白天死亡当晚击杀」走 `r == 39` / `BOTC_RoleEffInPlay(39)`，赶尸人的邻座活尸走 `BOTC_CorpseWalkerWorks()` → `BOTC_HasAbility(126)`，限的大限走 `BOTC_XaanCanAct()` → `BOTC_HasAbility(147)`（`BOTC_XaanSetupSync()` 的初始外来者播报同时认这份记录）。开局校验 `BOTC_StartCompCheck()` 读同一份记录（`BOTC_AlchemistStageHas()` / `g_alcStageGfPlus`），借到限时与真限同口径 `skipOut`。**叠加口径**：与真身同名角色按两份独立叠加 —— 真男爵 +2 与炼金男爵 +2 共 +4，真赶尸人 -1 与炼金赶尸人 -1 共 -2（校验侧同样两份）。互斥：剧本同时含 95 与 150 时由「炼金术士 × 召唤师」相克接管（`BOTC_AlchemistStageBranch()` 直接返回 false），同一局只命中一条；军团 / 无神论 / 卡扎力 / 堤丰之首 / 真限局的外来者口径另算，不再叠加（只私聊说明）。酒鬼 / 提线木偶 / 悟道者「以为自己是炼金术士」的那一格不算（`BOTC_SeatOfRole(95)` 读真身）。回归脚本：`tools/tests/test_alchemist_stage_ability.py`。
- 华灯初上的角色是 `115` 店小二、`116` 郎中、`117` 变脸师、`118` 悟道者、`119` 逆臣、`121` 混沌和 `126` 赶尸人；`123` 道士、`124` 鸩属「山雨欲来」。
- 角色编号、阵营与 `roles/` 规格的对照表见 [BOTC角色页索引](../wiki/BOTC角色页索引.md)（由 wiki 角色页索引更新而来，含 234 个 wiki 角色与脚本索引/规格两列）。当前 184 个索引中已有 180 个规格（`143..146` 全员追忆占位无规格）。
- 【无神论者（83）· 判胜口径】（用户 2026-12-20）：说书人不属于任何阵营、不参与阵营结算。`BOTC_AtheistTrueSeat()` 只认 `BOTC_AbilityWorks(q, 83)`（死亡仍算在场，与角色卡「即使你已死亡」一致；中毒 / 醉酒 / token 224 / 伪装 / 仅剧本挂名不算），`BOTC_TellerExecWinSide()` 在处决说书人时给 0（善良胜）或 1（善良落败），`BOTC_LastTwoWinSide()` 让「只剩两人」在纯无神论者局不结束游戏；`BOTC_WinSideForDisplay()` 在「善良落败但 `BOTC_EvilTotalAll() == 0`」时改走 side 2「说书人胜利」的展示与统计。详见 [game-flow.md](game-flow.md) 第 3 节与 [regression.md](regression.md)「无神论者（83）」。
- `173` 邪恶茶会是规则型奇遇，不进入发牌池或普通夜序；所有内置剧本默认关闭，自定义剧本可选。
- `174` 隐士是实验性外来者；2026-12-23 起作为 21 号板「翻云覆雨」的固定外来者登记（`g_boardRole[(21 * 256) + 13] = 174`），并新增 4 条归属灯神（176）的相克词条（`g_jinxOwner = 176`，`g_jinxA` / `g_jinxB` 不写 176）；已纳入 Rs 随机配板的计数、候选、外来者补齐 / 互换、当前身份恢复和最终下发，但不进入全员追忆。详情页正文（`g_tipRoleAt[174]` / `g_tipRoleN[174]`）、关键词 `g_roleKey[174]`、能力类别（获得能力 / 认知覆盖 / 设置调整）与 48×48 token 图 `botc_tk174.dds` 均已接入；限（147）初始外来者计数、戏子（改）善良判定、食人族自动获得、入殓师 × 小怪宝接管和死亡 token 来源五处扫描也已显式放行 174，其余 `<=172` 守卫仍须按对应函数单独核对。能力层按钟楼百科《隐士》对齐：`BOTC_HasAbility()` 只认本剧本 `g_boardRole` 里真实存在的外来者、不设「最多 4 名」上限；隐士死亡（`BOTC_SeatDead`）后只剩「死后能力保留」（类别 21：陌客 15 / 异端分子 101 / 无神论者 83）与「死亡触发能力」（类别 22：瘟疫医生 137、圣徒 16、呆瓜 63、心上人 61 等）两类；隐士照常参与随机配板，掷到「-1」时只减少剧本内其他外来者（174 / 38 除外），没有可减对象时按「-0」；未被抽进场时仍可按通用规则作恶魔伪装；角色列表里有异端分子（101）时 `BOTC_HagApply()` / `BOTC_HagApplyReal()` 拒绝麻脸巫婆创造隐士。
- `175` 疯子助手是规则型奇遇，不进入普通发牌池；其效果是把疯子获得的爪牙 / 提线木偶信息同步给全场真恶魔和真爪牙。
- `176` 灯神是传奇角色的图标基底，说书人可创建 `301..500` 槽位的传奇/奇遇角色并选用灯神图标。
- `177` 天使、`178` 革命者是传奇角色；默认是否开启以 `g_legacyOn[]`、板子配置和说书人面板为准。
- `179` 公主（镇民）已接入首个白天「本人提名 + 该玩家被处决」记账（`BOTC_PrincessNomHook()` 写 `g_princessNom[]`，条件只认提名者是公主，死因与是否真的死亡都不限）、当晚按她**当时**状态判定的恶魔击杀拦截（`BOTC_PrincessNoKillNow()`）与 token 228「没有死亡」（`botc_tk228.dds`，放在恶魔角色标记旁）；公主本人不会收到触发提示，食人族吃到 179 同样当晚免死。`180` 亡魂（爪牙）已接入说书人**自动**把亡魂加进邪恶唤醒私聊（不需要玩家指令、没有自主开关眼）：`BOTC_WakeApply()` 调 `BOTC_WraithNoteWake()` / `BOTC_WraithJoinChat()`，本次唤醒结束由 `BOTC_WraithWakeEnd()` / `BOTC_WraithLeaveChat()` 整间退聊；军团集体唤醒由 `BOTC_DWLegionOpen()` → `BOTC_WraithGroupWake()` 覆盖；唤醒 / 目标 / 取消 / 答案推送走 `BOTC_WraithNoteTarget()` / `BOTC_WraithNoteCancel()` / `BOTC_WraithNoteAnswer()` / `BOTC_WraithPush()`。入聊与推送共用 `BOTC_WraithSeesTonight()` 一个判定（夜序时固定）：中毒 / 醉酒 / 死亡一律既不加入私聊、也收不到任何信息，死亡由 `BOTC_WraithDeath()` 退出全部会话，中毒 / 醉酒由 `BOTC_WraithStep()` 在自己的夜序位私聊告知「看不到今晚发生的事情」；推送身份只用座位号 + 玩家名（`BOTC_NameStr()`），不显示角色名。相克按项目现有口径接入：瘟疫医生把 180 并入「改为爪牙获得」、炼金术士不能借用 180（改为亡魂一定在场）、姑获鸟对 180 不获得（亡魂保留能力）、戏子（改）与亡魂互斥，魔术师 / 炼金术士的公开猜测与强制刀由 `BOTC_WraithExecRemind()` 提示说书人手工结算。`180` 在夜序表里只占一个**非唤醒节点**（首夜第 3 位 `g_noAllFirst[180] = 3`：卡扎力之后、科学怪人之前；其他夜晚第 1 位 `g_noAllOther[180] = 1`：黄昏之后第一个；排序分减 1，先于本位次的一切唤醒）：到点用 `BOTC_WraithStep()` / `BOTC_WraithJudgeTonight()` 判一次「今晚能不能发动」并固定、私聊告知本人，之后整晚的入聊与推送只看这个标记（`BOTC_WraithSeesTonight()`）。两者仍然没有 `g_roleTag` / `g_roleTargets` / `g_roleAct`，不进 `g_boardRole`、Rs 随机配板、全员追忆与 token 表。
- `181` 暴乱（恶魔）已实现第三天提名链：从第三天起每个白天【进入提名环节】时由 `BOTC_RiotDayBegin()`（`BOTC_NomOpen()` 开头）先判 `BOTC_RiotWorksSeat()`：暴乱当天中毒 / 醉酒 / 失去能力则本日不变身、不开链，整条暴乱日顺延到之后第一个能力有效的白天（顺延日按普通白天进行、照常可被提名与处决），能力有效才把存活爪牙改成 181（官方「提名阶段开始时变身」，第三夜结束 / 黎明不变身），第三天 `BOTC_NomPick()` 分流到 `BOTC_RiotNom()`，被提名者立即死亡并在 3 秒内再次提名，超时说书人点座位代提名；弄臣 / 茶艺师被提名时不会死亡但仍须再次提名。所有暴乱死亡 → 善良胜，第三天入夜前仍有暴乱存活 → 邪恶胜。相克已接入：驱魔人 / 旅店老板 / 僧侣 / 士兵 / 和尚「提名并处决」→ 善良胜，祖母（孙子死于处决）→ 邪恶胜，镇长可在【声称】面板任意时刻停止提名链，国王按死亡数获取信息，无神论者提名说书人走真实票型，狸猫「太子」走排在狸猫之后的独立夜序步骤，戏子（改）169 互斥；农夫 80 / 守鸦人 8 / 贤者 59 / 报丧女妖 131 在角色列表里时才由 `BOTC_RiotSpecialSync()` 临时启用「每夜* 选一名存活善良玩家（与之前每个夜晚不同）」，位次由 `BOTC_NoOtherOf(181)` 现算（14），平时为 0、不进夜序；狸猫 170 的独立步骤由 `BOTC_AutoWakeNext()` 用 `BOTC_NightOrder(170) * 10 + 7` 插入，位次 14 不变；打更人 / 巡察 / 原版戏子未实现，标「角色未实现，暂不适用」。它仍不写 `g_roleTag`，不进 `g_boardRole`、Rs 随机配板、全员追忆与 token 表；2026-12-22 起身份标记 /【赋予能力】/ token 面板统一由 `BOTC_RoleInScript()` 与 `BOTC_RoleInScriptOrGrim()` 按当前剧本收口（`BOTC_GridAddRiotManual` 注入已删除），剧本没有暴乱时角色与 token 都不出现，验收需在自定义剧本（板号 7）里勾选 181。夜序表同样不登记 181：夜序面板改由 `BOTC_RiotPanelRowAt()` 按「当晚是否真的有动作」在右栏补行（四人相克在第 14 位、狸猫「选太子」在狸猫同位次之后），首夜与没有动作的夜晚不显示。判胜 / 能力查询的 `<=172` / `<=174` 旧守卫已放宽到 181，普通角色区间不变。
- `182` 骗人精（传奇角色，wiki「Fibbin」）只接元数据、角色详情与 token 229「失去能力（骗人精）」：能力为「每局游戏限一次，一名善良玩家可能会得知“有问题”的信息。」，是否触发、给哪条信息、何时放 token 全部由说书人裁定，脚本不自动判触发、不改写信息、不放 token，也不进夜序 / 唤醒 / 能力面板 / 板池 / Rs 随机配板 / 全员追忆。`g_roleKey[182]` 与能力类别（能力效果干扰 / 限次能力）已登记，关键词沿用既有 `BOTC_KeyColor`；预设板 1–17 不再列候选、板 101 不动；自定义剧本 7 的「传奇/奇遇」可勾选 182，选中后 `BOTC_LegacyApply()` 仍强制 `g_legacyOn[182] = false`，由说书人自行开启；板 18「毕业考试」默认加入并默认开启，待 `feat/graduation-exam-board` 合入后补；创建自定义角色的图标选择入口显式排除 182。正式开局后在传奇角色面板点它会提示不能中途加入；身份标记 /【赋予能力】/ 巫婆 / 哲学家 / 召唤师等选角统一由 `BOTC_RoleInScript()` 的剧本边界加 `BOTC_PickModeRoleAllowed()` 的「team 4 且剧本外」兜底挡住。token 229 按 `BOTC_BoardLegacyHas(182) || BOTC_RoleInPlay(182)` 显示，剧本不含骗人精时隐藏；token 229 与通用 224「失去能力」一样只显示文字。板子归属：只挂在板 18「毕业考试」的传奇候选里并默认开启（`g_boardLegacyN[18] = 1`，`BOTC_LegacyApply()` 只在 `b != 18` 时关回 false），1–17 / 19–21 不列候选，自定义剧本 7 可勾选但默认关闭。身份图 `botc_role182.dds` 已入库（`assets/source/role_182_fibbin.png` 300×300 RGBA 原图转 256×256、未压缩 BGRA32、单 mip、262,272 字节），该角色无夜序、不需要 `botc_night182.dds`。
- `183` 小提琴手（传奇角色，wiki「Fiddler」）只允许**中途加入**：不登记进任何板子的传奇候选，开局前的传奇角色选择列表不出现；唯一入口是说书人工具第四行【小提琴手】与「添加传奇角色（可中途添加）」白名单（`BOTC_LegMidRole()`：177 天使 + 183 小提琴手，不按剧本过滤）。中途加入后立即让说书人指定一名在座且存活的恶魔（假死状态的僵怖 `g_zombFake` 不可选），再由该恶魔秘密选择一名对立阵营的在座玩家（可含死者）；随后公聊宣布两人比赛并进入 2 分钟讨论，讨论期间所有声称 / 猜测按钮收起（`BOTC_DeclareRender()` / `BOTC_DeclareOpen()` / `BOTC_DeclareClick()` 按 `g_fidStage == 3` 拒绝），到点自动进入 10 秒二选一表决（复用 `g_tVote` + `g_fidVote`，死者可投且不消耗死人票、不受投票权重能力影响）。得票高者所属阵营获胜，平票邪恶胜，结算走唯一出口 `BOTC_ShowWin()`，可被异端分子 101 / 戏子（改）169 对调，不设 `g_manualWin`；不新增 token，每局限一次，选人取消或参赛者离场作废不消耗次数，换局由 `BOTC_FiddlerReset()` 清理。板子不写 183：`BOTC_LegacyApply()` 统一把 `g_legacyOn[183]` 置 false，加入后只改 `g_legacyOn[183]`，不写板池。身份图 `botc_role183.dds` 已入库（`assets/source/role_183_fiddler.png` 200×200 RGBA 原图转 256×256、未压缩 BGRA32、单 mip、262,272 字节）；该角色无夜序，`botc_night183.dds` 由构建期从角色图派生。
- `83` 无神论者**强制不中毒 / 不醉酒**（2026-12-20）：中毒 / 醉酒会让他的能力失效，而场上本来就没有恶魔，`BOTC_CheckWin()` 会立刻判善良胜，说书人事后无法再用打破规则挽回。`BOTC_AtheistImpairImmune()` 只认在场且存活（`g_seatOn` + 真身 83 + 未死亡）**且场上没有存活恶魔**（`BOTC_DemonAliveOn()`，口径同 `BOTC_CheckWin()`：只看 `BOTC_SettledDead()` 的确定死亡 + 真身阵营 3，小怪宝局按照看者 `g_lmSeat`）；场上只要存在存活恶魔就不免疫、照常中毒 / 醉酒，恶魔死亡或出现时判定动态跟着变。效果取消收在 `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsDrunk` / `BOTC_SeatIsPoisonedOther` / `BOTC_SeatIsPoisoned` 开头；手动放 token 由 `BOTC_TokToggleAt()` → `BOTC_AtheistBlockTokAdd()` 拦在写入前；自动来源由 0.5 秒 tick 的 `BOTC_AtheistImpairSync()` 每夜提示一次；变成无神论者时 `BOTC_SetSeatRole()` → `BOTC_AtheistImpairPurge()` 清旧标记。token 清单统一在 `BOTC_TokIsImpairTok()`，提示统一在 `BOTC_AtheistImpairNotice()`。无神论者其余能力逻辑不变。
- `BOTC_AbilitySeat()` 的旧守卫 `role > 174` 已放宽到 `role < 0 || role > 181`，否则 179 / 181 的 `BOTC_AbilityInPlay()` / 借用能力查询永远读不到；token 228 与通用 224「失去能力」无关。
- 相克表（2026-12-24 角色审计）：`g_jinxCount` 157 → 211，容量 160 → 256（`g_jinxA/B/Owner`、`g_jinxText/2/3`、`g_jinxTitleC`、`g_jinxBody1..3C`、`g_jinxCDone` 全部同长，`check` 有专有规则）。按钟楼百科角色页「相克规则」小节补齐暴乱 181 × 15、戏子（改）169 × 21、梼杌 167 × 10、姑获鸟 168 × 8、公主 179 × 2；暴乱 × 戏子（改）两边都列同一组互斥，表里只留一条。灯神 · 隐士「通用规则」原 155 / 156 两版合并为 155 一条（两句都在），归属仍只有 153–155 = 176，其余 `g_jinxOwner = -1`。原版戏子 / 打更人 / 巡察 未接入 `g_roleName`，不建条目也不留「角色未实现」占位。审计报告列为「两侧角色页都没提」的 5 条复核后全部保留：异教领袖 × 理发师出自「相克规则」页「建议额外设立规则的组合」，入殓师 × 哈迪寂亚 / 小怪宝 / 痢蛭出自入殓师角色页相克小节且有 `BOTC_MorticianExecTransform()` 逻辑依赖，酿酒师 × 涡流出自酿酒师角色页「特定角色互动」。梼杌替死候选排除红唇女郎 / 镜像双子 / 主谋；梼杌被理发师 / 舞蛇人 / 狸猫换角时只保留失能、不立即杀死爪牙（`g_taowuSwapKeep`）。回归见 [regression.md](regression.md)。

### 图标兜底与 artwork 审计

枚举口径、31 个角色图标消费点、逐项例外与派生方案见
[icon-usage-and-fallback.md](icon-usage-and-fallback.md)；本节只记落地口径。

新角色通常只入库身份图，夜序图与 token 图会缺；构建期（`tools/build_map.py` 收集素材之前）
按角色图补派生，派生文件写到 `work/derived_assets/`，不提交、不进 LFS：

- 缺 `botc_night<role>.dds` → 派生 85×85、未压缩 BGRA、128 字节头、29,028 字节的夜序图。
- 缺 `botc_tk<token>.dds` → 派生 48×48、未压缩 BGRA、9,344 字节的 token 图。
- 素材优先级：基础地图 > `assets/game` > `data/local_assets` > 构建期派生 > 空白/纯文字；
  派生只补缺，不覆盖专用素材。
- 文件名规则与脚本一致：角色号 `< 10` 补零（`botc_role09.dds` / `botc_night09.dds`）；
  173 / 175 复用 130 的图标，143..146 占位、301..500 自定义角色（沿用基底图）、
  501..1000（无定义）都不生成独立素材。
- token 图必须按 `g_tokIcon` / `g_tokRole` 映射到角色，不能按文件名后缀猜：
  177 → 167（梼杌）、220 → 177（天使）、222 / 223 → 178（革命者）都是后缀与角色号错位的槽位；
  通用 / 空图标 token（10、18、22、176、212、224 等）跳过。

盘点与派生命令（默认只读）：`tools/botc.cmd icons`，写文件加 `--apply`，
输出目录用 `--out` 覆盖。`role audit` 同步补上规格 `artwork` 检查：区分
「有专用素材」（核 DDS 尺寸 / 格式 / 字节数）、「可由兜底派生」（只告警）、
「确实缺失且不可派生」（报错；规格注明素材待补时降为告警）。

## 容量与扫描上限

旧文档中“新索引一旦超过 173，必须同步数组长度、扫描上限、全部表格和资源”的方向仍然正确，但“扫描上限 173 / 数组 174”不能作为统一结论：

## 角色 ID 区间（2026-12-16 定稿）

- 内置角色（官方 + 华灯初上 + 山雨欲来，含旅行者 / 传奇 / 奇遇）：`0–300` / 玩家自定义角色 `301–500` / 原创 DLC `501–1000`；0 基语义不变，既有编号不重排。
- 旧自定义角色 `1000..1199` 在进图读 Bank 与读自定义剧本时自动迁移到 `301..500`（`BOTC_RoleIdFromLegacy`），旧键读完即删并重存，原角色不丢。
- 剧本角色池由 `BOTC_RoleAllowedOnBoard(b, r)` 校验：官方 1–50 → `0..300`；自定义剧本 7 → `0..500`；DLC 51–150 → `0..300` + `501..1000`。开局前 `BOTC_BoardPoolAudit()` 越界即报错。

以下容量结论按扩容后的实际脚本核对：

- `g_roleName`、`g_roleTeam`、`g_roleAlign`、`g_roleTag`、`g_roleAct`、`g_roleTargets`、`g_roleInfoClass`、`g_roleDeathTok` 等角色索引表长均为 `1001`（下标 `0..1000`）。
- `g_cAdjTeam` / `g_cAdjDelta` 为 `1001×6 = 6006`，`g_cForce` 为 `1001×8 = 8008`；单个数组都 < 65536。
- 夜序分两套表：现役的 `g_noAllFirst` / `g_noAllOther` 表长为 `1001`（覆盖内置 `0..300`、自定义 `301..500`、原创 DLC `501..1000`）；已停用的 `g_nightOrderFirst` / `g_nightOrder` 仍是 `176`。不要因为后者是 `176` 就以为夜序位次只能到 `175`。
- 夜序位次的扫描上限不再是写死的 `127`：`BOTC_NightOrderPosMax()` 按两张现役表的当前最大值算，视图和入夜提示都用它；`g_noAll*` 的初始化清零只清 `0..300` 与 `501..1000`（`301..500` 是自定义角色，由 Bank 读入，不清）。
- `g_roleKey` 表长已扩到 `184`（下标 `0..183`），`174`、`182` 与 `183` 均已登记关键词；`g_roleAbilCat` 已扩到 `184×31 = 5704`，覆盖到 `183`；`g_roleDeathTok` 已扩到 `1001`，专属死亡 token 不再受 `175` 限制。
- 源码中同时存在 `i <= 172`、`i < 173`、`i < 179` 等循环；它们分别服务于普通角色、目标/行动或其他系统。
- Rs 普通角色已单独明确为 `0..172 + 174`，使用 `BOTC_RsStandardRole()`；这不是全项目统一上限，也不改变全员追忆的 `0..172` 初始化与 `i >= 151` 跳过规则。
- `173` 以上的奇遇、实验和传奇身份是否参与某个循环，必须按业务规则决定；不要机械放大所有循环，也不要把所有特殊身份塞进发牌池或夜序。

### 自定义角色放行核对（2026-12-16）

玩家自定义角色固定 `301..500`（200 个槽位），原创 DLC 角色 `501..1000`，角色索引表统一 `1001` 长。自定义剧本 Bank 另有读取上限：`BOTC_CustomBankApply()` 里 `n > 172` 时改成 `128`，所以一局最多读入 128 个自定义角色。

按表长分档：

| 表 | 声明长度 | 真实下标上限 | `301..500` 自定义 | `501..1000` DLC |
| --- | --- | --- | --- | --- |
| `g_roleName` `g_roleTeam` `g_roleAlign` `g_roleTag` `g_roleAct` `g_roleTargets` `g_roleInfoClass` `g_roleDeathTok` `g_scrUsed` `g_legacyOn` `g_noAllFirst` `g_noAllOther` `g_csel` `g_cRole*` `g_cAdjCount` `g_cForceCount` | `1001` | `0..1000` | 覆盖 | 覆盖 |
| `g_cAdjTeam` / `g_cAdjDelta` | `6006`（`1001 × 6`） | `0..6005` | 覆盖 | 覆盖 |
| `g_cForce` | `8008`（`1001 × 8`） | `0..8007` | 覆盖 | 覆盖 |
| `g_tipP1At` … `g_tipRoleN`、`g_tipAbility`、`g_tipAbilityC`、`g_tipAbilityCDone` | `184` | `0..183` | 不覆盖（读前必须判 `<= 183`） | 不覆盖 |
| `g_roleKey` `g_nightOrderFirst` `g_nightOrder` | `184` / `176` / `176` | `g_roleKey` `0..183`；夜序旧表 `0..175` | `g_roleKey` 不覆盖 `301..500`（读前判 `<= 183`） | 不覆盖 |
| `g_roleAbilCat` | `5704`（`184 × 31`） | `0..183` | 不覆盖 | 不覆盖 |
| `g_boardRole` | `38656`（`151 × 256`） | 板 `1..150`、每板 256 槽 | 覆盖（自定义板 7 最多同步 128 个） | 覆盖（DLC 板 51..150） |

本轮直接修掉的检测缺口：

- `BOTC_RoleHtml()`：旧守卫 `r > 173` 直接返回空串，自定义角色在私聊 / 频道的彩色角色名消失；改为放行 `0..173 + 301..1000`（`174..300` 非角色槽位仍返回空串）。
- `BOTC_RoleEffInPlay()`、`BOTC_RoleCogSeenInPlay()`：旧守卫 `> 174` / `> 173` 让自定义角色永远「不在场」，被动 token 与认知覆盖检查漏判；改用 `BOTC_RoleIdValid()`。
- `BOTC_ChangeRoleMsg()`：旧守卫 `role > 174` 吞掉自定义角色的身份转变通知（红唇女郎继承自定义恶魔时当事人收不到提示）；改用 `BOTC_RoleIdValid()`。
- `BOTC_NoFirstOf()` / `BOTC_NoOtherOf()` 的疯子自认恶魔分支、`BOTC_SetSeatRole()` 的中途换身份首夜补唤醒：都按 `BOTC_RoleIdValid()` 放行。
- `g_demonKind` 三个死亡记录点（`BOTC_MarkDeadPlainCore()` / `BOTC_MarkDeathRowTokCore()` / `BOTC_DemonGoneCheck()`）与 `BOTC_PromoteTo()`：统一用 `BOTC_RoleIdValid() && BOTC_RoleTeam() == 3`，红唇女郎 / 传位原样继承 `301..500`、`501..1000` 的恶魔。
- `BOTC_TestSelfRole()`（说书人那一格试身份）与 `BOTC_TestHag()`（测试工具默认取板子第一只恶魔）不再把自定义角色当成非法值；`g_roleTargets` 读取前仍判 `<= 178`（目标数数据只定义在内置角色上）。
- 暴风捕手保护对象：`BOTC_SpecStormPick()` 已经能选自定义角色，`BOTC_CustomBankApply()` 读 `storm` 键（旧 `1000..1199` → `301..500` 一并迁移）、`BOTC_CustomValidateReady()` 校验和开局同步三处改用 `BOTC_RoleIdValid()`，避免存得进、读不回。

仍按内置边界保留、不机械放大的位置（结论是「设计限制」而不是漏判）：`g_roleKey` 名词解释只扫内置角色；`g_roleInfoClass` 的分类配板 / 假信息池只扫内置角色；`BOTC_TellerCastCan()`【使用技能】不能临时扮演自定义角色；`g_tip*` 帮助面板的角色细分只覆盖 `0..181`。

新增索引时必须以 `g_roleName` 等实际表长、对应扫描上限和角色规格为准，同步全部相关表、循环、板子/卡池、夜序、图标、文本、重置和回归项。
