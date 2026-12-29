# 身份能力、板子、昼夜死亡与 Bank

返回 [AGENTS.md](../../AGENTS.md)。座位/UI/私聊见 [ui-and-sessions.md](ui-and-sessions.md)，角色接入见 [roles.md](roles.md)，回归清单见 [regression.md](regression.md)。

## 1. 身份与能力层

- `BOTC_SeatTrueRole()`：真实身份。
- `BOTC_HasAbility()`：是否拥有某能力，来源包括原生、哲学家、食人族、炼金术士、科学怪人和说书人赋予。
- `BOTC_AbilityWorks()`：能力当前是否生效。
- `BOTC_AbilitySeat()`：能力实际生效的座位。
- `BOTC_AbilityInPlay()`：能力是否在场。
- `BOTC_SeatImpaired()`：中毒或醉酒。
- `BOTC_AbilityLost()`：token 224「失去能力」或该角色的一次性已用标记（侍臣 47 / 教授 44 / 刺客 45 / 女裁缝 68 / 巡山人 98 / 工程师 99 / 灵言师 104 / 解谜大师 130 / 鸩 145 / 守夜人 147 / 弄臣 46）。
- `BOTC_SeatAbilityLost()`：这个座位**自身当前那份能力**是否已失效，取 `BOTC_ActRoleOf()` 的借来能力，取不到再退回魔典身份。
- `BOTC_ExoBlockedNow()`：驱魔人（25）今晚点名，只比较 `g_exoBlock` / `g_exoNight` / `g_nightNum`，天亮与驱魔人离场即解除。
- 中毒、醉酒、活尸只改变“是否生效”，仍照旧打开技能面板；**失去能力（224）、一次性已用、驱魔人今晚点名**则不再打开面板、不能再次发动，被动也不再生效。
- token 224 在 `BOTC_HasAbility()`、`BOTC_AbilityWorksCore()`、`BOTC_SkillWorks()`、`BOTC_NightLimitUsed()` 与 `BOTC_SkillOpen()` 五处统一收口；不要在各角色分支里另写一份。
- 一次性已用标记只在该角色自己的 `role` 上生效，避免误伤同座位的借来能力；贞洁者 17 / 猎手 12 的标记由能力结算手动写入；艺术家 69 / 渔夫 100 只保留为通用「失去能力」记账槽（在 `BOTC_TokGoneWithSource()` 的借能力清理名单里），白天咨询已不做自动化，脚本没有自动写入点。蛊雕 219 只表示「本局改向机会已用」，本体每夜蛊毒仍要照常生效；梼杌 177 与传教士 125 打在目标身上、已由 `BOTC_SeatImpaired()` 处理，都不并入能力失效。
- 驱魔人只拦“因自身能力被唤醒 / 开面板”（被理发师、科学怪人、食人族或嵌套借能力叫醒时仍照常开门），不并进 `BOTC_AbilityWorks()`：官方口径要求痢蛭宿主继续中毒、普卡上一目标照常毒发、涡流与诺-达鲺的常驻光环当晚仍然生效。
- 认知覆盖包括酒鬼、提线木偶、疯子、悟道者。
- 显示身份、真实身份和实际能力必须分开。
- 身份变化统一调用 `BOTC_SetSeatRole()`。
- 来源离场统一调用 `BOTC_SourceGoneCleanup()`。
- 新增被动能力必须进入能力层，不能只比较原生角色索引。
- 假声称只能写公开文本和声称状态，不得污染真身份或能力记录。
- 数学家（50）的「未正常生效」标记是 `token 86`：效果位（要选人产生效果的角色）在被唤醒、即使用能力时打标；信息位由 `BOTC_MalfInfoRole()` 排除在唤醒打标之外，只在说书人真正发出错误信息时由 `BOTC_MalfNote()` 打标，酒鬼（14）与提线木偶（93）同一条路径。被唤醒但没拿到信息不计数；同一玩家当天只记一格；数学家本人不计入；天亮统一清除。
- 信息位自动核对的真值口径（2026-12-17）：筑梦师（48）发错时记**筑梦师本人**；守鸦人（8）用 `BOTC_RegRoleOf()` 核对目标登记身份（说书人先选角色时延迟到玩家确认目标再核）；村夫（105）用 `BOTC_SeatRegAlign()` 核对登记阵营；引路人（156）只在自动检测到邪恶 token 的硬证据、说书人却答「否」时记。郎中（116）的「相关词语」是多解自由文本，脚本没有唯一真值，不自动打标，只提醒说书人手动补一格。
- 【圣洁之魂（89）· 初始邪恶基线】（用户 2026-12-17）：初始邪恶数量不再按座位真实阵营统计，改由 `BOTC_HolySoulBaseEvil()` 在首夜 `BOTC_GameStartGo()` 采样一次：默认 3；场上有真实身份为赏金猎人（90，含认知偏差还原后的真身，口径走 `BOTC_SeatRealRole()`）的座位 +1；恶魔真身为堤丰之首（111）+1；两者同时存在为 5。`g_startEvilN` 只在这一处赋值，复活 / 改身份 / 换座不重算，`BOTC_ResetGameVars()` 清零后下一局重新采样；`g_startEvil[]` 只保留开局名单快照，不再作为计数依据。`BOTC_HolySoulBlocks()` 的上限仍是「基线 + 1」，已经是邪恶的座位不占新增名额。
- 【圣洁之魂（89）· 不拦说书人手动改阵营】（用户 2026-12-28）：`BOTC_HolySoulBlocks()` 只留给角色能力的自动转邪（灵言师 / 狐媚娘 / 莽夫 / 召唤师 / 食人魔 / 赏金猎人 / 异教领袖 / 逆臣 / 方古 / 革命者共同转邪）。说书人在局内手动改阵营的三条入口不再判定名额：身份面板的「邪恶」勾选（`BOTC_PickAlignToggle`）、身份面板写回「邪恶(15)」token（`BOTC_PickApplyAlign`）、手动打「邪恶(15)」token（`BOTC_TokToggleAt`），所以可以把多个座位自由改成邪恶；`BOTC_HolySoulMarkSync()` 的 107「禁止邪恶」标记与配板检测 ⑯ 的上限口径不变。
- 【圣洁之魂（89）· 配板检测 ⑯ 完全统一】（用户 2026-12-17）：`BOTC_StartCompCheck()` 第 ⑯ 条不再用旧表：圣洁之魂在板（`g_legacyOn[89]`）时上限 `BOTC_CompEvilCap()` = `BOTC_HolySoulBaseEvil() + 1`，当前值 `BOTC_CompEvilNow()` 按 `BOTC_SeatAlign() == 1` 实时统计（含赏金猎人 token 15 转邪的镇民、认知偏差还原后的真身），与 `BOTC_HolySoulBlocks()` / `BOTC_EvilTotalAll()` 同口径；圣洁之魂不在板时仍走 `g_mcTab[n] + 1` 与 `demonN + mn`，行为不变。报错文案仍是「邪恶角色人数超出配比（最多 X 名，当前 Y 名）；」。跳过条件（自定义剧本、全员追忆、无神论者、军团、堤丰之首、卡扎力、利维坦、魔术师）不变，因此堤丰之首局本条仍不执行。影响：座位上限是 12（`g_seatN` 取 2..13），本图不存在 13 人以上「标准 5 邪恶」的板；但上限固定为 4（基线 3）后，任何含 5 名邪恶身份（如 4 爪牙 + 恶魔）的 12 人局或手动超配板会在确认下发后的配板提醒里列出，说书人可以无视继续开局，也可以自行调整配板或拆掉圣洁之魂。

### 1.1 哲学家被浪费的假能力

- 记录：`g_philoLostRole[座位]`（所选角色 + 1）、`g_philoLostNight[座位]`（选择发生在第几夜）。不写 `token 70`、不写 `g_philoRoleBy`、不改魔典身份，所以 `BOTC_HasAbility()` 永远读不到这份能力——**不会追溯补发真实能力**。
- 唤醒：`BOTC_NightOrderOf()` 与 `BOTC_WakeApply()` 都按 `BOTC_SeatImpaired()` **现算**，但唤醒按所选角色的行动节奏收口（2026-12-22 修重复唤醒）：`g_roleAct == 5` 的「首个夜晚一次」类（小精灵 91 / 洗衣妇 0 / 贵族 76 / 钟表匠 47 / 祖母 22 等，含爪牙主动锚点上的寡妇 75 / 提线木偶 93）**只在选择当夜**唤醒一次，面板照开、选择照记，`BOTC_SkillWorks()` 与 `BOTC_SkillConfirmCore()` 统一判“不生效”；次夜起返回 0，不再唤醒、不再发信息，与 `BOTC_GrantNightOrder()` / 变脸师 / 科学怪人借用路径的 `act == 5` 闸门同口径。`g_roleAct == 1` 的每夜行动类（共情者 4 / 占卜师 5 等）在状态异常期间仍按自己的其他夜位次唤醒，效果照旧不生效。解除后立即停止唤醒。
- 旧实现用 `g_philoLostSpent` 表示“解除过一次就永久失效”，已于 2026-12-17 删除，不要再加回任何一次性记账。
- 身份变化仍由 `BOTC_SetSeatRole()` 清空 `g_philoLostRole` / `g_philoLostNight` / `g_philoFakeAct`。

### 1.2 炼金术士借不到间谍 / 寡妇（相克说明）

- 谁借谁：炼金术士（95）的能力在**配板阶段就随机定死**——`BOTC_AlcJinxDealPrepare()` 从本剧本爪牙池抽一次，`BOTC_AlchemistJinxEnsure()` 在配板收尾写入 `g_alcBorrowBy[座位]`（角色 + 1）、把说书人真值行改成那只爪牙、打 `token 123`「是炼金术士」；首夜第 7 位由 `BOTC_AlchemistInfoNight()`（`BOTC_NonWakeOrderStep()` 的非唤醒节点）私聊告知本人。全流程没有「说书人替他挑一只爪牙」的弹窗，也不提供首夜改选；说书人要改只能手动改身份标记。
- 为什么拿不到：间谍（18）/ 寡妇（75）与炼金术士是官方相克——“本应获得该能力时，改为该角色一定在场”。配板抽到这 7 只之一时由 `BOTC_AlcJinxIsRole()` 判成相克局、本局没有借用能力；即使旧存档 / 手工路径把 18 / 75 写进 `g_alcBorrowBy`，`BOTC_HasAbility()` 对 `token 123` 持有者的 18 / 75 仍强制返回假，`BOTC_BorrowedSpyWidow()` 再拦唤醒与“发送魔典”。
- 影响范围：只影响这两份能力本身（看魔典、伪造魔典、发送魔典、间谍 / 寡妇的夜间唤醒）。炼金术士借到的其它爪牙能力不受影响。
- 说书人看到：配板收尾私聊里写明本局固定成了哪一只爪牙；相克局写明「本局没有借用能力」以及需要手工调整的在场 / 不在场；不会出现“借到了却不能用”的中间态。
- 玩家看到：首夜第 7 位只收到“你得知〈借到的爪牙〉”，不会收到间谍 / 寡妇；他本人魔典仍显示炼金术士（说书人魔典显示借来的爪牙角色标记 + 「是炼金术士」token 123）。

#### 1.2.1 炼金借用 · 疯狂标记 / 镜像双子 / 精神病患者（2026-12-25）

- 洗脑师（66）的 token 71 只有一枚，`g_cerenTgt` / `g_cerenOld` 按**来源座位**记账（来源 = 本次真正发动能力的座位：真身洗脑师是洗脑师自己，炼金借到洗脑师时是炼金座位）。显示也按来源走：`BOTC_CerenMadRoleOf()` 先查本夜那一份、再退上一夜那一份，`BOTC_CerenMadChip()` 用它把魔典小格与【查看】里的 token 71 小字写成“要疯狂成的角色名”，图标仍是洗脑师头像；伪造魔典 / 快照保持原「疯狂」小字，避免向间谍、寡妇泄露真实角色。清除路径不变，仍只按来源座位撤他那一份。
- 镜像双子（64）：能力改成配板阶段固定后，这一格首夜就按魔典标记被当作 64 唤醒，配对走 `BOTC_WakeApply()` 的 r == 64 分支（把他设为双子 A，填对立双子座位号 + 选身份，`BOTC_MiFnOpen(座位, 23)`）；不再依赖首夜 `g_nightNum <= 1 && BOTC_RoleEffInPlay(64)` 的门槛。旧配对仍按 token 77 校验是否还算数；配对只按 `BOTC_SeatAlign()` 的双方有效阵营取反：面板标题 / 提示走 `BOTC_TwinNeedName()`，点魔典填座时同阵营候选在 `BOTC_TellerSeatFormClick()` 当场挡下，`BOTC_TwinPair()` → `BOTC_TwinAlignOK()` 是唯一校验口。不默认「炼金=善良」：他被赏金猎人打「邪恶」token 15 转成邪恶后，对立双子要一名善良玩家；善良一方被处决仍判邪恶胜。
- 精神病患者（84）：新增说书人判定 37，流程是循环 —— 玩家每次声称都照常公聊播报（`BOTC_PsyPick()` 里唯一一处 `BOTC_PubAnnounce`），播报后问「是否驳回并让他重新选择」：否 / 10 秒超时 = 按该目标结算（`BOTC_PsyAsk()`）结束；是 = 驳回（`BOTC_PsyRedoOpen()` 补播「……说书人要求他重新选择一名玩家。」并重新进入点头像阶段），他再声称一次又回到播报与追问，可多轮直到说书人不驳回。炼金精神病患者（`g_alcBorrowBy[座位] == 85`）无论选谁都弹，驳回后**必须**换人（`g_psyRedoMust` 拦住重复点原目标）；真身精神病患者只要剧本里同时有炼金术士（95）与精神病患者（84）就弹（`BOTC_PsyAlchemistInScript()`，不要求场上真的存在炼金精神病患者），保留原目标也算一次正常声称，同样重新播报、重新追问。多轮沿用原声称冷却与当天 `g_psyLockDay` 记账，不额外消耗次数；`g_psyRedoFrom` / `g_psyRedoMust` 随换位迁移，取消声称、跨天与新局清空。
### 1.3 炼金术士的设置阶段型爪牙能力（配板随机固定）

- 触发：剧本含炼金术士（95）且同时含男爵 20 / 教父 39 / 赶尸人 126 / 限 147 之一；剧本同时含 95 与 150 时由「炼金术士 × 召唤师」相克接管，本分支不参与（`BOTC_AlchemistStageBranch()`）。
- 随机：`BOTC_AlchemistStagePick()` 只在本局剧本真的含该角色时进入候选，等概率四选一；教父的 ±1 方向同时用 `RandomInt(1, 2)` 掷定并写 `g_alcStageGfPlus`。
- 落座：`BOTC_AlchemistStageCompose()` 在 `BOTC_SetupAdjustRun()` 里、巡山人 / 唱诗男孩收尾之后执行 —— 男爵 `+2` 外来者、教父 `±1`、赶尸人 `-1`（差值为正时把镇民换成剧本里的外来者，为负时把外来者换成剧本里的镇民，同步 `g_scrUsed`）；限改成 `BOTC_KazOutsiderRoll(maxOut, 147)` 的**绝对值**（0 / 1 / 2 / 3 概率表），其它 ± 修正本局不再叠加。军团 / 无神论 / 卡扎力 / 堤丰之首 / 真限局口径另算，只私聊说明不叠加。
- 发放：`BOTC_AlchemistStageGrant()` 写 `g_alcBorrowBy`、打 token 123、把说书人真值行改成该爪牙；`BOTC_ConfirmDeal()` 再调一次（幂等，只补状态不重复私聊）。首夜第 7 位由 `BOTC_AlchemistInfoNight()` 告知本人，配板阶段不再向玩家发信息，也不再弹「选择借到的爪牙」面板（魔典标记已不是 95）。
- 校验：`BOTC_StartCompCheck()` 读同一份记录（`BOTC_AlchemistStageHas()` / `g_alcStageGfPlus`），借到限时与真限同口径 `skipOut`；与真身同名角色按两份叠加（真男爵 +2 与炼金男爵 +2 共 +4）。
- 真假：只认 `BOTC_SeatOfRole(95)`（真身）；酒鬼 / 提线木偶 / 悟道者「以为自己是炼金术士」不算，也不发放、不改配比。

### 1.4 科学怪人 × 疯子的假能力（独立夜序）

- 前提：剧本角色列表上有科学怪人（132，`BOTC_RoleOnBoard(132)`，不要求本局真的在场），
  且场上有疯子（`BOTC_RealLunaticSeat()`：真身 38、哲学疯子、食人族吃到 38、借到 38 都算）。
- 首夜：`BOTC_LunFakeStep()` 在夜序表 132 的位次（第 4 位）之后插入选角色面板
  （`BOTC_LunFakeAbilAsk()`，选角色模式 33），132 这次不在场也照插；同一夜只弹一次
  （`g_lunFakeAskNight` 收口）。原来挂在 `BOTC_BoffinSetRecipient()` 末尾的那次调用已删除。
- 范围：`BOTC_LunFakeRoleAllowed()` = 善良阵营角色（镇民 / 外来者），**在场与不在场都可以**；
  相克排除与科学怪人共用 `BOTC_BoffinRoleBanned()`（14 酒鬼 / 38 疯子 / 62 理发师 / 74 食人族 /
  80 农夫 / 91 小精灵 / 97 政客 / 101 异端分子 / 117 变脸师 / 118 悟道者 / 124 鸩 / 148 食人魔 /
  169 戏子（改））。
- 演戏：`BOTC_BoffinSyncKnowledge()` 现在按视角分别点名角色——接收者（恶魔）收到
  `【信息】你被赋予了「X」的能力`，科学怪人本人收到
  `【信息】你赋予了恶魔「X」的能力`；两份都不提「科学怪人」「额外拥有」这类来源分句。
  疯子假能力**逐字复用恶魔那一句**
  （`BOTC_InfoSeat(疯子, "【信息】你被赋予了「X」的能力")`），
  玩家无法从措辞判断自己不是恶魔；`g_lunFakeAbil` 不进能力层，唤醒时 `BOTC_SkillWorks()`
  对 `g_lunFakeAct` 直接返回 false，面板照开、效果一律不生效，也不影响真恶魔与科学怪人的结算。
  说书人侧私聊回执（玩家不可见）措辞不变。
- 之后每夜：`BOTC_LunFakeStep()` 在假能力对应夜序之前弹判定 36「今晚还继续骗他吗？」——
  是 → `g_lunFakeKeepNight` 记当夜，`BOTC_LunFakeNightOrder()` 才返回假能力位次；
  否 → `BOTC_LunFakeCancel()` 收回并置 `g_lunFakeStop`，此后不再提示也不再唤醒。
  首夜点【跳过】同样走 `BOTC_LunFakeCancel()`，之后不再有继续提示。
  判定框被别的判定顶掉时按「未答」处理（`BOTC_JudgeAsk()` 对 kind 36 只把 `g_lunFakeAskNight`
  清回 0，不调用取消入口），下一次点【唤醒下一个】会重新询问。
- 一次性：假能力角色若是 `g_roleAct == 5`（祖母 22 / 灵言师 85 / 小精灵 91 等）只演发放当夜一次；
  自定义角色按自己的插入键判断（只有首夜键的一次性角色不跨夜重复）。

### 1.5 唤醒与说书人私聊（手动 / 自动一致）

- 自动：`BOTC_AutoWakeNext()` 在 `BOTC_WakeToggle(best)` 成功、`g_awake[best]` 为真后统一调用
  `BOTC_TellerPmTo(chatTo)`；书生 / 疯子×书生 / 狸猫 / 赋予能力 / 假能力等独立夜序同样各自调用。
- 手动：`BOTC_WakeManualAt()` → `BOTC_WakeManualApply()` 在 `!was && g_awake[q]` 成立（即本次真的唤醒）后
  也调用 `BOTC_TellerPmTo(q)`，**不再按 `BOTC_RoleIsCustom()` 区分**。自定义角色只是不弹能力面板，
  私聊入口必须与内置角色一致。
- `BOTC_TellerPmTo()` 是唯一出口：已经在同一会话里只切说书人的聊天，否则建一条 1:1；座位越界、
  `g_who` 没有有效玩家（未入座）或该玩家已退出（`g_leftDeadP`，蓝叉）时直接返回，不建只有说书人的空房。
- 收回唤醒（`was && !g_awake[q]`）不建私聊并按原有逻辑解散本次会话；被 `BOTC_WakeApply()` 拒绝的
  死亡 / 离场 / 未入座唤醒没有置 `g_awake[q]`，同样不会误建私聊。

## 2. 板子与选板

### 2.1 板子编号

当前源码已有以下板子：

| 编号 | 名称 |
| --- | --- |
| 1 | 暗流涌动 |
| 2 | 黯月初升 |
| 3 | 梦殒春宵 |
| 4 | 瓦釜雷鸣 |
| 5 | 夜半狂欢 |
| 6 | 罂粟花开 |
| 7 | 自定义剧本 |
| 8 | 横行霸道 |
| 9 | 何方教众 |
| 10 | 风雅集 |
| 11 | 心理博弈 XI |
| 12 | 信口雌黄 |
| 13 | 全员追忆 |
| 14 | 成双成对 |
| 15 | 移花接木 |
| 16 | 各怀鬼胎 |
| 17 | 牵丝戏 |
| 18 | 毕业考试 |
| 19 | 环首奇景 |
| 20 | 长夜险恶 |
| 21 | 翻云覆雨 |
| 101 | 西西里街 |

