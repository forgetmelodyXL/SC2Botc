# 角色 DSL、接入与文本规范

返回 [AGENTS.md](../../AGENTS.md)。角色编号见 [role-index.md](role-index.md)，座位/技能面板/选角 UI 见 [ui-and-sessions.md](ui-and-sessions.md)，回归项见 [regression.md](regression.md)。

## 1. 角色设计原则

- 自然语言不能直接生成 Galaxy。
- 一句话先转换为 `schema_version=2` 的受约束 JSON。
- DSL 通过校验后才能生成角色接入计划和测试清单。
- 模型不得自行补充时机、目标数量、存活限制、持续时间、胜负条件或隐藏副作用。
- 原句不明确时保留 TODO，并向用户确认，不得猜测。
- 角色草稿完成不等于实现完成；复杂能力必须人工编写并审核。

完整 DSL 字段与示例见 [ROLE_DSL.md](../ROLE_DSL.md)。

## 2. 标准流程

1. 用户提供一句话。
2. 用 `tools/botc.cmd design prompt "..."` 生成严格提示词。
3. 任意大模型只能输出 JSON DSL。
4. 运行 `tools/botc.cmd design validate`。
5. 运行 `tools/botc.cmd design compile` 生成接入计划。
6. 新建 v1 角色规格并实现角色数据。
7. 运行 `role audit`、`check`；默认不自动 `build`，明确要求构建或发布时再执行。
8. 覆盖正常、失效、边界和换位测试。

## 3. 必须明确的规则维度

- 时机：准备、被动、首夜、每夜含首夜、次夜起、白天、死亡、处决、提名、投票、换身份。
- 频率：每次、每局一次、每天一次、首次、条件触发。
- 目标：无目标、玩家、角色、玩家 + 角色、阵营、角色类型。
- 目标数量、是否存活、是否允许自己、是否允许重复、是否必须在场。
- 效果：信息、token、死亡、保护、身份变化、登记修改、投票修改、胜利条件、自定义。
- 能力效果分类：主动选人、无选人被动、持续效果、信息产出、事件触发、多次行动、复合效果。
  复合能力必须拆成每次具体效果，分别记录受影响对象、触发时机、持续时间、结算入口和失效方式；
  角色原型或阵营不能代替效果分类。
- 持续时间：立即、到黎明、到黄昏、当前夜、本局、永久。
- 来源失效：中毒、醉酒、死亡、离场、失去能力时面板和结果分别如何处理。
- 多人持有、能力借用和能力复制时的真身与能力来源。
- token id、名称、短名、作用、放置者、放置时机、移除时机、可见范围、图标和清理条件。
- 相克角色、相克文本、结算顺序、token 变化和告知对象。
- 角色介绍、身份图、夜序图、token 图和资源来源。

## 4. 夜间顺序分类

- 分类为 `rules` / `role_change` / `interference` / `kill` / `information` / `utility`。
- `rules`：开局设置、全局规则改写。示例：提丰之首、卡扎力、科学怪人、罂粟种植者。
- `role_change`：身份、阵营、认知或能力来源改变。示例：麻脸巫婆、哲学家、舞蛇人、帽匠、理发师。
- `interference`：中毒、保护、限制、强制选择及其他非直接击杀的状态干预。
  示例：投毒者、水手、旅店老板、侍臣、赌徒、僧侣、魔鬼代言人、女巫、洗脑师、驱魔人。
- `kill`：恶魔及直接造成死亡的刀人能力。示例：小恶魔、刺客、教父、造谣者。
- `information`：主要产出身份、人数、阵营或历史信息。示例：占卜师、共情者、守鸦人、送葬者、侍女。
- `utility`：无法归入以上类别但仍参与夜间结算的剩余功能位。
- 粗粒度阶段为 `rules` → `role_change` 与 `interference` 交错段 → `kill` →
  `information` 与 `utility`。官方表不是整齐六段，不得为分类整齐强行重排已实现角色。
- 按实际能力分类，不按阵营分类。爪牙的投毒、保护、限制等能力归入 `interference`；
  只有直接造成死亡的爪牙能力才归入 `kill`。