板号规则 `1–50 / 51–100 / 101–150`：1–50 为官方剧本，51–100 为半原创角色 DLC，101–150 为完全原创角色 DLC（101 = 「西西里街」，角色清单待接入）；18 为「毕业考试」，旧 200 由 `BOTC_BoardRemapLegacy()` 映射到 101，旧 18 不再映射；最大板号 150。三个区间连续，判合法一律用 `BOTC_BoardValid()`，分类用 `BOTC_BoardIsOfficial()` / `BOTC_BoardIsHalfDlc()` / `BOTC_BoardIsFullDlc()`。涉及板子数量、投票、分类和容量时，必须同时核对 `BOTC_BoardAtSlot()`、`BOTC_BoardName()`、实际初始化、`g_boardVote` 等固定数组和 UI；不要把编号上限当成可选数量或投票者数组长度。新增板号前先扩容 `g_boardRole[38656]` 等容量（单个数组必须 < 65536）。

**毕业考试（18）的夜晚约束**（2026-12-23）：本板把夜晚与白天的自动化整体交回说书人，统一由 `BOTC_BoardManualOnly()` 判定（按 `g_board == 18` 实时取，换板 `BOTC_BoardFinish()` / 新局 `BOTC_GrimInitData()` 自动复位）。① 【唤醒下一个】与【手动唤醒】都只提示并拒绝，两条提醒都让说书人改用【发起私聊】选人；`BOTC_WakeManualAt()` / `BOTC_WakeApply()` 在本板不写 `g_awake`、不开面板、不发信息、不建私聊。② 所有死亡触发能力的自动化（月之子 / 呆瓜死亡选择、心上人、理发师、帽匠、贤者、农夫、报丧女妖、瘟疫医生、罂粟种植者）不弹面板、不自动结算，也不再给说书人逐条私聊提醒（2026-12-25 起全静默、仍由说书人手动结算）；白天【声称 / 猜测】**单入口 / 单面板**（2026-12-26）：魔典上只有一个按钮、一个面板，面板照常打开，存活与已公开死亡都能发起（死后条目并入同一面板，由 `BOTC_PublicDead()` 决定本次列哪些、点击时再走 `BOTC_DeathClaimEntryOK()` 放行），选身份 → 点头像选座位 → 公聊声称，冷却、每日次数、按钮可见性、座位号与死亡状态校验一律照常；只有各入口末尾的「自动判定」被 `BOTC_ClaimManualSkip()` 静默跳过（不自动结算、不自动判胜、不发 token、不给结果；猎手判定框、精神病患者驳回询问、月之子 / 呆瓜的死亡选择结算、猜书生 / 猜醉酒 / 猜落难 / 戏法师 / 炼金术士 / 杂耍艺人 / 维齐尔的自动统计、哥布林自动判胜、异教领袖 20 秒全员投票都不出现），并给说书人一条私聊「…（本剧本需手动处理）」；`BOTC_PickChoose()` 的 mode 3 不再按板号提前收口。③ 自动胜负被锁定：`BOTC_ShowWin()` 在 `g_manualWin` 为假时静默拦下（2026-12-25 起不再逐次提醒），说书人自己点【宣布胜负】照常封盘（不借 `g_winLocked`，否则会把手动宣布一起挡掉）；「本局胜负必须由你手动宣布」与称号获取、本剧本纯手动三条一起，改由**进入剧本**（取名结束 / 跳过取名，私聊频道刚开放）的 `BOTC_GraduationIntroHints()` 各私聊说书人一次，正式入夜不再补发（2026-12-25）。本板也不自动分配开局 / 首夜的被动 token（`BOTC_OpeningMarkSync()` / `BOTC_FirstNightMarkerSetup()` / 开局那一刻的 `BOTC_NoDashiiSync()` / `BOTC_DxeSetup()` / `BOTC_ActorSync()` 都不执行、不播报），也不发「首夜不在场身份」汇总提醒（`BOTC_BluffFirstNightReminder()` 直接返回，弹窗与【发送】发放流程不变）。④ 每夜的夜序提醒 `BOTC_WakeListHint()` 整段不发说书人私聊。⑤ 点说书人自己的座位只提示「无法使用技能」，不打开使用技能面板、不给座位 1 赋临时角色。⑥ 不提供随机配板：魔典的【随机配板】（`BOTC_Deal()`）与手动配板面板里的【随机选择】（`BOTC_RsRandom()`）都只给提示，要求说书人逐个角色打勾后【发给座位】；打勾（`BOTC_RsToggle()`）、【发给座位】（`BOTC_RsApply()`）、【确认发放】（`BOTC_ConfirmDeal()`）不受影响。本板纯手动，手动配板链路的配比提示一条都不播：`BOTC_CompPlanFlush()`（设置调整 / 夹断）与 `BOTC_CompFinalActual()`（实际发放）在 `BOTC_BoardManualOnly()` 为真时直接返回，配比计算与名额夹断本身不变；其它剧本口径不变。⑦ 不做配板检测：`BOTC_StartCompCheck()` 在本板直接返回空串（配比 / 重复角色 / 认知偏差 / 提线木偶 / 堤丰之首 / 卡扎力 / 召唤师×恶魔 / 小怪宝等一律不报），`BOTC_StartCompRemind()` 里的克星互斥段被 `BOTC_BoardManualOnly()` 跳过；只剩「每个座位都要有身份」和「必须先点【确认发放】」两条必要步骤。提醒去重表 `g_manualHint`（索引 = 座位 × 14 + 类别）由 `BOTC_GrimInitData()` 清零。**信息位自动统计 / 正确信息展示等自动化内容在本板也不出现，这是设计预期，不是缺陷**；其他剧本行为完全不变。

- 【翻云覆雨（21）】（2026-12-23）：21 号板为固定民间剧本，`g_boardRoleN[21] = 25`（镇民 13 / 外来者 5 / 爪牙 4 / 恶魔 3），槽位顺序按剧本映射表；`g_boardLegacy[21]` 带灯神（176，默认开启）与私货商人·疯子助手（175，默认关闭）。**灯神在板 21 默认可作为传奇角色**（`g_boardLegacy[(21 * 8) + 0] = 176`，`BOTC_LegacyApply` 默认开启，不进 `g_boardRole` 随机角色池；2026-12-24 复核）。灯神只作传奇归属 / 图标基底，隐士 4 条可选规则以「灯神 · 隐士 × …」相克词条显示，`g_jinxA` / `g_jinxB` 不写 176；开局后「添加传奇角色」按钮隐藏（`BOTC_BsBtnRender`），灯神不能中途加入。封面 `botc_board_fanyun.dds` 为 256×256、32bpp BGRA、未压缩、单 mip。
- 【无神论随机配板】（2026-12-23）：`g_athDeal` 为真时 `BOTC_DealEvilRoleCount()` 返回 0，`BOTC_Deal` 走纯善良分支（不抽恶魔 / 爪牙，`demonPick = -1`、`mc = 0`），首夜黄昏也不会触发赏金猎人转化（`BOTC_BountyFirstDuskBegin()` 在无神论局直接收口）；其余剧本的邪恶名额仍是「1 恶魔 + 基础爪牙数」，行为不变。善良座位数统一由 `BOTC_CompPlanBuild()` 的 `g_cpAth` 分支给出（= 全部座位），不再在 `BOTC_Deal` 里单独算 `maxOc`。2026-12-24 收口：无神论局发给说书人的配板提示只留 `BOTC_CompPlanBuild()` 这一条（「无神论者本局在场 → 不发放恶魔与爪牙，全部座位发放善良角色」）；钉入 83 的「【配比】无神论者（83）本局在场。」、换掉邪恶座位的「【无神论者】在场：爪牙和恶魔的座位已换成不在场的善良角色（本局没有邪恶）。」以及纯善良分支开头那条重复播报都已删除（动作不变，只是不再重复播报）。

- 【设置调整 · 两条路径共用一份实现】（2026-12-24 审计收口）：随机一键发牌（`BOTC_Deal()`）与手动配板【随机选择】（`BOTC_RsRandom()` / `BOTC_RsApply()`）不再各写一套配比，全部走下面五个函数：
  - `BOTC_CompPlanReset()` / `BOTC_CompPlanNote()` / `BOTC_CompPlanBuild(n)`：输入 `g_cp*`（基础名额 + 男爵 / 教父 / 方古 / 亡骨魔 / 饕餮 / 赶尸人 / 气球驾驶员 / 隐士 / 哨兵 / 任意数量外来者 / 堤丰 / 军团 / 无神论），先加总所有变化，再按「善良座位上限 → 剧本外来者池上限」两次收敛，输出 `g_cpOc / g_cpTc / g_cpMc / g_cpGoodSeats`。善良座位数按结构区分：普通局 `n - mc - 1`、军团局 `n - lg`、无神论 `n`。
  - `BOTC_CompPlanFlush(who)`：只播**实际生效**的设置调整（夹断 / 未生效 / `-0` 都写明，不允许先播随机值再播调整值），不再播「【配比】最终：…」汇总；配比汇总只在收尾（巡山人 / 唱诗男孩 / 卡扎力 / 召唤师 / 赏金猎人）之后由 `BOTC_CompFinalActual(who)` 按座位真身重数一遍，播唯一一条「【配比】实际发放：…」。随机一键发牌与手动配板（含【随机选择】/【发给座位】）同一口径，没有调整时 `BOTC_CompPlanFlush()` 不播任何内容。
  - `BOTC_CompTyphonBlock(evilN)`：堤丰之首的「邪恶相邻、恶魔居中」，恶魔留在第 0 格、其余爪牙先左后右贴住恶魔，两条路径共用（旧手动路径完全不重排，开局 ⑧ 必拦）。
  - `BOTC_SetupAdjustRun(ocTarget)`：无神论纯善良（邪恶座位换成善良角色：`BOTC_PickBoardGood(true)` 先取剧本里还没发出去的角色，全部发完再复用，善良角色可以不唯一；一个能用的善良角色都没有时私聊说书人点名该格）→ 卡扎力 → 召唤师 → 炼金术士木偶 → 木偶假身份 → 气球驾驶员×提线木偶 → `BOTC_RangerEnsure()`（巡山人→落难少女）→ `BOTC_ChoirboyEnsure()`（唱诗男孩→国王）→ `BOTC_AlchemistStageEnsure()`（炼金术士的设置阶段型爪牙能力）→ 堤丰播报 → `BOTC_MarionetteSync()`。顺序与旧的 `BOTC_Deal` 收尾一致，`BOTC_RsApply` 也走同一入口；赏金猎人的转化在 2026-12-28 起改到首夜黄昏，不在配板收尾执行。
  - `BOTC_DealAbort(why)`：抽不到恶魔 / 爪牙 / 镇民时清空 `g_mark` 与 `g_scrUsed`、`g_dealConfirmed = false`、`BOTC_GrimResetPerPlayer()`，并私聊「本次发牌未完成…魔典已回滚」，不再留半成品魔典。
  配套修正：手动配板也会掷隐士 -1（`BOTC_RsOpen()` 补 `g_hermitMinus`，旧实现只让随机一键掷）；外来者兜底改用 `BOTC_PickBoardRoleKind(1, -1)`（不再绕过去重 / 克星互斥 / 5%），且 `outPoolN` 的计数口径与抽取口径一致；军团局 `tc/oc` 不再被 `maxOc` 重算覆盖；小怪宝把恶魔格改爪牙时补抽到男爵 / 教父也参与配比；自定义角色 `+N 爪牙` 同步前移善良发座起点 `pos`（旧写法会被发座覆盖回镇民），数量修正只在真正生效时播报；无神论者钉入不再顶掉气球驾驶员 / 村夫 / 罂粟种植者 / 失忆者；村夫固定 1 + 摇到的数（含 40% 分支的 1 名）；提线木偶移动改为**交换两格真实身份**（`g_mark` 互换 + 118 随行 + 179 / 隐士记录随行），不再只搬 token；赏金猎人改到首夜黄昏由说书人选人（见下条），配板阶段不再自动转、也不再要求预先有「邪恶」token。用例见 `tools/tests/test_deal_comp_consistency.py`。

- **教父（39）· 手动配板只在剧本含教父时掷方向**（2026-12-26）：`BOTC_RsOpen()` 的 50/50 以前**无条件**掷并当场私聊播「【教父】本次随机选择先按外来者 +1 / -1 配板…」，触发条件一项在场数据都没读 —— 板 18（毕业考试）角色表 25 个格子里没有 39、纯手动也发不出教父，打开【手动配板】照样弹这条提示。现在 `g_gfPlus` 只在 `BOTC_BoardHasRole(39)` 为真时每局掷一次，开面板不再播报；方向提示统一由 `BOTC_CompPlanFlush()` 在教父真的落进本局勾选后播「教父在场 → 外来者 ±1、镇民 ∓1」，与随机一键发牌同一口径（随机路径 `BOTC_Deal()` 只掷不播，勾中才由同一个收尾函数播报）。开局校验 `BOTC_StartCompCheck()` 不读 `g_gfPlus`，仍只看实际座位（`BOTC_SeatOfRole(39)`）并枚举两个方向。用例见 `tools/tests/test_godfather_manual_hint.py`（10 条：板 18 无教父零播报且不掷、剧本含教父仍掷且不重复掷、教父真在场时收尾播 ±1、校验不读方向、两条路径接线）。

- 【首夜互认 · 一局一次 + 补充清单】（2026-12-23）：`BOTC_AutoWakeEvilStep()` 不再用夜号判首夜，改为「游戏正式开始（`g_started`）后 + 本局还没发过（`g_evilInfoDone`）」，只有「夜号 > 1 且天号 > 0」才记成已发；`BOTC_AutoWakeReset()` 重新无条件把 `g_evilStep` 归零，避免上一段未完成进度吞掉整段互认。点【开始唤醒】时，`BOTC_WakeListHint()` 在首夜清单里补列「爪牙与恶魔互相得知」，说书人能看到这一步确实存在。

- 【首夜互认 · 手动唤醒补发】（2026-12-23 缺陷修复）：首夜固定信息原来只挂在【唤醒下一个】的自动链上，说书人整夜点【手动唤醒】（自定义剧本里自定义角色 301..500 没有内置夜序，按文档就从魔典手动唤醒）时爪牙 / 恶魔互认一条都不会发，玩家侧表现为「邪恶互认没有通知」。现在把第 0 / 3 步抽成 `BOTC_EvilMinionInfoSend()` / `BOTC_EvilDemonInfoSend()`（罂粟 / 军团 / 小怪宝口径不变，一局只发一次由 `g_evilMinionSent` / `g_evilDemonSent` 收口），`BOTC_WakeManualAt()` 在真正唤醒前调用 `BOTC_EvilInfoManualTopUp()` 按 11 / 17 位次补发，提线木偶在板时顺带补 `BOTC_SendMarionetteToDemons()`；自动链已经起步（`g_evilStep > 0`）时不再越位补发，【毕业考试（18）】保持手动唤醒只建私聊、不自动补发。两枚分步标记由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 每局清零。

- 【隐士（174）·「是隐士」179 自动放置与自带功能】（2026-12-23）：随机发牌 `BOTC_Deal()` 自动发放 179，手动配板 `BOTC_RsApply()` 先让说书人选（见下条 2026-12-24），此外 `BOTC_OpeningMarkSync()` 在【游戏正式开始】对所有座位补一次 `BOTC_HermitCogSync()`（幂等），固定板 / 说书人手动改身份同样会拿到 179 与「以为的角色」。新增 `BOTC_HermitCogImpaired()` 接入 `BOTC_SeatImpairedCore()`：剧本存在酒鬼（14）或疯子（38）且带 179 时，隐士按对应认知偏差处理（信息可错、能力不生效），不再额外打「是酒鬼」8 /「是疯子」49；身份读取与「以为的角色」显示不变。校验失败只报允许开始游戏的外来者数量集合与当前数量，不再逐项列出角色修正。
- **隐士（174）· 外来者 -0/-1 按方案 A 结算**（2026-12-24）：官方加法照旧 —— 男爵 +2 / 教父 ±1 / 方古 +1 / 亡骨魔 -1 / 饕餮 +1 / 赶尸人 -1 / 气球驾驶员 +1 / 哨兵 ±1 先全部加总，再由 `BOTC_Deal()` 在自己的名额结算段（`设置调整·统一应用差值` 与 `tc = maxOc - oc` 之后、`【外来者配额不能超过当前剧本的可抽数量】` 之前）结算隐士：名额 `>= 2` 时 `oc - 1`、`tc + 1` 并置 `hermitPin`（抽取时 `outR[0] = 174`，只减少其他外来者）；名额 `== 1` 时按 -0，这一格留给隐士本人；名额 `== 0` 时本局没有外来者、隐士不出场。卡扎力 / 堤丰之首 / 限局保持随机 0..4 不叠加；军团局把唯一外来者位留给「酒鬼以为自己是赏金猎人」时隐士不钉位。配比提示只在隐士真被发出去时出现隐士字样，名额为 0 时只写「外来者名额为 0，本局没有外来者」。手动配板 `BOTC_RsQuotaUpdate()` 补上与随机发牌同口径的 174 分支，`BOTC_RsRandomSyncOutsiders()` 丢超编、自定义角色 -N 外来者顶人、巡山人（77）换落难少女都跳过 174，避免「-1 生效了、场上却没有隐士」。
- **隐士（174）· -0 / -1 两条路径口径对齐 + 开局校验不再强制 -1**（2026-12-26 缺陷修复）：用户报「外来者 3 名（基础 2 + 方古 +1，隐士 -0）仍然点不了【游戏正式开始】，提示允许 2 名」。根因两处、同一个口子：① 随机一键发牌 `BOTC_Deal()` 把 `g_cpHermitPool` 算在 `BOTC_CompPlanReset()` **之前**，Reset 把它清回 false 后没有再赋值，于是本板（翻云覆雨 21）永远走「剧本里没有别的外来者 → 隐士 -0」分支，实际发放比校验侧多 1 名；② `BOTC_StartCompCheck()` 反过来把隐士一律按 `oc - 1` 预扣，两边口径相反。修法：`BOTC_Deal()` 的池子赋值挪到 Reset 之后、`BOTC_CompPlanBuild()` 之前（与手动配板 `BOTC_RsQuotaUpdate()` 完全同序同口径）；开局校验新增 `BOTC_OutsiderAllowMatch(oc, real, maxOut, gf, bal, sent, huntsman, hermit)`，把隐士的 -0 / -1 和教父 ±1 / 气球驾驶员 0~+1 / 哨兵 -1~+1 / 巡山人 0~+1 放进同一套离散枚举（`oc >= 2` 才允许 -1 分支），富余的 `BOTC_OutsiderSetupMatch()` 口径不变。唯一保留的隐士硬错仍是「真身在座却算出 0 名外来者」。炼金术士的设置阶段型 `oc ± N`（20 / 39 / 126）位置不变、不再与隐士预扣互相叠加。用例见 `tools/tests/test_hermit_start_check_direction.py`（8 条）与 `tools/tests/test_hermit_outsider_quota.py`。
- **隐士（174）· 手动放入场先问认知偏差**（2026-12-24）：剧本里同时有酒鬼（14）或疯子（38）时，手动配板 / `BOTC_RsApply()` 把隐士发到座位不再自动随机一张认知卡，而是像魔典手改 174 一样先弹 `BOTC_CogPickOpen()`（类型见下条），由说书人指定他「以为的角色」；取消 = 回退成普通隐士（不打 179）。隐士没被发到座位上时不弹面板、不写任何隐士提示；剧本不含 14 / 38 时照旧直接落普通隐士。随机发牌 `BOTC_Deal()` 与【游戏正式开始】的 `BOTC_OpeningMarkSync()` 兜底口径不变。
- **隐士（174）· 认知偏差类型按剧本分流**（2026-12-24）：新增 `int BOTC_HermitCogKind()`，随机配板 `BOTC_HermitCogSync()`、手动配板 `BOTC_RsApply()`、魔典手改身份 `BOTC_PickChoose()`、麻脸巫婆创造隐士 `BOTC_HagApplyReal()` 四条入口共用，不再各自写一遍优先级。翻云覆雨（21 号板）自带酒鬼（14）与疯子（38），剧本随附的灯神相克要求两种认知都能出现 → `RandomInt(1, 2)` 各 50%，不再酒鬼优先；其它剧本**不掷骰**、按剧本里有没有酒鬼 / 疯子直接定：有酒鬼就是酒鬼认知（`cogKind = 4`，以为自己是镇民），只有疯子就是疯子认知（`cogKind = 5`，以为自己是恶魔），两者都在同一剧本时按现有酒鬼优先，两者都没有返回 `-1` 走普通隐士（`RandomInt(1, 2)` 只出现在 `g_board == 21` 分支里，非 21 号板一次随机数都不消耗）。提示与 token 仍按各自类型的口径走：都只打 179「是隐士」，不额外打 8 / 49，「以为的角色」写进 `g_mark` 与 `g_hermitBelieveRole`（麻脸巫婆那条走 `BOTC_HagBelieveOpen()` 的 kind 174 / 175）。

- **隐士（174）· 借用记录等价真身 + 戏子（改）善良判定**（2026-12-25）：`BOTC_HasAbility()` 里「拥有剧本内全部外来者能力」抽成 `BOTC_HermitOutsiderAbility()`，真身 174 与**借用记录** `g_grantRoleBy == 175`（食人族吃到隐士 / 哲学家借到隐士 / 说书人【赋予能力】给隐士）共用这一份判定 —— 排除 174 与 143..146、剧本里没有的不给、死亡后只保留类别 21 / 22；借用者中毒 / 醉酒 / token 224 仍由能力层失效，`BOTC_SeatTrueRole()` 真身读取不变（仍返回借用者本人，入殓师复制 / 死因 token / 哲学家借悟道者那套判定不受影响）。`BOTC_GrantApply()` 的入口守卫自 2026-12-26 起统一走 `BOTC_GrantRolePickable()`（内置 0..300、排除 143..146 与传奇 / 奇遇），175（隐士）与 182（暴乱）不再单独写死，选完不会被拒掉。同日 `BOTC_RawSeatAlign()` 的戏子（改）169 善良锁定口径由 `0..172` 扩到 `0..172 + 174`：隐士被「邪恶」token 15 打到也不再转邪；这是身份判定，不看能力是否生效（中毒 / 醉酒 / 失去能力仍锁回善良），175 以上角色不受影响。用例见 `tools/tests/test_hermit_174_borrow.py`。

- **隐士（174）· 认知偏差面板第 5 枚「隐士」+ 换座同步**（2026-12-26）：剧本里同时有隐士（174）与酒鬼（14）或疯子（38）时，身份标记面板（`BOTC_BuildPick` / `BOTC_PickCogRender`）的「认知偏差」多一枚「隐士」（`g_pickCogBtn[4]`，显隐只看 `BOTC_PickCogHermitPanelOn()`，渲染阶段不调用会掷骰的 `BOTC_HermitCogKind()`）。点它是 `BOTC_PickCogHermitToggle()`：魔典保留说书人已经选好的「他以为的角色」，只打「是隐士」179 并同步 `g_hermitSeat` / `g_hermitBelieveRole`，再点一次撤回；还没选角色时走原有的「先点后选」（`g_pickCogPending = 4`，由 `BOTC_PickCogApplyPending()` 结算）。候选阵营按剧本分流（`BOTC_PickCogHermitRoleOk()`）：含酒鬼 → 镇民、含疯子 → 恶魔、两者都在（21 号板）时两种都允许，悟道者（118）与 174 自身不能当认知对象。同日修复换座位：`BOTC_SwapPerSeatRuntime()` 在 179 与「以为的角色」随格对调的同时把 `g_hermitSeat` 按 x↔y 重映射，换座后接手者不会再被 `BOTC_SeatTrueRole()` 的首条判定读成「没有认知偏差的普通隐士」（`BOTC_SeatSwap` 与 `BOTC_TellerHandover` 两条入口共用）。麻脸巫婆创造隐士（`BOTC_HagApplyReal` → `BOTC_HagBelieveOpen` 174 / 175）与魔典手改身份（`BOTC_PickChoose` → `BOTC_CogPickOpen`）此前已按同一口径先弹认知偏差面板，本次只补核查与回归。用例见 `tools/tests/test_hermit_cog_panel.py`。

- 【传奇 / 奇遇不进夜序预览】（2026-12-23）：新增 `BOTC_NightOrderRoleShown()`，team 4（传奇）/ team 5（奇遇）角色（含自定义 301..500）不再进入剧本页夜序预览、游戏内夜序面板与夜序调整列表；只过滤显示集合，`g_noAllFirst` / `g_noAllOther`、自定义插入键与实际结算不变（180 亡魂 / 181 暴乱照旧）。

- 【单人测试 · 情报审计】（2026-12-23）：`BOTC_InfoSend()` 遇到没有真人客户端的座位（电脑 / 假座位）时，除 `BOTC_TestSeatSink()` 外，测试模式关闭（人数 ≥ 6）也要给说书人私聊留一条「没有真人客户端（电脑 / 假座位），内容：…」；测试模式本身由 `BOTC_TestSoloOn()` 按当前人数自动判定（< 6 开启、≥ 6 关闭），不再有手动开关。

- 【灯神（176）· 开局公开相克规则与全体指认阶段】（2026-12-23）：`BOTC_LegacyAnnounce()` 在板子带灯神时，把 `g_jinxOwner == 176` 且 `BOTC_JinxShown()` 为真的相克词条逐条播到公聊（标题取 `BOTC_JinxTitle()`，正文由三段拼成）。`BOTC_PointStart()` 增加 `g_chatMode == 2` 判定：全体指认只在白天的公聊阶段可用。

- **毕业考试（18）· 默认带入骗人精**（2026-12-23）：板 18 的传奇候选里只有骗人精（182），由 `BOTC_LegacyApply()` 在 `b == 18` 时默认开启；1–17 / 19–21 不列候选，自定义剧本（7）可以在「传奇/奇遇」里勾选但默认关闭。骗人精不自动触发、不改写信息、不放 token，是否给出「有问题」的信息、何时把 token 229「失去能力（骗人精）」放到角色标记旁，全部由说书人裁定。

- **毕业考试（18）· 进入剧本三条提示**（2026-12-25）：称号获取 / 胜负必须手动宣布 / 本剧本纯手动三条，统一由 `BOTC_GraduationIntroHints()` 在进入剧本那一刻（`BOTC_EnterScript()` 末尾：取名结束与跳过取名两条路共用，私聊频道刚开放、日志刚清空）私聊说书人各一条；只发一次（`g_gradIntroHinted`），正式入夜（`BOTC_GameStartGo()`）与每夜入夜（`BOTC_NightGo()`）都不再补发。重开 / 重新进入剧本由 `BOTC_BoardOpen()` 把标记清回假，换局由 `BOTC_ResetGameVars()`、新图由 `BOTC_GrimInitData()` 清零。三条都只走 `BOTC_PmStore`（说书人私聊），不进公聊、不进字幕；选板页 `BOTC_BoardSelect()` 不再弹称号本地提示，非 18 剧本一条都不发。正式入夜仍保留的板 18 专属提示只有 `BOTC_TitleGameBegin()` 的三条「不具备称号资格」说明（依赖开局快照，暂未改动）。用例见 `tools/tests/test_graduation_intro_hints.py`。

**DLC 剧本只使用自己的角色集合**（2026-12-16）：`g_boardRole` / `g_boardRoleN` 的第 101 槽是该剧本的独立角色池（当前占位为 `0`），不是原版角色池的延伸。所有按「当前板子」取角色的路径（夜序视图 `BOTC_NightOrderRender`、`BOTC_KeyInPlay`、`BOTC_FakeRandomMarks`、`BOTC_GridPlan` / `BOTC_GridBuildCat`、`BOTC_RsRandomSyncOutsiders`、`BOTC_ManInfoDreamer`、`BOTC_TestHag`、`BOTC_HasCustomRoleOnBoard` / `BOTC_BoardHasCustomRole`、`BOTC_BoardHasRole`、`BOTC_BluffRoll`）都必须按 `BOTC_BoardValid()` 判断，只有 `g_board < 1`（还没选板）才回退到 1 号板；不得为了让 DLC 板取到角色而把原版角色池写进 DLC 槽位。角色清单接入前，选板点击由 `BOTC_ClickDo` 按 `BOTC_BoardIsDlc()` 拦截并公聊提示，`BOTC_BoardSelect` / `BOTC_BoardStart` / `BOTC_BoardStartGo` / `BOTC_BoardPick` 与 `-board` 命令同样不放行 DLC。

### 2.2 选板 UI 与人数

- 选板页有四个一级分类，从左到右依次为官方剧本、民间剧本、华灯初上、DLC 剧本。官方剧本含 1“暗流涌动”、2“黯月初升”、3“梦殒春宵”；民间剧本含 4“瓦釜雷鸣”、5“夜半狂欢”、6“罂粟花开”、8“横行霸道”、9“何方教众”、11“心理博弈 XI”、12“信口雌黄”、13“全员追忆”、18“毕业考试”、19“环首奇景”、20“长夜险恶”、21“翻云覆雨”，自定义剧本入口位于该分类第一格，由说书人点击；华灯初上含 10“风雅集”、14“成双成对”、15“移花接木”、16“各怀鬼胎”、17“牵丝戏”；DLC 剧本页（`g_boardPage == 4`）当前只有 101“西西里街”，51..100 / 101..150 预留给半原创 / 完全原创角色 DLC。
- 每页最多 12 格（6 列 × 2 行）；一页放不下时按 `BOTC_BoardPageItems()` 自动分页，页号保存在 `g_boardPageIdx`，页内格位由 `BOTC_BoardPageSlot()` 换算成 `BOTC_BoardAtSlot()` 的全局槽位。民间剧本共 13 个剧本（自定义入口 + 12 张板，槽位 0..12）→ 2 页：槽位 0..11 在第一页，槽位 12（21“翻云覆雨”）单独在第二页；【上一页】/【下一页】在【换说书人】左边，只有多于一页的分类才显示，切分类或重开选板页回到第一页。分页逻辑不依赖具体板号。
- **19「环首奇景」**（2026-12-23）：民间剧本页槽位 10（该页第 11 格），25 个内置角色（镇民 13 / 外来者 4 / 爪牙 4 / 恶魔 4），
  无旅行者；教父 ±1 外来者、亡骨魔 -1 外来者、酒鬼替换镇民全部走既有配板引擎，夜序沿用内置位次，
  封面 `botc_board_hsqj.dds`。炸弹人在本图是 10 秒指向 + 说书人手工裁定（最高票不自动处决），三名保留者没有「幸存」token，
  开局前须知见 [hanshou-qijing-plan.md](hanshou-qijing-plan.md) 第 9 节。
- **民间剧本接入评估**（2026-12-23）：新剧本优先按「内置角色映射 + 自定义剧本 / 分享码」评估能否直接落地，
  名称与图标一律沿用内置角色，不用外来名称与外部素材；首个案例《环首奇景》（Navean，30 个角色里 25 个可映射、
  5 个旅行者未接入）见 [hanshou-qijing-plan.md](hanshou-qijing-plan.md)。
- 只有说书人能切换分类，进入倒计时后禁止切换。
- **局内换座位窗口**（2026-12-25 恢复）：进入剧本、取名结束洗完座之后才开放；【游戏正式开始】的
  10 秒倒计时（`g_startPending`）一出现即禁止，点【换座位】只提示「开场倒计时开始后不能换座位」并
  清掉进行中的选择 / 待应答；正式开局后按钮收起。确认发放（`BOTC_ConfirmDeal`）仍处于窗口内，
  不再关闭换座。只有「玩家 ↔ 玩家直接互换」：两端都必须是有效玩家座位（2..13），说书人座位、空位、
  假座位一律拦下；换局 / 重开 / 退回剧本选择 / 切阶段都会清空换座状态。
- **开始说书后的选板页锁**（2026-12-23）：点过【开始说书】后，【换说书人】按钮立即收起；
  `BOTC_SwapApply`、`BOTC_SwapAnswer` 与说书人主动选人列表都走 `BOTC_BoardStartLocked()` 硬拒绝，
  `BOTC_BoardStart()` 调用 `BOTC_SwapRejectAll()` 把队列、正在应答的队首和弹窗一次性清空并公聊提示。
  取消说书或开局失败时由 `BOTC_SwapBoardRender()` / `BOTC_BoardNavRender()` 恢复按钮。
  锁定条件覆盖倒计时（`g_boardStarting`）、取名（`g_introOn`）、正式开局（`g_started`）与提名阶段（`g_phase != 0`）。
- **开始说书后的翻页反馈**：锁定期点击【上一页】/【下一页】由 `BOTC_BoardStartNavBlocked()` 提示
  「已经开始说书，不能再翻页；如需更换剧本请先点【取消说书】。」，不再静默吞掉点击。
- 说书人退出自动交接仍只在正式开局前生效（`BOTC_TellerLeftHandover` 的 `!g_started` 分支）；
  正式开局后 `BOTC_TellerHandover` 自身也会拒绝，防止残留入口直接调用。
- **剧本介绍副标题**（2026-12-24）：原「玩家难度 / 说书人难度」两行星级删除后，剧本按钮下方改为一行介绍文字（`g_boardSubtitle`，13 格，沿用原第一行难度标签的 320×22 位置 y=452 / 862 与 `ModLeftSize16` 字号）。文本由 `BOTC_BoardSubtitle(name)` 按 `BOTC_BoardName(b)` 的板名匹配，不按板号硬编码：毕业考试「说书人考试，纯手动说书」、信口雌黄「科学怪人快速上手剧本」、长夜险恶「召唤师快速上手剧本」、翻云覆雨「隐士快速上手剧本」、夜半狂欢 / 横行霸道「娱乐剧本」；其它剧本、自定义剧本入口与空槽返回空串并隐藏控件。只做整行文本渲染（不逐字、不参与搜索、不参与板有效性判断），不加颜色标签，也不改动按钮布局、翻页与换说书人逻辑。板名与副标题的对应关系、空串隐藏与「无打字机效果」见 `tools/tests/test_board_subtitle.py`。
- 选板页不再提供手动人数修正；参与人数按实际在场玩家自动统计并显示为只读文字。
- 真人说书不限选板时间；旧的 30 秒倒计时只保留给已废弃的智能说书路径，不要恢复 AI 选板。
- Rs 随机配板的可下发角色由 `BOTC_RsSelectableRole()` 统一判断：普通角色为 `0..172 + 174`，`301..500` 自定义角色（`BOTC_RoleIsCustom`）还必须已有角色名；该范围覆盖已选计数、外来者补齐 / 互换、当前身份恢复、随机候选、手动点选和最终收集。计数与最终收集都扫描 `0..1000` 的唯一勾选角色，不依赖当前板子清单或重复条目。人数不符时 `BOTC_RsApply()` 只提示，不取消或清空旧局；本次开始下发后，重复确认不会再次清局，重新打开 Rs 面板才允许再次主动配板。
- 手动配板（`BOTC_RsApply()`）与随机配板（`BOTC_Deal()`）的认知偏差结果必须一致：疯子（38）用本局恶魔当「以为的角色」并打「是疯子」49，提线木偶（93）由 `BOTC_MarionetteSync()` 补 118，酒鬼（14）补一张剧本内未发出的镇民 +「是酒鬼」8，悟道者（118）补一张剧本内未发出的外来者 +「是悟道者」140。认知皮只在当前剧本 `g_boardRole` 里取，避开 14 / 38 / 83 / 118 / 174、143..146 以及已经发给其他座位的身份（否则【游戏正式开始】的重复角色校验会报错）；已经带对应认知 token 的座位不重掷、不重复打标。悟道者（118）这一条 2026-12-20 起按剧本收窄：剧本含酒鬼（14）或疯子（38）时排除 174（隐士自己已经带认知偏差），剧本不含时 174 仍可当假外来者——此时 `BOTC_SeatTrueRole()` 靠「是悟道者」140 读回 118，不按 `g_mark = 174` 误读；判定入口是 `BOTC_WudaoCogHermitOk()`，两条自动路径都只过滤 174，其余外来者候选与说书人手选不变。
  **认知互斥（2026-12-24）**：118 是镇民，光按阵营过滤挡不住，所以另有一条「认知皮黑名单」——酒鬼（14）/
  提线木偶（93）不能以为自己是悟道者，悟道者（118）不能以为自己是酒鬼（14）/ 疯子（38），
  也不能以为自己是「剧本含酒鬼 / 疯子时的隐士 174」（`BOTC_WudaoCogHermitOk()` 为假）；
  隐士的酒鬼认知（`BOTC_PickCogAllowed` 的 k = 4、模式 16 的 kind = 174）与隐士的疯子认知（k = 5 / kind = 175）
  同样不能再套「悟道者 118」。
  执行点：`BOTC_PickCogAllowed()`（局中手动 token 与认知偏差面板模式 62 的二次校验；
  2026-12-26 起配板 / 摆位阶段不调用，只留局中即时拦截）、
  `BOTC_CogTokenPlaceErr()`（点【确认下发身份】后的 `BOTC_StartCompRemind()` 统一校验五类认知偏差 token 8 / 49 / 118 / 140 / 179，
  拦旧状态 / 手改状态）、
  `BOTC_PickModeRoleAllowed()` 模式 9 / 16 / 26、`BOTC_WudOutsiderPick()`、
  `BOTC_HagBelieve()` 的 118 分支、`BOTC_MarionetteFakeRole()` 的兜底池（另排除失忆者 73），
  随机发牌里酒鬼认知皮抽到 118 时改为在剧本镇民里重抽一张（不留空）。
  说书人手动选择本身仍然可用，只有上述互斥组合会被拒绝。
- **隐士（174）· 认知偏差自动发放**（2026-12-20 统一口径）：触发条件只看剧本 —— `BOTC_BoardHasRole(14)`（酒鬼）或 `BOTC_BoardHasRole(38)`（疯子）为真时，隐士座位自动带认知偏差：有酒鬼 → 以为自己是剧本内某名镇民（酒鬼认知）；只有疯子 → 以为自己是剧本内某只恶魔（疯子认知）。入口是 `BOTC_HermitCogSync(seat)`，`BOTC_Deal()`（随机发牌）与 `BOTC_RsApply()`（随机配板 / 手动配板，固定板与自定义剧本共用）都只调用它，两处口径一致；`BOTC_RsApply` 里的调用排在悟道者认知外来者抽取之后、`BOTC_GrimResetPerPlayer()` / `BOTC_GrimRender()` 之前，玩家看到身份时标记已就位。它只写 `g_mark`（以为的角色）、`g_hermitSeat` / `g_hermitBelieveRole[座位]` 与「是隐士」179，不叠 8 / 49；认知卡只在当前剧本里取（避开 14 / 38 / 83 / 118 / 174、143..146 与已发给其他座位的身份），取不到时仍打 179 并保留 174 显示。幂等：该座位已有 179 直接返回，重复配板 / 重复发牌不重掷；魔典上写着 174 但带「是悟道者」140 /「是提线木偶」118 的座位不算真隐士，直接跳过（否则 `BOTC_SeatTrueRole()` 会把 118 / 93 读成 174）；换身份由 `BOTC_SetSeatRole()` 清 179 与两条隐士记录，第二局 `BOTC_ResetGameVars()` 清空 14×14×256 全部 token 行。
- **配板旧提示不残留**（2026-12-23）：配板 / 发牌写进说书人私聊的提示统一由 `BOTC_PmDealClear()` 按前缀整段清空，入口为随机发牌 `BOTC_Deal()`、魔典【随机配板】`BOTC_RsRandom()` 和手动配板下发 `BOTC_RsApply()`（先清、再按当前勾选重播 `BOTC_RsAdjReport()` 的配板修正、最后写本次发牌的认知偏差提示）。前缀清单必须覆盖配板阶段会写的每一类提示（含 `【隐士】`、`【随机发牌】`、`【气球驾驶员×提线木偶】`、`【卡扎力】`、`【赏金猎人】`），否则重新发牌后上一轮的「真身是隐士，以为是…（疯子认知偏差）」会留在私聊窗里冒充本次结果。用例见 `tools/tests/test_deal_hint_residue.py`。
- 自定义剧本（板 7）的角色池上限为镇民 14、外来者 6、爪牙 6、恶魔 6、传奇 4、奇遇 4（合计 40）；分类上限由 `BOTC_CatCap()` 决定，总上限在 `BOTC_CustomToggle()`，右侧已选槽位由 `BOTC_CustomSlotBase()` / `BOTC_CustomSlotMax()` 决定（`g_cSelIcon` 等三个数组长度 42 = 16 + 6 + 6 + 6 + 4 + 4）。调高或调低任何一类时，这三个函数、槽位行 / 列换算、数组长度与三处 `42` 循环必须一起改。
- **自定义剧本页 / 自定义角色编辑器的「传奇/奇遇」合并入口**（2026-12-20）：界面上 team 4（传奇）与 team 5（奇遇）合成一个 UI 分类 4「传奇/奇遇」，`g_cat` 与角色编辑器的阵营按钮都只到 4（`BOTC_CUIRoleCatCount()`），列表、计数、右侧已选槽位与取消选中统一走 `BOTC_CUIRoleCatName()` / `BOTC_CUIRoleCatN()` / `BOTC_CUIRoleCatAt()` / `BOTC_CUIRoleCatPicked()` / `BOTC_CUIRoleCatCap()` / `BOTC_CUISlotBase()` / `BOTC_CUISlotMax()`（合并组占槽位 34..41，前 4 个在第 1 行，第 5 个起换到第 2 行）。底层 `g_roleTeam` 仍是 0..5，`BOTC_CatCap()` 仍按 team 各限 4（合并后显示 4 + 4 = 8），随机配板的 `g_legendN` / `g_miracleN`、分享码拒绝 team 4/5、相克与胜负判定都不改；新增角色从 `BOTC_CRoleDefaultIcon()` 取默认图标，传奇 / 奇遇统一为私货商人 130，`BOTC_CRoleIconMatchTeam()` 允许两类图标互通。改这个合并口径时，两页的分类按钮、左右列表、`BOTC_CustomUnpick()` 的槽位映射与 `BOTC_CIconPickRender()` 的图标分类按钮必须一起改；图标选择页仍然按「传奇角色」「奇遇角色」两个分类展示候选。
- **自定义剧本 · 文本分享码**（2026-12-20，2026-12-22 修订）：自定义剧本页顶部【分享码】按钮打开二级面板（`BOTC_BuildShare()` / `BOTC_ShareOpen()`），导出与导入都只作用于当前槽位 1..12，剧本名不进码。码格式 = `B7` + 版本 `A` + 角色数（2 位 31 进制）+ 角色 ID（每个 2 位，`31² = 961 ≥ 301`）+ 2 位校验和，字符集 `23456789ABCDEFGHJKMNPQRSTUVWXYZ`（31 个，去掉 0/O/1/I/L）；40 个角色 87 字符、3 个角色 13 字符。**下标基准**：本图运行时 `StringFind` 返回 1 基下标（首字符 = 1，找不到 = -1），`BOTC_ShareCharIndex()` 统一减 1 转成 0 基后再参与前缀 / 数量 / 校验和 / 角色 ID 计算；首版漏了这一步，`'B'` 读成 10，前缀判定必然失败并误报「必须以 B7 开头」，数量、校验和、角色 ID 也整体偏移。`BOTC_ShareDecode()` 因此同时接受 0 基和首版（+1）两种校验和，保证 2026-12-20 导出的旧码仍可导入。导出 `BOTC_ShareExportCheck()`：含自定义角色（`301..1000`）直接提示「该剧本带有自定义角色，无法分享」；**传奇（team 4）/ 奇遇（team 5）不再阻断，自动跳过并在状态栏报忽略个数**；含隐藏 / 占位身份（143..146、123、124）仍拒绝，绝不静默丢角色；数量与恶魔只统计被写进码的角色。导入由 `BOTC_ShareDecode()`（字符集 / 前缀 / 版本 / 长度 / 数量 / 校验和 / ID 区间）+ `BOTC_ShareCheck()`（角色存在、非传奇奇遇、去重、分类上限、至少 1 恶魔）两层校验，导入端仍拒收传奇 / 奇遇 ID，全部通过才由 `BOTC_ShareApply()` 覆盖槽位并落盘；失败只报原因，`g_shareParsedN` 归零、不写半份数据。槽位已有角色时第一次点【导入到槽位】只提示，同一个码再点一次才真正覆盖（`g_shareConfirm` / `g_sharePending`）。导入后剧本名默认「分享剧本 + 日期」，私货商人规则清空，说书人可再改名后保存。