- 用户没有指定具体夜序时，先选同类现有角色作为 `anchor_role`，再按能力读取和写入依赖插入：
  - 用 `relation=before/after/near` 记录相对位置；不凭空猜具体行号。
  - 只有用户明确给出或已核对最新官方表后才填写 `first` / `other` 的具体行号。
  - 读取身份变化的角色必须排在改变者之后。
  - 提供本夜信息且会被其他角色读取的角色排在读取者之前。
- Trigger 型能力不塞进普通夜序。
- 首夜与次夜起顺序分别填写；不行动的一侧保留为空。

## 5. 白天公开能力入口

- 所有要求玩家在白天主动公开宣布的能力，统一从现有【声称】按钮进入：
  `BOTC_DeclareRender()` / `BOTC_DeclareOpen()` / `BOTC_DeclareClick()`。
- 角色在当前板子时，在 `BOTC_DeclareOpen()` 的固定入口中加入该角色；不得另做只有真实
  角色可见的专用按钮，也不得用私聊说书人代替公开宣布。
- 【声称】必须对所有存活玩家开放，让假声称、中毒者、醉酒者和真实角色看到相同入口。
  是否拥有能力、是否清醒以及最终效果，只在说书人结算层判断。
- 公开触发角色使用 `g_roleAct = 3`，不进入普通夜间顺序，不通过 `BOTC_CanWakeAt()`
  自动唤醒。
- 提交后必须公屏播报声称内容和目标；失败、假声称和失效能力不得通过界面节奏暴露真身。
- 若能力包含特殊胜利或特殊失败条件，结算应走统一胜利层，并在满足条件时立即结束游戏。
- 月之子（36）/ 呆瓜（63）的死后公开选择不走【声称】入口：死亡公开时由
  `BOTC_DeathChoiceStart()` 自动弹出技能面板，普通死亡 60 秒、暴乱第三天的被提名致死 3 秒；
  超时关面板转说书人点座位代选（`BOTC_DeathChoiceTimeout()` / `BOTC_DeathChoiceStConfirm()`）。
  中毒 / 醉酒照常弹窗与走流程，只在结算层判本次选择无效，不得静默跳过。
  认知偏差（悟道者 118 / 提线木偶 93）的认知身份是 36 / 63 时也走同一条弹窗：`BOTC_CogDeathCheck()` → `BOTC_DeathChoiceStart(..., true)`，由 `BOTC_CogDeathPick()` 只留痕，不判胜负、不击杀、不打标记；认知身份现读 `BOTC_BelievedRole()`，不另建存储。

## 6. 新角色接入清单

- 只接文字 / 元数据、不接自动化能力的角色（现有 `179` 公主、`180` 亡魂、`182` 骗人精）只写
  `g_roleName` / `g_roleTeam` / `g_roleAlign`、`g_tipAbility` 与详情页 `g_tipRoleAt` / `g_tipRoleN`：
  不写 `g_roleTag` / `g_roleTargets` / `g_roleAct`，不登记板子、随机配板、全员追忆与夜序；
  专属 token（179 的 228、182 的 229）由说书人手动放置，不自动结算。
  规格里 `timing` / `action` 只是占位值，能力效果用 `custom` +「待实现」注明，验收项只核对元数据与原文。
  扩容时注意 `g_tipAbility` / `g_tipAbilityC` / `g_tipAbilityCDone` 与 `g_tipP1At` … `g_tipAdvN`
  必须同长（当前 `183`，覆盖 `0..182`），否则详情页取值越界。