- **赏金猎人（90）· 首夜黄昏由说书人选择转邪恶**（2026-12-28）：配板阶段不再自动随机转一名镇民为邪恶（旧的配板自动转化与随机挑人函数已删除，`BOTC_SetupAdjustRun()` 不再调用）。`BOTC_FirstNightDuskBegin()` 在革命者 / 天使这些传奇角色行动之后调用 `BOTC_BountyFirstDuskBegin()`；`BOTC_AutoWakeNext()` 在天使首夜步骤之后也会补触发一次。触发条件：首夜 + 赏金猎人在场 + 尚未有镇民带「邪恶」15 + 不是卡扎力 / 无神论局 + 至少一名其他存活镇民。满足时用 `BOTC_ManualDeathOpen(赏金猎人座位, 90)` 打开单目标面板，说书人点选后由 `BOTC_MdAskConfirm()` 挂 15、清 14、`BOTC_TellAlignChange()` 当场私聊本人，并写说书人来源记录与 `BOTC_PeriodRecord()`；点【取消】由 `BOTC_MdAskCancel()` 收口，两者都只触发一次（`g_bountyDuskDone`）。没有合法目标 / 非赏金局 / 相克 / 无神论都直接提示且不自动随机。配板检测不再要求预先有「邪恶」token。用例见 `tools/tests/test_bounty_first_dusk.py`（15 条）。
- **开局配板检测 · 只提醒不拦截**（2026-12-27）：配板检测（`BOTC_StartCompCheck()`，含原有配比 / 外来者数量 / 重复角色 / 认知偏差 / 巡山人 × 落难少女 / 提线木偶邻座 / 堤丰之首 / 卡扎力 / 召唤师 × 恶魔 / 小怪宝 / 邪恶人数上限各项，以及原 `BOTC_GameStart()` 里的三段克星互斥）不再在【游戏正式开始】拦人。`BOTC_ConfirmDeal()` 末尾调用新的 `BOTC_StartCompRemind()`：把所有问题汇总成一条 `BOTC_NoticeKeep` 私聊说书人（仅在点【确认下发身份】之后触发，不广播、不进公聊），说书人可以无视提醒直接点【游戏正式开始】进入第一夜。`BOTC_GameStart()` 只保留「每个座位都要有身份」与「必须先点【确认发放】」两条必要步骤；开始入口只有 `g_grimStart` 一个，提醒也只在这一处触发一次。座位还没发满时 `BOTC_StartCompRemind()` 直接跳过，避免与正式开局的「还有座位没发牌」重复。板 18 仍整段跳过（`BOTC_StartCompCheck()` 返回空串、克星互斥被 `BOTC_BoardManualOnly()` 跳过）。用例见 `tools/tests/test_start_comp_remind.py`。

### 2.3 全员追忆角色池

- 当前初始化循环覆盖 `0..172`，并跳过 `143..146`、`i >= 151`、`113`、`115/116/117/118/119/121`、`123/124/126` 以及阵营 4/5。由于 `i >= 151` 被跳过，实际常规候选来自 `0..150` 中通过过滤的角色；以当前初始化代码为准。174 隐士不在该循环内，仍排除于全员追忆，本次只放宽 Rs。
- 旧文档“包含 0..147 中除……外全部角色”已不足以描述当前循环，不能继续作为新增角色的接入依据。
- 全员追忆发牌时，玩家只看到对应阵营的失忆占位身份，真实身份只在真值行。
- 【遮罩边界】（2026-12-27，用户报「全员追忆配板发戏法师，玩家侧显示戏法师」）：`BOTC_AmnesiaMaskRole()` 只把 143..146 四张占位身份本身原样返回，147 以后的真实角色（149 戏法师、174 隐士、179..183、301+ 自定义角色）一律按 `BOTC_RoleTeam()` 映射成对应占位身份（镇民 143 / 外来者 144 / 爪牙 145 / 恶魔 146）；传奇（team 4）、奇遇（team 5）与未登记阵营不是玩家可玩角色，统一给「失忆的镇民」143。旧守卫写成 `roleIdx >= 143` 就原样返回，会把 147 以后整段漏出遮罩。说书人侧真值行、魔典与私聊（`BOTC_SeatRoleStr()`）不受遮罩，实际发送的角色不丢。用例见 `tools/tests/test_amnesiac_sent_role_mask.py`。
- 全员追忆中身份怎么变要分时段：**正式开始前**（`g_nightNum == 0`）只重算占位卡（镇民 / 外来者 / 爪牙 / 恶魔 → 143..146）；**正式开始之后**（进入第 1 夜起）理发师、麻脸巫婆、说书人手动改、方古击杀等一切身份转变都直接显示真实新身份，私聊告知按 `BOTC_TransitionRoleName`：阵营没变只报角色名，阵营变了才带「善良的 / 邪恶的」前缀。真值行、夜间唤醒、技能面板和全部角色能力始终按说书人魔典结算。麻脸巫婆的认知覆盖（疯子以为自己是那只恶魔、悟道者以为自己是那个外来者、酒鬼以为自己是那个镇民）优先级高于占位卡：正式开始前占位卡遮住认知覆盖角色名，正式开始后直接显示认知覆盖的那个角色。
- 全员追忆中【我的角色】读玩家自己魔典上给本人标记的身份，不读真值行。
- 全员追忆中玩家必须先猜出自己的角色，才能修改自己座位的角色标记（`BOTC_PickOpen` 的自己那一格分支按 `g_guessRoleDone` 拦截）。猜角色只比对玩家眼前的身份：酒鬼 / 疯子 / 提线木偶 / 悟道者猜中他以为的那个角色就算猜对（`BOTC_BelievedRole`），网格也按这张表面身份的阵营列出（失忆的镇民只见镇民、失忆的外来者只见外来者、失忆的爪牙只见爪牙、失忆的恶魔只见恶魔），酒鬼 / 疯子 / 提线木偶 / 悟道者的本体不出现在网格里；猜对后自己那一格只写表面身份，不揭穿本体。
- 全员追忆中带【身份转变】系统提醒的转变（说书人手动改、方古传刀、麻脸巫婆、理发师交换等）视为玩家已经知道自己的新身份，`BOTC_ChangeRoleMsg` 发送提醒时自动置 `g_guessRoleDone`，解锁他自己那一格的标记修改，同时隐藏【猜角色】入口。
- 不在场身份面板可发送 3 个身份；随机候选、手动选择、显示、确认和发送统一使用 `BOTC_BluffRoleValid()` 校验，1-based 角色值对应上述 Rs 可选范围。Rs 与主发牌都通过 `BOTC_BluffClearForDeal()` 清理旧三连、发送目标状态和玩家面板，避免沿用上一局记录。
- 不在场身份的随机抽取由 `BOTC_BluffRoll()` 统一负责（恶魔 / 疯子 / 告密者、手动面板与首夜弹窗共用）：先抽 3 个不在场的镇民；不足时用不在场的外来者补齐；补完仍不足时剩余位置留空（`g_bluffPick` 写 0），绝不拿在场角色或本剧本角色池外的角色凑数，也不重复。候选必须同时通过 `BOTC_BluffRoleValid()` 与 `BOTC_RoleAllowedOnBoard()`，并排除黑名单（无神论者 83、酒鬼 14、疯子 38、悟道者 118、戏子（改）169、书生 152、国王 104）与认知偏差身份（自定义剧本 7 除外）。
- 空位口径：`BOTC_BluffPickCount()` / `BOTC_BluffPickReady()` 统一判断「至少 1 个」，`BOTC_BluffRoleNames()` 只拼接有值的身份，`BOTC_BluffSlotWrite()` / `BOTC_BluffGiveTo()` 把 0 当空位显示空白并跳过，发送端（`BOTC_BluffSendAt()`、`BOTC_BluffSendToDemons()`、`BOTC_BluffSendToAllMinions()`、`BOTC_BluffSendToAllLunatics()`、`BOTC_BluffSendToAllHermits()`、`BOTC_SpecBluffSend()`、`BOTC_MBluffSend()`、`BOTC_BluffAskSend()`）一律只要求至少 1 个身份，剩余位置留空，不得把 0 号角色当成真实身份发出。
- 【发放给所有隐士】（用户 2026-12-23）：目标弹窗 `g_bluffTgtDlg` 新增第 4 个按钮 `g_bluffTgtBtn[3]`「所有隐士」，只有 `BOTC_BluffHermitBtnOn()` 为真（剧本同时含疯子 38 与隐士 174，且场上有真身 174 的隐士）时由 `BOTC_BluffTgtOpen()` 显示，其余情况隐藏；点击走 `BOTC_BluffSendToAllHermits()`，按 `BOTC_SeatTrueRole(q) == 174` 收集目标（悟道者 / 提线木偶的假隐士不算），逐个 `BOTC_BluffGiveTo()` 发同一套 3 个不在场身份，文案、去重与「最新一份覆盖旧的」与其它目标完全一致。`BOTC_BluffTgtNeed()` 与 `BOTC_BluffSendBtnText()` 同步把这一项算进去。
- 【多接收对象 · 固定文案】（用户 2026-12-24）：`BOTC_BluffSendBtnText()` 不再把接收对象拼成「发送给所有恶魔、所有爪牙、所有疯子、所有隐士」这种长串（240 宽以内的按钮会截成省略号）。`BOTC_BluffTgtNeed()` 为真（爪牙 / 疯子 / 隐士任一项出现，点它就是打开目标弹窗）时固定写「打开发送不在场角色面板」；只有一个接收对象时仍写该对象的名字（「发送给所有恶魔」/「发送给召唤师」）。按钮 `g_bluffSendAllBtn` 同步加宽到 240、左移到 x=147（右边缘仍 387，不压标题「不在场身份」）。
- 【「所有恶魔」只认真身】（用户 2026-12-24）：`BOTC_BluffSendToDemons()` 的接收集合原来读魔典 `g_mark` 判阵营，把「疯子认知」的隐士（174）以及悟道者 / 提线木偶的假恶魔也算成恶魔，同一批 3 个身份会与【发放给所有隐士】重复发一份。现改为 `BOTC_SeatTrueRole(q)` 真身阵营判定：认知覆盖的假恶魔一律不收，真恶魔与小怪宝带宝者（真身经 134 读回 112）照旧；49「是疯子」/ 70「是哲学家」/ 93 提线木偶的旧跳过口径保留。

## 3. 昼夜、死亡与胜利

- 主链：`BOTC_NightGo()` → `BOTC_DawnResolve()` → `BOTC_DawnReveal()`。
- 白天处决、红叉、token 死亡、复活统一走死亡流程。
- 标记死亡最终经过 `BOTC_DeathBlocker()`。
- 说书人手动红叉使用 `BOTC_MarkDeadPlain()`。
- 夜间死亡默认等天亮统一公开。
- 处决一天一次，处决尸体也占名额。
- 【处决后 5 秒锁定 · 进入夜晚】（用户 2026-12-25）：说书人用【处决】真正发起一次处决后，
  【进入夜晚】锁 5 秒，不论这次处决是否成功、目标最后有没有死亡；计时从点座位那一刻起算。
  锁定期内点【进入夜晚】不进入 `BOTC_NightPending()` 的任何一步，只提示「还需 N 秒」；
  10 拍（0.5 秒一拍）走完由 `BOTC_Tick_Func()` 解锁并提示「已解除：现在可以点【进入夜晚】」。
  只有按钮路径会锁：`BOTC_ClickDo()` 的两条处决座位分支在 `BOTC_ExecToggleAt()` 之前调用
  `BOTC_ExecNightLockArm()`，玩家座位还要求 `g_seatOn[q] && !g_execUsedToday` ——
  被「每日限处决一次」挡下的点击（当天已处决过、本次不生效）不锁。贞洁者 / 炸弹人 / 暴乱 ×
  无神论者 / 测试指令等非按钮处决调用 `BOTC_ExecToggleAt()` 时不上锁。
  夜里→白天（`BOTC_NightGo()`）不受影响；`BOTC_ResetGameVars()`（换局、重开、取消正式开始）
  与 `BOTC_BoardOpen()`（退出到剧本选择 / 切换板子）调用 `BOTC_ExecNightLockReset()` 清零。
- 「死于今日」token 11 只在场上存在送葬者（6）或食人族（74）时，才给白天被处决死亡的玩家自动打；两者都不在场时不打，避免魔典出现无人使用的标记。食人族自身的结算仍走 `BOTC_CannSeat()` 的在场判定。
- 畸形秀演员（60）没有第二次处决入口：`BOTC_ExecMode` 的处决标记就是唯一入口，点座位走 `BOTC_ExecToggleAt()` → `BOTC_ExecApplyKillCore()`，按普通处决显示、不写角色独特播报，照常占用当天处决次数（`g_execUsedToday`）；脚本没有为 60 单独提供处决逻辑或额外入口。
- 利维坦局中处决陌客（15）时由说书人弹窗判定：`BOTC_LevRecluseAsk()` / `BOTC_LevRecluseAnswer()`，点【是】= 按善良阵营计入，点【否】/ X = 不计入；进入夜晚仍未作答按不计入处理。
- 利维坦局中被「失足」token（127）标记的玩家仍自动不计入处决善良角色。
- 食人族处决结算统一以 `BOTC_SeatAlign()` 的真实阵营为准：间谍能力者默认邪恶，只有真实阵营被改为善良后才按善良结算，不再由说书人逐次裁定；陌客能力者同样按真实阵营（默认善良，真实邪恶才为邪恶）。
- 教父局中陌客白天死亡固定按外来者处理，不再弹窗裁定；`BOTC_GfRecluseDayAsk()` 自动写入 token 56，`BOTC_GodfatherCanKill()` 直接认可具有陌客能力的当日死者。间谍能力者一律按真实角色类型（爪牙）处理，无论其真实阵营如何都不按外来者计入；其他死者仍按登记阵营判断，统一入口为 `BOTC_GodfatherOutsider()`。
- 【隐士（174）· 死亡与配板扫描放行】174 是实验性善良外来者：限（147）的初始外来者计数（`BOTC_XaanSetupSync()`）、戏子（改）169 的善良判定（`BOTC_LimaoGoodRole()`）、食人族处决后自动获得死者能力、入殓师 × 小怪宝照看者接管（`BOTC_MorticianExecTransform()`）、死亡行死因 token 来源（`BOTC_MarkDeathRowTokCore()`）都按 `r == 174 || r <= 172` 的显式口径包含 174；173 / 175 以上仍按各自业务排除，`BOTC_LimaoEvilSource()` 因 174 属于善良阵营保持不放行。固定板池与全员追忆仍不含 174。
- 【隐士（174）· 能力来源、死亡后能力与设置调整】（2026-12-18 按钟楼百科《隐士》对齐）`BOTC_HasAbility()` 的隐士分支只认本剧本 `BOTC_BoardHasRole()` 为真的外来者（排除 174 与 143..146），没有数量上限；隐士死亡（`BOTC_SeatDead`）后只有 `g_roleAbilCat` 类别 21「死后能力保留」（陌客 15 / 异端分子 101 / 无神论者 83）与类别 22「死亡触发能力」（瘟疫医生 137、圣徒 16、呆瓜 63、心上人 61 等）继续成立，其余外来者能力失效。死亡瞬间的触发照常走能力层：隐士死亡时 `BOTC_PlagueDoctorDeath()` 仍会按「瘟疫医生 × 红唇女郎」把红唇女郎能力交给一名存活爪牙。设置调整掷到「-1」时，被移除的外来者就是隐士本人：`BOTC_PickBoardRoleKind()`、外来者兜底循环与 `outPoolN` 计数都跳过 174，他本局不在场，因此可进入「不在场身份」随机池作为恶魔伪装；掷到「0」时隐士照常在场。角色列表里有异端分子（101）时，隐士拥有异端分子能力，按「麻脸巫婆 × 异端分子」，`BOTC_HagApply()` / `BOTC_HagApplyReal()` 拒绝麻脸巫婆创造隐士（174 / 175 认知包）。
- token 127 失足（半兽人）随半兽人死亡或离场清除；129 醉酒（解谜大师）、136 醉酒（店小二）只在来源离场（被换掉身份 / 交换角色）时清除，来源本人死亡时不删，醉酒持续到本局结束；126 醉酒（村夫）在该村夫离场（死亡 / 换身份）时清除，场上仍有 ≥2 名存活村夫时改放到另一名村夫；128 死亡（半兽人）仍随来源离场清除。
- 哥布林只有公开声称后、当天死亡类型为处决时才触发胜利。
- 【哲学家 × 异端分子（101）· 死亡后能力保留】（用户 2026-12-22）：异端分子是「即使你已死亡」的被动，哲学家复制它之后死亡不能把这份能力一起收回。`BOTC_SourceGoneCleanup()` 在清 token 70 / `g_philoRoleBy` 之前调用 `BOTC_PhiloKeepsHereticOnDeath()`：只有死亡瞬间 `BOTC_AbilityWorks(q, 101)` 为真（未中毒 / 未醉酒 / 无 224）才写 `g_hereticKeptFromBorrow[座位]` 快照，`BOTC_HereticCount()` 把快照继续计入「生效的异端分子份数」，胜负反转照旧走 `BOTC_ShowWin()` 的唯一出口；原始异端分子在同一段清理里恢复清醒（撤掉 90），两份按次数互相抵消。复制其它角色不进这份快照，死亡清理语义不变；快照在复活（`BOTC_ClearDeath`）、换身份 / 离场（`BOTC_SourceGoneCleanup` 的 `!dying` 分支）与 `BOTC_ResetGameVars()` 清掉，换座由 `BOTC_SeatSwap()` / `BOTC_TellerHandover()` 对调。
- 公主（179）是纯被动：`BOTC_NomPick()` 提名时由 `BOTC_PrincessNomHook()` 记下公主本人首个白天（`g_seatFirstDay[]`）提名的人（`g_princessNom[]`），`BOTC_ExecToggleAt()` 在处决结算最初调用 `BOTC_PrincessExecCheck()`，只认这条记录 —— 条件永远是「提名者是公主」，处决死因不限，被处决者被免死挡下或已是尸体也算。白天不判中毒 / 醉酒：条件成立就 `BOTC_PrincessMarkDemons()` 在每个恶魔座位打 token 228「没有死亡」，是否生效由 `BOTC_PrincessNoKillNow()` 在当晚按公主当时的 `BOTC_AbilityWorks()` 判定（白天醉酒、夜里清醒 → 生效；白天清醒、夜里醉酒 → 不生效并撤 228）。`BOTC_DemonStrike()` 最前面与 `BOTC_DeathBlocker()` 的 `byDemon == 1` 分支负责当晚不造成死亡（放在麻脸巫婆候选与穿透判断之前），刺客等非恶魔夜间击杀不受影响。228 在天亮播报队列末尾 `BOTC_PrincessDawnClear()` 移除；公主死亡 / 离场走 `BOTC_PrincessGone()`，复活走 `BOTC_RestoreOneShot()` 恢复一次性能力并重算首个白天。公主本人不会收到任何触发提示；食人族吃到 179 由 `BOTC_PrincessCannTrig()` 记当晚免死。token 228 与通用 224「失去能力」完全独立。
- 牙噶巴卜（133）只有在白天公开说出秘密短语才在夜间结算死亡：`BOTC_YaggaListen()` 统计次数，
  `BOTC_YaggaNightReport()` 在他的夜序位次消费并决定是否打开死亡选人窗。当天一次都没说出时，
  `BOTC_WakeListHint()` 按僵怖 / 教父 / 驱魔人同一通道，在说书人私聊的夜序提示里写明
  「今日未公开说出关键词 → 本夜不唤醒、不结算死亡」；首夜发短语那一步（`g_nightNum <= g_seatFirstNight[q]`）
  不提示跳过。提示只读次数、不提前清零 `g_yaggaSay`。