- `181` 暴乱 已接入第三天提名链：第三天【进入提名环节】时把存活爪牙改成 181（提名阶段开始时
  变身，第三夜结束 / 黎明不变身），第三天提名即死、3 秒内再次提名、超时说书人点座位代提名，
  弄臣 / 茶艺师被提名时不会死亡但仍须再次提名；所有暴乱死亡 → 善良胜，第三天入夜前仍有暴乱存活 → 邪恶胜。
  相克已补齐：驱魔人 / 旅店老板 / 僧侣 / 士兵 / 和尚「提名并处决」→ 善良胜，祖母（孙子死于处决）→ 邪恶胜，
  镇长可在【声称】面板任意时刻停止提名链，国王按死亡数获取信息，无神论者提名说书人走真实票型，
  狸猫「太子」走排在狸猫之后的独立夜序步骤，戏子（改）169 互斥；
  农夫 / 守鸦人 / 贤者 / 报丧女妖在角色列表里时才由 `BOTC_RiotSpecialSync()` 给 181 临时加一个
  「每夜* 选一名存活善良玩家（与之前每个夜晚不同）」的环节，位次由 `BOTC_NoOtherOf(181)` 现算（14）；
  狸猫 170 另由 `BOTC_AutoWakeNext()` 用 `BOTC_NightOrder(170) * 10 + 7` 插入独立步骤，位次 14 不变；
  平时仍是 0、不进夜序。打更人 / 巡察 / 原版戏子未实现，标「角色未实现，暂不适用」。
  它仍不登记板子 / 随机配板 / 全员追忆 / token，正常配板不可选；2026-12-22 起身份标记 /
  token 面板都只列当前剧本角色（原 `BOTC_GridAddRiotManual` 注入已删除），
  要验收需在自定义剧本（板号 7）里勾选 181，让它随 `g_boardRole` 正常出现；
  【赋予能力】默认同样只列剧本角色，但 2026-12-26 新增的【全部角色】分类面板（mode 65）
  按全部内置角色取数，可从那里给 181 附加能力做验收。新增角色若同样不走板池，
  必须把「是否在场」以及判胜 / 能力查询里的旧索引守卫逐处核对，不能只改 `g_roleName`。
- 先确定索引、名称、阵营、阵营倾向、认知颜色、目标类型、行动类型、夜序和首夜规则。
- 接入 `g_roleName`、`g_roleTeam`、`g_roleAlign`、`g_roleTag`。
- 新镇民同步登记 `g_roleInfoClass` 信息/能力分类：1 一次性信息 / 2 持续信息 /
  3 主动能力 / 4 死亡能力 / 6 无主动能力 / 8 一次性能力；忘记分类的镇民自动兜底为
  7 其他镇民（失忆的镇民等占位身份除外）；非镇民恒为 0。随机发牌的善良角色按场次档位
  概率分类（`BOTC_GoodCatPct`）、持续信息保底、认知偏差分层均读此表；
  不在场身份抽取（`BOTC_BluffRoll()`）不读此表，按「镇民 → 外来者 → 留空」取人。
- 接入 `g_roleTargets`、`g_roleAct`、`g_noAllFirst`、`g_noAllOther`。
  夜序表只有 `BOTC_GrimInitData()` 里那一张，同一索引只能出现一次（`role audit --all`
  会在初始化函数内出现重复赋值时直接报错）；位次有值不等于要唤醒，农夫 / 灵言师这类
  只给非唤醒节点定位，唤醒与否由 `g_roleAct` 与 `BOTC_CanWakeAt()` 决定。
- 玩家自定义角色（`301..500`）**不写** `g_noAllFirst` / `g_noAllOther`（2026-12-20 夜序改造）：
  它们的位次来自自定义剧本槽位的插入键 `nf{ID}` / `no{ID}`，运行时由 `BOTC_CustomOrdBuild()`
  重建到 `g_cOrdFirstKey` / `g_cOrdOtherKey`，`BOTC_NoFirstOf` / `BOTC_NoOtherOf` 只返回
  `base` 位次。旧的 `nm{ID}` / `ab{ID}`（夜间行动顺序 / 能力类型）已彻底删除。
  排序键统一 `base × 100 + sub`（内置 sub=50、插在前 10..49、插在后 51..90），
  自动唤醒排序分也改成 ×100，详见 [custom-night-order-plan.md](custom-night-order-plan.md)。
- 接入能力总表文本、详情页文本、关键词、身份图、夜序图和相克说明。
- 新 token 同步 `g_tokName`、`g_tokShort`、`g_tokIcon`、`g_tokRole`。
- 自定义 token 存储与槽位区间（2026-12-26 V1，仅内部改造、零行为变化）：
  `g_tokOn[50176]` 仍是 token `0..255`，新增 `g_cTokOn[50176]` 承载 `256..511`（同 `196 × 256` 布局，
  槽位 `t` = token `256 + t`）；元数据表 `g_tokName` / `g_tokShort` / `g_tokIcon` / `g_tokRole` 扩到 512，
  新增 `g_tokKind`（0 无能力 / 1 死亡 / 2 复活 / 3 醉酒·中毒合并档）与 `g_tokBindRole`（-1 = 未绑定）。
  区间常量：`0..231` 内置已用、`232..255` 内置预留、`256..447` 自定义角色 token（192 槽）、
  `448..511` 原创/DLC 预留、`512..767` 未来扩展（无存储）。新代码只走 `BOTC_TokGet` / `BOTC_TokSet`，
  区间判定用 `BOTC_TokIsBuiltinUsed` / `BOTC_TokIsBuiltinReserve` / `BOTC_TokIsCustomSlot` /
  `BOTC_TokIsDlcSlot` / `BOTC_TokIsFutureSlot` / `BOTC_TokIdValid`；清理 / 重置 / 换座已挂第二块，
  本版不新增 UI、不改 `BOTC_TokHidden` 的 `0..255` 口径。
- 自定义 token 定义与持久化（2026-12-26 V2，只存不用、零行为变化）：
  每名自定义角色（`301..500`）最多 `c_tokPerRole = 3` 枚，定义存 `g_cTokDefName` / `g_cTokDefShort` /
  `g_cTokDefKind`（下标 = 角色 ID × 3 + 序号）与 `g_cTokDefN`（0..3）；空名行视为未启用。
  Bank 键走角色库章节 `croles`：`tk{ID}` 数量、`tkn{ID}_{i}` 名称、`tks{ID}_{i}` 短名、
  `tkk{ID}_{i}` 能力（0 无 / 1 死亡 / 2 复活 / 3 醉酒·中毒）；无键 = 没有 token，数量与能力越界钳到合法范围，
  空角色（角色名 `""`）保存时连 `tk*` 键一起删。读写统一走 `BOTC_CustomTokKeySave()` /
  `BOTC_CustomTokKeyLoad()` / `BOTC_CustomTokKeyClear()`，由 `BOTC_CRolesSaveBank()` / `BOTC_CRolesLoadBank()` 调用。
- 分配（2026-12-26 V2）：`BOTC_CustomTokSync()` 幂等——只有板 7 且 `g_boardRole[7]` 里有该自定义角色时，
  才按剧本顺序把每枚 token 分到 `256..447`（`g_cTokAlloc` / `g_cTokN`，池容量 `c_tokCustomSlots = 192`），
  `g_tokRole` / `g_tokBindRole` 填角色 ID、`g_tokIcon` 取 `BOTC_IconName(角色)`、`g_tokKind` 取定义能力档；
  超出 192 槽按顺序截断并私聊说书人一次。分配结果没变时完全不动（保住宿位标记），变了才由
  `BOTC_CustomTokRelease()` 清空重建。板 7 之外一律 `g_cTokN == 0`。V2 本身**不放置、不显示、不判定**：
  `g_tokKind` 只存不用，`BOTC_SeatDead` / `BOTC_PendingRevive` / `BOTC_TokIsImpairTok` 均未接入。