- 痢蛭（100）的免死一律由 `BOTC_LleechImmune()` 现算：宿主（token `120`）活着，且他自己清醒 / 健康、没有「失去能力」18 时才免死。痢蛭中毒或醉酒时宿主恢复健康、他自己也能被正常杀死；`122`「不会死亡（痢蛭）」只是魔典提示，由 `BOTC_LleechSync()` 跟随 `BOTC_SeatStateSync()` 以及各醉酒 / 中毒变化点同步，爆炸等「按标记判免死」的路径也必须调用 `BOTC_LleechImmune()`，不得直接读 `122`。宿主死亡时 `BOTC_LleechHostCheck()` 立即结算；痢蛭当时中毒 / 醉酒则放过，`120` 继续留在死者身上作为「宿主已死」的记录，`BOTC_LleechRecoverCheck()` 在 0.5 秒 tick 里等他恢复清醒 / 健康后立即判死。宿主离场（主动退出 / 掉线 / 被踢出）由 `BOTC_MarkDeadLeave()` 在清掉 `g_leftMark` 后同样按宿主死亡结算。宿主自己中毒 / 醉酒不改变痢蛭任何状态。痢蛭把自己选为宿主时不直接生效：`BOTC_LleechSelfAskOpen()` 弹给说书人二次确认（`BOTC_LleechSelfAskAnswer()`），确认走 `BOTC_LleechSetHost()`，拒绝不写 `120` / `122` / `g_lleechHost` 也不消耗这一夜的选择，由 `BOTC_SkillOpen()` 重新打开面板让他再选；待确认状态只有 `g_lleechAskP`，疯子自认痢蛭首夜把自己选为宿主走同一套确认框（`BOTC_LeechHostPickNow()` 按「魔典上写的那只恶魔」判定，确认后重入原疯子分支：只打「被选择（疯子）」并告知真恶魔，不写 `120` / `122`），第二局 / 切阶段 / 换座 / 换说书人（`BOTC_LleechSelfAskClose()`）都会清掉。
- 疯子（38）的夜间选择只按「疯子选择了谁」发给真恶魔（`BOTC_LunPickQueue()` / `BOTC_LunPickSend()` 单一格式），不区分他自认哪只恶魔：自认痢蛭时首夜选宿主，与自认普卡时首夜选人在真恶魔侧完全一致，不得附加角色名或「宿主」字样；`BOTC_SkillConfirmCore()` 的疯子分支必须排在角色分支之前，自认痢蛭也不能落到痢蛭的寄主逻辑里。
- 【洗脑师（66）/ 狐媚娘（153）× 疯子目标】（用户 2026-12-21）：这两个角色在夜间选人时，若目标**真身**是疯子（`BOTC_SeatTrueRole(t) == 38`，酒鬼 / 提线木偶 / 悟道者的伪装都读回真身，每次现算不缓存），不直接结算，先由 `BOTC_LunaticAskOpen()` → `BOTC_JudgeAsk(35)` 弹给说书人二次确认（面板只发给 `g_teller`）：确认 → `BOTC_LunaticAskAnswerCore()` 置一次性 `g_lunAskPass` 并恢复 `g_skillT1` / `g_skillRoleSel`，重入 `BOTC_SkillConfirmCore()` 按原逻辑照常结算（含中毒 / 酒鬼失效分支、洗脑师 × 恶魔目标那条既有判定）；取消 → 本次不生效、不消耗能力，清掉目标后由 `BOTC_SkillOpen()` 重新打开选择面板。拦截点：洗脑师在 `BOTC_ComboResolve()` 的 `r == 66` 分支（`BOTC_SkillWorks()` 之后、`BOTC_CerenApply()` 之前），狐媚娘在 `BOTC_SkillConfirmCore()` 的 `r == 153` 分支（`BOTC_TellSkillChoice()` / `BOTC_VixenChoose()` 之前）。等其他角色、普通目标、以及「表面是疯子但真身不是 38」一律不弹。等待确认期间玩家重复点确认由 `g_lunAskOn` / `g_lunAskSeat` 直接忽略；`BOTC_LunaticAskAnswerCore()` 先清 `g_lunAskOn` 再分支，重复派发只返回 0，不会二次结算或重复扣次数。换座（发起人或目标）、换说书人、切阶段、第二局统一走 `BOTC_LunaticAskClose()`，不残留 `g_lunAsk*`。
- 天亮改动必须同时检查僵怖、报丧女妖、月之子、维齐尔、炸弹人的结算顺序。
- 【呆瓜（63）/ 月之子（36）· 死亡选择】（用户 2026-12-18）：死亡公开（处决、红叉、天亮公布、暴乱致死等）时 `BOTC_DeathChoiceStart()` 一律自动弹技能面板，中毒 / 醉酒也照常弹出。普通死亡窗口 60 秒（120 拍），暴乱链生效当天的被提名致死 3 秒（6 拍）；`BOTC_DeathChoiceTick()` 每 0.5 秒递减，超时 `BOTC_DeathChoiceTimeout()` 收起玩家面板并转说书人点座位代选（`BOTC_DeathChoiceStConfirm()`）。中毒 / 醉酒只让本次选择结果无效（`BOTC_KlutzPick` / `BOTC_MoonChildDeclare` 私聊说书人标明「本次公开选择无效」），不得因此不弹窗或静默跳过；换座、复活、跨天、入夜、新局都清掉 `g_dc*` 状态。
- 【月之子（36）· 选人不当场死亡】（用户 2026-12-29）：白天在死亡选择面板 / 【声称】里确认目标时 `BOTC_MoonChildDeclare()` 只写记账（`g_moonPick` / `g_moonPickNight` / `BOTC_RegIsGood` 当刻阵营）并私聊提示「不会当场死亡、下一个夜晚结算」，**不得**直接 `BOTC_MarkDeath*`。选人当天按 `g_moonPickNight = g_nightNum + 1` 登记结算夜；`BOTC_MoonChildResolve()` 在 `BOTC_NightGo()` 的「夜里 → 白天」分支、天亮公布死亡之前结算，`g_moonPickNight[q] > g_nightNum` 时整段跳过并保留待结算记录（必须跨过一个夜晚）。结算仍走 `BOTC_DeathBlocker()`（保护 / 免死 / 弄臣 `BOTC_FoolSave()`）→ `BOTC_MarkDeathQuietSrc(v, 1, 0, 36)`；命中认知偏差走 `BOTC_JudgeAsk(12)`。面板点【取消】经 `BOTC_SkillCancel()` → `BOTC_DeathChoiceCancel()` 清掉 `g_moonBy` / `g_moonPick` / `g_moonPickNight` 与选择状态，这一次不选、下一夜也不击杀；`g_moonPickNight` 与 `g_moonPick` 一样按格随人走（换座对调），复活 / 重置 / 新局清零。回归见 `tools/tests/test_moonchild_night_death.py`。
- 【认知偏差 · 死亡触发选择】（用户 2026-12-24）：悟道者（118）/ 提线木偶（93）的认知身份如果是「死亡后要公开选一名玩家」的外来者（36 月之子 / 63 呆瓜），死亡公开时也走与真身完全同一条流程 —— `BOTC_CogDeathCheck()` 挂在 `BOTC_MoonChildCheck()` / `BOTC_KlutzCheck()` 的同一批死亡触发点上（`BOTC_PublishDeathNow()`、`BOTC_MarkDeadPlainCore()`、`BOTC_MarkDeath()`、炸弹人爆炸、活尸公开死亡、天亮公布），共用同一 60 秒 / 暴乱 3 秒窗口与超时转说书人代选；但一律不结算真身能力（不判胜负、不击杀、不打标记），选择只经 `BOTC_CogDeathPick()` 私聊留痕。认知身份现读 `BOTC_BelievedRole()`，不另存副本，因此开局发放与中途变更 / 同步都自动生效；真身仍由 `BOTC_HasAbility()` 把关（`BOTC_DeathChoiceStart(q, role, srcRole, false)`），认知偏差角色的 HasAbility 恒为假，真身与认知两条路不会同时弹窗。说书人侧提示统一带「认知偏差·」前缀（`BOTC_DeathChoiceTag()`），玩家侧文案与真身一致，不得暴露真身。
- 判定存活目标时必须统一排除红叉、死亡 token 和僵怖假死。
- 【暴乱（181）· 中毒 / 醉酒顺延】（2026-12-18）：`BOTC_RiotDayBegin()` 在 `g_dayNum >= 3` 且 `BOTC_RiotInPlay()` 之后先调 `BOTC_RiotWorksSeat()` —— 只有活着的真身 181 /【赋予能力】181 且 `BOTC_AbilityWorks(q, 181)` 成立（未中毒 / 未醉酒 / 无 224）才算有效。无效时本日不变身、不置 `g_riotDay`、不开链，提名 / 投票 / 处决按普通白天进行（顺延当天仍可被提名、被处决），只给说书人写一次「第 N 天顺延」私聊（`g_riotDeferDay` 防同日重复）；之后每个白天的提名环节开头重新判定，第一个有效的白天整条暴乱日才生效；`BOTC_RiotDuskCheck()` 因 `g_riotDay` 为假不在顺延日结算，暴乱在顺延期间死亡则 `BOTC_RiotInPlay()` 变假、不再触发。
- 【暴乱（181）· 提名链】（2026-12-18 规则核对）：每天【进入提名环节】时 `BOTC_NomOpen()` 开头调用 `BOTC_RiotDayBegin()`（官方口径「Minions may change into Riot as the nomination phase begins on the 3rd day」，不再提前到第三夜结束 / 第三天黎明）：`g_dayNum >= 3` 且 `BOTC_RiotInPlay()`（真身 181 或【赋予能力】给了 181）且 `BOTC_RiotWorksSeat() > 0`（暴乱当天未中毒 / 醉酒 / 失去能力，见上一条顺延）时置 `g_riotDay`，把所有存活、未退出、真身阵营为爪牙的座位改成 181；已死爪牙、已退出玩家、143..146 占位身份不变身；重复进入提名环节只变一次。链生效当天 `BOTC_NomPick()` 直接转 `BOTC_RiotNom()`：先按 `BOTC_DeathBlocker(q, 2, 0, false)` 判弄臣 / 茶艺师免死（弄臣走 `BOTC_FoolSave()` 消耗这一次，被挡住的人「没有死亡但仍然必须再次提名」），其余 `BOTC_DeathToggle(q, 2, 0, 181)` 立即死亡（白天非处决）；随后由 0.5 秒 tick 的 `BOTC_RiotTick()` 倒数 3 秒，死者在窗口内再次提名；超时 `BOTC_RiotTimeout()` 置 `g_riotStPick`，说书人点座位走 `BOTC_RiotStPick()` 代提名。第一次提名允许自提名，被提名过的人不能再借自提名绕过「每天只能被提名一次」。所有暴乱死亡 → 善良胜；没有可提名对象或仍有暴乱存活 → 邪恶胜；链生效当天点【进入夜晚】时 `BOTC_RiotDuskCheck()` 先判邪恶并 return，不进入下一天；链已开始时 `BOTC_NomCloseEx()` 拒绝提前收环节。181 不进板池 / 随机配板 / 夜序 / token；2026-12-22 起身份标记、token 面板与【赋予能力】的默认列表都只列当前剧本角色；2026-12-26 新增的【赋予能力 · 全部角色】分类面板（mode 65）覆盖全部内置角色，剧本外的 181 可从那里附加能力验收，身份标记仍要先在自定义剧本（板号 7）里勾选它。
- 【暴乱（181）· 相克与呆瓜】（2026-12-18）：暴乱提名链中目标**真的死亡**后才跑 `BOTC_RiotNominationJinx(p, q, heshang)`，且只当提名者拥有 181：和尚 161（死亡前用 `BOTC_RiotHeshangBefore()` 记下与 q 相邻的存活和尚）、士兵 11、僧侣 7（`g_monkNight == g_dayNum`）、旅店老板 26（`g_innNight` / `g_innA` / `g_innB`）、驱魔人 25（`g_exoJinxNight` / `g_exoJinxSeat`）命中 → 善良胜；弄臣 / 茶艺师等免死挡下的不算处决。`BOTC_RiotGrandchildJinx()` 在孙子 token 30 死于处决且 `BOTC_RiotInPlay()` 时判邪恶胜（暴乱链与 `BOTC_ExecApplyKillCore()` 普通处决都接入）。镇长 12 在暴乱日任意时刻可通过【声称】面板槽位 50「停止暴乱提名链」→ `BOTC_PickChoose()` 的 `idx == 181` → `BOTC_RiotMayorStopByPlayer()` → `BOTC_RiotMayorStop()`：存活暴乱 = 1 判善良胜、否则邪恶胜；旧的 `BOTC_RiotPrompt()` → `BOTC_RiotMayorAsk()`（`BOTC_JudgeAsk(33)`）保留为镇长被提名时的便捷入口。无神论者 83 局提名说书人走 `BOTC_RiotAtheistAsk()` 的**真实票型**（`g_riotVoteOn`、`g_vote`、`g_tVote`、`BOTC_PhaseSet(5)`，10 秒）；`BOTC_VoteDone` 顶部转 `BOTC_RiotAtheistVoteDone()`，严格过半 → `BOTC_ExecToggleAt(1, -1)` 走处决说书人的统一胜负出口，未过半 → `g_riotStPick` / `g_riotWait = 1` 由说书人重新发起提名。国王 104 在 `BOTC_KingConditionOK()` 里追加 `BOTC_RiotInPlay()`。呆瓜 63 / 月之子 36 被暴乱致死后走统一的死亡选择：`BOTC_KlutzCheck()` / `BOTC_MoonChildCheck()` 收到 `srcRole == 181` → `BOTC_DeathChoiceStart()` 只开 3 秒（6 拍）窗口（中毒 / 醉酒照常弹，只判结果无效）；`BOTC_RiotNom()` 见到 `g_dcOn[q] || g_dcSt[q]` 时只记 `g_dcRiotSeat` 并 return，不立刻开提名倒数，选择结束（本人确认 / 超时说书人代选）后由 `BOTC_DeathChoiceEnd()` → `BOTC_RiotResumeAfterChoice()` 重新 `BOTC_RiotPrompt()`。
- 【暴乱（181）· 相克夜间选人限定】（2026-12-18）：`BOTC_RiotJinxTargetOn()` 只认农夫 80 / 守鸦人 8 / 贤者 59 / 报丧女妖 131 中活着、有能力、未因相克失去能力的一位；`BOTC_RiotJinxNightOn()` 还要求有活着的真身 181。两者同时成立时 `BOTC_RiotSpecialSync()` 把 `g_roleTargets[181]` / `g_roleAct[181]` 临时置 1 / 2，`BOTC_NoOtherOf(181)` 返回 14（与利维坦同位，早于上述角色的死亡触发）；否则归零，181 仍完全不进夜序。狸猫 170 不在位次 14：`BOTC_RiotTanukiNightOn()`（第二夜起 + 活着的真身 181 + 活着的狸猫）成立时，`BOTC_AutoWakeNext()` 用 `BOTC_NightOrder(170) * 10 + 7` 在狸猫（20）之后插入独立步骤，置 `g_riotTanukiActing`；`BOTC_SkillConfirmCore` 的 `r == 181` 分支据此只做「选太子」：选中 `g_limaoTarget` 时 `BOTC_LimaoSwap(i, t)` 交换且不死亡，否则无事发生。选人面板只接受存活善良、且不与 `g_riotTargetNight` 里之前任何一夜重复的玩家（同夜两步互不排除）；守鸦人置 `g_riotJinxWake` 并在当晚醒来、确认后 `g_riotJinxLost` 失去能力；贤者 / 农夫直接 `g_riotJinxLost` + `BOTC_SageOpen(q, false)` / `BOTC_FarmerOpen(q, true)`；报丧女妖 `BOTC_MarkDeathQuiet(q, 1, 1)` 死亡。中毒 / 醉酒只记录选择、不触发能力。【赋予能力】得到的 181 不满足「真身 181」，不会自动进夜序。
- 【暴乱（181）· 判胜守卫】：`BOTC_CheckWin`（死亡恶魔记录 + 存活恶魔计数）、`BOTC_GoodWinNow`、`BOTC_IsDemonSeat`、`BOTC_DemonGoneCheck` 的 `<=172` / `<=174` 守卫已放宽到 `181`；`BOTC_AbilitySeat` 与 `BOTC_SeatRoleStr` 的 `>174` 改为 `>181`（说书人面板不再把暴乱显示成「未定」）。`BOTC_DemonGoneCheck` 在 `g_riotDay` 为真时直接返回 false，避免红唇女郎接位 / 传位接管暴乱。
- 【暴乱（181）· 夜序面板】（2026-12-18）：`181` 仍不写进 `g_noAllFirst` / `g_noAllOther`。夜序视图改由 `BOTC_RiotPanelRowAt(col, pos)` 判定是否补行：只有 `col == 1`（右栏「第二夜起」）、`g_nightNum >= 2`，且当晚确实有动作时才显示——四人相克成立（`BOTC_RiotJinxNightOn()`）在位次 `BOTC_NoOtherOf(181)`（14）补一行，狸猫「选太子」成立（`BOTC_RiotTanukiNightOn()`）在位次 `BOTC_NoOtherOf(170)`（与狸猫同位次、排在其后）补一行。首夜列、当晚没有暴乱夜间动作的夜晚都不显示；判定与 `BOTC_AutoWakeNext()` 的插入条件共用同一组布尔函数，面板与实际结算不会脱节。
- 【无神论者（83）· 强制不中毒 / 不醉酒】（2026-12-20）：无神论者一旦中毒 / 醉酒，能力失效 + 场上没有存活恶魔 → `BOTC_CheckWin()` 的「无存活恶魔 → 善良胜」立刻成立，说书人再无补救手段，所以在所有入口直接取消。判定函数 `BOTC_AtheistImpairImmune()` 只认「`g_seatOn` + 真身 83 + `BOTC_SeatDead` 为假 + `BOTC_DemonAliveOn()` 为假」（死亡后不再保护，与「在场」语义一致；**场上只要存在存活恶魔就不免疫、照常中毒 / 醉酒，行为与加这条守卫之前完全一致**），并用 `g_athImmuneEval` 切断活尸分支绕回能力判定的递归。`BOTC_DemonAliveOn()` 与 `BOTC_CheckWin()` 的「无存活恶魔」同口径：只看 `BOTC_SettledDead()`（红叉 + 真的死了）的座位、真身阵营 3（含 181 暴乱、自定义 301..500、DLC 501..1000），小怪宝局按照看者 `g_lmSeat` 判（未指定照看者时按「没有恶魔」），所以恶魔中途死亡 / 出现时判定会自动跟着变，不做缓存。效果取消统一收在 `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsDrunk` / `BOTC_SeatIsPoisonedOther` / `BOTC_SeatIsPoisoned` 四个判定的开头，因此 `BOTC_SeatImpaired()` 与 `BOTC_AtheistOn()` 不受影响。token 清单由 `BOTC_TokIsImpairTok()` 统一维护（中毒 7 / 63 / 80 / 81 / 85 / 96 / 120 / 138 / 169 / 178 / 198，醉酒 24 / 53 / 54 / 55 / 59 / 60 / 61 / 62 / 82 / 90 / 126 / 129 / 136 / 142 / 144 / 164 / 196 / 217；50「全员醉酒（吟游诗人）」是吟游诗人自己的状态记账、125 / 177 / 224 属失去能力，都不拦）。手动放置由 `BOTC_TokToggleAt()` 在写入之前调 `BOTC_AtheistBlockTokAdd()` 拦下（只拦打上、不拦撤掉，只认说书人真值行）；自动来源（侍臣 / 旅店老板 / 吟游诗人 / 解谜大师 / 水手 / 心上人 / 诺-达鲺 / 店小二等直接写 `g_tokOn` 的路径）不清标记 —— 那是各自角色的记账，清了会和黄昏 / 天亮流程打架 —— 由 0.5 秒 tick 的 `BOTC_AtheistImpairSync()` → `BOTC_AtheistImpairNeedNotice()` 按「同一夜同一座位只提示一次」告知说书人。中途变成无神论者（麻脸巫婆改造 / 说书人改身份 / 理发师交换，统一走 `BOTC_SetSeatRole()`）在 `BOTC_SeatStateSync()` 之后调 `BOTC_AtheistImpairPurge()` 清掉身上已有的毒醉标记。唯一提示出口是 `BOTC_AtheistImpairNotice(seat, kind, t)`（kind 1 自动来源 / 2 手动放 token / 3 变身份清标记），私聊频道关闭的页面只弹说书人提示条、不走 `BOTC_PmStore()`，避免把「有无神论者」播成公聊。手动拦截、读侧取消、自动提示三条路都以 `BOTC_AtheistImpairImmune()` 为准，所以「有存活恶魔」时三者一起失效。
- 【无神论者（83）· 胜负判定】（用户 2026-12-20 定稿）：说书人不是邪恶阵营的队友，也不并入善良方，不参与阵营结算。判定只有一条线 —— 处决说书人那一刻，**真无神论者的能力是否有**效：`BOTC_AtheistTrueSeat()` 只认 `BOTC_AbilityWorks(q, 83)`（真身 / 哲学家 / 食人族 / 赋予能力 / 麻脸巫婆中途创造都算；中毒 / 醉酒 / token 224 / 酒鬼与提线木偶的伪装 / 只是剧本挂名都不算；**已死亡仍然算在场**，与角色卡「即使你已死亡」一致），`BOTC_TellerExecWinSide()` 返回 0（善良胜）或 1（邪恶胜），由 `BOTC_ExecToggleAt(1, -1)` 交给唯一的胜负出口 `BOTC_ShowWin()`。原来「无神论者 + 只剩两人 → 说书人胜（side 2）」整条作废，改由 `BOTC_LastTwoWinSide()` 判：有邪恶照常判邪恶胜（路径 a），纯无神论者局（`BOTC_EvilTotalAll() == 0`）这条不结束游戏，只私聊说书人，继续到有人处决说书人（路径 b / c）。处决说书人只结算胜负，不动任何玩家的存活与阵营。说书人可被提名的条件不变（剧本含 83 或自定义剧本）。政客（97）沿用现有 `BOTC_PoliticianAsk()`：落败一方能力有效的政客可由说书人转阵营并获胜。另：判负出口统一经 `BOTC_WinSideForDisplay()` 归一 —— 结算时 `BOTC_EvilTotalAll() == 0`（场上没有任何邪恶阵营玩家）而结果是善良落败时，改走 side 2「说书人胜利」的展示与统计口径（说书人单独获胜、所有玩家按落败计、不弹政客），结算面板标题显示「说书人胜利」，不再按邪恶胜利展示；有邪恶玩家时 side 1 不变。自动用例见 `tools/tests/test_atheist_win.py`（43 条）。
- 【召唤师（150）· 召唤判定与生死无常】（2026-12-23，2026-12-25 修正选角口径）：`BOTC_SummonerSummon()` 在「能力是否生效」之后**不再检查该恶魔是否已在场** —— 召唤师的能力描述里没有「不能选择在场恶魔」，任何恶魔角色都可选，允许与场上已有恶魔重复（同名恶魔共存），选定即写身份并消耗召唤；重复出现时按存活恶魔数（≥ 2）进入下面的「生死无常」。召唤成功后由 `BOTC_SummonerDeathJudge()` 判「场上存活恶魔（真身阵营 3、非 `BOTC_SeatDead()`）≥ 2」，满足就复用麻脸巫婆的「生死无常」两轮面板（`BOTC_HagPhase1Open()` 阻止恶魔死亡 → `BOTC_HagPhase2Open()` 说书人制造死亡），**不要求麻脸巫婆在场**，只看存活恶魔数。幂等口径与麻脸巫婆共用 `g_hagNoDemonKill` / `g_hagPhase` / `g_hagJudgeNight`：同一夜只判定一次、只弹一轮，`BOTC_HagPhase1Open()` 一开始就把 `g_hagJudgeNight` 记成当前夜次，之后同一夜再有人造出恶魔（召唤师或麻脸巫婆）只记一条私聊、不再重复弹窗；`BOTC_NightSkillReset()` 跨夜清零。
- 【麻脸巫婆（67）· 生死无常拆成两个时机】（用户 2026-12-25）：说书人决定死亡的那次弹窗（原第②步「生死无常 · 造成死亡」）改为**插入夜序** —— `BOTC_HagDemonCheck()` 造出恶魔时记下她的座位 `g_hagEarlySeat`，`BOTC_AutoWakeNext()` 在她这次唤醒结束（点【唤醒下一个】收回她之后）、唤醒下一位之前先插一步 `BOTC_HagDeathStepOpen()`，选完（或点【一个也不选】）由 `BOTC_HagDeathStepResolve()` 只落地额外死亡（token 93），再继续唤醒下一位；面板还开着、没选完就点【唤醒下一个】不拦阻，而是按 `BOTC_HagDeathStepSkip()` 视为跳过这一步——关弹窗、已选的目标也不落地、`g_hagEarlyNight` 仍是当晚（同夜不再重复插入），然后照常唤醒下一位。插入键用她自己的唤醒键 `BOTC_WakeKeyOfSeat(g_hagEarlySeat)`（`ord × 100 + 50`，取不到时回落 `BOTC_NightOrder(67) × 100`）：已排队的 `g_insertWake` 插入唤醒（此时 `bestOrd` 被清 0）、说书人手动唤醒与位次更早的步骤都排在它之前，位次在她之后的角色（含刚造出来的恶魔）都等这一步选完。**「阻止恶魔死亡」（第①步）时机完全不变**，仍在所有恶魔行动结束之后（`bestOrd >= 7000 || best < 2`）弹出；插入夜序已做过的夜晚由 `g_hagEarlyNight == g_nightNum` 判定，`BOTC_HagPhase1Open()` 候选为 0、圆桌提交与【全部阻止】都不再重复弹第②步，直接 `BOTC_HagResolve()` 结算恶魔刀。召唤师那一路不改（`g_hagEarlyNight` 只在麻脸巫婆造恶魔时记账），仍是第①步 → 第②步连弹；`BOTC_NightSkillReset()` 与 `BOTC_ResetGameVars()` 清 `g_hagEarlyNight` / `g_hagEarlySeat` / `g_hagEarlyOpen`。自动用例见 `tools/tests/test_pit_hag_death_step.py`（21 条）。
- 【首夜不在场身份 · 召唤师接收】（2026-12-23）：召唤师开局占掉恶魔位、场上没有恶魔时，右下角「不在场身份」面板的原【发送给所有恶魔】改为发给场上的召唤师（`BOTC_BluffSummonerMode()` 判定，`BOTC_BluffSendToDemons()` 按 `BOTC_HasAbility(q, 150)` 定位收件人）。按钮文案统一由 `BOTC_BluffSendBtnText()` 按实际接收对象拼接：默认仍是「发送给所有恶魔」，召唤师局是「发送给召唤师」，同时有告密者 / 疯子时追加「、所有爪牙」「、所有疯子」；目标选择弹窗的第一项同步改成「召唤师」。面板出现条件、3 个不在场善良身份的校验与回执逻辑与原来完全一致，首夜汇总提醒也改成「给召唤师玩家发放 3 个不在场善良身份」。
- 【召唤师（150）· 随机配板 5% 与无恶魔开局】（用户 2026-12-24 修正口径）：含召唤师的剧本不再必出 —— `BOTC_PickBoardRoleKind()`（主抽取 + 两个兜底循环）与 `BOTC_PickBoardLastResort()` 对 150 一律按 `RandomInt(1, 100) > 5` 跳过，只有 5% 进入抽取，与无神论者局的莽夫 / 政客等低概率角色同一口径。召唤师只从爪牙池（阵营 2）抽，不会被抽成恶魔。配板阶段仍按 1 恶魔 + `g_mcTab` 名爪牙生成；抽到召唤师后 `BOTC_SummonerInitialSetup()` 仍把初始恶魔替换成一名不在场镇民，所以召唤师局开局无恶魔、由镇民补位，爪牙数量不变。`BOTC_StartCompCheck()` 第 ⑪ 条继续拦截「有恶魔 + 有召唤师」。
- 【无神论者（83）× 赏金猎人（90）· 随机配板互斥】（用户 2026-12-23）：剧本同时含这两名角色时，`BOTC_Deal()` 开头掷到无神论者（`g_athDeal`）后 `BOTC_PickBoardRoleKind()`（主抽取 + 两个兜底循环）与 `BOTC_PickBoardLastResort()` 一律跳过 90，随机配板不会再发出赏金猎人；其余会改变阵营的 37 / 97 / 106 / 148 仍是 5% 概率。**只在随机配板这条自动路径生效，不写任何冲突提示**：没有剧本级「同时包含两者就拦截」的硬限制，`BOTC_StartCompCheck()`、`BOTC_RsRandom()`、`BOTC_RsApply()` 都不新增拦截，说书人手动配板 / 改身份 / 挂邪恶 token 后开始游戏照旧按各自原有规则判定。自动用例见 `tools/tests/test_atheist_bounty_exclusive.py`。
- 胜利检查统一走 `BOTC_CheckWin()`。自定义恶魔（`301..500`）与原创 DLC 恶魔（`501..1000`）跟内置恶魔一样参与无恶魔 / 小怪宝检测、死亡后的恶魔离场检查和胜负计数，不得因内置角色表边界被当成无恶魔。`g_demonKind` 记录的是死亡恶魔的真实角色 ID：`BOTC_MarkDeadPlainCore()`、`BOTC_MarkDeathRowTokCore()`、`BOTC_DemonGoneCheck()` 三处记录点用同一条 `BOTC_RoleIdValid() && BOTC_RoleTeam() == 3` 守卫，`0..1000` 内的合法恶魔都记（用户 2026-12-16）；`BOTC_PromoteTo()` 在记录值合法时原样继承该恶魔（自定义 / DLC 同样放行），读不到合法恶魔记录时不再回退默认小恶魔（`21`），而是由 `BOTC_PromoteDemonAsk()` 弹出模式 66 的说书人专用面板、只列当前剧本（`BOTC_RoleInScript()`）的合法恶魔，选中后写回 `g_demonKind` 再由 `BOTC_PromoteTo()` 继续传位；点【取消】或当前剧本没有合法恶魔时只提示并保持待处理（`g_promDemonAsk` / `g_promDemonSeat`），不会静默变成小恶魔；红唇女郎接位的「是恶魔」token 13 / 炼金借用清理同样推迟到选择完成后由 `BOTC_ScarletPromoteTail()` 补做，取消时不提前打标（用户 2026-12-28）。
- 小怪宝恶人频道（`BOTC_LmCollect()`）只收真实身份为爪牙（阵营 2）的玩家：恶魔、镇民、外来者一律不进，提线木偶（93）排除；小怪宝照看者按魔典原本角色判定（爪牙照看者保留，镇民 / 外来者照看者不进），不看 `g_startEvil` 与「善良(14) / 邪恶(15)」token；1 分钟提醒 `BOTC_PartyRemindSend()` 只发给当前频道成员。
- 【小怪宝局判定】（用户 2026-12-17）：只有剧本角色池含小怪宝（112）且在场爪牙角色 = 当前人数表基础爪牙 +1（5–9 人 2 名、10–12 人 3 名）时才判定为小怪宝局并放行 0 恶魔开局（`BOTC_LmMinionNeed()` 取基础爪牙 +1，`BOTC_LmMinionSlots()` 数阵营 2 座位 + 小怪宝占位格，`BOTC_LmSetupOk()` 统一判定）；剧本没有小怪宝或爪牙数量不符时不再按小怪宝结算，`BOTC_LmDetectNoDemon()` 只给说书人一条可读提示，`BOTC_StartCompCheck()` 以「场上没有恶魔」原因进入点【确认下发身份】后的配板提醒（2026-12-27 起只提醒、不拦截正式开始；自定义剧本板 7 也只保留这一条）。随机配板抽到小怪宝时 `g_lmOn` 按「基础爪牙 + 恶魔那一格 = 基础爪牙 +1」预先标记，与开局判定同一口径；召唤师（150）与无神论者（83）局的 0 恶魔不受影响。召唤师在场时 `BOTC_LmSetupOk()` 由 `BOTC_RoleInPlay(150)` 直接判假，即使爪牙数量刚好 +1 也不会被误判成小怪宝局（2026-12-23）。
- 胜负结算时 `BOTC_ShowWinNow()` 自动调用 `BOTC_ReplayReveal()`，把说书人真魔典（身份 + 全部 token）公开给全场；【复盘（公开魔典）】与【取消正式开始】在结算阶段隐藏，说书人只能点【重新开始】进入下一轮。
- 新局清空全部观察者的 token、死人票、提名票、处决名额和复活动画。
- 【开局前阵营 token · 首夜提醒】游戏正式开始前允许说书人对在场玩家打「善良(14) / 邪恶(15)」
  （token 面板与身份面板的善良 / 邪恶勾选写的是同一对 token）。判定基准是角色的固有阵营
  `BOTC_RoleAlign(BOTC_SeatTrueRole(格))`：镇民 / 外来者善良、爪牙 / 恶魔邪恶，传奇 / 奇遇按
  `g_roleAlign` 现有定义，未接入角色的空槽是 `-1`（不适用，不提醒）。
  只有真身阵营真的翻转（爪牙 / 恶魔标善良、镇民 / 外来者标邪恶）才在首夜私聊一次，
  发的是和说书人手动打 / 撤阵营 token 完全相同的通用「阵营转变」提示（`BOTC_AlignTellSeat()`，
  文案「【阵营转变】你的阵营转变为邪恶 / 善良。」，同一处维护、同一条私聊通道）；
  本来就一致的不发。正式开始前一条玩家私聊都不发，
  记账走 `g_alignFlipPend[物理玩家]`（`BOTC_AlignFlipPendMark()`），
  提醒由 `BOTC_GameStartGo()` → `BOTC_FirstNightMarkerSetup()` → `BOTC_AlignTokenFirstNightNotice()`
  在首夜发出，发完立即清零，只发一次。文案不写原角色，玩家无法反推自己原本的身份。
  撤掉 token / 改回一致阵营会把记账清回；`BOTC_ResetGameVars()` 与 `BOTC_GrimClearAllRows()`
  （第二局、取消正式开始、换板子）都会清零，不残留到下一局。
  阵营 token 本来就参与 `BOTC_SeatAlign()` / `BOTC_WinAlignOf()` / `BOTC_EvilTotalAll()` 等真实判定，
  不是纯展示；戏子（169）在场时善良基础阵营不吃「邪恶」token 的既有例外保持不变。