- 自定义 token 死亡自动化（2026-12-26 V4，只接 kind 1）：放置后与内置死亡 token 同权 ——
  夜间放置只登记待公布（`g_deadPending`），天亮进入死亡队列统一公开一次（红叉 + 死讯 + 记录）；
  白天放置当场公开；当夜不再被【唤醒下一个】列出（`act == 4` 的死亡触发能力仍唤醒）。
  死因归因（2026-12-27 口径）看 token 绑定的自定义角色（`BOTC_CustomTokBoundDemon()`）：
  绑定角色阵营 = 恶魔（3）→ `byDemon = 1`，按「恶魔能力造成」记，报丧女妖 / 贤者 / 唱诗男孩 / 祖母
  这些现有恶魔击杀派生照常触发；非恶魔绑定 → `byDemon = 0`，它们一律不触发。
  `g_deadType` 固定 `-1`，不写 `g_deathTok` / `g_deathN` / `g_roleDeathTok`，也不写「死于今日（僵怖 / 教父）」标记，
  所以内置「小恶魔那一刀」闸门（`g_deathImp[g_deadType]`）永远不会为自定义死亡打开。
  【硬约束】自定义角色没有「小恶魔传位」和「僵怖假死」能力：即使 `byDemon = 1` 也不传位、不进假死，
  本路径不调 `BOTC_ZombuulFake()` / `BOTC_DemonGoneCheck()`。
  保护只放行僧侣（9）与士兵（11），且只在 `byDemon = 1` 时生效（挡住即撤标、不落死亡）；
  镇长（12）替死走 `BOTC_MayorTakeOver()`，挂起状态存 `g_mayorAskCTok`，答【是】把同一枚标记转移给替死者。
  入口统一走 `BOTC_TokCustomToggle()` → `BOTC_CustomTokApply()`（按 `BOTC_TokKindOf` 分派），
  落账 `BOTC_CustomDeathTokApply()`，清死 `BOTC_CustomDeathTokClear()`；判定收口在
  `BOTC_SeatHasCustomDeathTok()`（`BOTC_SeatDead()` 末尾 + 天亮队列 ③ 兜底扫描），
  死亡标记互斥由 `BOTC_DeathTokClearOthers()` 扩到两块存储，`BOTC_IsDeathTok()` 认 `c_tokKindDeath`。
  来源标记 `g_deadByCTok[14]` 记录「这次死亡是自定义死亡 token 记下的」：`BOTC_ClearDeath()`、
  内置死亡 token 重新落账（`BOTC_SyncDeathFromTokCore()`）与分配释放（`BOTC_CustomTokRelease()`，
  仅局中）都会把它清回并连带撤死，避免留下没有标记支撑的死讯。kind 0 / 2 / 3 在 V4 仍然只写标记。
- 自定义 token 复活自动化（2026-12-26 V5，只接 kind 2）：与内置 `42 / 43 / 113` 同权 ——
  `BOTC_PendingRevive()` 追加 `BOTC_SeatHasCustomReviveTok()`，所以放置的当夜按内部存活处理
  （可被唤醒、可被选为目标、不计入胜负死亡数）；天亮队列 ② 把「已公开死亡 + 复活标记」排队，
  `BOTC_DawnRevealCore(kind 1)` 复活时与 42 / 43 / 113 一起清掉自定义复活标记，只播一次、只恢复一次能力；
  队列 ① 对「挂着复活标记但他没死」的座位静默撤标（不播报、不写说书人私聊，比内置 42 / 43 / 113 更安静）；
  白天给已公开死亡的座位放 kind 2 → 立即复活，复用 `BOTC_DeathToggle(格, 0, 0, -1)` 的既有收口。
  入口仍是 `BOTC_TokCustomToggle()`：`on && BOTC_TokKindOf(t) == c_tokKindRevive` 时调 `BOTC_CustomReviveApply()`，
  撤销只撤标记、不改生死。复活状态只存在 `g_cTokOn`，不新增记账数组，所以撤标 / 换局 / 换板 /
  角色变化（分配释放）时标记清掉即等于没有复活状态。与自定义死亡 token 同座的先后语义沿用队列 ① ② ③：
  已公开死亡 → 复活优先（③ 的 pending 被 `BOTC_ClearDeath()` 清掉，不重复播报）；
  还没公开死亡 → ① 先撤复活标记，③ 照常公布死亡，V4 链路不受影响。kind 0 / 3 仍然只写标记（醉酒中毒留 V6）。