- 新局同时清空 `g_leftShown`、`g_leftKeepP`、`g_leftDeadP`，不得把上一局的退出座位带进下一局。
- 赶尸人（126）的活尸依赖赶尸人本人：他中毒 / 醉酒 / 死亡 / 离场 / 被换身份 / 被传教士（103）封锁（token 125 + `BOTC_MissionaryActive()`，口径等同中毒 / 醉酒）后，`BOTC_CorpseWalkerSync()` 逐拍收口——白天立即按座位号公开死亡，夜里排到天亮播报；能力失效期间新死的相邻镇民不再进入活尸。
- 书生通过「猜书生」放置 token `171`；魔典已有任一枚时不重复放置。多名能力者全被猜错时各放一枚；猜中其一时恶魔持可行动标记，其余未猜中的能力者各放未激活标记。
- 书生首夜顺位为 20，不唤醒书生本人。普通首夜自动流程中，每名真恶魔的爪牙、提线木偶、真实国王和「书生在场」先按原夜序收集，到第 20 位书生步骤处理完后合并成一条私聊；没有提线木偶、国王或书生时省略对应子句，没有爪牙时仍保留「没有爪牙」。即使书生不在板子或不在场，也以第 20 位作为正常合并发送的收口；若提前进入白天，尚未发送的缓存直接丢弃，不做天亮补发。
- 书生造成的死亡使用 token `172`，属于夜间非恶魔攻击，不触发恶魔攻击相关结算。
- 提线木偶在场且魔术师未隐藏其信息时，真恶魔得知「某玩家是提线木偶」；该子句并入上述合并私聊。给疯子的假提线选择框只在当前剧本的板子包含提线木偶（93）时弹出，弹出后不检查场上是否真有提线木偶。
- 国王在第 18 位处理：真恶魔只得知真实在场的国王，国王不在场时不再给真恶魔填写或发送假国王；有真疯子时，说书人可填写一个具体座位作为疯子的假国王，确认才加入，取消则省略。
- 【首夜固定信息 · 阶段判断】（用户 2026-12-22 报「首个夜晚互认整段没有发生」）：`BOTC_AutoWakeEvilStep()` 原来用 `g_nightNum == 1` 判首夜，而准备阶段点【进入夜晚】时夜号是 0（与镜像双子 64 同一处坑），于是爪牙信息 / 落难少女 / 疯子 / 恶魔信息 / 提线木偶整段被静默跳过：说书人没有任何提示，恶魔与爪牙也收不到互认私聊。现在改成「`g_evilInfoDone` 为假且夜号不超过 1」才继续——夜号 0 / 1 都发；本局走完整段即置 `g_evilInfoDone`，`BOTC_AutoWakeReset()` 只在已发完或还没开始时把 `g_evilStep` 归零，所以游戏正式开始重置后不会重发，第二个夜晚起也不再走这一套。剧本没有爪牙、爪牙 / 恶魔未入座时，`BOTC_SendFirstNightMinionInfo()` / `BOTC_SendFirstNightDemonInfo()` 各补一条说书人回执。
- 酿酒师（172）的结构化预写记录在未被消费前跨夜保留：对应角色之后哪一夜唤醒并打开原面板都可询问使用，不再要求同一夜。目标信息面板打开后先询问说书人。【使用预写】只把内容恢复到原面板，仍由说书人核对、修改并走原校验、token、数学家核对和私聊发送；【自行填写】、否或 X 只恢复原面板，不得再次调用 `BOTC_WakeApply()`。只有点【使用预写】才消费记录，点否 / X 保留记录与次数、同一夜不再重复弹窗。天亮走 `BOTC_NightSkillReset()` → `BOTC_BrewerRecNightReset()`，只清 `g_brewRecOffered` 与询问框，记录留给下一夜再问；整份清空只在 `BOTC_Deal()` 换局和 `BOTC_GrimInitData()` 新图。死亡、离场、退出或失去 172 能力后不可采用；收回唤醒、换座、身份变化和新局清理对应记录，多名酿酒师按逻辑座位和物理来源分别保存。
- 【数学家（50）· 自动统计总开关】（用户 2026-12-17）：`BOTC_MalfAutoOn()` 默认返回 false，恢复自动统计只改这一处。关闭时：`BOTC_MalfMark` / `BOTC_MalfNote` / `BOTC_MalfLunCheck` 不再自动打 86 号「未正常生效」token（唤醒、发信息、疯子的相克规则都不记，也不再发「记一格」回执）；`BOTC_MiAnswerNum()` 对数学家返回空串，`BOTC_ManInfoOpen()` 的标题与提示行明确写「自动统计已停用，请手动清点填写」，面板不预填也不另发建议数字；`BOTC_ManInfoOk()` 不再用 `BOTC_TrueNumAns(50)` 自动核对说书人填的数字。说书人手动点 token 仍走 `BOTC_TokToggleAt()`，不受开关影响；天亮清理 86 号 token 以及厨师 / 共情者 / 侍女 / 钟表匠 / 神谕者等其他数字题角色的夜序、信息与结算均不变。
- 疯子首夜第 15 位先用 `BOTC_LunaticFakeAsk()` 问说书人「是否让疯子得知一名假疯子」，确认或取消后再由 `BOTC_LunaticMinionAsk()` 弹假爪牙填写框；假爪牙确认或取消后统一由 `BOTC_NotifyDemonsLunatic()` 告诉所有真恶魔本局疯子是谁，若假疯子弹窗被【唤醒下一个】提前收起则直接通知。假爪牙、假提线木偶、具体座位假国王、假书生以及额外的「某玩家是疯子」确认即单条私聊发出，取消或未填写的子句省略；这套信息仅限首夜；进入首个白天时在强制关闭夜间面板前直接清空未发缓存，并复位接收者、计数和合批 / 等待状态，不做天亮补发，后续夜晚不再处理。
- 【认知偏差 · 按座位逐个发放】（用户 2026-12-23）：场上同时存在疯子（38）与「以为自己是恶魔」的隐士（174，魔典认知卡是恶魔）时，两名角色都要被认知为恶魔，因此各自收一整套假身份（假疯子 / 假爪牙 / 假提线木偶）。`BOTC_LunBiasScan()` 按座位收集名单（`BOTC_LunBiasSeatOk()`：`BOTC_IsLunatic()` 为真的座位 —— 真疯子 / 哲学家 / 食人族借来的 —— 或 `BOTC_LunHermitDemonSeat()` 为真的隐士），`BOTC_LunBiasFakeNext()` / `BOTC_LunBiasMarionetteNext()` 逐个弹窗，每个座位答完再问下一个；弹窗函数 `BOTC_LunCogSeatOk()` 直接转调同一判定。`BOTC_LunInfoAdd()` 只发给当前座位，`g_lunMin[(seat*4)+k]`、`g_lunFake[seat]`、`g_lunFakeKillNight[seat]` 全部按座位记账，多个座位互不覆盖、内容不串。
- 【隐士获得疯子能力 · 入口合并】（用户 2026-12-24）：入口判定由 `BOTC_LunHasRealLunatic()` 改为 `BOTC_LunBiasAnySeat()`（等价于「任意座位通过 `BOTC_LunBiasSeatOk()`」）。原来「只有隐士、没有真疯子牌」时整段被挡掉，隐士这条能力路径收不到假疯子 / 假爪牙 / 假提线木偶；现在它与常规疯子共用同一处夜序分发：`BOTC_LunaticInfo()` 入口、首夜第 15 位（`BOTC_AutoWakeEvilStep` 的 `g_evilStep == 2`）、第 19 位 `BOTC_SendFirstNightMarionetteInfo()` 与罂粟种植者补发路径都按同一判定放行，不另写一条链；【唤醒下一个】提前收起弹窗时仍由 `BOTC_LunBiasSkipRest()` 一并跳过剩余座位。
- 【哲学家借疯子 · 完整链路】（用户 2026-12-27）：哲学家（56）借到疯子（38）能力后（真值行 = 他以为的那只恶魔 + 「是哲学家」70 / 「是疯子」49 两枚 token），如果是在**首个夜晚**拿到的，就和真疯子一样走完首夜整条链：假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王。`BOTC_LunBiasSeatOk()` 是这条首夜链的唯一门禁：真疯子本人，或 `BOTC_IsLunatic()` 且不是食人族（`g_cannLun` / 旧标记 97）、且 `g_seatFirstNight[seat] <= 1`（`BOTC_PhiloBelieve()` 记的拿到夜号）的座位，以及「以为自己是恶魔」的隐士；`BOTC_LunCogSeatOk()` / `BOTC_LunBiasAnySeat()` / `BOTC_LunBiasScan()` 全部转调它。**食人族（74）借到疯子不参与首夜这一套**（白天吃到才拿能力，首夜不可能有），**之后某一夜才借到疯子的哲学家同样不执行**；两者的夜间疯子行动（选目标、`BOTC_LunaticPickNotify()` 私聊恶魔）都保留。真疯子与首夜哲学家各发一整套，互不占用、互不覆盖。首夜第 15 位的代表座位由 `BOTC_LunBiasActSeat()` 取（真疯子优先，其次首夜借来的），第 19 位假提线木偶、假书生（16）、假国王（21）都改成扫描命中就逐座位问（`BOTC_LunBiasMarionetteNext()` / `BOTC_LunBiasPedantNext()` / `BOTC_LunBiasKingNext()`），扫描没命中才用同一代表座位兜底。假爪牙框数与真疯子共用 `BOTC_LunaticMinionMax()`（默认 2，堤丰之首 111 / 魔术师 136 各 +1），不看板号；板 7 自定义与板 18 毕业考试同一口径。
- 【不在场身份只发真疯子】（用户 2026-12-27 最后一版）：`BOTC_BluffSendToAllLunatics()` 的收件人只保留 `BOTC_LunaticRealSeat()` 为真的座位 —— 真身就是疯子（38）的玩家；哲学家 / 食人族等「借到疯子能力」的座位一个都不发。这一条覆盖前面「首夜三件套含不在场身份」的口径：哲学家的首夜链只保留假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王，食人族仍然全部不参与。
- 【恶魔得知「谁是疯子」· 按座位逐条】（用户 2026-12-27）：`BOTC_NotifyDemonsLunatic()` 现在遍历每个疯子座位，给真恶魔各发一条「【信息】你得知 X 是疯子。」，文案与真疯子逐字一致，只写「疯子」，不出现「哲学家」/ 56；借来的疯子真身是「他以为的那只恶魔」（team 3），群发会把自己也发进去，所以这一条走 `BOTC_LunInfoDemonsExcept()` 按座位排掉本人。真疯子本人中毒 / 醉酒时仍按 2026-09-21 口径跳过，不发他的座位号；同场哲学家的那一条照发 —— 注意这是同场的**默认**情形：哲学家选的就是「疯子」，`BOTC_PhiloDrunkTargetFor()` 会让这个角色的真正持有者（真疯子）醉酒，所以「真疯子 + 哲学家借疯子」默认只有哲学家一条，真疯子那条只在手动接管醉酒 / 哲学家中毒这类未醉酒边界才出现。一局一次由 `g_lunaticIdentitySent` 收口（`BOTC_ResetGameVars()` 清零）。
- 【哲学家借疯子 · 每晚目标】（用户 2026-12-27）：哲学家按疯子夜序行动、确认选择后照样私聊所有真恶魔（`BOTC_LunPickQueue()` → `BOTC_LunPickSend()`，文案固定为「【信息】疯子选择了X。」）；手动打「被选择（疯子）」token 的 `BOTC_LunaticPickNotify()` 取 `BOTC_LunaticActingSeat()`（真疯子清醒时是真疯子，真疯子醉酒时是哲学疯子），醉酒闸门不变 —— 真疯子被弄醉时恶魔仍收不到他的目标。
- 【三种假身份座位互斥】（用户 2026-12-24）：假疯子 / 假爪牙 / 假提线木偶的座位统一经 `BOTC_LunFakeSeatClean()` 清洗：不能是本人座位（疯子，或「以为自己是恶魔」的隐士），不能与这个座位已经发出的另一种假身份撞座。假爪牙的 4 个格子逐格清洗并写回 `g_lunMin`（后一格自动与前一格互斥），洗掉的格子按空位处理、条数不够就少发几条（沿用旧兜底，不额外报错）；假疯子 / 假提线木偶只有一格，不合格时留在弹窗里提示重填。
- 【疯子助手（175）· 三步收件口径】（用户 2026-12-26，2026-12-27 改为按座位逐条）：开 175 后首夜按固定顺序发两类信息，不合并成一条。① 第一步 `BOTC_LunIdentityToMinions()` 在 `BOTC_LunaticInfo()` 一进来、弹窗之前先跑：遍历每个疯子座位（`BOTC_LunBiasSeatOk()` + `BOTC_IsLunatic()`），用它自己的座位给全场真爪牙发「你得知 X 是疯子」，真疯子与哲学家 / 食人族借来的各发一条、互不覆盖；文案与恶魔在正常夜序收到的那句逐字一致，绝不说书人填的假疯子座位；`g_lunIdentityToMinions` 保证一局一次（`BOTC_ResetGameVars()` 清零；军团支线也补调一次，同一份文案、同一套座位口径）。② 第二步假爪牙（kind 0）/ 假提线木偶（kind 15）确认后走 `BOTC_LunInfoAddFake()` → `BOTC_LunInfoShareToMinions()`，只发给 `BOTC_LunInfoMinionSeat()` 认的真爪牙（team 2，排除提线木偶、疯子本人与认知偏差隐士），文案沿用 `BOTC_LunInfoShareText()` 的「疯子得知「…」」（按 UTF-8 字节长度比前缀、去句末句号，只剥一层）。③ 第三步恶魔不再收任何假爪牙 / 假提线木偶座位；它自己的「谁是疯子」仍由正常夜序的 `BOTC_NotifyDemonsLunatic()` 按座位逐条发。说书人填的假疯子（kind 23）只经 `BOTC_LunInfoSeatSend()` 发给疯子本人，不转发给爪牙与恶魔；书生在场（kind 16）/ 假国王（kind 21）仍按旧口径经 `BOTC_LunInfoShareToEvil()` 同步给真爪牙 + 真恶魔。