- 自定义 token 醉酒中毒自动化（2026-12-26 V6，只接 kind 3 合并档）：方案 D3 已拍板「醉酒 / 中毒」合并为一档 ——
  同一枚 token 同时算中毒与醉酒，与内置 `230`「中毒（通用）」/ `231`「醉酒（通用）」以及手动 `7`「中毒」同权。
  不新写任何结算，只把自定义块接进既有四个收口：`BOTC_TokIsImpairTok()`（`BOTC_TokCustomImpairOn()` 判
  `t >= c_tokCustomMin` + `c_tokKindImpair`）、`BOTC_SeatHasImpairMark()`、`BOTC_SeatIsDrunkRaw()`、
  `BOTC_SeatIsPoisonedOther()`（僧侣保护分支与普通分支各一处；不进 `BOTC_HarmTokFromDemon()`，所以不算恶魔造成、
  僧侣也不挡，与手动 `7` 同权）。因此 `BOTC_SeatIsDrunk()` / `BOTC_SeatIsPoisoned()` / `BOTC_SeatImpaired()` /
  `BOTC_AbilityWorks()` 全部自动生效，`0..255` 内置槽的 `g_tokKind` 恒为 0，`230 / 231` 的名单与行为一行未改。
  放置入口 `BOTC_TokCustomToggle()` 在 `BOTC_TokSet()` 之前拦「打上」：`BOTC_AtheistBlockTokAdd()` 仅对在场存活的
  无神论者生效（有存活恶魔时不拦），`BOTC_AtheistImpairNotice(seat, 2, t)` 与手动毒醉同一句提示；撤掉照常放行。
  该拦截函数里「已经亮着 = 这次点的是撤掉」的判定改用 `BOTC_TokGet()`，否则 `256+` 会按 256 步长读到隔壁座位那一行。
  毒醉状态只存在 `g_cTokOn`，不新增记账数组：撤标当拍恢复，换局 / 换板 / 角色变化（`BOTC_CustomTokRelease()`）
  清掉标记即等于没有毒醉。哲学家同步（`BOTC_PhiloDrunkSync()`）只维护 token 90、不读写自定义块，不会被误清；
  哲学家本人被自定义毒醉弄失效时，`BOTC_PhiloDrunkTargetFor()` 走 `BOTC_SeatImpairedRaw()` 自然不再给他选的角挂醉酒。
- 自定义剧本（板 7）的通用毒醉：token 230「中毒（通用）」/ 231「醉酒（通用）」，
  `g_tokRole = -1`、空图标（只显示文字），说书人可放在任意座位；面板 / 魔典 / 圆桌
  统一按 `g_board == 7` 放行（`BOTC_TokVisibleFor` / `BOTC_TokHidden` / `BOTC_IsHiddenTok`），
  生效判定接入 `BOTC_TokIsImpairTok` / `BOTC_SeatIsPoisonedOther` / `BOTC_SeatIsDrunkRaw`，
  换板子 / 换局由 `BOTC_GrimClearAllRows()` 清空。
- 认知偏差整包现在有 5 类：酒鬼 14（token 8）、疯子 38（49）、提线木偶 93（118）、悟道者 118（140）、
  隐士 174（179）。`BOTC_CogTokOf()` / `BOTC_PutCogCover()` 负责换身份时整包跟走，
  新增一类必须同时接入这两个函数，并补 `BOTC_TokHidden` / `BOTC_IsHiddenTok` 的显示口径。
  179 必须登记名字：`BOTC_TokHidden` 按「空名 = 空槽」把整枚 token 藏掉，不登记就魔典和圆桌都看不到。
- 借来的疯子只有「首夜就拿到」的哲学家才进首夜链（2026-12-27）：`BOTC_IsLunatic()` 为真还不够，
  `BOTC_LunBiasSeatOk()` 还要求不是食人族（`g_cannLun` / 旧标记 97）、且 `g_seatFirstNight[seat] <= 1`；
  食人族与之后某一夜才借到疯子的座位不进假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王，也不收不在场身份，
  夜间疯子行动（选目标、`BOTC_LunaticPickNotify()` 私聊恶魔）保留。借来的那名座位真身是恶魔（team 3），
  所以恶魔身份通知要排掉本人（`BOTC_LunInfoDemonsExcept()`），假爪牙信息仍按 `BOTC_LunInfoMinionSeat()` 只发真爪牙。
- 认知皮互斥（2026-12-24）：酒鬼 / 提线木偶不能以为自己是悟道者（118 是镇民，阵营过滤挡不住），
  悟道者不能以为自己是酒鬼 / 疯子，也不能以为自己是「剧本含酒鬼 / 疯子时的隐士 174」；
  隐士的酒鬼 / 疯子认知（`BOTC_PickCogAllowed` 的 k = 4 / 5、模式 16 的 kind = 174 / 175）同样不能再套 118。
  统一入口是 `BOTC_PickCogAllowed()`（局中即时校验）、`BOTC_CogTokenPlaceErr()`
  （【游戏正式开始】统一校验五类，含「是隐士」179）与
  `BOTC_PickModeRoleAllowed()` 的模式 9 / 16 / 26；2026-12-26 起配板 / 摆位阶段不拦截
  这五类 token 的放置，新开认知皮入口必须接入同一套判定。
- 食人族 97「是食人族」已弃用：没有自动放置点，实际行为走 206「饱餐」+ 178「中毒（食人族）」；
  槽位与读取逻辑保留，仅供旧存档兼容和说书人手动使用，不要删除，也不要再新增自动放置。
- 新 token 必须覆盖放置、移除、跨日、死亡、换位、第二局和全观察者行清理。
- 每个 token 必须在角色 DSL 中登记 id、名称、短名、作用、放置时机、移除时机、
  可见性、图标和清理条件。
- 新死亡类型必须同步注册 `g_deathTok`、`g_deathKind`、`g_deathByDemon`、`g_deathImp` 并更新 `g_deathN`；
  专属死亡 token 同时接入 `g_roleDeathTok`。
- 接入固定板子、自定义池和全员追忆归属。
- 主动能力接入 `BOTC_SkillOpen()`、`BOTC_SkillRender()`、`BOTC_SkillConfirm()`。
- 角色选择接入 `BOTC_PickChoose()` 和 `g_pickSlotRole` 快照。
- 说书人【赋予能力】（`g_pickMode=34`）默认读取当前板子的角色池；角色在板子上就必须能选到。
  2026-12-26 起这一面底部多一枚【全部角色】，切到模式 65 的全角色分类面板，可赋予任意内置角色
  （`BOTC_GrantRolePickable()`：内置 0..300、排除 143..146 占位与传奇 / 奇遇、未分配编号不列）；
  自定义角色（301..500）没有自动化能力，选中时只给提示、不能赋予。
- 被动、触发和胜率效果必须走能力层，不得只匹配真实角色索引。
- 新角色规格必须写明能力效果分类和每个复合效果的独立结算方式；经典互动案例只作为验收用例，
  不得替代通用效果分类。
- 完成后检查多面板并发、玩家本地显隐、说书人真值、换说书人、第二局残留。
- 新增或调整索引时，同时核对 [role-index.md](role-index.md) 中记录的实际表长、扫描上限和特殊身份归属，不套用统一的“173/174”旧结论。

## 7. 说书人保留工具

- `BOTC_DevPlayer()` 固定关闭；不得用开发玩家替代正式座位权限。
- 【赋予能力】和【发送特定信息】是保留的说书人工具。
- 角色选择网格、技能目标网格、唤醒面板和玩家显隐的具体约束见 [ui-and-sessions.md](ui-and-sessions.md)。

## 8. 文本规范

- 玩家私聊信息统一为绿色 `【信息】你得知...。`
- 只给规则要求的已知内容，不擅自补充阵营或身份结论。
- 座位写成 `[编号] + 战网名`。
- 并列座位或角色统一用半角英文逗号 `,`，不得混用 `、` 或中文逗号。
- 单角色信息写成 `【信息】你得知<角色>。`
- 公共声称和公开技能使用 `【角色名】X ...`
- 没有角色来源的死亡只用 `【死亡】`。
- `【处决】`和`【复活】`保留各自前缀。
- 技能面板标题只写“选择一名玩家 / 两名玩家 / 三名玩家 / 一个角色”。
- 标题不得出现角色名、括号解释或可据此推断身份的注释。
- 能力总表写简明玩法文本；详情页按「角色能力 / 角色简介 / 规则细节」组织。
- 中文长文本按完整字符断行，禁止按 UTF-8 字节截断。
- 座位名继续使用 `BOTC_NameStr()`，不要手拼颜色和战网名。
- 玩家情报统一走 `BOTC_InfoSend(格, 正文, 来源前缀)`：正文由
  `BOTC_InfoRoleLine()` / `BOTC_InfoSeatLine()` / `BOTC_InfoSeatRoleLine()` /
  `BOTC_InfoSeatPairLine()` / `BOTC_InfoNumLine()` / `BOTC_InfoRoleChangeLine()` /
  `BOTC_InfoAlignLine()` 产出，不在调用点手拼；`来源前缀` 非空时由它补一条说书人回执，
  非空值保留各角色前缀（如 `麻脸巫婆`、`蛊雕`），已有回执的调用点传空串。