- 镜像双子（64）的 `g_twinA` / `g_twinB` 分别是镜像双子和对立双子的逻辑座位；配对必须检查 `BOTC_SeatAlign()` 的真实阵营相反。双方变为同阵营后，轮询同步会清除 token 76/77、作废旧 `g_twinB` 并置 `g_twinRemake`，由说书人重新选择对立双子。重选期间镜像双子使用角色 64 的首夜夜序；若同阵营在夜间 `g_nightCursorOrd` 已到达该位次后才出现，立即置 `g_insertWake[g_twinA]`，在下一次自动推进收回当前唤醒后优先补醒，不等下一夜，尚未到点则进入普通唤醒链。提前完成配对会清掉尚未消费的插入标记；确认后先向镜像双子发送其应得的信息，再为对立双子安排一次只接收双子信息的额外唤醒。额外唤醒不写 `g_autoWoke`，不得跳过对立双子本人的正常技能；换座必须同步映射双子座位和待告知队列，天亮前未消费的信息直接补发。
- 后天获得祖母（22）的当晚与复活归类一致，改用信息类锚点 `94`（不再回落到其他夜位次 `80`）；`g_nanaGainNight` 只标记真实换身 / 变脸师获得的当晚，复活刷新首夜时清零。
- 第二夜及以后「获得新能力」与复活共用同一套归类：`BOTC_GrantNightOrder()` 在获得当夜（`first >= 2`）先问 `BOTC_RestoredOrderOf()`，信息位 → 94、爪牙主动 → 30、C 组 → 各自特殊占位、每夜行动类 → 自己的其他夜位次，小怪宝 112 / 利维坦 127 走其他夜位次、堤丰之首 111 仍不唤醒；痢蛭（100）待选宿主保留 39 位优先。真正的第 1 夜（`first == 1`）仍用首夜表，`BOTC_NoFirstOf <= 0` 就不唤醒（刺客 / 教授这类 `act == 6` 的「夜晚*」能力不再回落到其他夜位次顶替）。中毒 / 醉酒哲学家的假能力在 `BOTC_NightOrderOf()` 的 `g_philoLostRole` 分支同口径。中途改身份的「首个夜晚」统一由 `BOTC_SetSeatFirstNightNow()` 记账（夜晚记当前夜、白天记下一夜），理发师 / 麻脸巫婆 / 说书人改身份 / 自定义角色都走它；获得当夜 `BOTC_ActingIsFirstNight()` 为真，首夜专属能力照常触发，`g_grantDoneNight` / `g_autoWoke` 保证同一夜不重复唤醒，位次已过不强行补醒。科学怪人直接 / 嵌套路径仍用 `g_boffinFirstNight` / `g_bnestFirstNight` 记录获得后的首个行动夜，本次未改。
- 复活刷新首夜（`g_seatFirstNight > 1` 且当夜等于该值）时的夜序由 `BOTC_RestoredOrderOf()` 统一分流：每夜行动类与特殊占位角色直接用自己的其他夜晚位次；首夜信息 / 功能位改用信息类其他夜锚点 `g_infoPhaseAnchorOther`（94）；镜像双子 / 寡妇 / 提线木偶 / 落难少女改用爪牙主动功能锚点 `g_minionActAnchorOther`（30）。落难少女在这个位次不唤醒本人：`BOTC_DamselRenotifyStep()` 每晚都在第 30 位检查一次，只要还有 `g_damselTold` 为假的爪牙就补发「落难少女在场」，全部已知则不占位；军团（94）与提线木偶不通知（`BOTC_DamselTellTarget()` 统一判定）。堤丰之首（111）在 `BOTC_NightOrderOf()` 入口恒返回 0，任何夜晚都不进自动唤醒。
- 书生（152）、国王（104）、落难少女（82）的「已得知」信息都走每晚第 30 位检查，且都不再做即时同步（夜里中途出现的变化统一等本夜 30 位，已过则次日）。书生自己的第 70 位保持原样（恶魔猜中后的额外死亡结算 / 疯子询问），第 30 位由独立的 `BOTC_PedantTellStep()` 给还没得知的恶魔补发「书生在场」，用 `g_pedantKnown` 去重；`BOTC_PedantSyncState()` 只维护状态、不发信息。落难少女由 `BOTC_DamselRenotifyStep()` 补发，中途变成爪牙不再单独通知，首夜正常的爪牙信息那一步不动。国王用按座位的 `g_kingKnown`（换座对调、新局清零）只记录「恶魔被告知过的真国王座位」：首夜第 18 位 `BOTC_KingAnnounce()` 记录真身，第 30 位 `BOTC_KingTellStep()` 在真国王出现 / 换座位时补发；国王不在场或能力不正常时保持静默，不写记录，之后真国王出现仍能补发。疯子的假国王只走 `kind == 21`，恶魔路径不读假座位。
- 罂粟种植者死亡触发邪恶互认时，只有当前存在有效涡流能力者才进入手动模式：不自动群发恶魔 / 爪牙名单，由说书人逐名选择收件人并填写该收件人应得知的恶魔、爪牙；发送后可继续选择下一位，【唤醒下一个】或工具取消结束本次会话。非涡流仍走原有自动互认；阶段切换、换座取消和新局都会清理 `g_poppyManualOn`。
- 【局内测试模式 · 按人数自动常驻】（用户 2026-12-16，2026-12-23 改入口）：测试局补出的假座位没有客户端，但夜序与结算照常执行，`BOTC_WakeSkipNow()` / `BOTC_WakeApply()` 不为「无客户端」额外跳过；测试模式不再有【说书人工具 → 测试模式】开关，`BOTC_TestSoloOn()` 按当前在场人数现算（< 6 常驻开启、≥ 6 关闭），说书人仍可用【代理座位】代理一个假座位操作技能面板（P1，`g_proxySeat`），代理格在收回唤醒、天亮、人数补到 6 人（`BOTC_TestModeSync()`）和新局清空。
- 【僧侣 × 涡流 × 罂粟】（用户 2026-12-11）：若当晚罂粟种植者被僧侣保护，涡流的「信息错误（涡流）」对他免疫。此时罂粟死亡触发的互认不再进入涡流手动弹窗，直接按真恶魔 / 真爪牙名单自动互认（与非涡流局一致）。标记由 `BOTC_PoppyDeathMark()` 在死亡时记录、`BOTC_PoppyRecognize()` 消费，夜号对不上 / 场上仍有有效罂粟 / 新局时一并清零；罂粟被僧侣保护挡住、当晚没死时，互认根本不触发。
- 【能力失效提醒 · 三类标签】（用户 2026-12-17）：`BOTC_ManInfoOpenAnswer()` 的【能力失效提醒】不再逐项罗列具体原因，改由 `BOTC_FailTags()` 归并成三类并用「、」连接：状态异常（`BOTC_FailTagState()`：中毒、醉酒、活尸 `g_liveCorpse` / token 148 / 192）、信息错误（`BOTC_FailTagInfo()`：涡流 token 84）、认知偏差（`BOTC_FailTagCog()`：真身 14 / 93 / 118 / 38）。酒鬼（14）的醉只算认知偏差，不再重复记成状态异常；同一座位同时命中多个原因时全部列出，后半句「本次能力未正常生效，请自行决定要发给玩家的错误信息。」保持不变。三类都没有时只保留后半句，不编造原因。
- 【贤者（59）· 取消预填】（用户 2026-12-17）：`BOTC_SageOpen()` 不再把真恶魔 / 陪衬写进 `g_miEdit` / `g_miEdit2`，左右输入框留空，提示行也不再显示答案；正确答案改为与其它信息位一致的【脚本答案】系统提醒（`BOTC_Notice()`），利维坦相克触发时指向利维坦本人。能力失效时在同一条提醒里补【能力失效提醒】与官方假情报口径；`BOTC_ManInfoOk()` 里「两个座位都不是恶魔 → 数学家记一格」的核对保持原样。
- 【计数题 · 输入校验】（用户 2026-12-17）：厨师（3）、共情者（4）、钟表匠（47）、数学家（50）、神谕者（53）的夜序数字框改走 `BOTC_NumCountText()`，只接受 0~12 的纯整数；空值、非数字（`StringToInt("abc")` 会得到 0）、负数、越界、带空格 / 符号 / 前导零都不发送，留在面板用 `BOTC_NoticeSub()` 提示重填，不再走旧的「空值静默返回 / `abc` 当 0 / `n > 12` 改成 9」兜底。共情者（4）另按侍女（24）同结构补 0~2 上限；酿酒师（172）预写共情者信息时同样只收 0~2。2026-12-28 进一步删掉 `BOTC_ManInfoOk()` 通用数字题路径末尾的 `n > 12 → n = 9` 兜底：越界一律用 `BOTC_NoticeSub()` 提示重填，不发送、不落账；空值与负数也给出提示，女祭司（125）的 1~12 座位分支保持原样。
- 【贤者（59）· 两名玩家校验】（用户 2026-12-17）：`BOTC_SageSeatCheck(sage, a, b)` 统一校验两个座位：必须都填、互不相同、`g_seatOn` 为真（在场）、且不能是贤者自己；不限制存活，活死均可。返回码 1~4 分别对应没填 / 重复 / 自己 / 不在场，由 `BOTC_ManInfoOk()` 留在面板提示重填，不再静默发送或只发一名玩家。酿酒师（172）预写面板允许贤者第二个座位留空是独立的预写路径，不并入这里的夜间校验。
- 【亡魂（180）· 实时夜晚推送 + 临时入聊 + 取消通知】（用户 2026-12-18）：所有玩家（善良 + 邪恶）在夜间被唤醒时，`BOTC_WakeApply()` 的四个 `g_awake[q] = true` 分支调用 `BOTC_WraithNoteWake()`，把「谁被唤醒」实时私聊推给每名 `BOTC_WraithSeesTonight()` 为真的亡魂（夜序时判定为能看且未死亡）；`BOTC_SkillConfirmCore()` 在 `BOTC_ChoiceOrigCapture()` 之后由 `BOTC_WraithNoteTarget()` 推送本次目标（读当前 `g_skillT1/T2/T3`，每次确认都推一条，多阶段 / 多次确认按顺序各推一条，只有与上一条完全相同的目标才去重）；玩家在技能面板点【取消】时，统一入口 `BOTC_SkillCancel()` 由 `BOTC_WraithNoteCancel()` 单独推一条「谁取消了技能」，不与目标 / 答案混在一起，同一次唤醒只报一次；`BOTC_PmInfo()` 的【信息】/【结果】由 `BOTC_WraithNoteAnswer()` 推送答案原文。每次唤醒 / 目标 / 取消 / 答案即时推送，不做夜间结束合并。身份一律用 `BOTC_NameStr()`（座位号 + 玩家名占位符，渲染时按 `g_who` 换成当前玩家名，换座后仍正确），不读 `g_mark` / `BOTC_SeatTrueRole`，不显示任何角色名、不发角色卡。只有真实阵营邪恶（`BOTC_SeatAlign(q) == 1`）的玩家被唤醒时，`BOTC_WraithJoinChat()` 才把亡魂加入该玩家与说书人的私聊（先用 `g_who[q]` 把格子换成玩家，`g_mySess` / `g_member` / `BOTC_JoinSess` / `BOTC_Leave` 都按玩家记）：已有会话直接 `BOTC_JoinSess(g_who[w], s)`，没有会话先用 `BOTC_TellerPmTo(q)` 建一条，并把私聊号记进 `g_wraithSess[q]` / `g_wraithMine[player]`。说书人结束这次唤醒时，`BOTC_WakeApply()` 的收回分支调用 `BOTC_WraithWakeEnd(q)` → `BOTC_WraithLeaveChat(q)`：唤醒专用房（说书人 + 该邪恶玩家 + 亡魂）整间 `BOTC_DissolveSessForNight(s)`，说书人和该玩家一起结束会话；房里有别的成员（恶人频道 / 茶会等）时只撤亡魂，不拆别人的会话。房间已解散 / 人已不在 / 座位越界都静默跳过，不报错；点【唤醒下一个】时 `BOTC_AutoWakeNext()` 先用 `BOTC_ForceLeave(g_teller)` 解散房间，退聊看到房间已解散同样静默跳过；同一夜多名邪恶先后唤醒时每次加入都在本次结束时收掉，最后不留会话。入聊 / 退聊的「加入了私聊」「私聊已结束」提示保留。亡魂在夜序时判定为不能看 / 已死亡时 `BOTC_WraithSeesTonight()` 统一拒绝推送与入聊（退聊只按记账执行，死亡后也能退出）；不写 `g_wokeTonight`、不占 `g_roleAct`。九个状态数组由 `BOTC_WraithReset()` 在 `BOTC_NightGo()` 入夜、`BOTC_ResetGameVars()` 与 `BOTC_GrimInitData()` 清零；同一座位重复唤醒、同一目标、同一答案、重复取消分别由 `g_wraithAwakeNow` / `g_wraithLastTgt` / `g_wraithLastAns` / `g_wraithCancelTold` 去重，收回后下一次唤醒可再次推送。
  【夜序一次判定 + 说书人自动加入】（用户 2026-12-18 规则核对）：不做玩家自主开关眼，也不需要任何指令。亡魂在夜序表里只占一个非唤醒节点：首夜第 3 位（`g_noAllFirst[180] = 3`，卡扎力之后、科学怪人之前）、其他夜晚第 1 位（`g_noAllOther[180] = 1`，黄昏之后第一个），排序分 `BOTC_WraithStepScore()` = 位次 × 100 − 1，严格小于本位次的任何唤醒分（内置 +50 / 疯子 +0 / 自定义插入 10..90），所以首夜顺序是「卡扎力（2）→ 亡魂判定（3）→ 科学怪人（4）」、其他夜晚是「亡魂判定（1）→ 失忆者（5）→ 哲学家（6）」；堤丰之首（111）虽然夜序表里有首夜第 1 位，但 `BOTC_NightOrderOf()` 对他恒返回 0、永不自动唤醒，预览也不再排他。`BOTC_AutoWakeNext()` 在 `BOTC_NonWakeOrderStep(stepOrd)` 之前调用 `BOTC_WraithStep(stepOrd)`（2026-12-22 起同时排在 `BOTC_CultChoiceStep()` / `BOTC_AmneFirstNightStep()` / `BOTC_LunFakeStep()` 之前，按位次先结算）：到这一位对每名持有 180 能力且本夜还没判定过的座位用 `BOTC_WraithJudgeTonight()` 算一次「今晚能不能发动」，把结论固定进 `g_wraithCanSee[]`、置 `g_wraithStepDone[]`，并私聊告知本人「今晚可以看到……」或「今晚中毒或醉酒，看不到……」。此后整晚不再实时查能力：**之后才落下的毒 / 醉酒不体现在亡魂身上**（判定在夜晚最前段已固定），夜序之后被下毒 / 醉酒同样不影响当晚结论，夜序时判为不能则之后恢复也仍然不能。真实阵营邪恶的玩家被唤醒时，`BOTC_WraithJoinChat()` 自动把亡魂加进该玩家与说书人的私聊；`BOTC_WraithJoinChat()` / `BOTC_WraithGroupWake()` / `BOTC_WraithPush()` 只读 `BOTC_WraithSeesTonight()`（夜序固定标记 + 未死亡），全部推送路径共用这一个判定。死亡的亡魂不能参与：`BOTC_MarkDeadPlainCore()` 与 `BOTC_MarkDeathRowTokCore()` 都调 `BOTC_WraithDeath()`，把标记改回 false 并由 `BOTC_WraithLeaveAll()` 退出所有私聊，之后不再被加入。夜序这一步只在场上真有 180 能力（说书人改身份 / 赋予能力）时才占位，正常配板选不到 180。
  相克按项目现有口径接入：瘟疫医生 `BOTC_PlagueDoctorPick()` 把 180 并入「改为一名爪牙玩家获得此能力」（kind 5，`BOTC_AttachGrant` + `BOTC_InfoSeat`）；炼金术士不把 180 当普通借用能力（配板抽能力时由 `BOTC_AlcJinxIsRole()` 判成相克局、本局没有借用能力），首夜第 7 位只告知「你本应获得亡魂的能力」；姑获鸟 `BOTC_GuhuoRoleAllowed()` 对 180 返回 false，`BOTC_GuhuoExecCheck()` 提示「改为亡魂保留能力」且不消耗本局机会；戏子（改）`BOTC_ActorJinxRole()` 等互斥判定加入 180 并同步开局提示；魔术师 / 炼金术士的「处决后公开猜测一名存活玩家是亡魂，猜对则恶魔当晚必须选择亡魂」由 `BOTC_ExecToggleAt()` → `BOTC_WraithExecRemind()`（配合 `BOTC_WraithAliveMagician()`）在处决后提醒说书人手工结算 —— 项目没有可复用的自动公开猜测 / 强制刀流程，与蛊雕（162）同口径。