- 只报编号的能力用 `BOTC_SeatNum()` 取「几号」，不要手算 `g_lab + g_nameNumShift`。
- 阵营转变只走 `BOTC_TellAlignChange()`；身份转变只走 `BOTC_ChangeRoleMsg()`。
- 玩家文本不得出现中毒、醉酒等内部状态（如「（永久中毒）」），这些只写进说书人回执。
- HTML 颜色使用 Galaxy 支持的 `<c val="RRGGBB">...</c>`。
- 【自定义角色名 · 双色逐字渐变】（用户 2026-12-27）：自定义角色名允许写
  `<c val="AAAAAA-BBBBBB">文字</c>`（两个 6 位十六进制色号，起始色 → 结束色），
  这个写法**只对自定义角色名生效**，玩家名、商店介绍名、自定义 token 名的既有校验不动。
  - 原始串照旧存 `g_roleName`，由 `BOTC_CRolesSaveBank()` 原样写进 Bank（键 `n{角色ID}`）；
    编辑器用 `BOTC_CMgrEditRefresh()` 把 `g_roleName` 原文回填输入框，不得烘焙成展开后的标签。
  - 显示统一走 `BOTC_RoleNameStyled(r)`（`BOTC_RoleNameStyledBuild()` 是纯函数）：
    按 `BOTC_TextUnitEnd()` 逐字展开成 `<c val="RRGGBB">字</c>`，1 个字用起始色，
    N 个字按 `i/(N-1)` 线性插值，末字正好是结束色；颜色串复用 `BOTC_IntroRgbHex()`。
  - 只认「整串正好是一个双色标签」：不是两个 6 位 hex、缺 `</c>`、正文为空、
    正文含 `<` / `>` / `@`、闭合后还有内容，一律**原样返回**，不静默截断、不猜半个标签。
  - 原始名比较、Bank 键、`BOTC_CMgrNameDup()` 查重、关键词表 `g_kwName` /
    `BOTC_KwMarkupSafe()` 的语义一行未改，仍只读 `g_roleName`。
  - 展开结果缓存在 `g_roleNameDisp`，由 `BOTC_RoleNameDispRebuild()` 在
    `BOTC_KwCustomRebuild()` 内同一批时机重建（改名 / 换阵营 / 角色库读档 / 新建 / 删除 / 重排）；
    缓存未建好时访问器回退 `g_roleName`，渲染路径不拼字符串。
  - 已替换的显示点：所有玩家可见文案与控件——角色介绍、能力总表、夜序面板与夜序预览、
    选角网格、技能网格、魔典、声称标签与声称播报（`BOTC_CustomClaimLabel`）、
    自定义剧本网格 / 编辑器列表、夜间唤醒与多重能力面板、夜间信息与结果行
    （`BOTC_InfoRoleLine` / `BOTC_InfoSeatRoleLine` / `BOTC_InfoSeatBecameLine`）、
    身份转变通报（`BOTC_TransitionRoleName` / `BOTC_ChangeRoleMsg`）、
    私聊与说书人提示（`BOTC_PmStore` / `BOTC_Notice` 系）、公聊播报，
    以及聊天与频道（`BOTC_RoleHtml`，外层队伍色只包一层，不要重复套样式）。
  - 回归守卫：`tools/tests/test_custom_role_gradient_messages.py` 枚举玩家可见消息函数，
    要求脚本里任何读取 `g_roleName[..]` 的行都命中内部逻辑白名单（赋值、比较、Bank、
    关键词表、查重、编辑器回显、token 搜索、数据载荷、访问器自身）。新增代码再直接拼
    原始角色名会直接失败。
  - 回归脚本：`tools/tests/test_custom_role_gradient.py`。