- 【夜序非唤醒节点按位次让位 · 2026-12-22 QA 修复】：亡魂在夜序表里只有非唤醒节点、没有 `g_roleAct`（默认 0），`BOTC_CanWakeAt()` 会按「今晚不能唤醒」处理，所以按唤醒名单判断「要不要让位」的地方都看不到他：首夜第 3 位的判定会被整条邪恶信息链（11 / 13 / 15 / 17 / 19）、科学怪人首夜唤醒（4）、暴风捕手、首夜赏金提醒与 `BOTC_PreGrantStep()` 越过，只有场上恰好有哲学家（6）/ 炼金术士（7）时才碰巧正常。新增 `BOTC_WraithBeforeOrd(ord)`（位次 ≤ ord 且本夜未判定、未死亡）统一表达「这个非唤醒节点还欠一次结算」：`BOTC_FirstNightInfoHasEarlierWake()` 先走它，`BOTC_AutoWakeNext()` 里那四个固定步骤按 `(!BOTC_WraithBeforeOrd(...))` 让位，非唤醒节点组按位次调用（亡魂 3 → 疯子假能力 4 → 失忆者 5）。同一批修复还包括：假能力首夜选角面板排到失忆者之前、`act == 5` 假能力不再每夜追问「是否继续欺骗」、夜序面板与入夜提示显示亡魂、堤丰之首（111）不再排进预览。
- 【玩家管理 · 观察者 / 踢出 / 禁言】（用户 2026-12-21）：观察者名单与黑名单同一套存储（`BOTC_Init()` 末尾的 `g_obsHandle` / `g_obsHandleN`，句柄子串、最多 32 条），进图时由 `BOTC_ObsCheck()` 在 `BOTC_BanCheck()` 之后逐个真人座位匹配：命中者不踢出，只播一条「【观察者】… 已被列入观察者名单，请注意其行为。」并给 `g_obsP[物理玩家]` 打标记（被黑名单踢出的座位跳过），第二局不重播、不重复标记。之后任何玩家 / 说书人对 `BOTC_ObsSeat()` 为真的目标点【踢出玩家】（身份标记面板按钮或 `-kick` 选座两条入口都算）都不发起投票、不占踢出冷却：`BOTC_KickStart()` 直接转 `BOTC_ObsKickAskOpen()` 弹二次确认，`BOTC_ObsKickAskAnswer()` 取消则什么都不做，确认走 `BOTC_KickNow()` 立即踢出；移出流程与投票通过共用 `BOTC_KickRemove()`（含开局前删座 / 开局后蓝叉保留座位、恶魔离场接位与胜负判定），不得另外实现一份。普通目标的投票保留原样，但发起人默认投赞成票（`BOTC_KickSeedYes()`，自己踢自己不计），他那一份【是】/【否】不再出现，避免重复确认。说书人的禁言（`g_muteP[物理玩家]`）只影响公聊发送，与黑名单、观察者、屏蔽关系互不影响。
- 【说书人发起提名】（用户 2026-12-22）：说书人与玩家共用魔典右下角同一个【发起提名】按钮和同一套资格校验
- 【全体指认】（用户 2026-12-22）：说书人工具面板第四行的纯记录工具，入口 `BOTC_PointStart()`，与任何角色能力无关，不触发效果、不改胜负与状态。开始条件：`g_started`、非 `g_isNight`、`g_gameOver` 为假、`g_phase` 为 0 或 1、没有炸弹人指向投票 / 教派投票 / 另一轮指认在进行（重复点击只提示，不叠加、不清已点好的票）。**点击后先在公聊预告**（`BOTC_PubAnnounce()`：「5 秒后开始全体指认，请在魔典上选择你指认的玩家座位」），`g_pointWaitSec = 10`（0.5 秒一拍）由挂在 `BOTC_Tick_Func()` 上的 `BOTC_PointWaitTick()` 逐拍递减，5 秒数完才由 `BOTC_PointBegin()` 二次校验条件后进 10 秒倒计时；预告期间不打开魔典、不接受点选、重复点击不重置也不重复播公聊，中途入夜 / 进提名 / 起别的投票即作废并提示「条件已变化」。开始后 10 秒（`TimerStart(g_tVote, 10.0, …)`，倒数图沿用 `BOTC_CdRender()` 的 `g_pointOn` 分支），逐人记下 `g_pointGrim[座位]` 后在座存活玩家的魔典强制打开并私聊说明「点一名其他玩家的座位」；玩家点座位由 `BOTC_ClickDo` 的 `g_pointOn` 分支（排在炸弹人分支之前）转 `BOTC_PointPick()`：按 `BOTC_PosOf()` 换成逻辑格记账，存活才能点、不能点自己、只能点在座的其他玩家，倒计时内可改选。到点 `BOTC_VoteTimer_Func()` 的第一个分支（排在 `g_boomVoteOn` 之前）转 `BOTC_PointEnd()`：按当前 `g_seatOn` 实时统计（已退出的目标票作废），公聊 `BOTC_PubVoteLine()` 只按得票数从高到低公布、0 票不显示、不公布谁投给谁；每个玩家投给谁写进 `BOTC_VoteLogAdd()` 的投票日志并同时私聊说书人；全员 0 票只播一句「本轮没有人指认」。结束后只把原本没在看魔典的人关回去（提名阶段魔典本来就强制打开，不动），修掉炸弹人指向投票不恢复魔典的遗留。`g_pointOn` / `g_pointVote` / `g_pointCount` / `g_pointGrim` 由 `BOTC_NomReset()` 跨天与新局清零，炸弹人投票开始前会先 `BOTC_PointEnd()` 保证两套计时互斥。 —— `BOTC_TellerNomWant()` 只在 `g_phase == 1`、`g_nomFreeOn`、`g_nomDayCount < BOTC_NomDayMax()`、`g_nomPickCool[1] <= 0` 且不是暴乱日时进入选人；玩家版 `BOTC_NomWant()` 一字未改。说书人本人**没有座位**：选人期间借用说书人格 `g_nomPickBy = 1`（`BOTC_PosOf(说书人)` 恒为 1），点座位由 `BOTC_ClickDo` 的 `g_nomTellerPick` 分支转 `BOTC_TellerNomPick(q)`，不写 `g_nomUsed` / `g_nomFromOf`，`g_nomFrom` 恒为 0 并由 `g_nomByTeller` 标记本次提名没有提名者；公告与统计文案统一走 `BOTC_NomFromStr()`（返回「说书人」），标题走 `BOTC_NomHeadStr()` 的 `g_nomByTeller` 分支，不会渲染成空名字。没有提名者时**跳过「提名者陈述」（阶段 3）**，直接 `BOTC_PhaseSet(4)` 进入被提名者 60 秒反驳（`g_speechLock = 10`）→ 现有 10 秒投票（除说书人外全员可投）→ `BOTC_VoteDone()` → `BOTC_NomTally()` → 说书人手动【处决标记】。每日次数与玩家共用 `g_nomDayCount` / `BOTC_NomFullNotice()`；提名一经公告不可撤销，同一座位当天仍受 `g_nomTargeted` 限制，说书人不能提名自己（`q = 1` 只对玩家提名说书人开放）。贞洁者 `BOTC_VirginCheck(0, q)`、女巫 `BOTC_WitchNomCheck(0)`、公主 `BOTC_PrincessNomHook(0, q)`、恐惧之灵（读 `g_nomFromOf` = 0）、精神病患者猜拳（`psyOpp` 保持 -1）与城镇公告员 token 全部因「提名者 p < 2 不成立」自然不触发，不为说书人提名新增任何特权。暴乱日 `g_riotDay` 时按钮不出现、强点也被拒，避免打断「被提名即死 + 3 秒内再提名」的链。

- 【小提琴手（183）· 中途加入与比赛结算】（用户 2026-12-24）：传奇角色，不登记任何板子的传奇候选，开局前列表不出现；唯一入口是说书人工具第四行【小提琴手】与「添加传奇角色（可中途添加）」白名单（`BOTC_LegMidRole()` 给出天使 177 与小提琴手 183，不按剧本过滤，182 仍拒绝），只在 `g_started`、非夜间、`g_chatMode == 2`、`g_phase` 为 0/1 且没有指认 / 炸弹人 / 教派投票时可用。`BOTC_FiddlerStart()` 先把 `g_legacyOn[183]` 置真并给说书人打开魔典：`BOTC_ClickDo` 的 `g_fidStage == 1` 分支转 `BOTC_FiddlerDemonPick()`，只能选在座、`BOTC_SeatDead` 为假且 `g_zombFake` 为假的恶魔；再点【小提琴手】或在列表点【已添加】走 `BOTC_FiddlerCancel()`，撤销加入并清空状态、不消耗次数。指定恶魔后只给该玩家打开魔典，`g_fidStage == 2` 分支转 `BOTC_FiddlerFoePick()`：只能选 `BOTC_SeatAlign` 相反的在座玩家（可含死者），不能选自己；选定后公聊 `BOTC_PubAnnounce()` 宣布两人比赛（不宣布角色），`BOTC_DeclareRender()` 不再隐藏声称 / 猜测入口（2026-12-26：按钮保持可见），`BOTC_DeclareOpen()` / `BOTC_DeclareClick()` 按 `g_fidStage == 3` 拒绝并提示「比赛讨论期间不能使用声称」，`TimerStart(g_tFid, 120.0, …)` 进入 2 分钟讨论。到点 `BOTC_FiddlerTimer_Func()` 转 `BOTC_FiddlerVoteStart()`：记录 `g_fidGrim` 后给全体在座玩家（含死者）打开魔典，`TimerStart(g_tVote, 10.0, …)`，`BOTC_CdRender()` / `BOTC_NomUI()` 按 `g_fidStage` 显示倒计时；点座位由 `BOTC_ClickDo` 的 `g_fidStage == 4` 分支转 `BOTC_FiddlerPick()`，只认两名参赛者、可改选、每人只计一票，不写 `g_vote`、不消耗死人票。到点 `BOTC_VoteTimer_Func()` 的第一个分支转 `BOTC_FiddlerVoteEnd()`：按 `g_seatOn` 实时统计，票数高者阵营胜、平票（含双方 0 票）邪恶胜，票数与逐人明细私聊说书人并写投票日志；结算只调 `BOTC_ShowWin()`，可被异端分子 101 / 戏子（改）169 对调，不设 `g_manualWin`；成功结算后 `g_fidUsed = true`，选人取消 / 参赛者离场作废不消耗次数，新局由 `BOTC_FiddlerReset()` 清空全部状态，不新增 token。

## 4. Bank 与统计

- Bank 名 `BOTCSave2` 必须在地图数据中预加载。
- `BankLoad` 玩家参数有效范围是 `0..15`。
- 不调用不存在的 `BankCreate`。
- 不依赖 `BankLastCreated()` 取有效句柄。
- 场次统计按账号级 `t/g/e/s` 保存，不依赖固定玩家 1。
- 旧 `t1..t13` 首次读取时迁移兼容。
- 统计显示和记录前重新加载并等待。
- 临时低值不得覆盖已缓存的高值。
- 开局正式开始时在公聊一次性播报全部玩家的总场数，少于 10 场标注「萌新」。
- 说书人的本地选项（如私聊可见性）保存在 bank `opts` 章节，按账号跨局生效。
- 竞选角色保存在各玩家 bank 的 `opts/jrs`；说书人【随机配板】时用 `BOTC_JrFreshLoad()` 重新同步在场真人的存档，保存后立即生效（不覆盖 `g_bank` 开局缓存）。Rs 最终入座按恶魔、爪牙、外来者、镇民及其它阵营顺序调用 `BOTC_JrWeight()` 加权随机，只影响人与角色的分配，不影响角色入板概率或不在场三连候选；主 `BOTC_Deal()` 仍保留场次经验权重和原有特殊发牌分支。
- 【玩家配置】面板（用户 2026-12-11 由【竞选角色】按钮改名重构）：右上角入口，面板内显示本人星际名称 + 进图时固定的场次 / 说书人评分 / 积分快照（`BOTC_StatsSnapTake()`，局内与新局不刷新、重进图才重取），并保留原竞选角色下拉框与【关闭（保存）】。面板内含【积分商店】入口按钮。
- 【积分商店】（用户 2026-12-11）：商品「彩色名称」售价 1000 积分、每人限购一次，购买记录存本人 bank 的 `shop/color`（0/1，跨局永久有效）。购买时实时读取 bank 积分（`BOTC_StatsPointGet`），不足 1000 或已购买均拦截并提示；成功后扣 1000 积分并落盘、同步扣减面板快照 `g_statSnapPt`。
- 【积分商店 · 入场播报】（用户 2026-12-17）：与「彩色名称」并列的第二件商品，5000 积分一次性永久买断，普通玩家与说书人同一套入口 / 价格 / 权益，只有本人能在【玩家配置 → 积分商店】里购买、输入、保存、预览、清空；取名阶段随【玩家配置】入口一起隐藏。bank 用 `shop/intro=1`（缺 key 即未购买）、`shop/introTxt=<原文>`（空串即不播）、`shop/introV=1`；文本是账号级，保存空文本拒绝，停播用【清空】。播报格式固定为系统拼的行首 `【入场】` + 自定义文本（不带系统名、「进入了小镇」或「玩家寄语」），每次进图只在 `BOTC_Init` 末尾、`BOTC_BanCheck()` 返回之后排一次队列（`BOTC_ShopIntroQueueBuild()`，p=1..13，只留有效真人、排除退出与被黑名单踢出者），主 tick 每 0.5 秒播一条；同一地图第二局不重播，清日志 / 选板页关闭时剩余队列丢弃不补播。文本上限 20 字（颜色标签不计入），只允许汉字、ASCII 字母数字、半角空格与 `，。！？、；：…—～·（）《》`，禁止 `【】`、`@@`、`玩家N`、`说书人`、连续 `----`、换行控制符及颜色标签以外的 `<…>`；颜色是 AND 门，必须同时拥有【彩色名称】，未购买时静默去色，渲染 / 播报前再校验一次（`BOTC_ShopIntroCheck()` / `BOTC_ShopIntroBody()`）。
  输入规则（用户 2026-12-22）：颜色标签允许只写开标签 `<c val="RRGGBB">` 而省略 `</c>`——保存 / 预览 / 播报前由 `BOTC_ShopIntroColorClosed()` 收口，
  按开标签出现顺序栈式配对，缺少的 `</c>` 追加在正文末尾（入库的就是补齐后的文本，再次打开编辑框看到的也是它）；
  已经正确闭合的标签原样保留，不改写、不重复补；非法颜色值（非 6 位十六进制）、没有对应开标签的多余 `</c>`、
  标签名大小写或单引号等其它写法、颜色标签以外的 `<…>` 与 `@` 仍按格式错误拒绝（`BOTC_ShopIntroCheck()` 返回 4，提示文案不变）。
- 自由取名阶段颜色代码门槛（用户 2026-12-11）：由「账号积分 ≥ 1000」改为「已购买【彩色名称】商品」（`BOTC_IntroCanColor()` 走 `BOTC_ShopHasColor()`）；未购买时确认取名自动过滤颜色标签、渐变彩色按钮提示去商店购买。
- 战绩快照与异步保存的具体函数入口见 [function-navigation.md](function-navigation.md)；保存失败不得阻塞游戏主流程，新局不得复用上一局的快照或待写状态。

### 4.1 Bank 本地完整性（`acct` 段 · P0）

同一份 `BOTCSave2` 内新增 `acct` 章节，**不新增 bank 名、不改任何现有键语义**。
入口：`BOTC_AcctSeal()`（写盘前重算）、`BOTC_AcctCheck()`（进图快照校验一次）、
`BOTC_AcctHash()` / `BOTC_AcctDigest()`、`BOTC_AcctAuditPush()`、`BOTC_AcctKeyInt()`、`BOTC_AcctNoteFlush()`。

| 键 | 含义 |
| --- | --- |
| `acct/ver` | schema 版本，当前 `1`；读到更高版本按「只读、不升级」，`BOTC_AcctSeal()` 直接跳过 |
| `acct/seq` | 本地写盘序号，每次 seal `+1` |
| `acct/sig` | 规范化弱校验和（非密码学签名） |
| `acct/vfy` | `0` = 本次进图校验不一致，`1` = 本地校验通过 |
| `acct/leg` | `1` = 老档收养时不变式不自洽，之后永久跳过不变式判据 |
| `acct/bk` | 上一次自洽摘要字符串 `ver,seq,sig,t,g,e,s,pt,rep,rs,rc,color` |
| `acct/bq` / `bt` / `bp` | 上一次自洽的序号 / 总场次 / 积分（回退与单次增幅判据） |
| `acct/as`、`acct/ax`、`acct/a0..a7` | 异常累计条数、环形写指针、8 条审计记录 |

- **校验和规范化**：固定 14 个键、固定顺序（`stats/t,g,e,s,pt,rep,rs,rc,la` → `shop/color` → `opts/jrs,pmv,nmk,swp`）；
  缺失键 ≡ 0；只取十进制整数；`stats/t1..t13` 旧键与 `custom*` 自由键名**不参与**校验和。
  实现是两条 16 位滚动哈希拼成的 30 位正整数（乘 `251` / `241`，模 `65521` / `65497`，半宽 `32768`），
  所有中间值都在 Galaxy 32 位整数范围内，不做溢出的 FNV-1a。
- **写盘点**：`BOTC_JrSave()`、`BOTC_ShopBuyColor()`、`BOTC_RateSubmit()`（说书人与评分者两份）、
  `BOTC_PmVisSave()`、`BOTC_NameModeSave()`、`BOTC_SwapCfgSave()`、`BOTC_CRolesSaveBank()`、
  `BOTC_CustomSaveBootOnly()`、`BOTC_CustomSaveBank()`、`BOTC_CustomClear()`、`BOTC_TellerRepAdd()`、
  `BOTC_StatsSaveTick()`、`BOTC_StatsSaveFlush()`。统一「先 `BOTC_AcctSeal()`、再 `BankSave()`」，顺序不能反：
  `bk/bq/bt/bp` 必须记录写盘**之前**的状态。`tools/tests/test_bank_audit.py` 里有守卫用例逐行检查。
- **校验时机**：只在 `BOTC_StatsSnapTake()` 里对每个真人账号做一次（不逐拍、不逐次读 bank）。
  掉线 / 已退出（`PlayerStatus == 2`）的座位不校验、不写盘。
- **判据**：S1 校验和不符（3）、S2 序号回退（3）、S3 不变式 `t == g + e + s` / 积分非负 / `0 ≤ rs ≤ rc×5`（每项 2）、
  S4 单次进场 `t` 增 > 5 或 `pt` 增 > 500（1）。`≥3` 分为 L2：只降 `vfy = 0`、写审计，**不删档、不扣积分、不回收商品、不阻断开局**；
  1～2 分为 L1：只静默记录。
- **老档收养**：没有 `acct/ver` 的档按 `ver = 0` 处理，按不变式体检后写 `ver = 1 / seq = 1 / sig`；
  不自洽只置 `acct/leg = 1` 并记一条 `adopt` 审计，之后不再重复报不变式，数据原样保留。
- **提醒口径**：进图快照发生在选板页，私聊频道是关的（`BOTC_PmOff()`），那时发消息会走公聊；
  所以只在 `BOTC_GameStartGo()` 里用 `BOTC_AcctNoteFlush()` 私聊说书人一次，**不点名、不公开、不阻断**。
- **离线审计**：`python tools/bank_audit.py <BOTCSave2.SC2Bank> [--json] [--fix] [--out 路径]`，
  纯标准库读明文 XML，输出键值 / 不变式 / 版本与序号 / 校验状态 / 异常项与建议；
  `--fix` 只做「补齐与对齐」（重算 `t`、补 `ver`、重算 `sig`、`vfy` 归 1），不动余额与权益，原档先备份为 `*.orig`。
- **能力边界**：`stats/pt` 与 `shop/color` 在本机明文可改；P0 只提高门槛并留痕，**不能根治**。
  余额与流水自洽要等 P1（`wallet` / `ledger` / `rcpt`），场次可信要等 P2；离线、编辑器、断网始终可玩。

### 4.2 场次 match 与可信门控（P2 本地部分）

在同一份 `BOTCSave2` 内新增 `match` 章节，`stats/t/g/e/s` 的语义与写入逻辑不变；
入口：`BOTC_MatchNewId()`、`BOTC_MatchSeen()`、`BOTC_MatchAppend()`、
`BOTC_AcctTrusted()`、`BOTC_TrustStatOf()`、`BOTC_TrustStat()`。

| 键 | 含义 |
| --- | --- |
| `match/mid` | 本账号最后一次入账的 match id |
| `match/n` | 已入账场次计数（只增不减，和 `stats/t` 同口径，不参与判定） |
| `match/seq` | `match` 章节写盘序号 |
| `match/rx` | 环形写指针 `0..7` |
| `match/r0..r7` | 最近 8 场：`<mid>|<序号>|<当时 t>|<阵营 0 善良 / 1 邪恶 / 2 说书人>` |

- **mid 生成**：`BOTC_StatsRecord()` 封盘时调用 `BOTC_MatchNewId()` 生成一次（局序号 + 板号 + 人数 +
  `RandomInt(1000..999999)`），同一局所有参与者共用同一个 id。只用本地可得的因子，不引入时间戳服务或网络。
- **幂等**：玩家与说书人入账前都用 `BOTC_MatchSeen()` 在最近 8 场里按前缀查重；命中即视为
  「复制存档 / 回放同一局」→ **不加场次、不发本局积分**，写一条 `dup_mid` 审计并把该账号 `acct/vfy` 降 0，
  结算结束时只私聊说书人一句「有 N 个账号的局 ID 已记过」，不点名、不阻断。
- **可信门控**：所有判定类读点统一走 helper，不得直接读 `stats/t`、`stats/s` 或未门控的 `g_statSnapT`。
  已接入：`BOTC_AnnounceGameCounts()`（萌新 <10 播报）、`BOTC_PickTellerByStats()` 与
  `BOTC_TellerLeftHandover()`（按说书人场次继任 / 交接）、`BOTC_DealLoadPlayers()`（发牌权重，
  下游含麻脸巫婆 ≥20、提线木偶 ≥10、失忆者 ≥20 与善良档位）、`BOTC_AngelNewbieInfo()`（萌新提醒）。
- **不可信判定**：`ver != 1` 或 `vfy != 1` 或 `leg == 1` 或 `sig != BOTC_AcctHash()` 时为不可信：
  `t` 退到最近自洽备份 `acct/bt`，且**不超过现值**（备份只用来「减」，不用来「加」）；
  `s` / `g` / `e` 没有自洽备份 → 保守钳到 0（不抢说书人、不升级善良档位）。
  校验和在 helper 里现算，所以判定不依赖进图快照的先后顺序。
- **只降级不阻断**：不删档、不扣积分、不回收商品、不公开点名；离线 / 编辑器 / 断网始终可玩。
- **工具**：`tools/bank_audit.py` 新增 `match` 段与「可信门控」输出（`trusted` / `trusted_t`），
  校验 `match/n <= stats/t`；`--fix` 不写 `match`，有 L2 信号时也不把 `vfy` 归 1。
- **残余风险（必须写进口径）**：没有 P1 服务端时，会算校验和的人可以自己伪造 `vfy = 1` 与自洽的 `match` 记录，
  P2 本地部分**只能保证「不可信 / 异常快照不生效」**，不能证明「这份档是真的」；
  复制他人存档、换机刷号、伪造场次仍只能靠社会层与人工审计。真正的权威账本要等地图外的服务端 / 伴生程序。
