# 更新日志

本文件记录面向玩家和说书人的主要变化；内部实现约定见 [AGENTS.md](AGENTS.md)。

## 2026-12-29

### 修复
- 【配板阶段改身份 · 真身 / 阵营 / 夜序立即按新角色结算】用户报「8 号初始是占卜师（5），开局前手动改成疯子（38）并设了认知偏差与假爪牙，首夜却仍按占卜师首夜位次 58 醒来（疯子首夜是 15），假爪牙又确实按疯子发了」。根因是 `BOTC_SetSeatRole()` 里「换身份 = 原角色离场」的整段清理（认知 token 8 / 13 / 49 / 70 / 97 / 118 / 123 / 140 / 179、隐士引用、食人族吃到的疯子、疯子假能力、借来的能力）被 `g_started` 挡住，与审计 P0-1 同一处闸门：正式开局前改身份只改写 `g_mark`，旧身份的能力层留在座位上；`BOTC_LunFakeNightOrder()` 又只认 `g_lunFakeAbilTo`、不看座位还是不是疯子，于是同一夜既按疯子（15）醒一次、也按旧占卜师的假能力（58）额外醒一次。现在新增 `BOTC_IdentityLayerClear()` 统一收回这批跟着身份走的层，`BOTC_SetSeatRole()` 在配板阶段（`!g_started`）改身份时也会调用，并在改写 `g_mark` 之前完成；`BOTC_LunFakeNightOrder()` 增加「座位已不是疯子就不再按假能力唤醒」的守卫兜底。认知偏差改动仍由模式 62 在清理之后写入「以为的角色」+ 49，与新身份保持一致。新增 `tools/tests/test_pregame_identity_night_order.py`（15 条：配板阶段占卜师→疯子后首夜位次 15、真身 38 / 阵营 1、认知层只剩 49 且魔典写所选恶魔、旧酒鬼 / 悟道者 / 隐士 token 与隐士引用被清、旧疯子假能力与借来的能力被收回、改回占卜师立即回到 58、守卫对非疯子座位不唤醒 / 对真疯子与 49 仍生效、接线与夜序表源守卫）。同步 `docs/agents/function-navigation.md` 与 AGENTS.md 统计行。本轮未 build、未实机。
- 【月之子（36）· 白天选人不再当场致死，死亡推迟到下一个夜晚】用户报「月之子夜里死亡，次日天亮公布死讯时公开选人，被选目标当场就死，应到下一个夜晚才死」。现在 `BOTC_MoonChildDeclare()` 在白天只写记账并私聊说书人、给玩家提示「不会当场死亡，到下一个夜晚按正常死亡流程（含保护 / 免死判定）结算」，不再有任何击杀动作；新增 `g_moonPickNight` 记下这次选择约定的结算夜（选人当天 `g_nightNum + 1`），`BOTC_MoonChildResolve()` 在 `BOTC_NightGo()` 的「夜里 → 白天」分支、天亮公布死亡之前结算，`g_moonPickNight[q] > g_nightNum` 时整段跳过并保留待结算记录，保证必须跨过一个完整夜晚。结算仍走 `BOTC_DeathBlocker()`（僧侣 / 士兵 / 旅店老板 / 弄臣 `BOTC_FoolSave()` 等保护与免死）→ `BOTC_MarkDeathQuietSrc(v, 1, 0, 36)`，认知偏差目标仍走 `BOTC_JudgeAsk(12)`，目标在结算前已经死亡或离场则跳过并提示。面板新增【取消】口径：`BOTC_SkillCancel()` 对月之子死亡选择调用新增的 `BOTC_DeathChoiceCancel()`，清掉 `g_moonBy` / `g_moonPick` / `g_moonPickNight` 与选择状态，这一次不选、下一夜也不击杀（只接月之子，呆瓜等其它死亡选择仍保持原有强制口径）。`g_moonPickNight` 与 `g_moonPick` 一样按格随人走：换座对调，复活、`BOTC_ResetGameVars()`、`BOTC_Deal()` 新局清零。新增 `tools/tests/test_moonchild_night_death.py`（18 条：选人当场不击杀、选人日不结算且保留记录、下一夜按夜间死亡流程结算、善良 / 邪恶判定、保护拦截、弄臣免死消耗、认知偏差问说书人、莽夫按选人当刻阵营、目标已死或离场跳过、取消后下一夜不致死、天亮结算接线与门槛顺序、`[14]` 座位数组换座 / 重置），并同步 `tools/tests/test_graduation_claim_manual.py` 的旧「今晚结算」断言与作用域。同步 `docs/agents/game-flow.md` 与 AGENTS.md 统计行。本轮未 build、未实机。

## 2026-12-28

### 新功能
- 【自定义角色名 · 双色渐变铺开到全部玩家可见文案】在 12-27 界面显示点的基础上，把公聊播报、私聊信息、夜间信息与结果、身份转变通报、角色声称、说书人可见提示等约 300 处文案里的角色名统一改走 `BOTC_RoleNameStyled()`：带 `<c val="AAAAAA-BBBBBB">文字</c>` 的自定义角色名在这些文本里同样逐字渐变，不再露出原始双色标签。
  - 【显示点】覆盖 `BOTC_InfoRoleLine` / `BOTC_InfoSeatRoleLine` / `BOTC_InfoSeatBecameLine`（夜间信息与结果）、`BOTC_TransitionRoleName` / `BOTC_ChangeRoleMsg`（身份转变与私聊通报）、`BOTC_SeatRoleStr`（说书人魔典座位名）、`BOTC_CustomClaimLabel`（声称标签）、`BOTC_WakeListHint` / `BOTC_WakeRender`（夜间唤醒提示）、`BOTC_PmStore` / `BOTC_Notice` 系文案、`BOTC_DeclareOpen` / `BOTC_GuessRoleResolve`（公聊声称与猜测结算）、麻脸巫婆 / 炼金术士 / 召唤师 / 入殓师 / 瘟疫医生等角色面板与结算文案，共 121 个函数 314 行。
  - 【聊天不重复套样式】聊天与频道仍只由 `BOTC_RoleHtml()` 包一层阵营色，调用点不再二次包显示串；逐字标签各自闭合，队伍色在每字之后恢复。
  - 【原始串保留】内部比较、Bank 键、查重、关键词表 `g_kwName` / `BOTC_KwMarkupSafe`、token 搜索、角色编辑器回显仍只读 `g_roleName`，语义一行未改；非法双色格式在每条消息里继续原样透传，不截断。
  - 【测试】新增 `tools/tests/test_custom_role_gradient_messages.py`（14 条：夜间信息行、公聊播报行、私聊同阵营 / 跨阵营通报、说书人座位名与「酒鬼」后缀、声称标签、五条路径的可见宽度不变、逐字标签 0 宽、非法格式原样、静态守卫）。静态守卫枚举玩家可见消息函数，要求脚本里任何读取 `g_roleName[..]` 的行都命中内部逻辑白名单（赋值、比较、Bank、关键词表、查重、编辑器回显、token 搜索、数据载荷、访问器自身），后续新增代码再直接拼原始角色名会直接失败。
  - 【测试基建】`tools/tests/galaxy_lite.py` 增加按名字生效的默认替身注册点：沙箱未显式提供 `BOTC_RoleNameStyled` 时按 `g_roleName` 原样返回，避免几十个既有用例重复写替身；真实展开仍由两个 gradient 用例覆盖，显式提供优先。
  - 同步 `docs/agents/roles.md`、`docs/agents/ui-and-sessions.md` 与 AGENTS.md 统计行。本轮未 build、未实机。

### 行为变更
- 【赏金猎人（90）· 配板不再自动转，改到首夜黄昏由说书人选】配板收尾不再自动随机把一名镇民转为邪恶：`BOTC_SetupAdjustRun()` 不再调用 `BOTC_BountySetupEvil()`，随机加权挑人函数 `BOTC_BountyPickEvilSeat()` 与自动转化函数一并删除；`BOTC_StartCompCheck()` 第 ⑰ 条也不再要求开局前已有「邪恶」15，避免每局赏金猎人都误报。游戏正式开始后的首个夜晚黄昏，在革命者（178）/ 天使（177）这些传奇角色行动之后，由 `BOTC_FirstNightDuskBegin()` / `BOTC_AutoWakeNext()` 调用新增的 `BOTC_BountyFirstDuskBegin()`：赏金猎人在场且尚未转化、不是卡扎力 / 无神论局、且至少有一名其他存活镇民时，用 `BOTC_ManualDeathOpen(赏金猎人座位, 90)` 打开单目标面板，由说书人点选；确认后 `BOTC_MdAskConfirm()` 挂「邪恶」15、清「善良」14，`BOTC_TellAlignChange()` 当场私聊告知本人，说书人侧写「来源：赏金猎人」并追加 `BOTC_PeriodRecord()`。点【取消】由 `BOTC_MdAskCancel()` 收口；取消 / 没有合法目标 / 非赏金局 / 相克 / 无神论都只给明确提示，不自动随机。只触发一次（`g_bountyDuskDone`），面板开着时【唤醒下一个】被 `g_mdAsk` 拦住；换局由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 复位。失忆者 / 哲学家借到赏金猎人能力时改为确认后当场私聊（不再依赖首夜提醒步骤）。新增 `tools/tests/test_bounty_first_dusk.py`（15 条），并同步 `test_amnesiac_actor_bounty.py`、`test_deal_comp_consistency.py`、`test_deal_hint_residue.py`、`test_fanyun_fuyu_board.py`、`test_wraith_180.py`、`test_start_comp_remind.py`、`test_tools.py` 与 `roles/role_090_bounty_hunter.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`AGENTS.md` 统计行。本轮未 build、未实机。
- 【圣洁之魂（89）· 不再拦说书人手动改邪恶身份】局内带圣洁之魂时，说书人把多个座位改成邪恶会被「邪恶玩家已达上限」挡下。现在取消这三条手动入口的名额判定：身份面板的「邪恶」勾选（`BOTC_PickAlignToggle`）、选角 / 勾选后写回「邪恶(15)」（`BOTC_PickApplyAlign`）、魔典上手动打「邪恶(15)」token（`BOTC_TokToggleAt`），说书人可以把任意多个座位自由改成邪恶，不再弹「【圣洁之魂】邪恶玩家已达上限，不能再把玩家转为邪恶。」。`BOTC_HolySoulBlocks()` 本身保留，只留给角色能力的自动转邪：灵言师（85）、狐媚娘、莽夫、召唤师（150）、食人魔、赏金猎人（90）、异教领袖、逆臣、方古，以及革命者（178）共同转邪；107「禁止邪恶」标记自动发放（`BOTC_HolySoulMarkSync`）、初始邪恶基线（`BOTC_HolySoulBaseEvil`）与配板检测 ⑯（`BOTC_CompEvilCap` / `BOTC_CompEvilNow`）一行未改。新增 `tools/tests/test_holy_soul_base_evil.py` 的 `ManualStorytellerEditTests`（4 条：三条手动入口不再调用守卫、十一个角色能力入口仍保留守卫），同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `roles/role_089_spirit_of_ivory.json`。本轮未 build、未实机。

### 修复
- 【数字题越界 · 不再静默改成 9 号座位】`BOTC_ManInfoOk()` 通用数字题路径末尾原来在 `n > 12` 时直接 `n = 9`，说书人填 13 会被悄悄按 9 号座位发出去。现在删掉这条兜底，改成越界一律留在面板里用 `BOTC_NoticeSub()` 提示重填，不发送、不落账；空值与负数也从静默 `return` 改为明确提示。计数题（厨师 3 / 共情者 4 / 侍女 24 / 钟表匠 47 / 数学家 50 / 神谕者 53 / 杂耍艺人 58）的 0 与各自上限保持原样，女祭司（125）的 1~12 座位分支一字未改。新增 `tools/tests/test_maninfo_range_guard.py`（11 条：13 拒绝且不按 9 发出、12 正常发送、座位题 0 / 负数拒绝、计数题 0 仍合法、负数拒绝、女祭司 1~12 分支与提示定位、全脚本无 `n = 9` 兜底），并为 `tools/tests/galaxy_lite.py` 补上 `bool[N] name;` 定长局部数组支持。同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 AGENTS.md 统计行。本轮未 build、未实机。
- 【传位 · 读不到恶魔记录不再默认小恶魔】`BOTC_PromoteTo()` 原来在 `g_demonKind` 不是合法恶魔时静默改成 `21`（小恶魔），红唇女郎接位 / 说书人传位在死亡记录缺失的边界会凭空造出小恶魔。现在改为：记录合法（含 `301..500` / `501..1000` 自定义与 DLC 恶魔）时原样继承，路径不变；读不到记录时由新增的 `BOTC_PromoteDemonAsk()` 打开说书人专用选择面板（身份网格模式 66，`g_pickTeam = 3` 且 `BOTC_PickModeRoleAllowed()` 只列当前剧本 `BOTC_RoleInScript()` 的合法恶魔），选中后写回 `g_demonKind` 并继续调用 `BOTC_PromoteTo()`，角色标记、能力与夜序仍由 `BOTC_SetSeatRole()` / `BOTC_SeatStateSync()` 统一重算。点【取消】走 `BOTC_PromoteDemonCancel()`：不默认 `21`，保留 `g_promDemonAsk` / `g_promDemonSeat` 并重新打开传位面板便于重试；当前剧本没有任何合法恶魔时同样只私聊说书人明确提示并保持待处理。红唇女郎接位的「是恶魔」token 13 / 炼金借用清理也推迟到选择完成后由 `BOTC_ScarletPromoteTail()` 补做，取消时不会提前打标。`BOTC_PromoteTo()` 改为返回 bool，传位面板与【魔典】改成小恶魔两条入口只在真正完成时收起面板 / 播报「已传位」，避免待处理时误报成功。新增 `tools/tests/test_promote_demon_choice.py`（19 条：有效记录不弹选择、无效记录弹选择、选择后角色 / 能力 / 夜序、取消不默认 21、无合法恶魔提示、模式 66 / 取消 / 红唇收尾接线），并同步 `tools/tests/test_custom_role_scope.py` 的旧「回退 21」断言。同步 `docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/function-navigation.md` 与 AGENTS.md 统计行。本轮未 build、未实机。
- 【无神论局 · 善良角色可以不唯一】无神论局在「剧本里的善良角色都已经发出去」时，配板收尾 `BOTC_PickBoardGood()` 返回 -1、`BOTC_SetupAdjustRun()` 的清理循环因此留下一格爪牙 / 恶魔座位（无神论局本应 0 邪恶）。现在 `BOTC_PickBoardGood(bool allowDup)` 改成两段式：先返回剧本里还没发出去的善良角色，找不到时才返回已发出的善良角色（`allowDup = true`，只有 `BOTC_SetupAdjustRun()` 的无神论分支传 true），因此无神论局会重复善良角色、但不再残留爪牙 / 恶魔座位。`BOTC_DealRoleSingleton()`（83 无神论者、73 失忆者、93 提线木偶、72 / 135 / 150 / 160 这些带全局设置状态的角色）任何情况下都不参与替换；非无神论局传 false，仍然只认不在场的善良角色、找不到返回 -1，唯一性与旧行为完全一致。剧本里一个能用的善良角色都没有（只剩邪恶角色或唯一角色）时不再静默留邪恶座位，改为私聊说书人点名该格「没有可替换的善良角色，请在魔典上手动改成善良身份」，开局提醒的「无神论者在场时不能有邪恶角色」照旧会列出这一格。新增 `tools/tests/test_atheist_duplicate_good.py`（12 条：优先未使用、无神论允许重复、非无神论仍唯一、唯一角色不兜底、邪恶角色不返回、无邪恶残留、只有一个善良角色时重复、非无神论座位不动、没有可用善良角色时告知说书人、调用点与顺序），同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 AGENTS.md 统计行。本轮未 build、未实机。

## 2026-12-27

### 新功能
- 【自定义角色名 · 双色逐字渐变】自定义角色名现在可以写 `<c val="AAAAAA-BBBBBB">文字</c>`（两个 6 位十六进制色号），角色名在界面上按起始色 → 结束色逐字渐变显示：1 个字用起始色，N 个字按 `i/(N-1)` 线性插值，末字正好是结束色。这个写法只对自定义角色名生效，玩家名、商店介绍名、自定义 token 名的既有校验一行未改。
  - 【原始串保留】原始名照旧存 `g_roleName` 并由 `BOTC_CRolesSaveBank()` 原样写入 Bank（键 `n{角色ID}`），角色编辑器重新打开显示的还是原文，不会烘焙成展开后的标签；原始名比较、Bank 键、`BOTC_CMgrNameDup()` 查重、关键词表 `g_kwName` / `BOTC_KwMarkupSafe()` 语义不变。
  - 【显示访问器】新增 `BOTC_RoleNameStyled(r)`（纯函数 `BOTC_RoleNameStyledBuild()`）：按 `BOTC_TextUnitEnd()` 逐字展开成 `<c val="RRGGBB">字</c>`，颜色串复用 `BOTC_IntroRgbHex()`。没有该标签时原样返回；格式不合法（不是两个 6 位 hex、缺 `</c>`、正文为空、正文含 `<` / `>` / `@`、闭合后还有内容）一律原样返回，不静默截断。
  - 【缓存】展开结果缓存在 `g_roleNameDisp`，由 `BOTC_RoleNameDispRebuild()` 在 `BOTC_KwCustomRebuild()` 内同一批时机重建（改名 / 换阵营 / 角色库读档 / 新建 / 删除 / 重排）；缓存未建好时回退原始名，渲染路径只读缓存，不每帧拼字符串。
  - 【显示点】角色介绍（`g_tipName`）、能力总表、夜序面板与夜序预览、选角网格、技能网格「选择角色」、魔典、声称面板（自定义声称标签）、自定义剧本网格 / 编辑器列表、夜间唤醒与多重能力面板、麻脸巫婆确认框、赐予能力按钮、自定义 token 编辑框标题都改走该访问器；聊天与频道仍走 `BOTC_RoleHtml()`，外层阵营色包住逐字标签，标签闭合后自动恢复、不掉色。播报 / 私聊文案里的角色名当时仍按原始名拼接，已于 12-28 一并铺开。
  - 【宽度】每个逐字标签在 `BOTC_TextUnitEnd()` / `BOTC_PlainWidth()` 下仍是 0 宽，4 字角色名的可见宽度仍是 8 个半角，聊天换行容量不变。
  - 【测试】新增 `tools/tests/test_custom_role_gradient.py`（29 条：4 字精确输出、1 / 2 字与单字母边界、UTF-8 中文与双字节「·」、小写 hex、非法格式原样、原始 Bank 串与编辑器原文、缓存未建 / 重建 / 删除、宽度不变、聊天包裹平衡、显示点与关键词表接线）。同步 `docs/agents/roles.md`、`docs/agents/ui-and-sessions.md` 与 AGENTS.md 统计行。本轮未 build、未实机。

### 修复
- 【全员追忆 · 配板期间发送角色漏出真实角色名】用户报「完全员追忆（板 13）配板期间说书人给某座位发戏法师，该座位玩家侧直接显示戏法师，应显示失忆的镇民」。根因在 `BOTC_AmnesiaMaskRole()` 的守卫：写成 `roleIdx >= 143` 就原样返回，本意只是跳过 143..146 四张占位身份，结果把 147 以后的真实角色（149 戏法师、174 隐士、179..183、301+ 自定义角色）连同传奇 / 奇遇整段漏出遮罩。现在只有 143..146 原样返回，其余按 `BOTC_RoleTeam()` 映射为占位身份（镇民 143 / 外来者 144 / 爪牙 145 / 恶魔 146；戏法师 149 是镇民 → 失忆的镇民）；传奇（team 4）、奇遇（team 5）与未登记阵营不是玩家可玩角色，统一给「失忆的镇民」143。遮罩仍只在板 13 的正式开始前（`g_nightNum == 0` 且未猜出身份）生效，共用入口 `BOTC_PlayerRoleView()`（魔典镜像行、我的角色、换座重刷）、`BOTC_ChangeRoleMsg()`、`BOTC_ConfirmDeal()` 一次覆盖；说书人真值行、魔典、`BOTC_SeatRoleStr()` 私聊仍写实际角色，不丢数据；非追忆剧本与其它角色显示不变，追忆者能力结算一行未改。新增 `tools/tests/test_amnesiac_sent_role_mask.py`（11 条：149 戏法师 → 失忆的镇民、镇民 / 外来者 / 爪牙 / 恶魔 / 传奇 / 奇遇 / 自定义角色各自映射、认知偏差四角色、143..146 原样、普通剧本对照、猜出身份 / 进入第 1 夜后解除遮罩、说书人真值行与镜像行写入分工、确认发放只遮玩家副本），同步 `docs/agents/game-flow.md` 与 AGENTS.md 统计行。本轮未 build、未实机。
- 【自定义 token · V4 死亡派生口径修订】死亡类自定义 token（kind 1）落账时不再一律按「非恶魔」记：现在看这枚 token 绑定的自定义角色 —— 绑定角色阵营是恶魔（`BOTC_CustomTokBoundDemon()`，`BOTC_RoleTeam() == 3`）就按「恶魔能力造成」记（`byDemon = 1`），报丧女妖、贤者、唱诗男孩「国王被恶魔杀」、祖母联动这些**现有**恶魔击杀派生照常触发；非恶魔绑定仍是 `byDemon = 0`（夜间「夜间 · 其他」、白天「白天 · 非恶魔」），上述派生一律不触发，也不会被僧侣 / 士兵保护。
  - 【镇长替死】夜间死亡与内置死亡 token 走同一条通道（`BOTC_MayorTakeOver()`）：说书人答【是】时把同一枚自定义标记原样转移给替死者再落账，答【否】按同一归因重放自定义落账；挂起状态存 `g_mayorAskCTok`，随 `BOTC_MayorClear()` / `BOTC_CustomTokRelease()` 一起清回；白天死亡不弹镇长。
  - 【僧侣 / 士兵】僧侣（9）走 `BOTC_DeathBlocker()` 既有分支（内部只认 `byDemon == 1`），士兵（11）在自定义落账里显式判 —— 两者都只在**绑定自定义恶魔**时挡住这次死亡（挡住即撤掉刚放上的标记、不落死亡）；非恶魔 token 不被它们保护。其它免死 / 保护仍沿用原 V4 口径：只给说书人提示，不硬拦。
  - 【硬约束】自定义角色本身没有「小恶魔传位」和「僵怖假死」能力，两者不是通用恶魔击杀派生：即使归因为恶魔能力，V4 路径也不传位、不进假死 —— 本路径不调 `BOTC_ZombuulFake()` / `BOTC_DemonGoneCheck()`，且死亡类型 `g_deadType` 固定 `-1`（不写内置死因行），因此其它路径读到的 `g_deathImp[g_deadType]` 闸门也永远不会为自定义死亡打开。击杀小恶魔只记一次死亡，击杀僵怖直接落账（`g_zombFake` 保持 false）。
  - 内置死亡 token、V5 复活、V6 醉酒中毒的行为一行未改；回归见 `tools/tests/test_custom_token_death.py`（新增自定义恶魔 / 非恶魔两种绑定的归因、镇长、僧侣 / 士兵、不传位、不假死、撤标与换局用例）。
- 【首夜疯子链的座位口径收紧为「首夜就在场」】假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王只发生在游戏的第一个夜晚，`BOTC_LunBiasSeatOk()` 因此改成只认：真疯子本人、`BOTC_IsLunatic()` 且不是食人族（`g_cannLun` / 旧标记 97）、`g_seatFirstNight[seat] <= 1`（`BOTC_PhiloBelieve()` 记的拿到夜号）的座位、以及「以为自己是恶魔」的隐士。食人族（74）是白天吃到疯子才拿能力、首夜不可能有，之后某一夜才选疯子的哲学家同理 —— 两者都不再进这条首夜链（入口 / 扫描 / 第 15 位代表座位 / 第 19 位 / 恶魔身份行 / 爪牙身份行 / 假爪牙同步全部同步收口），但**夜间疯子行动、选目标、`BOTC_LunaticPickNotify()` 私聊恶魔目标全部保留**。新增 `BOTC_LunBiasPedantNext()` / `BOTC_LunBiasPedantStart()`、`BOTC_LunBiasKingNext()` / `BOTC_LunBiasKingStart()` 与 `g_lunBiasPdIdx` / `g_lunBiasKgIdx`：假书生（16）、假国王（21）从「只问 `BOTC_RealLunaticSeat()` 那一个」改成和假提线木偶一样逐座位问，说书人答完 / 取消后自动接着问下一个首夜疯子座位。
- 【不在场身份只发真身份是疯子的人】`BOTC_BluffSendToAllLunatics()` 的收件人从 `BOTC_IsLunatic()` 收紧为 `BOTC_LunaticRealSeat()`：只发真身就是疯子（38）的玩家，哲学家 / 食人族等借来的座位一个都不发（覆盖同一批需求里「首夜三件套含不在场身份」的旧口径）。哲学家的首夜链保留假疯子 / 假爪牙 / 假提线木偶 / 假书生 / 假国王，食人族仍然全部不参与。
- 【测试】`tools/tests/test_philosopher_lunatic_full_chain.py` 扩到 67 条，新增：食人族不参与（座位判定 / 弹窗 / 假爪牙 / 身份行 / 不在场身份 / 夜间目标照发）、哲学家首夜与之后某一夜两组（全执行 / 全不执行）、哲学家 + 食人族同场、假书生 / 假国王逐座位（含真疯子 + 首夜哲学家 4 → 7）、不在场身份只发真疯子。本轮未 build、未实机。
- 【哲学家（56）借疯子（38）· 首夜整条链走不起来】说书人唤醒后点下去没有任何面板，假疯子 / 假爪牙 / 假提线木偶全都不发。根因是闸门与弹窗用了两套座位口径：`BOTC_LunBiasSeatOk()` 只认 `BOTC_LunaticRealSeat()`（真疯子，哲学家身上的「是哲学家」70 被排除），而弹窗侧的 `BOTC_LunCogSeatOk()` 仍按 `BOTC_IsLunatic()` 认他，于是 `BOTC_LunBiasScan()` 扫不到人、`BOTC_LunaticInfo()` 一进门就 `return`，后面那条分支永远走不到。现在两个判定统一成同一套「实际发动疯子能力的座位」，并且按用户口径改成**每个座位各自独立一整套**：真疯子有自己的一套，哲学家 / 食人族借来的也各有一套，互不占用、互不覆盖，不再拿「本局有没有真疯子」当别人的闸门。`BOTC_LunBiasSeatOk()` 改为 `BOTC_IsLunatic()` 或认知偏差隐士，`BOTC_LunCogSeatOk()` 直接转调它，`BOTC_LunBiasAnySeat()` 改为遍历同一判定。首夜第 15 位（`BOTC_AutoWakeEvilStep` 的 `g_evilStep == 2`）与军团判定 / 军团假信息弹窗改取新增的 `BOTC_LunBiasActSeat()`（真疯子优先，其次借来的）当代表座位，第 19 位 `BOTC_SendFirstNightMarionetteInfo()` 改成扫描命中就逐座位问假提线木偶、扫描没命中才用同一代表座位兜底。假爪牙框数继续走 `BOTC_LunaticMinionMax()`（默认 2，堤丰之首 111 / 魔术师 136 各 +1），不看板号，板 7 自定义与板 18 毕业考试同一口径；`BOTC_LunaticInfo()` 不再静默返回，没有座位时给说书人一条说明。新增 `tools/tests/test_philosopher_lunatic_full_chain.py`（47 条：入口 / 整链 / 175 开关 / 真疯子 + 哲学家同场（含「同场且真疯子醉酒 → 恶魔只收到哲学家一条」）/ 食人族 / 隐士不被挤掉 / 板号与框数 / 每晚目标 / 不在场身份 / 军团 / 接线守卫）。本轮未 build、未实机。
- 【疯子助手（175）· 哲学家借来的疯子只转发半套，军团支线座位串成哲学家】`BOTC_LunIdentityToMinions()` 原来只取 `BOTC_RealLunaticSeat()`，哲学家借疯子时它回退到哲学家座位，只给真爪牙发一条「X 是疯子」，随后又没有假爪牙信息，形成半套转发；军团支线同样只发这一条。现在改成遍历每个疯子座位（`BOTC_LunBiasSeatOk()` + `BOTC_IsLunatic()`），真疯子与哲学家 / 食人族各发自己的座位号，文案与恶魔在正常夜序收到的那句逐字一致，`g_lunIdentityToMinions` 仍保证一局一次；军团支线走同一个函数、同一套座位口径，不再另写一条。假爪牙 / 假提线木偶仍只发给 `BOTC_LunInfoMinionSeat()` 认的真爪牙（排除恶魔、提线木偶、本人、认知偏差隐士），175 关闭时只发本人。
- 【恶魔得知「谁是疯子」· 改为按座位逐条，且哲学家不再被当成真疯子】`BOTC_NotifyDemonsLunatic()` 原来只发 `BOTC_RealLunaticSeat()` 一个座位、并用一局一次的开关收口，哲学家借到疯子能力后恶魔永远收不到他。现在遍历每个疯子座位各发一条「【信息】你得知 X 是疯子。」，文案只写「疯子」，不出现「哲学家」/ 56；借来的疯子真身是「他以为的那只恶魔」（team 3），群发会把自己也发进去，因此这一条改走新增的 `BOTC_LunInfoDemonsExcept()` 按座位排掉本人。醉酒 / 中毒口径不变（用户 2026-09-21 定下、2026-12-27 再次确认）：哲学家借到疯子能力时，`BOTC_PhiloDrunkTargetFor()` 会把「疯子」这个角色的真正持有者判成醉酒（`BOTC_PhiloDrunkSync()` 打 90），所以同场默认就是「真疯子被醉酒」—— 恶魔收不到他的座位号，只收哲学家那一条（文案「【信息】你得知 X 是疯子。」，只写「疯子」）；真疯子那条只在说书人手动接管醉酒 / 哲学家中毒这类未醉酒边界才出现。每晚目标同理继续走 `BOTC_LunPickQueue()`（文案「【信息】疯子选择了X。」）与 `BOTC_LunaticPickNotify()` 的醉酒闸门，本次未改结算。接口说明：恶魔永远不收任何假爪牙 / 假提线木偶座位；「不在场身份」面板 `BOTC_BluffSendToAllLunatics()` 仍按 `BOTC_IsLunatic()` 逐个座位各发一份，真疯子与哲学家都能收到。

### 行为变更
- 【配板检测 · 改到【确认下发身份】之后，只提醒不拦截】原来点【游戏正式开始】会先跑配板检测（`BOTC_StartCompCheck()`，外加 `BOTC_GameStart()` 里的三段克星互斥），任何一条不满足就 `return`、不进入 10 秒倒计时，说书人必须先改配板；现在这条硬拦取消：`BOTC_StartCompCheck()` 改成返回原因字符串（空串 = 合规），自己不再发提示，`BOTC_GameStart()` 只保留「每个座位都要有身份」与「必须先点【确认发放】」两条必要步骤。新函数 `BOTC_StartCompRemind()` 挂在 `BOTC_ConfirmDeal()` 末尾（点【确认下发身份】之后、`g_dealConfirmed` 置真之后）执行一次，把检测结果与原三段克星互斥（异端分子 × 痢蛭、异端分子 × 男爵 / 麻脸巫婆 / 教父 / 间谍 / 寡妇、戏子（改））汇总成**一条** `BOTC_NoticeKeep` 私聊说书人，开头写明「【配板检测】配板提醒（不拦截开局，可无视本提醒直接点【游戏正式开始】）」，说书人可以看完直接开局。原检测项（配比 / 外来者数量 / 重复角色 / 认知偏差 / 巡山人 × 落难少女 / 提线木偶邻座 / 堤丰之首 / 卡扎力 / 召唤师 × 恶魔 / 小怪宝 / 赏金猎人「邪恶」token / 邪恶人数上限）与全部原因文案原样保留，只改触发时机与拦截行为。开始入口只有 `g_grimStart` → `BOTC_GameStart()` 一个，提醒因此只在确认下发后触发一次、不会在正式开始重复弹；座位还没发满时 `BOTC_StartCompRemind()` 直接跳过，避免与「还有座位没发牌」重复。板 18（毕业考试）继续整段不做检测（返回空串、克星互斥段被 `BOTC_BoardManualOnly()` 跳过），板 7（自定义剧本）仍只报「场上没有恶魔」这一条。新增 `tools/tests/test_start_comp_remind.py`（12 条：合法配板零提醒、非法配比仍给原因、提醒只发说书人且不发公聊、克星互斥合并成一条、座位未发满不提醒、配板不合规时正式开始仍进倒计时且不咨询检测、触发点在确认下发之后与唯一入口结构断言），并同步 `tools/tests/test_cog_token_defer_start.py`、`test_graduation_manual_rules.py`、`test_lm_setup.py`、`test_tools.py` 的调用点断言与 `tools/tests/galaxy_lite.py`（支持 `int[N] name;` 定长局部数组，供检测函数整段执行）。同步 `docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md`、`docs/agents/graduation-exam-board-plan.md`、`docs/agents/fanyun-fuyu-board-plan.md`、`docs/agents/hanshou-qijing-plan.md` 与 AGENTS.md 统计行。本轮未 build、未实机。

## 2026-12-26

### 新功能
- 【自定义 token · V6 醉酒中毒能力自动化】能力为「醉酒 / 中毒」的自定义 token（kind 3，方案 D3 已确认合并为一档：同一枚同时算醉酒与中毒）放置后与内置 `230`「中毒（通用）」/ `231`「醉酒（通用）」以及手动 `7`「中毒」完全同权：该座位立刻能力失效（信息可错、主动 / 被动技能都不生效），夜间仍会被唤醒（面板照开）。不新写任何结算，只把自定义块接进既有四个收口 —— `BOTC_TokIsImpairTok()`（新增 `BOTC_TokCustomImpairOn()` 判 `t >= c_tokCustomMin` 且 `BOTC_TokKindOf(t) == c_tokKindImpair`）、`BOTC_SeatHasImpairMark()`（新增 `BOTC_SeatHasCustomImpairTok()`，`g_cTokN <= 0` 早退零开销）、`BOTC_SeatIsDrunkRaw()`、`BOTC_SeatIsPoisonedOther()`（僧侣保护分支与普通分支各一处，与手动 7 同权：不进 `BOTC_HarmTokFromDemon()`，不算恶魔造成、僧侣保护也不挡），因此 `BOTC_SeatIsDrunk()` / `BOTC_SeatIsPoisoned()` / `BOTC_SeatImpaired()` / `BOTC_AbilityWorks()` 自动生效；`0..255` 内置槽的 `g_tokKind` 恒为 0，`230 / 231` 的名单与行为一行未改。撤掉同一枚 → 同一拍恢复，毒醉状态只存在 `g_cTokOn`、不新增记账数组，换局 / 换板 / 角色变化（分配释放）清掉标记即等于没有毒醉。放置入口 `BOTC_TokCustomToggle()` 在写入之前拦「打上」：`BOTC_AtheistBlockTokAdd()` 只对在场存活的无神论者生效（有存活恶魔时不拦），提示 `BOTC_AtheistImpairNotice(seat, 2, t)` 与手动毒醉同一句，撤掉照常放行；该函数里「已经亮着 = 这次点的是撤掉」的判定顺带从 `g_tokOn` 直算改为 `BOTC_TokGet()`，否则 `256+` 会按 256 步长读到隔壁座位那一行。哲学家同步（`BOTC_PhiloDrunkSync()`）只维护 token 90、不读写自定义块，不会被误清；哲学家本人被自定义毒醉弄失效时，`BOTC_PhiloDrunkTargetFor()` 走 `BOTC_SeatImpairedRaw()` 自然不再给他选的角挂醉酒。kind 0 / 1 / 2 行为不变。新增 `tools/tests/test_custom_token_impair.py`（34 条：能力失效链路与撤标恢复、合并档同时命中醉酒与中毒、无神论者拦截与「撤掉不被拦」回归、哲学家同步不误清、与 230 / 231 并存、与 V4 / V5 共存、释放与格里清除、接线与无新增记账）。
- 【自定义 token · V5 复活能力自动化】能力为「复活」的自定义 token（kind 2）放置后与内置 `42 / 43 / 113` 完全同权：当夜按内部存活处理（`BOTC_PendingRevive()` 追加 `BOTC_SeatHasCustomReviveTok()`，因此可被【唤醒下一个】列出、可被选为目标、胜负死亡数先不算），天亮进入复活队列自动复活 —— 红叉撤掉、只播一次、一次性能力恢复（`BOTC_ClearDeath()` + `BOTC_RestoreOneShot()` 既有收口），复活收尾与 `42 / 43 / 113` 一起清标，两边标记并存也只播一次。白天给已公开死亡的座位放置 → 立即复活，复用 `BOTC_DeathToggle(格, 0, 0, -1)` 的既有收口（与 113 的白天分支同一段），不自己再播一遍。放在没死的座位上 → 天亮静默撤标（不播报、不写说书人私聊、不改生死），比内置复活标记更安静。入口仍是说书人专用的 `BOTC_TokCustomToggle()`：放置且能力档为复活时才调 `BOTC_CustomReviveApply()`，撤销只撤标记、不改生死。复活状态只存在 `g_cTokOn`，不新增记账数组，所以撤标 / 换局 / 换板 / 角色变化（分配释放）后不留任何复活状态。与自定义死亡 token 同座的先后语义沿用天亮队列 ① ② ③：已公开死亡 → 复活优先（③ 的 pending 被 `BOTC_ClearDeath()` 清掉，不重复播报）；还没公开死亡 → ① 先静默撤掉复活标记，③ 照常公布死亡，V4 死亡链路不失效。kind 0 / 3 本版仍然只写标记（醉酒中毒留 V6）。新增 `tools/tests/test_custom_token_revive.py`（27 条：当夜按存活、天亮只复活一次并恢复一次性能力、白天立即复活、未死不播报只撤标、与 42 / 113 并存只播一次、撤销 / 释放清理、与 V4 死亡 token 组合两种顺序、接线与静默清除）。
- 【自定义 token · V4 死亡能力自动化】能力为「死亡」的自定义 token（kind 1）放置后与内置死亡 token 完全同权：夜间放置只登记待公布，天亮进入死亡队列统一公开一次（红叉 + 死讯 + 记录），当夜不再被【唤醒下一个】列出（守鸦人 / 报丧女妖这类 `act == 4` 的死亡触发能力仍唤醒）；白天放置当场公开死亡（红叉 + 音效 + 公屏），声称面板立刻显示死后条目，重复落账不会重复播报。死因口径固定 `byDemon = 0`：夜间记「夜间 · 其他」、白天记「白天 · 非恶魔」，不写 `g_deathTok` / `g_deathN` / `g_roleDeathTok`，也不打「死于今日（僵怖 / 教父）」标记，所以小恶魔自刀传位、教父、唱诗男孩这些依赖恶魔击杀的链路不会误触发。入口仍只有说书人：`BOTC_TokCustomToggle()` 翻转标记后由 `BOTC_CustomTokApply()` 按能力档分派，落账走 `BOTC_CustomDeathTokApply()`、撤标走 `BOTC_CustomDeathTokClear()`；判定收口在 `BOTC_SeatHasCustomDeathTok()`（`BOTC_SeatDead()` 末尾 + 天亮队列 ③ 兜底扫描），胜负 / 提名 / 投票 / 夜序一律按已死处理。与内置死亡 token 互斥：同一格只保留一枚，先内置后自定义、先自定义后内置两种顺序都会把另一块那一格自动撤掉（`BOTC_DeathTokClearOthers()` 扩到两块存储，`BOTC_IsDeathTok()` 认 `c_tokKindDeath`）。新增 `g_deadByCTok[14]` 记「这次死亡是自定义死亡 token 记下的」：撤掉 token、`BOTC_ClearDeath()` 复活、内置死亡 token 重新落账、局中分配重建都会连带撤销死亡状态，不留没有标记支撑的死讯；该标记跟随换座 / 换说书人，换局归零。保护类（僧侣 / 士兵 / 镇长 / 免死）与内置一致只给说书人提示、不阻止放置；kind 0 / 2 / 3 本版仍然只写标记（复活留 V5、醉酒中毒留 V6）。新增 `tools/tests/test_custom_token_death.py`（27 条：夜间待公布与天亮只播一次、白天当场公开、夜里不唤醒与 `act == 4` 例外、胜负 / 提名 / 投票按已死、两种互斥顺序、死因不误触发恶魔击杀派生、撤销等于复活、局中释放与局前释放、换座 / 换局 / 清死接线）。
- 【自定义 token · V3 面板分类页与放置】token 面板底部按钮从 9 个扩到 10 个：全部 / 镇民 / 外来者 / 爪牙 / 恶魔 / 其他 / 已标记 / **自定义** / 清除全部 / 关闭（10 等分每格 122，起点 14）。第 8 页签【自定义】只在自定义剧本（板 7）且本局真的分配到自定义 token 时出现，其它剧本与伪造魔典面板都不出现；页签消失时筛选值自动退回「全部」。面板不新增控件，复用现有 256 组格子，用 `g_tokCellTok[观察者 × 35]` 记「格位 → token ID」（`int[490]`）：进入自定义页先整表置 -1 再写当前页，离开该页、翻页、按上下页、切分类、换局换板都会整表作废，所以只会打到当前页真正画出来的那一枚，不会串格。页内顺序按绑定角色阵营（镇民 → 外来者 → 爪牙 → 恶魔 → 其它）→ 角色名 → 该角色 token 序号，顶部搜索框同样按 token 名 / 短名 / 角色名过滤。放置 / 撤销只由说书人操作（`BOTC_TokCustomToggle()`），玩家侧点下去只提示「仅说书人可放置 / 撤销自定义 token。」，不写标记、不发私聊；图标取分配时写入的绑定角色图标，短名取自定义短名（空则角色名前 4 字）。kind 0 的 token 只做展示与占位，不进生死 / 复活 / 中毒醉酒 / 唤醒 / 胜负任何判定，kind 1..3 在 V3 同样只写标记（自动化留到 V4–V6）。魔典 4 小格与「查看座位」文本都能看到已放置的自定义 token；伪造魔典与抄录快照仍不显示。【清除全部】把该座位的自定义 token 一起清掉，只剩自定义 token 时不再误报「没有可以清除的标记」。新增 `tools/tests/test_custom_token_panel_v3.py`（29 条：页签出现条件与数量、格位映射与翻页不串格、放置 / 撤销、玩家侧拒绝提示、kind 0 无行为影响、与既有 token 共存、接线与隔离）；`tools/tests/test_tools.py` 的底部按钮布局用例同步到 10 格。
- 【自定义 token · V2 定义 / 持久化 / 编辑器弹窗】自定义角色编辑器右侧角色定义块下方的空档新增【自定义 token】（`g_cMgrTokBtn`，x=1000、y=1000，仅选中自定义角色时可见），点开是二级弹窗：3 行「第 N 枚 + 名称输入框 + 能力循环按钮 + 【删除】」、右侧 59×59 角色图标预览（固定取 `BOTC_IconName(角色)`，不新增素材）、底部【保存并关闭】/【关闭】。每名自定义角色最多 3 枚（`c_tokPerRole = 3`）：名称留空 = 该行不启用，删除中间一枚后保存会紧凑重排、不留幽灵 token；能力按钮循环「无 → 死亡 → 复活 → 醉酒中毒」，本版只持久化、**不接任何自动化**。定义存 `g_cTokDefName` / `g_cTokDefShort` / `g_cTokDefKind`（下标 = 角色 ID × 3 + 序号）与 `g_cTokDefN`，Bank 键走角色库章节 `croles`：`tk{ID}` 数量、`tkn{ID}_{i}` 名称、`tks{ID}_{i}` 短名、`tkk{ID}_{i}` 能力；旧存档无 `tk*` 键按「没有 token」处理，数量 / 能力越界钳到 `0..3`，空名行丢弃，清空角色名时按键一起删除。分配由 `BOTC_CustomTokSync()` 幂等重算：只有板 7 且 `g_boardRole[7]` 里有该自定义角色时才按剧本顺序分到 `256..447`（`g_cTokAlloc` / `g_cTokN`，池 192 槽），`g_tokRole` / `g_tokBindRole` 填角色 ID、图标取角色图标、能力档写 `g_tokKind`；超出 192 按顺序截断并私聊说书人一次；分配没变时完全不动（保住已放置标记），换板 / 换局由 `BOTC_GrimClearAllRows()` 调 `BOTC_CustomTokRelease()` 清空。板 7 之外不分配、不展示新入口（面板分类页留到 V3），既有 token 与 `0..255` 口径零行为变化。新增 `tools/tests/test_custom_token_persist.py`（21 条：创建 / 修改 / 删除 / 3 枚上限 / 存读档往返 / 脏值钳制 / 键名与接线）与 `tools/tests/test_custom_token_alloc.py`（18 条：剧本顺序、区间、幂等、非板 7、192 槽截断提示；`test_custom_night_order` 的假运行环境补 `BOTC_CustomTokSync` 同名替身），同步 `docs/agents/roles.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【图书管理员（1）· 「没有外来者」取消键】唤醒图书管理员后弹出的首夜信息面板（`g_miRole == 61`）新增【取消】键：`BOTC_MiFnOpen()` 为该角色单独打开 `g_miCancel`，说书人点【取消】（右上角 X 同义）后由 `BOTC_MiUserCancelApply()` 转给新增的 `BOTC_MiFnNoOutsider()`，按角色页的官方「0」分支私聊告知「【信息】你得知没有外来者。」，不必再填两个座位号。该分支没有候选座位，因此不打外来者（2）/ 错误（3）token，并先 `BOTC_FirstInfoTokensClearSource(seat, 1)` 撤掉这名能力者上一轮自动放置的标记后重绘魔典，避免重复唤醒 / 换座 / 换说书人留下残迹。洗衣妇 / 调查员 / 祖母 / 镜像双子配对 / 麻脸巫婆 / 洗脑师的面板仍不给取消键；收回唤醒、阶段切换等自动清理仍走 `BOTC_MiCancelApply()`，不会把未确认的信息变成「没有外来者」。新增 `tools/tests/test_librarian_no_outsider.py`（10 条），同步 `roles/role_001_librarian.json`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【声称 / 猜测入口 · 白天常驻 + 点击提示】不再靠隐藏按钮表示不可用：白天（含提名 / 投票阶段与小提琴手（183）2 分钟讨论期）的【声称 / 猜测】始终可见，点击时由 `BOTC_DeclareClick()` 说明原因；夜间整段隐藏（魔典上同一矩形是【手动唤醒】），对局未开始与选座模式同样收起。全脚本只有一个声称入口 `g_declareBtn` 与一个面板 `BOTC_DeclareOpen()`：被公开宣布死亡的玩家点同一个按钮，面板改列死后条目，不再有独立的【死后声称】按钮 / 面板。声称面板的三条显示规则：① 默认只列本剧本实际存在的角色（`BOTC_BoardHasRole()`）；② 失忆者（73）在场或自定义剧本（板 7）时 `amne` 为真，全部声称 / 猜测入口都列；③ 阶段、状态、冷却、每日 / 每局次数不再隐藏入口 —— 猜落难（82）、精神病患者（84）、炼金术士（95）、维齐尔（141）、猜书生（152）、猜醉酒（109）、猜角色（板 13）、死后条目里的月之子（36）/ 呆瓜（63）/ 精神病（84）/ 猜落难（82）用过后仍留在面板上，点击时给出「提名阶段已开始 / 今天已经用过 / 这一局已经用过 / 本轮已经声称过 / 死亡后没有保留能力」等明确原因。死后条目同样只按剧本角色列出。`tools/tests/test_claim_buttons_visible.py`（15 条：三条显示规则、存活 / 公开死亡共用同一按钮、夜间整段隐藏、讨论期仍可见、点击原因的四处真实函数体），`tools/tests/test_fiddler_183.py` 的讨论期断言改为「入口可见 + 点击拒绝」，并同步 `docs/agents/ui-and-sessions.md`、`docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【隐士（174）· 认知偏差面板多一枚「隐士」】剧本里同时有隐士（174）与酒鬼（14）或疯子（38）时，说书人点玩家座位的身份标记面板里，「认知偏差」这一排多出一枚「隐士」（`g_pickCogBtn[4]`，显隐只看剧本是否同时有这三张，渲染阶段不消耗随机数）。点它把该座位登记成带认知偏差的隐士：魔典保留说书人已经选好的「他以为的角色」，只打「是隐士」179 并同步 `g_hermitSeat` / `g_hermitBelieveRole`，再点一次撤回；还没选角色时沿用「先点后选」，等身份网格选完再结算。候选按认知类型过滤：剧本含酒鬼只能选镇民、含疯子只能选恶魔、翻云覆雨（21 号板）两者都在时两种都行；悟道者（118）与隐士自身不能当认知对象。魔典手改身份（选 174 先弹认知偏差面板）与麻脸巫婆创造隐士此前已按同一口径实现，本次只做核查与回归。
- 【自定义剧本 · 通用中毒 / 通用醉酒 token】新增 token 230「中毒（通用）」/ 231「醉酒（通用）」：`g_tokRole = -1`、`g_tokIcon` 空串（只显示文字），说书人可把它们放在任意玩家座位上，用来标记自制角色造成的中毒 / 醉酒。面板候选 `BOTC_TokVisibleFor()`、魔典 / 圆桌显示 `BOTC_TokHidden()` / `BOTC_IsHiddenTok()` 统一按 `g_board == 7` 放行，其它剧本（含伪造魔典面板）都不列也不画；换板子 / 取消正式开始 / 重新开始由 `BOTC_GrimClearAllRows()` 清空全部 256 个槽，不会残留到下一局。生效判定按现有中毒 / 醉酒口径接入 `BOTC_TokIsImpairTok()`（无神论者免疫与中途改身份清理）、`BOTC_SeatIsPoisonedOther()` 与 `BOTC_SeatIsDrunkRaw()`，盘上的能力失效路径与手动放置的中毒 7 一致。新增 `tools/tests/test_identity_mark_script_scope.py` 三条（仅板 7 可见、空图标 / 通用归属、换局全行清理）并把 230 / 231 补进 `tools/tests/test_atheist_impair_guard.py` 的毒醉清单，同步 `docs/agents/roles.md`、`docs/agents/icon-usage-and-fallback.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【自定义 token · 方案 V1 存储与槽位区间】（内部改造，零行为变化，不新增 UI、不改文案）token 存储拆成两块：`g_tokOn[50176]` 原样承载 token `0..255`（旧代码的直接读写一行未改，既有 `* 256` 步长全部保留），新增同布局的 `g_cTokOn[50176]` 承载 `256..511` —— 单块扩到 512 槽会 `196 × 512 = 100352 > 65536`，运行时被截断，所以只能分块。token 元数据表 `g_tokName` / `g_tokShort` / `g_tokIcon` / `g_tokRole` 由 256 扩到 512，新增 `g_tokKind`（0 无能力 / 1 死亡 / 2 复活 / 3 醉酒·中毒合并档）、`g_tokBindRole`（绑定的自定义角色，-1 = 未绑定）与分配台账 `g_cTokAlloc[192]` / `g_cTokN`。区间常量：`0..231` 内置已用、`232..255` 内置预留、`256..447` 自定义角色 token（192 槽）、`448..511` 原创/DLC 预留、`512..767` 未来扩展（本版无存储，只定常量）。新访问器 `BOTC_TokGet` / `BOTC_TokSet` 统一读写两块（越界与 512..767 按「没有」处理），区间判定为 `BOTC_TokIsBuiltinUsed` / `BOTC_TokIsBuiltinReserve` / `BOTC_TokIsCustomSlot` / `BOTC_TokIsDlcSlot` / `BOTC_TokIsFutureSlot` / `BOTC_TokIdValid`，元数据读取为 `BOTC_TokKindOf` / `BOTC_TokBindRoleOf`。清理 / 重置（`BOTC_GrimResetPerPlayer` / `BOTC_GrimClearAllRows` / `BOTC_ResetGameVars` / `BOTC_TokClearAll`）与换座 / 换说书人（`BOTC_SeatSwap`、`BOTC_TellerHandover`、`g_swapTruthCTok` 真值快照）都挂上第二块；`BOTC_TokHidden` 的 `0..255` 口径与 token 面板 256 格不变，非板 7 完全不受影响。新增 `tools/tests/test_custom_token_storage_v1.py`（23 条：声明与容量、区间常量与边界谓词、双块读写与互不干扰、无存储区间、清理 / 重置 / 换座接线、`* 256` 步长与旧访问口径未变），同步 `docs/agents/architecture.md` 与 `docs/agents/roles.md`。本轮未 build、未实机。

### 修复
- 【发送魔典 · 板 7 自定义角色被判「魔典没标注角色」】玩家反馈自定义剧本（板 7）里勾了自定义角色后，说书人点【发送魔典】只提示「你的魔典上还没有可发送的身份或标注。」，一条都发不出去。根因是 `BOTC_GrimShareRoleText()` 的角色下标守卫写成 `role < 0 || role > 174`：魔典标记存的是「角色索引 + 1」，301..500 的玩家自定义角色与 501..1000 的 DLC 角色全被判成「没有身份」，整条标注被跳过，`BOTC_ShareGrim()` 里的计数 `n` 一直是 0。现在改按 `BOTC_RoleIdValid()` 放行 0..1000（与 `BOTC_RoleTeam()` / `BOTC_TransitionRoleName()` 同口径）；空标记、没有名称的未定义角色仍由 `g_roleName` 判空丢弃，私聊 / 公聊阶段限制、收件人与冷却一行未改。新增 `tools/tests/test_grim_share_custom_role.py`（30 条：自定义 / DLC 角色生成标注、空标记与未定义角色仍不发、哲学家 / 酒鬼 token 与阵营倒置口径、标签统一「魔典上的牌（真身）」与普通隐士两种状态、真实函数体发送冷却），同步 `docs/agents/ui-and-sessions.md`。本轮未 build、未实机。
- 【传奇 / 奇遇角色播报 · 冒号接列表】开局那条播报从「【流程】本局的传奇/奇遇角色有。骗人精。」改为「【流程】本局的传奇/奇遇角色有：灯神、私货商人。」：前缀改用全角冒号，冒号后直接接第一个角色名、多个角色仍用顿号连接、显示名继续走 `BOTC_LegacyDisplayName()`，角色枚举（team 4 / 5）、排序与播报时机（暴风捕手保护规则播报之前）都没动。根因不在字面量：`BOTC_PubAnnounceWrap()` 会把前缀单独过一次 `BOTC_SysPunct()` 收口，以冒号结尾的前缀被补一个「。」，拼到正文前面就成了「有。甲」。新增 `BOTC_SysHeadColonFix(rawHead, head)`，收口后按原前缀把冒号后面多出来的句号去掉，同类「前缀 + 冒号 + 内容」的播报（如【造谣者】… 公开声明：）一并修正。`tools/tests/test_sys_punct.py` 新增 6 条用例（文案与枚举口径、收口后前缀仍停在冒号、单人 / 多人列表行、非冒号前缀不受影响、其它冒号前缀同样修正）。本轮未 build、未实机。
- 【测试模式 · 假座位不再被脚本自动行动】人数不足 6 人补出来的假座位在引擎里仍是电脑玩家，`BOTC_SeatIsComputer()` 让「电脑座位脚本替他选目标」与说书人代理面板同时命中同一格：哲学家（56）被唤醒时「是否发动能力（选择一个善良角色）」刚发给说书人，`BOTC_TestAutoSkill()` 已经替他随机选了酒鬼、打完醉酒 token、发出身份转变，询问框还停在魔典上等一个没人要的答案。新增 `BOTC_SeatAutoPlay()`（电脑座位 && 不是测试模式代理座位）作为唯一闸门，六处自动行动统一改用它：唤醒后自动选目标（`BOTC_WakeApply()`）、街头风琴手（`BOTC_OrganOpen()`）、哈迪寂亚生 / 死（`BOTC_HdStep()`）、理发师交换（`BOTC_BarberOpen()`）、蛊雕改向（`BOTC_GudiaoOpen()`）、科学怪人嵌套（`BOTC_BoffinNestedOpen()`，嵌套网格同时改按 `BOTC_SeatPid()` 投递）。正常局（≥ 6 人、电脑座位不进魔典）行为不变；「只报真人」的读点（场数播报、萌新提醒、句柄列表）仍用 `BOTC_SeatIsComputer()`。同批收尾：确认 `BOTC_TestAutoSkill()` 已不可达后，把它与只被它使用的 `BOTC_RandomBoardRole()`、`BOTC_WakeApply()` / `BOTC_BarberOpen()` 里的调用块一并删除（自动行动闸门只剩`BOTC_SeatAutoPlay()`）；测试模式 `BOTC_TellerPmTo(假座位)` 不再建 1:1 私聊（镜像信息仍进说书人日志）；仍按 `g_who[格]` 直接投递的代理面板统一改走 `BOTC_SeatPid()` / `BOTC_SeatGroup()`（饕餮 154 圆桌多选、赌徒 27 身份网格、间谍 / 寡妇的魔典展示；变脸师 117 面板本来就只有说书人点）；新增 `BOTC_ProxySeatTag()`，让限次 / 珀 / 蛊雕 / 街头风琴手 / 哈迪寂亚这些「是否发动能力」询问框在代理时带上「座位 N · 」前缀。新增 `tools/tests/test_testmode_proxy_delivery.py`（30 条）。
- 【教父（39）· 手动配板不再在剧本没有教父时弹提示】板 18（毕业考试）纯手动配板发完座位后，说书人私聊里会冒出一条「【教父】本次随机选择先按外来者 ±1 配板…」，但本板角色表 25 个格子里没有 39、手动配板也发不出教父。根因不在文案：`BOTC_RsOpen()` 里教父方向的 50/50 是**无条件**掷的，掷完当场私聊播报，触发条件一项在场 / 剧本数据都没读（同段的气球驾驶员同样无条件掷，但不播报；隐士按 `BOTC_BoardHasRole(174)`、哨兵按 `g_legacyOn[88]` 都有闸门）。现在 `g_gfPlus` 只在 `BOTC_BoardHasRole(39)` 为真时每局掷一次，打开【手动配板】不再播报；方向提示统一由 `BOTC_CompPlanFlush()` 在教父真的落进本局勾选后播「教父在场 → 外来者 ±1、镇民 ∓1」，与随机一键发牌同一口径（随机路径 `BOTC_Deal()` 也只掷不播，勾中才由同一个收尾函数播）。`BOTC_StartCompCheck()` 本来就不读 `g_gfPlus`，仍只看实际座位并枚举 ±1 两个方向，开局校验口径不变。新增 `tools/tests/test_godfather_manual_hint.py`（10 条：板 18 无教父零播报且不掷方向、剧本含教父仍每局掷一次且不重复掷、教父真在场时收尾照常播 ±1、开局校验不读方向、板 18 角色表无 39、手动 / 随机两条路径接线），同步 `docs/agents/game-flow.md`。本轮未 build、未实机。
- 【说书人魔典 · 不再显示【结束发言】】（用户 2026-12-26）：`BOTC_NomUI()` 在两条玩家侧显隐（阶段 3 归提名者、阶段 4 归被提名者）之后追加 `DialogControlSetVisible(g_nomEnd, PlayerGroupSingle(g_teller), false)`，说书人那一格始终拿不到【结束发言】，推进只走【强制下一阶段】（`g_nomForce`）；`BOTC_ClickDo()` 的 `g_nomEnd` 分发也删掉了「说书人在投票阶段点它直接结束投票」那条分支，句柄不会留着仍可点击。玩家侧显隐与点击判定一行未改，按钮句柄仍只有魔典上那一颗（不复用到其它面板）。
- 【声称 / 猜测 · 合并为单入口单面板】魔典上的「声称/猜测」按钮不再随公开死亡切成「死亡声称」：根因是 `BOTC_DeclareRender()` 按座位格判死、`BOTC_DClaimClick()` 按 `BOTC_PosOf()` 判死，两套口径一错位就出现「按钮切成死亡声称，点下去却提示你还没有被公开宣布死亡」。现在删除独立死亡声称入口与面板（`g_dclaimBtn` / `g_dcSlotBtn[]` / `g_dcSlotRole` / `BOTC_DClaimOpen()` / `BOTC_DClaimSlot()` / `BOTC_DClaimRowClick()` / `BOTC_DClaimRowHide()` / `BOTC_BuildDClaimRow()`），魔典上只保留一个【声称/猜测】按钮、一个面板（`BOTC_DeclareOpen()`）。存活时面板与原来一致；已公开宣布死亡（`BOTC_PublicDead()` = `g_deadShown`）时同一个面板改列死后条目（想要死亡 / 月之子 / 呆瓜 / 带保留能力标记的精神病患者 / 猜落难），标题以「已公开宣布死亡 · 」开头。点击死后条目统一先走新增的 `BOTC_DeathClaimEntryOK()`：公开死亡才放行，已死但红叉未盖 / 仍存活各给一条明确提示，不再出现可点却必然失败；真实死亡但未公开宣布时，面板标题会说明「死后专属条目要等公开宣布后才能使用」。`BOTC_DeclareClick()` 不再对已公开死亡的玩家提前 return，`BOTC_DeclareRender()` 只写 `g_declareBtn` 一个句柄，不再按生死切换整套面板。死后条目在面板里只按剧本角色列出（不再按「保留能力」标记藏入口），精神病患者（84）缺亡骨魔保留能力 token 79 时在点击时提示。`tools/tests/test_graduation_claim_entry.py` 改写为 19 条（存活 / 公开死亡共用同一按钮、公开死亡后同一面板死后项可用、未公开死亡给提示且不放行、无独立死亡按钮、面板不再随生死切换、板 18 只停自动判定），并同步 `tools/tests/test_graduation_manual_rules.py`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md`、`docs/agents/graduation-exam-board-plan.md`、`docs/agents/game-flow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【隐士（174）· 外来者 3 名仍被判「配比不符」】用户报：翻云覆雨（板 21）12 人局，实际发放「外来者 3 名、镇民 6 名、爪牙 2 名、恶魔 1 名」（基础 7/2/2/1 + 方古 +1，隐士按 -0），点【游戏正式开始】被拦「允许开始游戏的外来者数量为 2 名，当前为 3 名」。根因是同一个口子在两条路径上相反：① 随机一键发牌 `BOTC_Deal()` 把 `g_cpHermitPool` 算在 `BOTC_CompPlanReset()` **之前**，Reset 把它清回 false 后没有再赋值，于是本板永远走「剧本里没有别的外来者 → 隐士 -0」分支，实际发放比校验侧多 1 名（配比提示里那句「剧本里没有别的外来者」就是被清零后的假状态）；② `BOTC_StartCompCheck()` 反过来把隐士一律按 `oc - 1` 预扣，两边口径相反。修法：`BOTC_Deal()` 的池子赋值挪到 Reset 之后、`BOTC_CompPlanBuild()` 之前（与手动配板 `BOTC_RsQuotaUpdate()` 同序同口径）；开局校验新增 `BOTC_OutsiderAllowMatch(oc, real, maxOut, gf, bal, sent, huntsman, hermit)`，把隐士的 -0 / -1 和教父 ±1 / 气球驾驶员 0~+1 / 哨兵 -1~+1 / 巡山人 0~+1 放进同一套离散枚举（`oc >= 2` 才允许 -1 分支，只剩 1 格时那一格留给隐士本人），`BOTC_OutsiderSetupMatch()` 本身不动；唯一保留的隐士硬错仍是「真身在座却算出 0 名外来者」。炼金术士的设置阶段型 `oc ± N`（20 / 39 / 126）按原规则叠加、不再与隐士预扣互相抵消；男爵 / 教父 / 赶尸人 / 限 / 方古 / 亡骨魔 / 饕餮 / 气球驾驶员 / 隐士 / 哨兵 / 提丰 / 卡扎力 / 军团 / 小怪宝 / 无神论者的校验口径均不变。核对结论：魔典中心那行「镇7 外2 爪2 恶1」是 `BOTC_BoardInfoRender()` 按人数查 `g_tcTab / g_ocTab / g_mcTab` 的**基础配比表**，不是本局实际配比，也不是校验数据源；本局实际数量以「【配比】实际发放」那条为准，本次不改该显示。新增 `tools/tests/test_hermit_start_check_direction.py`（8 条，含板 21 三外来者误拦回归、无隐士仍严格、单格不减、与教父 / 哨兵叠加、池子赋值顺序），并同步 `tools/tests/test_hermit_outsider_quota.py`、`tools/tests/test_alchemist_stage_ability.py`、`tools/tests/test_tools.py` 中依赖旧「一律 -1」口径的用例与 `docs/agents/game-flow.md`。本轮未 build、未实机。
- 【疯子助手（175）· 转发文案双层包装】`BOTC_LunInfoShareText()` 里用 `StringSub(core, 1, 10) == "【信息】你得知"` / `(1, 4) == "【信息】"` 判断前缀，但 Galaxy 的 `StringLength` / `StringSub` 按 UTF-8 字节算，这两个切口是字符数思路，判断永远不成立，实机转发出来是「【信息】疯子得知「【信息】你得知座位X 是爪牙。」。」。现在改成用同一段字面量取字节长度（`StringLength("【信息】你得知")`）后再比前缀，去句末句号也只按完整三字节单元切，转发只剩一层「【信息】疯子得知「…」。」；新增 `LunaticHelperShareTextTests` 7 条（两种前缀、无前缀、无句号、单层包装、空串、接线守卫）锁定格式。
- 【疯子助手（175）· 爪牙收到的「疯子是谁」串成了假疯子座位】说书人在首夜给疯子填了一格「假疯子」之后，175 会把这条「疯子得知 X 是疯子」原样转发，`X` 用的是说书人乱填的假座位，爪牙因此拿到一个不是疯子的玩家。现在「假疯子」（`BOTC_ManInfoOk` 的 kind 23）改为只经 `BOTC_LunInfoSeatSend()` 发给疯子本人，不再转发给爪牙 / 恶魔；爪牙看到的「疯子是谁」改由新增的 `BOTC_LunIdentityToMinions()` 用 `BOTC_RealLunaticSeat()`（疯子真实座位）单独发一条，文案与恶魔在正常夜序里收到的那句逐字一致。假爪牙 / 假提线木偶座位仍按说书人填写的内容转发（这两类本来就是「疯子以为的」假身份），不存在串位。
- 【毕业考试（18）· 声称 / 猜测改为与其它剧本同流程，只停自动判定】（用户 2026-12-26，取代 2026-12-25「选中身份只发一条公开声明」的口径）本板的【声称 / 猜测】不再在选中身份那一刻收口：面板照常弹出、存活与已公开死亡的玩家都能正常选身份 → 点头像选座位 → 公聊声称，冷却、每日次数、按钮可见性与座位号 / 死亡状态校验一律与其它剧本相同。只有各入口末尾的「自动判定」按新增的 `BOTC_ClaimManualSkip()`（内部仍只判 `BOTC_BoardManualOnly()`）静默跳过：不自动结算、不自动判胜、不发 token、不给结果 —— 猎手的判定框与自动击杀（`BOTC_SlayAsk`）、精神病患者的驳回询问与结算（`BOTC_PsyAsk` / `BOTC_PsyRedoAsk`）、月之子 / 呆瓜的死亡选择结算（`g_moonPick` / `BOTC_KlutzTargetEvil` / `BOTC_ShowWin`）、猜书生的共享机会与 token 171、猜醉酒的 token 130 与作答面板、猜落难的判胜与「已被猜测」102、戏法师的自动比对与判胜、炼金术士的结果记录、杂耍艺人的「猜对几个」记账与干扰标记、维齐尔的自动统计票数提示、哥布林的自动判胜记账（`g_goblinClaim`）、异教领袖的 20 秒全员投票（`BOTC_CultStart`）都不再执行；每一步停手都改为给说书人一条私聊「【声称】座位X …（本剧本需手动处理）」。`BOTC_PickChoose()` 的 mode 3 不再按板号提前收口，`BOTC_DeclareClick()` 不提前 return；旧的「只发公聊声明」函数（`BOTC_ClaimManualDeclare`）整块删除，只保留一道闸门、不再两套并存。自定义角色声称的板 18 专用拦截同样撤掉（该入口本身只属于自定义剧本板 7）。本板其它静默项未动：`BOTC_ShowWin()` 的静默拦胜、token 自动分配、入夜提醒、说书人工具面板封锁与换座位状态重映射全部保持原样。新增 `tools/tests/test_graduation_claim_manual.py`（32 条：每个入口在板 18 都只公聊 + 只私聊说书人、判定框 / 判胜 / token / 结果一律不出现、冷却与每日次数照常消耗，其它剧本同一函数照常弹判定与结算，闸门只认板号开关），改写 `tools/tests/test_graduation_claim_entry.py`、`tools/tests/test_graduation_manual_rules.py`、`tools/tests/test_custom_role_claim.py`，同步 `docs/agents/game-flow.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/graduation-exam-board-plan.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 行为变更
- 【发送魔典 · 标签统一「魔典上的牌（真身）」】（用户 2026-12-26 当日三次调整，以此为准，取代同日早先「真身（魔典上的牌）」与「以为的身份（真实：真身）」两种口径）`BOTC_GrimShareRoleText()` 只保留一条拼法：外面是魔典真值行上写的那张牌，括号里是 token 认定的真身 —— 认知偏差五类「厨师（酒鬼）」「小恶魔（疯子）」「厨师（提线木偶）」「隐士（悟道者）」「厨师（隐士）」，借用 / 改变身份四类「隐士（食人族）」「刺客（炼金术士）」「士兵（小怪宝）」「隐士（哲学家）」，真身链叠加时括号内按原顺序拼接（哲学家 + 食人族 →「隐士（哲学家食人族）」）。同名不拼括号、只发牌名（带 179 而魔典也写隐士 →「隐士」）；只打 token、魔典上没有牌时只发真身名（如「食人族」「哲学家食人族」），不拼空括号也不报错；普通隐士（没打 179、魔典直接写 174）仍只发「隐士」。「（邪恶）/（善良）」前缀仍加在整条最前、按魔典那张牌的阵营判定；自定义角色守卫（`BOTC_RoleIdValid` 0..1000）不变，发送不再读 `BOTC_SeatTrueRole()`。`tools/tests/test_grim_share_custom_role.py` 扩到 30 条：五类 + 四类逐条断言、哲学家叠加、同名不拼括号、只打 token 无牌、普通隐士、两种阵营前缀与源码不再出现旧格式。
- 【随机不在场身份 · 魔术师（136）退出随机池】`BOTC_BluffRoll()` 的随机黑名单新增 136：剧本里有魔术师、本局又不在场时，说书人点【随机 3 个】（首夜不在场身份弹窗 / 手动发送面板 / 发送不在场身份三种入口共用这一次抽取）都不会再抽到魔术师，空出的位置按原顺序由其它不在场镇民 / 外来者填充，不足 3 个照旧留空。黑名单只写在抽取处，手动选角与手动发送走的 `BOTC_BluffRoleValid()` 一行未改，说书人仍可自己把魔术师发给恶魔 / 疯子 / 告密者。原有口径不变：无神论者 83、酒鬼 14 / 疯子 38 / 悟道者 118、书生 152 / 国王 104、戏子（改）169 仍不参与随机，认知偏差角色与在场角色照旧排除。`tools/tests/test_bluff_roll.py` 新增三条用例（20 个随机种子确认随机池不含 136；真实执行 `BOTC_BluffRoleValid` → `BOTC_RsSelectableRole` → `BOTC_RsStandardRole` 确认手动路径仍可选中魔术师；黑名单只写在 `BOTC_BluffRoll`、手动选角面板不含 136），原黑名单用例并入 136 一并复核其它黑名单角色仍被排除，并同步 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【说书人发起提名 · 补齐两段发言】（用户 2026-12-26）：说书人用【发起提名】选定玩家后不再直接跳到反驳，而是走与玩家提名完全同一条状态机 —— `BOTC_TellerNomPick()` 末尾改为 `g_speechLock = 10` + `BOTC_PhaseSet(3)`，先进入 60 秒「说书人陈述提名理由」（`g_tSpeech`），再由 `BOTC_SpeechAdvance()` 推进到被提名者 60 秒反驳（阶段 4），最后照常 10 秒投票（阶段 5）与原有统计 / 处决顺序；没有复制第二套流程，60 秒时长、前 5 秒跳过锁、投票与处决结算顺序、被提名者相关相克都没有改动。提示行阶段 3 走 `BOTC_NomFromStr()` 显示「说书人 陈述提名理由（最多 60 秒）」并说明由说书人点【强制下一阶段】结束（不会再渲染空名字）；公聊限制里阶段 3 的 `g_nomFrom >= 2` 守卫改为 `g_nomByTeller || BOTC_PosOf(p) != g_nomFrom`，说书人陈述期间只放行说书人，玩家提名的放行口径不变。`tools/tests/test_teller_nomination.py` 由 27 条扩到 39 条（新增两段 60 秒推进、60 秒到点与手动推进同一入口、强制下一阶段不受前 5 秒限制、玩家陈述 / 反驳与自提名单次发言不变、玩家路径源码不含说书人分支等），并同步 `docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/teller-nomination-and-mass-pointing-plan.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【最后一推提醒 · 只私聊说书人】触发条件与出场时机不变（天亮结算后按公开存活 4 人 / 3 人各提醒一次，当夜排队复活的玩家仍算活人），改的是投递渠道与文案：删掉两条 `BOTC_PubAnnounce`（公聊 + 全场字幕），也不再走 `BOTC_NoticeKeep`，整条提醒搬进新函数 `BOTC_FinalPushRemind()`（由 `BOTC_NightGo()` 的白天分支调用，阶段仍记在 `g_finalPushDone`，同一触发点每局只发一次）。文案统一为「【最后一推】当前场上存活 X/Y 人，可能为最后一推，建议适当延长本日的公聊时间。」，X 取判定时点的 `BOTC_AliveCountForFinalPush()`、Y 取新增的 `BOTC_SeatCountForFinalPush()`（与 X 同口径数 `g_seatOn`，不写死），「本日若不能找出并处决恶魔，邪恶阵营可能获胜」这类结论整段删除。新增 `tools/tests/test_final_push_pm.py`（12 条）：公聊 / 字幕不再出现该提醒、私聊说书人有且仅一次、人数取真实存活数、旧「邪恶阵营可能获胜」文案已不存在。同步 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【疯子助手（175）· 首夜告知改成三步固定顺序】① 全场真爪牙（提线木偶除外）先得知「疯子是谁」，取疯子本人真实座位，`g_lunIdentityToMinions` 保证一局一次（`BOTC_ResetGameVars()` 清零，军团支线也补调一次）；② 这些爪牙再得知疯子被告知的假爪牙座位，含原本就发给疯子的假提线木偶座位（`BOTC_LunInfoAddFake()` → `BOTC_LunInfoShareToMinions()`）；③ 恶魔不再收疯子的假爪牙 / 假提线木偶座位。两类信息各发一条私聊，不合并。恶魔自己在正常夜序里由 `BOTC_NotifyDemonsLunatic()` 得知「谁是疯子」，属于原有环节，本次一行未改。收件人统一走 `BOTC_LunInfoMinionSeat()`：真爪牙（team 2）且不是提线木偶、不是疯子本人 / 认知偏差隐士，与「假身份去重排除本人」同一口径；书生在场 / 假国王这类其它疯子信息仍按旧口径同步给真爪牙 + 真恶魔（`BOTC_LunInfoShareToEvil()`，文案抽出为 `BOTC_LunInfoShareText()`）。疯子本身的能力结算、假身份去重（`BOTC_LunFakeSeatClean()`）与恶魔夜序均不变。三处播报同步收口：开局公屏与自定义剧本页点选该角色时的公屏统一成一句「【私货商人·疯子助手】疯子获得的爪牙 / 提线木偶信息，所有的爪牙也会同时得知。」（公屏不展开细节），说书人私聊说明保留三步细节、不再复述「所有真恶魔和真爪牙也会同时得知」；新增 `tools/tests/test_lunatic_hermit_bias.py` 的 `LunaticHelperRecipientTests` / `LunaticHelperShareTextTests` / `LunaticHelperWiringTests` 共 20 条（爪牙收到真实座位、假疯子座位不转发、三段顺序、提线木偶不收、恶魔不收假爪牙座位、假提线木偶仍发给疯子与爪牙、一局一次、175 关闭不发、只有隐士时不发空信息、接线守卫），同步 `roles/role_175_lunatic_helper.json`、`docs/agents/game-flow.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【认知偏差 token · 配板阶段不再拦截，合法性前移到游戏正式开始】说书人在配板 / 摆位阶段给座位打「是酒鬼」8 /「是疯子」49 /「是提线木偶」118 /「是悟道者」140 /「是隐士」179 时，不再即时弹「只能标记在镇民 / 恶魔 / 外来者 / 善良角色上」：`BOTC_TokToggleAt()` 的手动增删、`BOTC_PickCogToggle()` 的阵营勾选、`BOTC_PickCogApplyPending()` 的先点后选三处都加上 `g_started` 守卫，正式开局前只负责摆牌，说书人可以先放 token 再改身份。合法性统一由 `BOTC_StartCompCheck()` → `BOTC_CogTokenPlaceErr()` 在进入首夜前校验并提示；`BOTC_CogTokenPlaceErr()` 由四类扩到五类：新增「是隐士」179 的复数检查、认知身份必须是镇民（酒鬼认知，排除 118）/ 恶魔（疯子认知）或普通隐士直接写 174、不能与 118 / 140 同座位；同时把原本只在配板阶段拦的两条补进开局检测 ——「是疯子」49 不能以为自己是小怪宝 112、「是提线木偶」118 不能以为自己是酒鬼 14 / 疯子 38。局中手动增删与认知偏差面板仍即时校验；正式开局前的 token 白名单、其它角色和其它既有校验一律不放宽；自定义剧本（7）与毕业考试（18）继续沿用既有「开局检测直接放行」策略。新增 `tools/tests/test_cog_token_defer_start.py`（17 条：179 三种合法放置、179 叠酒鬼 / 悟道者 / 118 / 140 与复数报错、49→112、118→14 / 38、四类旧报错与 174 门不回归、三处配板入口的 `g_started` 守卫、开局唯一调用点），同步 `docs/agents/ui-and-sessions.md`、`docs/agents/game-flow.md`、`docs/agents/roles.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。

### 界面与操作
- 【赋予能力 · 全部角色 + 自定义角色提示】选能力面板（`BOTC_GrantRoleOpen()`，mode 34）底部新增【全部角色】：点它切到新函数 `BOTC_GrantRoleOpenAll()` 打开的模式 65 全角色分类面板，布局与全员追忆（板 13）共用同一套 `BOTC_PickUseCategory()`（镇民 / 外来者 / 爪牙 / 恶魔 + 单类翻页），角色池由新增的 `BOTC_GridBuildGrantAll()` 提供，覆盖全部内置角色 0..300 中带自动化能力的角色（含不进普通板池的 172 酿酒师 / 174 隐士 / 179 公主 / 180 亡魂 / 181 暴乱）；同一格在模式 65 显示【本剧本】，点一下回到当前剧本列表。筛选统一收口到新增的 `BOTC_GrantRolePickable()`（排除 143..146 占位身份、传奇 team 4、奇遇 team 5、未分配编号），`BOTC_GrantApply()` 的入口守卫由写死「`> 172` 只放行 175 / 182」改为读这一个判定，因此 172 与 179 / 180 也能真正赋予。自定义角色（301..500）没有自动化能力：在网格里点它只提示「自定义角色「X」没有自动化能力，不能赋予；请改选内置角色。」并留在面板，`BOTC_GrantApply()` 对自定义角色单独给同一句原因，不再并到「先选择一个要赋予的角色能力」。两个选能力模式下【禁言】/【踢出玩家】不再显示（与【使用技能】面板一致），底部这一格留给新按钮。新增 `tools/tests/test_grant_role_all_panel.py`（16 条：可赋予角色判定、全角色面板四类池、`BOTC_GrantApply` 四种提示、按钮仅在 34 / 65 出现、分类布局与点击接线），并同步 `tools/tests/test_riot_181.py` 的入口守卫断言与 `docs/agents/ui-and-sessions.md`、`docs/agents/roles.md`、`docs/agents/game-flow.md`、`docs/agents/function-navigation.md`、`docs/agents/regression.md`。本轮未 build、未实机。
- 【说书人工具 · 四点调整】①【伪造魔典】改为始终可见：`BOTC_FakeBtnRender()` 去掉「本板含间谍 18 / 寡妇 75」条件（`BOTC_FakeOpen()` 的同一条门槛一并删除），主面板打开就显示，选剧本阶段与收件人 / 发送子模式仍收起；②【锁定胜负】只停自动结算：`BOTC_ShowWin()` 闸门改为 `g_winLocked && !g_manualWin`，`BOTC_WinAdminClick()` 的【善良胜利】/【邪恶胜利】/【平局】不再被锁定拦下，自动判胜路径继续只私聊说书人一条「本次自动判胜被阻止」；③【全体指认】点击后先公聊预告「5 秒后开始全体指认，请在魔典上选择你指认的玩家座位」，`g_pointWaitSec = 10`（0.5 秒一拍）由 `BOTC_PointWaitTick()` 递减，5 秒后 `BOTC_PointBegin()` 才进原来的 10 秒倒计时，预告期间不打开魔典、不记账、重复点击不重置，条件中途变化即作废；④按钮读序改为自定义文本 → 玩家号 + 身份 → 发送互认 → 快捷发送互认 → 赋予能力 → 伪造魔典（x=315）→ 锁定胜负（x=885）→ 添加传奇角色 → 博学小助手 → 全体指认，【关闭】位置不变。新增 `tools/tests/test_teller_tools_panel_layout.py`（15 条）并扩充 `tools/tests/test_mass_pointing.py`（5 秒预告 8 条）。本轮未 build、未实机。

### 缺陷修复
- 【隐士（174）· 带认知偏差换座位后不再退化成普通隐士】换座位时「是隐士」179 与「以为的角色」都跟着格子对调，但记录隐士座位的 `g_hermitSeat` 没有跟着换，导致原座位被 `BOTC_SeatTrueRole()` 的首条判定读成 174 —— 接手的那名玩家会显示成没有认知偏差的普通隐士。现由 `BOTC_SwapPerSeatRuntime()` 与「以为的角色」一起按 x↔y 重映射，换座位（`BOTC_SeatSwap`）与换说书人（`BOTC_TellerHandover`）两条入口共用。新增 `tools/tests/test_hermit_cog_panel.py`（30 条），同步 `roles/role_174_hermit.json`、`docs/agents/game-flow.md` 与 `docs/agents/function-navigation.md`。本轮未 build、未实机。

## 2026-12-25

### 新功能
- 【相克 · 炼金术士（95）× 召唤师（150）】按三条纠偏后的口径实装：剧本同时含 95 与 150 时，随机配板 `BOTC_AlcSummonerDealPrepare()` 记相克局，`BOTC_PickBoardRoleKind()` / `BOTC_PickBoardLastResort()` 的四处爪牙抽取一律跳过 150（召唤师不在场）；配板收尾 `BOTC_AlchemistSummonerEnsure()`（排在 `BOTC_SummonerInitialSetup()` 之前、幂等）把真身炼金术士的能力固定为召唤师（`g_alcBorrowBy` 写 150、token 123、魔典标记改成召唤师）并直接私聊告知本人「你得知召唤师」。**开局与召唤师本人同一口径 0 恶魔**：`BOTC_SummonerInitialSetup()` 不再为这条相克提前返回，照常「移除初始恶魔 → 补一名镇民 → 置待召唤」，`BOTC_LmStartErr()` / `BOTC_LmDetectNoDemon()` 用 `BOTC_AlcSummonerJinx()` 与「有无神论者 / 150 在场」并列放行 0 恶魔，前两天没有恶魔在场游戏不结束。首夜 `BOTC_WakeApply()` 两处 `BOTC_AlcBorrowOpen()` 都被 `!BOTC_AlcSummonerForced()` 拦下，说书人不再挑能力；**他不获得伪装**：`BOTC_BluffSummonerMode()` 在相克局返回假、`BOTC_BluffSendToDemons()` 跳过该座位、首夜提醒只留一条说明。能力使用复用召唤师流程：`BOTC_ComboResolve()` 的 150 分支交给 `BOTC_AlcSummonerPickResolve()` —— 只选恶魔角色、不选玩家（`BOTC_SkillRender()` 隐藏目标1 槽并改标题、`BOTC_SkillConfirmCore()` 不要求目标），选定后由说书人在魔典上决定哪名玩家变成邪恶恶魔；**任何恶魔角色都可选**（允许与场上已有恶魔重复，不再按「已在场」挡），选定即生效并消耗，只有中毒 / 醉酒才不生效（但仍消耗）。同时统一召唤师本体的选角口径：`BOTC_SummonerSummon()` 删掉「该恶魔已在场 → 本次召唤无效」分支与 `BOTC_SummonerRoleOnField()` 函数，同名恶魔可共存，出现第二名存活恶魔照常走「生死无常」。判胜全部走通用口径：第三个夜晚之后 `g_summonerPending` 清零、`g_summonerDone` 置真，天亮时 `BOTC_CheckWin()` 的「场上没有活着的恶魔」分支按通用文案判善良胜，进入白天时场上有恶魔存活则不判；这不是召唤师 / 炼金术士的专属胜利。`BOTC_CheckWin()` 入口的 `BOTC_AlcSummonerDeathJudge()` 保留：他在这次选择完成之前「确定死亡」→ 邪恶阵营获胜（先于通用无恶魔判胜）。差异说明：现有内建板没有任何一块同时含 95 与 150（95 只在板 8「横行霸道」，150 只在板 18 / 20，且板 18 不提供随机配板），所以这条相克目前只在自定义剧本（板 7，角色池 `0..500`）里能被触发，本次未改任何板子角色清单。新增/改写 `tools/tests/test_alchemist_summoner_jinx.py`（36 条），同步 `roles/role_150_summoner.json`、`roles/role_095_alchemist.json`、`docs/agents/role-index.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【相克 · 炼金术士（95）× 七个爪牙】寡妇 18 / 间谍 75 / 亡魂 180 / 提线木偶 93 / 主谋 42 / 街头风琴手 140 / 蛊雕 162 全部实装：随机配板 `BOTC_AlcJinxDealPrepare()` 先从剧本爪牙池抽一次「炼金术士本应获得的爪牙能力」，命中即按相克改写 —— 配板抽人时 `BOTC_AlcJinxForceMinion()` 把第一个爪牙名额直接发给相克角色（仍占爪牙名额，总人数与阵营配比不变；主谋相反，`BOTC_AlcJinxBanMastermind()` 让 `BOTC_PickBoardRoleKind()` 三处与 `BOTC_PickBoardLastResort()` 一处跳过 42），配板收尾 `BOTC_AlchemistJinxEnsure()` 让炼金术士本局**没有任何借用能力**（不写借用记录、不打 token 123、不改魔典标记），首夜只告知「你本应获得XXX的能力」，在场 / 不在场 / 醉酒等效果按规则内部处理；寡妇 / 间谍 / 亡魂 / 蛊雕 每次处决后只能公开猜测命中的那一只，猜对则恶魔当晚必须选择该角色；街头风琴手那条在两人都清醒时给双方各打一枚通用「醉酒」token；7 只全部从说书人「给炼金术士选能力」面板黑名单掉（隐藏按钮 + 模式 21 拒绝落地 + 候选不列）。未命中相克时，抽到的爪牙能力在配板收尾固定并直接告知，首夜不再由说书人挑。召唤师那条相克优先；设置阶段型分支（男爵 20 / 教父 39 / 赶尸人 126 / 限 147）同样优先 —— 剧本含这四个之一时 `BOTC_AlcJinxDealPrepare()` 开头直接 return，这条整段不跑，同一局只命中一条、不会先后发两次能力。新增 `tools/tests/test_alchemist_jinx_7roles.py`（54 条）。
- 【炼金术士（95）· 设置阶段型爪牙能力改为配板随机固定并真正生效】男爵 20 / 教父 39 / 赶尸人 126 / 限 147 这四条爪牙能力改的是「本局发多少外来者」，旧口径要等首夜由说书人在面板里挑，那时座位已经发完，只能事后改牌，容易留下「数量按基础配比、开盘校验按男爵 +2」的静默偏差。现在整条链路前移到配板：剧本含 95 且同时含这四个之一时，`BOTC_AlchemistStagePick()` 在配板阶段等概率四选一固定他本局获得哪一个（教父的 ±1 方向同时用 `RandomInt(1, 2)` 掷定），`BOTC_SetupAdjustRun()` 收尾、巡山人 / 唱诗男孩之后由 `BOTC_AlchemistStageEnsure()` → `BOTC_AlchemistStageCompose()` 把数量效果**真正落到座位**（男爵外来者 +2 / 镇民 -2、教父 ±1、赶尸人外来者 -1 / 镇民 +1、限按现有 `BOTC_KazOutsiderRoll()` 的 0 / 1 / 2 / 3 概率表取**绝对值**且不再叠加其它 ± 修正；差值多退少补，同步 `g_scrUsed` 与 `BOTC_SetSeatRole()`，随机配板与手动配板的【随机选择】共用同一入口）。随后 `BOTC_AlchemistStageGrant()` 直接发放能力：`g_alcBorrowBy` 写该爪牙、打「是炼金术士」token 123、说书人真值行改成该爪牙、私聊告知本人「你获得的能力是【X】」，**首夜不再弹「选择借到的爪牙」面板**（魔典标记已不是 95，`BOTC_WakeApply()` 的 `r == 95` 自然不成立）；`BOTC_ConfirmDeal()` 再调一次做兜底，名额校准有 `g_alcStageDone` 防重复、告知有 `g_alcStageGrant` 防重复。这是**真实获得**能力，与召唤师及七条「改为角色一定在场 / 不在场」的相克明确区分：教父的首夜外来者信息与「外来者白天死亡当晚击杀」走 `r == 39` / `BOTC_RoleEffInPlay(39)`，赶尸人的邻座活尸走 `BOTC_CorpseWalkerWorks()` → `BOTC_HasAbility(126)`，限的大限走 `BOTC_XaanCanAct()` → `BOTC_HasAbility(147)`（`BOTC_XaanSetupSync()` 的初始外来者播报同时认这份记录）。开局配比校验 `BOTC_StartCompCheck()` 读同一份记录（`BOTC_AlchemistStageHas()` / `g_alcStageGfPlus`），借到限时与真限同口径 `skipOut`，不会出现「配板按 A、校验按基础配比」的静默偏差。叠加口径：与真身同名角色按**两份独立叠加**（真男爵 +2 与炼金男爵 +2 共 +4、真赶尸人 -1 与炼金赶尸人 -1 共 -2，校验侧同样两份）。互斥：剧本同时含 95 与 150 时 `BOTC_AlchemistStageBranch()` 直接返回 false，整条让位给「炼金术士 × 召唤师」相克，同一局只命中一条；军团 / 无神论 / 卡扎力 / 堤丰之首 / 真限局的外来者口径另算，只私聊说明不叠加；酒鬼 / 提线木偶 / 悟道者「以为自己是炼金术士」的那一格不算（`BOTC_SeatOfRole(95)` 读真身）。新增 `tools/tests/test_alchemist_stage_ability.py`（41 条），同步 `roles/role_095_alchemist.json`、`docs/agents/role-index.md`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【局内换座位 · 恢复并做扎实】入口【换座位】（左上角，进入剧本后给每名玩家）+ 请求框沿用旧版交互：点座位 → 对方 15 秒内点【同意】才互换，超时自动拒绝。窗口收窄为「进入剧本、取名结束洗完座之后」到【游戏正式开始】的 10 秒倒计时出现之前：倒计时一出现，点按钮只提示「开场倒计时开始后不能换座位」并 `BOTC_SeatSwapClearAll()` 清掉选座 / 待应答 / 请求框；正式开局后按钮收起。硬限制：只有「玩家 ↔ 玩家直接互换」一种形态，两端都必须是有效玩家座位（`2..13` 且在座真人），说书人座位（格子 1）、空位、假座位一律拦下并提示，说书人本人也不能发起；不提供移动 / 复制 / 单向换位。`BOTC_ConfirmDeal` 不再关闭换座（确认发放仍在窗口内）。一次性解决四个已知问题：① 身份可见性由 `BOTC_AfterSeatChange()` 按「换座后的座位 → 玩家 → 身份」重绑，非说书人只看得到自己那一格；② 身份 / token / 死标 / 阵营 / 状态随列对调迁移、旧格不残留，`BOTC_SwapPerSeatRuntime()` 补齐 `g_hermitBelieveRole` / `g_selfRoleAuto` / `g_philoRoleBy` / `g_alcBorrowBy` / `g_pixieSeatBy` / `g_nomFromOf` / `g_nomGood` / `g_hatQ` / `g_guhuoGrantSeat` / `g_limaoTarget` / `g_pickAttachSeat` / `g_boom*` / `g_point*` / `g_fid*` / `g_wraith*` / `g_hag*` / `g_cann*` / `g_dsSrc` / `g_minstrelDrunk` 等 49 个按格数组（补 `[SEAT]` 标注），派生缓存 `g_pairRole` / `g_pairSubImp` 作废重算、`g_grimSnapMark` 快照按列对调；③ 新增 `BOTC_SeatSwapTextRebind()` 把 `g_pmLog` / `g_chatLines` / `g_pubLog` 里两个 `玩家N` 占位名互换，历史日志 / 私聊 / 结算记录仍指向同一个人、只换成新座位号（`BOTC_SeatLabelSwapText()` 按「玩家 + 完整数字」解析，避免前缀误伤与二次互换）；④ 公聊 / 私聊前缀、投票、发言顺序继续按 `g_lab[当前格]` 取号，跟着换座走。换局 / 重开（`BOTC_ResetGameVars`）、退回剧本选择（`BOTC_BoardOpen`）、进入剧本（`BOTC_BoardFinish`）、切阶段（`BOTC_SwapCancelAll`）都会清空换座状态；说书人工具与 `BOTC_TellerHandover` 不受影响，`BOTC_SeatSwap` 不再切板、不碰格子 1。`opts/swp` 缺 key 时改为默认开启，说书人仍可在【游戏配置】里关闭。**联动**：局内按钮显隐与发起都读同一份 `g_swapOn`（存储仍走 `opts/swp`，未另造状态）；开关关闭时局内不显示【换座位】按钮，`BOTC_SeatAskStart` / `BOTC_SeatAskSend` 只回「换座位功能未开启。」且点座位不进入请求流程；换座进行中关闭开关，`BOTC_SwapCfgClick` 立即 `BOTC_SeatSwapClearAll()` 清掉选座 / 待应答 / 请求框。新增 `tools/tests/test_seat_swap_restore.py`（36 条，含开 / 关、关闭时按钮隐藏与点击拒绝、关闭时清理进行中状态），同步 `tools/tests/test_click_panel_phase.py`、`tools/tests/test_tools.py` 的死 UI 清单，以及 `docs/agents/architecture.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 和 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【毕业考试（板 18）· 说书人工具改为入口级关闭】同日的按钮级拦截再往前挪一层：本板点【说书人工具】由 `BOTC_SpecOpen()` 第一句直接拒绝，只回同一句「本剧本不使用说书人工具，请手动处理。」，不再先摊开面板再逐个按钮拦（面板的其它还原点 `BOTC_SpecSeatShow()` / `BOTC_PickChoose()` / `BOTC_TellerPickBack()` 都是入口下游，本板不可达）。原 `BOTC_ToolPanelBlocked()` 整体保留作兜底，但撤掉了入口 `g_specBtn` 分支（入口已源头拒绝，留着就是走不到的死判断）；面板【关闭】仍可用、入口按钮照常显示且点击有反馈，不新增不可达控件。`tools/tests/test_board18_no_teller_tools.py` 同步为 19 条并新增入口用例（板 18 拒绝且不摊开任何面板、其它剧本照旧打开、闸门位置最早、入口不得留在兜底里）。
- 【传奇角色面板 · 局内文案与赛前候选】局内说书人工具面板的按钮文案改为【添加传奇角色】（局内只能中途加入传奇角色，奇遇开局就定好、局内不可改），面板标题沿用「添加传奇角色（可中途添加）」；赛前浮钮仍叫【添加传奇/奇遇角色】、标题「添加传奇 / 奇遇角色（本板子带的）」，因为赛前确实还能配奇遇。列表取值统一走新增的 `BOTC_LegListCount()` / `BOTC_LegListRole()`（面板与 ▲▼ 翻页共用）：局内 = 中途白名单，赛前的板 18 只列骗人精（182），天使 177 / 革命者 178 / 邪恶茶会 173 不再列候选（`g_boardLegacy` 数据表不动，称号侧判定不变），182 仍可在赛前关掉。
- 【毕业考试（18）· 声称入口放开】此前「白天声称去自动化」的收紧只应取消自动结算与弹窗，却被写成了点击即 return，把声称入口一起关掉了。现在【声称 / 猜测】与【死后声称】在本板照常打开面板，存活玩家与已公开死亡的玩家都能正常发起声称；选中身份后只发一条公开声明（新增 `BOTC_ClaimManualDeclare()`：公聊 + 字幕一行「X 公开声称自己是【身份】」+ 说书人私聊一行「判定由你手动完成」），不进入点头像 / 选人、不弹判定与输入 / 结算面板、不写 token、不改身份与能力层、不结算胜负，判定仍由说书人在私聊 / 公聊里手动完成。闸门下移到 `BOTC_PickChoose()` 的 mode 3（在 169 / 181 / 猎手 / 造谣者 / 杂耍艺人 / 月之子 / 呆瓜等所有自动化分支之前），`BOTC_DeclareClick()` / `BOTC_DClaimClick()` 提前 return 的板 18 分支已删除；「猜落难 / 猜书生 / 猜醉酒」按猜测措辞播报，不写成「声称自己是」。其他剧本不受影响。
- 【称号系统 P1 · 称号切换入口】称号切换放进现有【玩家配置】面板下半部分（说明行 `g_jrTitleLbl` + 最多 17 颗按钮 `g_jrTitleBtn` / `g_jrTitleBtnId`，面板高度 470 → 550、底部【积分商店】/【关闭（保存）】下移到 y=494），**不新增称号面板、不加选剧本页独立按钮**。列表第一项固定「不显示称号」，其后按 `title/t0..t15` 槽位顺序只列**自己已获得**的称号（`BOTC_TitleCountOf() > 0`），按钮文案加 `> ` 标记当前项，说明行显示「当前「称号名」」/「当前不显示」；没有称号的玩家整块隐藏。内容全部来自 `BOTC_TitleName()` 与 `title` 段，上限 `c_titleMenuMax = 17`（1 + 16 槽），未来新增称号不需要改 UI。归属：按钮按物理玩家各建一份、只对本人可见，点击者 `p` 就是写盘账号，说书人没有代改别人的入口，说书人自己的称号也在自己那份面板里改。点一下立即 `BOTC_TitleSetSel()` → `BOTC_AcctSeal()` → `BankSave()`，再 `g_chatVer += 1` 并按 P0 路径对本人聊天窗 `BOTC_ChatRender(p)`，选剧本页公聊前缀当场生效，不必重开面板或重进地图。存储新增 `title/sel`（0 = 不显示；**缺 key 的老档按第一个已获得称号回退**；失效 id 按不显示处理；负数按 0 读），**不并入** `acct` 14 键校验和，`tools/bank_audit.py` 的 `KNOWN_KEYS["title"]` 已登记 `sel`。与 P0 显示口径一致：只在 `g_boardOpen` 生效，局中（取名 / 准备 / 对局 / 结算）整块隐藏，万一收到点击 `BOTC_TitlePick()` 拒绝并提示「称号只能在选剧本页切换，进入剧本后不能修改。」。新增 `tools/tests/test_title_menu_p1.py`（35 条：有 / 无称号、切到不显示、写档与刷新、老档缺字段回退、说书人不能改他人、局中不可用、列表随称号数量扩展、审计 `sel`、接线与不写死称号名），同步 [title-system-plan.md](docs/agents/title-system-plan.md)、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【毕业考试（板 18）· 局内说书人工具全部禁用】本板「自动化交回说书人」再收紧一格：说书人工具面板里的按钮点下去不再执行任何功能，也不进入等待状态，只给说书人一句统一提示「本剧本不使用说书人工具，请手动处理。」。被禁用 = 面板入口【说书人工具】`g_specBtn` +【自定义文本】`g_specBtn1`、【玩家号 + 身份】`g_specBtn2`、【发送互认】`g_specRecogBtn`、【快捷发送互认】`g_specQuickBtn`、【赋予能力】`g_specGrantBtn`、【伪造魔典】`g_fakeOpenBtn`、【锁定胜负】`g_winAdminLockBtn`、【添加传奇/奇遇角色（可中途添加）】`g_specLegacyBtn`、【博学小助手】`g_scholarBtn`、【全体指认】`g_pointBtn`，以及【发送特定信息】子模式的 `g_specInfoClear` / `g_specInfoOk` / `g_specRoleBtn[0..5]`。拦截只有一处：`BOTC_ClickDo()` 顶部（`BOTC_BrewerAskClick()` / `BOTC_ClickPanelShared()` / 提名阶段与自由两段分发之前）新增 `BOTC_ToolPanelBlocked(p, c)`，命中即 `return true`，所以提名阶段和夜间不会各漏一份，`BOTC_ClickPanelShared()` 里的【代理座位】也一并拦到；被判定的条件只有 `BOTC_BoardManualOnly()`（`g_board == 18`）与 `p == g_teller`。面板【关闭】`g_specClose` 保持可用（只收面板，拦掉会卡在桌上）；【代理座位】`g_specProxyBtn` 与【小提琴手】`g_fidBtn` 已在同批 feat/st-tool-remove-proxy-violinist 里整颗删除，拦截表里不再保留这两个判断；赛前右上角【添加传奇/奇遇角色】浮钮 `g_legBtn`（板 18 默认开启的 182 骗人精要在开局前从这里关掉）、选剧本页、手动配板 / 随机配板、【游戏正式开始】与【宣布胜负】面板都不受影响；【锁定胜负】之所以要拦，是它会把说书人的手动宣布一起锁死。【使用技能】不在这块面板里，但入口（说书人点自己那一格）原本已有板 18 闸门，只提示「无法使用技能」。工具派生的小面板没有第二个入口：赋予能力 / 发送互认 / 伪造魔典 / 博学小助手 / 传奇列表 / 全体指认 / 小提琴手的入口函数只从被拦的点击分发里调用。新增 `tools/tests/test_board18_no_teller_tools.py`（15 条：每个按钮都拦下且只提示一次、身份卡、【关闭】可用、非说书人无提示、其它 12 块板不受影响、点击不写状态、面板按钮清单与拦截表一致、拦截点排在各分发之前、工具入口无第二条点击入口、使用技能闸门仍在），同步 `docs/agents/graduation-exam-board-plan.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 修复
- 【死后声称按钮盖住存活声称 / 猜测】根因是两组入口共用了同一段 UI：死后声称面板借用存活声称 / 猜测的固定槽 57..60 与公共 `g_gridSlot`，魔典上两个按钮又是同一矩形（207,54，240×36）上的两个句柄，只靠「约定不同时出现」维持互斥 —— `BOTC_DeclareRender()` 每个座位只写「该显示的那个」句柄，同一物理玩家在座位表里出现两次（换座残留 / 测试代理）时两边都会被显示，后创建的 `g_dclaimBtn` 就盖住了 `g_declareBtn`。现在改为结构性互斥：① 渲染对每个座位**双向**写 `g_declareBtn` / `g_dclaimBtn` 可见性（死只显示死后、活只显示声称）；② 死后声称换成独立一行 6 格控件 `g_dcSlotBtn[0..5]`（`BOTC_BuildDClaimRow()` / `BOTC_DClaimSlot()`）+ 按玩家快照 `g_dcSlotRole`，不再复用固定槽 50..63、不写 `g_gridSlot`，点击 `BOTC_DClaimRowClick()` 只认自己的句柄后再走统一的 mode 3 分发；③ `BOTC_PickFilter()` 每次打开任何身份面板前按玩家收起这一行，`BOTC_PmPickApply()` 的选座模式收起死后入口。其他剧本同时受益（同一处叠位风险一并修掉）。新增 `tools/tests/test_graduation_claim_entry.py`（20 条），并同步 `docs/agents/graduation-exam-board-plan.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【酿酒师（172）· 跨夜保留补齐】`962649b` 只去掉了同夜限制，天亮 `BOTC_DawnResolveCore()` → `BOTC_NightSkillReset()` 仍调 `BOTC_BrewerRecResetAll()`，预写记录一过夜就被整份清掉；`BOTC_BrewerAskClick()` 末尾又无条件 `BOTC_BrewerRecClear(b)`，点【否】也照样消费。现在新增 `BOTC_BrewerRecNightReset()`（只清 `g_brewRecOffered` 与询问框），天亮改调它，整份清空只留在 `BOTC_Deal()` 换局与 `BOTC_GrimInitData()` 新图；`BOTC_BrewerAskClick()` 只在点【使用】时消费，点【否】/ X 保留记录与「已询问」标记（同一夜不重复弹窗，下一夜该角色唤醒时仍可再问）。`tools/tests/test_brewer_172.py` 由 3 条扩到 12 条（天亮保留且次夜可问、否不消费、使用才消费、同夜不重复询问、换局 / 新图全清），并同步 `docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 行为变更
- 【炼金术士（95）· 能力改为配板阶段定死，首夜不再弹任何选择面板】（用户 2026-12-25，取代同日「首夜由说书人挑借来爪牙」的旧口径）随机配板抽到炼金术士时，`BOTC_AlcJinxDealPrepare()` 就从本剧本爪牙池随机挑一只，`BOTC_AlchemistJinxEnsure()` 在配板收尾写入借用记录 `g_alcBorrowBy`、把说书人真值行改成那只爪牙并打「是炼金术士」token 123 —— 完全不再有「进入游戏后弹窗让说书人选择能力」的入口，也没有首夜改选，说书人要改只能手动改身份标记。**说书人魔典**显示被抽中的爪牙角色标记 + token 123；**玩家自己那份魔典**在 `BOTC_ConfirmDeal()` 按 `BOTC_SeatTrueRole()` 回读 95，只显示炼金术士、不显示借来的爪牙。**首夜告知**改到他自己那一格：`BOTC_NonWakeOrderStep()` 新增 `BOTC_AlchemistInfoNight()` 节点（首夜第 7 位，`ord × 100 + 4`），只私聊「你得知XXX」/相克局「你本应获得XXX的能力」，不唤醒本人、不占唤醒位，同一夜他仍按借来爪牙的夜序被唤醒行动；整夜手动唤醒时由 `BOTC_WakeApply()` 补一次（`g_alcInfoDone` 幂等）。之后照旧按 `BOTC_NightOrderOf()` 读真值行，用那只爪牙的首夜 / 其他夜晚位次唤醒，能力按真实持有生效。删除的旧入口：`BOTC_AlcBorrowOpen()`（模式 21 选角网格）整块移除，`BOTC_PickChoose()` 的 mode 21 落账、`BOTC_PickModeRoleAllowed()` / `BOTC_PickModeGrantsAbility()` / `BOTC_PickModeAttachSeat()` 等处的 21 分支、`BOTC_WakeApply()` 两处弹窗、`BOTC_AlcJinxBorrowBanned()` 与 `BOTC_AlcJinxNoAbility()` 一并删除，酿酒师也不再给 95 提供预写（`BOTC_BrewerRoleAllowed()` 加 95）。既有三条分支（召唤师相克、七爪牙相克、设置阶段型）语义不变且继续优先，只是告知时机同样移到首夜第 7 位。**镇民底线自检**：`BOTC_SeatIsMinion()` 对真身 95 直接返回假，修掉借到爪牙能力后被传位（`BOTC_PromoteOpen()` / `BOTC_ImpPromote()`）、被梼杌献祭、进「活着的爪牙」名单的问题；恶魔 / 爪牙互认、邪恶计数、胜负结算、小怪宝选照看者、军团人数、登记层阵营本来就走 `BOTC_SeatTrueRole()` / `BOTC_SeatAlign()`，核对为已正确；换座时 `g_alcSummonerSeat` / `g_alcJinxSeat` / `g_alcStageSeat` 随 `g_alcBorrowBy` 一起对调，死亡 / 换身份时借用记录、token 123 与魔典标记一起清理，`g_alcInfoDone` 随新局复位。新增 `tools/tests/test_alchemist_deal_fixed.py`（18 条），改写 `test_alchemist_jinx_7roles.py`、`test_alchemist_stage_ability.py`、`test_alchemist_summoner_jinx.py`、`test_alchemist_borrow_psy.py`、`test_wraith_180.py`、`test_tools.py`、`test_identity_mark_script_scope.py`、`test_cog_exclusive_118.py` 中依赖旧面板 / 配板阶段私聊 / 模式 21 的用例，同步 `roles/role_095_alchemist.json`、`docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/storyteller-notice-plan.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【麻脸巫婆（67）· 生死无常拆成两个时机】说书人决定死亡的那次弹窗（原第②步「生死无常 · 造成死亡」）改为插入夜序：她创造恶魔、结束本次唤醒之后、唤醒下一个玩家之前单独插一步，弹窗在这步弹出并结算，选完（或点【一个也不选】）再继续唤醒下一位。实现走现有夜序插入：`BOTC_HagDemonCheck()` 造出恶魔时记下她的座位 `g_hagEarlySeat`，`BOTC_AutoWakeNext()` 用这个座位自己的唤醒键 `BOTC_WakeKeyOfSeat()`（`ord × 100 + 50`，取不到回落 `BOTC_NightOrder(67) × 100`）当插入键——已排队的 `g_insertWake` 插入唤醒（此时 `bestOrd` 被清 0）、说书人手动唤醒与位次更早的步骤都排在它之前，位次在她之后的角色（含刚造出来的恶魔）都等这一步选完；面板还开着、没选完就点【唤醒下一个】不拦阻，而是视为跳过这一步：`BOTC_HagDeathStepSkip()` 关掉弹窗、已选的目标一律不落地、`g_hagEarlyNight` 仍记成当晚（同夜不再重复插入），然后照常唤醒下一位。新增 `BOTC_HagDeathStepOpen()` / `BOTC_HagDeathStepResolve()`（只落地额外死亡 token 93，不动 `g_hagNoDemonKill` / `g_hagCand[]`）与 `BOTC_HagPhaseClear()`。**「阻止恶魔死亡」（第①步）时机完全不变**，仍在所有恶魔行动结束之后（`bestOrd >= 7000 || best < 2`）；插入夜序已做过的夜晚由 `g_hagEarlyNight == g_nightNum` 判定，第①步候选为 0、圆桌提交与【全部阻止】都不再重复弹第②步，直接 `BOTC_HagResolve()` 结算恶魔刀。召唤师（150）那一路不改（`g_hagEarlyNight` 只在麻脸巫婆造恶魔时记账），仍是第①步 → 第②步连弹。`BOTC_NightSkillReset()` 与 `BOTC_ResetGameVars()` 清 `g_hagEarlyNight` / `g_hagEarlySeat` / `g_hagEarlyOpen`。新增 `tools/tests/test_pit_hag_death_step.py`（25 条：含「没选完就点【唤醒下一个】＝跳过、不落地死亡、同夜不重弹、恶魔刀仍进阻止恶魔死亡」的跳过用例），同步 `docs/agents/game-flow.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【处决后 5 秒锁定 · 进入夜晚】说书人用【处决】真正发起一次处决之后，【进入夜晚】强制锁 5 秒 —— 不论这次处决是否成功、目标最后有没有死亡，计时从点座位处决那一刻起算；锁定期内点【进入夜晚】不执行任何切换，只提示「还需 N 秒才能进入夜晚」，10 拍（0.5 秒一拍）走完由 `BOTC_Tick_Func()` 解锁并提示「已解除：现在可以点【进入夜晚】」。只认按钮路径：`BOTC_ClickDo()` 的两条处决座位分支（说书人那一格 + 玩家座位）在 `BOTC_ExecToggleAt()` 之前调用新增的 `BOTC_ExecNightLockArm()`，玩家座位还要求 `g_seatOn[q] && !g_execUsedToday`，被「每日限处决一次」挡下的点击（当天已处决过、本次不生效）不锁；贞洁者、炸弹人、暴乱 × 无神论者、`-execst` 测试指令等非按钮处决不上锁。门禁落在 `BOTC_NightPending()` 内、`g_nightPend = true` 之前，因此提名阶段与自由阶段两颗【进入夜晚】按钮都被覆盖；夜里→白天（`BOTC_NightGo()`）不受影响。锁定状态 `g_execNightLock` 由 `BOTC_ResetGameVars()`（换局、重开、取消正式开始）与 `BOTC_BoardOpen()`（退出到剧本选择、切换板子）调 `BOTC_ExecNightLockReset()` 清零，不带进下一局。新增 `tools/tests/test_exec_night_lock.py`（18 条：计时 / 取整 / 清零、锁定期点击只提示且不起倒计时、剩余秒数向上取整、tick 递减与解锁提示、分出胜负后不再补解锁提示、两条按钮路径都上锁、每日名额挡下不锁、非按钮处决不锁、门禁位置早于入夜旗、夜里→白天不受影响、两处重置点），同步 `docs/agents/game-flow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【传奇角色面板 · 板 18 局内禁增删 + 骗人精（182）只能开局前设定】`BOTC_LegacyRowToggle()` 新增两道闸门：① 板 18 在 `g_started` 为真时一律拒绝（不能中途加入，默认开启的 182 也不能中途关掉），只回「【毕业考试】本剧本的传奇角色只能开局前设定，局内不能中途加入或取消。」，闸门排在天使 / 革命者 / 小提琴手三条专用分支之前；② 骗人精（182）在**任何剧本**局内加 / 删都只回「【骗人精】只能开局前添加或取消，正式开局后不能中途加入或关闭。」，不改 `g_legacyOn`，且它不进中途白名单（局内列表不出现）。183 小提琴手仍允许中途加入、177 天使按原规则，称号侧「局中开传奇算污染」口径不变。新增 `tools/tests/test_legend_panel_rules.py`（五项口径 + 177 / 183 / 113 不回归）。
- 【称号 · 完美毕业 · 结算阶段实时授予】不再等说书人点【重新开始】才判定：封盘时 `BOTC_TitleFinalize()` 只冻结硬条件（新增 `g_titleDayFinal` 冻结 `g_dayNum`，`g_titleAliveFinal` / `g_titleTellerPid` 口径不变），之后评分陆续到达，`BOTC_RateSubmit()` 在 `g_titleRate5` 加一之后立刻调用新增的 `BOTC_TitleAwardTry()`——第 6 个 5 分到达且其余条件全部满足时当场授予，并往公聊发一条「【称号】… 达成全部条件，获得称号「完美毕业」！」（沿用现有系统信息前缀与句末感叹号）。同一局只处理一次：`g_titleAwarded` 在写盘前先置真，公告因此最多一条；评分只到 5/6 时不置位、不作废，继续保持判定中；第 7 / 8 个 5 分静默跳过，不再写盘也不再播报。原来绑在【重新开始】上的 `BOTC_TitleAwardOnRestart()` 改成纯兜底（判一次后把 `g_titleLive` 置假），自己不发公告，所以不存在两条都会发公告的路径，重开也不会重复播。重复获得（同一说书人已有该称号）改为**完全静默**：不公聊、不私聊、不字幕，也不再提示「已拥有」，`BOTC_TitleBump()` 只保留内部累计次数。`g_titleAwarded` / `g_titleDayFinal` 由 `BOTC_ResetGameVars()` 与 `BOTC_TitleGameBegin()` 一并复位。`tools/tests/test_title_perfect_graduation.py` 扩到 51 条（新增：第 6 个 5 分即授予且公告一条、满 6 分但硬条件不满足不授予、重复获得零播报、重开不重复公告、兜底仍可授予一次、人数 / 传奇污染 / 开局带传奇 / 天数 / 存活 / 平局 / 换说书人 / 退出 / 非手动胜负 / 非板 18 十种不授予、说书人已离开不授予、全脚本只有两个 `BOTC_TitleAwardTry()` 调用点且公告只写在它里面），同步 [title-system-plan.md](docs/agents/title-system-plan.md)、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【毕业考试（18）· 进入剧本三条提示提前】称号获取 / 胜负手动宣布 / 本剧本纯手动三条提示不再等到正式开局入夜：新增 `BOTC_GraduationIntroHints()` 在进入剧本那一刻（`BOTC_EnterScript()` 末尾 —— 取名结束与跳过取名两条路共用，私聊频道刚开放、日志刚清空）私聊说书人各发一条，只发一次（`g_gradIntroHinted`），正式入夜（`BOTC_GameStartGo()`）与每夜入夜（`BOTC_NightGo()`）都不再补发；重开 / 重新进入剧本由 `BOTC_BoardOpen()` 清回假，换局 / 重新配板 / 取消正式开始由 `BOTC_ResetGameVars()`、新图由 `BOTC_GrimInitData()` 清零。`BOTC_ShowWin()` 里「系统判出胜负但要求手动宣布」的 kind 11 逐次提醒此前已删除（自动胜负仍静默拦下、不封盘），本次把 `BOTC_ManualWinHintOnce()` 与其入夜调用整块删除；称号获取提示从选板页本地提示（`BOTC_BoardSelect()`）移入这三条私聊，避免同一条出现两次。三条都只走 `BOTC_PmStore`（说书人私聊），不进公聊、不进字幕；非 18 剧本一条都不发。正式入夜仍保留的板 18 专属提示只有 `BOTC_TitleGameBegin()` 的三条「不具备称号资格」说明（依赖开局快照，本批未改动）。新增 `tools/tests/test_graduation_intro_hints.py`（13 条：三条都发且各一次、只走私聊、进入剧本两条路径、入夜不补发、重开可再发、标记清零点、非 18 剧本零播报、选板页不再弹称号提示），同步 `tools/tests/test_graduation_quiet_board.py`、`tools/tests/test_graduation_manual_rules.py`、`tools/tests/test_title_perfect_graduation.py` 与 `docs/agents/graduation-exam-board-plan.md`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/title-system-plan.md` 及 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【毕业考试（18）· 不再自动分配 token】开局 / 首夜自动打 token 的来源在本板全部不执行、也不播报，全部改由说书人手动放：`BOTC_OpeningMarkSync()`（占卜师干扰项 6 / 半兽人失足 127 / 解谜大师醉酒 129 / 水手·痢蛭·茶艺师·弄臣·酒保·暴风捕手·涡流·隐士等常驻标记）、`BOTC_FirstNightMarkerSetup()` 的三段被动标记（落难少女相克中毒 7 / 村夫醉酒 126 / 暴风捕手免死 133 / 占卜师假干扰项 6）、开局那一刻的 `BOTC_NoDashiiSync()`（中毒 80）/ `BOTC_DxeSetup()`（熟客 135 / 醉酒 136）与 `BOTC_ActorSync()`（醉酒 217）。「开局前阵营 token 已改变」提醒只是转述说书人自己打过的 token，保留；其它剧本照旧。
- 【毕业考试（18）· 不再发「首夜不在场身份」提醒】`BOTC_BluffFirstNightReminder()` 在本板直接返回，不再发那条「本局需要发放的不在场身份：…」汇总；弹窗 `BOTC_BuildBluffAsk()` 与【发送】的实际发放流程一行未改，仍然照旧发放。
- 新增 `tools/tests/test_graduation_quiet_board.py`（14 条：kind 11 不再播、入夜提醒整局一次且重开重置、板 18 不自动打 token 且零播报、非 18 照旧、首夜不在场身份提醒只在板 18 停发而发放逻辑未关闭），并同步 `docs/agents/graduation-exam-board-plan.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【毕业考试（18）· 死亡触发提醒停发】本板不再往说书人私聊逐条播「【毕业考试】【角色名】【座位】玩家名的死亡触发能力（触发类型）：本剧本不自动处理，请你自己在私聊 / 公聊里手动结算。」：帽匠、报丧女妖、瘟疫医生、罂粟种植者、农夫、月之子 / 呆瓜死亡选择、贤者、心上人、理发师九个死亡触发入口的 `BOTC_BoardManualNotice()` 调用整批删除，本板死亡触发全静默；`BOTC_BoardManualOnly()` 早退保持不变，仍不弹面板、不自动结算、不公屏播报，由说书人手动处理。其它剧本（含自定义剧本改全手动）行为不变，仍走原自动化与原有角色播报。提醒去重表 `g_manualHint` 现只剩说书人座位（12）在用（声称 9 / 10 随声称入口放开改发公开声明、胜负 11 改入夜一次性提醒，均已不再调用）。`tools/tests/test_graduation_manual_rules.py` 改为断言板 18 九个入口零播报且闸门先于自动化、非 18 剧本照常弹面板并保留「【心上人】」等原提示（35 条）。同步 `docs/agents/graduation-exam-board-plan.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 调整
- 【称号 · 完美毕业】局中中途加入小提琴手（183）不再算「开启了传奇/奇遇」：新增 `BOTC_TitleMidJoinExempt()`，`BOTC_TitleLegacyPollute()` 只在对局进行中记账，并对 183 直接放行（中途加入与加入后取消都不打污染标记）；开局配板阶段仍由 `BOTC_TitleGameBegin()` 的 `g_titleLegacyN` 快照统计全部 team 4/5（含 183），所以开局就带 183 依旧不具备资格；177 天使 / 182 骗人精 / 178 革命者等其它传奇与奇遇局中打开仍算污染（开了又关也算），板 18 默认开启的 182 骗人精仍需开局前在【添加传奇角色】里关掉。封盘报告在 `g_fidUsed` 为真时于第 ③ 项提示「局中中途加入的小提琴手不计污染」。`tools/tests/test_title_perfect_graduation.py` 新增 8 条用例（开局带 183 计入快照、局中 183 免污染、局中其它传奇 / 奇遇仍打标记、开局前与已封盘不记账、免污染只放行 183），同步 [title-system-plan.md](docs/agents/title-system-plan.md)、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 缺陷修复
- 【炼金术士借到洗脑师 · 疯狂标记】token 71 的「要疯狂成谁」原来只写在私聊里：现在按**来源座位**（真身洗脑师 = 洗脑师自己，炼金借到洗脑师 = 炼金座位）记录并显示，魔典小格与【查看】里的 token 71 小字直接写出角色名，图标仍是洗脑师头像；伪造魔典 / 快照保持「疯狂」原字，不向间谍、寡妇泄露真实角色（新增 `BOTC_CerenMadRoleOf()` / `BOTC_CerenMadChip()`，清除与显示都只认来源座位）。
- 【炼金术士借到镜像双子 · 不再永远配不上对】借用发生在首夜第 7 位，那一刻 `BOTC_RoleEffInPlay(64)` 必为假、之后夜晚又不满足 `g_nightNum <= 1`，64 本身也没有「其他夜晚」位次，导致炼金双子从来拿不到配对。现在模式 21 落账处只要借到 64 就把炼金座位设为双子 A 并弹配对面板（与手动唤醒的 r == 64 分支同一套），说书人当场配对立双子。配对全程只按 `BOTC_SeatAlign()` 的双方有效阵营取反：新增 `BOTC_TwinNeedName()` 供面板标题 / 提示取「善良 / 邪恶」，点魔典填座时同阵营候选当场挡下（`BOTC_TellerSeatFormClick()`），`BOTC_TwinPair()` → `BOTC_TwinAlignOK()` 仍是唯一校验口 —— 不再默认「炼金=善良、只能选邪恶」，炼金被赏金猎人打「邪恶」token 15 转成邪恶后，对立双子可以是一名善良玩家（善良一方被处决仍判邪恶胜）。
- 【精神病患者 · 说书人驳回重选】新增判定 37：声称选定目标后先说书人「是否驳回并让他重新选择」。流程做成循环：**每次声称都照常公聊播报 → 说书人问是否驳回 → 不驳回 / 超时按该目标结算结束；驳回则补播「说书人要求他重新选择一名玩家」→ 他再声称一次 → 又播一次、又问一次**，可多轮直到说书人不驳回。炼金精神病患者无论选谁都弹、驳回后**必须换人**（重复点原目标不算数）；真身精神病患者只要**剧本里同时有炼金术士（95）与精神病患者（84）**就弹（不要求场上真的存在炼金精神病患者），保留原目标也算一次正常声称，同样重新播报、重新追问。两类声称共用 `BOTC_PsyPick()` 里那一句模板，驳回那条不透露最终选择；多轮沿用原声称冷却与当天 `g_psyLockDay` 记账，不额外消耗次数。新增 `g_psyRedoFrom` / `g_psyRedoMust`，随换位迁移、随取消声称 / 跨天 / 新局清空。三条一并新增 `tools/tests/test_alchemist_borrow_psy.py`（23 条：token 71 按来源取角色、伪造魔典不换字、借到 64 当场配对且不再依赖旧门槛、面板 / 填座按有效阵营筛、邪恶炼金配善良对立双子的路径、判定 37 超时按不驳回、驳回必换人、驳回公聊不透露目标、多轮驳回回到新声称且不多耗次数、状态随取消 / 跨天 / 换局 / 换位清空）。本轮未 build、未实机。
- 【哲学家（56）· 单人测试局点【是】没反应】根因是 `BOTC_PhiloOpen()` 把「选一个角色」身份网格投给 `PlayerGroupSingle(g_who[格])`：测试局补出来的假座位没有客户端，网格谁也没看见；询问框在前一行已被 `BOTC_LimitedAccept()` 关掉、成功分支又不写私聊，于是表现成「点【是】没反应，只能点【否】」，而【否】走 `BOTC_SeatPid()` 改投说书人所以有提示。现在网格的投递、`g_pickMode` / `g_pickWho` / `g_pickAttachSeat` 记账、`BOTC_PickFilter()` 统一用操作者 `BOTC_SeatPid(格)`（假座位 = 说书人，正常局 = 本人，行为不变），代理时补 `BOTC_TellerFocus()`；点击分发 `BOTC_PickChoose()` 的 mode 8 改按 `g_pickWho[ob]` 结算（原 `BOTC_PosOf(ob)` 在代理时会落到说书人格 1），mode 5 同样处理。取消 / 右上角 X 的返回栈改为按操作者记账并连同格子一起入栈（`BOTC_NightBackPush` / `BOTC_NightBackRestore`），X 时按记下的格子重开「是否发动」。状态口径：`BOTC_NightLimitUsed()` 的 56 并入 `g_philoUsed`，`BOTC_WakeApply()` 的唤醒入口据此不再弹询问并留一条说明；`BOTC_PhiloOpen()` 开头的静默 `return` 改为私聊说明，`BOTC_LimitedDecline()` 在能力已用掉时不再提示「机会仍然保留」。同结构的侍臣（29）`BOTC_CourtierOpen()` 与工程师（78）`BOTC_EngPlayer()` 按同一口径改为 `BOTC_SeatPid()`；`BOTC_SkillOpen()` 里确认不可达的 r==56 分支删除。新增 `tools/tests/test_philo_proxy_oneshot.py`（23 条：假座位投递说书人、正常局不变、换座、取消两条路径、中毒 / 醉酒浪费后不弹且不静默、侍臣 / 工程师同修、非说书人权限不削弱），同步 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【隐士（174）· 戏子（改）169 的善良判定漏 174】`BOTC_RawSeatAlign()` 里戏子（改）169 在场时把「基础身份善良」的座位锁回善良，条件原来只写 `0..172`，174 隐士被漏掉 —— 隐士身上打「邪恶」token 15 后会真的转成邪恶。现在 174 与 0..172 同口径锁回善良；这是身份判定，不看能力是否生效（中毒 / 醉酒 / 失去能力时仍锁回善良），175 以上角色不受影响。
- 【隐士（174）· 借到隐士能力后实际拿不到任何能力】食人族吃到隐士、哲学家借到隐士、说书人【赋予能力】给隐士都只写一条借用记录（`g_grantRoleBy = 175`），而「拥有剧本内全部外来者能力」原来只写在 `BOTC_HasAbility()` 的 `tr == 174` 分支。现在这份判定抽成 `BOTC_HermitOutsiderAbility()`，真身 174 与借用记录 175 共用：剧本内全部外来者能力（排除 174 自身与 143..146，剧本里没有的不给，死亡后只保留「死后能力保留」21 与「死亡触发能力」22 两类）；借用者中毒 / 醉酒 / 失去能力（224）仍由能力层失效；`BOTC_SeatTrueRole()` 真身读取不变，哲学家「模式 8 借隐士本身」与「借悟道者认知隐士不得读成 174」两条既有口径都保持。`BOTC_GrantApply()` 的入口守卫在 182（181 暴乱）之外同样放行 175，否则说书人选完隐士会被直接拒掉。新增 `tools/tests/test_hermit_174_borrow.py`（19 条），同步 `roles/role_174_hermit.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 合并收口
- 【16 条工作分支并回 main】本轮把 12-24 / 12-25 期间推送的功能分支按顺序 `--no-ff` 合入：配板与播报（召唤师无初始恶魔提示、配比只留实际发放、系统句尾重复句号）、说书人工具与板 18（删【代理座位】与【小提琴手】按钮、板 18 禁局内工具面板、板 18 声称入口放开与死后声称独立一行、板 18 胜负入夜一次性提醒 / 停发死亡触发提醒 / 取消自动 token 与不在场身份提醒）、称号（P1 切换入口进玩家配置、局中 183 不计传奇污染）、六项缺陷修复与隐士（174）两项修复。合并中处理三处硬伤：`BOTC_ToolPanelBlocked()` 里已随代理座位 / 小提琴手按钮一起删除的 `g_specProxyBtn` / `g_fidBtn` 判断移除（按钮本体已在同批删除，保留判断会引用不存在的控件）；`test_board18_no_teller_tools.py` / `test_test_mode_auto.py` / `test_fiddler_183.py` 同步去掉这两颗已删按钮与已删的 `BOTC_TestSoloRender` 断言；`AGENTS.md` 统计行按合并结果重算。`BOTC_TestSoloRender` 整段（代理按钮渲染）随按钮删除，代理能力仍按 `g_proxySeat` 自动记录。同日第二批 4 条分支（`feat/board18-intro-hints` / `feat/title-award-settlement` / `fix/philo-proxy-oneshot-picker` / `feat/legend-panel-rules`）接着按同一顺序 `--no-ff` 合入：板 18 称号 / 胜负 / 纯手动三条提示提前到进入剧本（`BOTC_GraduationIntroHints()`）、称号「完美毕业」改为结算阶段随评分实时授予、哲学家 / 侍臣 / 工程师一次性能力在代理座位的修复、传奇面板（板 18 工具入口关闭 / 赛前只列骗人精 182 / 局内禁增删传奇 / 局内文案改「添加传奇角色」）。冲突逐处按「一个提示只留一个出口」的口径解决：板 18 的「本剧本纯手动」提示只保留 `BOTC_GraduationIntroHints()` 这一处，四条分支里没有第二份同类同义提示，工具面板 / 唤醒拒绝 / 传奇面板那几条按钮级提示原样保留；`docs/agents/graduation-exam-board-plan.md`、`docs/agents/title-system-plan.md` 两边各写一份的旧口径（选板页称号提示、入夜 `BOTC_ManualWinHintOnce()`）按新实现合并，`AGENTS.md` 统计行按合并后脚本重算为 133,726 行 / 8,326,274 字节；合并后复查无重复函数定义、无重复全局声明、无对已删控件（`g_specProxyBtn` / `g_fidBtn`）的引用。本轮未 build、未实机。

## 2026-12-24

### 新功能
- 【选剧本页 · 剧本介绍副标题】原「玩家难度 / 说书人难度」两行星级删除后，剧本按钮下方的位置改为一行剧本介绍副标题（新增 `int[13] g_boardSubtitle`，沿用原第一行难度标签的 320×22 尺寸、`ModLeftSize16` 字号与 y=452 / 862 位置）：毕业考试「说书人考试，纯手动说书」、信口雌黄「科学怪人快速上手剧本」、长夜险恶「召唤师快速上手剧本」、翻云覆雨「隐士快速上手剧本」、夜半狂欢与横行霸道「娱乐剧本」。文本由新增 `BOTC_BoardSubtitle(name)` 按 `BOTC_BoardName(b)` 的板名匹配（不按板号硬编码），其它剧本、自定义剧本入口与空槽返回空串并隐藏控件；副标题只做整行文本渲染，不逐字显示、不加颜色标签、不参与搜索与板有效性判断，按钮布局、翻页与换说书人逻辑均未改动。新增 `tools/tests/test_board_subtitle.py`（9 条：六块板文本、其它板为空、板名唯一、按板名而非板号、控件位置 / 样式复用、空串隐藏、无打字机效果、控件只在选剧本页出现），同步 `docs/agents/game-flow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【称号系统 P0 · 完美毕业】新增账号称号「完美毕业」：只在**选剧本页**（`g_boardOpen`）公聊说话人前缀显示「完美毕业 张三」/「[说书人] 完美毕业 张三」（不加括号），进入剧本（取名 / 准备 / 对局 / 结算）以及名册、顶部「称号：」、【玩家配置】、场次播报、换说书人列表、魔典 / 面板标题、弹条、结算复盘都不显示；实现落在 `BOTC_SayNameText()` 的 `BOTC_SayToken()` 说话人分支，`BOTC_PlayerNameText()` 本体不改，授予后只递增 `g_chatVer` 让聊天窗重绘。存储为 `BOTCSave2` 的 `title` 段（`n` + `t0..t15` + `c{id}`，按账号跨局保留，不并入 `acct` 14 键校验和，`tools/bank_audit.py` 已登记）。判定缺一不可：板 18、12 名真人、全程无传奇 / 奇遇（板 18 默认开启的 182 骗人精需开局前在【添加传奇角色】关掉，局中开过任一 team 4/5 也判不合格）、`g_dayNum >= 3`、封盘时 `BOTC_AliveCountTrue() <= 3`、说书人在点击回调里手动宣布善良 / 邪恶胜利（平局不算）、结算后至少 6 人各打 5 分（说书人本人不计、不按平均、点【重新开始】截止），任一真人退出（含说书人 / 被踢）或换过说书人整局作废。封盘逐条私聊 6 项条件与 `0/6` 起的 5 分进度；首次授予公屏告知，重复获得不公告、只累计次数并私聊「已拥有」。新增 `tools/tests/test_title_perfect_graduation.py`（39 条）与 [title-system-plan.md](docs/agents/title-system-plan.md)，同步 `docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【自定义角色 · 允许公开声称 P0】自定义角色编辑器「能力定义块」新增【允许公开声称】`g_cMgrClaimBtn`，只在 team 0..3（镇民 / 外来者 / 爪牙 / 恶魔）的自定义角色上显示，默认关闭；切到传奇 / 奇遇（4/5）自动复位并隐藏；存盘键 `cl{角色ID}`，无键按关闭处理，清空槽位 / 删除角色 / 旧槽位迁移一并删键，读档后按 `BOTC_CustomRoleClaimable()`（自定义 + 有名 + team 0..3）统一收敛，手工改 Bank 给传奇 / 奇遇开开关不生效。同一剧本最多 10 个可开启，编辑器第 11 次勾选直接拒绝并提示「本剧本最多 10 个自定义角色可开放声称，请先取消一个」；绕过编辑器时声称面板只显示角色 ID 升序前 10 条并给说书人一次提示。声称面板 `BOTC_DeclareOpen()` 新增第三行独立控件（Y=338、一行 10 格 `g_cClaimBtn`），不复用固定槽 50..63 与身份网格 0..49；标题固定「声称一个身份（内置 a 项 / 自定义 b 项）」。一次点击就是公开声明：公聊 + 字幕「X 公开声称自己是【角色名（自定义）】」+ 说书人私聊一行留痕，不写魔典、不发 token、不动身份与能力层；每人每角色每天一次（`g_cClaimDay` 比对 `g_dayNum`，次日清零，不同角色各算各的），每次声明走 15 秒声称冷却；提名阶段 `g_phase` 1..6 照常可用（与猎手同口径），毕业考试 / 夜晚 / 小提琴手讨论期沿用现有拦截；失忆者（73）在场只放开内置入口。允许与内置 / 其它自定义角色重名，显示与播报统一「角色名（自定义）」，本剧本内重名时改为「角色名（自定义 角色ID）」消歧。P2 的声称汇总 / 记录面板本轮不做。新增 `tools/tests/test_custom_role_claim.py`（34 条），同步 `docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【自定义角色名 · 关键词上色】玩家自定义角色（301..500）的镇民 / 外来者 / 爪牙 / 恶魔 / 传奇 / 奇遇六类名字，现在会自动并入关键词上色表，聊天、日志和提示里按所属阵营显示调色板颜色（`BOTC_TeamColor()`，不再另写色号）。自定义角色名是运行时从 Bank / 自定义剧本读出的，因此新增候选缓存 `g_kwName` / `g_kwTeam` / `g_kwN`：`BOTC_KwCustomRebuild()` 只在角色库读档、切换剧本、改名 / 删除 / 改阵营后重建，渲染时不再扫描 301..500。`BOTC_KeyColor()` 先把候选换成 `@@KCn@@` 占位，跑完静态关键词表后再由 `BOTC_KwCustomPaint()` 换成阵营色，所以「疯子助手二号」这类包含内置词的长名字不会被「疯子」先切坏。规则：内置优先（与内置同名、或是内置关键词子串时不参与，内置角色配色完全不变）、长词优先（候选按长度降序）、同名自定义角色只保留角色 ID 最小的一个、完全由颜色标签字符集组成的名字（如「c」「val」）跳过以免拆坏 `<c val>` 标签、重复读档不会重复追加、没有自定义角色时 `g_kwN == 0` 且逐行渲染零额外开销。新增 `tools/tests/test_custom_keycolor.py`（15 条，直接执行真实函数体：六类阵营、长词 / 内置优先、标签安全、无角色不增长、重复加载、改名删除改阵营、重建时机与渲染顺序、内置固定词表与静态表同步）。同步 `docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【传奇角色 · 小提琴手（183）】按钟楼百科「Fiddler」接入传奇角色：能力「每局游戏限一次，恶魔可以秘密选择一名对立阵营的玩家，所有玩家要表决：这两名玩家中谁的阵营获胜。（平局邪恶阵营获胜）」。**只允许中途加入**：不登记任何板子的传奇候选，开局前传奇角色选择列表不出现；唯一入口是说书人工具第四行【小提琴手】与「添加传奇角色（可中途添加）」，所有剧本（内置 1–17、18–21、自定义剧本、空板）都可用，不按剧本过滤。中途加入后说书人先指定一名在座且存活的恶魔（假死状态的僵怖不可选），选人阶段取消会撤销加入、清空状态且不消耗次数；随后只给该恶魔弹窗秘密选择一名对立阵营的在座玩家（可含死者），选定后公聊宣布两人比赛并进入 **2 分钟讨论**，讨论期间所有声称 / 猜测按钮收起（`BOTC_DeclareRender()` / `BOTC_DeclareOpen()` / `BOTC_DeclareClick()` 拒绝），到点自动进入 **10 秒二选一表决**；全体在座玩家含死者可投、可改选、不消耗死人票，是独立投票状态。得票高者所属阵营获胜，平票邪恶胜，结算只走 `BOTC_ShowWin()`，可被异端分子（101）与戏子（改）（169）对调，不设 `g_manualWin`；不新增 token，每局限一次，新一局由 `BOTC_FiddlerReset()` 清理。身份图 `assets/source/role_183_fiddler.png`（200×200 RGBA）转为 `assets/game/botc_role183.dds`（256×256、未压缩 BGRA32、128 字节头、单 mip、262,272 字节），两者走 Git LFS；无夜序，`botc_night183.dds` 由构建期派生。新增 `roles/role_183_fiddler.json` 与 `tools/tests/test_fiddler_183.py`（28 条），本轮未 build、未实机。

### 行为变更
- 【随机配板 · 去掉重复的「【配比】最终」汇总】配板收尾不再连着播「【配比】最终：…」和「【配比】实际发放：…」两条同数量汇总：`BOTC_CompPlanFlush()` 只保留**实际生效的设置调整**提示（夹断 / 未生效 / `-0` 仍照常写明），配比汇总统一由收尾后的 `BOTC_CompFinalActual()` 播唯一一条「【配比】实际发放：…」；只为这条汇总服务的全局 `g_cpFinal` 一并删除。随机一键发牌与手动配板（【随机选择】/【发给座位】）同一口径，没有设置调整时收尾不再发配比私聊。毕业考试（18）禁随机配板、纯手动，两个函数在 `BOTC_BoardManualOnly()` 为真时直接返回，手动配板链路的配比提示（设置调整 / 夹断 / 实际发放）一条都不播，配比计算与名额夹断不变，其它剧本不回退。`tools/tests/test_deal_comp_consistency.py`（32 条）锁定「只剩实际发放一条、『最终』不再出现、调整提示仍在、板 18 零播报、非 18 剧本照常」，同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【食人魔（148）· 阵营文案统一】以 `roles/role_148_ogre.json` 的 `text` 为准，把「你始终与挚友同阵营」补进能力表 `g_tipAbility[148]`（两处初始化）与详情页 `g_tipLine` 的能力行（3671 / 4193 / 17461），规格、能力表、详情页三处口径一致；同步 regression 与单测。本轮未 build、未实机。
- 【博学者（54）/ 艺术家（57）/ 渔夫（79）· 白天咨询改纯手动】三个角色都由玩家白天主动私聊说书人发动、说书人手动裁断：删除死代码 `BOTC_RpDayRole()`（声明 + 定义，脚本内无调用），脚本不再提供任何白天咨询自动化（不发 token、不记「已用」、不加 UI、不接咨询面板），每局限一次由说书人自行把关。token 69「失去能力（艺术家）」/ 100「失去能力（渔夫）」仍被 `BOTC_TokGoneWithSource()` 的借能力清理名单引用（承担哲学家 / 食人族借到同一能力后的独立记账），按「不要连带破坏别处」保留为通用记账槽，只把规格里的「索取后放置」改为「不自动放置」。同步三份规格、`docs/agents/game-flow.md`、`docs/agents/regression.md` 与单测。本轮未 build、未实机。
- 【理发师（62）· 不能与另一名恶魔互换】新增硬校验 `BOTC_BarberSwapAllowed()`：`BOTC_BarberSwap()` 在拿到双方真身后拒绝任何一方是「另一名恶魔」的交换，提示换人；多恶魔场景 `BOTC_BarberOpen()` 不再自动挑第一只，改为私聊提示说书人手动唤醒要交换的那只恶魔（唤醒后由 `BOTC_SkillOpen()` 兜底记 `g_barberFrom` 并打开两目标面板），单恶魔仍自动。同步规格、regression 与单测。本轮未 build、未实机。
- 【酒保（160）· 说书人手动改醉酒目标】保留 `BOTC_BartenderSetup()` 的随机抽取（`RandomInt(1, 2)` 未动），新增 `BOTC_BartenderManualSeat()`：`BOTC_BartenderSync()` 改为以魔典上 196「醉酒（酒保）」的实际位置为准 —— 说书人把 196 挪到另一名合法邻座就按新目标走 `BOTC_BartenderApply()` 同步触发与展示；撤掉 196 只清醉酒目标、保留酒保座位、不重新随机；放到非邻座 / 非善良 / 旅行者座位或多出来的 196 会被撤掉。同步规格、regression 与单测。本轮未 build、未实机。
- 【维齐尔（141）· 立即处决真执行】一次提名有善良玩家投票且场上存在生效的 `141` 能力时，`BOTC_VizierAfterVote()` 改为弹说书人二次确认框（新增 `BOTC_BuildVizierAsk()` / `BOTC_VizierAskOpen()` / `BOTC_VizierAskAnswer()` / `BOTC_VizierCanExecNow()`）；确认后置 `g_execUsedToday = true` 并走 `BOTC_ExecApplyKill()` 常规处决，占用当天处决次数、按普通处决显示、不写维齐尔专属播报。已入夜 / 今天已处决 / 维齐尔中毒醉酒或被传教士压制 / 被提名者已死亡时不执行；进入提名与换角色时关闭未答完的确认框。同步规格、regression、单测。本轮未 build、未实机。
- 【召唤师（150）· 召唤失败判善良胜】第三夜因中毒 / 醉酒或被圣洁之魂挡下而没能创造恶魔时，`BOTC_SummonerFail()` 先清待召唤状态，再经 `BOTC_ShowWin()` 判善良阵营获胜并公聊播报「召唤师没能创造出恶魔」；召唤师在成功创造恶魔前死亡 / 离场时，`BOTC_SummonerWaiting()` 不再阻止「场上没有恶魔」判定，`BOTC_CheckWin()` 用召唤师口径播报原因，不再落到「处决了所有恶魔」文案。毕业考试（18）等手动胜负板仍只提醒说书人。同步 `roles/role_150_summoner.json`、`docs/agents/regression.md` 与单测。本轮未 build、未实机。
- 【猎手（10）· 用过即扣能力】说出猎杀后，命中、未命中、说书人点【否】、自动判定失效与超时都消耗本局这次机会：扣能力收敛到新函数 `BOTC_SlaySpendAbility()`（只扣真猎手或魔典上写着猎手的座位），命中分支 `BOTC_SlayKill()` 与未命中分支 `BOTC_SlayAnswer()` 的【否】出口各调一次；`BOTC_Tick_Func` 超时分支不再单独扣，避免重复记账。同步 `roles/role_010_slayer.json`、`docs/agents/regression.md` 与 `tools/tests/test_role_rules_20261224.py`（6 条）。本轮未 build、未实机。
- 【认知偏差 · 死亡触发选择（悟道者 / 提线木偶 × 呆瓜 / 月之子）】悟道者（118）与提线木偶（93）的认知身份如果是「死亡后要公开选一名玩家」的外来者（36 月之子 / 63 呆瓜），死亡公开时也走与真身完全同一条流程：新增 `BOTC_CogDeathCheck()` 挂在 `BOTC_MoonChildCheck()` / `BOTC_KlutzCheck()` 的同一批死亡触发点上（死亡公开、红叉、`BOTC_MarkDeath()`、炸弹人爆炸、活尸公开死亡、天亮公布），共用同一 60 秒（120 拍）/ 暴乱（181）致死 3 秒（6 拍）窗口、同一超时转说书人点座位代选；但一律不结算真身能力 —— 不判胜负、不击杀、不打标记，选择只经 `BOTC_CogDeathPick()` 私聊留痕。认知身份现读 `BOTC_BelievedRole()`，不另存副本，开局发放（悟道者首夜选卡 / 提线木偶配板假身份）与中途变更 / 同步（`BOTC_SetSeatRole()` / `BOTC_PutCogCover()` / 说书人手动改认知偏差）都自动生效。真身链路完全不变：`BOTC_KlutzCheck()` / `BOTC_MoonChildCheck()` 仍以 `BOTC_HasAbility()` 把关并调 `BOTC_DeathChoiceStart(q, role, srcRole, false)`，认知偏差角色的 HasAbility 恒为假，两条路不会同时弹窗。说书人侧提示统一带「认知偏差·」前缀（`BOTC_DeathChoiceTag()`）并注明「不判胜负 / 不击杀 / 不打标记」，玩家侧文案与真身一致、不暴露真身；新增按格状态 `g_dcCog[14]`（换座对调、收尾 / 跨天 / 新局清零）。新增 `tools/tests/test_cog_death_trigger.py`（31 条：认知判定、实时读取认知层、触发接线、只留痕不结算、标签口径、`g_dcCog` 生命周期），同步 `tools/tests/test_klutz_moonchild_choice.py` 与 `tools/tests/test_graduation_manual_rules.py` 的新签名，另更新 `docs/agents/game-flow.md`、`docs/agents/roles.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
哲学家借到赏金猎人能力时不再自动随机挑人，与失忆者（73）共用 `BOTC_BountyEvilAsk()` 弹窗（`BOTC_ManInfoOpenSeats()` 的 kind 30）：说书人点选 / 填写一名在场镇民（候选排除哲学家本人、非镇民与革命者同伴），确认后 `BOTC_BountyEvilApply()` 挂「邪恶」15、清「善良」14；点【取消】/ X / 收回唤醒走 `BOTC_BountyEvilCancel()`，不挂任何 token。原 `BOTC_BountySetupEvilBorrow()` 自动挑人函数已删除，配板阶段 `BOTC_BountySetupEvil()` 保持不变。`tools/tests/test_amnesiac_actor_bounty.py` 增加 3 条哲学家断言（弹窗接线、确认挂 token、取消不挂），该文件共 24 条；同步 `docs/agents/regression.md`。本轮未 build、未实机。
- 【相克表 · 审计三类问题收口】按角色审计报告修相克面板：① `g_jinxCount` 157 → **211**、容量 160 → **256**（`g_jinxA/B/Owner`、`g_jinxText/2/3`、`g_jinxTitleC`、`g_jinxBody1..3C`、`g_jinxCDone` 同长），按钟楼百科角色页「相克规则」小节补齐面板看不到的词条——暴乱 181 × 15（驱魔人 / 农夫 / 祖母 / 旅店老板 / 镇长 / 僧侣 / 守鸦人 / 贤者 / 士兵 / 国王 / 报丧女妖 / 无神论者 / 和尚 / 狸猫 / 戏子（改））、戏子（改）169 × 21（间谍 / 镜像双子 / 寡妇 / 亡魂 / 召唤师 / 暴乱 互斥，军团 / 利维坦 / 普卡 / 僵怖 / 牙噶巴卜 求死，麻脸巫婆、无神论者、哥布林、恐惧之灵、疯子、国王 / 告密者 / 落难少女 / 书生、蛊雕）、梼杌 167 × 10（红唇女郎 / 镜像双子 / 主谋按「不具有能力」、街头风琴手、提线木偶、帽匠 / 麻脸巫婆 / 工程师、舞蛇人 / 理发师）、姑获鸟 168 × 8（驱魔人 / 主谋 / 镜像双子 / 哥布林 / 提线木偶 / 维齐尔 / 召唤师 / 亡魂）、公主 179 × 2（食人族 / 哈迪寂亚）；这些规则原本已在 `BOTC_RiotNominationJinx`、`BOTC_ActorJinx*`、`BOTC_ActorDrunkImmune`、`BOTC_DWAllowed`、`BOTC_Taowu*`、`BOTC_Guhuo*`、`BOTC_Princess*` 里生效，本次只补表项与文案，不重复实现；原版戏子 / 打更人 / 巡察未接入 `g_roleName`，不建条目。② 灯神 · 隐士「通用规则」原 155 / 156 是同一句的两版，合并成 155 一条（两句都在），归属仍只有 153–155 = 176，开局播报不会再连播两条重复公告。③ 审计列为「两侧角色页都没提」的 5 条复核后全部保留：异教领袖 × 理发师出自「相克规则」页「建议额外设立规则的组合」（建议型，只补表），入殓师 × 哈迪寂亚 / 小怪宝 / 痢蛭出自入殓师角色页相克小节且有 `BOTC_MorticianExecTransform()` 依赖，酿酒师 × 涡流出自酿酒师角色页「特定角色互动」。④ 顺带补两处真拦截：梼杌替死候选排除红唇女郎 / 镜像双子 / 主谋（`BOTC_TaowuCanSacrifice()` / `BOTC_TaowuExecPick()`），梼杌被理发师 / 舞蛇人 / 狸猫换角时由 `g_taowuSwapKeep` 只保留失能、不立即杀死爪牙（真被换成别的角色时仍立即死亡）；姑获鸟获得镜像双子 / 召唤师能力时给说书人补口径提醒。新增 `tools/tests/test_jinx_table_audit.py`（15 条：条数 / 容量 / 逐条字段 / 无重复对子 / 归属只在 153–155 / 合并后的通用规则两句 / 56 对覆盖 / 面板取数 `BOTC_JinxShown` / `BOTC_JinxTitle` / `BOTC_JinxPageCount` / 灯神播报不重复），并同步 `test_fanyun_fuyu_board.py`、`test_tools.py` 里的旧条数与旧文案断言；`roles/role_167_taowu.json`、`role_168_guhuoniao.json` 补 `jinxes`。本轮未 build、未实机。
- 【阵营配色 · 详情页正文角色名】身份详情页正文（`g_tipLine` 静态表）里 20 个邪恶角色名原先写成天蓝 `#00BFFF`，现统一改成所属阵营色：爪牙（主谋、刺客、女巫、投毒者、教父、洗脑师、男爵、红唇女郎、镜像双子、间谍、魔鬼代言人、麻脸巫婆）`#FF4500`，恶魔（亡骨魔、僵怖、小怪宝、方古、普卡、沙巴洛斯、涡流、诺-达鲺）`#FF0000`，共 163 处；只换色号，正文文字与标点一字未动，外来者仍与镇民同为天蓝（有意统一）。`BOTC_KeyColor()` 里这 20 个名字本来就是阵营色，与正文如今一致。`tools/tests/test_team_palette.py` 删除原 `LEGACY_TIPLINE_BLUE_EVIL` 例外放过，改为 `FIXED_TIPLINE_BLUE_EVIL_ROLES` 逐条断言必须为所属阵营色且不得再出现天蓝（测试 19 → 20 条），同步 `docs/agents/ui-and-sessions.md` 第 7 节与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【阵营配色 · 标题与板面信息行】修掉把「分类下标」当「角色索引」传给上色函数导致的错色：「邪恶阵营·爪牙」「邪恶阵营·恶魔」和传奇 / 奇遇分类标题原来按角色表第 1 / 2 / 3 位（洗衣妇等镇民）取色、显示成天蓝，现在按阵营下标直接取色（爪牙橙、恶魔红、传奇 / 奇遇金）；失忆角色表与剧本角色表的「善良阵营·镇民」两条属巧合正确，一并改成同一写法。板面信息行（镇 / 外 / 爪 / 恶）原来单独用 `#4678FF / #82CDFF / #FF9628 / #EB3C3C`，现并入统一调色板，镇 / 外 仍靠前面的「镇」「外」字样区分。关键词上色表补登记 173 邪恶茶会、175 疯子助手、182 骗人精、183 小提琴手（金色），其中前两个必须排在「邪恶」「疯子」之前，否则会被短词切坏。文案内容与角色逻辑不变。
- 【随机配板 · 设置调整两套路径收口】随机一键发牌与手动配板【随机选择】不再各写一套配比：男爵 / 教父 / 方古 / 亡骨魔 / 饕餮 / 赶尸人 / 气球驾驶员 / 隐士 / 哨兵 / 任意数量外来者、堤丰之首 +1 爪牙与「邪恶相邻、恶魔居中」、无神论纯善良、巡山人→落难少女、唱诗男孩→国王、卡扎力 / 召唤师 / 赏金猎人收尾，全部走新增的 `BOTC_CompPlanBuild()` / `BOTC_CompTyphonBlock()` / `BOTC_SetupAdjustRun()` 一份实现。手动配板选堤丰之首、无神论者、巡山人、唱诗男孩、隐士时不再生成「自己开局校验必拦」的板子，配板阶段就能看到最终配比。配比提示改为只播最终值：先播实际生效的设置调整，再播「【配比】最终：外来者 X 名、镇民 Y 名、爪牙 Z 名、恶魔 1 名」；收尾（巡山人 / 唱诗男孩 / 卡扎力 / 召唤师等）之后还会播一条「【配比】实际发放：…」，按座位真身重数一遍，玩家看到的牌面与提示一致。善良座位上限夹断、剧本外来者池不足、「±N 未生效」都写明，不再出现「某角色在场」却实际没发出。同批修复：军团局善良座位数被重算成 `n - 1 - oc`、外来者兜底绕过去重与克星互斥、自定义角色「+N 爪牙」被善良发座覆盖、无神论者顶掉已钉入的气球驾驶员、村夫 40% 分支不补第 1 名、赏金猎人无可转目标时开局校验仍要求「邪恶」token、抽不到阵营角色时留下半成品魔典。提线木偶移动改为交换两格真实身份（`g_mark` 互换、118 / 179 随行），真实牌组不再凭空少一张、假身份也不再变成真身份。新增 `tools/tests/test_deal_comp_consistency.py`（29 条），同步 [game-flow.md](docs/agents/game-flow.md) 与 [regression.md](docs/agents/regression.md)。本轮未 build、未实机。
- 【隐士（174）· 手动放入场先问认知偏差】剧本里同时有酒鬼（14）或疯子（38）时，手动配板 /【发给座位】（`BOTC_RsApply()`）把隐士发到座位不再自动随机一张认知卡，而是像魔典手改 174 一样先弹认知偏差面板 `BOTC_CogPickOpen()`（类型判定见下条），由说书人指定他「以为的角色」；取消 = 回退成普通隐士、不打「是隐士」179。隐士没被发到座位上时不弹面板、不写任何隐士提示；剧本不含 14 / 38 时照旧直接落普通隐士。随机发牌（`BOTC_Deal()`）与【游戏正式开始】的 `BOTC_OpeningMarkSync()` 兜底口径不变。
- 【隐士（174）· 翻云覆雨（21 号板）认知偏差各 50%】新增 `int BOTC_HermitCogKind()`，随机配板 `BOTC_HermitCogSync()`、手动配板 `BOTC_RsApply()`、魔典手改身份 `BOTC_PickChoose()`、麻脸巫婆创造隐士 `BOTC_HagApplyReal()` 四条入口共用同一份类型判定，不再各自写一遍优先级。翻云覆雨（21 号板）自带酒鬼与疯子、剧本随附的灯神相克也要求两种认知都能出现，改为 `RandomInt(1, 2)` 让酒鬼认知（`cogKind = 4`，以为自己是镇民）与疯子认知（`cogKind = 5`，以为自己是恶魔）各 50%；其它剧本（自定义 7、全员追忆 13、101 等）保持原优先级：有酒鬼走酒鬼认知，只有疯子走疯子认知，两者都没有返回 `-1` 走普通隐士。提示与 token 落位仍按各自类型的口径：两种类型都只打 179「是隐士」、不叠 8 / 49，「以为的角色」分别写进 `g_mark` 与 `g_hermitBelieveRole`；麻脸巫婆那条把类型转成 `BOTC_HagBelieveOpen()` 的 kind 174 / 175。`tools/tests/test_hermit_cog_auto.py` 新增 `HermitCogKindTests`（12 条：两个掷骰方向、单类型回退、其它剧本优先级、无认知角色返回 -1、真实配板路径的认知卡与 179、四条入口共用、麻脸巫婆入口、旧内联判定已清除、板 21 自带 14 / 38 / 174），同步 `test_hermit_outsider_quota.py`、`roles/role_174_hermit.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`。本轮未 build、未实机。
- 【哲学家（56）× 赏金猎人（90）· 转邪恶改说书人弹窗】哲学家借到赏金猎人能力时不再自动随机挑人，与失忆者（73）共用 `BOTC_BountyEvilAsk()` 弹窗（`BOTC_ManInfoOpenSeats()` 的 kind 30）：说书人点选 / 填写一名在场镇民（候选排除哲学家本人、非镇民与革命者同伴），确认后 `BOTC_BountyEvilApply()` 挂「邪恶」15、清「善良」14；点【取消】/ X / 收回唤醒走 `BOTC_BountyEvilCancel()`，不挂任何 token。原 `BOTC_BountySetupEvilBorrow()` 自动挑人函数已删除，配板阶段 `BOTC_BountySetupEvil()` 保持不变。`tools/tests/test_amnesiac_actor_bounty.py` 增加 3 条哲学家断言（弹窗接线、确认挂 token、取消不挂），该文件共 24 条；同步 `docs/agents/regression.md`。本轮未 build、未实机。
- 【灵言师（85）· 关键词按格隔离 + 说书人确认】关键词与记录改为按实际发词的那一格隔离（`g_mezeWord / g_mezeSay / g_mezeSayNight / g_mezeDone / g_mezeUsed[14]`），唤醒闸门、记录、结算与 token 104 全部跟着这一格走，不再用 `BOTC_AbilitySeat(85)` 反查，多名持有者（理发师换身份 / 赋予能力 / 哲学家借用）互不串、互不覆盖。发词弹窗新增校验：去首尾空白后至少 2 个字符、不得纯空白 / 纯数字；匹配前对关键词与消息都去颜色标签和半角 / 全角空白，「苹 果」这类拆词照常命中，公聊用去色后的文本。同一格已有人说出（`g_mezeSay >= 2`）或关键词已经由说书人确认过（`g_mezeUsed`）时重发不生效并提示说书人，同一夜换词也会提示，不再静默清掉旧记录。检测窗口固定为「这一格拿到关键词、并且这一格夜序的唤醒收回之后」，此后白天和夜晚都持续检测（公聊 + 含说书人的私聊）；不含说书人的私聊房间一律不检测；未开局 / 已封盘（`g_started` / `g_gameOver`）不再检测、不发提示；私聊路径与公聊同一套禁言口径（`g_muteP`，私聊内容仍照发）。到灵言师夜序不再自动转邪恶：`BOTC_MezeNightStep()` 弹「是 / 否」确认框（`BOTC_BuildMezeAsk`），是 = 照常转邪恶并落原有 token 15 / 103 / 104，否 = 无事发生；无论选什么都消耗这一格的关键词、之后不再检测，确认框没答完不得推进夜序。结算前灵言师死亡不再让记录失效（说出即成立），能力被移除 / 换身份仍然作废。新增 `tools/tests/test_meze_keyword.py`（26 条：去空白 / 校验 / 匹配、按格隔离、确认框、禁言与房间口径、死亡口径、换局清理、回归条目），同步 `docs/agents/regression.md`、`roles/role_085_mezepheles.json` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 界面与操作
- 【说书人工具 · 删除【代理座位】与【小提琴手】两个入口】工具面板第三行右侧的【代理座位】按钮与第四行第二颗【小提琴手】按钮删除（`g_specProxyBtn` / `g_proxyPick` / `BOTC_TestProxyArm()` / `BOTC_TestSoloRender()` 以及随之不可达的点击、渲染、取消与重置分支一并清掉），面板无残留死控件。代理座位的测试能力保留：`BOTC_WakeApply()` / `BOTC_SkillOpen()` 遇到测试模式下的假座位仍自动写 `g_proxySeat`，`BOTC_SkillPickerForPlayer()`、`BOTC_SeatGroup()` / `BOTC_SeatPid()`、`BOTC_TestSeatSink()` 与 `BOTC_TestModeSync()` 的口径均未变动。小提琴手（183）的入口本就在【添加传奇/奇遇角色】面板的中途添加列表（`BOTC_LegMidRole()` 返回 177 / 183），因此只删工具面板这颗按钮；`BOTC_LegMidRole()` 白名单、`BOTC_FiddlerStart()` 与「指定恶魔 → 恶魔选对手 → 讨论 2 分钟 → 表决 10 秒 → 平票邪恶胜」流程一字未改。称号「完美毕业」的传奇污染判定规则未改，但删除工具面板直开入口后 183 只剩传奇面板一条路，中途加入都会打污染标记（原工具面板直开不打）；本项目录取代同日【传奇角色 · 小提琴手（183）】里「唯一入口是说书人工具第四行」的说法。同步 `tools/tests/test_test_mode_auto.py`、`test_click_panel_phase.py`、`test_teller_judge_click_dispatch.py`、`test_info_channel.py`、`test_fiddler_183.py`，以及 `docs/agents/ui-and-sessions.md`、`function-navigation.md`、`regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【旧角色能力表面板 · 解耦后删除】`g_abDlg`（贴图版）与 `g_abListDlg`（自绘两页版）两套旧面板从建成起就没有任何 `DialogSetVisible(..., true)` 调用点，`BOTC_HideAllUI()`、`BOTC_PhaseUiForceClose()`、`BOTC_SeatChangeUiCancel()` 里的显式收起是最后一批按句柄引用。先逐个解耦再整段删除：`g_abListIcon` 图标点击分支（两处 `BOTC_ClickDo` 分发块，命中后只会 `BOTC_AbClose()` 再按 `g_abListRole` 开详情，而面板永不显示）、`BOTC_AbilityRender()` 页签刷新、`HideAllUI` 等三处 `DialogSetVisible`。删除内容：`g_abDlg` / `g_abTitle` / `g_abImg` / `g_abPrev` / `g_abNext` / `g_abClose` / `g_abListDlg` / `g_abListIcon` / `g_abListRole` / `g_abListImg` / `g_abListName` / `g_abListAb` / `g_abListSec` / `g_abListPrev2` / `g_abListNext2` / `g_abListClose2` 与 `BOTC_BuildAbility()` / `BOTC_AbilityRender()` / `BOTC_BuildRoleList()` / `BOTC_RoleListEntry()` / `BOTC_RoleListRender()`、`BOTC_Init` 里的两行建面板调用。旧面板顺带的 `g_abPage` / `g_jinxPage` 初值搬进 `BOTC_BuildAbNew()` 建表循环，剧本角色表行为不变。脚本从 131,097 行 / 8,191,444 字节降到 130,738 行 / 8,175,045 字节。

### 调整
- 【亡魂（180）· 规格文案按代码回写】以游戏内现有实现为准：没有玩家自主开关视野这个概念，也不是把亡魂作为唤醒对象弹面板，而是夜序固定判定后实时推送 / 入聊。`roles/role_180_wraith.json` 的 `text` 改写为「当其他邪恶玩家被唤醒时，你能看到并分享夜晚发生的事情；说书人会在夜序开始时先告知你今晚能否参与」，并清掉 lore / 效果 / 验收里的「睁眼 / 闭眼 / 开关眼」表述；脚本本轮按要求不改。同步 regression 与单测。
- 【革命者（178）· 能力表文案对齐实现】核对结论：`BOTC_RevTick()` 已有「双方各 15 秒倒计时，超时把该方记为同意」的实现（`g_revAskState[q] = 2`），本次不改逻辑，只据实同步 `g_tipAbility[178]` 与详情页 `g_tipLine[21167]`：「双方同意（15 秒内未选择默认同意）后公开结为同伴并始终同阵营；任一方拒绝则移除革命者」，不写不存在的规则；新增单测。
- 【灯神（176）· 板 21 默认传奇口径】保留 `BOTC_GrimInitData` 的板 21 登记（`g_boardLegacyN[21] = 1`、`g_boardLegacy[(21 * 8) + 0] = 176`，默认开启），在 `roles/role_176_djinn.json` 与 `docs/agents/game-flow.md` 写明「灯神在板 21 默认可作为传奇角色」，并说明他不进 `g_boardRole` 随机角色池、1–17 / 19–20 仍只作图标基底；新增单测。本轮未 build、未实机。
- 【畸形秀演员（60）· 处决入口核对】核对结论：脚本没有为 60 单独提供处决逻辑，`BOTC_ExecMode` 的处决标记是唯一入口，点座位走 `BOTC_ExecToggleAt()` → `BOTC_ExecApplyKillCore()`，按普通处决显示、不写角色独特播报、照常占用当天处决次数，本来就符合口径，因此不改逻辑；只把「没有第二次处决入口」写进 `roles/role_060_mutant.json` 与 `docs/agents/game-flow.md`，并加单测确认没有 `BOTC_*Mutant*` 专属入口。
- 【镇长（12）· 替死目标限制写入口径】镇长夜间濒死时替死目标必须是「今晚必死」的玩家，带无敌 / 免死而不会死亡的目标（士兵、僧侣、旅店老板、水手等）不能选。该限制原本已由 `BOTC_MayorVictimAt()` 的 `BOTC_NightDeathSure(v, true)` 预检实现，本次只把「既定规则」写进 `roles/role_012_mayor.json` 与 `docs/agents/regression.md`，不改逻辑；新增 `tools/tests/test_role_rules_20261224.py` 的镇长结构断言。
- 【认知互斥 · 悟道者（118）】按审计结论把悟道者与酒鬼 / 疯子 / 提线木偶 / 隐士的互斥补齐：118 是镇民（team 0），原来只靠阵营过滤，手动入口都漏。① `BOTC_PickCogAllowed()`：k = 0 / 3 拒绝 118，k = 2 拒绝「剧本含 14 / 38 时的 174」，同时管住手动 token 与【认知偏差】面板模式 62 的二次校验；② `BOTC_CogTokenPlaceErr()` 开局校验补三条 ——「是酒鬼」/「是提线木偶」不能以为自己是悟道者、「是悟道者」不能以为自己是酒鬼 / 疯子、剧本含酒鬼 / 疯子时不能以为自己是隐士，旧状态 / 手改状态开局即被拦；③ `BOTC_PickModeRoleAllowed()` 模式 9 / 16 改为借用 14 / 38 / 118 时共用一条认知皮黑名单（14 / 38 / 93 / 118），悟道者那一份另加 174 门；④ `BOTC_MarionetteFakeRole()` 兜底池排除 118 / 73，与主池 `BOTC_BiasRoleTier()` 同口径；⑤ 模式 26 与 `BOTC_WudOutsiderPick()` 补 174 门；⑥ `BOTC_HagBelieve()` 的 118 分支拒绝 14 / 38，在任何身份改写之前返回；⑦ `BOTC_SeatTrueRole()` 的 174 兜底再排「是哲学家」70 + 借用记录 `g_philoRoleBy == 119` —— 哲学家借到悟道者、认知选隐士时真身读回 56，`BOTC_HasAbility(174)` 与全部外来者能力不再生效（没有选在 `BOTC_PhiloBelieve()` 打 140：那会让真身变成 118 并连带获得变身能力；也没有只按 70 排，那样会误伤哲学家正常借隐士能力的路径）；⑧ 随机发牌里酒鬼认知皮抽到 118 时改为在剧本镇民里重抽一张，不再置 -1 留空。说书人在认知偏差面板手选本身仍可用，只拦上述互斥组合。**同日补严**：`BOTC_PickCogAllowed()` 的 k = 4 / 5（隐士的酒鬼 / 疯子认知）与 `BOTC_PickModeRoleAllowed()` 模式 16 的 kind = 174 / 175 也排 118，`BOTC_HagBelieve()` 对应分支同步兜底；面板隐藏行为保持不变。新增 `tools/tests/test_cog_exclusive_118.py`（52 条），同步 role_118 规格、[game-flow.md](docs/agents/game-flow.md)、[roles.md](docs/agents/roles.md)、[regression.md](docs/agents/regression.md) 与 [AGENTS.md](AGENTS.md) 统计行。本轮未 build、未实机。
- 【按钮反馈 · 提名阶段不再静默吞点击】提名阶段分段末尾原本对非说书人直接 `return true`，只在自由 / 夜晚段接线的面板（例如饕餮多选）进提名阶段后点下去完全没有反应。现在先给一句「当前是提名阶段，这个按钮暂不可用。」再收下事件；说书人不受影响。饕餮（154）【确认选择】/【一个也不选】/【全部阻止】已并入 `BOTC_ClickPanelShared()`，白天 / 夜间 / 提名阶段都能点，与海妖 / 杂耍艺人 / 驯鹰人等同类夜间玩家面板口径一致。
- 【按钮反馈 · 边界操作会说话】token 面板在第 1 页点【上一页】回「已经是第一页了。」、角色表在末页点【下一页】回「已经是最后一页了。」、这一格没有可清标记时点【清除全部】回「这一格现在没有可以清除的标记。」；以前这三种情况只是重绘一遍，容易被当成按钮失灵。说书人专属的赌徒 / 修行者 / 猎手族判定面板在分发层补 `if (p == g_teller)`，非说书人点到不再被静默吞掉。
- 【系统信息统型 + 简化 · 全脚本播报】说书人私聊、玩家私聊、公聊与字幕里的系统信息统一为「【角色或事件】正文」单句。`BOTC_SysNormalizeCat()` 不再把角色名降级成「【信息】角色：正文」双层前缀，改为保留原前缀，同义事件名由新增 `BOTC_SysTagCanon()` 折成一种（踢人投票 / 踢出玩家 → 踢出，配比 / 随机配板 / 配板修正 / 配板检测 → 配板，夜间 → 夜晚，死亡类型 → 死亡，处决标记 → 处决，`A×B相克` / `梼杌相克` → `相克·A×B` / `相克·梼杌`，`×`、`·` 两侧空格去掉）。`BOTC_SysPunct()` 统一标点：句末缺句号补「。」，半角 `, ; ! ?` 折全角，`／` 折 ` / `，重复标点去重，首尾空格去掉；新增 `BOTC_SysUnitFix()` 在数字与单位之间固定补一个半角空格（`3 票`、`15 秒`、`2 分钟`）。前缀颜色改由 `BOTC_SysCatColor()` 按类目取色，`BOTC_SysTagColor()` 对角色名 / 事件名前缀同样上色，类目分组与日志筛选口径不变。
- 【系统信息统型 · 调用点】死亡 / 处决 / 复活播报统一「谁 + 结果」并补句号（`X 死亡` → `X 已死亡。`，`被处决了，但不知道为什么，他并没有死亡。` → `被处决但未死亡。`）；冷却 8 处统一「【事件】冷却中，还需 N 秒。」；选人超时 4 处统一「【事件】N 秒内未选择，已自动取消。」；说书人回执约 30 处统一「已告诉 X：内容」；投票摘要改为 `赞成 2（[5] [8]） / 弃权 1 / 未投 0 / 需 3 票，已标记待处决。`（座位标记统一 `[N]`，不再用「N 号」、半角逗号、`／`、`｜`）；踢人投票 / 踢出玩家统一为【踢出】，「没通过」统一为「未通过」。零散无前缀播报（利维坦白天播报、踢出投票发起、私聊回执）补齐前缀。
- 【系统信息简化】压掉 22 条最长的说书人 / 玩家提示，只保留谁 / 对谁 / 结果与关键数值，删去复述规则与「按当前项目口径」一类解释：邪恶茶会（153 字 → 78 字）、疯子助手、强制发起提名、玩家自行提名已达上限（两种写法合一）、召唤师、教父、小怪宝×提线木偶、革命者、提线木偶（3 条）、小怪宝夜序、克星互斥（2 条）、小提琴手、麻脸巫婆相克、炼金术士相克（3 条）、召唤师失败、死亡标记、私聊无对象、革命者私聊、瘟疫医生、食人族×酒鬼。玩家侧的邪恶茶会提示不再讲「说书人再次推进夜序时自动解散」。
- 【无神论局 · 配板提示只留一条】随机配板掷到无神论者时，说书人原来会连着收到三条私聊，现在只保留第一条「【配比】无神论者本局在场 → 随机配板不抽恶魔与爪牙，全部座位发放善良角色。」；`BOTC_Deal()` 里钉入无神论者（83）时的「【配比】无神论者（83）本局在场。」和把爪牙 / 恶魔座位换成不在场善良角色后的「【无神论者】在场：爪牙和恶魔的座位已换成不在场的善良角色（本局没有邪恶）。」两句删除。配板与换人动作完全不变，只是不再重复播报；旧提示仍由 `BOTC_PmDealClear()` 按「【配比】」「【无神论者】」前缀清掉。`tools/tests/test_fanyun_fuyu_board.py` 增加 1 条断言（`AtheistRandomDealTests.test_single_atheist_teller_notice`，该文件共 23 条），同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【传奇角色 · 中途加入白名单】「添加传奇角色（可中途添加）」不再写死「只有天使」：`BOTC_LegMidRole()` 白名单为 177 天使 + 183 小提琴手，列表按白名单显示，玩家侧传奇角色表扫描上限同步到 `0..183`；天使中途添加 / 移除行为不变，骗人精（182）仍拒绝中途加入。
- 【自定义角色 · 传奇/奇遇图标白名单】自定义传奇 / 奇遇角色可用的图标基底改为白名单制：只有私货商人（130）与灯神（176），其余传奇 / 奇遇（88/89/113/173/175/177/178/182/183 及以后新增的）默认都不进图标候选。候选表 `BOTC_CIconCatalogBuild()` 不再扫描 0..178 后逐个排除，改由 `BOTC_CIconLegendSourceCount()` / `BOTC_CIconLegendSourceRole()` / `BOTC_CIconLegendSourceOk()` 提供；图标选择弹窗（`BOTC_CIconPickOpen()` / `BOTC_CIconPickRender()`）与配板「强制入场角色」（`BOTC_CForcePickRender()`）共用同一份候选表。`BOTC_CRoleIconMatchTeam()` 同步收紧，旧存档里的其它传奇 / 奇遇基底在读档 / 切阵营时回落到默认 130。新增 `tools/tests/test_custom_icon_whitelist.py`（8 条），同步 `test_legend_miracle_merge.py`、`test_fibbin_182.py` 与 `docs/agents/ui-and-sessions.md`、`regression.md`、`icon-usage-and-fallback.md`。本轮未 build、未实机。

### 内部
- 【编译错误修复 · 整图无法编译】main 上两处改动会导致 SC2 编译器报错、图内所有自定义 UI 不出现：① `BOTC_SysCatColor()` 在第 6381 行使用 `c_sysFlow` 等类别常量，而这组 `const int` 定义在第 8053 行，Galaxy 按文件顺序解析，先使用后定义直接失败；已把 7 个常量整体前移到该函数之前（原位置删除）。② `BOTC_RsApply()` 的隐士（174）手动配板分支使用 `cogKind`，但局部声明区只有 `hermitAsk`，漏了 `cogKind`；已在 `int hermitAsk;` 后补 `int cogKind;`。原报错为 1 条 `e_expectedBoolExpr` + 6 条 `e_undefFunction`，后者是前者的解析中断级联误报，修复后全部消失。`tools/botc.cmd check` 因对 galaxy-checker 传 `allow_unknown_externs=True` 会容忍这两类错误，所以此前显示通过；以真实模式复检与整图 `inspect` 均为 0 error，本轮已 build 并 inspect 通过。未实机。
- 【20 条分支合并收口】按序把 20 个已推送分支（`fix/atheist-deal-notice-trim` … `feat/role-rules-batch-20261224`）以 `--no-ff` 合进 main，每条合并后跑一次 `check`。人工合并要点：① 随机 / 手动配比统一走 `BOTC_CompPlanBuild()` / `BOTC_SetupAdjustRun()`，隐士 -1 取「末位保护」——所有设置调整加总后名额 `>= 2` 才 -1，只剩 1 格按 -0 并把这一格留给隐士本人，名额 0 时提示不提隐士，`BOTC_Deal()` 按最终名额置 `hermitPin` 钉位；② 无神论局提示只留 `BOTC_CompPlanBuild()` 一条（钉入 83 与换掉邪恶座位的私聊都不再播报）；③ 系统信息类目色 `BOTC_SysCatColor()` 与阵营调色板 `c_teamRgb*` 并存，检测页正文取阵营色；④ 死 UI（换座位 / 申请当说书人请求框、声称按钮与 `BOTC_ClaimOpen`、选板页时段投票）按「优先保留删除」整段移除；⑤ 梼杌「无能力爪牙」统一走 `BOTC_TaowuMinionNoAbility()`；⑥ 召唤师召唤失败判善良胜取 2026-12-24 定稿。冲突文件：`scripts/BOTC.galaxy`、`AGENTS.md`、`CHANGELOG.md`、`docs/agents/{game-flow,regression,ui-and-sessions}.md`、`tools/tests/{test_hermit_outsider_quota,test_fanyun_fuyu_board,test_tools,test_click_panel_phase}.py`。本轮未 build、未实机。
- 【选板页时段投票 · 残留死代码清理】删除合并后仍残留的统计与状态：`BOTC_BvCount()` / `BOTC_BvWinner()` / `BOTC_BvReset()`、只写不读的 `g_setPmMin` / `g_setPubMin` / `g_setNomSec`（连同 `BOTC_BoardOpen()` 里的三项默认值写入）与 `g_bvPm` / `g_bvPub` / `g_bvNom` 三个投票数组；13 颗按钮与 `BOTC_BvRender` / `BOTC_BvApply` / `BOTC_BvStr` 已在死 UI 清理中删除。`test_tools.py::DeadPanelCleanupTests` 改为 `test_board_open_has_no_setting_vote_leftovers`（九个符号零引用），`test_click_panel_phase.py` 的死符号表补 `BOTC_BvCount` / `BOTC_BvWinner` / `BOTC_BvReset`，同步 `docs/agents/ui-and-sessions.md` 与 `docs/agents/regression.md`。
- 【死壳逻辑清理】删掉已无人调用的空壳与残留：`BOTC_BvReset()`（本局设置投票废弃后只剩清零 + 三项默认值；三项默认值与 `g_bvPm` / `g_bvPub` / `g_bvNom` 已在合并收尾中一并删除）、`BOTC_BoardTopVotes()`（零调用点）、`BOTC_SeatAskStart()` / `BOTC_SeatAskSend()` / `BOTC_SeatAskAnswer()` / `BOTC_SeatAskTimeout()`（换座位入口下线后的空函数）与 `BOTC_ReqTick()` 里只为它服务的 `g_askSec` 递减循环、`BOTC_ClaimOpen()` 及其两处 `g_claimBtnP` 点击分支。`BOTC_CultVoteAt()` 保留：它是角色 106 规格里的必需函数，`role audit` 与 `test_tools.py` 的教派投票用例都在核对它，当前只是 UI 入口不可见。新增 `tools/tests/test_tools.py::DeadPanelCleanupTests`，同步 `docs/agents/ui-and-sessions.md`、`function-navigation.md`、`regression.md`、`icon-usage-and-fallback.md` 与 `AGENTS.md` 统计行。
- 【阵营配色 · 单一真源】六类阵营色原来在 `BOTC_RoleTeamColor()`、`BOTC_RoleHtml()`、`BOTC_KeyColor()` 里各写一份，板面信息行另有一套色号。现在只在 `BOTC_KeyColor()` 之前的 `c_teamRgbTown / c_teamRgbOutsider / c_teamRgbMinion / c_teamRgbDemon / c_teamRgbLegend / c_teamRgbMiracle` 六个常量（`0xRRGGBB`）定义一次，`BOTC_TeamRgb()` / `BOTC_TeamColor()` / `BOTC_TeamHex()` 统一拆出界面 `Color()` 与聊天 `<c val="RRGGBB">`：`BOTC_RoleTeamColor()` 收成 `BOTC_TeamColor(g_roleTeam[r])`，`BOTC_RoleHtml()` 改用 `BOTC_TeamHex()`，关键词表 202 条里涉阵营色的 183 行与 `g_tipAbility` 能力文案里的阵营色全部改吃调色板（判色按角色 / 关键词所属阵营，`Color()` 原生签名是 `fixed`，参数补 `IntToFixed()`）。静态 `g_tipLine` 的 `<c val>` 无法参数化，新增 `tools/tests/test_team_palette.py`（19 条）锁定：只允许调色板色号或已登记的关键词色，角色名 / 阵营词的颜色必须与所属阵营一致，短词不得抢在长角色名之前，四个新登记角色名必须为金色；历史遗留的 20 个邪恶角色名在部分详情页写成天蓝属既有文案配色问题，逐个登记在测试里，本次不改文案。同步 `docs/agents/ui-and-sessions.md` 第 7 节与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【隐士（174）· 口径锁定与能力复核】本轮不改行为，只把两条已实现的口径钉进测试与文档。(1) 认知偏差类型：板 21 之外**不掷骰**，按剧本里有没有酒鬼 / 疯子直接定（只有酒鬼 → 酒鬼认知，只有疯子 → 疯子认知，两者都在同一剧本仍按酒鬼优先，都没有走普通隐士），`RandomInt(1, 2)` 只写在 `g_board == 21` 分支内，非 21 号板一次随机数都不消耗；核对结论是现有实现已符合，未改行为。(2) 隐士能力：`BOTC_HasAbility()` 在 `tr == 174` 时对 `BOTC_BoardHasRole(role)` 为真的每个外来者放行（排除 174 自身与 143..146），是能力总闸门而非逐角色映射，`BOTC_AbilityWorks()` / `BOTC_AbilitySeat()` 都建在它之上；带 179「是隐士」的玩家由 `BOTC_SeatTrueRole()` 的 179 分支读回 174，照样获得，未打 179 的普通隐士走 `g_mark - 1 == 174` 兜底；四条入口（随机 / 手动 / 魔典手改 / 麻脸巫婆）都写 179 或保留 175，死亡后只剩「死后能力保留」(21) 与「死亡触发能力」(22) 两类。`tools/tests/test_hermit_cog_auto.py` 新增 13 条（`HermitCogKindTests` 补 4 条不掷骰 / 只掷一次 / 掷骰受板号门控；`HermitOutsiderAbilityTests` 9 条：剧本内外来者逐个获得、剧本外不给、自身与 143..146 排除、非外来者不给、非隐士座位不给、死亡两类、179 读回真身、四条入口落 179、能力包装走同一闸门），同步 `roles/role_174_hermit.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`。本轮未 build、未实机。
- 角色容量扩容到 `184`：15 个 `g_tip*` / `g_tipAbility*`、`g_roleKey` 扩到 `184`（`0..183`），`g_roleAbilCat` 扩到 `5704`（`184 × 31`），`BOTC_AbilCatMark` 守卫放宽到 `183`，`BOTC_InitGloss()` 清零循环同步；`test_fibbin_182.py` 与 `test_hermit_completion.py` 的容量断言改为按最新脚本索引推导，`0..182` 行为不变。
- 【弹窗与按钮全量审计 · 统一收口补齐】按「每个按钮都要有反馈」做了一次全脚本只读审计（405 个按钮句柄 / 111 个含按钮的弹窗）：400 个句柄能追到分发分支，本轮把剩下的差异收干净——饕餮（154）【确认选择】/【一个也不选】并入 `BOTC_ClickPanelShared()`，麻脸巫婆【全部阻止】的动作抽成 `BOTC_HagAllClick()` 只留分发；赌徒 / 修行者 / 猎手三族的分支补 `if (p == g_teller)` 守卫，非说书人不再 `return true` 静默吞点击；提名阶段分段末尾的非说书人 return 改为先 `BOTC_Notice(p, "当前是提名阶段，这个按钮暂不可用。")`；token 面板首页【上一页】、角色表末页【下一页】、无可清标记时【清除全部】按夜序预览【上移 / 下移】的既有写法补提示。`tools/tests/test_click_panel_phase.py` 增加饕餮两阶段 / 守卫 / 阶段提示 / 边界提示 / 死 UI 不再创建等 12 条断言（该文件 34 条），`tools/tests/test_teller_judge_click_dispatch.py` 的替身变量表同步补上饕餮与麻脸巫婆三项（保持「其余面板都没有待处理」的口径）。
- 【死 UI 清理】删除 9 个从不显示的弹窗及其控件、每拍文字刷新和走不到的点击分支：伪装身份入口（`g_claimBtnDlg` / `g_claimBtnP` / `BOTC_ClaimBtnRender`，用户 2026-10-06 要求删除）、炼金术士旧独立面板（`g_alcDlg`，能力已改走通用身份网格）、教派提议旧面板（`g_cultDlg` + `BOTC_BuildCult` / `BOTC_CultRender`，投票已改走魔典【投票】/【弃权】）、换座位申请（`g_askDlg` + `BOTC_BuildSeatAsk`）、申请当说书人（`g_handAskDlg` + `BOTC_BuildHandAsk` / `BOTC_HandAskStart` / `Answer` / `Timeout`）、已停用的换说书人 / 下台 / 换座三个空对话框（`g_tsBtnDlg` / `g_stepDownBtnDlg` / `g_swapDlg` 与从未创建的 `g_tsBtn` / `g_stepDownBtn`）、旧独立提示框（`g_hintDlg`，`g_hintLbl` 仍挂在魔典上保留）、选板页时段投票（13 颗按钮 + 标题 / 说明 / 结果行 + `BOTC_BvRender` / `BOTC_BvApply` / `BOTC_BvStr`）。**待确认未删**：旧角色表 `g_abDlg` / `g_abListDlg` 仍被 `g_abListIcon` 点击、`BOTC_AbilityRender` 与 `HideAllUI` 按句柄引用，删除前需先解耦；`BOTC_BoardTopVotes` / `BOTC_BvReset` 等投票残件当时暂留（本日合并收尾已全部删除，见本日「选板页时段投票 · 残留死代码清理」），`BOTC_CultVoteAt` 因角色 106 规格需要保留。`test_tools.py` 的教派投票断言同步改为校验 `BOTC_CultAllAgreed` 口径。本轮未 build、未实机。

### Bug 修复
- 【系统播报 · 句尾重复句号】不少系统播报句尾出现「。。」（`【不在场身份】已告诉 1 名召唤师（明细见上）。。`）。根因不在文案，在 `BOTC_SysPunct()` 收口：句末判断用 `StringSub(s, StringLength(s), StringLength(s))` 取「最后一个字节」跟 `。` 比较，而 Galaxy 的 `StringLength` / `StringSub` 按 UTF-8 字节算，中文标点占 3 字节，比较永远不相等 —— 正文自带的句读被再补一个「。」；重复标点去重同样逐字节比较，从来没生效（`。。` `，，` 都折叠不掉），`BOTC_Notice()` 这类「先归一化再进私聊」的双次收口还会叠成「。。。」。改为按完整单元扫描：`BOTC_SysPunct()` 用 `BOTC_TextUnitEnd()` 逐单元走，新增 `BOTC_SysIsPunctUnit()` 判定需要折叠的中文标点，折半角、去重复标点、补句末句号全部改成按单元判断（`／` → `/`、`。。` / `，，` 折叠这些**原本写了但从没生效**的规则现在按原口径生效），行尾颜色 / 样式标签不覆盖「最后一个可见单元」（`正文。</c>` 不再补）；多行文本、`----` 分隔线与数字单位补空格的规则一行未动。聊天窗、公聊 / 私聊日志、字幕与私聊镜像共用这一层，一处收口全部生效；全脚本 2,433 条以「。」结尾的播报字面量、以及拼接后再收口的条目都不再叠字。新增 `tools/tests/test_sys_punct.py`（19 条：文案已带句读 / 不带句读 / 两段都以句读结尾 / 连续句读 / 收口幂等 / 半角折叠 / 行尾颜色标签 / 分隔线与空串不动 / 不出现省略号截断 / 根因结构守卫 + 全脚本 2,400+ 播报调用点静态扫描「不以 `。。`「…」「...」结尾」并抽样跑真实收口）。同步 `docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【选剧本页 · 取消说书被开场锁定拦住】点【开始说书】进入 15 秒倒计时后再点【取消说书】，得到的是「已经开始说书，不能换说书人」，回不到未开说书状态。根因是 `BOTC_ClickDo` 里说书人点击分支用 `BOTC_BoardStartLocked()` 一刀切拦截所有点击，取消按钮的处理分支（`if (g_boardStarting) { ... BOTC_BoardStartCancel(); }`）和剧本格的「不能更换剧本」提示都成了走不到的代码。现在锁定判断收回到换说书人主动选人列表的选人行内部，只拦换说书人交接；【取消说书】与剧本格点击恢复原有处理。`tools/tests/test_board_start_lock.py` 新增 `CancelStorytellerNotBlockedTests`（4 条：守卫只在选人行、取消分支仍在、取消后回到未开说书状态、未开始时取消是空操作）并调整选人行守卫的接线断言。本轮未 build、未实机。
- 【不在场身份面板 · 多接收对象标题】面板右上角那枚按钮原来把接收对象拼成「发送给所有恶魔、所有爪牙、所有疯子、所有隐士」，150 宽装不下被截成省略号。`BOTC_BluffSendBtnText()` 改为：`BOTC_BluffTgtNeed()` 为真（爪牙 / 疯子 / 隐士任一项出现，点它就是打开目标选择弹窗）时固定写「打开发送不在场角色面板」；只有一个接收对象时仍写该对象的名字（「发送给所有恶魔」/「发送给召唤师」）。按钮 `g_bluffSendAllBtn` 加宽到 240、左移到 x=147（右边缘仍 387，不压标题「不在场身份」）。`test_bluff_hermit_target.py` 新增 `BluffSendButtonTextTests`（5 条），`test_summoner_150.py` 的同名用例按新口径重写。本轮未 build、未实机。
- 【「所有恶魔」· 认知恶魔的隐士重复收】`BOTC_BluffSendToDemons()` 原来按魔典 `g_mark` 判阵营：隐士（174）的疯子认知会在魔典上写一只恶魔，于是他被当成恶魔，与真恶魔同列收同一批 3 个不在场身份，和【发放给所有隐士】重复。改为按 `BOTC_SeatTrueRole()` 的真身阵营判定，认知覆盖的假恶魔（隐士 / 悟道者 / 提线木偶 / 疯子 / 哲学家）一律不收，真恶魔与小怪宝带宝者照旧；49 / 70 / 93 的旧跳过口径保留。`test_bluff_hermit_target.py` 新增 `BluffSendToDemonsCognitionTests`（3 条）。本轮未 build、未实机。
- 【隐士获得疯子能力 · 漏掉假身份夜序】剧本存在疯子（38）、隐士拿到疯子认知但没有真疯子牌时，整段假身份分发被 `BOTC_LunHasRealLunatic()` 挡掉，隐士收不到假疯子 / 假爪牙 / 假提线木偶。新增 `BOTC_LunHermitCogOn()` / `BOTC_LunBiasAnySeat()` 合并真疯子与认知偏差隐士，并把入口接到既有分发：`BOTC_LunaticInfo()` 入口、首夜第 15 位（`BOTC_AutoWakeEvilStep` 的 `g_evilStep == 2`）、第 19 位 `BOTC_SendFirstNightMarionetteInfo()` 与罂粟种植者补发路径，不另写一套链；哲学家 / 食人族借来的疯子口径不变。`test_lunatic_hermit_bias.py` 新增 `HermitLunaticNightPathTests`（6 条）并改写「只有隐士不发」的旧断言。本轮未 build、未实机。
- 【测试模式 · 座位标签整体 +1】`BOTC_TestSeatSink()` 的【测试·座位N】直接写魔典逻辑格 2..13，显示出来比实际座位号大 1。改走 `BOTC_SeatNum()`（`g_lab[格] + g_nameNumShift`）：格子 2 写座位 1、格子 13 写座位 12；代理按钮「代理座位：座位N」同一口径。`test_test_mode_auto.py` 新增 `TestSeatNumberLabelTests`（4 条）。本轮未 build、未实机。
- 【疯子假身份 · 座位重复】疯子得知的假疯子 / 假爪牙 / 假提线木偶三种身份原来各自填写，既可能填到疯子本人，也可能三种身份撞同一个座位。新增 `BOTC_LunFakeSeatClean()` 统一清洗：排除本人座位（疯子或认知偏差隐士）、排除与已发另一种假身份撞座。假爪牙 4 格逐格清洗并写回 `g_lunMin`（后一格自动与前一格互斥），洗掉的格子按空位处理、条数不够就少发几条；假疯子 / 假提线木偶不合格时留在弹窗提示重填，假提线木偶另补「不能和假疯子同座」的拦截。`test_lunatic_hermit_bias.py` 新增 `LunFakeSeatDedupTests`（6 条）。本轮未 build、未实机。
- 【呆瓜（63）· 判胜口径】选到陌客 / 间谍时判胜没有裁定：原 `BOTC_KlutzPick` 直接读 `BOTC_SeatAlign(q) == 1`，说书人提示又写「按真身阵营判」，与「只认真实阵营、唯一例外是半兽人「失足」」的口径不一致。改为新增 `BOTC_KlutzTargetEvil()`：真实阵营仍走 `BOTC_SeatAlign()`（身份自带阵营 + 善良 14 / 邪恶 15 token + 革命者共同阵营），目标带半兽人（107）「失足」127 时一律视为邪恶；陌客 / 间谍的伪装登记、蛊雕蛊毒 198、灵言师「转为邪恶」103 等被视作邪恶的链路都不参与判胜。说书人私聊提示改成「按真实阵营判」，命中「失足」时追加「目标带半兽人「失足」标记 → 视为邪恶」；公聊 / 提名队列的玩家侧文案仍只有「公开选择 X」，不泄露身份或阵营。同步 `roles/role_063_klutz.json`（effects / required_functions / tests / acceptance）、[regression.md](docs/agents/regression.md) 与 `AGENTS.md` 统计行，新增 `tools/tests/test_klutz_win_align.py`（11 条：真实邪恶、真实善良、善良 + 失足视为邪恶、邪恶 + 失足仍邪恶、无失足时其它 token 不改判、座位越界、只读真身与 127 的结构守卫、判胜接线、说书人原因文案、玩家侧不泄露）。本轮未 build、未实机。
- 【魔术师（136）· 能力层】`BOTC_MagicianSeatNow()` 增加 `BOTC_AbilityWorks(m, 136)` 判定：魔术师中毒、醉酒或失去能力时，不再影响恶魔与爪牙的互认信息；维齐尔相克与真实阵营判定不变。新增 `tools/tests/test_magician_136.py`。
- 【梼杌（167）· 相克献祭】新增 `BOTC_TaowuMinionNoAbility()`：红唇女郎（19）/ 主谋（42）/ 镜像双子（64）虽然存活，但在梼杌的能力判断中视作「不具有能力」，`BOTC_TaowuCanSacrifice()` 与 `BOTC_TaowuExecPick()` 都不再把它们当作可献祭的爪牙。新增 `tools/tests/test_taowu_167.py`。
- 【酿酒师（172）· 预写跨夜】`BOTC_BrewerRecUsable()` 去掉 `g_brewRecNight[b] != g_nightNum` 的同夜限制，`BOTC_BrewerOffer()` 也改用「记录存在且角色匹配」判定：预写信息在未被消费前跨夜保留，目标角色之后哪一夜唤醒都能询问使用，不再出现「下一次」「之后登场」永不触发。新增 `tools/tests/test_brewer_172.py`。
- 【掮客（159）· 角色范围】`BOTC_BrokerSelect()` 的角色范围从写死 `0..172` 改为 `BOTC_RoleIdValid()`：隐士（174）、公主（179）与自定义角色（301+）也能正常形成熟客，与酿酒师同一口径。新增 `tools/tests/test_broker_159.py`。
- 【钦天监（165）· 当前阵营】`BOTC_QinDist()` / `BOTC_QinAdjEvil()` 三处 `BOTC_SeatTeam(c) >= 2` 改为 `BOTC_SeatAlign(c) >= 1`：最近邪恶按当前阵营统计，含善良 / 邪恶 token、提线木偶与逆臣转变等，与 `BOTC_WudPickerEvil()` 对齐。新增 `tools/tests/test_qintianjian_165.py`。
- 【狸猫（170）· 目标逐夜清空】`BOTC_NightSkillReset()` 每夜清空 `g_limaoTarget`：某夜没有选人时，上一夜目标不会在下一夜误触发交换；当夜死亡结算仍读得到当晚记录。新增 `tools/tests/test_limao_170.py`。
- 【小提琴手（183）· 技能面板拦截】`BOTC_SkillOpen()` 增加 `g_fidStage != 0` 判断：比赛流程激活期间其他角色的能力面板统一收起，与 `BOTC_PointStart()` 的提名 / 全体指认拦截一致；`test_fiddler_183.py` 增加对应断言。
- 【失忆占位身份（143–146）· 文案】`g_tipAbility[143..146]` 统一为详情页原文「你只知道自己的角色类型是镇民 / 外来者 / 爪牙 / 恶魔。真实角色名只有说书人知道。」，能力表与详情页不再两种措辞。新增 `tools/tests/test_amnesiac_placeholder_text.py`。
- 【邪恶茶会（173）· 文案】`g_tipAbility[173]` 与详情页 `g_tipLine[21159]` 补齐「当前为小怪宝规则」「场上存在疯子」两个不建立条件，五项与 `BOTC_EvilPartyBlockReason()` 分支逐项对齐。新增 `tools/tests/test_evil_party_173_text.py`。本批审计修复均未 build、未实机。
- 【隐士（174）· 随机配板把自己扣没了】玩家反馈「随机配板抽到隐士，最终场上既没有隐士也没有身份标记」。根因是隐士的 -1 与其它设置调整一起累加后被 `oc < 0 → 0` 静默夹掉：`BOTC_Deal()` 里亡骨魔先入 `ocAdj`、隐士后入，真正相减只有 `oc = oc + ocAdj` 一次，名额被扣到 0 后外来者抽取循环 `for (i = 0; i < oc; ...)` 零次迭代 —— 隐士从来没进 `outR[]`，`BOTC_HermitCogSync()` 也就没有座位可补 179；而配比提示的判据是「掷到 -1 + 剧本里有 174」，于是写出了「隐士在场、外来者 -1」的假话，开局校验又复制同一口径并靠 `BOTC_OutsiderSetupMatch()` 把 -1 夹成 0 静默放行（还会把「基础 2 + 亡骨魔 + 隐士在场」这种合法配比误判成 0 名外来者）。现按方案 A 落地：官方加法照旧（所有设置调整先加总、夹到合法区间），再由 `BOTC_Deal()` 在名额结算段处理隐士 —— 名额 `>= 2` 时 -1、镇民 +1 并置 `hermitPin`（抽取时 `outR[0] = 174`，只减少其他外来者）；名额 `== 1` 时按 -0，这一格留给隐士本人；名额 `== 0` 时本局没有外来者。提示改为诚实口径：名额为 0 只写「外来者名额为 0，本局没有外来者」，不出现隐士字样，隐士字样只出现在隐士真被发出去的分支。`BOTC_StartCompCheck()` 改按「真身在场 + 实际名额」判断，在场但名额为 0 直接判错。同一口径下会顶掉已发隐士的三条路径都跳过 174：自定义角色「-N 外来者」顶人（顶不掉时提示「外来者未减少」而不是假写 -N）、巡山人（77）换落难少女、`BOTC_RsRandomSyncOutsiders()` 丢超编；手动配板名额 `BOTC_RsQuotaUpdate()` 补上与随机发牌同口径的 174 分支。新增 `tools/tests/test_hermit_outsider_quota.py`（19 条），同步 `test_tools.py` / `test_hermit_completion.py` 的旧断言、`roles/role_174_hermit.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`。本轮未 build、未实机。
- 【初始单位 · 巡逻（P）/ 潜地】F2 与攻击移动（A）恢复后，玩家反馈巡逻（P）仍无反应。根因在底图单位数据：`Base.SC2Data\GameData\UnitData.xml` 只给初始单位 `Zergling`（玩家俗称「小狗」）写了一条没有 `AbilCmd` 的 `qiehuan` 按钮（旧 mod 遗留，切换公聊私聊已改走脚本 Tab），指令卡因此不完整，攻击 / 移动等基础指令还能由引擎自动生成，巡逻没有按钮可触发。新增 `assets/game/Base.SC2Data/GameData/UnitData.xml`，**只补** `move,Patrol`（索引 4，Row 0 Column 3）与 `BurrowZerglingDown,Execute`（索引 6，Row 2 Column 3）两个按钮，索引与依赖里的官方 Zergling 指令卡对齐；`Move` / `Stop` / `Hold` / `Attack` / `Baneling` 一律不写，继续沿用依赖默认指令卡，保证 A / M 等现有按键不会被整份覆盖弄丢；旧的无 `AbilCmd` 的 `qiehuan` 按钮不再写回。构建时按同名成员整份替换底图 `UnitData`，观察者不可选 / 不可指挥 / 不可指向 / 不可探测与桥视野两条条目原样保留，武器仍然移除（狗不造成伤害）。改动只在单位数据：没有改 31 / 36 同步帧白名单、`ConsoleUIContainer` / `ArmyButton` 的 `Alpha=0` 挪屏、APM 隐藏与自绘 UI；`CommandStub` 只是控制台皮肤的占位帧，不承载指令卡（指令卡在 `ConsoleUIContainer/CommandPanel`），保持 0 高度不动。新增 `tools/tests/test_unit_card_patrol.py`（10 条：成员名、武器仍移除、只声明两条且只允许巡逻 / 潜地、基础指令不得覆盖、巡逻在索引 4 (0,3)、潜地在索引 6 (2,3)、AbilCmd 按钮必须带 AbilCmd、旧 `qiehuan` 已移除、观察者五条标记、桥视野），同步 [regression.md](docs/agents/regression.md) 回归项。本轮 `build` 无法完成（Linux 无 `ctypes.WinDLL`），未实机。

- 【角色审计 P0 · 九条按角色页原文修正】逐条按角色详情页【角色能力】/【规则细节】/【提示标记】原文核对后修复；一条一个提交，均补了单测：(1) **管家 13** 原实现「主人没投票 / 撤票 → `g_vote` 强改弃权」，页面【规则细节】写「即使管家作弊投票，他的票也仍然会被统计并且有效」，现在只私下提醒、票照记，闭眼投票仍由 `BOTC_ButlerVoteCounts` 按主人票计；(2) **亡骨魔 69 × 主谋 42** 原实现按 `g_tokRole[79] == 69` 把主谋身上的「保留能力」一起收掉，页面相克写「亡骨魔死亡，被亡骨魔杀死的主谋依然保留能力」，现在 `BOTC_SourceGoneCleanup` 跳过主谋的 79（81 中毒照收）；(3) **鸩 124** 原实现选中自己也走 `BOTC_MarkDeathQuietSrc`，页面【规则细节】写「如果鸩选择了自己，他会中毒但不会死亡」，现在只落中毒标记；(4) **小精灵 91** 原实现中毒 / 酒鬼时整段作废、不记 `g_pixieRoleBy`，页面【规则细节】写「仍然会正常将他的「疯狂」标记放置在一名镇民玩家的角色标记旁」，现在照常记录并打 116；(5) **戏子（改）169** 原实现只把存活本人算在场，本人一死就清全体 217，页面写「整局游戏中醉酒」「即使你失去能力」、217 移除时机是「离场时」，现在死亡不解除、退出 / 换身份才清；(6) **灵言师 85** 原实现能力失效时把关键词顺延到清醒夜晚，页面【规则细节】写「灵言师会因此消耗他的能力的使用次数，并且无法在随后再让其他玩家转为邪恶阵营」，现在当次即消耗并补落 token 104；(7) **圣洁之魂 89** 原实现基线写死 3，页面【角色简介】写「标准的邪恶玩家数量印在了旅行者列表和初始设置表上」，7～9 人局标准只有 2 名邪恶，现在基线 = `g_mcTab[g_seatN] + 1`（5～9 人 2、10～12 人 3），配板检测 ⑯ 同步；旧断言 `test_cap_default_four` / `test_cap_bounty_hunter_five` / `test_cap_typhon_five` / `test_cap_both_six`（7 人局）改为 3 / 4 / 4 / 5；(8) **混沌 121** 原实现只看 138 无条件算中毒，页面【角色简介】写「转变为善良阵营立即中毒、转变为邪恶阵营立即解除中毒」，现在按 `BOTC_SeatAlign` 当前阵营重算，效果是否仍在看场上是否还有人带 138；(9) **哈迪寂亚 87** 原实现只数「选择活着」的个数，页面【规则细节】写判断只看「选择结算后玩家是否存活」、被免死保护的「选择死」也计入存活，现在结算后按 `BOTC_DeathBlocker` 重算并给被保护者撤掉 112；相克 · 主谋仍按原文「三人都选择存活」判。新增 `test_butler_vote_stays` / `test_vigormortis_mastermind` / `test_dross_self_pick` / `test_pixie_impaired_mark` / `test_actor_death_drunk` / `test_meze_consume_on_fail` / `test_chaos_align_poison` / `test_hades_post_resolution_alive`，更新 `test_holy_soul_base_evil` 与 `test_atheist_impair_guard`；同步 `docs/agents/regression.md`。本轮未 build、未实机。
- 【召唤师（150）· 配板播报】随机配板 / 手动配板 / 确认发放不再往说书人私聊播报「【召唤师】当前没有初始恶魔；在第三夜成功创造恶魔之前，不会因为无恶魔直接判善良胜。」——这句只是解释规则，配板阶段重复出现反而干扰说书人。删除 `BOTC_SummonerInitialSetup()` 末尾的这条 `BOTC_PmStore` 后，三条入口（`BOTC_Deal()` 一键随机、`BOTC_RsApply()` 手动配板、`BOTC_ConfirmDeal()` 确认发放，后两者经 `BOTC_SetupAdjustRun()` 共用）一并静音；同函数里「配置调整：移除初始恶魔 / 找不到可替换的镇民」两条具体动作回执保留。召唤师「无初始恶魔」「第三夜前不因无恶魔判善良胜」的判断（`BOTC_SummonerWaiting()`）与召唤失败判胜 / 局内播报（`BOTC_SummonerFail()` / `BOTC_CheckWin()`）均未改动。`tools/tests/test_summoner_150.py` 增加 8 条（文案在脚本内消失、六条配板 / 发牌入口不再出现、`BOTC_SummonerWaiting()` 四种状态行为、`BOTC_CheckWin()` / `BOTC_SummonerFail()` 判胜口径），同步 [regression.md](docs/agents/regression.md) 与 `AGENTS.md` 统计行。本轮未 build、未实机。

## 2026-12-23

### 新功能
- 【内置剧本 · 毕业考试（18）】民间剧本「毕业考试」（作者 SERRAEVELYN，钟楼剧本博物馆第 772 期）作为内置板落地，板号 **18**，写入 `g_boardRole[(18 * 256) + 0..24]` 共 25 个内置角色：镇民 13（小精灵 91、侍女 24、舞蛇人 49、数学家 50、僧侣 7、旅店老板 26、半兽人 107、哲学家 56、造谣者 28、博学者 54、失忆者 73、罂粟种植者 86、食人族 74）/ 外来者 4（理发师 62、帽匠 120、瘟疫医生 137、解谜大师 109）/ 爪牙 4（麻脸巫婆 67、寡妇 75、召唤师 150、哥布林 99）/ 恶魔 4（小怪宝 112、普卡 44、方古 68、亡骨魔 69）。`BOTC_BoardName()` 返回「毕业考试」，玩家难度 3 星、说书人难度 5 星；选板页「民间剧本」新增第 10 格（slot 9）入口。`解密大师` 统一使用内置 `109 解谜大师`，不新增别名或显示名映射；夜序沿用各内置角色现役位次，未改任何夜序表。封面使用用户提供的 593×250 PNG，按既有规格适配为 `assets/game/botc_board_byks.dds`（256×256 未压缩 BGRA、128 字节头、262272 字节），源图 `assets/source/board_18_biyekaoshi.png`，两者走 Git LFS。
- 【民间剧本《环首奇景》· 固定板 19】新增固定板 **19「环首奇景」**，入口在民间剧本页第 11 格（槽位 10，重点：18 占槽位 9），25 个内置角色、零新角色、零规格文案改动：镇民 13（3 厨师 / 7 僧侣 / 23 水手 / 24 侍女 / 34 弄臣 / 51 卖花女孩 / 53 神谕者 / 54 博学者 / 55 女裁缝 / 59 贤者 / 136 魔术师 / 74 食人族 / 106 异教领袖）、外来者 4（14 酒鬼 / 35 修补匠 / 38 疯子 / 63 呆瓜）、爪牙 4（39 教父 / 40 魔鬼代言人 / 85 灵言师 / 138 炸弹人）、恶魔 4（43 僵怖 / 69 亡骨魔 / 100 痢蛭 / 71 涡流）；**不含旅行者**（怪咖 / 枪手 / 法官 / 流莺 / 官员不实现、不进出场），教父 ±1 外来者、亡骨魔 -1 外来者、酒鬼替换镇民全部走既有配板引擎，夜序沿用内置位次，难度玩家 3 星 / 说书人 3 星。板号 19 在官方号段 1–50 内且原为空闲号，选板 / 开局门禁零改动；封面用用户提供的题字图按既有规格转成 `assets/game/botc_board_hsqj.dds`（256×256、32bpp BGRA 未压缩、单 mip、262,272 字节），原图存 `assets/source/board_19_hanshou.png`。炸弹人保持内置行为与文案：被处决后 10 秒全员指向，最高票只显示票数、由说书人手工裁定，不自动处决；三名保留者没有「幸存」token，需说书人自己记录。核心改动 `BOTC_BoardName()` / `BOTC_BoardPlayerDiff()` / `BOTC_BoardTellerDiff()` / `BOTC_BoardPic()` / `BOTC_BoardAtSlot()` / `g_boardRoleN[19]` 与 25 条 `g_boardRole`、含疯子剧本的 175「疯子助手」挂载；25 份 `roles/*.json` 的 `script` 列表、wiki 板子登记表同步。新增 `tools/tests/test_hanshou_qijing_board.py`（10 条：板号合法与板名、民间剧本槽位、角色集合与分类数量 13/4/4/4、角色名、规格 script 声明、两级三星、封面存在与 DDS 规格、无旅行者残留、175 挂载、方案文档说书人提示）。本轮未 build、未实机。
- 【长夜险恶（板子 20）· 新剧本】新增固定板 20「长夜险恶」（剧本作者 鸭木布拉夫钟楼小镇，25 个角色）：镇民 祖母 / 修行者 / 占卜师 / 侍女 / 舞蛇人 / 女祭司 / 女裁缝 / 巡山人 / 驱魔人 / 半兽人 / 艺术家 / 渔夫 / 镇长；外来者 酒鬼 / 陌客 / 圣徒 / 落难少女；爪牙 召唤师 / 教父 / 麻脸巫婆 / 精神病患者；恶魔 珀 / 牙噶巴卜 / 痢蛭 / 利维坦（13 / 4 / 4 / 4，全部是内置索引，没有自定义角色）。入口在选板页「民间剧本」槽位 11（该页第 12 格；槽位 9 = 18 毕业考试、10 = 19 环首奇景），封面用作者提供的题字图生成 `botc_board_cyxe.dds`（256×256 透明底），玩家 / 说书人难度先按 3 星 / 3 星写入（**星级待用户确认**）。角色能力零新增：教父 ±1 外来者、召唤师 0 恶魔开局与第三夜召唤、酒鬼替换、巡山人 × 落难少女、半兽人「失足」等全部沿用现有实现，没有新增分支；传奇 / 奇遇与其他内置板一样只走 `BOTC_BoardLegacyAddAll()` 的 173 / 177 / 178（默认关闭）。核心改动 `g_boardRoleN[20]` + `g_boardRole[(20 * 256) + i]`、`BOTC_BoardName()` / `BOTC_BoardPic()` / `BOTC_BoardPlayerDiff()` / `BOTC_BoardTellerDiff()` / `BOTC_BoardAtSlot()`，25 条 `roles/role_*.json` 的 `script` 补「长夜险恶」。新增 `tools/tests/test_board20_changyexiane.py`（9 条：板号合法、板名、25 角色槽位顺序、分类数量、选板槽位、封面 DDS 规格与单 mip、星级、无旅行者 / 传奇残留），同步 `docs/agents/changye-xiane-board-plan.md`（方案稿转为已落地记录）、`docs/agents/game-flow.md`、`docs/agents/role-index.md`、`.agents/skills/botc-board-deal/SKILL.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【翻云覆雨 · 固定板 21】民间剧本页槽位 12（第 13 个剧本，自动进第二页）新增 21 号板「翻云覆雨」（清清Jungle）：`g_boardRoleN[21] = 25`，镇民 13 / 外来者 5 / 爪牙 4 / 恶魔 3，槽位顺序按剧本映射表（占卜师、侍女、舞蛇人、筑梦师、女裁缝、哲学家、教授、旅店老板、赌徒、驱魔人、魔术师、食人族、无神论者、隐士、陌客、酒鬼、疯子、修补匠、红唇女郎、女巫、精神病患者、麻脸巫婆、亡骨魔、沙巴洛斯、方古）。`g_boardLegacy[21]` 带灯神（176，默认开启）与私货商人·疯子助手（175，默认关闭）。封面 `botc_board_fanyun.dds` 按仓库口径做成 256×256、32bpp BGRA、未压缩、单 mip，源图 `assets/source/board_21_fanyun_fuyu.png` 与产物均走 Git LFS。
- 【灯神（176）× 隐士 · 4 条相克词条】隐士 4 条可选规则原文转成 4 条相克词条（索引 153–156，`g_jinxCount = 157`），标题显示为「灯神 · 隐士 × 酒鬼 / 疯子 / 通用规则」；新增 `g_jinxOwner` 归属字段（176 = 灯神名下），灯神只作归属 / 图标基底，不写进 `g_jinxA` / `g_jinxB` 当配对角色。相克列表按 `BOTC_JinxShown()` 过滤：普通词条仍要求 A / B 在场或上板，归属词条要求灯神已启用 + 隐士在场。开局后「添加传奇角色」入口隐藏（`BOTC_BsBtnRender`），灯神不能中途加入。
- 【无神论局 · 随机配板纯善良】`g_athDeal` 为真时 `BOTC_DealEvilRoleCount()` 返回 0，`BOTC_Deal` 不再抽恶魔与爪牙（`demonPick = -1`、`mc = 0`、`maxOc = n`），全部座位发善良角色，并跳过赏金猎人配板转邪恶；其余剧本仍是「1 恶魔 + 基础爪牙数」，行为不变。新增 `tools/tests/test_fanyun_fuyu_board.py`（22 条：板号 / 板名 / 角色集合与分类 / 槽位 / 封面规格 / 灯神默认开启与开局后边界 / 4 条词条归属与显示 / 无神论多次采样 0 邪恶 / 其余剧本名额不变 / 方古 × 红唇回归）。
- 【传奇角色 · 骗人精（182）】按钟楼百科「Fibbin」接入传奇角色：能力「每局游戏限一次，一名善良玩家可能会得知“有问题”的信息。」，是否触发、给哪条信息、何时放 token 全由说书人裁定；脚本只接元数据、角色详情、关键词与 token 229「失去能力（骗人精）」，不自动判触发、不改写信息、不放 token，不进夜序 / 唤醒 / 能力面板 / 板池 / Rs 随机配板 / 全员追忆。预设板 1–17 / 板 7 自定义 / 板 101 的最终可选范围见下方「调整」；开局后传奇角色面板与身份标记 /【赋予能力】/ 巫婆 / 哲学家 / 召唤师等选角统一拒绝 182。token 229 按 `BOTC_BoardLegacyHas(182) || BOTC_RoleInPlay(182)` 显示，剧本不含骗人精时隐藏。同步扩容 15 个 `g_tip*` / `g_tipAbility*` 数组到 183、`g_roleKey` 到 183、`g_roleAbilCat` 到 `5673`，`BOTC_AbilCatMark` 放宽到 182；新增 `roles/role_182_fibbin.json` 与 `tools/tests/test_fibbin_182.py`，更新 `test_hermit_completion.py` 的容量断言与详情段边界。角色图已入库：`assets/source/role_182_fibbin.png`（300×300 RGBA）转为 `assets/game/botc_role182.dds`（256×256、未压缩 BGRA32、128 字节标准头、单 mip、262,272 字节），源图与产物都走 Git LFS；该角色无夜序，不需要夜序图。本轮未 build、未实机。
- 【民间剧本分页】民间剧本页改为分页显示：每页仍是最多 12 格（6 列 × 2 行），一页放不下时自动出现第二页；合并四张新板后共 13 个剧本（自定义入口 + 12 张板），第 13 个槽位进入第二页。【上一页】/【下一页】放在【换说书人】按钮左边，只有多于一页的分类才显示；翻页只切换页号、保留已选剧本，点击格子按「页号 × 12 + 格位」换算全局槽位，不会串到第一页的格子；切分类或重新打开选板页回到第一页。核心函数 `BOTC_BoardPageSize()` / `BOTC_BoardPageItems()` / `BOTC_BoardPageCount()` / `BOTC_BoardPageSlot()`。

### 行为变更
- 【选剧本页 · 开始说书后锁定换说书人与翻页】（2026-12-23）：点过【开始说书】后，【换说书人】按钮立即收起，`BOTC_SwapApply`（按钮 / 玩家申请）、`BOTC_SwapAnswer`（说书人应答）、说书人主动选人列表与正式开局后的 `BOTC_TellerHandover` 全部走 `BOTC_BoardStartLocked()` 硬拒绝，不再只靠隐藏按钮；`BOTC_BoardStart()` 同时调用 `BOTC_SwapRejectAll()` 清空队列 / 正在应答的队首 / 弹窗并公聊提示，取消说书或开局失败后恢复按钮与分页。锁定期点击【上一页】/【下一页】由 `BOTC_BoardStartNavBlocked()` 提示「已经开始说书，不能再翻页；如需更换剧本请先点【取消说书】。」，不再毫无反应。说书人退出自动交接仍只在 `!g_started` 时发生。新增 `tools/tests/test_board_start_lock.py`（22 条），同步 `docs/agents/game-flow.md`、`ui-and-sessions.md` 与 `regression.md`。本轮未 build、未实机。
- 【召唤师（150）· 随机配板 5% 与无恶魔开局（2026-12-24 修正口径）】含召唤师的剧本不再必出：`BOTC_PickBoardRoleKind()`（主抽取 + 两个兜底循环）与 `BOTC_PickBoardLastResort()` 对 150 一律按 `RandomInt(1, 100) > 5` 跳过，只有 5% 进入抽取，与无神论者局的莽夫 / 政客等低概率角色同一口径。召唤师只按爪牙（阵营 2）抽取，不会被抽成恶魔；`BOTC_Deal()` 仍按 1 恶魔 + `g_mcTab` 名爪牙配板，`BOTC_SummonerInitialSetup()` 仍把初始恶魔替换成一名不在场镇民，所以召唤师局开局无恶魔、由镇民补位，爪牙数量不变；`BOTC_StartCompCheck()` 第 ⑪ 条继续拦截「有恶魔 + 有召唤师」。同步 `roles/role_150_summoner.json`（lore / effects / tests）、`roles/role_150_summoner_plan.md`、`docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/regression.md`、`docs/agents/graduation-exam-board-plan.md`、`docs/agents/changye-xiane-board-plan.md` 与 `AGENTS.md` 统计行；`tools/tests/test_summoner_150.py` 更新（5% 判定接线与边界、门禁失败跳过 / 通过可抽、最后补位同口径、恶魔池永不出 150、配板仍为 1 恶魔 + `mc` 爪牙、InitialSetup 仍替换初始恶魔 / 无镇民时保留恶魔并提示、开局校验拦截有恶魔）。本轮未 build、未实机。
- 【提线木偶 · 召唤师局 / 小怪宝局暂不落位】配板抽到提线木偶、并且本局是召唤师局（召唤师真身 / 能力 150 在场）或小怪宝局（`g_lmOn`）时，`BOTC_MarionetteSync()` 先走新增的 `BOTC_MarionetteHoldNow()`：把「是提线木偶」118 从抽到的那一格收回来（不落位），只留 `BOTC_MarionetteRoleSync()` 选好的那张「以为自己是」的善良卡，并给说书人一条 `BOTC_NoticeKeep` 系统提醒，说明木偶暂不落位、恶魔首次出现时会落到邻座。恶魔首次出现（召唤师成功召唤 / 带宝者确定）时由 `BOTC_MarionetteSeatAlign()` 沿用原有「先 +1 再 -1」的 `BOTC_MarionetteTakerOk()` / `BOTC_MarionetteMove()` 规则落到邻座善良玩家身上（抽到木偶那一格本来就在恶魔旁边就直接落在原位），两侧都没有可接手座位时只私聊说书人手动处理；待落位状态记在新增的 `g_marionettePending` / `g_marionettePendingSeat` / `g_marionettePendingRole`，换局由 `BOTC_ResetGameVars()` 清零，说书人改了那一格的牌会自动放弃待落位。开局配板检测那圈统计把待落位座位按一名爪牙计入 `mn` / `evilN`（否则小怪宝局爪牙数 ⑫ 会少一名），`BOTC_MarionetteFakeIs()` 也把这一格当木偶读假身份；首夜第 19 位 `BOTC_SendMarionetteToDemons()` 在待落位时改说「暂不落位」，不再谎报「本局没有提线木偶」；`BOTC_LmMarionetteOnce()` 的首夜限制只作用于已落位的常规路径，带宝者晚到第二夜以后也会补一次落位。其他局（有真恶魔的普通局）配板行为完全不变。新增 `tools/tests/test_marionette_defer.py`（24 条：延后开关、收回 118 与提醒、恶魔未出现时继续等、邻座落位 / 原位 / 反向邻座 / 无接手座位、说书人改牌放弃、Sync 调用顺序、换局清零、开局配比口径、首夜告知文案），同步 `docs/agents/regression.md`、`roles/role_093_marionette.json` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【板号 18 · 解除废弃语义】18 不再是「历史遗留 / 废弃号」：`BOTC_BoardValid()` 改为 `1..150` 全部合法；`BOTC_BoardRemapLegacy()` 只保留 `200 → 101`，**旧 18（2026-12-12～16 的西西里街）不再映射到 101**；`BOTC_BoardLegacyAddAll()` 的跳过表只保留自定义剧本 7。影响：旧存档 / 旧参数里写 18 的场合现在按「毕业考试」读取，不再回落到西西里街；这是用户 2026-12-23 明确接受的行为变更。
- 【失忆者（73）· 戏子（改）169 不进可选能力】`BOTC_AmneCanPickRole()` 黑名单新增 169：戏子（改）是全场善良醉酒 + 互认 + 对调胜负的整局规则型能力，失忆者借用会同时改写所有玩家状态，因此首夜选择网格与【失忆角色表】都不再列出；其余角色（含 301..500 自定义）可选性不变。
- 【失忆者（73）× 赏金猎人（90）· 转邪恶改说书人弹窗】失忆者获得赏金猎人能力时不再自动随机挑人：`BOTC_AttachGrant()` 改调 `BOTC_BountyEvilAsk()`，弹窗（`BOTC_ManInfoOpenSeats()` 的 kind 30）让说书人点选 / 填写一名在场镇民转为邪恶，确认后 `BOTC_BountyEvilApply()` 挂「邪恶」15、清「善良」14；点【取消】/ X / 收回唤醒走 `BOTC_BountyEvilCancel()`，不挂任何 token。候选校验 `BOTC_BountyEvilSeatAllowed()` 只接受在场镇民、排除失忆者本人与革命者同伴；哲学家借到赏金猎人仍保持原来的自动挑人。新增 `tools/tests/test_amnesiac_actor_bounty.py`（21 条），同步 `docs/agents/regression.md`。本轮未 build、未实机。
- 【疯子 × 认知偏差隐士 · 按座位逐个发放】场上同时存在疯子（38）与「以为自己是恶魔」的隐士（174）时，两人都要被认知为恶魔，因此各自收一整套假身份（假疯子 / 假爪牙 / 假提线木偶）：新增 `BOTC_LunBiasScan()` 按座位收集名单（`BOTC_LunBiasSeatOk()` / `BOTC_LunHermitDemonSeat()`，只看真身 174 + 魔典认知卡是恶魔，内置与自定义剧本同一口径），`BOTC_LunBiasFakeNext()` / `BOTC_LunBiasMarionetteNext()` 逐个弹窗、逐个发送，答完一个再问下一个。`BOTC_LunInfoAdd()` 改为只发给当前座位，`g_lunMin[(seat*4)+k]`、`g_lunFake[seat]`、`g_lunFakeKillNight[seat]` 全部按座位记账（换座由 `BOTC_SwapPerSeatRuntime()` 搬，新局清零），两个座位互不覆盖、内容不串。过去只弹给其中一个、另一人什么都收不到的问题不再存在。单人场景保持不变：入口仍有 `BOTC_LunHasRealLunatic()` 闸门（只有隐士 / 只有哲学家或食人族借来的疯子时首夜不发这一套），单人疯子照旧一套；【唤醒下一个】提前收起弹窗时由 `BOTC_LunBiasSkipRest()` 一并跳过剩余座位，不再补弹新框盖住唤醒面板。新增 `tools/tests/test_lunatic_hermit_bias.py`（30 条：两人各一套且内容不串、多人疯子各发各的、单人行为不变、隐士判定与假隐士排除、接线守卫）。

### 界面与操作
- 【说书人工具 · 删除测试模式按钮，改为按人数自动常驻】按用户要求移除【说书人工具】里的【测试模式】开关与 `g_testSolo` 手动状态：测试模式改为按**当前在场人数（含说书人）**自动判定——不足 6 人常驻开启、6 人及以上自动关闭，原有作用（假座位情报镜像进说书人私聊【测试·座位N】、代理座位操作技能面板）不变。删除 `g_specTestBtn` 控件、按钮创建与点击分支、`BOTC_TestModeToggle()`、`BOTC_TestSoloAvailable()`；`BOTC_TestSoloOn()` 改为只读 `BOTC_HumanN() < 6`，不缓存开关状态；新增 `BOTC_TestModeSync()` 在 0.5 秒 tick（紧跟 `BOTC_LeftCheck()`）、正式开局 `BOTC_GameStartGo()` 和重开一局 `BOTC_ResetGameVars()` 各重算一次，人数补到 6 人时收起代理面板并清空 `g_proxySeat` / `g_proxyPick`，镜像计数 `g_testSendN` / `g_testSinkN` 改由换局重置。说书人工具第三行保留【代理座位】（x=885、y=266），显隐跟自动判定走，正常多人局仍无入口。同步修改 `tools/tests/test_info_channel.py` 与 `tools/tests/test_tools.py` 的旧入口断言；更新 `docs/agents/ui-and-sessions.md`、`game-flow.md`、`regression.md`、`function-navigation.md`、`storyteller-notice-plan.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【原生 F2 / 巡逻 · 放开 31 / 36 两个同步帧】玩家反馈自己的初始单位（小狗）按 F2 选不中、按 P 没有巡逻。根因是 2026-12-19 为隐藏底部 APM 把原生同步帧 0..39 全关，连带关掉了 31 ConsolePanel（指令卡，巡逻 P 的热键）与 36 ArmyButton（F2 选择全部军队）；主脚本本身没有任何单位 / 选择 / 指令 API，不存在别的拦截。`BOTC_LeaderPanelSuppress()` 改为白名单：只对 31 / 36 显式 `UISetFrameVisible(..., true)`，其余帧（含 32 IdleWorkerButton、35 StatusUI）继续关闭，APM 隐藏口径不变。F2 仍选不中时属于底图单位数据问题（缺 `Army Select` 标记或巡逻指令），不在本次改动范围。本次进一步将 `ConsoleUIContainer` 与 `ArmyButton` 通过 layout 的 `Alpha=0` 和出屏锚点隐藏，不写 `Visible=false`，用于保留 F2 / A / P 热键且不显示原生按钮，并补充 layout 静态守卫。新增 `tools/tests/test_native_ui_frames.py`（8 条：循环仍覆盖 0..39、白名单只含 31/36、31/36 显式 true、其余帧不放开、初始化只调用一次、帧号与官方 natives 常量一致，以及两个 layout 隐藏守卫），同步 [ui-interaction-conventions.md](ui-interaction-conventions.md) 与 [regression.md](docs/agents/regression.md) 的 UI 回归项。本轮 `build` 无法完成（基础图与 StormLib 仍是 LFS 指针，Linux 也没有 `ctypes.WinDLL`），未实机。

- 【夜序预览 · 过滤传奇 / 奇遇】传奇（team 4）与奇遇（team 5）角色，无论内置还是自定义，都不再出现在剧本页夜序预览、游戏内夜序面板和夜序调整列表；只过滤显示，实际夜序结算不变。
- 【不在场身份 · 新增「发放给所有隐士」】「发送不在场身份给：」目标弹窗新增第 4 个按钮「所有隐士」，只在剧本同时含疯子（38）与隐士（174）、且场上真有隐士（真身 174）时出现（`BOTC_BluffHermitBtnOn()` 判定，其余情况隐藏）；点击走 `BOTC_BluffSendToAllHermits()`，把当前这套 3 个不在场身份发给场上所有隐士（悟道者 / 提线木偶的假隐士不算），文案、去重与「最新一份覆盖旧的」沿用 `BOTC_BluffGiveTo()`；目标弹窗加高到 306 让 4 个按钮 + 取消不重叠，主按钮文案与目标弹窗出现条件（`BOTC_BluffTgtNeed()`）同步把这一项算进去。新增 `tools/tests/test_bluff_hermit_target.py`（19 条：显示条件、发放对象、空位与无隐士回执、接线守卫）。
- 【全体指认 · 限定白天公聊】夜间以及白天的私聊阶段都不能发起全体指认，只在白天的公聊阶段开放；不满足阶段时只提示，不启动倒计时。

### 调整
- 【隐士（174）· 认知与配比统一】剧本含酒鬼或疯子时，「是隐士」179 会自动补放并自带对应认知偏差：信息可能错误、自身能力失效，不再叠加「是酒鬼」8 或「是疯子」49；固定板和手动改身份也在正式开局统一补齐。隐士照常参与随机配板，-1 只减少剧本内其他外来者，没有可减对象时按 -0；该修正同步进入开局校验，失败提示只显示允许的外来者数量与当前数量。
- 【灯神（176）· 开局公开相克】板子启用灯神时，正式开始会把当前生效的灯神相克规则逐条播到公聊；未启用或相关角色不满足显示条件时不播。
- 【选板页 · 删除难度评级】按用户要求移除选板页每张剧本下方的「玩家难度 / 说书人难度」两行星级展示：删除 `g_boardDiffP` / `g_boardDiffS` 两个标签控件及其创建、渲染、定位与自定义剧本页隐藏代码；评级数据表与取值函数 `BOTC_BoardPlayerDiff()` / `BOTC_BoardTellerDiff()`、星号拼装 `BOTC_BoardStar()` 与三条前置声明一并移除，全脚本不再有调用点。同步删除 `tools/tests` 中五处星级断言（`test_board_numbering.py`、`test_graduation_exam_board.py`、`test_hanshou_qijing_board.py`、`test_board20_changyexiane.py`、`test_fanyun_fuyu_board.py`）与 `test_board_folk_paging.py` 的控件声明断言，以及 `docs/agents` 里的星级说明（`game-flow.md`、`regression.md`、`graduation-exam-board-plan.md`、`changye-xiane-board-plan.md`、`fanyun-fuyu-board-plan.md`、`hanshou-qijing-plan.md`、`next-phase-plan.md`）。本轮未 build、未实机。
- 【毕业考试（18）· 唤醒全部改由【发起私聊】】本板【唤醒下一个】与【手动唤醒】都只提示并拒绝：两条系统提醒都改成「请点【发起私聊】选择要唤醒的玩家，在私聊里手动处理他的行动」。`BOTC_WakeManualAt()` / `BOTC_WakeApply()` 在本板**不写 `g_awake` / `g_wokeTonight`、不弹角色能力面板、不发角色信息、不请求目标、不自动结算、也不建立私聊**；`BOTC_WakeManualToggle()` / `BOTC_WakeManualPick()` 同样直接拒绝，手动唤醒模式在本板开不起来。限制由新增的 `BOTC_BoardManualOnly()` 按 `g_board == 18` 实时判定，换板（`BOTC_BoardFinish()`）或新开一局（`BOTC_GrimInitData()`）自动复位；其他剧本的自动 / 手动唤醒行为不变。
- 【毕业考试（18）· 死亡触发能力只提醒说书人】月之子 / 呆瓜死亡选择（`BOTC_DeathChoiceStart()`）、心上人、理发师、帽匠、贤者、农夫、报丧女妖、瘟疫医生、罂粟种植者的死亡触发自动化在本板全部关掉：不弹面板、不计时、不自动结算，只给说书人一条私聊提醒「本剧本不自动处理，请你自己手动结算」。同一座位同一类别只提醒一次（新增 `bool[196] g_manualHint`，索引 = 座位 × 14 + 类别，新局由 `BOTC_GrimInitData()` 清零）。其他剧本照常弹面板 / 自动结算。
- 【毕业考试（18）· 白天声称不自动处理】本板点【声称 / 猜测】与【死后声称】不再弹声称面板：玩家收到「请直接在公聊里声明，由说书人手动裁定」的提示，说书人收到一条对应提醒（`BOTC_DeclareClick()` / `BOTC_DClaimClick()`）。猎手 / 造谣者 / 杂耍艺人 / 精神病患者 / 异教领袖 / 炼金术士 / 落难少女 / 月之子 / 呆瓜等声称的自动结算在本板都不触发；其他剧本不变。
- 【毕业考试（18）· 锁定自动胜负】`BOTC_ShowWin()` 在本板且 `g_manualWin` 为假时只提醒说书人「系统判出了胜负结果，但本剧本要你手动宣布」并返回，所有自动结算（处决 / 夜死 / 特殊胜利）都不封盘；说书人自己点【宣布胜负】面板的善良胜 / 邪恶胜 / 平局照常封盘。这里**不使用** `g_winLocked`，否则会连说书人自己的手动宣布一起挡掉。
- 【毕业考试（18）· 夜序提醒不发私聊】每夜由 `BOTC_WakeListHint()` 发到私聊频道的夜序清单（含「即可以唤醒」逐条、非唤醒节点、僵怖 / 教父 / 牙噶巴卜等补充行）在本板整段不发给说书人；其他剧本照常。
- 【毕业考试（18）· 说书人座位无法使用技能】点说书人自己的座位（含提名阶段的「说书人」格）在本板只提示「无法使用技能：本剧本不支持在说书人座位上发动技能，请用【发起私聊】手动处理」，`BOTC_TellerCastOpen()` 不打开使用技能面板、`BOTC_TellerCastRole()` 不给座位 1 赋临时角色；其他剧本照常。
- 【毕业考试（18）· 不提供随机配板】魔典上的【随机配板】（`BOTC_Deal()`）与手动配板面板里的【随机选择】（`BOTC_RsRandom()`）在本板都只弹提示「本剧本不提供随机配板：请逐个角色打勾，选够人数后点【发给座位】」，不再自动配板；手动打勾 `BOTC_RsToggle()`、【发给座位】`BOTC_RsApply()`、【确认发放】`BOTC_ConfirmDeal()` 三条通路照常可用。其它剧本的随机配板不变。
- 【毕业考试（18）· 取消开局配板检测】`BOTC_StartCompCheck()` 在本板直接返回 true：配比 / 外来者数量 / 恶魔与爪牙数量 / 重复角色 / 认知偏差 / 提线木偶 / 堤丰之首 / 卡扎力 / 召唤师×恶魔 / 小怪宝一律不拦；`BOTC_GameStart()` 里的三段克星互斥（异端分子×痢蛭、异端分子×男爵等、戏子（改））也按板跳过；只保留「每个座位都要有身份」与「必须先点【确认发放】」两步，且本板缺身份提示不再提【随机配板】。其它剧本的校验（含板 7 小怪宝放行、召唤师×恶魔拦截）保持不变。
- 【召唤师（150）× 小怪宝（112）】按方案 B 保留召唤师官方无恶魔局（初始恶魔替换为不在场镇民）；`BOTC_LmSetupOk()` 增加 `BOTC_RoleInPlay(150)` 闸门，召唤师在场时即使爪牙数量刚好 = 基础爪牙 +1 也不判成小怪宝局。小怪宝 +1 爪牙、方古 +1 外来者、亡骨魔 −1 外来者等特殊设置按既有引擎行为保留。
- 【骗人精（182）可选范围】预设板 1–17 全部移除 182 候选，板 101 不动；自定义剧本 7 的「传奇/奇遇」可勾选 182，选中后由 `BOTC_LegacyApply()` 强制 `g_legacyOn[182] = false`，默认关闭，由说书人自行决定是否开启；创建自定义角色的图标选择入口显式排除 182。板 18「毕业考试」的「默认加入且默认开启」等 `feat/graduation-exam-board` 合入、18 成为合法板号后再补，本分支不写无效占位。同步更新 `test_fibbin_182.py` 与角色文档。未 build、未实机。
- 【召唤师（150）· 已在场不重复造 / 生死无常不再要求麻脸巫婆 / 首夜不在场身份改发召唤师】① 召唤判定：`BOTC_SummonerSummon()` 在原本的「能力是否生效」之后先调 `BOTC_SummonerRoleOnField()`，只要所选恶魔的真身已经由**任一存活恶魔**占着，本次召唤就无事发生 —— 不写身份、不弹后续面板、不消耗召唤，只给说书人一条「该恶魔已在场，本次召唤无效」私聊；同一角色但那只恶魔已死亡、或换成别的恶魔角色时照常创造。② 死亡裁定：召唤成功后由 `BOTC_SummonerDeathJudge()` 判「场上存活恶魔（真身阵营 3、非 `BOTC_SeatDead()`）≥ 2」，满足就复用麻脸巫婆的「生死无常」两轮面板（先多选阻止哪些恶魔目标不死，再多选任意玩家造成额外死亡），**不再要求麻脸巫婆 / 帽匠 / 卡扎力在场**，只看存活恶魔数。③ 幂等：与麻脸巫婆共用 `g_hagNoDemonKill` / `g_hagPhase` 与新增的 `g_hagJudgeNight`，同一夜只判定一次、只弹一轮；`BOTC_HagPhase1Open()` 一开始就按当前夜次记账，之后同一夜再有人造出恶魔（召唤师或麻脸巫婆）只记一条私聊，不会把已经结算过的流程重新打开；`BOTC_NightSkillReset()` 与换局重置都会清零。④ 首夜「不在场身份」面板：召唤师在场且场上没有恶魔时，原【发送给所有恶魔】改为发给场上的召唤师（`BOTC_BluffSummonerMode()` 判定，`BOTC_BluffSendToDemons()` 按 `BOTC_HasAbility(q, 150)` 定位收件人）；按钮与目标弹窗文案统一由 `BOTC_BluffSendBtnText()` 按实际接收对象拼接（默认仍是「发送给所有恶魔」，召唤师局是「发送给召唤师」，同时有告密者 / 疯子时追加「、所有爪牙」「、所有疯子」），首夜汇总提醒同步改成「给召唤师玩家发放 3 个不在场善良身份」；面板出现条件、3 个不在场善良身份的校验与回执逻辑不变。新增 `tools/tests/test_summoner_150.py`（32 条：已在场拒绝且无副作用、死亡恶魔不挡、不在场正常创造、存活恶魔 ≥ 2 触发、无麻婆也触发、同夜只触发一次、首夜接收对象切换与文案、无召唤师保持原行为、接线顺序），同步 `docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/regression.md`、`roles/role_150_summoner.json` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

- 【民间剧本槽位统一（合并后）】四张新板按用户口径固定槽位：18 毕业考试 → 9、19 环首奇景 → 10、20 长夜险恶 → 11、21 翻云覆雨 → 12；民间剧本页共 13 个剧本（自定义入口 + 12 张板），`BOTC_BoardPageItems()` 返回 13 → 自动分成 2 页，槽位 12 单独在第二页，【上一页】/【下一页】自动显示。分页与槽位解耦：`BOTC_BoardAtSlot()` 仍按分类内全局槽位返回板号。
- 【板 18 · 默认带入骗人精（182）】板 18「毕业考试」的传奇候选只列骗人精并默认开启（`g_boardLegacyN[18] = 1` + `g_boardLegacy[(18 * 8) + 0] = 182`；`BOTC_LegacyApply()` 只在 `b != 18` 时把 `g_legacyOn[182]` 关回 false）；1–17 / 19–21 不列候选，自定义剧本（7）可勾选但默认关闭。骗人精仍不自动触发、不改写信息、不放 token，由说书人决定何时给出「有问题」的信息并手动放 token 229。

### Bug 修复
- 【面板点击 · 分段漏接全面收口（含说书人【是 / 否】夜间无响应）】`BOTC_ClickDo()` 的点击分发分成「提名阶段」（`g_phase != 0`）和「自由 / 夜晚」两段，同一块面板只写进其中一段时，另一个阶段点下去会落到函数末尾：面板不收、结论不写、流程不走。本次逐个核对两段覆盖的控件句柄，新增 `BOTC_ClickPanelShared()` 作为这些面板与说书人工具的唯一一份接线，由 `BOTC_ClickDo()` 在分段之前调用一次，两段分发里各自那一份全部删除。修复清单：① **赌徒** 【死亡 / 存活 / X】夜间（`g_phase == 0`）点击无响应，现在写回结论并收面板；② **说书人判定【是 / 否】** 【是 / 否 / X】在夜间 / 自由阶段同样失效（只在提名段），现在白天、夜间都能作答，且仍只认说书人：有待判定（`g_judgeKind != 0`）时三颗键才写回 `BOTC_JudgeAnswer()` 并继续原流程，玩家点同一块面板的键不作答、答完清 kind 不会二次结算；③ **修行者（114）** 右上角 X 只接在提名段（顺时针 / 逆时针已在两段），现在三颗键统一；④ **猎手 / 贞洁者 / 魔像** 右上角 X 只接在提名段（是 / 否 / 静默否已在两段），现在 X 等同【否】；⑤ **戏法师（149）** 白天公开猜测面板在提名阶段打开后【确定 / 取消 / 12 行类型按钮】全部点不动（原来只在自由段，且非说书人被提名阶段锁提前 `return true` 挡掉），现在玩家在提名阶段照常提交；⑥ **说书人【测试模式 / 代理座位】** 只在提名段，夜间工具面板里点了没反应，现在任何阶段都响应且仍只认说书人（测试模式后改为按人数常驻，这里只剩【代理座位】）；⑦ **灵言师（85）关键词确认【是 / 否】** 由灵言师夜序在夜里弹出，原只接在提名段，夜里点了没反应，现在并入同一份收口（`g_mezeAskSeat >= 2` 守卫、只认说书人）。各面板原结算函数与文案零改动，状态守卫（`g_judgeKind != 0` / `g_gblSeat >= 2` / `g_sgSeat >= 2`）保留，没有待判定时返回 `false` 不吞无关点击。夜间所有说书人判定（洗脑师 × 恶魔 22、炼金术士借能力 32、洗脑师 / 狐媚娘 × 疯子 35、姑获鸟 31、女巫 21、茶艺师 18、疯子假能力 36 等）都能正常点选并走完原流程。新增 `tools/tests/test_click_panel_phase.py`（21 条：直接执行 `BOTC_ClickPanelShared()` 覆盖夜间赌徒写回 / 说书人判定 / 修行者 / 猎手 / 戏法师提名阶段 / 工具按钮权限、无待判定不误吞，以及「只定义一次、只调用一次且排在阶段锁之前、两段不再重复接线」的结构守卫）与 `tools/tests/test_teller_judge_click_dispatch.py`（15 条：按钮 → 结论写回、非说书人 / 无待判定 / 无关控件不吞点击、判定只接在统一收口里、分发器不再自己比句柄、面板创建登记三个按钮、kind 22 / 32 两个反馈入口与答复后继续原流程），同步 `ui-interaction-conventions.md` 第 5.2 节、`docs/agents/function-navigation.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【共用答题框 · 提示行 / 多选列表 / 确认键残留】修复天使·庇护关闭后，疯子手动信息面板仍带着「选择接受庇护的候选玩家…」「确认死亡」「已选：尚未选择」等上一手文案的问题。根因是共用弹窗 `g_miDlg` 的提示行 `g_miNote`、多选列表 `g_mdList`、确认键 `g_miOk` 在面板关闭时只收弹窗、不收控件，下一块面板（疯子假能力 / 假爪牙 / 假疯子等）打开时又没有复位。现在所有复用该弹窗的打开点（天使庇护、天使追责、革命者、军团、牙噶巴卜、疯子各类手动信息、帽匠、典狱长、亡骨魔、醉酒二选一、引路人、灵言师、科学怪人、筑梦师等）统一由 `BOTC_MiSeatFieldsReset()` 复位提示行 / 多选列表 / 确认键文案，关闭时统一走新增的 `BOTC_MiDialogHide()` 一起收起并清空提示行文字；需要提示行、多选列表或自定义确认键的面板在复位之后自行重设，行为不变。`g_mdOpen` / `g_mdRole` 的跨面板残留按用户要求保持另案，不在本次范围。新增 `tools/tests/test_mi_seat_reset_residue.py`（11 条：复位口径、关闭收口覆盖全部 `g_miDlg` 关闭点、14 个打开点均先复位、天使 / 军团 / 革命者 / 疯子各类手动信息面板互不串提示、其他面板提示行与按钮文案不受影响）。本轮未 build、未实机。
- 【首夜互认 · 进度跳过与单人审计】首夜爪牙 / 恶魔互认改为正式开始后每局只走一次，避免夜号或未完成进度让整段被跳过；首夜清单补列互认步骤。电脑 / 假座位没有真人客户端时，说书人也能看到信息审计回执；有假座位或除说书人外无其他真人时可开启测试模式。
- 【首夜互认 · 手动唤醒漏发】玩家反馈「邪恶互认没有通知」，自定义剧本里必现：首夜固定信息原来只挂在【唤醒下一个】的自动链（`BOTC_AutoWakeEvilStep()`）上，而自定义角色（301..500）没有内置夜序、按文档由说书人从魔典【手动唤醒】，整夜不走自动链时爪牙 / 恶魔互认一条都不会发，说书人侧也没有任何「未发送」回执。现在把第 0 / 3 步抽成 `BOTC_EvilMinionInfoSend()` / `BOTC_EvilDemonInfoSend()`（罂粟 / 军团 / 小怪宝口径与「戏子（改）」善良互认全部原样保留），【手动唤醒】入口 `BOTC_WakeManualAt()` 在真正唤醒前调用新增的 `BOTC_EvilInfoManualTopUp()`，按 11 / 17 位次补发并写说书人回执，提线木偶在板时补 `BOTC_SendMarionetteToDemons()`；`g_evilMinionSent` / `g_evilDemonSent` 保证一局一次、与自动链混用不重复（自动链已起步 `g_evilStep > 0` 时不再越位），第二夜与【毕业考试（18）】不补发，换局由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 清零。`tools/tests/test_first_night_evil_info.py` 扩到 24 条（新增内置剧本手动唤醒、自定义剧本手动唤醒、补发幂等、补发让位、毕业考试不补发、自动与手动不重复、接线守卫），同步 `docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/function-navigation.md`。本轮未 build、未实机。
- 【占卜师 · 目标提示去重】占卜师选定两名目标后，说书人只收到一次目标明细，不再由确认入口和答案函数重复播报。
- 【占卜师 · 选完两名目标即在说书人私聊播报】技能确认入口 `BOTC_SkillConfirmCore()` 原来对占卜师只写一条普通 `BOTC_PmStore(g_teller, "X 选择了 A B")`，没有角色前缀、也不是强制系统行，说书人私聊里看不到明确的目标明细。现在占卜师（`r == 5`）改用 `BOTC_PmStorePlain(g_teller, …)` 写系统行「【占卜师】X 选择了 A / B。」，在玩家选满两名目标的同一刻立即出现；其它角色仍走原来的通用播报。答题后的回执保持带目标（「【占卜师】X 验了 A / B，已把『是』发给他。」）；`BOTC_ManInfoOpen()` 标题、`BOTC_FtAnswer()` 的干扰项 / 登记层判定、`BOTC_TrueYesNoAns(5, seat)` 的数学家记账和「有 / 没有」答案口径都不变。新增 `tools/tests/test_fortune_teller_receipt.py`（6 条）锁定。本轮未 build、未实机。
- 【方古 × 红唇女郎 · 传刀导致的方古死亡不继承】核对结论：已成立，无需改脚本。`BOTC_FangGuResolve()` 先把外来者改成新方古（写 68），再给老方古记 `BOTC_MarkDeathByTok(p, 64)`；`BOTC_DemonGoneCheck()` 在「场上还有活着的恶魔」时直接返回，新方古活着，红唇路径不会进入。`tools/tests/test_fanyun_fuyu_board.py::FangGuScarletRegressionTests` 新增 3 条顺序 / 守卫断言锁定，不改逻辑。
- 【提线木偶位置替换 · 不再提示说书人】`BOTC_MarionetteSeatAlign()` 把「是提线木偶」118 从原座位挪到恶魔 / 带宝者邻座的接手者之后，原来会给说书人写一条「已由 X 挪到 Y，座位不变」的私聊；现在这条提示整条删除，搬 token 的逻辑、接手者判定、`g_marionetteAligned` 一次性标记与「已经相邻」/「没有可接手玩家」两条提示都不变。`tools/tests/test_lm_marionette_jinx.py` 的 `test_moves_token_to_positive_neighbour_once` 改为断言不产生该提示，并新增 `test_move_notice_is_gone_from_the_script` 锁定文案已删除、`BOTC_MarionetteMove(mq, cand)` 仍在；同步 `docs/agents/regression.md`。本轮未 build、未实机。
- 【无神论者（83）× 赏金猎人（90）· 随机配板不再同时发出】剧本同时含这两名角色时，随机配板掷到无神论者（`g_athDeal`）后仍可能按 5% 概率抽出赏金猎人；无神论局本来就没有邪恶角色，赏金猎人的能力必然要求一名镇民转为邪恶，两者同场会直接和「无神论局 0 邪恶」冲突。现在 `BOTC_PickBoardRoleKind()` 主抽取、两个兜底循环与 `BOTC_PickBoardLastResort()` 补位都统一跳过 90（其余会改变阵营的 37 / 97 / 106 / 148 仍保持 5% 概率不变），随机配板只做跳过、不给说书人发冲突提示。**只限制随机配板这一条自动发牌路径**：不在任何剧本上加「同时包含两者就拦截」的硬限制，说书人手动配板、改身份、手动挂「邪恶」token 后开始游戏都不受影响，`BOTC_StartCompCheck()`、`BOTC_RsRandom()`、`BOTC_RsApply()` 未新增任何拦截。新增 `tools/tests/test_atheist_bounty_exclusive.py`（13 条：主抽取 / 两个兜底 / 补位都不返回 90、没掷到无神论者时 90 照常可抽、只剩 83 + 90 的极端剧本、发牌流程不写冲突提示、开局检测与 Rs 路径无新增互斥），同步 `docs/agents/game-flow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【重新配板 · 旧认知偏差提示残留】点【随机配板】重新发牌后，说书人私聊窗仍留着上一轮的「【隐士】[3] … 真身是隐士，以为自己是一「珀」（疯子认知偏差）。」。根因是 `BOTC_PmDealClear()` 的前缀清单停在这些提示上线之前：隐士认知偏差（`BOTC_HermitCogSync` 写的 `【隐士】`）、`【随机发牌】`、`【气球驾驶员×提线木偶】`、`【卡扎力】` 与赏金猎人配板转邪恶都没有被清掉，重新发牌只会在旧行后面追加新行。现在 `BOTC_PmDealClear()` 补齐这些前缀（`BOTC_PmDropPrefix()` 仍按前缀连自动换行续行一起删），随机发牌 `BOTC_Deal()`、魔典【随机配板】`BOTC_RsRandom()` 与手动配板 `BOTC_RsApply()` 三个入口统一先清旧提示；手动配板清完再按当前勾选重播一次 `BOTC_RsAdjReport()` 的配板修正，本次发牌的认知偏差提示随后重新写入。新增 `tools/tests/test_deal_hint_residue.py`（9 条：真实执行清空函数验证旧行 / 续行删除且玩家私聊保留、空记录不重画、清单覆盖所有配板阶段提示、三个入口的调用顺序），同步 `docs/agents/game-flow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 工具与构建
- 【测试 · 测试模式自动判定】新增 `tools/tests/test_test_mode_auto.py`（11 条：5 人及以下开启、6 人及以上关闭、说书人格无效时关闭、判定不缓存、`g_specTestBtn` / `g_testSolo` / `BOTC_TestModeToggle` / `BOTC_TestSoloAvailable` 已删除、代理按钮跟随自动判定、5 人保留代理 / 6 人清空代理并收起面板、重开局按当时人数重算且不继承上一局代理、tick / 开局 / 换局三处 `BOTC_TestModeSync()` 接线），行为用例直接执行脚本真实函数体（galaxy_lite）；`test_info_channel.py` / `test_tools.py` 里针对旧开关的断言同步改为自动判定口径。本轮未 build、未实机。
- 【测试】新增 `tools/tests/test_graduation_exam_board.py`（19 条：18 合法、旧 18 不重映射、`BOTC_BoardLegacyAddAll` 只跳过 7、25 角色与 13/4/4/4 分类、角色规格阵营一致、解谜大师内置名、板名 / 3 星 / 5 星 / 封面 / 民间页 slot 9、禁自动唤醒提示与复位、本板手动唤醒只建私聊且不触发面板 / 信息 / 目标 / 自动统计并仍调用 `BOTC_TellerPmTo()`、入口跳过所有面板选择、其他板仍走原路径（含信息位自动回答）、召唤师 × 小怪宝互斥、封面 DDS 规格）；同步修改 `tools/tests/test_board_numbering.py`、`tools/tests/test_bluff_roll.py`、`tools/tests/test_identity_mark_script_scope.py` 中「18 非法」的旧断言，以及 `tools/tests/test_wraith_180.py` 里 `BOTC_WakeApply` 唤醒分支计数（新增本板手动唤醒分支，但不推送亡魂）。同步 `docs/agents/graduation-exam-board-plan.md`（带入方案并补第 0 节最终决定）、`architecture.md`、`game-flow.md`、`next-phase-plan.md`、`role-index.md`、`regression.md`、`function-navigation.md`、`image-asset-audit.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【单测口径同步】`test_hermit_stays_out_of_fixed_board_pools` 改为只允许 21 号板登记隐士（174）；`test_recent_custom_role_jinxes_are_listed` 的相克表容量从 `156` 同步到 `160`、条数从 `153` 同步到 `157`。同步 `docs/agents/game-flow.md`、`docs/agents/role-index.md`、`AGENTS.md` 统计行与 24 个角色规格的 `script` 登记。本轮未 build、未实机，未合 main。

### 工具与文档
- 【民间剧本《环首奇景》（Navean）· 接入方案】新增 [docs/agents/hanshou-qijing-plan.md](docs/agents/hanshou-qijing-plan.md)：30 个角色里 25 个按名称直接映射内置角色（零新角色），5 个旅行者（怪咖 / 枪手 / 法官 / 流莺 / 官员）在脚本里没有阵营位、没有流放流程、没有角色索引，属真正的新角色并需 5 项引擎前置；分类容量、特殊设置、夜序与分享码可行性逐项核对，附 25 人分享码 `B7A2U25292G2S2T3536393A3B3E3P3R3S3T3X43494B4E4S595F6E6G6G`（用脚本真实 `BOTC_ShareDecode()` / `BOTC_ShareCheck()` 离线回读通过）。文档已按拍板更新状态与落地记录，并单列「炸弹人（138）差异说明」：原卡「一分钟后被最多玩家指着的玩家死亡」在本图是 10 秒倒计时 + 说书人手工裁定（唯一自动分支为说书人本人拿到唯一最高票），三名保留者魔典上没有「幸存」标记。同批在 [docs/agents/game-flow.md](docs/agents/game-flow.md) 第 2.1 / 2.2 节补 19 号板与民间剧本接入评估口径，刷新 `AGENTS.md` 统计行与板号说明。
- 【《长夜险恶》剧本实装方案】新增 `docs/agents/changye-xiane-board-plan.md`：把用户上传的《长夜险恶-鸭木布拉夫钟楼小镇》剧本（25 个角色 + 5 条相克）逐条映射到内置索引（祖母 22 / 修行者 114 / 占卜师 5 / 侍女 24 / 舞蛇人 49 / 女祭司 125 / 女裁缝 55 / 巡山人 77 / 驱魔人 25 / 半兽人 107 / 艺术家 57 / 渔夫 79 / 镇长 12 / 酒鬼 14 / 陌客 15 / 圣徒 16 / 落难少女 82 / 召唤师 150 / 教父 39 / 麻脸巫婆 67 / 精神病患者 84 / 珀 46 / 牙噶巴卜 133 / 痢蛭 100 / 利维坦 127），确认 0 个未匹配、0 个自定义角色、13/4/4/4 均在 `BOTC_CatCap()` 的 14/6/6/6 之内、无需扩表；核对特殊设置（教父 ±1、方古 +1、亡骨魔 -1、召唤师 0 恶魔换镇民、酒鬼认知偏差、无神论者 0 邪恶、视为邪恶）均已被引擎覆盖；核对 5 条相克全部已存在，其中召唤师 × 麻脸巫婆、利维坦 × 麻脸巫婆两处判定口径与 JSON 不同；夜序 18 个夜间角色中 17 个已登记位次（召唤师首夜仍为手工），并指出女祭司 / 修行者首夜相对次序与官方 JSON 相反；给出 25 个角色的现成分享码 `B7A2U272E2G2H2J2R2T2U3A3H3M3T3V474H4K4P4R595G5Q63656B6V6V`，并分「零代码分享码 / 固定板（建议板号 20）/ 需新增代码」三阶段给出落地建议与 10 条待拍板问题。板号 18 在本快照仍被 `BOTC_BoardValid()` 拒绝，19 按外部约定已被占用，因此建议用 20。**同日按需求方定稿口径补第 9 节「口径定稿」**：半兽人 / 利维坦（以游戏内现有实现为准）、利维坦 × 麻脸巫婆（第五天进入夜晚后所有来源都不能改成利维坦）、女祭司 / 修行者（保持内置位次）标为「按内置，不修改」；召唤师 × 麻脸巫婆（目标恶魔已在场则本次召唤无效、不在场允许创造、召唤后存活恶魔 ≥2 时复用麻脸巫婆的阻止死亡与说书人制造死亡两块面板且不要求麻脸巫婆在场、同夜双方都造新恶魔只判定一次）与召唤师首夜伪装（场上存在召唤师且无恶魔时「发送给所有恶魔」改为发送给召唤师、内容仍是 3 个不在场善良角色、有人同吃时按钮文案反映实际接收对象）标为「已确定实现口径，代码在独立分支」。本轮只写文档，未改 `scripts/BOTC.galaxy`、未改 `roles/`、未 build、未实机；`check`、`unittest`（1419 条）、`agents lint`、`role index --check`、`role audit --all` 均通过。
- 【方案 · 翻云覆雨】新增 [fanyun-fuyu-board-plan.md](docs/agents/fanyun-fuyu-board-plan.md)：把「609#翻云覆雨-清清Jungle」剧本逐条映射到内置角色（25 个可玩角色全部命中，0 处名称差异、5 处纯措辞文案差异、0 处实质规则差异），核对分类容量（镇民 13 / 外来者 5 / 爪牙 4 / 恶魔 3，未超 14/6/6/6，不需扩表）、特殊设置（方古 +1、亡骨魔 -1、隐士 -0~1、无神论 0 邪恶、酒鬼 / 疯子认知、陌客视为邪恶均已覆盖）、夜序（0 处逆序，不需新排）、分享码（给出可导入的 25 角色码与去掉无神论者的备用码）、人数（5–12 人够用，与人数表不冲突），并给出三阶段落地路径与建议板号 21。未改脚本、未构建、未实机。

## 2026-12-22

### 新功能
- 【说书人发起提名】魔典右下角的【发起提名】按钮现在对说书人同样开放，与玩家版同一个按钮、同一套资格校验（自由提名阶段、今日提名次数、自由提名倒计时、超时后 5 秒冷却）和同一条投票 / 处决流程；说书人本人没有座位，公告与统计写「说书人 提名 X」，`g_nomFrom` 用 0 表示「没有提名者」，不占座位、不写「今天已发起提名」。没有提名者时跳过「提名者陈述」，直接进入被提名者 60 秒反驳与 10 秒投票；贞洁者、女巫、公主、恐惧之灵、精神病患者、城镇公告员等「提名者」钩子按既有 `p < 2` 语义自然不触发，不为说书人提名新增特权。提名一经公告不可撤销，同一座位当天仍只能被提名一次，说书人不能提名自己；暴乱日（181）不开放该入口，避免打断提名链。核心入口 `BOTC_TellerNomWant()` / `BOTC_TellerNomPick()` / `BOTC_NomFromStr()`。
- 【全体指认（说书人工具）】说书人工具面板第四行新增【全体指认】：点一下全场 10 秒倒计时，存活玩家在魔典上点一名**其他**玩家（不能点自己，倒计时内可改选），结束后公聊按得票数从高到低公布、0 票不显示、不公布谁投给谁；每个玩家投给谁只写进投票日志与说书人私聊。纯记录功能，不与任何角色能力挂钩，不触发任何效果、不改胜负与状态。复用炸弹人「全员同时点选 + 座位票数」的机制，但修掉了它结束后不恢复魔典的遗留：开始前逐人记下有没有在看魔典，结束只把原本没看的关回去（提名阶段魔典本来就强制打开，不动）。游戏未开始 / 夜间 / 投票发言阶段不可用；重复点击只提示不叠加；换座与退出按座位实时计算（已退出目标的票作废）；全员 0 票只播一句「本轮没有人指认」。入口 `BOTC_PointStart()` / `BOTC_PointPick()` / `BOTC_PointEnd()`。

### Bug 修复
- 【亡魂（180）· 首夜第 3 位判定被整条邪恶信息链越过】亡魂在夜序表里只有非唤醒节点、没有 `g_roleAct`（默认 0），`BOTC_CanWakeAt()` 按「今晚不能唤醒」处理，于是 `BOTC_FirstNightInfoHasEarlierWake()` 的唤醒名单里没有他：首夜的爪牙信息（11）/ 恶魔信息（13）/ 其他信息（15/17/19）会整条先跑完，科学怪人首夜唤醒（4）、暴风捕手、首夜赏金提醒与 `BOTC_PreGrantStep()` 也都会抢在他前面；只有场上恰好有哲学家（6）/ 炼金术士（7）时才碰巧让位，说书人看到的顺序不稳定，亡魂也漏看这些早期唤醒。新增 `BOTC_WraithBeforeOrd(ord)`（位次 ≤ ord、本夜未判定、未死亡）统一表达「这个非唤醒节点还欠一次结算」：`BOTC_FirstNightInfoHasEarlierWake()` 先走它，`BOTC_AutoWakeNext()` 里那四个固定步骤按 `(!BOTC_WraithBeforeOrd(...))` 让位（科学怪人用自己的第 4 位，其余不限位次），亡魂判定本身也按位次排到异教领袖（78）与失忆者（5）之前。夜序表数值不变，判定完成后邪恶信息链立刻恢复。新增 `tools/tests/test_wraith_180.py::WraithBeforeEvilChainTests`（10 条，含哲学家 / 炼金术士在场与不在场、失忆者并存、死亡的亡魂不让位）。
- 【科学怪人 × 疯子 · 首夜选角面板排在失忆者之后】`BOTC_LunFakeStep()` 首夜挂在科学怪人（132，第 4 位）之后，但 `BOTC_AutoWakeNext()` 里 `BOTC_AmneFirstNightStep()` 排在它前面；首夜 4 位之后最早可唤醒的是哲学家（6 → 650），失忆者（第 5 位，条件 `5×100 ≤ stepOrd`）每次都先命中，说书人永远看不到「132 之后立刻选假能力」。把 `BOTC_LunFakeStep(stepOrd)` 挪到 `BOTC_CultChoiceStep()` / `BOTC_AmneFirstNightStep()` 之前，非唤醒节点按位次调用；触发门槛仍是 132 的位次，不改夜序表。新增 `tools/tests/test_lunatic_fake_ability.py::LunFakeAmneOrderTests`（同时有失忆者 / 只有失忆者 / 没有 132 三种场景 + 调用顺序断言）。
- 【疯子 · 一次性假能力每夜仍问「是否继续欺骗」】`BOTC_LunFakeAskOrder()` 只看 `BOTC_NoOtherOf` / `BOTC_NoFirstOf`，不看今晚是否真会唤醒，而 `BOTC_LunFakeNightOrder()` 的 `act == 5` 闸门在发放当夜之外返回 0，于是祖母（22）/ 灵言师（85）/ 小精灵（91）这类假能力每夜仍弹一次判定 36，点「是」根本不唤醒。新增 `BOTC_LunFakeCanWakeAgain(role)`（`act == 5` 不再有下一次；自定义角色看其他夜晚插入键；每夜 / 条件类要求确有其他夜晚位次），`BOTC_LunFakeStep()` 的次夜分支复用这份判定：不可能再行动就跳过提问、直接按「能力已用完」收口（`g_lunFakeStop`）并私聊说明一次；发放当夜仍照常演一次、照常不提问。新增 `tools/tests/test_lunatic_fake_ability.py::LunFakeOneShotPromptTests`（连续多夜不弹提示、发放当夜照演、可重复假能力仍逐夜询问、判定与唤醒闸门同口径、自定义一次性角色）。
- 【亡魂（180）· 夜序面板与入夜提示完全不显示】`BOTC_WakeListHint()` 有 `r < 0 || r > 174` 的 continue，`BOTC_NightOrderRender()` 三处 `r >= 0 && r <= 172`；180 首夜第 3 位 / 其他夜晚第 1 位会真的执行，说书人却拿不到任何预告。面板的显示集合拆成 `BOTC_NightOrderShowSet(b)`，内置角色按 `c_roleBuiltinMin..c_roleBuiltinMax` 收，不再被 172 截断；入夜提示的非唤醒节点段拆成 `BOTC_WakeHintNonWakeNodes()`，并把亡魂登记进 `BOTC_NonWakeNodeRole()` / `BOTC_NonWakeNodeDesc()`，输出「【非唤醒节点·第 3 位】…（亡魂）：判定今晚能否发动，并私聊告知本人」，死亡的亡魂不列；181 暴乱继续走原来的专门行。新增 `tools/tests/test_wraith_180.py::WraithDisplayTests`（面板显示集合、座位 / legacy 兜底、面板序列 350 排在 132 与 73 之前、入夜提示出现亡魂、死亡不列、旧边界不再出现）。
- 【堤丰之首（111）· 预览排首夜第 1 位但实战永不自动唤醒】`g_noAllFirst[111] = 1` 参与 `BOTC_OrdKeyOf()` 排序（剧本页预览 / 夜序面板排到首夜第 1 位），但 `BOTC_NightOrderOf()` 在入口对 111 特判返回 0，实战永不自动唤醒，等于面板与结算两套口径。选择「预览侧过滤」：`BOTC_OrdKeyOf()` 对 111 返回 0 并在注释写明理由 —— 夜序表与角色规格保留官方位次（首夜 1 / 其他夜晚 56），`role audit` 与相关文档不用跟着改，实际结算路径完全不变。新增 `tools/tests/test_custom_night_order.py::ManualOnlyRolePreviewTests`（两侧排序键为 0、预览序列里没有 111、同表其他位次不受影响、与 `BOTC_NightOrderOf()` 的 111 闸门同口径）。
- 【说书人手动唤醒 · 自定义角色不建私聊】玩家反馈：说书人从魔典手动唤醒自定义角色（`301..500`）时，只有说书人日志显示「唤醒」，不像自动唤醒那样自动建立说书人 ↔ 该玩家的私聊。根因：`BOTC_WakeManualApply()` 把「自定义角色没有内置行动、不弹能力面板」和「不建立私聊」写在同一个 `!BOTC_RoleIsCustom(own)` 守卫里，唤醒成立后直接跳过了 `BOTC_TellerPmTo(q)`；自动唤醒 `BOTC_AutoWakeNext()` 则是在唤醒成功后无条件调用 `BOTC_TellerPmTo(chatTo)`，所以只有手动路径漏。修复：手动唤醒在 `!was && g_awake[q]` 成立后统一调用 `BOTC_TellerPmTo(q)`，不再区分自定义 / 内置角色（内置角色手动唤醒原本就走这条，本次保留并以回归用例锁定）。同时给唯一出口 `BOTC_TellerPmTo()` 补上「已退出玩家（`g_leftDeadP`，蓝叉）不建私聊」的守卫：会话列表里已经没有这个人，手动唤醒不再新建一条只有说书人的空房；座位越界与 `g_who` 未入座原本就返回。收回唤醒、以及被 `BOTC_WakeApply()` 拒绝的死亡 / 离场 / 未入座唤醒没有置 `g_awake[q]`，不会误建私聊。新增 `tools/tests/test_manual_wake_pm.py`（17 条：真实执行 `BOTC_WakeManualApply()` + `BOTC_TellerPmTo()`，覆盖自定义角色与内置角色手动唤醒都建 1:1、排队唤醒不占【结束手动唤醒】、已有会话复用不重建、收回唤醒 / 被拒绝唤醒不建、越界 / 未入座 / 已退出不建空房、`BOTC_WakeManualApply()` 不再含 `BOTC_RoleIsCustom` 防回归，以及 `BOTC_AutoWakeNext()` 仍保留 `BOTC_TellerPmTo(chatTo)` 与各独立夜序的私聊调用）。同步 `docs/agents/ui-and-sessions.md` 第 8 节、`docs/agents/game-flow.md`（新增 1.4 节）、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【角色 / token 选择入口 · 剧本里没有暴乱也能贴标记 / 打 token】根因不是暴乱这一条数据：身份标记（mode 0）与【赋予能力】（mode 34）共用 `BOTC_GridBuildCat()` 的 `g_boardRole` 目录，但 181 暴乱由 `BOTC_GridAddRiotManual` 在面板里手工追加，绕过了剧本边界。现在统一收到一份判定上：`BOTC_RoleInScript(r)` = `BOTC_BoardHasRole(r)`（当前剧本 `g_boardRole`，自定义剧本 301..500 照既有规则）；token 面板用 `BOTC_RoleInScriptOrGrim(r)` = 剧本内或 `BOTC_RoleInPlay(r)`（魔典上已存在的角色要能显示 token）。`BOTC_PickModeRoleAllowed()` 对 mode 0 与 `BOTC_PickModeGrantsAbility()` 覆盖的「赋予 / 获得能力」入口（8/9/21/32/33/34/35/36/39/40/47/48/52/57/60/61/63）统一拒绝剧本外角色，原有阵营 / 相克 / 不在场约束不变；`BOTC_TokHidden()` / `BOTC_IsHiddenTok()` 的板子过滤改走同一判定。删除 `BOTC_GridAddRiotManual` 与两处调用：剧本没有 181 时角色列表和 token 列表都不出现暴乱，手工给 181 补 token 槽也会被 `BOTC_TokHidden()` 挡住；要验收需在自定义剧本（板号 7）里勾选 181，让它随 `g_boardRole` 出现。46 失忆者首夜（`BOTC_GridBuildAmne()` 全角色池）、`g_testSelfOn` 说书人自测、`g_tokFake` 伪造魔典属于角色规则 / 测试视图例外，保持不动；token 面板的实际取数路径（256 个固定槽 → `BOTC_TokOrderBuild()` → `BOTC_TokMatch()` / `BOTC_TokVisibleFor()` → `BOTC_TokHidden()`）不读角色网格，此前漏判是因为只盯身份面板、没有把 token 侧同一份板子过滤一起收口。新增 `tools/tests/test_identity_mark_script_scope.py`（24 条：剧本无 181 时身份 / 赋予能力 / token 三处都不列、注入目录或 token 槽也绕不过、剧本含 181 时正常出现、换剧本立即消失、0..1000 全量角色与剧本一致、剧本内未发出角色仍可标、自定义角色 / 通用 token / 魔典在场角色 / 46 失忆者例外、模式清单与接线），并更新 `tools/tests/test_riot_181.py`；实机可复现：剧本不含暴乱 → 身份标记面板与 token 面板都搜不到「暴乱」。同步 `roles/role_181_riot.json`、`docs/agents/ui-and-sessions.md`（含入口 × 范围审计表）、`docs/agents/roles.md`、`docs/agents/role-index.md`、`docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【夜序预览 · 只能上移无法下移】`BOTC_CInsMove()` 与内置整组交换位置时只换了 `g_ordMoveRole`、没换 `g_ordMoveBase`：自定义角色向上跨过整组后，那组内置角色会带走自定义角色的旧位次，紧接着再下移时重算出来的键和上移前一样，看起来就是「下移没反应」。现在角色与整组的位次一起交换，上移一次跨过整组后可以正常下移回来。到最前 / 最后、或该角色还没放进这一栏时改为私聊提示说书人（「已经在最前面 / 最后面」/「还没放进这一栏」），不再静默。
- 【夜序预览 · 「其他夜晚」滚动条拖不动】原先靠 `BOTC_DlgDragDown_Func` 里的屏幕坐标命中（`BOTC_CPvPanelLeft/Top` 四个 UI 宽度候选 + ±2 像素）判断点在哪个滚动条上，右栏的判定不可靠。现在轨道区域拆成三枚透明点击区——滑块（`g_cPvThumbBtn`）、上方空白（`g_cPvPageUp`）、下方空白（`g_cPvPageDn`），由新增的 `BOTC_NewClickZone()` 创建（null 图片 + 吃鼠标），`BOTC_CPvRenderSide()` 每次跟着滑块重排，点击直接走对话框点击事件进 `BOTC_CPvClick()`；两栏走完全相同的路径。点滑块 = 开始拖动，移动鼠标滚动（`BOTC_CPvScrollDrag()` 只认「第一次鼠标移动定锚点 + 鼠标 Y 位移」，用 `BOTC_CPvThumbTop` / `BOTC_CPvShiftAt` 折算），松开或再按一下结束（`BOTC_DlgDragDown_Func` / `BOTC_DlgDragUp_Func` 双双复位），不再依赖面板在屏幕上的原点。旧实现 `BOTC_CPvScrollPress` / `BOTC_CPvPanelLeft` / `BOTC_CPvPanelTop` / `g_cPvTop` / `g_cPvDragOff` 全部删除。本版本仍没有原生滚轮事件，不接滚轮。
- 【哲学家 × 异端分子（101）· 死亡后能力保留】玩家反馈哲学家复制异端分子后死亡，胜负反转失效。根因：`BOTC_SourceGoneCleanup()` 在哲学家死亡那一支无条件清掉 token 70 与 `g_philoRoleBy`（并把真值行还原成 56），而 `BOTC_HereticCount()` 只认 `BOTC_AbilityWorks(i, 101)`，借用记录一收这份能力就从胜负结算里消失；异端分子本体因为是「即使你已死亡」的被动（`BOTC_AbilityWorks` 不看死亡）不受影响。现在死亡清理在清借用记录**之前**调用新增的 `BOTC_PhiloKeepsHereticOnDeath(q)`：只有 `token 70` + `g_philoRoleBy == 102` + 死亡瞬间 `BOTC_AbilityWorks(q, 101)` 为真（未中毒 / 未醉酒 / 无 224）才写 `g_hereticKeptFromBorrow[q]` 快照，`BOTC_HereticCount()` 把快照继续计入份数，奇数份照旧经 `BOTC_ShowWin()` 唯一出口对调胜负；原始异端分子在同一段清理里撤掉 90 恢复清醒，两份按次数互相抵消。复制其它角色的死亡语义不变（不进快照）。快照在复活 `BOTC_ClearDeath()`、换身份 / 离场（`!dying` 分支）与 `BOTC_ResetGameVars()` 清掉，换座由 `BOTC_SeatSwap()` / `BOTC_TellerHandover()` 对调。新增 `tools/tests/test_philo_heretic_death.py`（23 条：死亡仍反转 / 奇数偶数份、哲学家存活时走原能力层、真身异端分子死亡不变、其它借用角色不进快照、中毒醉酒不保留、清理顺序与复活 / 换身份 / 新局 / 换座接线），同步 `roles/role_056_philosopher.json`、`roles/role_101_heretic.json`、`docs/agents/game-flow.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【自定义剧本分享码 · 导入误报「必须以 B7 开头」】根因：本图运行时 `StringFind` 返回 1 基下标（首字符 = 1，找不到 = -1），`BOTC_ShareCharIndex()` 却把它当 0 基用，`'B'` 读成 10 而不是 9，前缀判定必然失败；同一处偏移还会把角色数量、校验和、角色 ID 整体算错。修复：`BOTC_ShareCharIndex()` 统一 `pos - 1` 转 0 基。为兼容 2026-12-20 首版导出的码（校验和按 +1 计算），`BOTC_ShareDecode()` 先按 0 基校验，不通过时再按首版 +1 校验，两种都接受；实机码 `B7A2X22232425262728292A2F2G2J2K2M2N2P2Q2R2S2T3E3G6F6H7E7N7T7V8W`（28 个角色）现已可以正常导入。
- 【中毒 / 醉酒哲学家的假能力 · 只执行一次】修夜间重复唤醒：哲学家在中毒 / 醉酒时选到小精灵（91）这类「只有开局一次」的信息角色，原来只把假能力记进 `g_philoLostRole` / `g_philoLostNight`，`BOTC_NightOrderOf()` 的非首夜分支在 `g_philoLostNight >= 2` 时直接返回 `BOTC_RestoredOrderOf()` 的信息位锚点 94，没有夜数上限，于是选择当夜之后**每晚**都返回 94：每夜被唤醒一次、每夜弹一次【小精灵】面板、重复发「你得知一个在场的镇民角色」。现改为按所选角色的行动节奏收口：`g_roleAct == 5`（首个夜晚一次类：洗衣妇 0、图书管理员 1、调查员 2、厨师 3、祖母 22、钟表匠 47、寡妇 75、贵族 76、小精灵 91、提线木偶 93、修行者 114、店小二 115、骑士 122、事务官 142、食人魔 148、阴阳师 164、钦天监 165）只在选择当夜唤醒一次，次夜起返回 0，不再唤醒、不再发信息，与 `BOTC_GrantNightOrder()` / 变脸师 / 科学怪人借用路径既有的 `act == 5` 闸门同口径（这三条路径本来就有夜数上限，本次核对未改）。`g_roleAct == 1` 的每夜行动类（共情者 4、占卜师 5、哲学家本人 56 等）行为不变，状态异常期间仍按自己的其他夜位次唤醒、效果照旧不生效；真复活归类与真正的游戏首夜同样不变。另把【哲学家】浪费能力时的说书人私聊文案从「状态异常期间会一直按……被唤醒」改成「当夜仍会按……被唤醒一次」，与实现一致。新增 `tools/tests/test_philo_fake_ability_once.py`（14 条：选择当夜返回 94、次夜 / 第三夜 / 第 9 夜返回 0、第 1 夜选中仍按首夜表、17 个首夜一次类角色逐个覆盖、寡妇 / 提线木偶走 30、共情者每夜不变、解除中毒 / 死亡 / 真复活 / 真首夜 / 哲学家本人不变、闸门位置接线），同步 `docs/agents/game-flow.md` 第 1.1 节、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【首夜互认 · 准备阶段入夜整段被跳过】玩家反馈首个夜晚「恶魔与爪牙互认」完全没有发生：说书人没有任何提示，恶魔和爪牙也收不到互认私聊。根因：`BOTC_AutoWakeEvilStep()` 用 `g_nightNum == 1` 判首夜，而准备阶段点【进入夜晚】时夜号是 0（与镜像双子 64 同一处坑），整段固定信息（爪牙 11 / 落难少女 13 / 疯子 15 / 恶魔 17 / 提线木偶 19）直接 `return false`，没有任何回执也没有任何私聊。改用「本局还没发过（`g_evilInfoDone`）+ 夜号不超过 1」：夜号 0 / 1 都发，走完整段即记为已发，`BOTC_AutoWakeReset()` 只在已发完或还没开始时归零 `g_evilStep`（正走到一半不重置），所以游戏正式开始的重置不会把爪牙互认重发一遍，第二个夜晚起也不再走这一套；新开一局由 `BOTC_ResetGameVars()` / `BOTC_GrimInitData()` 清零。顺带补齐边界回执：剧本没有爪牙、爪牙 / 恶魔未入座时，`BOTC_SendFirstNightMinionInfo()` / `BOTC_SendFirstNightDemonInfo()` 各写一条说书人提示，不再「什么都没发生」。新增 `tools/tests/test_first_night_evil_info.py`（12 条：正常首夜、夜号 0、第二夜不重复、一局一次、更早角色让位、自定义角色占首夜位次、无爪牙、未入座、提线木偶、接线守卫），同步 `docs/agents/game-flow.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。

### 界面与操作
- 【夜序预览 · 删除两侧滚动条，翻页按钮独占翻页】两栏「首个夜晚 / 其他夜晚」右侧的竖直滚动条整体删除：轨道与滑块图片（`g_cPvTrack` / `g_cPvThumb` / `g_cPvThumbY` / `g_cPvThumbH`）、三枚透明点击区（`g_cPvThumbBtn` / `g_cPvPageUp` / `g_cPvPageDn`）、拖动状态（`g_cPvDrag` / `g_cPvDragY0` / `g_cPvDragShift0`）、常量 `c_pvTrackW` / `c_pvTrackH`、函数 `BOTC_NewClickZone()` / `BOTC_CPvTrackX()` / `BOTC_CPvThumbH()` / `BOTC_CPvThumbTop()` / `BOTC_CPvShiftAt()` / `BOTC_CPvScrollDrag()`，以及 `BOTC_DlgDragDown/Move/Up_Func` 里的滚动条分支全部移除。翻页只保留 ▲ 上一页 / ▼ 下一页：新增 `BOTC_CPvPages()`（总页数，空列表也算 1 页）、`BOTC_CPvPageStart()`（页首对齐 14 行并夹在 0..末页）、`BOTC_CPvPageRender()`（栏标题右侧 `g_cPvPageLbl[side]` 写「第 X / Y 页」，首页的上一页 / 末页的下一页置灰），`BOTC_CPvPage()` 在两端原地不动；分页按整页推进，末页不足 14 行时下方留空，所有行都至少出现在一页里，两栏各自独立。滚动条腾出的横向空间用于加宽翻页按钮：130 → 170 宽（`x + 384` / `x + 560`，右边缘 `x + 730` 仍在栏宽内），文字不再省略。`tools/tests/test_custom_night_order.py` 的 `ScrollWindowTests` 改写为 `PagingTests`（7 条：总页数向上取整、每行至少出现一次、首页 / 末页夹住、来回翻页到两端停住、行数不足一页、跨栏独立、非法栏号忽略），`PreviewLayoutTests` 改为断言滚动条控件 / 状态 / 函数彻底不存在、页码位置与按钮置灰接线、翻页按钮 ≥160 宽且不越栏宽，`PreviewClickTests` 改为两栏翻页按钮路由。同步 `docs/agents/ui-and-sessions.md`、`docs/agents/custom-night-order-plan.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【夜序预览 · 底排精简】删除 `关闭`、`放入首个夜晚`、`放入其他夜晚` 三个按钮及 `BOTC_CPvPickedRole()`、`g_cPvPutFirstBtn` / `g_cPvPutOtherBtn` / `g_cPvCloseBtn`：要放进某一栏就点那一栏里「＋ …（未加入，点击放入）」的行；底排只剩 `恢复默认`（150 宽，x=610）+ `关闭并保存`（170 宽，x=780），后者是面板唯一的保存出口，没改动时等同关闭、不写盘（保存失败仍留在面板）。`tools/tests/test_custom_night_order.py` 由 57 条扩到 69 条（新增 `ScrollWindowTests.test_drag_moves_by_pixel_delta` / `test_drag_noop_for_untouched_column`、`PreviewClickTests` 8 条覆盖上移 / 下移双向、边界提示、未放入提示、两栏滚动条点击区、保存出口、非说书人不可操作，以及 `PreviewLayoutTests` 的按钮宽度、底排按钮、提示文案、点击区替代坐标命中四条），并修正 `Harness` 形参按调用绑定的问题（原来写进共享 scope，会被被调函数覆盖同名参数）。同步 `docs/agents/custom-night-order-plan.md`（5.2 / 5.3、分阶段表加 A3、待实机清单）、`docs/agents/ui-and-sessions.md` 第 2.4 节与 `docs/agents/regression.md`。本轮未 build、未实机。

### 调整
- 【入场播报 · 彩名只写开标签自动补齐 `</c>`】原来 `BOTC_ShopIntroCheck()` 复用取名的 `BOTC_ValidColorName()`，要求扫描结束时嵌套深度必须回到 0，所以玩家只输入 `<c val="ffffff">大家好`、漏写闭合标签时一律返回 4，提示「颜色代码格式不正确：只允许 `<c val="RRGGBB">文字</c>`。」。现在新增 `BOTC_ShopIntroColorClosed()`：一次扫描同时做校验与收口，标签全部合法（含 6 位十六进制）时按开标签出现顺序栈式配对，把缺少的 `</c>` 追加在正文末尾；已经正确闭合的正文原样返回（不改写、不重复补），非法颜色值（非 6 位十六进制）、没有对应开标签的多余 `</c>`、标签名大写 / 单引号 / 多余空格等其它写法、颜色标签以外的 `<…>` 与 `@` 仍返回空串按格式错误拒绝，提示文案不变。校验改读该函数，保存 / 预览 / 播报三条路径（`BOTC_ShopIntroSave()` / `BOTC_ShopIntroPreview()` / `BOTC_ShopIntroBody()`）都在入库或显示前补齐，所以写进 `shop/introTxt` 的就是补齐后的文本，再次打开编辑框看到的也是它；未购【彩色名称】时仍走先静默去色的原分支，补齐绕不过颜色门。新增 `tools/tests/test_shop_intro.py` 的 `ShopIntroColorCloseTests` / `ShopIntroColorCloseWiringTests`（16 条：单个 / 多个未闭合栈式补齐、已闭合原样、大小写与引号变体、非法 hex、多余 `</c>` 与其它标签、空输入、超长输入、保存后再次编辑往返、保存先补齐再写 bank、提示文案不变），并让 `tools/tests/galaxy_lite.py` 支持 `\"` 转义字面量以便直接执行真实函数体。同步 `docs/agents/game-flow.md`（第 4 节入场播报输入规则）、`docs/agents/regression.md`、`docs/agents/function-navigation.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【科学怪人 × 疯子 · 假能力独立夜序】原来只在 `BOTC_BoffinSetRecipient()` 末尾跟一次 `BOTC_LunFakeAbilAsk()`，说书人不一定能看到、还能和科怪流程重复弹；现在改成独立夜序步骤 `BOTC_LunFakeStep()`：剧本角色列表上有科学怪人（132，`BOTC_RoleOnBoard(132)`，不要求本局在场）且场上有疯子（`BOTC_RealLunaticSeat()`，真身 38 / 哲学疯子 / 食人族吃到 / 借到都算）时，首夜在夜序表 132 的第 4 位之后插一次选角色面板（132 这次不在场也照插），之后每夜在假能力对应夜序之前先弹判定 36「今晚还继续骗他吗？」——是 = 当夜仍按假能力位次唤醒疯子（面板照开、`BOTC_SkillWorks()` 对 `g_lunFakeAct` 返回假、不产生任何效果），否 = `BOTC_LunFakeCancel()` 收回并置 `g_lunFakeStop`，此后不再提示也不再唤醒；首夜点【跳过】同样走取消入口。同一夜只弹一次（`g_lunFakeAskNight`），科怪流程末尾的调用已删除。可选范围按最终口径是善良阵营（镇民 / 外来者，在场与不在场都可以，`BOTC_LunFakeRoleAllowed()`），相克排除抽成 `BOTC_BoffinRoleBanned()` 与真实科学怪人共用（14 酒鬼 / 38 疯子 / 62 理发师 / 74 食人族 / 80 农夫 / 91 小精灵 / 97 政客 / 101 异端分子 / 117 变脸师 / 118 悟道者 / 124 鸩 / 148 食人魔 / 169 戏子（改），169 为本次按用户确认新增，真实科怪与疯子假能力一起排除）。判定 36 被其它判定顶掉时改为「顶掉等于未答」：只把 `g_lunFakeAskNight` 清回 0 并在说书人私聊说明，下一次点【唤醒下一个】重新询问，不再按「否」静默取消假能力。疯子收到的私聊与真恶魔**逐字一致**：接收者（恶魔）收到 `【信息】你被赋予了「X」的能力`，科学怪人本人收到 `【信息】你赋予了恶魔「X」的能力`（两份都点名角色，都不出现「科学怪人」「额外拥有」这类来源分句），疯子假能力逐字复用恶魔那一句原文，删掉原「你得知X」泛化句和给说书人的「可把其中一名假爪牙说成他的科学怪人」提示，说书人侧回执（玩家不可见）措辞不变。顺带收口重复唤醒：`BOTC_LunFakeNightOrder()` 新增「未确认继续不唤醒」与 `act == 5` 闸门，祖母 22 / 灵言师 85 / 小精灵 91 这类首夜一次角色不再每夜按 `NoOtherOf` 反复弹面板；自定义假能力按自己的插入键判断（只有首夜键的一次性角色不跨夜重复），唤醒侧 `BOTC_ActRoleOf()` / `BOTC_WakeApply()` 的 `<= 172` 上限改为 `BOTC_RoleIdValid()`。新增 `tools/tests/test_lunatic_fake_ability.py`（33 条：首夜插入位次与 132 在场无关、剧本无 132 不插、同一夜只弹一次、发放当夜不弹继续、点「是」才唤醒、继续提示排在假能力唤醒之前、点否 / 跳过取消后不再提示也不再唤醒、`act == 5` 不重复、每夜角色确认后每夜唤醒、同一夜只醒一次、死人 / 离场不唤醒、自定义角色两种键、选择范围（在场善良角色可选中、邪恶 / 爪牙 / 恶魔与相克清单被排除、真实科怪仍要求不在场）、三条玩家侧文案逐字锁定（恶魔与疯子完全相等、科学怪人不同且各自含角色名、玩家侧不得出现「科学怪人」「额外拥有」「你得知」）、接线顺序），同步 `docs/agents/game-flow.md`（新增 1.3 节）、`docs/agents/regression.md`、`docs/agents/custom-night-order-plan.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【自定义剧本分享码 · 传奇 / 奇遇不再阻断导出】剧本里存在传奇（team 4）/ 奇遇（team 5）角色时，导出不再整份拒绝，改为自动跳过这些角色、其余角色照常生成分享码，状态栏提示「传奇 / 奇遇角色已自动忽略 N 个」；数量与恶魔只统计真正写进码的角色。含自定义角色（`301..1000`）仍明确拒绝「该剧本带有自定义角色，无法分享」，隐藏 / 占位身份（143..146、123、124）同样拒绝，不静默丢弃。导入端行为与提示不变，仍拒收传奇 / 奇遇 ID。新增 `BOTC_ShareLegendCount()`。同步更新 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `tools/tests/test_share_code.py`（31 条，含实机旧码回归与导出跳过用例）。本轮未 build、未实机。

### 工具与构建
- 【仓库整理 · 移除被跟踪的 `.attachments/`】合并前就已进 main 的聊天附件缓存目录 `.attachments/` 共 5 个文件（4 份 md 索引快照 + 1 张 `西西里街-剧本图标-256.png`）从版本库删除，本地不再保留。删前全仓核对：`git grep ".attachments"` 与 5 个文件名片段在脚本、`tools/`、`tools/tests/`、`docs/`、`roles/`、`AGENTS.md`、`README` 中均无引用；其中 `.attachments/file_z87qjin-…/…md` 是 `docs/wiki/BOTC角色页索引.md` 的旧快照（295 行，正文 371 行，`列说明` / `状态汇总` / `附录 A/B` 全在正文里），内容无独有部分，删除不影响文档体系。`.gitignore` 新增 `# Chat / editor attachment cache` 分节与 `.attachments/` 规则（原来没有该规则，才导致误提交），以后不再被 `git add .` 带进来。本轮只删附件与 `.gitignore` 一行规则，未改脚本与工具链，未 build、未实机。

## 2026-12-21

### 新功能
- 【观察者名单 · 录入首批句柄】`BOTC_Init()` 末尾的观察者名单从空表改成 1 条：`g_obsHandleN = 1`、`g_obsHandle[0] = "5-S2-1-4782958"`，写法与上面的黑名单条目完全对齐（子串匹配、区分大小写）。该句柄进图时由 `BOTC_ObsCheck()` 在黑名单通报之后播一次「【观察者】… 已被列入观察者名单，请注意其行为。」并打 `g_obsP` 标记，不踢出；之后任何人对他说【踢出玩家】都走二次确认 + 立即踢出。名单仍是脚本内数据，改完需重新构建才生效。本轮未 build、未实机。
- 【玩家管理 · 观察者名单 / 立即踢出 / 踢出默认票】新增观察者名单：存储与通报沿用黑名单那一套（`BOTC_Init()` 末尾 `g_obsHandle` / `g_obsHandleN`，句柄子串、最多 32 条），进图时 `BOTC_ObsCheck()` 排在 `BOTC_BanCheck()` 之后逐个真人座位匹配 —— 命中者**不踢出**，只播一条「【观察者】… 已被列入观察者名单，请注意其行为。」并给 `g_obsP[物理玩家]` 打标记，被黑名单踢出的座位跳过；两份名单完全互不影响。之后任何玩家或说书人对观察者点【踢出玩家】（身份标记面板按钮与 `-kick` 选座两条入口）都跳过投票、不占踢出冷却：`BOTC_KickStart()` 直接转 `BOTC_ObsKickAskOpen()` 弹二次确认框（`BOTC_ObsKickAskAnswer()`，取消什么都不做），确认后 `BOTC_KickNow()` 立即踢出，移出流程与投票通过共用新增的 `BOTC_KickRemove()`（开局前删座 / 开局后蓝叉保留座位、恶魔离场接位与胜负判定、名字句柄快照一条不落）。普通目标的投票保持原样，但发起人默认投赞成票（`BOTC_KickSeedYes()`，自己踢自己不计），他自己那份【是】/【否】直接收起，不用再点一次。两个新弹窗的点击由 `BOTC_PlayerAdminClick()` 在阶段锁之前统一分发，提名阶段也能用；待确认状态按物理玩家记（`g_obsKickSeat`），换局与新局清零。新增 `tools/tests/test_player_admin.py`（40 条，含 `BOTC_MuteTicks` / `BOTC_MuteAllow` / `BOTC_ObsSeat` / `BOTC_ObsCheck` / `BOTC_KickSeedYes` / `BOTC_ObsKickAskAnswer` / `BOTC_MuteOpen` / `BOTC_MuteApply` 的真实函数体执行与接线顺序断言），同步 `docs/agents/game-flow.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md`、`docs/agents/workflow.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【洗脑师（66）/ 狐媚娘（153）× 疯子目标二次确认】这两个爪牙在夜间选人 / 选人加角色时，如果选中的玩家**真身**是疯子（`BOTC_SeatTrueRole()` 读回 38，酒鬼 / 提线木偶 / 悟道者的伪装一律还原成真身，每次现算不缓存），不再直接结算，先给说书人弹一个二次确认面板（复用说书人【是 / 否】判定框，新增判定类型 35，只发给 `g_teller`，玩家侧看不到）：**确认** → 恢复这一次选择并重入 `BOTC_SkillConfirmCore()`，洗脑 / 魅惑按原逻辑照常结算（含中毒 / 酒鬼失效分支，以及洗脑师原有的「目标登记为恶魔」判定）；**取消** → 本次选择不生效、不消耗能力，清掉目标（洗脑师连已选角色槽一起清）后由 `BOTC_SkillOpen()` 重新打开选择面板。拦截点：洗脑师在 `BOTC_ComboResolve()` 的 `r == 66` 分支（`BOTC_SkillWorks()` 之后、`BOTC_CerenApply()` 之前），狐媚娘在 `BOTC_SkillConfirmCore()` 的 `r == 153` 分支（`BOTC_TellSkillChoice()` / `BOTC_VixenChoose()` 之前）；其他角色、普通目标、以及「表面是疯子但真身不是 38」一律不弹。等待确认期间玩家重复点确认由 `g_lunAskOn` / `g_lunAskSeat` 直接忽略，重复点面板按钮只结算一次（`BOTC_LunaticAskAnswerCore()` 先清待确认标记再分支）；换座（发起人或目标）、换说书人、切阶段、第二局统一走 `BOTC_LunaticAskClose()`，不残留 `g_lunAsk*`。新增 `tools/tests/test_lunatic_target_confirm.py`（21 条：真身 / 表面疯子 / 普通目标与角色过滤、确认恢复选择、取消清空且不消耗、重复点击幂等、说书人可见与玩家侧不泄露、两个角色的接线顺序、重置点），同步 `roles/role_066_cerenovus.json`、`roles/role_153_vixen.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

### 界面修复
- 【玩家角色标记面板 · 说书人【屏蔽】改【禁言】】身份标记面板底部那枚按钮对说书人改成【禁言】（其他玩家仍是【屏蔽 / 解除屏蔽】，只改说书人那一格，屏蔽与私聊过滤逻辑一字未动）：点开弹原生下拉框选 1 / 2 / 3 / 4 / 5 分钟（`c_triggerControlTypePulldown`，默认选中 1 分钟），点【确认禁言】后按 `BOTC_MuteTicks()` 写 `g_muteP[物理玩家]`（120 拍 = 1 分钟）并在公聊播「【禁言】说书人禁言了 某玩家（N 分钟）。」；禁言期间该玩家公聊在 `BOTC_SpamAllow()` 之前被 `BOTC_MuteAllow()` 拦下，私聊告诉他还剩几秒，到点自动恢复，不影响私聊、提名发言权与屏蔽关系。按钮只在游戏正式开始（10 秒倒计时走完、`g_started` 为真）后可用，倒计时内点击只提示；换局清零。同批测试与文档见上一条。本轮未 build、未实机，下拉框位置与时长选择手感需实机确认。
- 【16:10（1920×1200）越界收边】游戏内 UI 高度固定 1200、16:10 宽度为 1920，按此把非夜序预览的越界控件统一收回可视区，只动布局与点击命中，不改业务逻辑：① 自定义剧本页三颗二级入口（【自定义角色】/【分享码】/【夜序预览】）原来排在顶部分类行右侧 `1490..1690 / 1710..1910 / 1930..2130`，第三颗整颗超出 1920（右溢 210）说书人点不到；现统一移到页面底部新增一行，`y=1120`、三颗 200×44、`x=25 / 245 / 465`（右边缘 665），位于槽位两行 `y=1000 / 1060`（底边 1104）之下，不压已手调的网格与底部按钮行；点击仍由 `BOTC_CustomClick()` 按控件句柄分发，按钮与点击区域不会错位。② 右侧「已选」标题原来 1120 宽（`1140..2260`，右溢 340）且整行约 800px 会被裁，现拆成两行、控件宽收到 740（`1140..1880`）：`g_cSelTitle` 显示「自定义板 N「剧本名」　已选 X / 40」，新增 `g_cSelTitle2` 显示各阵营计数；分组标题 `g_cGrpLbl` 宽 800 → 740。③ 右侧已选列一行 8 格原按 16:9 排（列距 120，第 8 格图标到 2040、名字标签到 2096），1920 下整列看不见也点不到；列距收到 96、名字标签 96 宽仍居中在图标正下方，第 8 格图标右边缘 1901、名字标签 1918。④ 开局 15 秒倒计时 560×36 从 `topLeft(1600, 990)`（右溢 240）改为 `c_anchorTopRight(20, 990)`，1920 下为 `1340..1900`；其它计时仍回 `c_anchorTop` 居中。⑤ 传奇 / 奇遇选择浮层 `g_legPanel`（640×470）x 1320 → 1270，右边缘 1910。夜序预览二级面板由另一条任务改造，本次未改它的坐标、尺寸与按钮；4:3（1600）不在范围，未为它重排列宽或分组表。新增 `tools/tests/test_ui_viewport_1610.py`（9 条：三颗入口右边缘 ≤1920 且左边缘 ≥0、同一行不重叠、点击仍按句柄、两行标题 / 分组标题 / 8 格已选列右边缘、倒计时右锚点与右边缘、全脚本字面坐标扫描，夜序预览除外），同步 `docs/agents/ui-and-sessions.md`（新增 2.5 节并修正夜序预览入口位置）、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。

## 2026-12-20

### 新功能
- 【自定义角色 · 夜序插入（方案 A+B+C）】自定义剧本的自定义角色不再靠「角色级全局设置」推断夜序位置，改成**每个剧本槽位各存一份插入位置**：玩家自定义角色（`301..500`）只能在当前剧本里显式插入，插入后才参与夜序面板、入夜提示与自动唤醒；没有插入键就不自动唤醒，由说书人从魔典手动唤醒。数据用编码键 `base × 100 + sub`：`base` = 内置角色现役位次（`g_noAllFirst` / `g_noAllOther` 的值），`sub = 50` 表示该位次的内置角色本身、`10..49` 插在该位次内置角色之前、`51..90` 之后、`1..9` 保留给附加唤醒节点（帽匠 / 书生 / 给予能力 / 裁决 / 暴乱狸猫 / 报丧女妖等原有 offset 不变）。同一角色首夜与其他夜晚各存一份、两侧完全独立。新增 `g_cInsFirst` / `g_cInsOther`（当前槽位内存）与 `g_cOrdFirstKey` / `g_cOrdOtherKey`（有效夜序键层），由 `BOTC_CustomOrdBuild()` 按「当前剧本已勾选且可见」重建；内置表 `g_noAllFirst` / `g_noAllOther` 永不被自定义角色改写，`BOTC_NoFirstOf` / `BOTC_NoOtherOf` 对自定义角色只返回 `base`。`BOTC_NightOrderPosMax()` 把插入键的 `base` 一并算进上限；`BOTC_NightOrderPosMax` / `BOTC_NightOrderRender` / `BOTC_AutoWakeNext` / `BOTC_NonWakeOrderStep` 以及原有约 30 处夜序排序点统一从 `×10` 改成 `×100`（游标 `g_nightCursorOrd` 改为 `/100` 还原），保证「预览里的顺序」与「实际唤醒顺序」一致。存档只写 `nv = 1` + `nf{ID}` / `no{ID}`（与角色列表同范围过滤，未勾选 / 已删除的键顺手删除），读档先清空再读、非法键按 0 处理；切换槽位、清空剧本、删除角色、取消勾选、开局 / 第二局都会重建键层，不留上一份位置。旧 `nm{ID}` / `ab{ID}` 保存时删除。**自定义剧本备份机制按用户决定已永久取消**，本次不为插入位置新增任何备份键或恢复分支。新增 `tools/tests/test_custom_night_order.py`（34 条：编码 / 解码、默认底部、内置整组前 / 后与整组跨越、首夜与其他夜独立、恢复默认、读档过滤未勾选与不可见角色、无插入不唤醒、删除 / 取消勾选清理、`×10 → ×100` 迁移守卫、预览顺序 = 唤醒顺序、预览入口点击不穿透、分享码不涉及），同步 `docs/agents/custom-night-order-plan.md`（状态改为已实现，备份段落改为「已取消，不适用」，旧 `nm` / `ab` 段落改为「直接删除」）、`docs/agents/roles.md`、`docs/agents/ui-and-sessions.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【自定义剧本 · 文本分享码】自定义剧本页顶部新增【分享码】按钮，打开独立二级面板（底部按钮行已排满，不动原布局）：导出把当前槽位 1..12 的角色生成单行分享码显示在 EditBox 里供复制，导入把分享码粘贴到另一行 EditBox 后整份校验再写入当前槽位。码内容 = `B7` + 版本 `A` + 角色数量 + 角色 ID 列表 + 2 位校验和，字符集为 `23456789ABCDEFGHJKMNPQRSTUVWXYZ`（31 个，避开 0/O/1/I/L），每个角色 2 位（`31² = 961 ≥ 301`），40 个角色 87 字符、3 个角色 13 字符；剧本名不进码。范围只覆盖仅使用内置角色的剧本：含自定义角色（`301..1000`）导出直接提示「该剧本带有自定义角色，无法分享」，含传奇（team 4）/ 奇遇（team 5）或隐藏占位身份（143..146、123、124）同样拒绝，不静默丢弃；导入解析到 `> 300` 的 ID 也判非法，传奇 / 奇遇 ID 同样拒绝。校验项覆盖版本、字符集、长度、校验和、角色存在、数量 3..40、板 7 的 14/6/6/6 分类上限与至少 1 个恶魔；任何一步失败只报原因，`g_shareParsedN` 归零、不写半份数据。目标槽位已有角色时第一次点【导入到槽位】只提示，同一个码再点一次才覆盖；导入成功后剧本名默认「分享剧本 + 日期」并立刻写入 bank，私货商人规则清空。新增 `tools/tests/test_share_code.py`（28 条：合法码往返、错校验和、非法字符、超长、未知角色、自定义 / 传奇 / 奇遇 / 隐藏占位、重复、无恶魔、分类上限、二次确认与落盘顺序），同步 `docs/agents/game-flow.md`、`docs/agents/function-navigation.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。

### 界面与操作
- 【自定义剧本 · 夜序预览面板（长列表滚动条 / 尺寸修复 / 关闭并保存）】① 两栏从「22 行 + 6 行翻页」改成**一屏 14 行 + 右侧竖直滚动条**（`c_pvVisRows` / `c_pvTrackH`）：滑块高度 = 轨道高 × 一屏行数 / 总行数（下限 36，不需要滚动时占满轨道），按住滑块可拖动（`BOTC_CPvScrollPress()` → `BOTC_CPvScrollDrag()`，接在全局鼠标按下 / 移动回调 `BOTC_DlgDragDown_Func` / `BOTC_DlgDragMove_Func`，松手在 `BOTC_DlgDragUp_Func` 复位），点滑块上 / 下空白区各翻一屏（`BOTC_CPvPage()`）；本版本没有原生鼠标滚轮事件，不接滚轮。② 尺寸修复（宽高比审计）：旧面板 1900×1300 @ `c_anchorTopLeft(370,106)` 下边缘 1406、右边缘 2270，而游戏内部 UI 高度固定 1200、宽度只有 1600/1920/2133，底部那排按钮（含关闭）在任何分辨率下都在屏外；现在改成 **1560×1000 + `c_anchorCenter` 偏移 `(0,-20)`**，两栏各 730 宽（左栏 x=20、右栏 x=790），一屏 14 行、行高 50，底排按钮 y=856、说明行 y=906，所有控件都在 1000 高以内。③ 底部新增【关闭并保存】（`BOTC_CPvSaveClose()`）：`g_cPvDirty` 为假时等同【关闭】、不写盘；有改动才走 `BOTC_CustomSaveBank()`（写盘收口到 `BOTC_CustomInsSave()`，只写 `nv` / `nf{ID}` / `no{ID}`），再用新增的 `BOTC_CustomInsVerifySaved()` 回读校验，失败提示「保存失败」并留在面板，成功才关闭回自定义剧本页；没选槽位时提示且不写。读档收口到 `BOTC_CustomInsLoad()`（先清空再按同范围过滤）。其余行为不变：只有说书人能操作、内置行灰显固定、上移 / 下移 / 移出、放入首夜 / 其他夜晚、恢复默认、点击不穿透。`tools/tests/test_custom_night_order.py` 由 34 条扩到 57 条（`ScrollWindowTests` 滚动窗口计算、`SaveCloseTests` 有改动才写盘 / 失败不关 / 无槽位不写、`SaveLoadRoundTripTests` 保存后重读顺序一致 / 未勾选与非法键过滤 / 回读校验、`PreviewLayoutTests` 尺寸自检 `c_pvW ≤ 1560` / `c_pvH ≤ 1120` / 必须 `c_anchorCenter` / 控件不出界 / 滚动条接线 / 无滚轮绑定），`galaxy_lite` 补上 `bank` 局部声明；同步 `docs/agents/custom-night-order-plan.md`（第 5.2 / 5.3 节与分阶段表、待实机清单）、`docs/agents/ui-and-sessions.md` 第 2.4 节与 `docs/agents/regression.md`。本轮未 build、未实机，滑块拖动手感与观感需实机确认。
- 【自定义剧本 · 夜序预览面板】自定义剧本页顶部最右新增【夜序预览】按钮，打开独立二级弹窗：左右两栏 = 首个夜晚 / 其他夜晚，各 22 行、按 6 行翻页，只显示角色名 —— 内置行灰显并带「（固定）」、顺序不可调；自定义行按阵营色显示、选中行加「▶」，每栏底部是【上移】【下移】【移出】【▲上一页】【▼下一页】，整栏下方是【放入首个夜晚】【放入其他夜晚】【恢复默认】【关闭】。点自定义角色行 = 选中并把该角色放进这一栏最底部；未加入该栏的自定义角色排在该栏最末（「＋ …（未加入，点击放入）」），点一下即放入。上移 / 下移按「内置整组算一格」跨越，永远插不到同一位次的两个内置角色之间（例如两只同为第 46 位的恶魔之间）。【恢复默认】= 两侧已插入的自定义角色各自回到该侧最底部、仍保持插入（不是清空，清空后就不再自动唤醒）。只有说书人能打开和操作：弹窗只显示给说书人，打开期间 `BOTC_CustomClick()` 先交给 `BOTC_CPvClick()` 并吃掉所有点击，不穿透到底层编辑器；关面板 / 退剧本页一并收起。预览与游戏内夜序面板共用同一套合成序列（`BOTC_OrdSeqBuild()`），所以剧本页看到的顺序就是进游戏后夜间顺序表的顺序，且所有玩家打开夜序面板都能看到。同步删除自定义角色编辑器里的「夜间行动顺序」「能力类型」两个下拉及相关全局量、刷新与点击分支，保留「能力限一次」。新增 `tools/tests/test_custom_night_order.py` 中的预览 / 入口 / 点击隔离用例，同步 `docs/agents/ui-and-sessions.md` 第 2.4 节与 `docs/agents/regression.md`。本轮未 build，面板尺寸与颜色需实机确认。
- 【自定义剧本 · 文本分享码】自定义剧本页顶部新增【分享码】按钮，打开独立二级面板（底部按钮行已排满，不动原布局）：导出把当前槽位 1..12 的角色生成单行分享码显示在 EditBox 里供复制，导入把分享码粘贴到另一行 EditBox 后整份校验再写入当前槽位。码内容 = `B7` + 版本 `A` + 角色数量 + 角色 ID 列表 + 2 位校验和，字符集为 `23456789ABCDEFGHJKMNPQRSTUVWXYZ`（31 个，避开 0/O/1/I/L），每个角色 2 位（`31² = 961 ≥ 301`），40 个角色 87 字符、3 个角色 13 字符；剧本名不进码。范围只覆盖仅使用内置角色的剧本：含自定义角色（`301..1000`）导出直接提示「该剧本带有自定义角色，无法分享」，含传奇（team 4）/ 奇遇（team 5）或隐藏占位身份（143..146、123、124）同样拒绝，不静默丢弃；导入解析到 `> 300` 的 ID 也判非法，传奇 / 奇遇 ID 同样拒绝。校验项覆盖版本、字符集、长度、校验和、角色存在、数量 3..40、板 7 的 14/6/6/6 分类上限与至少 1 个恶魔；任何一步失败只报原因，`g_shareParsedN` 归零、不写半份数据。目标槽位已有角色时第一次点【导入到槽位】只提示，同一个码再点一次才覆盖；导入成功后剧本名默认「分享剧本 + 日期」并立刻写入 bank，私货商人规则清空。新增 `tools/tests/test_share_code.py`（28 条：合法码往返、错校验和、非法字符、超长、未知角色、自定义 / 传奇 / 奇遇 / 隐藏占位、重复、无恶魔、分类上限、二次确认与落盘顺序），同步 `docs/agents/game-flow.md`、`docs/agents/function-navigation.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。

### 界面与操作
- 【传奇 / 奇遇 · 界面合并入口】自定义角色编辑器与自定义剧本页原来各有两个「传奇角色」「奇遇角色」分类按钮，现在都合并成一个「传奇/奇遇」：自定义剧本页顶部从 6 个分类按钮变成 5 个，左侧候选列表把 team 4 与 team 5 的角色排在同一类（计数显示 x/8），右侧已选面板原来分「传奇」「奇遇」两行，现在统一排在「传奇/奇遇」一组 —— 前 4 个占第 1 行，第 5 个起自动换到第 2 行（槽位 34..41），点掉一个时的槽位反查与渲染用同一套顺序。自定义角色编辑器的阵营按钮同样是 5 个：点「传奇/奇遇」时已有角色保留原来的底层 team（4 仍是 4、5 仍是 5），从别的阵营切进来时落到 team 5，默认图标统一改成私货商人（130）—— 只影响新建 / 跨类型切换，已有自定义角色的灯神 176 / 私货商人 130 都留着。选了「传奇/奇遇」再打开图标选择页，里面仍然按「传奇角色」「奇遇角色」两个分类展示候选，两类图标都能选（选图标只改图标，不改阵营）。底层 `g_roleTeam` 的 4 / 5、`BOTC_CatCap()` 的每类 4 个、随机配板的传奇 / 奇遇各 4、分享码拒绝 team 4/5、相克与胜负判定全部不动。新增 `tools/tests/test_legend_miracle_merge.py`（24 条：UI 分类映射、合并显示上限 8 / 底层各 4、槽位 34..41 与换行、两页按钮与渲染循环、取消选中顺序、默认图标 130 与两类图标互通、底层 4/5 判定未被误改），同步 `docs/agents/game-flow.md` 与 `docs/agents/ui-and-sessions.md`。本轮未 build、未实机。

### 角色与机制
- 【无神论者（83）· 强制不中毒 / 不醉酒】无神论者一旦中毒 / 醉酒，他的能力失效，而场上本来就没有恶魔，`BOTC_CheckWin()` 的「无存活恶魔 → 善良胜」会立刻成立，说书人事后再用「打破规则」也救不回来；因此改为在所有入口直接取消，不再等结束再补救。判定集中在新增 `BOTC_AtheistImpairImmune()`：只认「已入座 + 真身是 83 + `BOTC_SeatDead()` 为假」（死亡后不再保护，沿用现有「在场」语义），并用 `g_athImmuneEval` 切断活尸分支绕回能力判定的递归。效果取消统一收在 `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsDrunk` / `BOTC_SeatIsPoisonedOther` / `BOTC_SeatIsPoisoned` 四个判定开头，所以 `BOTC_SeatImpaired()` 随之为假、`BOTC_AtheistOn()` 保持为真。毒醉 token 清单统一在 `BOTC_TokIsImpairTok()`：中毒 7 / 63 / 80 / 81 / 85 / 96 / 120 / 138 / 169 / 178 / 198，醉酒 24 / 53 / 54 / 55 / 59 / 60 / 61 / 62 / 82 / 90 / 126 / 129 / 136 / 142 / 144 / 164 / 196 / 217；50「全员醉酒（吟游诗人）」是吟游诗人自己那一格的状态记账、125 传教士 / 177 梼杌 / 224 属「失去能力」，都不在拦截范围。说书人手动放置由 `BOTC_TokToggleAt()` 在写入之前调 `BOTC_AtheistBlockTokAdd()` 拦下（只拦打上、撤掉照常，只认说书人真值行），提示与自动取消同口径。侍臣 / 旅店老板 / 吟游诗人 / 解谜大师 / 水手 / 心上人 / 诺-达鲺 / 店小二等自动来源直接写 `g_tokOn`，不清标记（那是各自角色的记账，清了会和黄昏 / 天亮流程打架），改由 0.5 秒 tick 的 `BOTC_AtheistImpairSync()` → `BOTC_AtheistImpairNeedNotice()` 按「同一夜同一座位只提示一次」告知说书人。中途变成无神论者（麻脸巫婆改造 / 说书人改身份 / 理发师交换，统一走 `BOTC_SetSeatRole()`）在 `BOTC_SeatStateSync()` 之后调 `BOTC_AtheistImpairPurge()` 清掉身上已有的毒醉标记。提示唯一出口 `BOTC_AtheistImpairNotice(seat, kind, t)`（kind 1 自动来源 / 2 手动放 token / 3 变身份清标记），私聊频道关闭的选板 / 取名页只弹说书人提示条，不走 `BOTC_PmStore()`，避免把「有无神论者」降级成公聊。百科里的三处提示文案（`g_tipLine[1496..1498]`、`[5652..5654]`、`[13507..13509]`）同步改口，不再写「成功中毒或醉酒将立即结束游戏」。无神论者其余能力逻辑未改。新增 `tools/tests/test_atheist_impair_guard.py`（34 条：token 清单、在场 / 死亡 / 离场 / 别的身份判定、28 个毒醉来源逐条被取消且对普通玩家照旧、`BOTC_SeatImpairedCore` 不失效、手动放置被拦 / 撤掉放行 / 别人放行 / 私人行放行、同一夜只提示一次与下一夜再提示、变成无神论者清标记、接线顺序与文案），同步 `docs/agents/game-flow.md`、`docs/agents/role-index.md`、`docs/agents/regression.md`、`roles/role_083_atheist.json` 与 `AGENTS.md` 统计行。**【补充口径 · 免疫只在没有存活恶魔时生效】** 该免疫追加一个前提：`BOTC_DemonAliveOn()` 为假（口径与 `BOTC_CheckWin()` 的「无存活恶魔 → 善良胜」一致 —— 只看 `BOTC_SettledDead()` 的确定死亡、真身阵营 3（含 181 / 自定义 301..500 / DLC 501..1000），小怪宝局按照看者 `g_lmSeat` 判）。场上只要存在存活恶魔（麻脸巫婆造出来的、召唤师召唤的、小怪宝照看者等），无神论者就不免疫、照常中毒 / 醉酒：读侧取消、手动放 token 拦截、自动取消提示三条路同步失效，行为与加这条守卫之前完全一致；恶魔一死 / 一离开，免疫立刻恢复。判定每次现算、不做缓存，恶魔中途死亡 / 出现会自动跟着变。测试补 10 条恶魔条件用例（无恶魔免疫 / 有恶魔不免疫且症状正常生效 / 恶魔死亡后恢复 / 恶魔出现后解除 / 小怪宝照看者计入 / 手动拦截与自动提示同步失效），该文件累计 44 条。本轮未 build、未实机。
- 【无神论者（83）· 胜负判定重写】说书人不再算「邪恶阵营的队友」，也不并入善良方：他只是一个规则例外位，不参与阵营结算、不进入获胜名单。无神论者对局的判定只剩一条线 —— **处决说书人那一刻，真无神论者在不在场**。新增 `BOTC_AtheistTrueSeat()`：只认 `BOTC_AbilityWorks(q, 83)`（**已死亡仍算在场**，与角色卡「即使你已死亡」一致），真身 83、哲学家（70）借的、食人族（97）吃的、【赋予能力】以及麻脸巫婆中途创造的都算在场；中毒 / 醉酒 / token 224「失去能力」/ 酒鬼（14）与提线木偶（93）的伪装 / 只是剧本挂名都不算。`BOTC_TellerExecWinSide()` 据此给出 0（善良胜）或 1（邪恶胜），`BOTC_ExecToggleAt(1, -1)` 在处决说书人时改走这条判定，且只结算胜负 —— 不复活、不移动、不改任何玩家（含中途创造的邪恶）的存活与阵营。原来「无神论者 + 只剩两人存活 → 说书人胜（side 2）」整条作废，改由 `BOTC_AtheistGameOn()` / `BOTC_LastTwoWinSide()` 判定：场上有邪恶（恶魔 / 爪牙 / 被转成邪恶的玩家）照常判邪恶胜（路径 a）；纯无神论者局（`BOTC_EvilTotalAll() == 0`）这条不结束游戏，只私聊说书人一条提示，继续到有人处决说书人（路径 b / c）。说书人可被提名的条件保持不变（剧本含 83 或自定义剧本）；政客（97）沿用现有 `BOTC_PoliticianAsk()`，落败一方能力有效的政客仍可转阵营并获胜；整队结算不变（`BOTC_StatsRecord()` 按 `al == winSide` 发 100 积分、`BOTC_CongratsText()` 按 `BOTC_WinAlignOf()` 列名，都不按死亡过滤）。⚠ 口径已按用户二次确认对齐角色卡「即使你已死亡」：死亡不 disqualify，角色卡与 `g_tipAbility[83]` 文案保持不变。新增 `BOTC_WinSideForDisplay()`（用户同日补充）：判负出口统一检查「场上邪恶阵营玩家数 = 0」，是则改走 side 2「说书人胜利」的展示与统计（说书人单独获胜、所有玩家按落败发 50 积分、不弹政客），覆盖「处决说书人但真无神论者不在场且整局无邪恶」以及其它善良落败却无邪恶玩家的路径；结算面板标题由「特殊胜利」改为「说书人胜利」，公屏同步播报。新增 `tools/tests/test_atheist_win.py`（43 条：三条路径、中途创造、中毒 / 醉酒、失去能力、死亡仍算在场、伪装、政客转换、只剩两人、说书人胜利、提名条件、整队结算与接线不变式），同步 `roles/role_083_atheist.json`、`docs/agents/game-flow.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。

### Bug 修复
- 【提线木偶 · 剧本含酒鬼 / 疯子时假身份池排除隐士】`BOTC_MarionetteFakeRole()` 兜底放宽到外来者时仍可选中 174，而这时隐士自身已带认知偏差（上一批改动），再被另一层认知覆盖借走就叠了两层。现在与悟道者同口径：`r == 174 && !BOTC_WudaoCogHermitOk()` 直接跳过（剧本含 14 或 38 才生效），其余外来者与「剧本不含酒鬼 / 疯子时 174 仍可当假身份」都不变；候选只剩隐士时返回 -1、照旧私聊请说书人手选。`BOTC_BiasRolePick()` 第一层镇民池本来就不含外来者，无需改动。补充 `tools/tests/test_hermit_cog_auto.py` 的 `MarionetteFakePoolHermitTests`（5 条：含酒鬼 / 含疯子都退到别的外来者、只剩隐士返回 -1、不含酒鬼 / 疯子仍可出 174、守卫与悟道者共用且镇民池分层不含 174），同步 `roles/role_093_marionette.json`、`roles/role_174_hermit.json` 与 `docs/agents/regression.md`；`AGENTS.md` 统计行为 126,989 行 / 7,970,345 字节。本轮未 build、未实机。
- 【理发师 · 假身份是隐士时认知整包跟着搬】`BOTC_PutCogCover()` 的认知卡守卫只放行 `0..172`，而提线木偶（118）与悟道者（140）的假身份可以是 174：理发师交换到这类座位时认知整包被整段丢掉，被换者魔典只显示本体、玩家也看不到「以为自己是隐士」，真隐士无认知的那一份连 179 都不会补。现在卡值 174 单独放行（173 / 175 以上仍拒绝），换过去后 `g_mark`、玩家副本与认知 token 一起落地：174 + 118 的座位真身仍按上一条读回 93，174 + 140 读回 118，174 + 179 会写 `g_hermitSeat` / `g_hermitBelieveRole` 并补上「是隐士」。补充 `tools/tests/test_hermit_cog_auto.py` 的 `BarberCogCoverHermitTests`（6 条：118 / 140 / 179 三种认知搬 174、搬完真身读回 93、173 / 175 / 179 / 1000 越界仍拒绝、`BOTC_BarberSwap()` 两处调用点），同步 `roles/role_093_marionette.json`、`roles/role_174_hermit.json` 与 `docs/agents/regression.md`；`AGENTS.md` 统计行为 126,983 行 / 7,969,912 字节。本轮未 build、未实机。
- 【提线木偶 · 假身份是隐士时真身读回 93】提线木偶的假身份池允许 0..174，其中 174 隐士会让 `BOTC_SeatTrueRole()` 先命中「`g_mark` 直接写 174 = 未打认知偏差的隐士」兜底，真身被读成善良外来者 174，而不是爪牙提线木偶 93：胜负、阵营、食人族与入殓师等所有按真身结算的地方都会跟着错。现在把「是提线木偶」118 分支移到该兜底之前（179 真隐士仍最优先），并给 `BOTC_MarionetteRoleSync()` 的幂等守卫补上 174（旧守卫 `r <= 172` 会把「以为自己是隐士」当成还没定，重复配板 / 确认下发时重掷成别的善良身份）。玩家视角不受影响，仍显示认知的 174。补充 `tools/tests/test_hermit_cog_auto.py` 的 `MarionetteBelievingHermitTests`（5 条：118 + 174 读回 93、普通 174 仍读 174、悟道者 140 不落 174、179 优先级不变、假隐士不重掷），同步 `roles/role_093_marionette.json`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行（126,980 行 / 7,969,523 字节）。本轮未 build、未实机。
- 【隐士（174）· 剧本有酒鬼 / 疯子时自动带认知偏差并放「是隐士」179】随机配板（`BOTC_RsApply()`）出现隐士时既没有认知偏差、也不放 token 179：该路径的认知偏差补标记循环只处理酒鬼（14）与悟道者（118），隐士被漏掉，而随机发牌（`BOTC_Deal()`）里那段独立实现只覆盖发牌。现在把口径统一成只看剧本 —— `BOTC_BoardHasRole(14)`（酒鬼）或 `BOTC_BoardHasRole(38)`（疯子）为真时，隐士座位自动带认知偏差（有酒鬼 → 以为自己是剧本内某名镇民；只有疯子 → 剧本内某只恶魔），`g_mark` 写「以为的角色」、另打「是隐士」179、同步 `g_hermitSeat` / `g_hermitBelieveRole[座位]`，真身由 `BOTC_SeatTrueRole()` 读回 174、玩家视角由 `BOTC_PlayerRoleView()` 显示认知身份；只打 179，不叠「是酒鬼」8 /「是疯子」49。判定收进唯一入口 `BOTC_HermitCogSync(seat)`，`BOTC_Deal()` 与 `BOTC_RsApply()` 都只调用它（固定板、自定义剧本、随机配板三条路径同一口径）；`BOTC_RsApply()` 的调用排在悟道者认知外来者抽取之后、`BOTC_GrimResetPerPlayer()` / `BOTC_GrimRender()` 之前，【确认下发】时标记已就位。认知卡只在当前剧本 `g_boardRole` 里取（避开 14 / 38 / 83 / 118 / 174、143..146 与已发给其他座位的身份），取不到时仍放 179 并保留 174 显示；已有 179 的座位直接返回，重复配板 / 重复发牌不重掷、不重复打标；换身份由 `BOTC_SetSeatRole()` 清 179 与两条隐士记录，第二局 `BOTC_ResetGameVars()` 清空全部 token 行。说书人手动打 / 撤 179 的局前白名单、手动改认知偏差面板与外来者配比都不受影响。同批规则：剧本含酒鬼 / 疯子时，悟道者（118）的认知外来者候选排除隐士 174（`BOTC_WudaoCogHermitOk()`），随机发牌与配板两条自动路径一致，其余外来者候选与说书人手选不变；剧本不含时 174 仍可当假身份，此时 `BOTC_SeatTrueRole()` 按「是悟道者」140 读回 118，不再按 `g_mark = 174` 误读。新增 `tools/tests/test_hermit_cog_auto.py`（22 条：酒鬼 / 疯子两种认知、剧本不含不打、认知卡取不到仍放 179、其他假身份与悟道者 / 提线木偶假隐士不打、幂等、两条路径接线与顺序、换身份 / 第二局清理、悟道者候选含不含 174 与真身读取），同步 `roles/role_174_hermit.json`、`roles/role_118_enlightened_one.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `AGENTS.md` 统计行（126,973 行 / 7,968,703 字节）。本轮未 build、未实机。
- 【变脸师 · 删除【永久失去】按钮】说书人的「是否给予今晚的能力」弹窗（`BOTC_FacePickOpen()`，`g_pickMode[p] == 48`）原来底部有两枚按钮：底部【取消（今晚不给）】+ 右下角【永久失去】。按用户要求整体删除【永久失去】：`BOTC_FacePickOpen()` 不再改写 `g_pickClose` 的文案与显隐，`BOTC_PickFilter()` 里模式 48 与失忆者（46）/ 食人族（47）/ 小精灵（49）一样把右下角按钮藏掉（不再单独显示「永久失去」），两个 `BOTC_ClickDo` 点击分发中 `g_pickMode[p] == 48` 的 `BOTC_FaceLoseNow()` 分支一并删除；该函数本身、它的前置声明，以及只服务于它的 `g_faceFail` 记录（声明、新局清零、换身份清零、换座对调、`BOTC_FaceStateClear()` 清零、夜序 `g_faceFail[i]` 跳过条件）全部清干净，不留不可达代码。删减后底部只剩【取消（今晚不给）】，`BOTC_PickFilter()` 在模式 48 把这一枚从右侧 x = 690 挪到 1170 宽弹窗正中 x = 460，其它模式恢复原位，不再留空位；点击后仍是「今晚不给、下个夜晚照常询问」，`g_faceDone` 继续防同夜重复弹窗。新增 `tools/tests/test_facechanger_panel.py`（6 条：永久失去文案 / 函数 / 全局状态均已消失、面板只保留当夜取消且不改 `g_pickClose`、共用网格在模式 48 隐藏右下角按钮、模式 48 居中且其它模式回原位、点击分发无模式 48 分支、夜序仍只按 `g_faceDone` 去重），同步 `roles/role_117_face_changer.json`（去掉 `BOTC_FaceLoseNow` 与相关说明）、`docs/agents/ui-and-sessions.md` 与 `AGENTS.md` 统计行（合并后 126,082 行 / 7,935,279 字节）。本轮未 build、未实机，按钮居中等视觉结果需实机确认。
- 【加载屏提示 · 压掉内置提示池】`assets/game/Base.SC2Data/GameData/GameUIData.xml` 原来只写了 3 条不带 `index` 的 `LoadingScreenHelp`，误以为会整组替换 `CGameUI id="Dflt"` 的数组；实际地图级 GameData 对数组是**按 `index` 合并**，Liberty 的 60 条内置提示（`Help00..Help59`）和 Swarm 追加的 `Help60..Help62` 仍留在池里，所以本图 3 条提示生效的同时内置提示继续轮播。现在显式把 `Help11/12/13` 放到 `index="0..2"`，并对 `index="3..64"` 逐条 `removed="1"`，加载屏只在这 3 条里随机抽；三条文案仍由 `assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt` 覆盖。与 `fa384a1` 的基础图瘦身无关：该提交只删 `BOTC_CustomLogic.galaxy`，未触碰 `GameUIData.xml`。新增 `tools/tests/test_loading_screen_tips.py`（3 条：保留槽位、3..64 全部移除、三条文案已本地化），同步 `docs/agents/workflow.md` 的数组覆盖说明。未改 `scripts/BOTC.galaxy`；本轮未 build、未实机。

## 2026-12-19

### 角色与机制
- 【是隐士（174）· 179 局前可放置】`BOTC_TokToggleAt()` 的局前白名单原来只放行 8 / 49 / 118 / 140 / 220 / 14 / 15，说书人在随机配板页面与正式开局前的配板阶段打不上「是隐士」，隐士（174）的认知偏差只能靠随机发牌自动打标。现在白名单额外放行 179：`!g_started`、说书人本人在座位 2..13、该格还没有这枚 token 时可打上，撤销本来就不受限制；其余常驻标记与 134「是恶魔（小怪宝）」的局前拒绝一字未动，提示文案改为「只能标记认知偏差、天使的「庇护」、阵营（善良 / 邪恶）和「是隐士」」。打上后新增说书人提示：私聊频道可用（`BOTC_PmOff()` 为假）走 `BOTC_PmStore`，选板页 / 取名页（`BOTC_PmOff()` 为真）改走 `UIDisplayMessage` 的本地提示条，绝不落到 `BOTC_PubAnnounce` 的公聊泄漏，也不给任何玩家发消息。该 token 只让 `BOTC_SeatTrueRole()` 把真身读回 174（善良外来者），不改 `g_mark` / `g_boardRole` / `g_hermitMinus` / `g_hermitBelieveRole`，不会替说书人设认知偏差；正式开始仍受 `BOTC_StartCompCheck()` ①外来者配比约束（隐士的 [-0~1] 只在随机配板时掷一次，手动打 token 不参与）。新增 `tools/tests/test_hermit_token_pregame.py`（19 条：局前随机配板页 / 配板阶段可打上与撤销、其他 token 仍被拦、134 拒绝未改、开局后不变、提示只走说书人通道、只读 179 不动设置状态），同步 `roles/role_174_hermit.json`（token 放置说明 + `pregame_manual_toggle` / `pregame_manual_toggle_limits` 两项效果与 5 条验收）、`docs/agents/regression.md` 与 `AGENTS.md` 统计行（125,148 行 / 7,891,320 字节）。本轮未 build、未实机。
- 【小怪宝 × 提线木偶 · 只搬标记与告知】修正 `BOTC_MarionetteSeatAlign()` 的小怪宝锚点笔误：兜底由 `BOTC_SeatOfRole(111)`（堤丰之首）改为 `BOTC_SeatOfRole(112)`（带宝者身上的 134 覆盖），普通局仍优先 `BOTC_FindDemon()`。同日改为**只搬 token、不动座位**：删掉 `BOTC_MarionetteSwap()` / `BOTC_MarionetteCanSwap()`，改由 `BOTC_MarionetteTakerOk()` 在锚点环上先 `+1` 再 `-1` 找一名善良（镇民 / 外来者）活人接手（跳过已死与已带认知 token 8 / 49 / 70 / 97 的座位，找不到只私聊说书人「请手动调整」），`BOTC_MarionetteMove()` 把「是提线木偶」118 从原座位挪给接手者：接手者真身变 93、认知仍是自己原来的善良角色，原座位撤掉 118 后恢复成当初抽到的「不在场」善良角色，红鲱鱼重算、本人魔典同时刷新。整局只处理一次（`g_marionetteAligned`，`BOTC_ResetGameVars()` 清零）：普通局在发牌结束、小怪宝局在首夜带宝者确认后（`BOTC_LmCarryApply()` 与手动打 134 → `BOTC_LmMarionetteOnce()`），之后换带宝者 / 角色变化都不再搬，锚点未出现时不计入。搬完才 `BOTC_SendMarionetteToDemons()` 补发「谁是提线木偶」，带宝者看到的是新座位，`g_marionetteSent` 继续防重复。`BOTC_StartCompCheck()` 第 ⑦ 条在小怪宝局取不到锚点时给说书人「带宝者确定后自动处理」提示，普通局仍按真恶魔硬校验、不通过照样拦下正式开始。`tools/tests/test_lm_marionette_jinx.py` 扩到 32 条（搬到邻座善良角色且只搬一次 / 原座位真身回退 / 接手者真身 93 且认知不变 / 已相邻不动作 / 两侧都不可接手只私聊 / 第二位带宝者不再搬 / 锚点与重置接线），同步 `roles/role_093_marionette.json`、`roles/role_112_lil_monsta.json` 的 jinxes / 效果 / 验收项与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【测试 · 图标用例收窄与 LFS 守卫】`tools/tests/test_tools.py` 的 `test_recent_role_dds_use_uncompressed_rgba_format` 把 148–163 的 token 图期望收窄到实际存在的 12 张：`botc_tk149/150/156/158` 是 2026-12-19「P0 · 孤儿素材清理」按设计删除的孤儿图（脚本 `g_tokIcon` / `g_roleDeathTok` 从未引用，156 / 157 槽位复用 `botc_tk129.dds`、158 / 159 复用 `botc_tk133.dds`），不再断言、也不重新生成；新增 `tools/tests/asset_guard.py` 作为读素材的统一入口：内容仍是以 `version https://git-lfs` 开头的指针时 skip 当前用例并提示「先 `git lfs install` 安装过滤器并 `git lfs pull`」，`test_tools.py`、`test_hermit_completion.py`、`test_princess_179.py`、`test_board_numbering.py` 的 DDS 读取统一走这一层，删掉各模块自带的指针判断，真实断言一条未改。素材全量 checkout 后全量单测 814 条全过（此前 3 条图标失败 + 1 条 `botc_tk149.dds` 缺失 error）。本轮未 build、未实机。
- 【小怪宝（112）· 照看者告知与开局前拦截】`BOTC_TokToggleAt()` 入口新增 134「是恶魔（小怪宝）」前置拦截：`g_started` 为假时直接拒绝打上，局中切回选板 / 取名页（`BOTC_PmOff()`）同样拒绝，不写 token、不改 `g_lmSeat`；这两类页面私聊会降级成公聊，所以提示只给说书人本人的提示条（「正式开局前不能放小怪宝标记」/「选板 / 取名阶段不能放小怪宝标记」），不再走「只记账、不私聊」的降级处理。进入正式对局后手动打 134 正常生效并私聊本人。新增 `BOTC_LmCarryNotice()` 统一「【小怪宝】今晚由你来照看小怪宝。」文案与开局前保护，接入入殓师接手（`BOTC_MorticianExecTransform()`）、舞蛇人交换挪 134（`BOTC_SkillConfirmCore()`）、召唤师召唤（`BOTC_SummonerLmCheck()`）三条路径，新照看者各收到一条私聊。同步 `roles/role_112_lil_monsta.json` 与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【小怪宝照看者告知】新增 `tools/tests/test_lm_carry_notice.py`（10 条）：开局前打 134 被拒且没有 token 变化、没有玩家侧消息；局中切回选板页同样被拒并只提示说书人；进局后正常打上并私聊本人；`BOTC_LmCarryNotice()` 的开关判定与文案一致性；入殓师、舞蛇人、召唤师三条接手路径各调用一次。本轮未 build、未实机。
- 【文档 · 大厅侧配置清单】新增 [docs/agents/lobby-config.md](docs/agents/lobby-config.md)：按 `Map → 游戏变体` / `Map → 玩家属性` 两条编辑器路径，列出 `Access`（Unlocked / Locked / Hidden）三值含义，并把玩家侧（每个玩家行的 `Handicap` / `Color` / `Race` 设 `Hidden`，或把 `Color`、`Race` 定死）与游戏属性（`Game Duration` / `Locked Alliances` / `Game Privacy` 设 `Hidden`，游戏速度与延迟同页）逐项写成可勾选清单；模式与队伍没有 `Access`，只保留「真人说书」变体和「说书人 / 玩家」一套布局，并锁定结盟。文中写明队伍 1 的语义不能改（`BOTC_TeamTellerSeat()` 取队伍 1 在座真人中玩家号最小者作说书人，只在 `BOTC_InitMode` 调用一次），这些项不由 `tools/build_map.py` 接管，编辑器改完须另存新基础图再 `inspect` / `build`；`docs/agents/workflow.md` 第 3.3 节增加一条指向本文档。

### 测试与文档
- 【文档 · 三份历史方案稿并入与状态订正】把三份只读调查稿原样并入 `docs/agents/`，正文不改，只在顶部各加一段状态说明：[bank-integrity-plan.md](docs/agents/bank-integrity-plan.md)（Bank 篡改防护分期；P0 本地完整性已落地——`acct` 段、`BOTC_AcctSeal()` / `BOTC_AcctCheck()` / `BOTC_AcctAuditPush()`、`BOTC_TrustStat*` 与 `tools/bank_audit.py`，P1 服务端账本与购买回执、P2 服务端聚合仍未做）、[shop-intro-broadcast-plan.md](docs/agents/shop-intro-broadcast-plan.md)（积分商城【入场播报】已实现——`BOTC_ShopBuyIntro()` / `BOTC_ShopHasIntro()` / `BOTC_ShopIntroText()` / `BOTC_ShopIntroCheck()` / `BOTC_ShopIntroAnnounce()` / `BOTC_ShopIntroTick()`，5000 积分买断、说书人同价同权，与方案不一致处按代码订正）、[image-asset-audit.md](docs/agents/image-asset-audit.md)（2026-12-18 图片审计快照；179–181 角色图与 `botc_tk174.dds` 此后已补齐、`botc_night179..181.dds` 仍缺、130 规格已重做、孤儿素材已清理）。`docs/agents/workflow.md` 第 7 节补三条链接。只改文档，未动脚本，未 build、未实机。
- 【基础图改名 · `base/BOTC.map` → `base/BOTC.SC2Map`】把基础地图文件名统一为 SC2 标准扩展名并同步全部引用：`tools/botc_config.py` 的默认 `BOTC_MAP`、`.gitignore` 的 LFS 白名单例外、`tools/tests/test_map_cleanup.py` 的非匹配文件清单，以及 `README.md` / `AGENTS.md` / `base/README.md` / `tools/README.md` / `docs/agents/workflow.md` / `docs/agents/architecture.md` / `docs/agents/image-asset-audit.md` / `docs/agents/icon-usage-and-fallback.md` / `.agents/skills/botc-build-release/SKILL.md` / `roles/role_130_bootlegger.json` / `ui-interaction-conventions.md` / `docs/日志卡死修复核查_2026-11-17.md` 中的路径说明。用 `git mv` 保留历史；`botc.cmd doctor` 与 `build` 验证整条链路正常。
- 【基础图瘦身 · 纯底图】新增运维脚本 [tools/slim_base_map.py](tools/slim_base_map.py)：只删除包内旧的 `BOTC_CustomLogic.galaxy` 成员，不动 `MapScript.galaxy` / `Triggers` / 地形 / UI / 依赖。`stormlib_mpq.py` 新增通用 `remove_file`（封装 `SFileRemoveFile` + flush + compact）。脚本先预检 `MapScript.galaxy` 的两个构建标记与必需成员、自动备份为 `base/BOTC.SC2Map.bak`、删完回读校验。执行后基础图由 616 → 615 成员，旧 2.4MB 逻辑被清出基线；用纯底图 `build` 一次成功，构建器重新写入 7,763,139 字节的 `BOTC_CustomLogic.galaxy`，产物 inspect 与 galaxy-checker 通过。此后基础图只提供地形 / UI / MapInfo / 依赖与构建夹具，逻辑唯一来源是 `scripts/BOTC.galaxy`。
- 【隐藏原生对战 UI · 底部 APM】APM 数字挂在底部原生操作界面（ConsolePanel / StatusUI 等同步帧区域），此前 layout 覆写（Visible/Alpha/挪屏）和 `PlayerSetState` 都压不住大厅运行时重生成。改用引擎原生同步帧 API：新增 `BOTC_LeaderPanelSuppress()`，在 `BOTC_Init()` 一次性遍历 `c_syncFrameTypeFirst(0) .. c_syncFrameTypeLast(39)` 全量 `UISetFrameVisible(PlayerGroupAll(), f, false)`，并对每个真人玩家 `PlayerSetState(c_playerStateDisplayInLeaderPanel, false)`。已实测一次设置即持久生效，不再每 0.5 秒重扫，无持续开销。同步删除已冗余的 layout 覆写：`Observer_LeaderPanels.SC2Layout`（667 行，36 处模板引用全为文件内部自引用，无外部依赖）整份删除；`BotcChatHide.SC2Layout` 从 144 行精简到 90 行，删掉所有对应同步帧类型的逐帧兜底（MenuBar=0 / AllianceButton=24 / TeamResourceButton=25 / PingPanel=38 / ConsolePanel=31 / IdleWorkerButton=32 / PylonButton=33 / ArmyButton=36 / ResourcePanel=6）。保留不对应同步帧类型的覆写（聊天区 / 日志面板 / 盟友资源对话框本体 / 小地图 Ping / 控制台 Stub 尺寸与 3D Model），这些只能靠 layout 覆写。`ui-interaction-conventions.md` 同步从「两份 Layout」改为「一份」。已实测大厅公开图底部 APM 数字消失、其他原生 UI 保持隐藏。
- 【LFS 规则与文档 · 底图体积口径】`.gitattributes` 删除已无文件命中的 `*.map filter=lfs diff=lfs merge=lfs -text`：全仓已无 `*.map` 被跟踪，构建 / 测试 / 清理 / 同步脚本只产出并匹配 `*.SC2Map`（`build_map.py` 输出 `{name}.SC2Map`、`game_test.py` / `quick_sync.ps1` 同步副本、`map_cleanup.py` 清理正则），后续也不会再产生 `.map`。`docs/agents/image-asset-audit.md` 的底图体积由改名瘦身前的 67,980,246 B 改为当前 67,227,178 B（`base/BOTC.SC2Map` 的 LFS pointer `size`），§0 结论表、§2.1 总量表与 §7 限制三处口径一并写清「底图瘦身后当前体积」。只改规则与文档，未动脚本、未 build、未实机。

## 2026-12-18

### 角色与机制
- 【暴乱（181）· 夜序面板按当晚动作显示】`181` 仍不写进 `g_noAllFirst` / `g_noAllOther`，夜序视图改由新增 `BOTC_RiotPanelRowAt(col, pos)` 判定是否补行：只有右栏「第二夜起」、`g_nightNum >= 2`，且当晚确实有动作时才显示——四人相克成立时在位次 14（`BOTC_NoOtherOf(181)`）补一行，狸猫「选太子」成立时在位次 `BOTC_NoOtherOf(170)`（与狸猫同位次、排在其后）补一行。首夜列、当晚没有暴乱夜间动作的夜晚都不显示；判定与 `BOTC_AutoWakeNext()` 的插入条件共用同一组布尔函数，面板与实际结算不会脱节。同步 `roles/role_181_riot.json`、`docs/agents/game-flow.md`、`docs/agents/role-index.md` 与 `tools/tests/test_riot_181.py` 新增 7 条面板用例；该文件当天累计 65 条。
- 【暴乱（181）· 中毒 / 醉酒顺延】`BOTC_RiotDayBegin()` 现在从第三天起每个白天都判一次：`g_dayNum >= 3` 且 `BOTC_RiotInPlay()` 之后先调新增 `BOTC_RiotWorksSeat()`（只认活着且 `BOTC_AbilityWorks(q, 181)` 的真身 181 /【赋予能力】181），有效才置 `g_riotDay` 并变身。能力无效（中毒 / 醉酒 / 通用 224）时本日不变身、不开链，提名 / 投票 / 处决按普通白天进行（顺延当天仍可被提名、被处决），说书人只收到一次「第 N 天顺延」私聊（新增 `g_riotDeferDay` 防同日重复，`BOTC_RiotReset()` 清零）；之后每个白天的提名环节重新判定，第一个能力有效的白天整条暴乱日才生效。顺延日 `BOTC_RiotDuskCheck()` 因 `g_riotDay` 为假不结算，暴乱在顺延期间死亡则 `BOTC_RiotInPlay()` 变假、不再触发。相关提醒文案改成按 `g_dayNum` 播报实际天数。同步 `tools/tests/test_riot_181.py` 新增 3 条顺延用例与 3 条 `BOTC_RiotWorksSeat` 用例。
- 【亡魂（180）· 夜序位次重排】`g_noAllFirst[180]` 由 1 改为 3（卡扎力 2 之后、科学怪人 4 之前），`g_noAllOther[180]` 保持 1（黄昏之后第一个；本表其他夜晚列的黄昏不登记角色，1 位空给亡魂）。排序分仍是 `位次 × 10 − 1`，所以在本位次的一切唤醒之前执行；实测首夜「堤丰之首 → 卡扎力 → 亡魂判定 → 科学怪人 → 投毒者」、其他夜晚「亡魂判定 → 失忆者 → 哲学家」。此前 180 与堤丰之首 111 同占首夜第 1 位导致的 `role audit` 报错（位次 1 被多个角色占用）随之清零。
- 【公主（179）· 首个白天免死】接入 `BOTC_PrincessExecCheck()`：只在公主本人（`g_nomFromOf[]`）于自己的首个白天（新增 `g_seatFirstDay[14]`）提名、且被提名者当天被处决（`g_nomTargeted[]`）时触发；公主死亡、重复点击处决（`g_execUsedToday`）、第二天、已触发过都不算，A 被免死挡下或已是尸体仍算「被处决」。公主中毒 / 醉酒时不放置 token、不记账，当晚恶魔照常造成死亡。
- 【公主（179）· 当夜恶魔不造成死亡】`BOTC_DemonStrike()` 最前面（麻脸巫婆候选收集之前）与 `BOTC_DeathBlocker()` 的 `byDemon == 1` 分支（`ignoreProtect` 之前）统一拦截；恶魔照常选人、确认，但目标不落死亡标记，`g_demonTar` 仍记下真恶魔今晚的第一个目标供疯子 × 数学家相克读取。token 228「没有死亡（公主）」由 `BOTC_PrincessMarkDemons()` 放在每个恶魔角色标记旁，公主本人收到一条信息私聊，说书人收到回执；不公屏播报。
- 【token 228 · 没有死亡】使用新编号 228（核对 225–255 空闲，未复用通用 224「失去能力」）：名称「没有死亡（公主）」、短名「没有死亡」、图标 `botc_tk228.dds`、`g_tokRole[228] = 179`；token 面板在公主在场 / 在板时可见。图标用用户上传的 `300px-Princess.png` 生成，48×48、未压缩 BGRA、128 字节标准头。
- 【清理与边界】`BOTC_PrincessDawnClear()` 挂在天亮死亡播报队列末尾，播完最后一条后移除 228 并清当晚免死（没有死讯时直接清）；`BOTC_SourceGoneCleanup()` 放行 179，公主死亡 / 离场走 `BOTC_PrincessGone()`，多名公主时只撤她那一份；`BOTC_RestoreOneShot()` 按地图口径恢复一次性能力并重算首个白天；`BOTC_SwapPerSeatRuntime()` 对调首日 / 触发记账 / 作用夜；`BOTC_ResetGameVars()` / `BOTC_GameStartGo()` 新局清零。
- 【索引守卫】`BOTC_AbilitySeat()` 的旧守卫 `role > 174` 放宽，否则 179 的 `BOTC_AbilityInPlay()` / 借用能力查询读不到；合并 179 后这一处统一取 `role < 0 || role > 181`（见本文「判胜守卫」一条），不再写 `BOTC_RoleIdValid()`；`BOTC_SourceGoneCleanup()` 允许 179，并在通用 token 回收里跳过 228（共享标记由 `BOTC_PrincessGone()` 统一收）。
- 【测试与文档】新增 `tools/tests/test_princess_179.py`（20 条）：首个白天触发、非公主提名、未被提名、第二天、已触发、公主死亡、重复处决、中毒 / 醉酒不放置、token 只放恶魔座位、黎明清除、单 / 多公主离场、执行 / 拦截 / 兜底接线、228 与 224 隔离、复活恢复；`galaxy_lite.py` 补一元 `+` 解析。同步 `roles/role_179_princess.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`、`docs/agents/role-wake-plan-179-181.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【公主（179）· 规则复核修正】按钟楼百科原文重做触发判定：`BOTC_NomPick()` 提名时由 `BOTC_PrincessNomHook()` 记下公主首个白天提名的人（新增 `g_princessNom[14]`，换座对调，新局 / 换身份 / 复活清零），`BOTC_PrincessExecCheck()` 只按这条记录判「提名者是公主」，不再依赖 `g_nomFromOf[]` / `g_nomTargeted[]`；处决原因不限（洗脑师 / 贞洁者 / 说书人手动处决都走 `BOTC_ExecToggleAt()`），被处决者被免死挡下、已是尸体也都算。
- 【公主（179）· 中毒醉酒改按当夜结算】删除处决瞬间的 `BOTC_AbilityWorks()` 判定：白天只记账并放置 228，是否生效由新增 `BOTC_PrincessNoKillNow()` 在当晚逐座位取公主当时的状态（白天醉酒、夜里清醒 → 生效；白天清醒、夜里醉酒 → 不生效并撤 228，只提醒说书人）。`BOTC_DeathBlocker()` 与 `BOTC_DemonStrike()` 统一改用它。
- 【公主（179）· 不向玩家提示】删除触发时发给公主的「你的能力已生效」私聊，`BOTC_PrincessAnnounce()` 更名 `BOTC_PrincessNote()`，只保留说书人侧私聊与时段记录；无论当晚有没有拦下击杀都不通知她。
- 【公主（179）× 食人族 / 哈迪寂亚】新增 `BOTC_PrincessCannTrig()`：食人族提名并处决公主、并因此吃到 179 时直接把当晚记成「没有死亡」（`BOTC_AttachGrant()` 挂钩；食人族处决善良死者自动获得能力的放行范围补上 179）。哈迪寂亚的击杀本就走 `byDemon = 1` 的恶魔死亡通道，同样被拦；刺客等非恶魔夜间击杀不受影响。
- 【公主（179）· 中途获得】`BOTC_AttachGrant()` / `BOTC_GrantApply()` 拿到 179 时清旧记账并按当天或下一个白天重算 `g_seatFirstDay[]`，被中途创造或【赋予能力】发到的公主能在自己的第一个白天正常触发。
- 【亡魂（180）· 实时唤醒推送】所有玩家（善良 + 邪恶）在夜间被唤醒时，`BOTC_WakeApply()` 的四个唤醒分支调用 `BOTC_WraithNoteWake()`，把「谁被唤醒」立即私聊推给能力生效的亡魂；`BOTC_SkillConfirmCore()` 每次确认都把本次目标推给亡魂（读当前 `g_skillT1/T2/T3`，多阶段 / 多次确认按顺序各推一条，只有与上一条完全相同的目标才去重），`BOTC_PmInfo()` 的【信息】/【结果】推送说书人答案原文。每次唤醒 / 目标 / 答案即时推送，不做夜间结束合并。
- 【亡魂（180）· 取消技能通知】玩家在技能面板点【取消】时，统一入口 `BOTC_SkillCancel()` 由 `BOTC_WraithNoteCancel()` 单独推一条「座位号 + 玩家名 取消了技能」，不混进目标 / 答案；单阶段和多阶段共用这个入口，同一次唤醒只报一次，面板已关闭 / 玩家不在 / 说书人自己的面板取消静默跳过。
- 【亡魂（180）· 身份只用座位号 + 玩家名】推送的「谁」改为 `BOTC_NameStr()`（「玩家N」占位符，渲染时按 `g_who` 换成当前玩家名，换座后仍正确），不再读 `g_mark`、不再生成任何魔典 / 真实角色名，也不发送角色卡。
- 【亡魂（180）· 同步入聊 / 整间退聊】只有真实阵营邪恶（`BOTC_SeatAlign(q) == 1`）的玩家被唤醒时，`BOTC_WraithJoinChat()` 才把亡魂加入该玩家与说书人的同一私聊；说书人结束这次唤醒时，`BOTC_WakeApply()` 收回分支调用 `BOTC_WraithWakeEnd()` → `BOTC_WraithLeaveChat()`，唤醒专用房整间 `BOTC_DissolveSessForNight()`：说书人、该邪恶玩家和亡魂一起结束会话，不保留 1:1 房间；房里有别的成员时只撤亡魂。房间已经解散 / 人已不在 / 越界时静默跳过，不报错；多名邪恶同夜先后唤醒时每次加入都在本次结束收掉，最后不留会话。入聊 / 退聊的「加入了私聊」「私聊已结束」提示保留。
- 【亡魂（180）· 边界】亡魂死亡 / 中毒 / 醉酒 / 无能力 / 座位无人时 `BOTC_WraithSeesTonight()` 统一拒绝推送与入聊（退聊只按记账执行，死亡后也能退出）；重复唤醒、重复目标、重复答案、重复取消分别去重，收回后下一次唤醒可再次推送 / 再次入聊。
- 【亡魂（180）· 状态清理】新增 `g_wraithSeen` / `g_wraithAwakeNow` / `g_wraithLastTgt` / `g_wraithLastAns` / `g_wraithCancelTold` / `g_wraithSess` / `g_wraithMine`，由 `BOTC_WraithReset()` 在 `BOTC_NightGo()` 入夜、`BOTC_ResetGameVars()` 与 `BOTC_GrimInitData()` 清零。仍不登记 `g_boardRole`、Rs 随机配板、全员追忆、夜序表与 token 表，正常配板仍选不到 180。
- 【测试与文档】新增 `tools/tests/test_wraith_180.py`（40 条）：整间解散 / 大房间只撤亡魂、房间已解散不报错、人已不在跳过、越界不动作、多阶段多目标按序推送与重复目标去重、取消通知走统一入口且与目标 / 答案分开、格子到玩家的私聊坐标转换、身份只含座位 + 玩家名不含角色名、善良 / 邪恶都推送、答案过滤、死亡 / 中毒 / 醉酒、无邪恶唤醒、重复唤醒去重、夜间与新局重置、未写 `g_wokeTonight` / `g_roleAct`。同步 `roles/role_180_wraith.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【亡魂（180）· 夜序一次判定】按用户口径改成「在夜序位算一次并固定」：夜序表新增 180 的第 1 位**非唤醒节点**（`g_noAllFirst[180] = g_noAllOther[180] = 1`），排序分 `BOTC_WraithStepScore()` = 夜序 × 10 − 1，严格小于同为第 1 位的唤醒分，实际顺序为「亡魂判定 → 投毒者」，`BOTC_AutoWakeNext()` 在 `BOTC_NonWakeOrderStep` 之前调新增的 `BOTC_WraithStep()`：到点用 `BOTC_WraithJudgeTonight()` 判一次今晚能不能发动，写入 `g_wraithCanSee[]`、置 `g_wraithStepDone[]`，并私聊告知本人「今晚可以看到……」或「今晚中毒或醉酒，看不到……」。之后整晚不再实时查能力状态：判定在投毒者之前，**当夜被投毒者下毒不体现在这位亡魂身上**（照常入聊与推送）；夜序后被下毒 / 醉酒同样不影响当晚结论；夜序时判不能，之后恢复也仍然不能。只在场上真有 180 能力（改身份 / 赋予能力）时占位，不唤醒本人、不弹面板、不写 `g_roleAct`；夜序表 `g_noAllFirst/g_noAllOther` 本身是 `int[1001]`，无需扩容、未改动其他角色位次。
- 【亡魂（180）· 说书人自动加入】（不做玩家自主开关眼）：真实阵营邪恶的玩家被唤醒时由 `BOTC_WakeApply()` 调 `BOTC_WraithJoinChat()` 自动把亡魂加入该次唤醒的私聊，本次唤醒结束由 `BOTC_WraithWakeEnd()` / `BOTC_WraithLeaveChat()` 整间退聊；不新增任何聊天指令，`BOTC_ChatDo` 里没有 `-睁眼` / `-闭眼`，也没有「只有睁眼才推送」的门控。
- 【亡魂（180）· 单一状态判定】新增 `BOTC_WraithSeesTonight()`：唤醒 / 目标 / 取消 / 答案推送（`BOTC_WraithPush()`）与加入私聊（`BOTC_WraithJoinChat()` / 新增 `BOTC_WraithGroupWake()`）只读夜序固定标记，中毒 / 醉酒 / 死亡一律跳过 —— 既不进房间，也拿不到任何信息。死亡的亡魂由 `BOTC_MarkDeadPlainCore()` 与 `BOTC_MarkDeathRowTokCore()` 两条落账路径调新增 `BOTC_WraithDeath()`：把标记改回 false 并 `BOTC_WraithLeaveAll()` 退出全部会话。
- 【亡魂（180）· 军团集体唤醒】`BOTC_DWLegionOpen()` 建好统一私聊后调 `BOTC_WraithGroupWake()`，把状态判定通过的亡魂加入军团「想要死亡」的那个私聊并推一条唤醒提示（此前这条邪恶唤醒路径没有覆盖）。
- 【亡魂（180）· 相克接入】按规则原文与项目现有口径接入五条相克：瘟疫医生 `BOTC_PlagueDoctorPick()` 把 180 并入「改为一名爪牙玩家获得此能力」（kind 5，`BOTC_AttachGrant` + `BOTC_InfoSeat`）；炼金术士 `BOTC_AlcBorrowOpen()` 隐藏 180 并私聊「不会拥有该能力、改为亡魂一定在场」；姑获鸟 `BOTC_GuhuoRoleAllowed()` 对 180 返回 false，`BOTC_GuhuoExecCheck()` 提示「改为亡魂保留能力」且不消耗本局机会；戏子（改）`BOTC_ActorJinxRole()` / `BOTC_ActorJinxConflict()` 等互斥判定加入 180（循环上界 174 → 181）并同步开局提示；魔术师 / 炼金术士的「处决后公开猜测一名存活玩家是亡魂，猜对则恶魔当晚必须选择亡魂」由 `BOTC_ExecToggleAt()` → 新增的 `BOTC_WraithExecRemind()`（配合 `BOTC_WraithAliveMagician()`）提示说书人手工结算 —— 项目没有可复用的自动公开猜测 / 强制刀流程，与蛊雕（162）同口径。`roles/role_180_wraith.json` 补五条 `jinxes` 与夜序字段。
- 【亡魂（180）· 测试与文档】`tools/tests/test_wraith_180.py` 由 40 条扩到 71 条：覆盖夜序判定（正常 / 死亡 / 中毒 / 醉酒 / 无座位）、排序分（严格小于第 1 位唤醒分，实测「亡魂判定 → 投毒者」）、结论固定（当夜被投毒者下毒仍能看；夜序时中毒、之后恢复仍不能；夜序后死亡作废）、自动入聊、军团集体唤醒、三种不能参与的情况都不入聊且不推送、单一状态判定守卫、相克接线与文案；删除所有与 `-睁眼` / `-闭眼` 指令相关的用例。同步 `roles/role_180_wraith.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`。本轮未 build、未实机。
- 【暴乱（181）· 第三天提名链】181 从「只接文字」升级为可用角色：第三夜结束、进入第三天黎明时，`BOTC_NightGo()` 在 `BOTC_DawnResolve()` 之前调用 `BOTC_RiotDawnCheck()`，把所有存活、未退出、真身阵营为爪牙的座位改成 181（第三夜已死爪牙 / 已退出玩家 / 143..146 占位不变身；暴乱本体不在场不启动）。第三天 `BOTC_NomPick()` 直接分流到 `BOTC_RiotNom()`，跳过普通发言 / 投票：被提名者立即死亡（白天死亡、非处决），随后由 0.5 秒 tick 的 `BOTC_RiotTick()` 倒数 3 秒，死者在窗口内再次提名一名存活且今天未被提名过的玩家；超时置 `g_riotStPick`，说书人点座位走 `BOTC_RiotStPick()` 代提名（不随机）。第一次提名允许自提名，被提名过的人不能再借自提名绕过「每天只能被提名一次」。所有暴乱死亡 → 善良胜；没有可提名对象或仍有暴乱存活 → 邪恶胜；第三天点【进入夜晚】时 `BOTC_RiotDuskCheck()` 先判邪恶并 return，不进入第四天；链已开始时 `BOTC_NomCloseEx()` 拒绝提前收环节。181 仍不进板池 / Rs 随机配板 / 全员追忆 / 夜序 / token，正常配板不可选，只能通过说书人改身份或【赋予能力】验收（`BOTC_GridAddRiotManual` 把 181 追加到这两类面板，`BOTC_GrantApply()` 放行 `g_grantRoleSel == 182`）。
- 【暴乱（181）· 判胜守卫】`BOTC_CheckWin`（死亡恶魔记录 + 存活恶魔计数）、`BOTC_GoodWinNow`、`BOTC_IsDemonSeat`、`BOTC_DemonGoneCheck` 的旧 `<=172` / `<=174` 守卫放宽到 181，`BOTC_AbilitySeat` 与 `BOTC_SeatRoleStr` 的 `>174` 改为 `>181`（说书人面板不再把暴乱显示成「未定」）；`BOTC_DemonGoneCheck` 在 `g_riotDay` 为真时直接返回 false，避免红唇女郎接位 / 传位接管暴乱。普通 0..174 角色的判胜与能力查询不变。合并 179 时同一处守卫取 181 版本的 `role < 0 || role > 181`（179 的 `BOTC_RoleIdValid()` 写法被其取代，179 / 180 仍在放行范围内）。
- 【隐士（174）· 详情页】按 177 / 178 的写法在 `g_tipLine[21335..21357]` 补齐 23 行正文（角色能力 / 角色简介 / 运作方式 / 提示标记 / 规则细节 / 角色信息），登记 `g_tipRoleAt[174] = 21335`、`g_tipRoleN[174] = 23`、`g_tipP1At[174] = 21336`（能力段 1 行）与 `g_tipP2At[174] = 21348`（规则细节 4 行）；从自定义剧本能力表 / 剧本角色表点隐士能看到完整详情，普通玩家只看到能力段。`roles/role_174_hermit.json` 的 `detail_page` 由 `false` 改为 `true`，`role audit` 不再报缺 `g_tipRoleAt` / `g_tipRoleN`。（同日后续规则对齐把正文扩到 28 行、`g_tipP2At[174] = 21351`，以本文下方「按钟楼百科《隐士》逐条对齐」一条为准。）
- 【暴乱（181）· 变身时机改为提名阶段开始】按官方口径「Minions may change into Riot as the nomination phase begins on the 3rd day」，`BOTC_RiotDawnCheck()` 改名为 `BOTC_RiotDayBegin()`，调用点从 `BOTC_NightGo()`（第三夜结束 / 第三天黎明、`BOTC_DawnResolve()` 之前）移到 `BOTC_NomOpen()` 开头：第三天【进入提名环节】那一刻才把存活、未退出、真身阵营为爪牙的座位改成 181；第三夜结束不再提前变身，重复进入提名环节只变一次，`g_dayNum != 3`、暴乱不在场、游戏已结束或已经变过身时不动作。第三夜已死爪牙、已退出玩家、143..146 占位身份与暴乱本体仍不变身。
- 【暴乱（181）· 弄臣 / 茶艺师被提名免死】`BOTC_RiotNom()` 在通用死亡链之前先问 `BOTC_DeathBlocker(q, 2, 0, false)`：弄臣【首次未死（弄臣）】调用 `BOTC_FoolSave(q)` 消耗这一局首次免死，茶艺师【不会死亡（茶艺师）】且不是间谍 / 陌客能力者时同样判为「被提名但没有死亡」；两者都公屏播报「被提名了，但并没有死亡；他仍然必须在 3 秒内再次提名」并照常打开 3 秒窗口，说书人私聊写明被哪条免死挡下。间谍 / 陌客能力者是否算茶艺师善良邻居仍由说书人裁定（私聊提醒，不替他说死或不死）；水手 / 旅店老板 / 维齐尔 / 通用免死等不在这里拦，也不新增机制。`BOTC_RiotPrompt()` 的本人私聊由「已被提名并立即死亡」改为「已被提名」，避免免死时文案自相矛盾。
- 【暴乱（181）· 规则核对结论】已实现：第三天提名即死、死后仍须再次提名、已提名过的人可再次提名而「每天只能被提名一次」仍生效、3 秒倒数、超时说书人代提名、全灭善良胜、最后一名暴乱死亡且只剩两人时善良胜、第三天无人提名由说书人发起第一次提名、链已开始时不能提前收环节。暂不适用：旅行者流放（旅行者 / 流放系统本身未实现）。同一轮后续已补齐呆瓜快速选择与全部已实现相克，见下一条；打更人 / 巡察 / 原版戏子仍未实现。
- 【暴乱（181）· 相克与呆瓜全部接入】① 呆瓜 63（以及月之子 36）：暴乱致死不再走 `BOTC_RiotKlutzStart()` 那套独立窗口，改由统一的死亡选择流程处理 —— `BOTC_KlutzCheck()` / `BOTC_MoonChildCheck()` 收到 `srcRole == 181` 时只开 3 秒窗口，选择结束由 `BOTC_DeathChoiceEnd()` → `BOTC_RiotResumeAfterChoice()` 接回 3 秒提名倒数（详见下方「呆瓜 / 月之子 · 死亡选择」与「暴乱 × 呆瓜 / 月之子」两条）。② 提名即处决相克：`BOTC_RiotNom()` 在目标真的死亡后跑 `BOTC_RiotNominationJinx()`（仅提名者拥有 181 时生效），和尚 161（死亡前 `BOTC_RiotHeshangBefore()` 邻座预判）/ 士兵 11 / 僧侣 7 / 旅店老板 26 / 驱魔人 25 命中 → 善良胜；免死挡下不算。③ 祖母 22：`BOTC_RiotGrandchildJinx()` 在孙子 token 30 死于处决且暴乱在场时判邪恶胜，暴乱链与 `BOTC_ExecApplyKillCore()` 普通处决都接入。④ 镇长 12：轮到他再次提名时 `BOTC_RiotMayorAsk()` 弹 `BOTC_JudgeAsk(33)`，停止时存活暴乱 = 1 判善良胜、否则邪恶胜，否则继续 3 秒倒数。⑤ 国王 104：`BOTC_KingConditionOK()` 追加 `BOTC_RiotInPlay()`。⑥ 无神论者 83：暴乱链提名说书人走 `BOTC_RiotAtheistAsk()` + `BOTC_JudgeAsk(34)`，是 → `BOTC_ExecToggleAt(1, -1)`，否 → `g_riotStPick` / `g_riotWait = 1` 由说书人重新发起提名。⑦ 狸猫 170：选中「太子」时 `BOTC_LimaoSwap()` 交换且不死亡。⑧ 戏子（改）169：`BOTC_ActorJinxRole` 纳入 181，Conflict / PickConflict / UsedConflict 扫描上限 181。⑨ 农夫 80 / 守鸦人 8 / 贤者 59 / 报丧女妖 131 / 狸猫 170：只有这些角色在角色列表里（活着、有能力、未失去）且场上有活着的真身 181 时，`BOTC_RiotSpecialSync()` 才把 `g_roleTargets[181]` / `g_roleAct[181]` 临时置 1 / 2，`BOTC_NoOtherOf(181)` 返回 14；否则归零、181 完全不进夜序。选人面板排除之前夜晚选过的人；守鸦人置 `g_riotJinxWake` 并在醒来后失去能力，贤者 / 农夫触发后失去能力，报丧女妖 `BOTC_MarkDeathQuiet(q, 1, 1)` 死亡并触发能力。打更人 / 巡察 / 原版戏子标「角色未实现，暂不适用」。
- 【暴乱（181）· 待拍板项落实】① 镇长 12：不再限定「被提名后再次提名」——`BOTC_DeclareOpen()` 在暴乱日为活着的有效镇长提供【声称】面板槽位 50「停止暴乱提名链」，`BOTC_PickChoose()` 的 `idx == 181` 调 `BOTC_RiotMayorStopByPlayer()`，任意时刻可停；停止后仍按 `BOTC_RiotLivingCount() == 1` 判善良胜、否则邪恶胜。旧的 `BOTC_RiotMayorAsk`（`BOTC_JudgeAsk(33)`）保留为便捷入口。② 无神论者 83：提名说书人改为真实票型——`BOTC_RiotAtheistAsk()` 清空 `g_vote`、置 `g_riotVoteOn`、`g_nomTo = 1`、启动 10 秒 `g_tVote` 并 `BOTC_PhaseSet(5)`，复用既有投票面板；`BOTC_VoteDone` 顶部转 `BOTC_RiotAtheistVoteDone()`，严格过半 → `BOTC_ExecToggleAt(1, -1)`，未过半 → `g_riotStPick` / `g_riotWait = 1` 由说书人重新发起提名；删除 34 号说书人裁定。③ 狸猫 170：位次 14 的四人相克步骤完全不动；新增独立夜序步骤 `BOTC_AutoWakeNext()` 用 `BOTC_NightOrder(170) * 10 + 7` 排在狸猫（20）之后，置 `g_riotTanukiActing`，`BOTC_SkillConfirmCore` 的 `r == 181` 分支只做「选太子」→ `BOTC_LimaoSwap()` 且不死亡。选人历史改用 `g_riotTargetNight`，同夜两步互不排除；暴乱日被提名致死的呆瓜 / 月之子统一走 3 秒死亡选择窗口（见下方两条）。
- 【呆瓜（63）/ 月之子（36）· 死亡选择】新增统一流程 `BOTC_DeathChoiceStart()`：死亡公开（处决、红叉、天亮公布、暴乱致死等）时一律自动弹出本人技能面板，**中毒 / 醉酒也照常弹窗并走完流程**，只在结算层由 `BOTC_KlutzPick()` / `BOTC_MoonChildDeclare()` 判「本次公开选择无效」并私聊说书人。普通死亡 60 秒（120 拍），超时 `BOTC_DeathChoiceTimeout()` 收起玩家面板并转说书人点座位代选（`BOTC_DeathChoiceStConfirm()`，走玩家 1 的单目标面板与【确认】）；同一名玩家被「死亡 token / 红叉 / 死亡公开」连续触发时只弹一次。`BOTC_DeathChoiceTick()` 挂在 0.5 秒 tick，换座随格搬运，复活 / 跨天 / 入夜 / 新局由 `BOTC_DeathChoiceResetAll()` 清空。
- 【暴乱（181）× 呆瓜 / 月之子】暴乱第三天的被提名致死按 3 秒（6 拍）窗口处理；`BOTC_RiotNom()` 发现被提名座位的死亡选择未结束时只记 `g_dcRiotSeat` 并等待，选择结束（确认 / 超时说书人代选）后由 `BOTC_DeathChoiceEnd()` → `BOTC_RiotResumeAfterChoice()` 接回 3 秒提名倒数，选择期间不抢判胜。
- 【测试与文档】新增 `tools/tests/test_klutz_moonchild_choice.py`（23 条）：60 秒 / 3 秒两条倒计时路径（第 120 / 第 6 拍超时）、目标校验、退出玩家立即转代选、超时转说书人 / 无目标直接收尾、暴乱待续链接回、换座搬运与各重置点；同步 `roles/role_036_moonchild.json`、`roles/role_063_klutz.json`、`docs/agents/roles.md`、`docs/agents/game-flow.md` 与 `docs/agents/regression.md`。本轮未 build、未实机。
- 【隐士（174）· token 图标】新增 `assets/game/botc_tk174.dds`：48×48、未压缩 BGRA、128 字节标准头（`flags 0x100f` / `pitch 192` / `caps 0x1000`）、共 9344 字节，由 `assets/source/role_174_hermit.png`（200×200 RGBA）按面积平均缩放到 48×48 生成；「是隐士」179 的 `g_tokIcon[179]` 从此有图可显示，不再只有文字。
- 【隐士（174）· 关键词与能力分类】补 `g_roleKey[174] = "获得能力|中毒|醉酒|角色变化"`，本局板上有隐士时名词页会列出中毒 / 醉酒与角色变化词条；`g_roleAbilCat` 从 `171×31 = 5301` 扩到 `175×31 = 5425`（覆盖 `0..174`），并用 `BOTC_AbilCatMark(174, 10/19/20)` 登记「获得能力 / 认知覆盖 / 设置调整」，`roles/role_174_hermit.json` 的 `ability_categories` 同步为这三类。
- 【隐士（174）· 五处 `<=172` 扫描放行】逐处核对后按 `r == 174 || r <= 172` 的显式口径包含 174，未使用 `<= 174`（避免 173 奇遇与 175 以上被一起带进来）：① 限（147）初始外来者计数 `BOTC_XaanSetupSync()`；② 戏子（改）169 善良判定 `BOTC_LimaoGoodRole()`（`BOTC_LimaoEvilSource()` 因 174 是善良阵营保持不放行）；③ 食人族处决后自动获得死者能力；④ 入殓师 × 小怪宝照看者接管 `BOTC_MorticianExecTransform()`；⑤ 死亡行死因 token 来源 `BOTC_MarkDeathQuietSrcCore()`（读 `g_roleDeathTok` 后交给 `BOTC_MarkDeathRowTokCore()` 落账）。固定板池与全员追忆仍不含隐士。
- 【隐士（174）· 按钟楼百科《隐士》逐条对齐】① **死亡后能力**：`BOTC_HasAbility()` 的隐士分支改为死亡（`BOTC_SeatDead`）后只保留 `g_roleAbilCat` 类别 21「死后能力保留」（陌客 15 / 异端分子 101 / 无神论者 83）与类别 22「死亡触发能力」（瘟疫医生 137、圣徒 16、呆瓜 63、心上人 61 等），其余外来者能力随死亡失去；`role <= 174` 守卫避免自定义角色越界读表。② **设置调整「-1」= 移除隐士本人**：`BOTC_PickBoardRoleKind()`、外来者兜底循环与 `outPoolN` 计数都在 `g_hermitMinus` 为真时跳过 174，隐士本局不再被抽进场（外来者 -1、镇民 +1），因此可以像其他不在场角色一样作为恶魔伪装（不在场身份）发给恶魔；掷到「0」时隐士照常在场。③ **相克随能力生效**：陌客 / 异端分子 / 瘟疫医生的相克本来就走 `BOTC_HasAbility` / `BOTC_IsRecluseAbility` / `BOTC_AbilityWorks` 能力层，隐士自动适用（含隐士死亡时按「瘟疫医生 × 红唇女郎」把能力交给存活爪牙）；新增 `BOTC_HagApply()` / `BOTC_HagApplyReal()` 的守卫：角色列表里有异端分子（101）时，隐士拥有异端分子能力，按「麻脸巫婆 × 异端分子」拒绝麻脸巫婆创造隐士（174 / 175 认知包）。④ **详情页重排**：`g_tipLine[21335..21362]` 由 23 行扩到 28 行，补「死亡后能力」「相克」「1 / 2 / 3 替代标记（电子版不需要）」与「组合能力交说书人裁定」，`g_tipRoleN[174] = 28`、`g_tipP2At[174] = 21351` / `g_tipP2N[174] = 7`。未改 179 / 180 / 181 的任何代码，本轮未 build、未实机。
- 【僵怖（43）× 麻脸巫婆 · 假死状态不跟身份走】核对「假死中的僵怖被麻脸巫婆变成另一种恶魔」后发现旧实现会丢掉假死：`BOTC_SetSeatRole()` 在 `oldR == 43 && roleIdx != 43` 时把 `g_zombFake` / `g_zombUsed` / token 58 一起清掉，而公开红叉 `g_deadShown` 并不跟着撤销，于是座位当场变成真死——`BOTC_CanWakeAt()`（第 55163 起）把 `BOTC_SeatDead()` 判死的新恶魔直接跳过，夜间击杀与能力全部失效，`BOTC_SettledDead()` 还会把他算成死亡、可能立刻判善良胜。现改为：`g_zombFake` 与 token 58 表示「座位当前仍然有效的假死事实」，换身份（麻脸巫婆 `BOTC_HagApplyReal()` → `BOTC_SetSeatRole()`、理发师、说书人手动改身份）一律保留，只对「已经真死」的座位清 `g_zombUsed` / token 58 这份旧能力记账；假死座位真的再死一次时，由 `BOTC_MarkDeadPlainCore()`（新增）与 `BOTC_MarkDeathRowTokCore()`（原有）在真死落账前撤掉 `g_zombFake`，不会再留下永远判不掉胜负的假活座位。`BOTC_SeatRegDead()` 口径不变（仍按已死登记、不能提名、只有一张死人票）。同步 `roles/role_043_zombuul.json`（新增相克条目、`fake_death_kept_on_role_change` 效果与验收用例）、`docs/agents/regression.md` 回归条目和 `tools/tests/test_hag_zombuul_fakedeath.py`（11 条用例）。本轮未 build、未实机。

### 角色素材
- 【179 公主 / 180 亡魂 / 181 暴乱 · 原图入库】用户上传的三张原图按字节原样入库 `assets/source/role_179_princess.png`（49,255 字节）、`assets/source/role_180_wraith.png`（73,256 字节）、`assets/source/role_181_riot.png`（72,331 字节），均为 300×300 RGBA、四角全透明；未拉伸、未裁主体、未改色，只做了入库复制。
- 【179 公主 / 180 亡魂 / 181 暴乱 · 角色图】用 `tools/icon_assets.py` 的 PNG 解码与 `encode_dds()` 生成 `assets/game/botc_role179.dds` / `botc_role180.dds` / `botc_role181.dds`：128×128、未压缩 BGRA32、128 字节标准头（`dwSize 124`、`flags 0x100f`、`pitch 512`、`caps 0x1000`、`pfSize 32`、A/R/G/B = `ff000000/00ff0000/0000ff00/000000ff`）、单 mip、65,664 字节；等比缩放并保留透明背景（透明像素 13,665 / 12,009 / 11,375）。`ffprobe` 读出 `dds 128×128 bgra`，`ffmpeg -f rawvideo -pix_fmt bgra` 解出的载荷与 DDS 像素段逐字节相同。
- 【LFS 与规格】三张 DDS 与三张 PNG 沿用既有 `*.dds` / `*.png` Git LFS 规则，仓库内是 130 字节 pointer，不提交 raw 65,664 字节；`roles/role_179_princess.json` / `role_180_wraith.json` / `role_181_riot.json` 的 `artwork.source` 改为指向入库原图并写明 128×128 BGRA 规格，删除「图标未入库 / 尚未提供」的说明，夜序图仍注明由构建期按角色图兜底派生。脚本、token、夜序与 179/180/181 功能代码均未改动。
- 【私货商人（130）· 图标规格对齐】`botc_role130.dds` 原为全表唯一的 256×256、`botc_night130.dds` 原为 128×128（夜序控件只裁剪不缩放，128×128 塞进 85×85 会把边缘切掉），现按标准角色图规格重做：身份图 128×128、夜序图 85×85，均为未压缩 BGRA32、128 字节标准头（`dwSize 124`、`flags 0x100f`、`pitch 512` / `340`、`caps 0x1000`、A/R/G/B = `ff000000/00ff0000/0000ff00/000000ff`）、单 mip，字节数 65,664 / 29,028，与 149 等既有标准图逐字段一致。源图取自 `base/BOTC.SC2Map` 包内同名的 256×256 / 128×128 原图，用 `tools/icon_assets.py` 的 DDS 解码 + 等比 contain 缩放 + `encode_dds()` 重编码，未拉伸、未重绘、保留透明背景（透明像素 47,828 → 11,886 / 12,038 → 5,254，alpha 覆盖率 0.2307 → 0.2308 / 0.2305 → 0.2307）；173 邪恶茶会与 175 疯子助手复用这两张图，一并修正。两张图沿用既有文件名与 `*.dds` Git LFS 规则，仓库内仍是 pointer。脚本、token、夜序逻辑与规格字段未改动。

### 测试与文档
- 【文档并入与记录校正】把 `docs/icon-usage-fallback` 分支的《图标消费点与自动兜底盘点》并入 `docs/agents/icon-usage-and-fallback.md`（343 行，顶部加一段现状说明：方案已落地、现行口径指向 `role-index.md`）；该文与 `tools/README.md`「图标兜底派生与盘点」的规则段重复，按「文档为主」把 README 那段压成一句指向本文的链接，只保留命令与开关说明。`docs/agents/role-index.md` 的「图标兜底与 artwork 审计」补上对本文的引用，避免孤岛。同步校正当天记录：`test_riot_181.py` 写清最终 65 条（52 + 面板 7 + 顺延 3 + `BOTC_RiotWorksSeat` 3）、`test_wraith_180.py` 改为 71 条；三处过时函数名改为 `BOTC_WraithSeesTonight`、`BOTC_MarkDeathQuietSrcCore` 与实际做新局清零的 `BOTC_ResetGameVars()` / `BOTC_GameStartGo()`；「索引守卫」一条统一成 `role < 0 || role > 181`，不再与「判胜守卫」自相矛盾。只改文字与文档，未改脚本。
- 新增 `tools/tests/test_riot_181.py`（30 条）：用 `galaxy_lite` 执行 `BOTC_RiotTargetOk` / `BOTC_RiotHasTarget` / `BOTC_IsDemonSeat` / `BOTC_GoodWinNow` / `BOTC_AbilitySeat` 的真实函数体，并用结构断言锁定黎明变身时点、存活 / 死亡爪牙、提名链、3 秒倒数、说书人代提名、自提名、无可提名目标、全灭判胜、第四天边界、普通提名不被接管与 181 守卫。同步 `roles/role_181_riot.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`、`docs/agents/roles.md` 与 `AGENTS.md` 统计。本轮未 build、未实机。
- 新增 `tools/tests/test_hermit_completion.py`（原 21 条，本轮补 7 条规则对齐断言，共 28 条）：详情页区间 / 正文行数 / 不越界、`botc_tk174.dds` 的 9344 字节与 DDS 头逐字段、token 179 图标接线、`g_roleKey[174]`、`g_roleAbilCat` 容量与三条类别标记、五处残留的显式放行写法、「不得写成 `<= 174`」的反向断言，以及死亡后能力仅保留类别 21 / 22、配板「-1」跳过 174、异端分子在列表时麻脸巫婆不能创造隐士、能力不设 4 名上限与规格效果项校验。
- 【暴乱（181）· 规则核对单测】`tools/tests/test_riot_181.py` 由 30 条增到 31 条：删除「黎明变身先于 `BOTC_DawnResolve()`」的结构断言，改为锁定 `BOTC_NomOpen()` 开头调用 `BOTC_RiotDayBegin()`、`BOTC_NightGo()` 不再出现变身；新增「免死判定必须先于 `BOTC_DeathToggle`」「被挡下的人不死亡但仍打开 3 秒窗口」与 `BOTC_RiotPrompt()` 文案断言。同步 `roles/role_181_riot.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`、`docs/agents/roles.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【暴乱（181）· 相克单测】`tools/tests/test_riot_181.py` 由 31 条增到 49 条：用 `galaxy_lite` 执行 `BOTC_RiotJinxTargetOn` / `BOTC_RiotJinxNightOn` / `BOTC_RiotSpecialSync` / `BOTC_ActorJinxRole` / `BOTC_NoOtherOf(181)` 的真实函数体；用结构断言锁定夜序只在相克角色在角色列表时启用、位次 14、选人面板排除历史目标、狸猫太子交换、守鸦人醒来后 / 贤者 / 农夫失去能力、报丧女妖死亡、和尚邻座死亡前预判、提名即处决五条胜利条件、祖母、镇长、国王、无神论者、呆瓜 3 秒窗口与重新倒数、169 互斥扫描上限 181。同步 `roles/role_181_riot.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`、`docs/agents/roles.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 【暴乱（181）· 待拍板项单测】`tools/tests/test_riot_181.py` 由 49 条增到 52 条（当天最终 65 条，后续 13 条见本文顶部「夜序面板」「中毒 / 醉酒顺延」两条）：新增「镇长可在声称面板任意时刻停止」（`BOTC_DeclareOpen` 槽位 50 / `BOTC_PickChoose` idx 181 / `BOTC_RiotMayorStopByPlayer` / 存活暴乱数判胜）、「无神论者真实票型」（`BOTC_RiotAtheistAsk` 的 phase 5 + `g_vote` + `g_tVote`、`BOTC_VoteDone` 分流、`BOTC_RiotAtheistVoteDone` 严格过半与重新提名、确认不再有 34 号裁定）与「狸猫独立夜序步骤」（`BOTC_AutoWakeNext` 的 `BOTC_NightOrder(170) * 10 + 7`、`g_riotTanukiActing`、`BOTC_SkillConfirmCore` 只选太子、位次 14 不变）三个方向。同步 `roles/role_181_riot.json`、`docs/agents/game-flow.md`、`docs/agents/regression.md`、`docs/agents/role-index.md`、`docs/agents/roles.md` 与 `AGENTS.md` 统计行。本轮未 build、未实机。
- 同步 `docs/agents/role-index.md`（174 条目、`g_roleKey` / `g_roleAbilCat` 容量）、`docs/agents/game-flow.md`（174 在死亡与配板扫描中的放行口径）、`docs/agents/regression.md`（改这些函数时不得写成 `<= 174`）与 `AGENTS.md` 脚本统计行；`roles/role_174_hermit.json` 补详情页 / token / 关键词 / 分类与五处残留的验收项。
- 【公主（179）· 规则复核】`tools/tests/test_princess_179.py` 重写为 34 条：新增 `BOTC_PrincessNoKillNow()`（夜里清醒拦 / 夜里醉酒不拦且撤 228 / 非当夜不拦 / 公主死亡不拦）、`BOTC_PrincessNomHook()`（首日记录 / 非首日 / 非公主提名）、`BOTC_PrincessNightNow()` 与食人族相克、中途获得重算首日的接线断言，并把「白天醉酒不拦截、被处决者免死 / 尸体也算」写成正向用例；`test_hermit_completion.py` 的食人族自动获得放行断言同步补 `role == 179`；图标用例在 Git LFS 指针未拉取时跳过。同步 `roles/role_179_princess.json`（补食人族 / 哈迪寂亚相克、状态字段、重置点与 12 条验收）与 `docs/agents/role-wake-plan-179-181.md`；`check`、`agents lint`、`role index --check`、`role audit --all` 与单测通过（`test_hermit_completion` 的 3 条图标用例因 LFS 指针未拉取失败，与本轮无关）。本轮未 build、未实机。
### 工具与构建
- 【图标兜底派生】新增 `tools/icon_assets.py`（纯标准库）并挂到 `tools/build_map.py` 的素材收集之前：缺 `botc_night<role>.dds` 时用该角色图派生 85×85、未压缩 BGRA、128 字节标准头、29,028 字节的夜序图；缺 `botc_tk<token>.dds` 时派生 48×48、9,344 字节的 token 图。产物固定写 `work/derived_assets/`，不提交、不进 LFS，每次构建按同样规则重算；`--no-derived-icons` 可关闭。素材优先级固定为「基础地图 > `assets/game` > `data/local_assets` > 构建期派生 > 空白/纯文字」，派生只补缺，不覆盖任何专用素材（构建时会用基础地图成员名和仓库 / 本地素材再过滤一次）。
- 【角色图解码】角色图来源优先 `assets/source/role_<id>_*.png`，没有原图再解码 `assets/game/botc_role<id>.dds`；内置 PNG 解码（8 位、非隔行、含调色板与 tRNS）与 DDS 解码（未压缩 32 位 BGRA、DXT1/DXT5，仓库角色图是 256×256 DXT5）。缩放按等比 contain + 透明留边，不拉伸；双线性采样在预乘 alpha 下插值，避免透明边缘发黑。
- 【token 映射】token 图按脚本 `g_tokIcon` / `g_tokRole` 映射到角色，不按文件名后缀猜：177 → 167（梼杌）、220 → 177（天使）、222 / 223 → 178（革命者）这类错位槽位只有读表才能配对；通用 / 空图标（10、18、22、176、212、224 等）跳过，173 / 175 固定映射 130 不生成独立素材，143..146 占位跳过，301..500 自定义角色沿用基底图，501..1000 无定义跳过。
- 【盘点命令】`tools/botc.py` 新增 `icons` 顶层命令（已登记到 `agents lint` 的白名单）：默认只读盘点，按角色图 / 夜序图 / token 图分组输出「专用素材 / 已派生 / 可由兜底派生 / 源图不可用 / 无法判定 / 缺失且不可派生」；`--apply` 才写文件并逐条打印生成与跳过清单，`--out` 可改输出目录。当前环境只拿到 Git LFS 指针、基础地图也读不出来，实跑 487 个图标文件、派生 0 个，符合「源图不可用不硬造素材」的口径。
- 【role audit · artwork】`role audit` 之前只查规格 `resources`，而角色规格用的是 `artwork`，图片缺失查不出来。现补上角色图 / 夜序图 / token 图的存在性、DDS 头与尺寸、字节数核对，结论分「有专用素材」（尺寸 / 格式 / 字节数不符才报 error）、「可由兜底派生」（只 warning）、「确实缺失且不可派生」（error；规格在 `artwork.source` / `prompt` 里注明「尚未提供 / 未入库 / 待补 / TODO」时降为 warning，避免 179..181 这类已注明待补的角色把门禁打红）。没有 `artwork` 字段的老规格照旧跳过；`--map` 不可读时地图内资源按无法判定处理，不误报。基础地图成员不做解包核验，留给构建后 `inspect`。
- 【测试与文档】新增 `tools/tests/test_icon_assets.py`（23 条）：DDS 头 / 尺寸 / 字节数、等比不拉伸、专用素材不被覆盖、基础地图优先级、源图与角色 DDS 两条派生路径、DXT5 解码、token 映射错位、空与通用 token 跳过、占位 / 自定义 / DLC 不生成、LFS 指针降级、尺寸与格式核验、audit 的缺失 / 可派生 / 专用 / 待补 / 未知基础地图五种结论、无 `artwork` 规格兼容与无图不崩溃。`tools/README.md` 新增「图标兜底派生与盘点」一节并补充 `role audit` 检查项，`docs/agents/role-index.md` 新增「图标兜底与 artwork 审计」。本轮只动图标资源与 Python 工具，未改 `179/180/181` 的板池、夜序、详情入口或角色功能。
- 【P0 · 孤儿素材清理】删除图片审计确认无人引用的 6 个 DDS 与 2 张原图：`assets/game/botc_tk149.dds`、`botc_tk150.dds`、`botc_tk156.dds`、`botc_tk158.dds`、`ui_sess_knob.dds`、`ui_sess_track.dds`，以及 `assets/source/ui_sess_knob.png`、`ui_sess_track.png`。删前逐个核对：脚本的 `g_tokIcon` / `g_roleDeathTok` 没有引用这四张 token 图（`156/157` 槽位用 `botc_tk129.dds`，`158/159` 用 `botc_tk133.dds`），构建器只按文件名注入、没有写死素材清单，UI 里也没有 `ui_sess_*` 引用（旧滚动条已被按钮翻页取代，`tools/tests/test_tools.py` 的负向断言仍然通过）。`role_156_guide.json` / `role_158_half_immortal.json` 的 `artwork.token_icons` 原本指向这两张已删素材但 `tokens` 为空，同步改为空数组，避免悬空引用。`botc_tk174.dds` 复核结论：所有本地 / 远端分支都没有该文件，属真缺（隐士 174 有源图），由图标兜底派生在构建期补齐，不重复造文件、也不需要「待合入」标记。
- 【P1 · DXT5 / BC3 压缩（可选）】`tools/icon_assets.py` 新增 DXT5 编码入口：128 字节头（`DDSD_LINEARSIZE`，`pitchOrLinearSize = 块数 × 16`，FourCC `DXT5`），每 4×4 块 16 字节，85×85 由 29,028 压到 7,872 字节、48×48 由 9,344 压到 2,432 字节。alpha 用 8 级插值，颜色端点只取不透明像素，降低透明边缘发暗；同时修正 DXT5 解码：按规范固定 4 色模式，不再套用 DXT1 的 `c0 ≤ c1` 透明分支。开关为 `icons --compress`（写 `work/derived_assets/dxt5/`，不替换默认未压缩派生）与 `build --compress-icons`，默认都关闭；逐文件报告角色图来源与字节数、目标尺寸、未压缩 → 压缩字节数、节省比例、透明边缘风险（半透明像素数、跨界块数）。当前检出没有真实 LFS 素材，实跑压缩 0 个，未伪造任何转换结果，编码头 / 长度 / 回读 / 透明边由合成测试覆盖。
- 【P2 · 复用角色图 + 构建期图片校验】新增可选的「夜序图 / token 图复用角色图」：`icons --reuse-role-image`（写 `work/derived_assets/reuse/`）与 `build --reuse-role-icons`，默认关闭；优先级为「专用素材 > 等比派生（默认）> 复用角色图（仅派生不可用时）> 空白/纯文字」，能派生的图标与专用素材都不会被复用覆盖。报告写清画质风险：SC2 图片控件只裁剪不缩放，256×256 角色图塞进 85×85 / 48×48 只保留约 11% / 4% 画面，且没有 mipmap，缩小时可能发虚。构建收集素材后新增 magic / 头部校验：LFS 指针（约 130 字节文本）、0 字节空文件、非法或截断 DDS（数据长度与宽高不符）、缺 IHDR 的 PNG 一律拒绝，错误信息带文件与修复方式（先 `git lfs pull`，仍失败重新导出），收口「指针文件当图片打进地图却不报错」的缺口；非图片素材（`.ogg`、`.SC2Layout` 等）不做图片校验。
- 【P1 / P2 · 测试】`tools/tests/test_icon_assets.py` 由 24 条扩到 37 条：DXT5 头 / 长度 / 4×4 块数、回读颜色与 alpha、透明留白、透明边缘风险统计、压缩只写 `dxt5/` 子目录且不覆盖默认派生、复用默认跳过可派生项、复用复制角色 DDS、复用不动专用素材、构建入口默认不复用、LFS 指针 / 空文件 / 非法 DDS / 非法 PNG / 截断 DDS 校验、非图片素材放行，以及 P0 孤儿文件与规格悬空引用的守卫。

## 2026-12-17

### 存档与完整性
- 【Bank 本地完整性 · P0】`BOTCSave2` 内新增 `acct` 章节（不新增 bank 名、不改任何现有键语义）：`ver` 版本、`seq` 写盘序号、`sig` 规范化弱校验和、`vfy` 校验状态（0 未验证 / 1 本地通过）、`leg` 老档收养标记、`bk` 上一次自洽摘要、`bq` / `bt` / `bp` 上一次自洽的序号 / 总场次 / 积分、`as` / `ax` / `a0..a7` 审计环形 8 条。校验和固定 14 个键、固定顺序（`stats/t,g,e,s,pt,rep,rs,rc,la` → `shop/color` → `opts/jrs,pmv,nmk,swp`），缺失键 ≡ 0，只取十进制整数，`stats/t1..t13` 与 `custom*` 自由键名不参与；实现为两条 16 位滚动哈希拼成的 30 位正整数（乘 251 / 241、模 65521 / 65497、半宽 32768），全部中间值都在 Galaxy 32 位整数范围内，不做会依赖溢出行为的 FNV-1a，盐随图公开、只用于提高「顺手改」的门槛。
- 【写盘统一封盘】新增 `BOTC_AcctSeal()`，14 处 `BankSave()`（13 个函数，`BOTC_RateSubmit()` 两处）统一改成「先 seal、再 `BankSave()`」：`BOTC_JrSave()`、`BOTC_ShopBuyColor()`、`BOTC_RateSubmit()`（说书人与评分者两份）、`BOTC_PmVisSave()`、`BOTC_NameModeSave()`、`BOTC_SwapCfgSave()`、`BOTC_CRolesSaveBank()`、`BOTC_CustomSaveBootOnly()`、`BOTC_CustomSaveBank()`、`BOTC_CustomClear()`、`BOTC_TellerRepAdd()`、`BOTC_StatsSaveTick()`、`BOTC_StatsSaveFlush()`。顺序保证 `acct/bk` 记录的是写盘**之前**的自洽状态，回退目标不被污染。
- 【进图校验 · 只标记不处置】新增 `BOTC_AcctCheck()`，在 `BOTC_StatsSnapTake()` 里对每个真人账号做一次校验（不逐拍、不逐次读 bank，掉线 / 退出座位跳过）。判据：S1 校验和不符（3）、S2 序号回退（3）、S3 不变式 `t == g + e + s` / 积分非负 / `0 ≤ rs ≤ rc×5`（每项 2）、S4 单次进场 `t` 增 > 5 或 `pt` 增 > 500（1）。`≥3` 分为 L2：只把 `vfy` 降 0 并写 `acct/a0..a7`，**不删档、不扣积分、不回收商品、不阻断开局**；1～2 分为 L1 只静默记录。P0 没有 earn / spend 流水字段，余额与流水自洽无法对账，负数等结构异常只标记、不猜测扣减。
- 【老档收养】没有 `acct/ver` 的档按 `ver = 0` 处理：按不变式体检后写 `ver = 1 / seq = 1 / sig`，不改任何 `stats/*`、`shop/*` 值；不自洽只置 `acct/leg = 1` 并记一条 `adopt` 审计，之后永久跳过不变式判据，避免每次进图重复报警。`acct/ver` 高于当前脚本版本时按只读处理，不覆盖、不重算。提醒走 `BOTC_AcctNoteFlush()`：进图快照发生在选板页时私聊频道是关的（会走公聊），因此只在 `BOTC_GameStartGo()` 里私聊说书人一次，不点名、不公开、不阻断。
- 【离线审计工具】新增 `tools/bank_audit.py`（纯标准库）：离线读 `.SC2Bank` 明文 XML，输出键值、三条不变式、版本 / 序号 / 校验状态、异常项与修复建议，支持 `--json`；`--fix` 只做「补齐与对齐」（重算 `t`、补 `ver`、重算 `sig`、`vfy` 归 1），不动余额与权益，原档先备份为 `*.orig`，也可 `--out` 另存。退出码 0 = 通过 / 老档、1 = 有不一致、2 = 读档失败。
- 【测试与文档】新增 `tools/tests/test_bank_audit.py`（24 条）：校验和规范化（缺失键 ≡ 0、未登记键忽略、顺序快照、负数折叠、与脚本常量逐项对照）、篡改样本（改积分 / 改场次 / 改权益 / 复制存档序号回退 / 旧档回滚不误伤 / 负数注入 / 字符串冒充整数）、旧档兼容（收养、旧座位键求和）、审计工具（报告字段、退出码、`--fix` 对齐与幂等、原档备份、审计记录展示），以及 `BankSave()` 必须先 `BOTC_AcctSeal()` 的逐行守卫。`docs/agents/game-flow.md` 新增 4.1 节，`architecture.md`、`function-navigation.md`、`regression.md`、`tools/README.md` 与 `AGENTS.md` 同步。P1 服务端账本与 P2 场次聚合未做。
- 【场次 match · 本地幂等】`BOTCSave2` 内新增 `match` 章节：`mid`（最后一次入账的局 ID）、`n`（已入账场次计数，只增不减）、`seq`、`rx` 与环形 `r0..r7`（`<mid>|<序号>|<当时 t>|<阵营>`）。`BOTC_StatsRecord()` 封盘时用 `BOTC_MatchNewId()`（局序号 + 板号 + 人数 + `RandomInt(1000..999999)`）生成一次局 ID，同一局所有参与者共用；玩家与说书人入账前都用 `BOTC_MatchSeen()` 按前缀查重，命中即视为复制存档 / 回放 → **不加场次、不发本局积分**，写一条 `dup_mid` 审计、把该账号 `acct/vfy` 降 0，结算后只私聊说书人一句「有 N 个账号的局 ID 已记过」，不点名、不阻断。`stats/t/g/e/s` 的语义与写入逻辑完全不变，也没有伪造任何流水。
- 【场次统计 · 可信门控】新增 `BOTC_AcctTrusted()` / `BOTC_TrustStatOf()` / `BOTC_TrustStat()`，把判定类读点统一收口：`BOTC_AnnounceGameCounts()`（萌新 <10 播报）、`BOTC_PickTellerByStats()` 与 `BOTC_TellerLeftHandover()`（说书人继任 / 交接）、`BOTC_DealLoadPlayers()`（发牌权重，下游含麻脸巫婆 ≥20、提线木偶 ≥10、失忆者 ≥20 与善良角色档位）、`BOTC_AngelNewbieInfo()`（萌新提醒）不再直接读 `stats/t`、`stats/s` 或未门控的 `g_statSnapT`。`acct/ver != 1`、`acct/vfy != 1`、`acct/leg == 1` 或 `acct/sig != BOTC_AcctHash()` 任一成立即视为不可信：`t` 退到最近自洽备份 `acct/bt` 且不超过现值（备份只用来「减」），`s` / `g` / `e` 无自洽备份 → 钳到 0。校验和在 helper 里现算，因此判定不依赖进图快照的先后顺序。
- 【P2 · 工具与测试】`tools/bank_audit.py` 新增 `match` 段与「可信门控」输出（`trusted` / `trusted_t`、`match/n <= stats/t` 不变式、最近场次列表，JSON 同步），可信判定与脚本同口径（`ver` / `vfy` / `leg` / `sig`）；`--fix` 不写 `match`、不新增场次，有 L2 信号时不再把 `acct/vfy` 归 1。`tools/tests/test_bank_audit.py` 从 24 条扩到 36 条，新增重复局 ID 记录展示、`match/n` 不得超过 `stats/t`、可信 / 未验证 / `leg` 容差档 / 篡改 `t` / 备份大于现值五种门控结果、老档无 `match` 段、`--fix` 不动 match，以及 5 个判定函数必须走 helper、`BOTC_StatsRecord` 必须先查重的源码守卫。
- 【P2 · 残余风险】没有 P1 服务端账本时，会算校验和的人仍然可以把 `acct/vfy` 伪造成 1、并补一份自洽的 `match` 记录；P2 本地部分只保证「不可信 / 异常快照不生效」，不能证明「这份档是真的」，复制他人存档与换机刷号仍只能靠社会层与人工审计。口径写进 `docs/agents/game-flow.md` 第 4.2 节、`docs/agents/regression.md` 与本节。

### 界面与操作
- 【积分商店 · 入场播报】积分商店新增第二件商品【入场播报】，5000 积分一次性永久买断，与【彩色名称】并列；普通玩家和说书人同一套入口、同一价格、同一权益。入口在【玩家配置 → 积分商店】，面板增加商品行、【入场播报】输入框与【保存】【预览】【清空】，只有本人能改，取名阶段入口随【玩家配置】一起隐藏，改动下一局进图生效。bank 用 `shop/intro=1`（缺 key 即未购买）、`shop/introTxt=<原文>`（空串即不播）、`shop/introV=1`；三个写盘点（购买 / 保存 / 清空）都先 `BOTC_AcctSeal()` 再 `BankSave()`，与 P0 封盘规则一致；保存空文本拒绝，停播用【清空】（保留已购买状态）。播报固定为系统拼的行首 `【入场】` + 自定义文本（不带系统名字、「进入了小镇」或「玩家寄语」），每次进图只在 `BOTC_Init` 末尾、`BOTC_BanCheck()` 返回之后排一次队列（p=1..13，只留有效真人、排除退出与被黑名单踢出者），主 tick 每 0.5 秒播一条；同一地图第二局不重播，清日志 / 选板页关闭时剩余队列丢弃不补播。文本上限 20 字（颜色标签不计入），只允许汉字、ASCII 字母数字、半角空格与 `，。！？、；：…—～·（）《》`，禁止 `【】`、`@@`、`玩家N`、`说书人`、连续 `----`、换行控制符和颜色标签以外的 `<…>`；颜色是 AND 门，必须同时拥有【彩色名称】，未购买时静默去色，渲染 / 播报前再校验一次。新增 `tools/tests/test_shop_intro.py` 覆盖购买、存取、空文本、超长、特殊字符、颜色门控、说书人、队列过滤、黑名单、时机与不重播，并同步 `docs/agents/game-flow.md` 与 `docs/agents/function-navigation.md`。
- 【能力失效提醒 · 按原因分类】`BOTC_ManInfoOpenAnswer()` 的【能力失效提醒】不再统一写「中毒/醉酒/酒鬼/提线木偶等」，改由新增的 `BOTC_FailTags()` 按原因给标签并用「、」连接：状态异常（中毒、醉酒、活尸——`g_liveCorpse` 与 token 148「活尸（赶尸人）」/ 192「活尸（画皮）」）、信息错误（涡流 71 的 token 84）、认知偏差（酒鬼 14 / 提线木偶 93 / 悟道者 118 / 疯子 38，按 `BOTC_SeatTrueRole()` 判定，含对应认知偏差 token）。判定拆成 `BOTC_FailTagState()` / `BOTC_FailTagInfo()` / `BOTC_FailTagCog()` 三个小函数；酒鬼（14）的「醉」只计认知偏差，不重复记状态异常，同一座位同时命中多个原因时全部列出，三类都没有时只保留后半句。后半句「本次能力未正常生效，请自行决定要发给玩家的错误信息。」不变。
- 【贤者（59）· 取消面板预填】`BOTC_SageOpen()` 不再把真恶魔 / 陪衬写进左右两个输入框（`g_miEdit` / `g_miEdit2`），提示行也不再显示答案；改为与其它信息位一致的【脚本答案】系统提醒（`BOTC_Notice()`）告诉说书人正确答案是哪个座位，输入框留空由说书人手动填写。利维坦相克触发时答案指向利维坦本人；能力失效时同一条提醒里补【能力失效提醒】与「一名已死玩家 + 一名存活善良玩家」的官方假情报口径。`BOTC_ManInfoOk()` 里「说书人填的两个座位都不是恶魔 → 数学家记一格」的核对逻辑保持不变，回执文案同步说明输入框已留空。
- 【文档 · 说书人提示简化方案】新增 `docs/agents/storyteller-notice-plan.md`：盘点 1,829 条说书人侧提示调用（540 个函数、66 组同函数双通道、65 条 ≥45 字），按唤醒 / 行动 / 取消 / 结算 / 私聊回执归类，列出重复与冗长示例、简化前后对照、P1 文案合并 / P2 删提示 / P3 保留三期建议及逐角色回归清单；方案要求收敛到现有 `BOTC_InfoSend`、`BOTC_TellAlignChange`、`BOTC_MalfNote`、`BOTC_Notice*` 与 P0 镜像，不新增通道。该方案的 P1 / P2 已于同日落地，文档标记为已落地并补附录 C 记录实际合并与保留项。
- 【说书人提示简化 · P1 文案合并】`BOTC_WakeApply`、`BOTC_SkillCancel`、`BOTC_NonWakeOrderStep`、`BOTC_UtPickOpen` 等 48 组同函数同收件人的 `Notice*` + `PmStore` 双写合并为一条（需要留痕走 `NoticeKeep`，全同文案保留 `NoticeSub` 去重）；58 条手写「已告诉 / 已发给」回执迁到 `BOTC_InfoSend` 的 `srcTag`，`BOTC_TellAlignChange` 自带「阵营转变」回执并删除三处手写回执；8 处「恶魔必须选择目标」收口到 `BOTC_DemonMustChooseText()`，14 处通用「先点一名玩家 / 先点一个目标座位」统一为「请先选择目标。」；压缩 `BOTC_WakeBlockStr`、`BOTC_WakeListHint`、`BOTC_NonWakeNodeDesc` 与测试模式等规则复述。玩家情报正文、公开公告与结算逻辑未改。
- 【说书人提示简化 · P2 删提示】常规自动唤醒 / 自动收回不再写“已唤醒 / 收回”回执，手动、自定义、代理与单人测试假座位仍保留一条；`BOTC_WakeListHint` 的「今夜不唤醒」逐座位提示合并为一条，非唤醒节点说明只在首夜完整展示；删除 `BOTC_NightGo` 的 token 到期提示、`BOTC_AutoWakeNext` 的“已结束手动唤醒”过程提示；`BOTC_GuideOpen` 私聊只留自动检测结论；带 `srcTag` 的 `BOTC_InfoSend` 发送期间抑制 `-pmirror` 调试镜像，P0 假座位镜像不受影响。非法目标拦截、恶魔目标锁定、唤醒冷却、未完成弹窗拦截、不可逆操作警告、数学家记账、玩家情报审计回执与 P0 镜像逐项保留，`tools/tests/test_storyteller_notice_plan.py` 补 20 条静态守卫。
- 【博学小助手 · 说书人工具只读面板】说书人工具面板第三行新增【博学小助手】按钮（`g_scholarBtn`，240×56，x=345、y=266，与「添加传奇/奇遇角色」「测试模式」「代理座位」同一行，不与现有按钮重名）。点开先收起说书人工具面板并显示新面板 `g_scholarDlg`（`BOTC_ScholarOpen()`），打开工具面板时反向收掉（`BOTC_SpecOpen()` 统一隐藏），两块大面板不会互相压住。面板标题「血染钟楼｜博学者常用信息」，原样显示说明行「按魔典选两条，确认一真一假。邻座按原座位。」，下面按左右两栏各 5 个分类排布 10 个分类、40 条候选信息（`g_scholarCat[10]` / `g_scholarItem[40]` + `g_scholarCatLbl[10]` / `g_scholarItemLbl[40]`，`BOTC_BuildScholar()` 建控件），每条 26 高、分类行距 150，40 条一屏全部可见，不翻页、不滚动、不缩小字号；右下角只有一枚【关闭】（`g_scholarClose`，160×40，x=1000、y=860）走 `BOTC_ScholarClose()` 只收起面板、不自动回到说书人工具（打开时仍先收起工具面板，关闭后不留残留控件或焦点问题），`BOTC_HideAllUI()` 一并收起。本轮只做展示与关闭，不发送信息、不做选两条、不做真假确认，博学者玩法不变；补 `tools/tests/test_scholar_panel.py` 覆盖入口按钮、文案节点数（10 + 40 逐条对照）与关闭接线。
- 【随机不在场身份 · 抽取顺序重写】`BOTC_BluffRoll()` 不再按「持续信息位优先 + 其它镇民 + 外来者兜底」分层，改为固定三段：先抽 3 个不在场的镇民 → 不在场镇民不足时用不在场的外来者补齐 → 补完仍不足 3 个则剩余位置留空（`g_bluffPick` 写 0）。候选必须同时通过 `BOTC_BluffRoleValid()` 与新增的 `BOTC_RoleAllowedOnBoard(b, r)`（官方 / 自定义 / DLC 剧本各用自己的区间），并保持原有黑名单（无神论者 83、酒鬼 14、疯子 38、悟道者 118、戏子（改）169、书生 152、国王 104）、认知偏差排除与去重；无神论者局不再放行在场角色，任何情况下都不会拿在场角色或剧本池外角色凑数。恶魔、疯子、告密者、手动面板与首夜弹窗仍共用这一个函数。
- 【不在场身份 · 空位处理】新增 `BOTC_BluffPickCount()` / `BOTC_BluffPickReady()`（至少 1 个即可发送），`BOTC_BluffSlotWrite()` 把 0 渲染成空白图标与空名字，`BOTC_BluffRoleNames()` 跳过空位（不再出现连续逗号，也不会越界读 `g_roleName[-1]`），`BOTC_BluffGiveTo()` 接受部分空位且一个有效身份都没有时不发空面板，并在不足 3 个时私聊说明；`BOTC_BluffSendAt()`、`BOTC_BluffSendStart()`、`BOTC_BluffSendToDemons()`、`BOTC_BluffSendToAllMinions()`、`BOTC_BluffSendToAllLunatics()`、`BOTC_BluffAskSend()`、`BOTC_SpecBluffSend()`、`BOTC_MBluffSend()` 的「必须选满 3 个」判断统一改为「至少 1 个」，提示文案同步调整。
- 【文档与测试】`docs/agents/game-flow.md`、`docs/agents/roles.md` 更新抽取顺序与空位口径；新增 `tools/tests/test_bluff_roll.py` 与测试用 Galaxy 片段解释器 `tools/tests/galaxy_lite.py`，直接执行脚本里的 `BOTC_BluffRoll()` 覆盖镇民足够、外来者补齐、补完留空、绝不选在场角色、绝不选池外角色、自定义 / DLC 剧本、去重与黑名单，并对留空后的显示 / 拼接 / 发送做结构断言。
- 【提名次数用完 · 公聊提醒】当日提名次数用尽（`g_nomDayCount >= BOTC_NomDayMax()`）时，新增 `BOTC_NomFullNotice()` 向全体玩家公聊播报「【提名阶段】今日提名次数已用完，不能再发起提名。」，走与其它阶段公告相同的 `BOTC_PubAnnounce()`（公聊 + 字幕 + 公告日志）。触发点是最后一次成功提名的计数处（`BOTC_NomPick()`），并在 `BOTC_NomWant()` / `BOTC_NomPick()` 的上限兜底和再次进入提名环节（`BOTC_NomOpen()`）时复用同一判定；`g_nomFullSaid` 保证同一天重复点击、重复判定只发一次，`BOTC_NomReset()` 跨天 / 入夜 / 新局与 `g_nomDayCount` 一起清回，次日再次用尽还会再发。补 `tools/tests/test_nomination_notice.py` 覆盖用尽发一次、当天不重复、次日重置后可再发及调用点 / 重置接线。

### 角色与机制
- 【官方实验性角色 · 只接文字】新增 `179` 公主（Princess，镇民·善良）、`180` 亡魂（Wraith，爪牙·邪恶）、`181` 暴乱（Riot，恶魔·邪恶）：只写 `g_roleName` / `g_roleTeam` / `g_roleAlign`、能力总表 `g_tipAbility[179..181]` 与详情页 `g_tipLine[21228..21334]` + `g_tipRoleAt/N[179..181]`，文本取钟楼百科「角色能力 / 角色简介 / 范例 / 运作方式 / 提示标记 / 规则细节 / 角色信息」原文。为放下三份详情页，`g_tipAbility` / `g_tipAbilityC` / `g_tipAbilityCDone` 与 `g_tipP1At` … `g_tipAdvN` 统一由 `179` 扩到 `182`（覆盖 `0..181`），其余取值与现有角色不变。本轮**没有**写 `g_roleTag` / `g_roleTargets` / `g_roleAct`，也没有接入固定板子 `g_boardRole`、Rs 随机配板、全员追忆、夜序表、token、相克 `g_jinxText` 与身份 / 夜序图标（`botc_role179..181.dds`、`botc_night179..181.dds` 尚未入库），能力逻辑全部待实现；`roles/role_179_princess.json`、`role_180_wraith.json`、`role_181_riot.json` 按此口径只写元数据、wiki 原文与待实现清单。同步 `docs/wiki/BOTC角色页索引.md`（三行索引 / 规格 / 能力类别与状态汇总）、`docs/agents/role-index.md`（`179..181` 区间、详情页数组长度 `182`）、`docs/agents/roles.md`（只接文字的接入口径）与 `AGENTS.md` 统计行。
- 【圣洁之魂（89）· 初始邪恶基线改为固定公式】`g_startEvilN` 不再按座位真实阵营统计：首夜 `BOTC_GameStartGo()` 采样时改由新增的 `BOTC_HolySoulBaseEvil()` 计算——默认 3；场上有真实身份为赏金猎人（90，含认知偏差还原后的真身）的座位 +1；恶魔真身为堤丰之首（111）+1；两者同时存在为 3+1+1=5。`g_startEvil[]` 只保留开局名单快照，不再参与计数；复活 / 改身份 / 换座不重算，新局重置后下一次开局重新采样。`BOTC_HolySoulBlocks()` 上限仍是「基线 + 1」，已经是邪恶的座位不占新增名额；107「禁止邪恶」标记的放置 / 移除按新基线同步。配板检测 `BOTC_StartCompCheck()` 第 ⑯ 条未改（仍按 `g_mcTab[n] + 1`、圣洁之魂在场再 +1，不读基线，也不计赏金猎人转邪的镇民，堤丰之首局本就跳过），两套口径不同已在代码注释与 `docs/agents/game-flow.md` 说明。`roles/role_089_spirit_of_ivory.json` 补 107「禁止邪恶」token、基线公式与验收项，新增 `tools/tests/test_holy_soul_base_evil.py` 覆盖默认 3、赏金猎人 +1、堤丰之首 +1、两者同时 +2、上限 = 基线 + 1 与圣洁之魂不在场不拦截。
- 【圣洁之魂（89）· 配板检测 ⑯ 与基线完全统一】`BOTC_StartCompCheck()` 第 ⑯ 条不再叠加 `g_mcTab[n] + 1` 旧表：圣洁之魂在板（`g_legacyOn[89]`）时上限改由新增的 `BOTC_CompEvilCap()` 返回 `BOTC_HolySoulBaseEvil() + 1`，当前邪恶人数由新增的 `BOTC_CompEvilNow()` 按 `BOTC_SeatAlign() == 1` 实时统计（含赏金猎人 token 15 转邪的镇民、认知偏差还原后的真身，不再只看 `demonN + mn`），与 `BOTC_HolySoulBlocks()` / `BOTC_EvilTotalAll()` 完全同一口径；圣洁之魂不在板时两个 helper 分别回落到 `g_mcTab[n] + 1` 和调用方传入的 `demonN + mn`，旧行为不变。报错文案仍是「邪恶角色人数超出配比（最多 X 名，当前 Y 名）；」，跳过条件（自定义剧本 / 全员追忆 / 无神论者 / 军团 / 堤丰之首 / 卡扎力 / 利维坦 / 魔术师）不变。影响：座位上限为 12，本图没有 13 人以上「标准 5 邪恶」的板；但上限固定为 4（基线 3）后，含 5 名邪恶身份的 12 人局或手动超配板会被拦下，需说书人调整配板或拆掉圣洁之魂，属按统一口径收紧、未自行放宽。
- 【获得能力 · 夜序等同复活归类】第二夜及以后才获得的新能力不再沿用首夜位次，统一走 `BOTC_RestoredOrderOf()` 那套分类：信息位（洗衣妇 / 贵族 / 提线木偶 / 镜像双子 / 寡妇 / 落难少女 / 祖母等）走信息位锚点 94 或爪牙主动锚点 30，C 组（灵言师 85 / 牙噶巴卜 133 / 狐媚娘 153）走各自其他夜的特殊占位、当晚仍按首夜能力触发，「每个夜晚 / 每个夜晚*」角色走自己的其他夜位次（小怪宝 112 → 59、利维坦 127 → 123；堤丰之首 111 仍不自动唤醒）。真正的第 1 夜保持原样：仍按首夜表，首夜没有位次（`BOTC_NoFirstOf <= 0`）就不唤醒，刺客 / 教授这类 `act == 6` 的「夜晚*」能力不再回落到其他夜位次顶替（中毒 / 醉酒哲学家的假能力同口径）。接入点：借来能力统一在 `BOTC_GrantNightOrder()`（哲学家 / 食人族 / 变脸师 / 小精灵 / 炼金术士 / 姑获鸟 / 瘟疫医生相克 / 说书人赋予共用），痢蛭选宿主仍保留 39 位优先；中毒 / 醉酒哲学家的假能力在 `BOTC_NightOrderOf()` 的 `g_philoLostRole` 分支同口径；中途获得祖母改走信息锚点 94（不再回落到 80）。新增 `BOTC_SetSeatFirstNightNow()` 统一「首个夜晚」记账（夜晚记当前夜、白天记下一夜），说书人白天改身份 / 自定义角色 / 理发师 / 麻脸巫婆等路径都改用它，避免首夜停在已经过去的夜数导致第二夜以后漏醒。
- 【获得能力 · 首夜能力当夜触发 / 不重复唤醒】获得当夜 `BOTC_ActingIsFirstNight()` 仍为真（借来能力由 `g_grantActing` + `g_grantFirstNight` 判定），首夜专属能力在获得当夜照常触发；`g_grantDoneNight` / `g_autoWoke` 保证同一夜只唤醒一次，`BOTC_NightOrderOf()` 里位次已过时不强行补醒，未过时复位 `g_autoWoke` 继续排队。
- 【数学家（50）· 自动统计停用，改回说书人手动处理】新增总开关 `BOTC_MalfAutoOn()`（默认返回 false），以后恢复自动统计只改这一处。关闭时：`BOTC_MalfMark` / `BOTC_MalfNote` / `BOTC_MalfLunCheck` 不再自动给 86 号「未正常生效（数学家）」token 打标，也不再发「记一格」回执；`BOTC_MiAnswerNum()` 对数学家返回空串，`BOTC_ManInfoOpen()` 的标题与提示行明确写「自动统计已停用，请手动清点填写」，面板不预填也不另发建议数字，避免说书人把 0 当成真实数字；`BOTC_ManInfoOk()` 不再用 `BOTC_TrueNumAns(50)` 自动核对说书人填的数字。说书人手动点 token 仍走 `BOTC_TokToggleAt()`，不受影响；其他数字题角色与天亮清理 86 号 token 的逻辑不变。补 `tools/tests/test_mathematician_auto_off.py` 覆盖开关默认关闭、四个自动入口、手动 token 与其他角色核对不受影响。
- 【认知偏差整包 · 纳入隐士 179】`BOTC_CogTokOf()` 增加 `174 → 179`，理发师交换（`BOTC_BarberSwap()`）以及共用它的另一条换身份路径现在会把隐士的「以为的角色」+「是隐士」179 一起搬到对面；`BOTC_PutCogCover()` 在 `tok == 179` 时同步写回 `g_hermitSeat` / `g_hermitBelieveRole`，`BOTC_SetSeatRole()` 已按旧身份离场清掉的记录不会让玩家看到「隐士」本体。`BOTC_PlayerRoleView()`、`BOTC_SeatTrueRole()` 口径不变。
- 【手动配板 · 酒鬼 8 / 悟道者 140 补齐】`BOTC_RsApply()` 在提线木偶同步之后按随机配板（`BOTC_Deal()`）的口径补认知偏差：酒鬼（14）抽一张剧本内未发出的镇民当「以为的角色」并打「是酒鬼」8，悟道者（118）抽一张剧本内未发出的外来者并打「是悟道者」140；只用当前剧本 `g_boardRole` 取牌，避开 14 / 38 / 83 / 118 / 174、143..146 和已发给其他座位的身份（否则【游戏正式开始】的重复角色校验会报重复角色），已带对应 token 的座位不重掷、不重复打标，找不到牌时保留真实身份并私聊提示。
- 【是食人族 97 · 标注弃用】token 97 没有自动放置点，实际行为由 206「饱餐（食人族）」与 178「中毒（食人族）」承担；定义处（token 初始化）、换身份清理（`BOTC_SetSeatRole()`）与 `BOTC_CannRevert()` 补「已弃用，不再自动放置；仅保留兼容与手动使用」注释，槽位、`g_tokRole[97] = 74` 与读取逻辑保留给旧存档和手动使用，不删除。
- 【是隐士 179 · 显示名补齐】`g_tokName[179]` / `g_tokShort[179]` / `g_tokIcon[179]` / `g_tokRole[179] = 174` 按 8 是酒鬼 / 49 是疯子 / 118 是提线木偶 / 140 是悟道者 同组写法补登记；此前空名让 `BOTC_TokHidden` / `BOTC_IsHiddenTok` 把整枚 token 当空槽藏掉，魔典和圆桌都看不到。两处隐藏判定同时补「本局有隐士（在场或板上）就放行」，不再被固定板子过滤藏掉。
- 【小怪宝局判定】只有剧本角色池含小怪宝（112）且在场爪牙角色 = 当前人数表基础爪牙 +1（5–9 人 2 名、10–12 人 3 名）时才判定为小怪宝局并放行 0 恶魔开局：新增 `BOTC_LmMinionNeed()`（= `g_mcTab[g_seatN] + 1`）、`BOTC_LmMinionSlots()`（数阵营 2 的座位，手动摆到座位上的 112 / 照看者身上的 134 同样占一个爪牙位）、`BOTC_LmSetupOk()`（剧本含 112 且爪牙 = 基础爪牙 +1）与 `BOTC_LmStartErr()`（0 恶魔配板的说书人可读原因）。`BOTC_LmDetectNoDemon()` 不再把「0 恶魔 + 有爪牙」一律当小怪宝局，条件不足时只私聊原因；`BOTC_StartCompCheck()` 改为 `lmOn = BOTC_LmSetupOk()` 并新增「场上没有恶魔」校验，自定义剧本（板 7）也只保留这一条校验；随机配板抽到小怪宝时 `g_lmOn` 按「基础爪牙 + 恶魔那一格 = 基础爪牙 +1」预标记。召唤师（150）与无神论者（83）局的 0 恶魔不受影响。同步 `docs/agents/game-flow.md`、`docs/agents/regression.md` 与 `roles/role_112_lil_monsta.json`，补 `tools/tests/test_lm_setup.py`。

### Bug 修复
- 【哲学家（56）· 假能力改成状态驱动】中毒 / 醉酒时浪费掉的那次选择不再用 `g_philoLostSpent`「解除过一次就永久失效」记账（变量与 0.5 秒 tick 判定一并删除）。现在 `BOTC_NightOrderOf()` 与 `BOTC_WakeApply()` 每次按 `BOTC_SeatImpaired()` 现算：状态异常持续期间一直按所选善良角色的夜序被唤醒、面板照开、选择照记但效果不生效；解除后立即停止唤醒，之后再中毒 / 醉酒又重新按假角色行动。假能力只写 `g_philoLostRole` / `g_philoLostNight`，不写「是哲学家」70、不写 `g_philoRoleBy`、不改魔典身份，`BOTC_HasAbility()` 永远读不到，**不会追溯补发真实能力**；`BOTC_SetSeatRole()` 换身份时仍整套清空。
- 【失去能力 · 统一收口，不再只挡唤醒】新增 `BOTC_AbilityLost()` / `BOTC_SeatAbilityLost()` / `BOTC_ExoBlockedNow()`：token 224「失去能力」进入 `BOTC_HasAbility()`、`BOTC_AbilityWorksCore()`、`BOTC_SkillWorks()`、`BOTC_NightLimitUsed()` 与 `BOTC_SkillOpen()` 五个入口，被动、结算、限次与技能面板全部失效；一次性已用标记（侍臣 47 / 教授 44 / 刺客 45 / 女裁缝 68 / 巡山人 98 / 工程师 99 / 灵言师 104 / 解谜大师 130 / 鸩 145 / 守夜人 147 / 弄臣 46）与 `g_courtUsed` / `g_profUsed` / `g_assiUsed` / `g_foolUsed` 按角色精确匹配，技能面板不再打开、不能再次发动，且不会误伤同一座位借来的能力。一次性标记不放进 `BOTC_SkillWorks()` / `BOTC_AbilityWorks()` 的通行判定：教授、刺客、侍臣、女裁缝都是「先打标记再结算这一次」，放进去会把本次结算也判掉。驱魔人（25）点名用 `g_exoBlock` / `g_exoNight` / `g_nightNum` 只当夜拦截面板与唤醒，天亮、换夜、驱魔人离场自动解除，**不并入能力层**，以免误关痢蛭宿主中毒、普卡上一目标毒发、涡流 / 诺-达鲺的常驻光环。贞洁者 17 / 猎手 12 / 艺术家 69 / 渔夫 100 的「已用」标记在脚本里尚无读写点，本轮未纳入；蛊雕 219 只代表「本局改向机会已用」、本体每夜蛊毒仍要生效，梼杌 177 与传教士 125 打在目标身上并已由 `BOTC_SeatImpaired()` 处理，两者都不并入能力失效。
- 【炼金术士（95）× 间谍（18）/ 寡妇（75）· 相克口径留档】只补说明，不改代码：炼金术士由说书人从爪牙网格挑能力记在 `g_alcBorrowBy` 并打 token 123；间谍 / 寡妇按相克「本应获得时改为该角色一定在场」，面板直接隐藏这两个按钮，`BOTC_HasAbility()` 对 token 123 持有者的 18 / 75 强制返回假，`BOTC_BorrowedSpyWidow()` 再拦唤醒与发送魔典，其它爪牙能力不受影响。口径写进 `docs/agents/game-flow.md` 与 `roles/role_095_alchemist.json`。
- 【能力失效 · 回归测试】新增 `tools/tests/test_ability_lost.py`（14 条）：用 `galaxy_lite` 直接执行 `BOTC_AbilityLost()` / `BOTC_ExoBlockedNow()`，覆盖 token 224 对任意角色生效、11 个一次性已用 token 的角色隔离与 bool 记账、借能力标记（70 / 123 / 97 / 140）不算失效、驱魔人只当夜（换夜与归零后恢复），并对 `BOTC_HasAbility` / `BOTC_AbilityWorksCore` / `BOTC_SkillWorks` / `BOTC_NightLimitUsed` / `BOTC_SkillOpen` 的面板与被动接线、哲学家状态驱动与不补发真实能力做源码守卫。
- 【数学家（50）× 筑梦师（48）/ 守鸦人（8）/ 村夫（105）/ 引路人（156）/ 郎中（116）· 信息位真值核对补齐】筑梦师发出错误信息时，token 86 改记在**筑梦师本人**（`BOTC_MiDreamerSend()` 里 `BOTC_MalfNote(target,…)` → `BOTC_MalfNote(seat,…)`），不再记在被验目标。守鸦人在模式 42 发出角色时用 `BOTC_RegRoleOf()` 对照玩家选的目标；说书人先选角色、玩家后确认目标时，把角色暂存 `g_ravPickedRole`，在确认分支补核。村夫弹窗时把目标与登记阵营存进 `g_miTarget` / `g_miTargetAlign`（`BOTC_SeatRegAlign()`），答题真正发出时比对。引路人记住自动检测是否真的查到邪恶 token（`g_guideAutoHit`，不含相克补的「是」），只有硬证据为「有」而说书人发「否」时才记。郎中（116）的「与能力相关的词语」是多解自由文本，脚本没有唯一真值，不自动打标，改为能力失效时提醒说书人发完手动补一格。四个面板全局在 `BOTC_MiSeatFieldsReset()` 每题重置。补 `tools/tests/test_mathematician_malf_roles.py` 覆盖五个角色的打标对象 / 时机与重置。
- 【数学家（50）× 酒鬼（14）/ 提线木偶（93）· 「未正常生效」打标时机】`BOTC_WakeApply()` 原来在唤醒时就把 token 86 打在中毒 / 酒鬼身上，并且用 `|| BOTC_IsMarionette(q)` 对提线木偶无条件打标：信息位被唤醒但没发出信息也会计数，说书人给的是正确信息也会被记。现在新增 `BOTC_MalfInfoRole()` 列出信息位（首夜信息位 0/1/2/22、厨师 3、共情者 4、占卜师 5、送葬者 6、守鸦人 8、侍女 24、赌徒 27、钟表匠 47、筑梦师 48、数学家 50、卖花女孩 51、城镇公告员 52、神谕者 53、女裁缝 55、杂耍艺人 58、气球驾驶员 72、贵族 76、赏金猎人 90、将军 96、国王 104、村夫 105、解谜大师 109、郎中 116、骑士 122、女祭司 125、守夜人 128、牙噶巴卜 133、事务官 142、引路人 156、阴阳师 164、钦天监 165），唤醒时不再打标，改为说书人实际发出错误信息时由 `BOTC_MalfNote()` 记一格；效果位（要选人产生效果的角色）保留「唤醒即用了能力，失效就记一格」。酒鬼与提线木偶走同一条路径：被唤醒但没拿到信息不计数，收到错误信息当天只记一次，数学家本人仍不计入；`BOTC_MalfInfoRole` 同时接管原来散在条件里的 `24 / 50 / 55 / 27 / 128` 排除。补 `tools/tests/test_mathematician_malf.py` 覆盖唤醒不打标、错误答案打标、token 86 去重与天亮清除、名称与 `roles/role_050_mathematician.json` 一致。
- 【侍女（24）× 活尸】侍女选中的目标身上带「活尸」token（赶尸人 126 的 148 / 画皮 155 的 192）时，不再把这名玩家算作「因自身能力被唤醒」：新增 `BOTC_LiveCorpseTokOn()` 判这两枚 token，新增 `BOTC_MaidWokeOne()` 在读取 `g_wokeTonight[q]` 之前先对活尸提前返回 0；`BOTC_TrueNumAns()` 的侍女分支改为两名目标都走该函数，数学家（50）/ 引路人（156）的相克补偿同样被活尸排除。无论当夜有没有实际唤醒过他（手动唤醒、自动轮到他、或根本没醒），侍女应得的数字都不含这名活尸。`find_guard_order_regression_errors()` 新增三条长期防回归规则，`tools/tests/test_regression_checks.py` 补 `MaidLiveCorpseRegressionTests`。
- 【神谕者（53）× 活尸】神谕者的「死去的邪恶玩家数」把带活尸 token 的座位算作死人：`BOTC_SeatDead()` 对来源有效的活尸返回假，原口径会漏算；`BOTC_TrueNumAns()` 的神谕者分支补判 `BOTC_LiveCorpseTokOn(i)`，邪恶判定改用真实阵营 `BOTC_SeatAlign(i) == 1`（邪恶活尸计入、善良活尸不计入，原先只按角色队判会漏掉被转成邪恶的镇民 / 外来者）。没有活尸时口径不变。`find_guard_order_regression_errors()` 补一条长期防回归规则，`tools/tests/test_regression_checks.py` 补 `OracleLiveCorpseRegressionTests`。
- 【计数题与贤者 · 输入校验】（用户 2026-12-17）：厨师（3）、共情者（4）、钟表匠（47）、数学家（50）、神谕者（53）的夜序数字框改走新增的 `BOTC_NumCountText()`，只接受 0~12 的纯整数；空值、非数字（`StringToInt("abc")` 为 0）、负数、越界、空格 / 符号 / 前导零都留在面板提示重填，不再把空值静默返回、把 `abc` 当 0 发出、把 `n > 12` 静默改成 9。共情者（4）另按侍女（24）同结构补 0~2 上限，酿酒师（172）预写共情者信息同步拦截。贤者（59）新增 `BOTC_SageSeatCheck()` 校验两个座位：必须都填、互不相同、`g_seatOn` 为真（在场）、且不能是贤者自己；不限制存活，活死均可。不合格留在面板提示，不再静默发送或只发一名玩家。补 `tools/tests/test_number_input_validation.py`（16 条）与 `roles/role_003_chef.json`、`role_004_empath.json`、`role_047_clockmaker.json`、`role_050_mathematician.json`、`role_053_oracle.json`、`role_059_sage.json` 规格验收项；`docs/agents/game-flow.md` 与 `regression.md` 同步。

### 工具与文档
- 【文档 · Q宝（Qutler）明确不制作】`docs/wiki/BOTC角色页索引.md` 在 Q宝条目的「规格」列、状态汇总和「待核对」清单加注：Q宝能力与已接入的「管家」（Butler，索引 13）相同，属重复条目，明确忽略制作、不纳入后续角色实现计划；未新增角色 ID、角色规格，也未改脚本。

## 2026-12-16

### 界面与操作
- 【玩家情报统一入口】新增 `BOTC_InfoSend()` 与正文模板 `BOTC_InfoRoleLine()` / `BOTC_InfoSeatLine()` / `BOTC_InfoSeatRoleLine()` / `BOTC_InfoSeatPairLine()` / `BOTC_InfoSeatNumPairLine()` / `BOTC_InfoNumLine()` / `BOTC_InfoRoleChangeLine()` / `BOTC_InfoAlignLine()` / `BOTC_SeatNum()`：玩家私聊正文只在模板里拼，标签、`「」`、字幕与说书人回执统一在入口处理。原 179 处 `BOTC_PmInfo` 调用点按类别收敛，玩家可见文案保持原样（除下文标点 / 空格统一）。
- 【阵营转变 · 唯一模板】原 12 处逐字节相同的「你的阵营转变为邪恶 / 善良」硬编码和 2 处 `BOTC_AlignName` 拼接，统一改走 `BOTC_TellAlignChange()`；说书人回执仍保留各角色前缀（狐媚娘、莽夫、食人魔、赏金猎人、异教领袖、逆臣、政客等）。
- 【身份转变 · 三处收口】偃师交换身份从手拼「你的身份转变为：X」改为 `BOTC_InfoRoleChangeLine()`，与 `BOTC_ChangeRoleMsg()` 口径一致（多出的「为」去掉）；麻脸巫婆不再复制同一句字面量，改走同一模板并补说书人回执；舞蛇人告知从「A 变成了善良的 X（永久中毒）」改为「A 变成了善良的 X」，不再把「永久中毒」写进玩家文本（说书人回执仍保留）。
- 【座位与身份 · 句式收敛】「你得知 A 是 B」类信息共 12 处（暴风捕手、祖母、守夜人、镜像双子、蛊雕、假疯子、假国王、恶魔 / 疯子信息等）统一为 `你得知<座位>是<角色>。`，去掉中间多余空格并把蛊雕的「A 的角色是：B」并入同一句式；「你得知<座位>。」7 处统一补句末句号；店小二两处手算 `g_lab + g_nameNumShift` 改为 `BOTC_SeatNum()`；贵族三人名单补句末句号。
- 【数字信息 · 模板化】厨师 / 共情者 / 侍女 / 钟表匠 / 数学家 / 神谕者 / 杂耍艺人的「你得知 N」由 7 份重复字面量改为 `BOTC_InfoNumLine()`（含气球驾驶员兜底一处），说书人回执仍沿用原有聚合回执。
- 【灵言师 · 并入阵营转变模板】`BOTC_MezeResolve()` 的「【信息】你得知自己已转为邪恶。」改为调用 `BOTC_TellAlignChange()`，玩家看到的标签由「【信息】」变为「【结果】」，正文统一为「你的阵营转变为邪恶。」，与狐媚娘、莽夫等 14 处口径一致。
- 【说书人回执 · 补齐】寡妇伪造魔典、食人族获得能力、落难少女在场、天使三项追责、狂热者投票限制、麻脸巫婆改造、蛊雕飞行等原本只有玩家消息、说书人私聊无记录的调用点，统一补一条带角色前缀的回执；发给说书人本人的消息、自身选择回显（「你选择了 X」）与聚合回执（数字 / 疯子信息）按原样保留，不重复记录。`33 处`中 15 处本来就是把提示发给说书人（含 `-grim` 调试）、8 处由聚合回执覆盖（数字 / 恶魔信息 / 疯子信息）、2 处为自身选择回显、1 处原本就有回执，实际补齐的是 7 处玩家情报；另有 2 处（麻脸巫婆、蛊雕）随新模板自带回执。
- 【自定义剧本 · 配板上限扩到 6】自定义剧本（板 7）的外来者 / 爪牙 / 恶魔上限由 5 提到 6：`BOTC_CatCap()` 三类返回 6，总上限由 37 提到 40 并更新提示文案（14 镇民 + 6 外来者 + 6 爪牙 + 6 恶魔 + 4 传奇 + 4 奇遇），右侧已选槽位 `BOTC_CustomSlotBase()` / `BOTC_CustomSlotMax()` 与行 / 列换算同步扩到 42 格（`g_cSelIcon` / `g_cSelIconImg` / `g_cSelName` 长度 42，渲染、建控件、点击与取消四处循环同步），标题「已选 X / N」改用 `BOTC_CatPickedAll()` 并显示 40。分类按钮计数（外来者 3/6 一类）与超额提示由 `BOTC_CatCap()` 自动跟随；总人数仍按座位自动统计，随机配板、手动配板与 `BOTC_CustomStart()` 组板（上限 128）不受影响，选满上限仍可正常开局。
- 【添加 token 弹窗 · 底部按钮重排】底部改成一排 9 个按钮，从左到右依次是全部、镇民、外来者、爪牙、恶魔、其他、已标记、清除全部、关闭：删掉原来的「常用」筛选按钮（筛选默认停在「全部」），顶部的【关闭】移到底部最末位，右上角不再保留按钮、占位或透明热区。九项宽度不再逐个写坐标，由 `BOTC_BuildTok()` 按弹窗宽 1320、左右各 14 的边距和按钮间 8 像素间隔统一算出（每格 136、起点 16、行高 36、底部 y = 562），文字不截断、点击区不重叠，也不压到翻页行和底边；「外来」按钮同时改名为「外来者」。格号到筛选值的映射统一由新增的 `BOTC_TokTabFilter()` 提供，建面板、`BOTC_TokClick()` 点击分发和 `BOTC_TokRender()` 选中态刷新共用，各按钮原有筛选 / 清除 / 关闭行为不变。
- 【局内单人测试模式 · P0/P1】测试局（人数不足自动补出假座位）里，说书人工具新增【测试模式】开关与【代理座位】按钮，正常多人局不显示、行为不变。P0：假座位本该收到的玩家情报统一经 `BOTC_InfoSeat()` / `BOTC_TestSeatSink()` 以【测试·座位N】镜像进说书人私聊（写入 `g_pmLog`，赛后复盘可见）；P1：`g_proxySeat` 记录代理格，`BOTC_SeatGroup()` / `BOTC_SeatPid()` 把面板与提示转给说书人，`BOTC_SkillPickerForPlayer()` 在点魔典目标时识别代理格并按该座位结算，收回唤醒 / 天亮 / 新局清空。测试入口不复用 `BOTC_DevPlayer`。限制：间谍（18）/ 寡妇（75）的专用魔典展示面板未纳入代理，仍按物理玩家号显示。
- 【文档 · 局内单人测试模式方案】新增 `docs/agents/test-mode-plan.md`，收录 P0 情报镜像、P1 代理面板、P2 预设与快速开局、P3 明确不做项以及本地测试链路与验收方式，作为后续分期开发依据。

### 角色与机制
- 【板号规则 · 终版三区间】板号改为 `1–50` 官方剧本、`51–100` 半原创角色 DLC、`101–150` 完全原创角色 DLC，三个区间连续，最大板号 `150`；18 为历史遗留号已废弃。`BOTC_BoardValid()` = 区间内且不等于 18，`BOTC_BoardMax()` = 150，分类用 `BOTC_BoardIsOfficial()` / `BOTC_BoardIsHalfDlc()` / `BOTC_BoardIsFullDlc()` / `BOTC_BoardIsDlc()`，删除 `BOTC_BoardCount()` 与中间的槽位映射、拆表方案。所有依赖板号的路径改按 `BOTC_BoardValid()` 判断：12 条「当前板子角色池」路径（`BOTC_NightOrderRender`、`BOTC_KeyInPlay`、`BOTC_FakeRandomMarks`、`BOTC_GridPlan` / `BOTC_GridBuildCat`、`BOTC_RsRandomSyncOutsiders`、`BOTC_ManInfoDreamer`、`BOTC_TestHag`、`BOTC_HasCustomRoleOnBoard` / `BOTC_BoardHasCustomRole`、`BOTC_BoardHasRole`、`BOTC_BluffRoll`）与 `BOTC_LegacyApply` 统一改判 `!BOTC_BoardValid(b)`；`g_board < 1`（未选板）仍按 1 号板兜底，原版板行为不变。原三处「给所有内置剧本挂 173 / 177 / 178」的 `i <= 18` 循环合并为 `BOTC_BoardLegacyAddAll()`，按 1–150 覆盖（跳过自定义 7 与废弃的 18）。
- 【角色表 · 单表容量避 65536】曾试过按板号直接索引到 `[76800]`，超过 Galaxy 单数组 65536 上限（2026-11-26 同款事故：超限数组被 16 位截断，`BOTC_Init` 报数组越界、所有自定义按钮不出现）。终版三区间连续，恢复单表直接按板号索引：`g_boardRole[38656]`（151 板 × 256）、`g_boardRoleN[151]`、`g_boardLegacy[1208]`（151 × 8）、`g_boardLegacyN[151]`，全部 < 65536；拆表与槽位辅助函数均已删除。
- 【101 号板 · 迁移与兼容】「西西里街」由旧 18 → 临时 200 → 终版 101：`g_boardRoleN[101] = 0` / `g_boardLegacyN[101] = 0` 占位接管，18 与 200 两处旧号不再有任何数据；`BOTC_BoardName` / `BOTC_BoardPlayerDiff` / `BOTC_BoardTellerDiff` / `BOTC_BoardPic` / `BOTC_BoardAtSlot`（DLC 页 slot 0）全部改到 101。兼容：`BOTC_BoardRemapLegacy()` 把旧 18 与旧 200 都映射到 101，接在 `BOTC_BoardSelect` / `BOTC_BoardPick` / `BOTC_BoardStartGo` / `BOTC_TestBoardAt` 入口（当前 Bank 未持久化板号，因此只对旧存档 / 旧参数生效）。闸门：`BOTC_ClickDo` 与 `-board` 命令用 `BOTC_BoardIsDlc()` 拦截并提示，`BOTC_BoardSelect` / `BOTC_BoardPick` 不放行 DLC 板，角色清单接入后按同一处放开。
- 【西西里街 · 板名与封面】剧本名由「西西里村」改为「西西里街」，同步脚本注释、选板页显示与专题文档；封面由占位改为用户提供的 256×256 图标，按既有规格转成 `assets/game/botc_board_xili.dds`（512×512 DXT5、单 mip、262272 字节，与 `botc_board_qsx` 等现有封面一致），原图存 `assets/source/board_200_xili.png`，由 build 递归注入。
- 【检查规则 · 单数组 65536 上限】`find_array_capacity_errors()` 新增「数组声明长度 >= 65536 直接报错」（含 `int[N] name` 与 `name type[N]` 两种声明），把这类只能靠实机发现的问题提前到 `check` 阶段；补两个单测（65536 报错、65535 通过）。
- 【角色 ID 区间 · 三段划分】内置角色（官方 + 华灯初上 + 山雨欲来，含旅行者 / 传奇 / 奇遇）保持 `0–300`（0 基，0=洗衣妇…178=革命者不重排）；玩家自定义角色由 `1000..1199` 改为 `301–500`；原创 DLC 角色使用 `501–1000`。新增常量 `c_roleBuiltinMin/Max`、`c_roleCustomMin/Max`、`c_roleDlcMin/Max`、`c_roleIdMax` 与判定函数 `BOTC_RoleIsBuiltin()` / `BOTC_RoleIsCustom()` / `BOTC_RoleIsDlc()` / `BOTC_RoleIdValid()` / `BOTC_RoleIdFromLegacy()`；全脚本约 200 处 `role > 174 && role < 1000 || role > 1199`、`1000..1199` 判定统一改走这些 helper，行为语义保持（175..178 传奇 / 奇遇仍不进普通能力面板）。
- 【角色 ID · 旧存档迁移】自定义角色 Bank 键名由「槽位号 0..199」改为「角色 ID」，`BOTC_CRolesLoadBank()` 新键优先、旧键兜底（`n0..n199` → 角色 `301..500`），读完即删旧键并在末尾重存，原有自定义角色与图标 / 能力文本 / 配板修正一条不丢；自定义剧本 `custom{1..12}` 的 `r{i}` 与强制入场角色 ID 也走 `BOTC_RoleIdFromLegacy()` 迁移。空槽同时清理新键与旧键，避免幽灵角色复活。
- 【角色 ID · 数组扩容】角色索引相关数组统一扩到 1001（`g_roleName`、`g_roleTeam`、`g_roleAlign`、`g_roleTag`、`g_roleAct`、`g_roleTargets`、`g_roleInfoClass`、`g_roleDeathTok`、`g_legacyOn`、`g_csel`、`g_cRole*`、`g_noAllFirst` / `g_noAllOther`、`g_rsPick`、`g_bfA` / `g_bfB`、`g_scrUsed` 等），二维展开表 `g_cAdjTeam` / `g_cAdjDelta` = 6006、`g_cForce` = 8008，全部 < 65536；夜序清零跳过自定义区间 `301..500`（由 Bank 读入），只清 `0..300` 与 `501..1000`。
- 【剧本角色池 · 区间校验】新增 `BOTC_RoleAllowedOnBoard(b, r)`：官方剧本 1–50 只用 `0..300`，自定义剧本 7 可用 `0..500`，DLC 51–150 只用 `0..300` + `501..1000`（禁止 `301..500`）；`BOTC_CustomStart()` 组板时按此过滤，`BOTC_BoardPoolAudit()` 在 `BOTC_BoardStartGo()` 发牌前逐板逐角色审计，越界即私聊说书人并拒绝开局。补 `tools/tests/test_role_id_ranges.py`：三区间放行 / 拒绝矩阵、旧 `1000..1199` Bank 与自定义剧本迁移、数组容量、板池数据逐条核对、审计接线。
- 【认知偏差 token · 校验时机收敛】「是酒鬼 / 是疯子 / 是提线木偶 / 是悟道者」四类标记的放置检测（不允许复数、认知身份必须是对应阵营）抽成 `BOTC_CogTokenPlaceErr()`，只在点【游戏正式开始】的 `BOTC_StartCompCheck()` 里调用一次；随机配板（`BOTC_Deal`）、手动配板（`BOTC_RsApply`）与确认发放都不再做这项检测，同一个问题不会再在配板阶段被拦下、也不会在开局重复弹两次。补单测 `test_cognitive_token_placement_checked_only_at_game_start` 锁定唯一触发点。
- 【恶魔信息 / 提线木偶 · 拆成两次唤醒】首夜邪恶信息链 `BOTC_AutoWakeEvilStep()` 的 `g_evilStep == 3`（第 17 位恶魔信息）原来在发完恶魔情报与互认（`BOTC_SendFirstNightDemonInfo()` + `BOTC_ActorRecognize()`）后直接 `continue`，会在同一次【唤醒下一个】里顺手把第 19 位的提线木偶信息也发出去；现在改为 `BOTC_WakeRender()` + `return true` 单独占一次唤醒，提线木偶留到下一次由 `g_evilStep == 4` 按自己的第 19 位处理，两者不再同时弹窗、恶魔也无法再从收到消息的间隔里看出谁是提线木偶。


- 【红唇女郎 · 继承自定义恶魔】自定义剧本里恶魔为自定义角色（`301..500`）或原创 DLC 角色（`501..1000`）时，死亡后红唇女郎（19）接刀会被错误改写成小恶魔（21）。原因是三处死亡记录点（`BOTC_MarkDeadPlainCore()`、`BOTC_MarkDeathRowTokCore()`、`BOTC_DemonGoneCheck()`）用 `hook/r2/r <= 172` 过滤，自定义恶魔记不进 `g_demonKind`；`BOTC_PromoteTo()` 又用 `g_demonKind > 172` 判非法并回退 `21`。现在三处统一改为 `BOTC_RoleIdValid() && BOTC_RoleTeam() == 3`（覆盖 `0..1000`），接位者继承死亡恶魔的真实角色 ID（阵营、行动类型、目标数、夜序、专属 token 一并跟随）；只有真正没记录到合法恶魔时才回退小恶魔。`BOTC_ScarletPromote()` 本身没有写死角色，接刀仍走 `BOTC_PromoteTo(sw)`。
- 【身份转变通知 · 自定义角色】`BOTC_ChangeRoleMsg()` 旧守卫 `role > 174` 会让自定义角色的身份转变整段静默（红唇继承、传位、说书人改身份都不通知当事人），改为按 `BOTC_RoleIdValid()` 放行 `0..1000`。
- 【角色名渲染 · 自定义角色】`BOTC_RoleHtml()` 旧守卫 `r > 173` 直接返回空串，自定义角色在私聊 / 频道的彩色角色名消失；`BOTC_RoleEffInPlay()`、`BOTC_RoleCogSeenInPlay()` 也把自定义角色永久判成「不在场」，导致被动 token 与认知覆盖检查漏判。两处通用入口改按 `BOTC_RoleIdValid()` 放行，`BOTC_RoleHtml()` 保留 `174..300` 非角色槽位返回空串。
- 【夜序 · 疯子自认自定义恶魔】`BOTC_NightOrderOf()` 里疯子按「自认恶魔」提前唤醒的分支只认 `<= 172`，自认自定义恶魔时不再提前；`BOTC_SetSeatRole()` 中途把玩家变成自定义角色时也不会补首夜唤醒。两处改为 `BOTC_RoleIdValid()`。
- 【测试工具 · 自定义角色】`BOTC_TestSelfRole()`（说书人那一格试身份）和 `BOTC_TestHag()`（默认取板子第一只恶魔）不再把自定义角色当成非法值；`g_roleTargets` 读取前保留 `<= 178` 判断（目标数数据只定义在内置角色上）。
- 【暴风捕手保护对象 · 自定义角色读档】`BOTC_SpecStormPick()` 早已允许选自定义角色，但 `BOTC_CustomBankApply()` 读 `storm` 键、`BOTC_CustomValidateReady()` 校验和开局同步仍用 `<= 172`，自定义保护角色存得进、读不回。三处改为 `BOTC_RoleIdValid()`，旧存档的 `1000..1199` 走 `BOTC_RoleIdFromLegacy()` 迁移到 `301..500`。
- 【核对结论】角色 ID 区间重构后玩家自定义角色是 `301..500`（200 个槽位），原创 DLC 角色是 `501..1000`，角色索引表统一 1001 长；自定义剧本 Bank 最多读入 `128` 个。`g_roleKey` / `g_nightOrderFirst` / `g_nightOrder`（`176`）、`g_tip*`（`179`）仍只覆盖内置角色，读取前必须判范围。逐表上限见 [docs/agents/role-index.md](docs/agents/role-index.md)。
- 【书生（152）/ 国王（104）/ 落难少女（82）· 恶魔与爪牙的「在场」同步】书生自己的第 70 位保持原样（恶魔猜中书生后的额外死亡选择 / 疯子询问都在那条路径上），第 30 位新增独立补发 `BOTC_PedantTellStep()`：给「还没得知书生在场」的恶魔发通知，`g_pedantKnown` 去重，全部已知则不占位；同时停掉 `BOTC_PedantSyncState()` 的即时发送，夜里中途新出现的恶魔统一等本夜第 30 位（已过则次日）。落难少女同理：删除中途变成爪牙时的即时补发 `BOTC_DamselTellSeat()`，统一由第 30 位的 `BOTC_DamselRenotifyStep()` 处理，首夜正常的爪牙信息那一步不动。国王新增按座位的 `g_kingKnown`（int，换座位随人对调、新局清零），只记录「恶魔被告知过的真国王座位」：首夜第 18 位 `BOTC_KingAnnounce()` 发真身时同步记录，第 30 位 `BOTC_KingTellStep()` 在真国王出现 / 换座位（记录不同）时给还没同步的恶魔补发并更新；国王不在场或能力不正常时保持静默——不发信息、不写任何记录，之后真国王出现仍能补发。疯子假国王只走 `kind == 21` 那条线，恶魔路径完全不读取假座位。
### 新功能
- 【疯子（38）· 自认痢蛭时选自己当宿主】与真痢蛭共用同一套说书人二次确认：新增判定 `BOTC_LeechHostPickNow()`（真痢蛭 = 首夜 / 中途被创造首次；疯子自认痢蛭 = 首夜），拦截点前移到 `BOTC_SkillConfirmCore` 所有副作用之前，确认后置一次性 `g_lleechAskPass` 重入原流程（真痢蛭落到 `BOTC_LleechSetHost()`，疯子仍只打「被选择（疯子）」并告知真恶魔，不写 `120` / `122`）；拒绝不写任何标记、不消耗这一次选择，`BOTC_SkillOpen()` 重新打开面板让他再选。发给真恶魔的信息格式与自认普卡时完全一致，不会额外泄露自认身份。
- 【痢蛭（100）· 把自己选为宿主 → 说书人二次确认】首个夜晚（以及中途被创造后首次选宿主）痢蛭如果把自己选成宿主，不再直接生效：新增居中确认框（`BOTC_BuildLleechSelfAsk()` / `BOTC_LleechSelfAskOpen()`），确认 = 按现有流程设置宿主（`BOTC_LleechSetHost()`，和选别人走同一条路径），拒绝 = 不写 `120` / `122` / `g_lleechHost`、不消耗这一夜的选择，由 `BOTC_SkillOpen()` 重新打开技能面板让他再选（仍可选自己、仍会再确认）。待确认状态只有 `g_lleechAskP` 一处，第二局、切阶段 / 中途取消、换座取消、换座结算与换说书人都会由 `BOTC_LleechSelfAskClose()` 清掉；等确认期间他死亡 / 换身份 / 换座 / 失去能力时按拒绝处理，不留下宿主记录。

### Bug 修复
- 【选板页 · 西西里街封面只显示一部分】选板页封面控件 `g_boardPic` 固定 256×256 且创建时 `tiled = true`（贴图按原始像素平铺、不缩放），而 `assets/game/botc_board_xili.dds` 做成了 512×512 DXT5，放进 256×256 控件只露出左上四分之一。现按兄弟封面规格重做为 256×256 未压缩 BGRA（128 字节标准头、单 mip、262272 字节），由 256×256 源图 `assets/source/board_200_xili.png` 1:1 转换（解码回比与原图逐字节一致，未缩放、未裁图）；`tools/tests/test_board_numbering.py` 的封面断言由 512×512 DXT5 改为 256×256 BGRA，`docs/agents/ui-and-sessions.md` 补记封面规格与控件取图方式。
- 【复活 · 夜序归类】`BOTC_NightOrderOf()` 原来只要座位「首夜」被重算（复活后 `g_seatFirstNight > 1`）就一律插回首夜位次；新增 `BOTC_RestoredOrderOf()` 按角色分流：① 每夜行动类与特殊占位角色直接用自己的其他夜晚位次——共情者（4）、占卜师（5）、管家（13）、筑梦师（48）、气球驾驶员（72）、郎中（116）、间谍（18）、侍女（24）、数学家（50）、哲学家（56）、水手（23）、投毒者（17）、侍臣（29）、疯子（38）、魔鬼代言人（40）、普卡（44）、舞蛇人（49）、女裁缝（55）、女巫（65）、洗脑师（66）、巡山人（77）、工程师（78）、将军（96）、痢蛭（100）、恐惧之灵（102）、传教士（103）、国王（104）、村夫（105）、女祭司（125）、守夜人（128）、卡扎力（135）、鹰身女妖（139）、街头风琴手（140）、熊孩子（151）、引路人（156）、掮客（159）、蛊雕（162）、典狱长（163）、酿酒师（172）、小怪宝（112）、利维坦（127），以及灵言师（85→34）、牙噶巴卜（133→60）、狐媚娘（153→35）这三个特殊占位（当晚仍按首夜能力处理）；② 首夜信息位与功能位改用自定义「信息类 · 其他夜」锚点 `g_infoPhaseAnchorOther`（94，共情者之前）——洗衣妇（0）、图书管理员（1）、调查员（2）、厨师（3）、祖母（22）、钟表匠（47）、贵族（76）、小精灵（91）、骑士（122）、事务官（142）、阴阳师（164）、钦天监（165）、食人魔（148）、修行者（114）、店小二（115）；③ 镜像双子（64）、寡妇（75）、提线木偶（93）、落难少女（82）改用自定义「爪牙主动功能」锚点 `g_minionActAnchorOther`（30，女巫之后、洗脑师之前）：镜像双子照常弹配对面板；落难少女改为**每晚**在第 30 位检查，只要场上还有没得知「落难少女在场」的爪牙就当晚补发，全部已知则不占这个位次、不打开她的面板；通知对象排除军团（94）与提线木偶，沿用按物理玩家的 `g_damselTold` 去重（新增 `BOTC_DamselTellTarget()` 统一判定，`BOTC_DamselUntoldMinions()` 数人、`BOTC_DamselRenotify()` 复用 `BOTC_DamselDealInfo()` 发送，自动流程由 `BOTC_DamselRenotifyStep()` 在这个位次占一步，手动唤醒由 `BOTC_WakeApply()` 兜底），入夜提示另给一行说明；④ 堤丰之首（111）在 `BOTC_NightOrderOf()` 入口一律返回 0，首夜与其他夜晚都不再自动唤醒、入夜提示与【唤醒下一个】都不再列出，需要动作时由说书人手动唤醒。后天获得祖母的既有分支（`g_nanaGainNight == g_nightNum`）仍排在复活归类之前；游戏真正的首夜（`g_seatFirstNight == 1`）仍走首夜表。补 `MergeRegressionTests.test_restored_night_order_skips_first_night_slot`。
- 【痢蛭（100）· 宿主离场不结算】宿主在主动退出 / 掉线 / 被投票踢出（蓝叉）时，`BOTC_MarkDeadLeave()` 只打蓝叉、不触发任何“死亡时”能力，`BOTC_LleechHostCheck()` 也跟着被跳过 → 宿主已经离场，痢蛭却一直活着。现在 `BOTC_MarkDeadLeave()` 在恢复 `g_leftMark` 之后补一次 `BOTC_LleechHostCheck()`：宿主离场按宿主死亡结算，痢蛭这一下走正常死亡（红叉），不会被当成一起离场；宿主当时中毒 / 醉酒仍按规则放过，`120` 留在死者身上，恢复后由 `BOTC_LleechRecoverCheck()` 判死。
- 【痢蛭（100）· 免死标记残留挡死】`122`“不会死亡（痢蛭）”原来只在宿主死亡 / 恢复结算时手工撤掉，痢蛭自己中毒 / 醉酒期间这枚标记仍然亮着，炸弹人引爆的 `BOTC_BoomHasImmuneToken()` 又直接读这枚标记 → 本该被炸死的痢蛭被错误保下。现在新增 `BOTC_LleechSync()`（跟水手 26 同一口径）按 `BOTC_LleechImmune()` 现算同步 `122`，挂在 `BOTC_SeatStateSync()` 以及各处醉酒 / 中毒变化点（处决死亡、复活、大限将至、寡妇下毒 / 解毒、天亮、黄昏、开局）；`BOTC_BoomHasImmuneToken()` 也改成直接问 `BOTC_LleechImmune()`，不再读残留标记。
- 【痢蛭（100）· 规则核对】其余三条与源码一致，本次只补回归覆盖：痢蛭中毒 / 醉酒时宿主身上的 `120` 由 `BOTC_LleechPoisonOn()` 判为无效（宿主恢复健康）；宿主在痢蛭中毒 / 醉酒期间死亡时 `BOTC_LleechHostCheck()` 按 `BOTC_AbilityWorks(i, 100)` 放过他，`BOTC_LleechRecoverCheck()` 在 0.5 秒 tick 里等他恢复后立即打红叉并补 `BOTC_CheckWin()`；宿主自己的中毒 / 醉酒不进入痢蛭的任何判定。
- 【疯子（38）· 自认痢蛭的首夜信息】核对确认不需要改代码：`BOTC_SkillConfirmCore()` 的疯子分支排在所有角色分支之前，自认痢蛭时首夜选宿主也走同一条 `BOTC_LunPickQueue()` / `BOTC_LunPickSend()`，真恶魔收到的只有“【信息】疯子选择了谁。”，既不带角色名也不带“宿主”字样，与自认普卡的首夜选择完全一致，无法据此区分疯子自认哪只恶魔。

### 工具与文档
- 【回归 · 痢蛭 · 自选宿主确认】`tools/tests/test_tools.py` 新增 `LleechSelfHostConfirmTests`（6 个用例）：拦截排在所有副作用之前且不写宿主、疯子自认痢蛭共用同一入口与同一待确认状态、确认走一次性标记重入原流程、拒绝只重开面板不留任何标记、失效判定不按 `BOTC_HasAbility`（避免误伤疯子）、待确认状态在第二局 / 切阶段 / 换座 / 换说书人时清理。
- 【回归 · 痢蛭 / 疯子】`tools/tests/test_tools.py` 新增 `LleechLunaticRegressionTests`（5 个用例）：宿主死亡后恢复才结算、宿主离场按宿主死亡结算、痢蛭中毒 / 醉酒期间不被任何免死拦住（含炸弹人入口）、宿主中毒 / 醉酒不影响痢蛭、疯子首夜信息与自认哪只恶魔无关。
- 【角色规格】`roles/role_100_lleech.json` 补 `BOTC_LleechSync` 与宿主离场结算说明，`120` 的移除时机改为“宿主死亡后保留、作为宿主已死记录”；`roles/role_038_lunatic.json` 补“自认痢蛭与自认普卡同格式”的效果与验收条目。
- 【文档】`docs/agents/game-flow.md` 补两段：痢蛭免死按能力现算、`122` 由 `BOTC_LleechSync()` 同步、宿主离场同样结算；疯子夜间选择只按“疯子选择了谁”发送，不区分自认恶魔。
### 角色与机制
- 【开局前可放阵营 token · 首夜提醒阵营已改变】游戏正式开始前，说书人现在可以给玩家打「善良（14）/ 邪恶（15）」：`BOTC_TokToggleAt()` 的开局前白名单从「认知偏差 + 天使庇护」扩到这两枚，身份面板的善良 / 邪恶勾选（`BOTC_PickApplyAlign()`）写的是同一对 token，一起纳入。判定基准是角色的固有阵营（`BOTC_RoleAlign(BOTC_SeatTrueRole(格))`：镇民 / 外来者善良，爪牙 / 恶魔邪恶；传奇 / 奇遇仍按 `g_roleAlign` 现有定义，未接入角色的空槽为 -1 不适用）。只有真身阵营真的翻转（爪牙 / 恶魔被标善良、镇民 / 外来者被标邪恶）才在首夜私聊提醒一次，本来就一致的不打扰；提醒文案不写原角色，玩家无法反推自己原本的身份。
- 【首夜提醒沿用通用「阵营转变」提示】首夜这条提醒不再单独维护专属文案：新增 `BOTC_AlignTellSeat()`，说书人手动打 / 撤阵营 token 与首夜提醒共用同一个入口；玩家侧文案走 `BOTC_TellAlignChange()` → `BOTC_InfoAlignLine()`（与狐媚娘、莽夫等 14 处「你的阵营转变为…」同一模板），说书人回执仍由 `BOTC_PmStore()` 写【阵营转变】前缀，玩家收到的话术与中途改阵营时完全一致。
- 【开局前不放任何玩家私聊】正式开局前的阵营标记只写 `g_alignFlipPend[物理玩家]` 记账（`BOTC_AlignFlipPendMark()`），一条玩家私聊都不发；提醒由 `BOTC_GameStartGo()` → `BOTC_FirstNightMarkerSetup()` → `BOTC_AlignTokenFirstNightNotice()` 在首夜发出，发完立即清零，同一次首夜只提醒一次。撤掉 token / 改回一致阵营会把记账清回；`BOTC_ResetGameVars()` 与 `BOTC_GrimClearAllRows()`（第二局、取消正式开始、换板子）都会清零。
- 【阵营 token 影响链路已确认接通】`BOTC_SeatAlign()` 先读「邪恶（15）/ 善良（14）」token，`BOTC_WinAlignOf()`、`BOTC_EvilTotalAll()`、`BOTC_HolySoulBlocks()` 以及各类查验都走它，阵营 token 不是纯展示；戏子（169）在场时善良基础阵营不吃「邪恶」token 的既有例外保持不变。

### 界面与操作
- 【身份标记弹窗 · 底部按钮改「关闭」】点座位看 / 改身份的弹窗（`BOTC_PickOpen()`，即 `BOTC_PickFilter()` 里 `g_pickMode[p] == 0` 的分支）底部按钮文案由「取消」改为「关闭」，只改文案，位置、点击处理与其它按钮都不变；技能选角等其它模式仍显示【取消】，变脸师模式的【永久失去】不受影响。
## 2026-12-15

### 角色与机制
- 【角色规格 · 第一批 10 个】从 0 号起补 `roles/role_000_washerwoman.json` 至 `role_009_virgin.json`（洗衣妇、图书管理员、调查员、厨师、共情者、占卜师、送葬者、僧侣、守鸦人、贞洁者）：字段以 `scripts/BOTC.galaxy` 实际实现为准，含英文名、`script` 板子归属、`boards` 数字板号、能力类别、`role_keywords`、首夜/次夜顺序（取自 `g_noAllFirst` / `g_noAllOther`）、token 槽位与图标、实现函数与验收用例；143–146、173、175 等占位或规则型槽位不建规格。
- 【角色规格 · 第二批 10 个】补 `roles/role_010_slayer.json` 至 `role_019_scarlet_woman.json`（猎手、士兵、镇长、管家、酒鬼、陌客、圣徒、投毒者、间谍、红唇女郎）：沿用首批字段与事实核对方式，首夜 25/56/76、次夜 11/98/33/119 等顺序取自 `g_noAllFirst` / `g_noAllOther`，token 槽位与 `g_roleDeathTok` 对齐，`script`/`boards` 由 `g_boardRole` 实际登记生成；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第三批 10 个】补 `roles/role_020_baron.json` 至 `role_029_courtier.json`（男爵、小恶魔、祖母、水手、侍女、驱魔人、旅店老板、赌徒、造谣者、侍臣）：动作类型按 `g_roleAct` 实际取值（祖母首夜 5、造谣者白天 3、侍臣每夜 1），夜序 18/41/5/14/78 等取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 16/32/33/41 与 `g_roleDeathTok` 对齐，侍臣的多段醉酒 token 47/53/54/55 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第四批 10 个】补 `roles/role_030_professor.json` 至 `role_039_godfather.json`（教授、吟游诗人、茶艺师、和平主义者、弄臣、修补匠、月之子、莽夫、疯子、教父）：动作类型按 `g_roleAct` 实取（教授/教父为条件型 6、疯子每夜 1、其余被动 0），夜序 94/79/80/32/71/12/36、死亡 token 34/35/36 与 `g_roleDeathTok` 对齐，吟游诗人 50/62、疯子 48/49、教父 56 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第五批 10 个】补 `roles/role_040_devil_advocate.json` 至 `role_049_snake_charmer.json`（魔鬼代言人、刺客、主谋、僵怖、普卡、沙巴洛斯、珀、钟表匠、筑梦师、舞蛇人）：动作类型按 `g_roleAct` 实取（刺客条件型 6、僵怖/沙巴洛斯/珀次日型 2、主谋被动 0、钟表匠首夜 5），夜序 33/25、70、42、43/43、44、45、59、60/101、31/20 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 37/38/21/39/40 与 `g_roleDeathTok` 对齐，刺客 45、僵怖 57/58、普卡 63、沙巴洛斯 43、珀 52、舞蛇人 85 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第六批 10 个】补 `roles/role_050_mathematician.json` 至 `role_059_sage.json`（数学家、卖花女孩、城镇公告员、神谕者、博学者、女裁缝、哲学家、艺术家、杂耍艺人、贤者）：动作类型按 `g_roleAct` 实取（数学家/女裁缝/哲学家每夜 1、卖花女孩/城镇公告员/神谕者/杂耍艺人次日型 2、博学者/艺术家被动 0、贤者触发型 4），夜序 86/124、102、103、104、61/105、4/2、106、86 取自 `g_noAllFirst` / `g_noAllOther`，数学家 86、卖花女孩 87、城镇公告员 88、女裁缝 68、哲学家 70/90、艺术家 69、杂耍艺人 91 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第七批 10 个】补 `roles/role_060_mutant.json` 至 `role_069_vigormortis.json`（畸形秀演员、心上人、理发师、呆瓜、镜像双子、女巫、洗脑师、麻脸巫婆、方古、亡骨魔）：动作类型按 `g_roleAct` 实取（畸形秀演员/心上人/呆瓜被动 0、理发师触发型 4、镜像双子首夜 5、女巫/洗脑师每夜 1、麻脸巫婆/方古/亡骨魔次日型 2），夜序 84、83、34、36/26、37/27、9、46、51 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 94/93/64/65 与 `g_roleDeathTok` 对齐，畸形秀演员 72、心上人 82、理发师 75/92、呆瓜 83、镜像双子 76/77、女巫 73/94、洗脑师 71、麻脸巫婆 74/93、方古 78、亡骨魔 79/81 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第八批 10 个】补 `roles/role_070_no_dashii.json` 至 `role_079_fisherman.json`（诺-达鲺、涡流、气球驾驶员、失忆者、食人族、寡妇、贵族、巡山人、工程师、渔夫）：动作类型按 `g_roleAct` 实取（诺-达鲺/涡流次日型 2、气球驾驶员/巡山人/工程师每夜 1、失忆者/食人族被动 0、寡妇/贵族首夜 5、渔夫白天触发 3），夜序 47、48、65/107、3/1、27、64、48/95、20/7 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 66/67 与 `g_roleDeathTok` 对齐，诺-达鲺 80、涡流 84、气球驾驶员 95、食人族 97/178/206、寡妇 96、贵族 111、巡山人 98、工程师 99、渔夫 100 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第九批 10 个】补 `roles/role_080_farmer.json` 至 `role_089_spirit_of_ivory.json`（农夫、魔像、落难少女、无神论者、精神病患者、灵言师、罂粟种植者、哈迪寂亚、哨兵、圣洁之魂）：动作类型按 `g_roleAct` 实取（农夫触发型 4、魔像/落难少女/无神论者/罂粟种植者被动 0、精神病患者白天触发 3、灵言师首夜 5、哈迪寂亚次日型 2、哨兵/圣洁之魂被动 0），夜序 10、40、6/4、53 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 211/210/112 与 `g_roleDeathTok` 对齐，魔像 101、落难少女 102、精神病患者 210、灵言师 103/104、罂粟种植者 105、哈迪寂亚 106/108/109/110/112/113 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十批 10 个】补 `roles/role_090_bounty_hunter.json` 至 `role_099_goblin.json`（赏金猎人、小精灵、告密者、提线木偶、军团、炼金术士、将军、政客、巫师、哥布林）：动作类型按 `g_roleAct` 实取（赏金猎人/炼金术士条件型 6、小精灵/提线木偶首夜 5、告密者/军团/政客/巫师被动 0、将军每夜 1、哥布林白天触发 3），夜序 71/115、47、9、15、50、5、83/122、34/17 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 115 与 `g_roleDeathTok` 对齐，赏金猎人 114、小精灵 116/117、提线木偶 118、军团 119、炼金术士 123 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十一批 10 个】补 `roles/role_100_lleech.json` 至 `role_109_puzzlemaster.json`（痢蛭、异端分子、恐惧之灵、传教士、国王、村夫、异教领袖、半兽人、唱诗男孩、解谜大师）：动作类型按 `g_roleAct` 实取（痢蛭/恐惧之灵/传教士/国王/村夫每夜 1、异端分子/异教领袖/唱诗男孩被动 0、半兽人次日型 2、解谜大师条件型 6），夜序 23/56、38/28、21/8、14/111、72/107、75/114、38、88 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 124/128 与 `g_roleDeathTok` 对齐，痢蛭 120/122、恐惧之灵 121、传教士 125、村夫 126、半兽人 127、解谜大师 129/130 等 token 全部登记；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十二批 10 个】补 `roles/role_110_zealot.json` 至 `role_119_turncoat.json`（狂热者、堤丰之首、小怪宝、暴风捕手、修行者、店小二、郎中、变脸师、悟道者、逆臣）：动作类型按 `g_roleAct` 实取（狂热者/暴风捕手/变脸师/悟道者被动 0、堤丰之首/小怪宝次日型 2、修行者/店小二首夜 5、郎中每夜 1、逆臣条件型 6），夜序 1/49、26/59、80、68、67/108、57/32 取自 `g_noAllFirst` / `g_noAllOther`，死亡 token 131/132 与 `g_roleDeathTok` 对齐，小怪宝 134、店小二 135/136、变脸师 205、悟道者 140、逆臣 139 等 token 全部登记；115–119 的 `collection` 按 wiki 合集补为「华灯初上」；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十三批 10 个】补 `roles/role_120_hatter.json` 至 `role_129_acrobat.json`（帽匠、混沌、骑士、道士、鸩、女祭司、赶尸人、利维坦、守夜人、杂技演员）：动作类型按 `g_roleAct` 实取（帽匠触发型 4、混沌/道士/鸩/杂技演员次日型 2、骑士首夜 5、女祭司/守夜人每夜 1、赶尸人/利维坦被动 0），夜序 63、39、75、79/120、74/81、19、87/123 与 `g_noAllFirst` / `g_noAllOther` 对齐，死亡 token 137/143/157 取自 `g_roleDeathTok`，帽匠 209、混沌 138、骑士 141、道士 142、鸩 144/145、赶尸人 148、利维坦 149–154、守夜人 147、杂技演员 156 等 token 全部登记；121/126 的 `collection` 按 wiki 补为「华灯初上」、123/124 补为「山雨欲来」；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十四批 10 个】补 `roles/role_130_bootlegger.json` 至 `role_139_harpy.json`（私货商人、报丧女妖、科学怪人、牙噶巴卜、奥赫、卡扎力、魔术师、瘟疫医生、炸弹人、鹰身女妖）：动作类型按 `g_roleAct` 实取（私货商人/报丧女妖/魔术师/瘟疫医生/炸弹人被动 0、科学怪人/卡扎力/鹰身女妖每夜 1、牙噶巴卜首夜 5、奥赫次日型 2），夜序 90、4、70/60、79、2/80、9、43/33 与 `g_noAllFirst` / `g_noAllOther` 对齐，死亡 token 158/159/160/213 取自 `g_roleDeathTok`，报丧女妖 208、鹰身女妖 162/163 等 token 全部登记；130 按 wiki 归为奇遇（`team=journey`、无板子），131/136/137/138/139 未在 `g_boardRole` 登记故 `boards` 为空数组；`design validate`、`role audit --all`、`role index --check` 均无错误。
- 【角色规格 · 第十五批 4 个 · 收尾】补 `roles/role_140_organ_grinder.json`、`role_141_vizier.json`、`role_142_steward.json`、`role_147_xaan.json`（街头风琴手、维齐尔、事务官、限）：动作类型按 `g_roleAct` 实取（街头风琴手 1、维齐尔/限 0、事务官首夜 5），夜序 37/28、88、65、29/11 与 `g_noAllFirst` / `g_noAllOther` 对齐，token 164/165、166、167、168/169 全部登记；四个角色均未在 `g_boardRole` 登记，`boards` 与 `script` 为空数组；至此 `role index --check` 的「已接入角色还没有规格」警告清零（`roles/` 共 175 个正式规格，剩余差异仅为 143–146 全员追忆占位与 173/175 规则型奇遇）；`design validate`、`role audit --all`、`role index --check` 均无错误。

- 【疯子 · 首夜信息顺序】首夜第 15 位改为先用 `BOTC_LunaticFakeAsk()` 问说书人「是否让疯子得知一名假疯子」，确认或取消后再由新增的 `BOTC_LunaticMinionAsk()` 弹假爪牙填写框（可填框数仍由 `BOTC_LunaticMinionMax()` 按剧本决定）；假爪牙确认或取消后统一由 `BOTC_NotifyDemonsLunatic()` 告诉所有真恶魔本局疯子是谁，假疯子弹窗被【唤醒下一个】提前收起时也直接通知。`BOTC_LunaticInfo()` 不再自己开假爪牙框，`BOTC_ManInfoOk()` 的假爪牙分支不再追问假疯子。
- 【小怪宝恶人频道 · 只拉真实爪牙】`BOTC_LmCollect()` 改按真值行真实角色阵营判定：只收爪牙（阵营 2），恶魔、镇民、外来者一律不进，提线木偶（93）仍排除；照看者身上的 134「是恶魔（小怪宝）」按魔典原本角色重判（爪牙照看者保留，镇民 / 外来者照看者不进）；不再读开局邪恶快照 `g_startEvil`，也不看「善良(14) / 邪恶(15)」token。`g_startEvil` 现在只服务圣洁之魂的计数。
- 【邪恶茶会（173）· 只拉真实恶魔 / 爪牙】`BOTC_EvilPartyCreate()` 成员判定从 `BOTC_SeatTrueRole()` 改为 `BOTC_SeatRealRole()`：变脸师临时改写的角色牌不算本人身份；被赏金猎人、教派领袖、莽夫、食人魔、灵言师等效果转成邪恶的镇民和外来者不进群，提线木偶仍排除。
- 【赏金猎人 · 「邪恶」token 只在随机配板放一次】`BOTC_ConfirmDeal()` 不再调用 `BOTC_BountySetupEvil()` 补放 token 15，只有随机 / 手动配板收尾自动放一次；缺 token 时【游戏正式开始】的配板检测（`BOTC_StartCompCheck`）拦下并提示说书人手动放好，不再自动补放。
- 【夜序表 · 合并成唯一一份】`BOTC_GrimInitData()` 里 `g_noAllFirst` / `g_noAllOther` 原来被写了两遍（旧表一整段 + 「2026-10-21 官网最新夜序同步」再整段覆盖），后写的静默覆盖前写的，99 个角色索引被覆盖、其中 97 个与 `roles/*.json` 的记录不一致。现在只保留一张按位次从上到下排的表，每个索引只出现一次，取值等于合并前**最后一次赋值**（运行时真正生效的值），逐索引比对合并前后生效值完全一致（首夜 87 项、其他夜 108 项，差异 0）。农夫（80=89）、灵言师（85=34）这类位次只用于非唤醒节点定位，注释已改成准确说明。
- 【夜序提示 · 非唤醒节点说明】`BOTC_WakeListHint()` 新增一段「非唤醒节点」：造谣者（28）、军团（94）、小怪宝（112）、牙噶巴卜（133）、农夫（80）、限（147）、罂粟种植者（86）、灵言师（85）、异教领袖（106）、失忆者（73）、书生（152）到自己的位次不唤醒本人而是弹面板 / 结算，以前只有点【唤醒下一个】才看得到。现在入夜私聊直接写出位次、座位和「到点会发生什么」；失忆者只在自己的首夜提示。
- 【夜序提示 · 有位次但今夜不唤醒】`BOTC_WakeListHint()` 新增「今夜不唤醒」名单：这些角色有位次、但被 `BOTC_WakeSkipNow()` 判为今晚不醒，以前在主列表被过滤、补充列表又按「位次 > 0」排除，提示里彻底消失，说书人分不清「没他的事」还是脚本漏了。现在逐个用 `BOTC_WakeBlockStr()` 给出理由（例如送葬者今天没人被处决、教父今天没有外来者死亡）；已死亡的座位不列，魔典上本来就看得到。
- 【夜序提示 · 阻断理由补全】`BOTC_WakeBlockStr()` 以前对多种「今晚不醒」只给通用句，现在补齐具体原因：送葬者「今天没人被处决／处决对象没真的死」、女裁缝一次性能力已用、国王「首夜只让恶魔知道谁是国王」与「死亡数未达存活数」、赏金猎人「他得知的玩家今晚没死」，并顺带覆盖侍臣／教授／刺客的限次用尽、杂耍艺人「今天没公开猜过／今晚已猜过」、月之子「夜里不唤醒，选择在死亡公开时处理」。
- 【夜序 · 扫描上限与清零范围】夜序视图和入夜提示原来写死 `o <= 127`，新增角色排到 128 以上就会「结算会唤醒、视图看不到」。新增 `BOTC_NightOrderPosMax()`（按两张现役表的实际最大值算，含自定义角色 1000–1199），四处循环改用它。`BOTC_GrimInitData()` 的清零也按实际表长走：`g_nightOrderFirst` / `g_nightOrder` 清 `0..175`（表长 176），`g_noAllFirst` / `g_noAllOther` 清 `0..999`，不碰自定义角色占用的 `1000..1199`。
- 【夜序视图 · 去掉写表副作用】`BOTC_NightOrderRender()` 原来在小怪宝局里直接写 `g_noAllFirst[112]` / `g_noAllOther[112]` 兜底，渲染路径改全局表；现在只保留 `showRole[112] = true`，位次全部由 `BOTC_GrimInitData()` 唯一登记。利维坦（127）的相克位次也不再写表：`BOTC_LeviathanSpecialSync()` 只维护目标数与行动类型，相克位次由 `BOTC_NoOtherOf()` 现算（位次见下一条），`BOTC_NightOrder()` 统一走两个访问器，所以换局不会残留偏移，工程师（78，其他夜 8）的表值也不再被覆盖。
- 【夜序 · 利维坦相克与工程师不再同位次】两者原来都在其他夜第 8 位：工程师（78）是「每局限一次，改恶魔或全体爪牙身份」，利维坦相克是把守鸦人／贤者／农夫／报丧女妖中的一位选中（击杀类），同值时谁先醒取决于座位扫描顺序，不确定。现在工程师留在第 8 位先改身份，利维坦相克位次改到第 14 位随后结算击杀——仍早于守鸦人（84）／贤者（85）／农夫（89）／报丧女妖（90）的死亡触发，也早于祖母（15），同时晚于投毒者（12）与麻脸巫婆（10）的身份／状态改写。其他角色位次一律未动。
- 【入殓师（166）· 不再占夜序位次】`g_noAllOther[166] = 37` 删除，规格 `other_night_order` 与 `night_order.other` 同步改为 `null`。入殓师的能力是「提名恶魔且他死于这次处决时变成该恶魔」，纯白天触发、`g_roleAct = 0`，本来就不会被唤醒；37 位只让夜序视图多出一行，容易被误读成有夜间步骤。
- 【夜序 · 164 阴阳师 / 165 钦天监 核对】两者 `g_roleAct = 5`（首夜信息）、`BOTC_CanWakeAt` 只在各自首夜放行，信息面板也已实现（`BOTC_BrewerKind` 里 165 走「三选一」、164 走「两善两恶四格」，由 `BOTC_BrewerOffer` 在唤醒时提供给说书人），所以首夜位次 69 / 73 保留，未做改动。
- 【角色规格 · 夜序数字回填】按脚本生效值回填 96 个规格的 `first_night_order` / `other_night_order`（首夜 55 处、其他夜 75 处）与 `night_order.first` / `night_order.other`，其余字段未动；164 阴阳师、165 钦天监原先「`night_order.first` 有值但 `first_night_order` 为空」的自相矛盾一并补齐。
- 【洗脑师（66）/ 麻脸巫婆（67）· 座位槽收敛为 1】`BOTC_GrimInitData()` 里这两行原来各写了两遍（先 `= 2` 再 `= 1`），后一条一直覆盖前一条，`= 2` 是死赋值：删掉死赋值只留 `g_roleTargets[66] = 1` / `[67] = 1`——他们只占 1 个座位槽，角色另行从身份网格里选（`BOTC_ComboRole` → `BOTC_ComboRoleOpen`，模式 41），与侍臣（27）、召唤师（150）口径一致。两份规格的 `target_count` 同步由 2 改为 1（`target.kind=player_and_role`、`target.count=2` 保持不变，那个 2 表示「1 名玩家 + 1 个角色」）。运行时 `BOTC_TargetsOf()` 对这两个角色一直是 1，本次不改变任何实际行为。

### 界面与操作
- 【添加传奇/奇遇角色按钮 · 加宽】9 个字在 240 / 255 宽里被截成省略号：`BOTC_BuildLegacyPanel` 的浮动按钮与面板从 240 加宽到 300，`BOTC_BuildSpec` 说书人工具面板上的同名按钮从 255 加宽到 300；左边缘不变，仍在 UI 坐标系内。
- 【加载屏提示语 · 换成三条血染钟楼文案】加载屏进度条上方那句「利用编组功能，您在镜头不切换至基地的情况下便可以生产单位」是暴雪内置提示池随机抽的（`Liberty.SC2Mod/Base.SC2Data/GameData/GameUIData.xml` 的 `CGameUI id="Dflt"` 登记 60 条 `LoadingScreenHelp`）。新增 `assets/game/Base.SC2Data/GameData/GameUIData.xml` 覆盖该数组，只保留 `LoadingScreen/Help11` / `Help12` / `Help13` 三条；`assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt` 覆盖这三条为「死亡不等于出局，死人仍可发言并保留一次投票」「输入 -laugh 可以发出奶龙大笑」「欢迎来到血染钟楼，祝各位玩得开心」，每次加载仍在这三条里随机抽一条。未改 `scripts/BOTC.galaxy`；`docs/agents/workflow.md` 的加载屏说明已补 `GameUIData.xml` 的覆盖方式。

### Bug 修复
- 【混沌（121）· 攻击已死镇民误触发全体中毒】`BOTC_HunDunCheck()` 以前只看出刀后的 `BOTC_SeatDead() || g_deadPending[]`：打一名本来就死了的邻近镇民时，`BOTC_DemonStrike()` 会直接跳过这一刀，但这一格仍然满足「已死」→ 全场善良被误打上中毒（138）。现在 `BOTC_SkillConfirmCore` 在出刀前把目标是否已死读进局部变量传给 `BOTC_HunDunCheck()` 的第三参数 `wasDeadBefore`，出刀前已死直接不触发；判定同时改为只认本轮真实死亡（`BOTC_SeatDead()`），僧侣 / 士兵 / 免死 token / 镇长替死 / 僵怖首次假死都按「这一刀没造成死亡」处理。正常击杀邻近镇民的中毒与下个黄昏 `BOTC_HunDunClear()` 清理保持不变。
- 【牙噶巴卜（133）· 死亡 token 不结算】`g_roleDeathTok[133]` 对应的 `g_deathKind[17]` / `g_deathByDemon[17]` 属于「死亡（牙噶巴卜）」这个 token 槽位的定义，原来 `BOTC_SyncDeathFromTokCore()` 在白天打上 token 时会把这两格**永久改成白天死因**并顺手做镇长替死判定：白天击杀被当成夜刀挂起，夜里再打这枚 token 时大类又和槽位定义对不上，座位只剩一枚亮着的 token，既不落账、天亮也不按夜间死亡结算。现在时段只在本次落账里用局部变量（`yrow` / `ykind` / `yby`）处理，不写回共享表，白天打上不再弹镇长替死、直接按白天死亡公布，夜间打上仍是「夜间 · 恶魔杀」并进入天亮统一公布；`BOTC_DeathBlocker()` 也改用本次落账的大类判定。
- 【镇长替死 · 原目标残留死亡 token】`BOTC_MayorVictimAt()` 替死转移死亡后，原目标座位不再保留那一格死亡 token 和 `g_deadPending` 记账：说书人先在 token 面板点亮「死亡（牙噶巴卜）」才触发替死，原目标实际上没死，以前这枚 token 会一直留在圆桌上（下一次天亮还会被当成「挂着死亡标记但没登记」补公布成假死），现在替死时同步撤回并只给替死者本人落账。
- 【酒鬼 / 悟道者 / 提线木偶 · 认知皮打不到镇民】`BOTC_PickCogAllowed()` 新增 `seat` 参数（0 = 全体判定），「已在场真实角色不可再当认知皮」与阵营重复检查都跳过 `seat` 自己：原来那两条循环把正在打标记的座位本身判成冲突，导致「是酒鬼」永远打不到镇民身上。`BOTC_PickCogToggle`、`BOTC_PickCogApplyPending`、`BOTC_PickModeRoleAllowed`、`BOTC_TokToggleAt` 四处调用同步传座位。
- 【彩名 · 允许漏写闭合的嵌套写法】`BOTC_IntroSetName` 把 `BOTC_NameCloseColor`（自动补全缺失 `</c>`）从校验之后挪到 `BOTC_ValidColorName` 之前：现在玩家输入 `<c val="FF0000">红<c val="00FF00">绿` 这种漏写 `</c>` 的嵌套写法会被自动补成 `<c val="FF0000">红<c val="00FF00">绿</c></c>` 后再校验，不再被 depth != 0 拦下；校验通过后才走斜体 / 渐变处理。开头的孤儿 `</c>` 仍由 `BOTC_NameCloseColor` 自动丢弃。
- 【牙噶巴卜（133）· 夜序跳过无说明】白天没人公开说出秘密短语时，他当晚的夜序位次不结算死亡、也不唤醒，原来不给说书人任何说明，分不清是「本来没触发」还是脚本出错。现在 `BOTC_WakeListHint()` 沿用僵怖 / 教父 / 驱魔人的夜序跳过提示通道，在说书人私聊（私聊框与私聊日志）里写明原因：「今日未公开说出关键词「短语」→ 牙噶巴卜本夜不唤醒，也不会造成死亡」；本局还没发短语、当天说过但中毒 / 醉酒、以及正常可结算三种情况各给一句对应说明。提示只读当天次数，不提前清零 `g_yaggaSay`，首夜发短语那一步不提示跳过。

### 工具与文档
- 【角色规格 · 与源码对齐】按 `g_noAllFirst` / `g_noAllOther` 修正 155 画皮（28/21）、159 掮客（次夜 6）、162 蛊雕（32/13）、171 偃师（首夜 89）、172 酿酒师（首夜 49）的夜序；171 的 `action` 改为合法值 `triggered`，157 使节频率改为 `always`，157/169 不再占用普通夜序（`night_order=null`）；168 姑获鸟、169 戏子（改）的 `jinxes` 由字符串改为 `{role,text}`；158 半仙、161 和尚、164 阴阳师的 `required_functions` 换成脚本里真实存在的函数；154 饕餮、163 典狱长的死亡 token 名称对齐 `g_tokName`。
- 【角色规格 · 统一元数据】`roles/` 下 30 个正式规格新增 `name_en`、`script`（由 `g_boardRole` 实际登记生成）、`collection`、`ability_categories`（限定 wiki 31 类），148–150 迁移到 `schema_version=2`；新增 `detail_page=false` 语义，174 隐士、175 疯子助手、176 灯神据此把缺失的 `g_tipRoleAt/g_tipRoleN` 降级为警告。
- 【隐士（174）· 补登规格】新增 `roles/role_174_hermit.json`，覆盖阵营、`-0~1` 外来者调整、`g_hermitBelieveRole` 认知覆盖、内部标记 179、与酒鬼/疯子互斥和第二局重置；同时删除撞号的 `role_148.example.json`，`role_dsl.example.json` 索引改为 999。
- 【工具 · role audit】`--map` 改为可选，缺地图或 StormLib 不可用时跳过资源核对并告警；新增 `role audit --all` 批量审计 `roles/`（自动跳过 `*.example.json`）。阵营/对齐和板子归属改为按循环展开后的 `g_roleTeam` / `g_roleAlign` / `g_boardRole` 判定，1–3 号官方剧本的整段填充不再误报「未在板子中找到角色」。
- 【工具 · role index】新增 `role index --check`，核对脚本 `g_roleName/g_roleTeam/g_boardRole`、`roles/` 规格与 `docs/wiki/BOTC角色页索引.md` 三方一致（编号、名称、阵营、板子、规格存在性），已纳入交付质量门。
- 【工具 · design】校验器新增 `name_en/script/collection/ability_categories/detail_page` 与 `night_order=null` 支持，`jinxes` 类型错误改为可读 ERROR 不再抛异常；`role new` 默认生成 `schema_version=2` 骨架。
- 【文档 · 事实修正】`AGENTS.md`、`architecture.md`、`game-flow.md`、`botc-board-deal` / `botc-role-change` SKILL 的板子事实统一为 `1..18`、`BOTC_BoardCount()` 返回 `18`、`g_boardRole[4864]`；主脚本快照改为 119,055 行 / 7,592,144 字节；`agents lint` 新增“脚本事实一致性”检查，旧数字回流会直接报错。
- 【文档 · wiki 角色页索引】产出 `docs/wiki/BOTC角色页索引.md`：拆出「脚本索引 / 规格」两列，回填 173 个已接入角色、保留 61 个未接入，修正华灯初上合集归属（115–119、121、126），附板子登记与 31 类能力类别。
- 【测试】新增 `tools/tests/test_role_index.py`（11 个用例）与规格事实/校验器用例，覆盖 wiki 对照、板子解析、规格类型守卫。
- 【测试 · 既有失败清零】`test_tools.py` 里 5 个 `.dds` 断言改为先检测 Git LFS 指针：命中时 `skipTest` 并说明「未拉取真实素材」，真实二进制头、尺寸和像素格式校验保持不变；3 个旧 UI 断言按当前 `scripts/BOTC.galaxy` 更新——选板页 `g_seatInfoLbl` 宽度 `956`→`1000`、取名颜色校验改为 `BOTC_IsHexChar(StringSub(code, j, j))`、天使首夜取消后改为 `BOTC_LegacyPanelHide()` 且不再 `BOTC_LegacyPanelRender()`。`python -m unittest discover -s tools/tests -v` 现为 132 个用例全部通过（5 个 LFS skip）。
- 【测试地图 · 只保留当天】新增 `tools/map_cleanup.py`：`botc.py build`（默认 `work/`，含 `--out` 指向受管目录）与 `botc.py test`（`work/test/`）每次生成测试地图后，清理同一受管目录中**日期早于今天**、且同时命中 `血染钟楼_build_` / `botc-test-` / `BOTC_sync_` 前缀加 `yyyyMMdd-HHmmss.SC2Map` 命名的旧测试地图；先打印待清理清单，再打印删除数量与失败项，当天生成的地图保留，`base/`、源码、正式地图和用户手放的文件不动，输出目录不在受管范围（`work/`、`work/test/`、`Maps\Test`）时整段跳过。`tools/quick_sync.ps1` 原来的「构建前保留 1 个 / 构建后保留 2 个」改为同一日期规则，不再删除当天早先的同步地图；`botc_config.py` 新增 `SC2_SYNC_OUTPUT_DIR`（复用 `BOTC_SYNC_OUTPUT_DIR`）。约定写入 `AGENTS.md` 第 3 节；新增 `tools/tests/test_map_cleanup.py`（9 个用例，覆盖旧地图删除、当天地图保留、非匹配文件不动、预检与删除失败上报）。
- 【工具 · role audit】`_assignment` 改为取「最后一次赋值」= 运行时生效值，新增 `_assignments` 保留全部赋值；夜序比对只读 `BOTC_GrimInitData()` 里的登记（利维坦相克、小怪宝兜底这类运行期改写不算真值），并强制 `night_order.first/other` 与 `first_night_order/other_night_order` 一致。新增 `check_night_order_tables()`：初始化函数里同一索引被赋值两次即为 ERROR，防止「再写一张覆盖表」的做法复活；角色标量仍按第一条声明核对，值不同时只告警。
- 【测试 · 夜序】新增 `tools/tests/test_role_night_order.py`（11 个用例）：`_assignment` 取末值、`_assignments` 保留全部、初始化函数内重复赋值报错、运行期改写不误判、规格与生效值不一致 / 规格两套编号不一致的报错文案。
- 【工具 · role audit 角色标量】标量核对（`g_roleName` / `g_roleTargets` / `g_roleAct` / `g_roleTag` / `g_roleKey`）改为只读 `BOTC_GrimInitData()` 内的登记、同一索引取末值：疯子（38）复制恶魔目标数、利维坦（127）相克开关这类运行期改写不再参与比对，也不再报「重复赋值」；初始化函数里同一索引写了两次不同值时取末值并保留告警，66/67 那种被覆盖的死赋值仍能被发现。`g_roleKey` 这类不在初始化函数里登记的表会退回全脚本核对，不会被误判成「缺少赋值」。`_night_order_init_body` 相应更名为 `_grim_init_body`（标量与夜序共用）。
- 【测试 · 角色标量】`tools/tests/test_role_night_order.py` 增补 4 个用例：运行期改写被忽略、初始化内重复赋值取末值并告警、被覆盖的死值与规格不符时仍报错、初始化外登记的表仍会被核对（该文件现为 15 个用例）。
- 【工具 · role audit 位次唯一性】`check_night_order_tables()` 新增「同一张表内位次唯一」检查：`g_noAllFirst` / `g_noAllOther` 里两个角色排在同一位次会直接报 ERROR（谁先醒取决于扫描顺序，视图与实际唤醒会对不上），位次 0 不算重复；利维坦相克那种运行期偏移不写表、不参与这条检查。新增 2 个用例（位次重复报错、位次 0 不误报）。
- 【文档 · 夜序表长】`docs/agents/role-index.md` 里「夜序相关数组长度 176」的过时说明改为：现役 `g_noAllFirst` / `g_noAllOther` 表长 1200（内置 0..174 + 自定义 1000..1199），`g_nightOrderFirst` / `g_nightOrder` 才是停用的 176；并写明扫描上限改由 `BOTC_NightOrderPosMax()` 决定、清零走 `0..999`。

## 2026-12-14

### 角色与机制
- 【自定义板 · 随机配板放宽】当当前剧本含有任意自定义角色（1000..1199）时，随机配板跳过「持续信息位 / 一次性信息位 / 死亡能力者 ≤2」整段配额调整（`hasCustomDeal` 守卫，约 400 行包在 `if (hasCustomDeal == false)` 内），只保留场数权重（<5 场发安全角色）和竞选权重。原因：配额调整依赖 `g_roleInfoClass`，自定义角色没有该数据，硬跑会越界或错误替换。酒鬼死亡能力认知卡计数（`drunkDeath`）同步只在非自定义剧本下运行。
- 【随机不在场身份放宽】当随机 3 个 bluff 的候选池里含任意自定义角色（`g_bfA[k] >= 1001`，`hasCustomBluff`）时，跳过持续信息位 / 外来者兜底的整段分层选择，直接从洗牌后的候选池随机取 3 个。
- 【强制入场 · 蓄水池采样放行自定义角色】蓄水池采样（决定强制入场角色顶掉谁）原来在三个阵营循环里都加了 `if (r >= 1000 && r <= 1199) continue`，导致自定义板子上同阵营都是自定义角色时找不到可顶的内置角色、强制入场永远失败。去掉该跳过逻辑，现在从同阵营所有角色（内置 + 自定义）随机顶掉一个。
- 【酒鬼认知皮 × 强制入场冲突 · 槽位保护】数量修正执行 `tc = tc + 1`（外来者 / 爪牙转镇民）时，新镇民直接写到 `g_scrRole[tc_old]`，而那正是酒鬼认知皮槽位（`g_scrRole[tc_old..tc_old+extra-1]`）的起点，认知皮数据被覆盖丢失、后续冲突检查扫不到。修复：在 `tc = tc + 1` 之前，先把认知皮槽位整体从后往前复制后移一格，给新镇民腾出位置。冲突检查时再统一左移对齐到 `tc..tc+extra-1`。
- 【配比提示句式统一】自定义角色的配板修正 / 强制入场私聊提示从「【配板修正】XXX：+Y 外来者 / 强制入场：YYY」改为跟男爵 / 教父同款「【配比】XXX在场 → 外来者 +Y、镇民 -N。」句式（数量修正：外来者 ±N 对应镇民 ∓N；±任意 保留原提示；强制入场：「在场 → 强制入场 YYY」，对齐巡山人落难少女风格；认知皮冲突替换 / 强制入场失败同步改前缀）。
- 【邪恶茶会 · 第二夜不再提示】`BOTC_WakeListHint` 中邪恶茶会（173）列入夜间唤醒提示的条件加上 `g_nightNum == 1`。原因：`g_evilPartyDone` 每夜开始时被重置为 false，第二夜 `!g_evilPartyDone` 误判；茶会本身只在第一夜触发。
- 【自定义板 · 提名放宽】当当前剧本含任意数量自定义角色（1000..1199）时：① 取消每日提名次数上限（`BOTC_NomDayMax()` 改为返回 9999，由自由提名倒计时本身控制节奏）；② 取消「剧本无无神论者不能提名说书人」限制（`BOTC_NomPick` 中 `q==1` 的拦截条件追加 `!BOTC_BoardHasCustomRole()` 守卫）。新增 `BOTC_BoardHasCustomRole()` 遍历当前板子角色池命中 1000..1199 即返回 true。
- 【自定义板 · 放宽条件统一为「含自定义角色」】三处原先以 `g_board == 7`（自定义剧本）为条件的放宽，统一改为以 `BOTC_BoardHasCustomRole()`（当前剧本含任意数量自定义角色）为条件：① 认知偏差（酒鬼/疯子/悟道者/提线木偶）的阵营限制——含自定义角色时取消阵营限制，可打在任意角色上；② 邪恶茶会（173）/疯子助手（175）只要在剧本中添加、且剧本含任意数量自定义角色时，开局直接发送全场公告，不再做罂粟种植者 / 魔术师 / 疯子 / 小怪宝等阻挡检测（含自定义角色时也不取消建群），其他剧本仍按 `BOTC_EvilPartyBlockReason()` 检测结果决定；同时**异端分子（101）× 痢蛭（100）、异端分子×男爵/麻脸巫婆/教父/间谍/寡妇**的互斥校验：自定义剧本不再跳过，与预设剧本一致正常校验，不通过则拦下正式开始。
- 【疯子助手（175）· 转发格式】疯子助手转发给真恶魔/真爪牙的消息，从原样复制「【信息】你得知…」改为「【信息】疯子得知「…」」，复用【信息】绿色系统行渲染但把主体换成「疯子得知」，让真恶魔/真爪牙一眼识别来源。整条合并信息仍只在 `BOTC_LunInfoFlush()` 时统一转发一次，不按每条填写单独发送。
- 【陌客（15）· 死后能力保留】借到陌客能力的玩家死亡瞬间，若这份「获得陌客」能力当时生效（本人未中毒/醉酒/酒鬼/提线木偶），则死后保留陌客伪装；若死亡瞬间能力已失效，则不保留。新增 `g_recluseKeptFromBorrow` 快照数组（按格随人走，换座位/说书人交接时同步对调），在 `BOTC_SourceGoneCleanup` 清借用记录之前打快照；`BOTC_IsRecluseAbility` 读取快照判定死后伪装；`BOTC_ClearDeath` 复活时清快照、`BOTC_ResetGameVars` 新局重置。真身陌客不依赖快照（真身一直在场）。
- 【陌客/间谍 · 跨夜晚重掷】每一夜开始时调用新增的 `BOTC_PairClearNightly()`，清空「观察者 × 座位」的登记缓存（g_pairTeam/g_pairAlign/g_pairSeen/g_pairImp/g_pairRole/g_pairSubImp），让陌客/间谍/半兽人失足/蛊雕蛊毒的伪装判定在新一夜重新掷骰。同一夜晚同一观察者仍沿用缓存（避免单次触发内反复读取结果不一致），跨夜晚可掷出不同结果。
- 【提线木偶 · 嵌套防护】`BOTC_PickCogAllowed` k=3（提线木偶）与 `BOTC_MarionetteFakeRole` 兜底放宽路径，统一排除酒鬼（14）和疯子（38）作为「以为的身份」，防止产生「提线木偶→酒鬼→以为自己是镇民」的自我认知覆盖嵌套。百科「认知覆盖」不建议将自我认知覆盖角色作为另一认知覆盖的结果。
- 【获得能力 · 晚到当夜立即补唤醒】`BOTC_AttachGrant` 末尾判断：若当前是夜晚、这份借来的能力今夜会进唤醒队列（`BOTC_GrantNightOrder(q) > 0` 且 `BOTC_BorrowedWakeAllowed`），则把 `g_wakeDone` 复位为 false，让主按钮重新变成【唤醒下一个】，主循环下一次 tick 按夜序选中并唤醒该座位。不强行立即唤醒，以尊重夜序优先级。修复此前「这一夜已判行动完毕后获得能力，当夜就丢了」的问题。
- 【痢蛭（100）· 非首夜创造时立即选宿主】`BOTC_GrantNightOrder` 新增分支：role==100 且非首夜获得、且仍处于待选宿主状态（`BOTC_LleechHostMode`）时，夜序位次从恶魔段末尾的 56 提到 39（< 小恶魔 41），确保宿主在恶魔刀人之前选定。已选过宿主的不插队，仍按 56 位正常行动。
- 【教授 × 僵怖假死】`BOTC_ProfessorResolve` 新增拦截：目标座位为僵怖假死（`g_zombFake[seat]`）时，即使他是镇民且广场公开红叉，也不打复活标记，私聊告知说书人「他是僵怖假死，实际仍存活，不能复活」，能力已消耗。
- 【涡流 × 活尸】`BOTC_VortoxSync` 新增跳过：活尸（`g_liveCorpse[q]`）不受涡流干扰，不打信息错误 token 84；赶尸人进入活尸（`BOTC_CorpseWalkerDeathHook`）、画皮进入活尸（`BOTC_SkinChoose`）、活尸消失复活（`BOTC_LivingCorpseRevive`）三处均追加 `BOTC_VortoxSync()` 重新评估。
- 【数学家 × 更换选择目标】使节（`BOTC_EnvoyAnswer`）、半仙（`BOTC_HalfImmortalApply`）、掮客（`BOTC_BrokerRedirect`）成功改选/转移目标后，统一追加 `BOTC_MalfMark(p)`，按百科「未正常生效」规则给该玩家记一格数学家异常（自带去重守卫，同一玩家多项改选只记一次）。
- 【设置调整 · 差值累加】`BOTC_Deal` 中男爵/教父/方古/亡骨魔/饕餮/赶尸人/气球驾驶员/隐士/哨兵的配比调整，从「逐条直接改 oc/tc」改为「先累计到 ocAdj/tcAdj，最后一次性 clamp 应用」，对齐百科「先加总所有变化、再判断外来者数量区间」的顺序，避免多条调整叠加时中间状态出现负外来者被 clamp 回 0 而丢失部分调整。隐士 -1 不再因 `oc > 0` 判断才执行，统一走累计。
- 【设置调整 · 移除回滚】`BOTC_SetSeatRole` 换身份时调用新增的 `BOTC_SettingAdjustRollbackHint(oldR, newR, seat)`：带设置调整的角色（男爵/教父/方古/亡骨魔/饕餮/赶尸人/气球驾驶员/隐士/哨兵）被换身份移除时，私聊提示说书人重新检视配比；新旧身份均带设置调整时提示确认按百科优先级重新结算。
- 【杂耍艺人（58）· 离场清账】`BOTC_SetSeatRole` 换身份时，若旧身份是杂耍艺人或该座位借过杂耍艺人能力（`g_grantRoleBy==59`），统一清掉当天的公开猜测记账（g_juggDone/g_juggUsed/g_juggBook），避免同一座位当天再次变成杂耍艺人时错误唤醒并给出过期猜测结果。
- 【胜负改写 · 仅限小怪宝局】`BOTC_ShowWin` 中「最后恶魔死亡 → 强制判善良胜」的改写条件追加 `g_lmOn`（小怪宝在场）守卫。此前该改写在所有局都生效，会把普通局里「最后恶魔死亡同时触发邪恶特殊胜利（如镜像双子善良恶魔被处决）」按优先级②应「特殊胜优先于常规胜」的情况错误改写成善良胜。现在只有小怪宝局的「照看人死亡」（优先级①）才强制改写。
- 【戏法师（58）· 特殊胜优先级】`BOTC_AlsaahirSubmit` 猜中全部爪牙和恶魔时，side=0（善良胜）在 `BOTC_ShowWin` 中不会被「同时达成」改写（该改写只对 side≠0 且小怪宝局生效），因此即使同一时刻场上满足邪恶常规胜利（只剩 2 人），按百科优先级②「特殊胜优先于常规胜」，戏法师的善良特殊胜保持不变。

### 界面与操作
- 【玩家颜色 · 回滚到 SC2 原生色号】进入剧本后不再使用自定义 RGB 池（12 个颜色名 → 固定 RGB），改回 SC2 引擎原生玩家颜色表：说书人固定红（色号 1），其余玩家每局从 2..15 随机分配。删除 `BOTC_PlayerPoolColor(idx)` 整段；`BOTC_SeatColorShuffle()` 池从 `(i%12)+1`（池索引 1..12）改回 `i+2`（原生 2..15）；`BOTC_SeatColor()` 与 `BOTC_FixedSeatNameColor()` 同步改回调用 `libNtve_gf_ConvertPlayerColorToColor`，越界兜底回按物理座位原生色号。选剧本页仍按逻辑格取引擎原生色号，不受影响。
- 【日志面板 · 拖动独立】日志面板偏移从全局变量 `g_logOffX` / `g_logOffY` 改为 `int[14] g_logOffX[p]` / `g_logOffY[p]`（按物理玩家独立）。同步修改 `BOTC_LogFloatPos(p)`、`BOTC_DlgDragDown_Func` 日志拖动按下分支、`BOTC_DlgDragMove_Func` 日志拖动移动分支。每个玩家打开日志时归位到自己上次拖动的位置；拖动时只更新自己的偏移，其他玩家不受影响。
- 【添加传奇角色按钮 · 更名】「添加传奇角色」按钮文字改为「添加传奇/奇遇角色」（`BOTC_BuildLegacyPanel` 主按钮 + `BOTC_BuildSpec` 说书人工具面板按钮同步改）。
- 【座位颜色 · 按格子固定 + 场次提醒物理色】① 选剧本页取色从「按物理座位 g_who 反查」改为「直接按逻辑格 p」——换说书人后格子 1 永远红色、格子 N 永远色号 N，颜色留在格子上不跟着人走；② 新增 `BOTC_FixedSeatNameColor()` 预着色函数，开局场次播报（`BOTC_AnnounceGameCounts`）改用它，按物理人 `g_who[pos]` 取 SC2 原生色在写侧用 `<c val="RRGGBB">` 预着色，使播报里的座位颜色与物理座位一致、不被渲染端替换成随机色。
- 【换说书人 · 仅限选剧本主页】【换说书人】按钮显隐条件追加 `!g_cMgrOpen`（自定义角色编辑器打开时也隐藏）；`BOTC_SwapApply` 入口硬拦截——自定义剧本页（`g_cOpen`）或自定义角色编辑器（`g_cMgrOpen`）打开时直接提示禁止换说书人；`BOTC_CustomOpen` / `BOTC_CMgrOpen` 进入时调用 `BOTC_SwapQueueClear()`，自动关闭申请弹窗、清空全部换说书人队列。
- 【换说书人 · 自定义数据自动跟随】`BOTC_TellerHandover` 交接完成后追加 `BOTC_CRolesLoadBank()`（自定义角色列表重读新说书人账号）与 `BOTC_CustomLoadBank(true)`（已选槽位的自定义剧本存档重读）：换说书人后自定义角色、自定义剧本槽位内容立即切换为新说书人账号下的存档；新说书人无该槽位存档时清空内存并给私聊提示，不再残留旧说书人的选择。
- 【自定义保存剧本槽位 · 扩到 12】底部保存槽位从 6 个扩到 12 个：`g_customSlotBtn[12]`，1-6 槽位在 y=1000（原位置不动），7-12 槽位在 y=1060（1-6 底边 y=1044 下 16px）。所有 slot 校验、点击分发循环、bank section（custom7..custom12）放宽到 12，旧 1-6 存档保留。
- 【配板修正弹窗 · 关闭按钮更名】「关闭」按钮文字改为「保存并关闭」。原逻辑本来就是关闭时自动保存（变量注释已写），文字让用户明确点这个按钮即保存。
- 【自定义角色编辑器 · 能力文本标签省略号】`g_cMgrTipLblMain` 标签宽度从 200px 扩到 600px，修复「能力文本1（长文本可直接输入，显示时自动换行）：」被截断成省略号。

### Bug 修复
- 【自定义恶魔 · 未被发放 bluff】`BOTC_BluffSendToDemons` 寻找恶魔的循环守卫从 `r > 174` 放宽到 `r > 1199`，让自定义恶魔（1000..1199）也能被找到并接收「不在场身份」发放。
- 【悟道者 / 提线木偶 · 认知皮与强制入场冲突】`BOTC_PickCogAllowed` 原本只 k=0（酒鬼）检查「认知皮不能是已在场真实角色」，k=2（悟道者）和 k=3（提线木偶）只检查阵营不检查重复——强制入场角色已真实在场时，说书人仍能选它当悟道者 / 提线木偶的认知皮，导致同一角色既是真实角色又是认知皮。修复：k=0/k=2/k=3 统一加「已在场真实角色不可再当认知皮」检查；自定义板（board 7）虽然跳过阵营限制，但这个重复检查不再跳过。k=1（疯子认知恶魔）不做此检查——恶魔在场与否由疯子自己的假刀流程处理。
- 【g_seatColor 标注修正】`g_seatColor` 的 `[SEAT]` 标注改为 `[PLAYER]`（注释明确写「按格子位置记，不随换座位对调」），消除 check 报错。
- 【彩名 · 标签原样显示】`BOTC_ValidColorName` 原本用 0 起算的索引调 Galaxy 的 `StringSub`（实际为 1 起算，与同文件 `BOTC_ChatNoColor` / `BOTC_NameCloseColor` 一致），索引错位导致校验函数实际上不匹配任何标签，非法输入（如 `<c val="rrggbb">` 占位符示例）被误判为合法、标签原样入库，SC2 引擎解析失败时标签当纯文本显示。修复：把 `BOTC_ValidColorName` 从 0 起算改成 1 起算，非法十六进制的标签现在会被拦截并提示「名字只支持 `<c val="RRGGBB">文字</c>` 颜色标签」。

## 2026-12-13

### 角色与机制
- 【自定义角色 · 配板修正】自定义角色编辑器新增「配板修正设置」入口按钮（仅镇民/外来者/爪牙/恶魔显示，传奇/奇遇隐藏），移到「能力文本1」输入框右侧（x=1640, y=320，输入框从宽 900 缩到 620 腾出空间）。打开独立弹窗配置两类修正：① 数量修正（阵营只剩**外来者/爪牙**两类，**删除镇民**；数量按钮 6 个：-2/-1/+0/+1/+2/**±任意**，±任意特殊值 -99 代表说书人自由决定），最多 6 条，同阵营同数量去重，② 强制入场角色（从全部可配板角色 0..178 + 1000..1199 中选，按镇民/外来者/爪牙/恶魔 4 类分页网格，最多 8 个）。修正绑定在自定义角色上，只有该角色被选入 g_rsPick 时才生效。**OR 显示**：同一阵营多条数量合并为「-1或+1外来者」「+0~1爪牙」「任意数量外来者」形式（帮助弹窗和剧本角色表自动追加 `[+1爪牙，-1外来者]` 后缀，多项用中文逗号分隔，顺序外来者→爪牙→强制入场角色，强制入场角色前缀 `+`）。**OR 随机选一条**（用户确认）：同一阵营多条数量时配板系统随机选一条应用。**±任意不自动算名额**：说书人手动把控。**镇民自动转换**：-外来者/-爪牙 自动转为 +镇民；+外来者/+爪牙 自动从镇民名额扣（保持总数不变，即 +爪牙 从镇民池抽、+外来者 也从镇民池抽）。强制入场在手动勾选（BOTC_RsToggle）和随机配板（BOTC_RsRandom）两条路径自动联动勾上/取消。数据按 idx 两位数字编码持久化到 bank（ac/aj/ad/fc/ff 前缀）。**剧本完整性校验**：新增 BOTC_CustomValidateReady，点「选用此剧本」时检查 ① 自定义角色配置的强制入场角色是否都在剧本里、② 暴风捕手（113）保护的角色（g_cStormRole）是否在剧本里、③ 巡山人（77）在场时落难少女（82）是否在剧本里；缺失时提示具体缺哪个、由谁强制入场，允许保存但禁止选用。**√ 标记修复**：强制入场角色弹窗的候选图标渲染时正确遍历 g_cForce 列表，已选角色显示 √ 标记层（原代码注释说「打 √」但实际直接 false 隐藏，从未反馈选中状态）。
- 【传奇 / 奇遇 · 各扩到 4 个】自定义剧本（板 7）的传奇（team=4）、奇遇（team=5）从各 2 个扩到各 4 个。`g_boardLegacy` 从 19×6 扩到 19×8，所有引用步长从 `* 6` 改为 `* 8`；右侧已选面板从 35 槽扩到 39 槽（16 镇民 + 5 外来者 + 5 爪牙 + 5 恶魔 + 4 传奇 + 4 奇遇），`BOTC_CatCap`、`BOTC_CustomSlotRow/Col/Base/Max`、`BOTC_CustomToggle` 上限与提示文案同步更新；自定义板开局按 `g_legendN` / `g_miracleN` 分别计数，各自满 4 后跳过多余的同阵营角色。`g_boardLegacy` 扩容须严格保留步长，`g_firstInfoSrc` 仍用 `* 6` 不得误改。
- 【夜序视图 · 分段线精简】夜序视图（BOTC_NightOrderRender）删除「—— 恶魔角色行动开始 ——」（首夜 15 / 其他夜 46）与「—— 保护类角色行动开始 ——」（其他夜 25）两条分隔线，仅保留「—— 信息类角色行动开始 ——」一条。
- 【通用 token · 图标下线】token 22（死亡·夜间其他）、176（原「无敌」更名「免死」）、224（失去能力）的图标清空改为只显示文字：`g_tokIcon[22/176/224] = ""`，`BOTC_DeathBlocker` / `BOTC_PsyKill` 等引用文案同步从「无敌」改为「免死」。
- 【自定义传奇 / 奇遇 · 角色表显示】BOTC_LegacyRender 在内置 0..178 扫描之外追加一段 r=1000..1199，把自定义传奇 / 奇遇角色也铺进「传奇 / 奇遇」角色表页（名字非空才显示）。
- 【自定义角色 · 夜序提示插入】BOTC_WakeListHint 在同一夜序值下追加扫描 r=1000..1199，把自定义角色按夜序值插入正确位置（而非全部追加末尾）；被打通用 token 224「失去能力」的自定义角色不再出现。自定义角色被唤醒时说书人私聊与公屏同步提示「已唤醒 X（自定义角色）」。
- 【守夜人 × 涡流/活尸 · 错误信息】守夜人（128）确认目标后，若本人带「信息错误」（BOTC_InfoErrorOn：涡流 84 / 活尸 / 熊孩子 170，僧侣保护除外），不再把「真守夜人是 X」直接发给目标：一次性机会照常消耗（token 147），改为挂起等待说书人在魔典上点一名「假守夜人 Y」。新增 g_nwFakeBy（真守夜人座位）/ g_nwFakeTo（目标座位），并给说书人开点座位通道（g_skillPicking[1]）。说书人点到存活且非真守夜人的在场玩家 Y 后，系统把「Y 是守夜人」发给目标，私聊记录真实守夜人是谁；点到死亡玩家、真守夜人本人、空座均拒绝并提示改点。中毒 / 酒鬼 / 提线木偶仍按能力失效优先处理（目标什么都收不到）。NightSkillReset 跨夜清挂起状态。
- 【黑名单内嵌主脚本 · 移除私有 mod】地图不再依赖任何私有 mod（原 `bnet:BOTC1/1.0/188805` 私有依赖与本地 `file:Mods\BOTC_Private` 路径全部拆除），`DocumentInfo` 只保留虚空之遗战役一个官方依赖。黑名单功能从私有依赖迁移到主脚本 `scripts/BOTC.galaxy`：新增全局数组 `g_banHandle[32]` / `g_banHandleN`，名单直接写在 `BOTC_Init()` 末尾；新增 `BOTC_BanCheck()` 在开局时遍历真人座位 2..13，按 Battle.net 句柄子串匹配（区分大小写）命中即公屏播报「【黑名单】XXX 已被移出游戏。」并踢出。以后增删条目直接改主脚本重新构建即可，不再需要生成 / 上传私有 mod。同步删除 `private/` 模板与生成目录、`tools/private_dependency.py`、构建脚本的私有依赖注入分支、`data/private/ban_handles.txt`。

### 界面与操作
- 【传奇 / 奇遇播报合并】原「【传奇角色】本局有：…」与「【奇遇角色】本局有：…」两条播报合并为一条「【流程】本局的传奇/奇遇角色有：…」（team=4 + team=5 合并列出），并改走 BOTC_PubAnnounceWrap 自动换行避免列表溢出；播报时机提前到暴风捕手保护规则播报之前。
- 【革命者移除 · 不再弹面板】玩家拒绝结伴（BOTC_RevConsentClick）、说书人取消技能（BOTC_SkillCancel）、天使被移除（BOTC_MiUserCancelApply）三处导致本局移除传奇角色时，不再把「添加传奇角色」面板弹给说书人（BOTC_LegacyPanelRender 改为 BOTC_LegacyPanelHide）。
- 【自定义角色编辑器 · 布局调整】夜间行动顺序与能力类型两个下拉框移到自定义角色图标预览框右侧并排显示（x=1120 / 1400），「能力限一次」按钮位置不变；下拉选项「每个夜晚*（第二夜起）」去除括号文字仅保留「每个夜晚*」；「能力限一次」勾选符号从「☑」改为「√」（U+221A，避免星际原生字体渲染成问号）。未选择角色时点这三个按钮统一提示「先选一个要编辑的自定义角色」。
- 【自定义角色 · 允许重名】BOTC_CMgrCaptureEdits 去除角色名查重（BOTC_CMgrNameDup）分支，同名角色直接写入，不再拒绝。
- 【说书人标识 · 位置右移】选剧本页「当前说书人」提示框（g_preDlg）锚定方式从 `c_anchorTop`（顶部中央，居中）改为 `c_anchorTopLeft`（左上角直接定位），坐标 `x=1000, y=24`，紧贴 DLC 剧本按钮（x=760..980）右侧；label 内部 x 从 600 改回 0（相对对话框左边缘），修复文字被对话框右边界裁掉导致整块标识看不见的 bug。
- 【自定义剧本页 · 底部槽位按钮重排】底部 1..6 槽位按钮从 x=1260 起改为 x=540 起（间距 70）；右侧动作按钮（清空剧本 / 保存剧本 / 选用剧本 / 返回）随槽位右移避让统一挪到 x=980 / 1120 / 1260 / 1440，与槽位第 6 个（x=884..948）之间留 26px 间隙；「选用此剧本」文案精简为「选用剧本」。
- 【右侧已选面板 · 槽位行 Y 拆分】右侧槽位行 Y 按阵营严格拆分三行：恶魔 26..30 保持 Y=636、传奇 31..34 下移到 Y=756、奇遇 35..38 下移到 Y=876（此前 s<35 一把把恶魔和传奇裹进同一行，导致重叠）。分类标题 Y 保持 608 / 728 / 848 不变（标题在槽位行上方 28px 自然对齐）。
- 【说书人魔典 · 「胜负」按钮更名「宣布胜负」】魔典上的说书人胜负控制入口按钮从「胜负」改为「宣布胜负」，功能不变。
- 【胜负锁定 · 按钮迁移到说书人工具面板】原胜负弹窗（g_winAdminDlg）左侧的「锁定」按钮整体移除，胜负弹窗改为只放置善良胜利 / 邪恶胜利 / 平局 / 关闭四个按钮，提示文案改为「锁定胜负在说书人工具面板里」。「锁定胜负」按钮迁到说书人工具面板（g_specDlg）第二行右侧（x=885, y=196），与「伪造魔典」并排；点击逻辑独立于胜负弹窗开不开，直接切换 g_winLocked 并刷新按钮文本（√ 锁定胜负 / 锁定胜负）；工具面板打开时按当前 g_winLocked 状态刷新按钮文本。

### Bug 修复
- 【自定义角色 · 被各角色选择面板拒绝】全脚本扫描并批量修复 20+ 处硬编码 `r > 174` 守卫，统一改为 `r < 0 || (r > 174 && r < 1000) || r > 1199`，放行 1000..1199 自定义角色。覆盖路径：① 能力判定总入口 BOTC_HasAbility、通用名字渲染 BOTC_RoleNameSafe、通用获得能力入口 BOTC_AttachGrant / BOTC_AttachGrantOrNest；② 借来能力的夜序 / 唤醒 BOTC_BorrowedWakeAllowed / BOTC_GrantNightOrder / BOTC_GrantWakeOrder；③ 筑梦师 BOTC_ManInfoDreamer、失忆者 BOTC_AmneCanPickRole、科学怪人 BOTC_BoffinRoleAllowed / BOTC_BoffinNestedPick / BOTC_BoffinActiveFor、姑获鸟 BOTC_GuhuoRoleAllowed / BOTC_GuhuoExecCheck、偃师 BOTC_YanshiPickRoleAllowed / BOTC_YanshiPick / BOTC_YanshiPickResult、疯子假能力 BOTC_LunFakeRoleAllowed / BOTC_LunFakeAbilPick / BOTC_LunFakeNightOrder、召唤师 BOTC_SummonerCanUseRole、酿酒师 BOTC_BrewerRoleAllowed / BOTC_BrewerOpen / 发送 / 首次信息、哲学家 BOTC_PhiloPick、侍臣 BOTC_CourtierPick；④ 国王 BOTC_KingAnswer、暴风捕手 BOTC_SpecStormPick、变脸师 BOTC_FaceMarkSet、小精灵 BOTC_PixieAskOpen / BOTC_GridBuildOnlyRole、认知偏差 BOTC_PickCogAllowed、狸猫 BOTC_LimaoSpyPick、瘟疫医生 BOTC_PlagueDoctorSetRole / BOTC_PlagueDoctorBaronPick / BOTC_PlagueDoctorPick、唤醒阻断理由 BOTC_WakeBlockStr、身份转变名字 BOTC_TransitionRoleName、酿酒师信息面板回填 BOTC_PickModeRoleAllowed mode 63。此前这些面板点了自定义角色后要么被直接拦截、要么选中状态不生效（显示"未选择"），现在全部能正常选中和显示名字。
- 【自定义角色 · 退出再进全部消失】进图时 `BOTC_CRolesLoadBank()` 原本在 `g_teller` 仍是默认值 1 时执行，读到的是玩家 1 的空 bank；而 `g_teller` 要到之后的 `BOTC_InitMode()` 才改成真实说书人座位，自定义角色却按说书人自己的账号 bank 保存，导致非 1 号位说书人退出游戏重进后角色全部丢失（重开本局因内存保留而正常）。修复：把 `BOTC_CRolesLoadBank()` 移到 `BOTC_InitMode()` 之后执行，确保读到说书人自己的 bank。
- 【自定义恶魔 · 被误判为非恶魔导致善良胜】`BOTC_CRolesLoadBank()` 中「修复旧版类型被重置」的条件从 `team >= 0 && team <= 3` 改为 `team == 0`。旧条件会把 team=3（恶魔）的自定义角色在图标为传奇 / 奇遇图标（130 私货商人 team=5、176 灯神 team=4）时强制改成 team=4（传奇），导致 CheckWin 中 `BOTC_RoleTeam(r) == 3` 失效、自定义恶魔被当成非恶魔，场上无其他官方恶魔时天亮直接判善良胜。现在只在 team=0（旧存档被误清成镇民）时才还原为传奇，team=3 的自定义恶魔不再被误改。
- 【强制入场角色选择面板 · 构建报错】`BOTC_CForcePickRender` 函数内在执行语句中间的 `{ }` 块里声明了局部变量 `inList` / `j`，违反 Galaxy「局部变量必须声明在函数执行语句之前」的限制，导致整个函数解析失败并连带 `BOTC_NomUI`、`BOTC_TokClearAll` 等一批函数报「已声明但未找到函数体」。已把两个变量声明挪到函数顶部修复，check 恢复通过。
- 【自定义角色 · 配板修正私聊提醒】说书人点【随机配板】后，新增 BOTC_RsAdjReport 扫描所有被抽中（g_rsPick）的自定义角色 1000..1199，把每个自定义角色携带的「数量修正」（外来者/爪牙 ±N 或 ±任意）和「强制入场角色列表」写入说书人私聊频道（【配板修正】前缀），便于核对本次生效的修正。该前缀同步加入 BOTC_PmDealClear 清理列表，反复随机配板不堆积旧提示。
- 【自定义角色 · 强制入场等量替换】随机配板（BOTC_RsRandom）的强制入场逻辑原本只做 `g_rsPick[fr2] = true` 硬塞，导致总数超过 g_seatN、BOTC_RsApply 数量校验失败、强制入场角色（如洗衣妇）实际发不出来。修复：从同阵营已抽中的普通角色里随机踢掉 1 个（蓄水池抽样），保持总数 g_seatN 不变；保护已抽中的自定义角色（1000..1199）不被踢掉。
- 【自定义角色 · 外来者/爪牙修正校准】BOTC_RsRandomSyncOutsiders 原本只校准外来者 ↔ 镇民；自定义角色大概率被分到镇民类、要到最后一轮才被抽中，此时外来者和爪牙早已按旧配额抽完，数量修正来不及生效。扩展该函数同时校准爪牙 ↔ 镇民：抽取循环结束后重算 BOTC_RsQuotaUpdate，再用随机互换把实际抽中数量调整到目标配额。
- 【军团（94）· 胜利与提醒】① 有发动能力的报丧女妖（g_bansheePower）在场时，军团局统一走普通局分支（alive ≤ 2 → 邪恶胜）；② 无发动能力报丧女妖时，场上善良玩家 ≤ 1 一次性私聊提醒说书人「善良阵营已无法获胜，可以直接宣布邪恶阵营获胜」（新增 g_legionGoodWarned 每局去重，不自动触发胜利）；③ 军团首夜互认完成后追加私聊提醒「说书人可以不向军团提供恶魔的伪装」。
- 【僵怖（43）· 假死判定统一】假死的僵怖在绝大多数情况下算作已死亡，统一以下判定从 BOTC_SeatDead 改为 BOTC_SeatRegDead（g_zombFake 登记为死亡）：① 共用邻居查找 BOTC_EmpathNeighbor——影响共情者/厨师/诺-达鲺/异教领袖/混沌/亡骨魔/提线木偶，不再把假死僵怖当存活邻居暴露身份；② 茶艺师保护判定 BOTC_TeaLadyProtects 与 token 同步 BOTC_TeaLadySync。投票/提名/死人票/公开存活人数此前已用 BOTC_SeatRegDead 口径。
- 【教授（30）· 目标口径】教授必须选择已公开死亡（红叉/黑叉）的玩家：目标无 BOTC_PublicDead 时提示「只能选择已经死亡的玩家：这个座位还活着，请重新选择」。蓝叉（已退出游戏）由 BOTC_ProfessorResolve 内部拦截。允许教授选择假死僵怖（白天假死已打公开红叉，BOTC_PublicDead 自然返回 true），但教授只能复活镇民、僵怖是恶魔，选中后一次性能力照常消耗且无事发生（走 !BOTC_RegIsTownsfolk 分支私聊说书人「不是镇民，没有复活」）。
- 【选存活目标角色 · 假死僵怖自动排除】侍女（24）/巡山人（77）/半兽人（107）/画皮（155）/掮客（159）等「必须选存活」角色与月之子（36）/呆瓜（63）声称选目标，统一由 BOTC_TargetMustBeLiving + BOTC_TargetIsLiving 拦截：g_zombFake 的假死僵怖返回 false，提示「只能选择存活的玩家：这个座位已经死亡」，与普通死亡玩家提示一致，不暴露僵怖身份。

### 界面与操作（补）
- 【配板修正弹窗 · 布局修复】① 「±任意」数量按钮（x=870）与「添加修正」按钮（x=900）水平重叠 100px——把「添加修正」「清空修正」整体下移到 y=420 一行（x=330 / 560），与数量按钮行（y=360）垂直错开；② 「选择角色加入强制入场...」按钮宽 260 文字被截断为省略号——加宽到 480（x=120, w=480），「清空强制入场」右移到 x=630 避让。
- 【强制入场角色选择弹窗 · 选人即返回 + 自动过滤】① 勾选一个新角色加入强制入场后自动关闭弹窗返回配板修正页面（已选过的角色再次点击是「移除」，仍留在弹窗内继续调整）；② 下次打开弹窗时已在强制入场列表里的角色不再显示在候选格（新增 BOTC_CForcePickVisibleRole 按过滤后可见序号返回真实角色，渲染与点击路由统一走该函数，保证「点的格 = 渲染的角色」一致）。

## 2026-12-12

### 角色与机制
- 【夜序对齐 · 钟楼百科总表】对照钟楼百科「夜晚行动顺序一览」逐行校正 5 处夜序位次：帽匠（120）首夜位次从 3 改为 0（他死于白天才开茶会，首夜不唤醒，其他夜仍在第 4 位处理）；画皮（155）首夜从 24 挪到 28（痢蛭之后、限之前）；蛊雕（162）首夜从 26 挪到 32（寡妇之后、侍臣之前）；食人魔（148）首夜从 28 挪到 80（间谍之后、女祭司之前，此前错位到传教士段）；入殓师（166）补上其他夜位次 37（逆臣之后、红唇女郎之前，此前完全没接入夜序，变恶魔后只能说书人手动点）。位次取相邻空号以避免与已有赋值撞号，百科相对顺序不变。
- 【夜序撞车 · 二次对齐】消除同一位次重复占用：酿酒师（172）首夜从 26 挪到 49（典狱长之后、熊孩子之前，此前与小怪宝撞号）；偃师（171）首夜从 87 挪到 89（维齐尔之后，此前与利维坦公开宣告撞号，死亡触发的交换排到首夜最末语义更合理）；掮客（159）其他夜从 4 挪到 6（罂粟之后、水手之前，此前与帽匠撞号）；画皮（155）其他夜从 24 挪到 21（狸猫与赌徒之间，此前与舞蛇人撞号，仍保持夜间前段）。利维坦其他夜第 8 位为相克局动态行为（BOTC_LeviathanSpecialSync），保留不动。
- 【利维坦 · 逐天天数播报】利维坦改为每个天亮公播「利维坦在场，现在是第 N 个白天。」，不再只在首次出现时播一次。首次播报门槛：必须利维坦真实、存活、未中毒 / 未醉酒且能力生效才触发首次播报；首次播报完成后（新增 g_levDayAnnounced 状态），此后直到游戏结束每个白天都播，即使利维坦随后中毒 / 醉酒 / 离场 / 被处决 / 换身份 / 被新利维坦接管也不停止、也不重新首次播报。新一局重置首次播报状态。旧的「按座位去重只播一次」逻辑（g_levAnnouncedSeat）已整体移除。
- 【首夜标记放置阶段 · 代码归拢】把「游戏正式开始后、第 1 夜黄昏之前」只锁数据、不唤醒、不播报的一次性标记集中为独立函数 BOTC_FirstNightMarkerSetup()：落难少女相克中毒结算（BOTC_DamselPoisonSync）、何方教众首夜设置（村夫醉酒 / 暴风捕手，BOTC_HfSetupFirstNight）、酒鬼 / 中毒占卜师的假干扰项（BOTC_FtFakeSync）。小怪宝检测、私货商人 / 传奇播报、革命者登记等需要唤醒或公开的步骤未归入，仍留在 BOTC_GameStart 原位。
- 【其他夜晚标记放置阶段 · 代码归拢】与首夜对称，每晚黄昏进入时、所有中毒 / 醉酒到期清理之前，新增独立函数 BOTC_OtherNightMarkerSetup()，先统一清掉「上一夜放置、只活到本黄昏」的旧标记：蛊雕（162）的蛊毒（198）与盘璇（200）（由本晚蛊雕自己的唤醒重放）、限（158）的「大限将至 / 中毒」（168 / 169，本黄昏所有镇民恢复健康）。原 BOTC_DuskResolve 顶端的 BOTC_GudiaoDuskClear() / BOTC_XaanPoisonClear() 两行调用替换为一次 BOTC_OtherNightMarkerSetup()，行为不变。
- 【蛊雕 · 其他夜位次对齐百科】蛊雕（162）其他夜位次从 1（其他夜最顶端，原「先施加蛊毒再让目标使用能力」的有意提前）改回 13，对齐百科第 15 位口径：投毒者（12）之后、旅店老板（14）之前。此后排在蛊雕前面的角色（水手 / 工程师 / 传教士等）当晚行动时读到的是蛊毒交换前的阵营，与百科一致；排在蛊雕后面的角色读到的仍是蛊毒交换后的阵营。
- 【信息类角色行动开始 · 锚点】新增百科「夜晚行动顺序一览」中部那条非角色占位行。新增两个锚点常量 g_infoPhaseAnchorFirst = 53（洗衣妇之前）、g_infoPhaseAnchorOther = 94（共情者之前）；夜序视图（BOTC_NightOrderRender）在左栏首夜、右栏其他夜的对应位次处各画一行灰字分隔线「—— 信息类角色行动开始 ——」（新增 BOTC_NightOrderDivider 画行函数）。用途：以后给自定义角色（1000+）定义为信息类时，把它的唤醒位次插在锚点之后（首夜 53 之后、其他夜 94 之后），即自动归入「信息类角色段」，无需另建阶段。
- 【分段锚点 · 恶魔类 / 保护类】BOTC_NightOrderDivider 改为接受 label 参数（不再写死「信息类」），新增两条分段锚点常量并在夜序视图画线：① 恶魔角色行动开始——首夜锚点 15（疯子 / 恶魔信息暴露之前）、其他夜锚点 46（小恶魔之前，即其他夜第一个刀人恶魔）；② 保护类角色行动开始——仅其他夜锚点 25（僧侣之前，即其他夜第一个保护类角色；首夜无保护类分段故不画线）。用途：以后给自定义恶魔（1000+）定义为刀人类时插在 46 之后、自定义保护类角色时插在其他夜 25 之后，即自动归入对应分段。
- 【自定义角色 · 角色能力定义】自定义角色编辑器新增「角色能力定义」块（位于图标预览右侧），含 2 个自绘下拉 + 1 个勾选：① 夜间行动顺序（没有行动 / 首个夜晚 / 每个夜晚 / 每个夜晚*（第二夜起））；② 能力类型——镇民可选（没有能力 / 获得信息 / 发起保护 / 主动功能 / 获得能力），爪牙可选（没有能力 / 获得信息 / 主动功能），非镇民非爪牙（外来者 / 恶魔 / 传奇 / 奇遇）整个块隐藏；③ 「能力限一次」勾选（仅镇民 / 爪牙显示，默认不勾）。新增状态 g_cRoleNightMode / g_cRoleAbility / g_cRoleOnce 按槽位存储，bank 持久化 key nm/ab/oc。方案 B 自动夜序插入：BOTC_CCustomRoleNightApply 按「夜间行动顺序 × 阵营 × 能力类型」把位次写入 g_noAllFirst/Other——镇民获得信息取信息类锚点（53/94）、发起保护取保护类锚点（其他夜 25）、主动功能取巡山人锚点（52/92）、获得能力取哲学家锚点（6/3）；爪牙获得信息取间谍锚点（79/115）、主动功能取女巫/洗脑师之间（40/30）；自定义恶魔默认每个夜晚*（其他夜 46）；外来者/传奇/奇遇不占夜序。读取守卫 BOTC_NoFirstOf/NoOtherOf/NightOrder 从「仅 0..174」扩到「0..174 或 1000..1199」，g_noAllFirst/Other 数组从 176 扩容到 1200，使自定义角色能被夜序表读到。
- 【自定义角色 · 夜序视图显示 + 自动唤醒】① 夜序视图（BOTC_NightOrderRender）showRole 从 bool[175] 扩到 bool[1200]，左栏首夜 / 右栏其他夜的角色扫描循环各追加一段 r=1000..1199；判定口径：自定义角色在当前板子（g_boardRole）或实际发到玩家身上（g_mark）、名字非空、且夜序位次非 0（配过能力定义），才列入视图。② 夜晚自动唤醒循环的 3 处守卫从「仅 r=0..174」扩到「0..174 或 1000..1199」：BOTC_CanWakeAt（[L51742]）、BOTC_NightNext 主循环（[L70095]）、插入唤醒循环（[L70125]），使配过「夜间行动顺序」的自定义角色能按锚点位次被夜晚自动唤醒。
- 【通用 token · 失去能力】新增 token 224「失去能力」（短名「失去能力」、图标复用 botc_tk09.dds、g_tokRole = -1 不绑任何角色）。与现有角色专属「失去能力（XX）」（98 巡山人 / 99 工程师 / 104 灵言师等）不冲突：专属 token 仍走各角色自己的清理逻辑；本通用 token 供自定义一次性能力角色用完能力后统一打这个标记，也供说书人手动给任意角色标记「失去能力」。已接入失效判定：BOTC_CanWakeAt 在 BOTC_NightLimitUsed 之后新增 tokOn[...224] 判定，打了这个通用标记的角色无论原本是哪个角色、是否自定义角色，都不再被夜间唤醒。
- 【通用 token · 按剧本显隐 + 手动放行】token 22（死亡（夜间·其他）、图标 botc_tk46.dds 复用珀死亡 token）、176（无敌、图标 botc_tk07.dds）、224（失去能力）从「永久从手动面板拦截」改为「按剧本是否含自定义角色放行」：新增辅助函数 BOTC_HasCustomRoleOnBoard 扫描当前板子 g_boardRole 是否含 1000..1199；有自定义角色的说书人 token 面板列出这 3 个通用 token、可手动打 / 撤；纯官方剧本这 3 个 token 整面板隐藏，避免干扰常规局的 token 选择。22 / 176 原被 BOTC_TokVisibleFor 永久拦截（仅系统 / 死亡流程自动使用），本次移除该拦截、改按自定义角色在场放行。
- 【自定义一次性角色 · 发动确认弹窗】勾选「能力限一次」的自定义角色（g_cRoleOnce[r] == true、r 在 1000..1199）接入现有限次发动弹窗体系（复用侍臣/女裁缝那套「是否发动能力？」是/否框）：① BOTC_NightLimitRole 扩展为「r 在 1000..1199 且 g_cRoleOnce 为 true」也算限次角色，唤醒时弹是/否框；② BOTC_NightLimitUsed 扩展为「打过通用 token 224 就算用过」；③ BOTC_LimitedAccept 自定义分支：玩家点「是」→ 直接打 token 224「失去能力」收口、私聊说书人「已发动、机会用完」、不开子面板（自定义角色无代码级目标逻辑）；④ BOTC_LimitedDecline 通用分支：玩家点「否」→ 保留本局机会、私聊说书人「该玩家当夜选择不发动」。
- 【自定义「首个夜晚」角色 · 座位首夜修复】① BOTC_NightOrderOf 尾部守卫从「仅 r<=174」扩到「0..174 或 1000..1199」，让自定义角色不再被硬拦返回 0，自然落到已有的「座位首夜」分支（g_nightNum <= g_seatFirstNight[q] 时按 g_noAllFirst 唤醒一次）；② BOTC_SetSeatRole 在写入 g_mark 后，若说书人正式开局后把某座位改成 1000+ 自定义角色，把 g_seatFirstNight[seat] 记为当前 g_nightNum——这样第 N 夜（N>1）才获得「首个夜晚」自定义角色时，第 N 夜按首夜夜序唤醒一次，第 N+1 夜起读 g_noAllOther（=0）不再唤醒。配板阶段（g_started==false）不记，首夜仍由全局第 1 夜统一处理。
- 【通用「失去能力」token 224 · 生命周期】① 换身份清：BOTC_SetSeatRole 在写入 g_mark 后，若旧身份 != 新身份，清掉该座位的 token 224——旧身份用掉的一次性机会不跟到新身份上，新身份若是限次角色由新身份自己的流程重新打；② 复活清：BOTC_ClearDeath（所有复活路径统一入口）清掉该座位的 token 224——复活 = 重新进场，之前用掉的一次性机会恢复，下一夜重新参与唤醒判定。两处清理不分官方角色还是 1000+ 自定义角色，一律生效。

### 界面与操作
- 【说书人工具 · 「标记能力使用」按钮下线】说书人工具面板第二行的「标记能力使用」按钮整体删除：按钮创建、两处点击分支、BOTC_SpecClose / BOTC_SpecOpen 显隐调用、BOTC_SpecToolCancel 的等待状态分支、点圆桌座位切换「失去能力」token 的座位点击分支、新局初始化重置行，以及配套的 BOTC_MarkUseToggleSeat / BOTC_LoseTokOfRole 函数体与 forward 声明全部移除；g_specMarkBtn / g_markUseMode 变量声明同步清除。「伪造魔典」按钮从 x=885 平移到 x=600 填补原位置，不再留下空白。失去能力 token 仍可通过 token 面板手动打 / 撤，说书人不会被强制使用该入口。
- 【换说书人 · 队列申请重构】选剧本页新增【换说书人】按钮：玩家点 = 向说书人发出互换申请（进队列），说书人点 = 从在场玩家列表里直接指定一人互换。队列 FIFO，说书人右下角弹窗逐位处理，队首 15 秒未操作默认拒绝；被拒绝的申请人进入 15 秒 CD；进入剧本 / 取名阶段自动清空队列与弹窗。
- 【换座位 / 让位功能整体下线】原【换座位】【让位】【申请当说书人】入口全部切断；相关点击分支仅保留空函数签名与空对话框句柄，避免悬空引用。说书人退出后的自动继承（BOTC_TellerHandover）仍按原有规则保留。
- 【积分商店 · 积分不足提示去重】选剧本页（商店面板打开期间）购买彩色名称积分不足时，公聊每人只播报一次「积分不足 1000，无法购买【彩色名称】。」，关闭商店或换局后重新打开可再次触发；游戏内不再触发商店，走原有私聊频道提示仅本人可见。
- 【积分商店 · 剧本外提示分流】选剧本页与取名阶段（私聊频道关闭）购买彩色名称积分不足时，统一走公聊播报并按人去重；游戏正式开始后剧本内购买积分不足，直接写入该玩家私聊框（系统消息），仅本人可见，不再走 BOTC_Notice 的阶段路由。
- 【换说书人 · 按钮开关】选剧本页【换说书人】按钮在说书人主动弹出在场玩家列表时，再次点击同一按钮直接收起弹窗，不再重复渲染列表；点列表玩家或【关闭】按钮的原有行为不变。
- 【token 面板 · 布局还原与居中】token 添加弹窗加宽到 1320×640，格子从 182×124 还原为 83×83，7 列网格在宽弹窗内水平居中；搜索框、「清空搜索」「关闭」按钮、翻页行（上一页 / 下一页 / 页码）、「清除全部」与 8 个分类页签同步挪位适配新高度，长 token 名不再被右侧切边。
- 【取名阶段 · 保留菜单按钮】取名阶段右上角【菜单】按钮始终显示，玩家可随时离开 / 返回大厅，不再被 BOTC_HideAllUI 一并隐藏。
- 【日志搜索栏 · X 清空按钮】日志顶部搜索框右侧新增 X 按钮：点击立即清空关键词输入框，恢复完整日志列表，无需手动删字；搜索框宽度相应收窄适配。
- 【圣洁之魂（89）· 「禁止邪恶」标记按格发放】token 107 不再挂在说书人格（格 1）上，改为按格 2..13 扫描，对每个真实阵营为善良的在场座位逐格放 / 撤：场上邪恶人数 ≥ 开局设置 +1 时给所有善良玩家打「禁止邪恶」，邪恶人数回落到开局设置及以下时统一撤掉；新转善良的人立即获得标记，阵营变化的人同步移除。
- 【魔典 · 说书人格 token 小格下线】圣洁之魂的「禁止邪恶」改放到善良玩家格之后，说书人格（格 1）不再挂任何 token；魔典右上角原来展示说书人格 token 的 3 组 g_sayChipImg/g_sayChip 小格已从创建列表与渲染循环中整体摘除，数组声明保留为注释占位避免悬空引用。
- 【token 面板 · 排序规则简化】删除原「善良/邪恶 → 是X → 按来源分死亡/无敌」15 类分组排序（BOTC_TokSortCat 函数整体移除），现在所有 token 统一按名称 StringCompare 升序排列，名称相同按槽位号升序；token 都已有分类图标，分组不再有区分意义。查看座位时的 token 列表输出顺序同步改为按名称升序。
- 【选剧本页 · 新增 DLC 剧本分类】选剧本页一级分类从「官方剧本 / 民间剧本 / 华灯初上」扩展为第四个「DLC剧本」按钮（位于华灯初上右侧，x=760，220×48）。新增 g_boardTabDlc 按钮创建、点击切换 g_boardPage=4、倒计时拦截、渲染高亮【】标记、自定义剧本页隐藏等全套接线，三个传奇角色（邪恶茶会 173 / 天使 177 / 革命者 178）挂接循环从 i<=17 扩到 i<=18。DLC 分类用于使用非官方剧本角色，约定角色编号从 300 起。
- 【首个 DLC 剧本 · 西西里村（18 号板）】新增 18 号板「西西里村」：BOTC_BoardCount 从 17 改 18，板名 / 玩家难度 3 / 说书人难度 4 / 封面占位 botc_board_xili.dds（图待导入）全部接通；BOTC_BoardAtSlot 在 DLC 分类 slot 0 映射到板 18，BOTC_BoardPick 守卫从 b>17 扩到 b>18。配套扩容 g_boardRoleN[19] / g_boardRole[4864] / g_boardLegacyN[19] / g_boardLegacy[114] 支持 19 板。当前板上角色清单尚未填入（g_boardRoleN[18]=0），说书人点击卡片会被拦截并公告「角色正在设计中，暂时还不能开局」，不打钩、不触发开始流程；等用户提供 300 起的 25 个非官方角色清单后接入。

### Bug 修复
- 【换说书人 · 13 人满员列表遮挡】选剧本页说书人主动弹出的在场玩家列表，原行距 48 在满员 13 人（12 名其他玩家）时最后一行底边与【关闭】按钮重叠 22px，最后一名玩家按钮被遮。行距收紧为 45，最后一行底边与关闭按钮之间保留 11px 间隙，相邻按钮留 1px 分隔缝。
- 【报丧女妖 · 借能力被恶魔杀不触发】哲学家（56）/ 炼金术士（95）借到报丧女妖（131）能力后被恶魔夜间击杀，死亡结算时 BOTC_SourceGoneCleanup 已先清掉「是哲学家」token /「是炼金术士」token 与借用记录，导致天亮公告 BOTC_BansheeAnnounce 重查 HasAbility(131) 翻 false，双倍提名与免费投票能力永远拿不到。修复：cleanup 清对应 token 之前先打 g_bansheeFromBorrow 快照，天亮公告认该快照位并按借用者本人是否中毒 / 醉酒判生效；真身路径与食人族 / 变脸师 / 失忆者等走 g_grantRoleBy 的借用路径未受影响。
- 【日志序号错位 · 换说书人后名字解析】换说书人后 g_lab 已按槽位重排为连续 1..N，旧硬编码「玩家N → 格子N+1」会把标签 N 错绑到另一格，日志下拉 / 聊天占位名全部错位（1 号玩家要翻到 2 号才看到自己的内容）。修复：BOTC_NameSubstText 改为按当前 g_lab 反查标签 N 所在格子，查不到再回退旧硬编码兜底。

### 其他
- 【本地化字符串 · 导出为可入库文件】把原来锁在 `base/BOTC.SC2Map` 二进制包内部的中文本地化文件 `zhCN.SC2Data/LocalizedData/GameStrings.txt`（含加载屏标题与说明文字 `LoadingScreen/Title`、`LoadingScreen/TextBody`，地图名、PatchNote、HowToPlay 等）原样导出为独立文本文件，放到已被 git 追踪的素材目录 `assets/game/zhCN.SC2Data/LocalizedData/GameStrings.txt`。build 时这份文件会自动覆盖进地图包，最终地图内容不变。此后修改加载屏文字、地图名、PatchNote 等本地化内容，只改这份 txt 即可进 git 并上传 GitHub，不再需要直接改二进制地图包。
- 【原生 UI · APM/CPM 数值彻底隐藏】把 `Observer_LeaderPanels.SC2Layout` 从二进制包导出到 `assets/game/`（可入库），并在原有 `StatInfoFrame Alpha=0`、图片 Alpha=0 的基础上，给此前缺失显式隐藏的 4 个关键点补上 `<Alpha val="0"/>`：`CurrentAPMLabel`、`AverageAPMLabel`（APM 文字数字本身）、`APMFrame`、`CPMFrame`（实际挂载实例）。此前只靠父帧继承 Alpha，游戏运行时会被引擎重算锚点并重新启用，导致右下角绿色 APM 数字偶发冒出来；现在从文字 label 到挂载实例都有显式 Alpha=0，任何情况下都不再显示。

## 2026-12-11

### 角色与机制
- 【随机配板 · 卡扎力 / 堤丰之首 / 限外来者概率】三者在场时的任意外来者数量按角色分别掷骰（100 面骰）：堤丰之首 0 = 20%、1 = 35%、2 = 35%、3 = 10%、4 = 0%；卡扎力 / 限 0 = 15%、1 = 35%、2 = 15%、3 = 35%、4 = 0%；不足上限时超出概率按原收敛规则回并到上限。
- 【食人族 × 陌客】食人族处决陌客能力者时不再弹出阵营鉴定，改为读取真实阵营：默认按善良结算，只有陌客真实阵营已变为邪恶时才按邪恶结算；同时具有间谍能力时优先采用陌客口径，间谍原有的处决裁定仍保留。
- 【教父（39）× 陌客】陌客白天死亡后固定按外来者死亡结算，不再弹窗让说书人选择；教父当晚可据此正常触发杀人资格，其他死者仍按原有登记阵营判断。
- 【教父（39）× 间谍】间谍无论真实阵营如何一律按真实角色类型（爪牙）处理，不再被教父视为外来者触发其杀人能力；陌客仍固定按外来者计入。
- 【罂粟种植者（71）· 涡流局手动邪恶互认】死亡后的邪恶互认改为仅涡流局（在场有恶魔 71）进入逐名手动发送，普通局、军团局和小怪宝无恶魔局仍走原有自动互认流程；手动互认中途取消会明确结束本次互认并提示说书人。
- 【僧侣 × 涡流 × 罂粟】当晚被僧侣保护的罂粟种植者对涡流的「信息错误」免疫：此时罂粟死亡触发的互认不再进入涡流手动弹窗，直接按真恶魔 / 真爪牙名单自动互认；罂粟被僧侣保护挡住、当晚未死亡时不触发互认。
- 【祖母（22）· 后天获能夜位次】哲学家换身、说书人赋予或其他途径在非首夜获得祖母时，改按对应获能夜记录夜序位次，不再套用首夜的恶魔前位次；换座时该记录随座位同步迁移，新局重置。
- 【夜间面板 · 不建议行为拦截】按官方“可以但不建议”条目收紧专用面板：祖母不能得知自己是孙子、小精灵的在场镇民候选排除小精灵自己、赏金猎人和事务官不能得知自己；镜像双子配对排除双方真身是魔术师的目标；疯子的认知身份排除小怪宝，手动认知面板候选同步走同一校验；酒鬼的“以为自己是”排除已经作为真实镇民在场的角色（隐士的酒鬼/疯子认知共用同一规则）。
- 【镇长（12）/ 造谣者（28）· 免死目标预检】镇长替死目标先按夜间恶魔刀口径预检，士兵、僧侣、旅店老板、水手等免死玩家会被拦下换一个人；造谣者确认目标时按“夜间·其他”口径预检，免死目标拦下并回到待选状态，不再打出无效死亡 token。
- 【舞蛇人（49）× 疯子（38）】舞蛇人选到真身是疯子的玩家时按“不是恶魔”处理，不再可能触发交换。
- 【教授（30）· 退出玩家不可作目标】教授的复活目标改为按公开死亡（红叉/黑叉）口径；已退出游戏（蓝叉）的玩家即使挂着公开死亡标记也不能被选中复活，这次提交仍消耗教授的一次性能力。
- 【僧侣（7）· 借能力恶魔保护】被僧侣保护的玩家当晚免疫恶魔造成的中毒效果扩展到借能力场景：姑获鸟（168）处决借到投毒者 / 舞蛇人 / 寡妇 / 限 / 食人族 / 蛊雕的能力，或科学怪人把镇民 / 外来者能力挂到某只恶魔身上，由此产生的中毒 token 也会被僧侣保护挡住；说书人手动打的中毒、非恶魔座位（镇民 / 爪牙）造成的中毒照旧生效。新增 BOTC_HarmTokFromDemon(q, tok) 反查「这枚有害 token 当前是不是由某个恶魔座位在使用」，接入 BOTC_SeatIsPoisonedOther 判定。
- 【提线木偶（93）· 场次门槛】随机配板发牌时，提线木偶只落在总场数 ≥ 10 的玩家身上：若当前座位 < 10 场且存在 ≥ 10 场的爪牙座位，从 ≥ 10 场的座位中按竞选权重加权换过去；所有爪牙座位都不足 10 场时保留原位，不强制移除角色。说书人手动改身份、赋予能力不受此限。
- 【利维坦（127）· 历史目标不可重复】利维坦夜间目标改为按历史名单全部排除：只要之前任一夜选过的存活善良玩家，本次都不能再被选为目标；仅当场上没有其他可选存活善良玩家时才允许再次选已选过的人。历史名单随座位同步、新局重置。
- 【国王（104）× 利维坦】利维坦在场时国王的信息条件改为「本局历史上至少死过一名玩家」，不再要求当天恰好有人死亡；一旦出现死亡，后续每个夜晚国王都按规则获得信息。
- 【首夜不在场身份 · 说书人私聊提醒】游戏正式开始的 10 秒倒计时结束、进入第 1 夜时，说书人私聊频道新增一条汇总提醒：场上有真恶魔则提示「给所有恶魔玩家发放 3 个不在场善良身份」；场上有真疯子则提示「给疯子玩家发放 3 个善良身份」（可用在场身份做假信息）；场上有告密者（或能力层在场）且有真爪牙时则提示「给所有爪牙玩家发放 3 个不在场善良身份」。三者可叠加成一行；均无在场时不发送任何提醒。
- 【角色相克 · 说书人提醒补齐】以下相克点新增私聊/公屏提醒，仅提示说书人手动裁定，不自动改身份、不自动结算：红唇接管小怪宝后锁定照看者、梼杌使提线木偶失能后梼杌得知对应木偶、入殓师即将化恶魔时红唇是否同步转、维齐尔计票时政客票是否算善良、军团计票时政客票是否算邪恶、召唤师召唤姑获鸟后请说书人把召唤师转成一名不在场爪牙、帽匠改出小怪宝时请说书人再选一名玩家变爪牙、小怪宝与罂粟同时在场时爪牙需依次单独唤醒、卡扎力在场时赏金猎人不会带来邪恶镇民、死亡姑获鸟保留主谋能力仍触发主谋加时。
- 【麻脸巫婆（67）· 生死无常改版】麻脸巫婆创造恶魔的当晚，不再立即弹窗选择 0~2 个死者；改为所有恶魔行动结束后自动插入「生死无常」夜序步骤，分两步由说书人裁定：① 多选原本会被恶魔刀命中的目标，选择要阻止谁不死（默认不阻止；若没有候选目标则跳过此步），弹窗新增「全部阻止」按钮可一次性阻止所有候选目标；② 多选任意玩家造成额外死亡，可点【无】取消不选。被阻止的目标不打死亡标记，未被阻止的候选还原成对应恶魔造成的死亡（保留原恶魔的死因来源），额外造成的死亡同样打 token 93。即使麻脸巫婆之后离场、失去能力或死亡，当晚仍可完成结算。
- 【麻脸巫婆（67）· 生死无常提示优化】创造恶魔时的私聊提示文案优化为更清晰的两步流程说明，适配私聊频道的自动换行。
- 【官方相克规则批量核对与修复】按钟楼 wiki「相克规则列表」逐项核对 177 条双方均已实装的相克组合，补齐以下缺口与部分实现：
  - 开局互斥：异端分子（101）与男爵（20）/麻脸巫婆（67）/教父（39）/间谍（18）/寡妇（75）在非自定义板开局被拦截；戏子（改）（169）互斥列表从 5 个扩到 10 个（新增教父 39、麻脸巫婆 67、提线木偶 93、堤丰之首 111、卡扎力 135）。
  - 恶魔/爪牙联动：哈迪寂亚（87）被处决且主谋（42）存活时邪恶直接获胜；两名存活恶魔时红唇（19）从恶魔变回外来者；提线木偶（93）在小怪宝（112）局以当前照看者为锚对齐座位；梼杌（167）换角后失能爪牙立即死亡、处决时街头风琴手（140）有能力则宣布无人被处决；麻脸巫婆（67）/工程师（78）/帽匠（120）改梼杌走同一失能清理路径。
  - 身份与能力层：食人魔（148）对陌客（15）/蛊雕（162）干扰目标发出「得知自己转变为邪恶」通知；调查员（2）首夜信息涉及维齐尔（141）时白天不自动公布维齐尔；麻脸巫婆（67）创造村夫（105）时场上村夫 ≥3 直接拒绝，<3 时提示说书人转移醉酒；姑获鸟（168）不能获得哥布林（99）能力（修正原误排将军 96）；姑获鸟死亡后保留主谋（42）加时能力；入殓师（166）变成哈迪寂亚且场上两名存活哈迪寂亚时自动变回入殓师保持邪恶。
  - 召唤师（150）系列：钟表匠（47）把召唤师当作恶魔计算距离；召唤后存活恶魔 ≥2 且帽匠（120）/卡扎力（135）/麻脸巫婆（67）在场时提示说书人决定当晚死亡；召唤堤丰之首（111）提示邻座/转爪牙安排；第三夜罂粟（86）存活时分流为召唤师选恶魔、说书人定目标；炼金（95）借到召唤师/蛊雕（162）时排除并提示；召唤师召唤姑获鸟（168）后提示说书人把召唤师转成不在场爪牙。
  - 夜序与目标：利维坦（127）选中狸猫（170）的太子时交换角色但不死亡；引路人（156）自动检测选中目标中拥有数学家（50）能力者时，即使恶魔尚未在本夜行动也按「是」告知说书人。
  - 其他：魔术师（136）免疫维齐尔（141）白日免死；维齐尔/军团（94）计票时检测政客（97）投票并提示说书人裁定；卡扎力（135）在场时赏金猎人（90）不生成邪恶镇民 token 15；麻脸巫婆（67）候选排除其创造的邪恶政客（97）。

### 界面与操作
- 【玩家配置 · 面板重构】右上角【竞选角色】按钮更名为【玩家配置】；面板上半部分展示本人星际名称与进图时固定的场次快照（总场次、善良、邪恶、说书人场次、说书人平均分、积分），快照只在进入游戏时取一次，局内进行中或重新开局均不再变化，下一次进图才刷新；下半部分保留原竞选角色七选项下拉框与【关闭（保存）】。
- 【积分商店】玩家配置面板内新增【积分商店】入口按钮，独立面板展示当前可用积分；上架商品【彩色名称】售价 1000 积分、每人限购一次，购买成功后按钮变为「已购买」并扣除 1000 积分；积分不足时按钮置灰并提示积分不足，不允许购买。购买记录存本人账号存档（shop/color），跨局永久有效。
- 【彩色名称 · 解锁门槛调整】自由取名阶段手写 `<c val="RRGGBB">…</c>` 颜色代码的资格，由「账号积分达到 1000」改为「已在积分商店购买【彩色名称】」；未购买时确认取名仍自动过滤颜色标签，渐变彩色按钮会提示先去商店购买。
- 【token 标记面板 · 快速查找】面板新增关键词搜索和 8 个分类页签（常用 / 镇民 / 外来 / 爪牙 / 恶魔 / 其他 / 已标记 / 全部），默认「常用」只列出通用 token、最近手动添加的最多 16 个和当前座位已标记的 token；输入关键词时自动切到「全部」，支持按 token 全名、短名和来源角色匹配，并显示匹配总数与空结果提示。搜索词、分类和最近使用按玩家独立保存，新局自动重置；token 可见权限和增删限制不变。
- 【提名公告 / 投票统计】提名次数上限和每次投票统计改为按公聊可见宽度自动换行，续行保留系统前缀缩进，不再因文本过长显示省略号；完整投票日志仍只保存一份原文。
- 【全员追忆】尚未猜中自己角色时，修改角色标记的提示改为明确引导到白天的【声称 / 猜测】中使用【猜角色】。
- 【典狱长（163）】确认选择后，说书人日志会记录本次最终选择的完整座位名单；没有选择玩家时也会明确记录。
- 【提名阶段 · 倒计时归零公告】自由提名倒计时结束归零后，除私聊提醒说书人外，新增公聊公告「自由提名时间结束，请等待说书人做出处决裁定」，普通玩家此时已不能再发起提名。
- 【玩家申请当说书人】正式开始前玩家可点【申请当说书人】向说书人发出请求；说书人右侧弹出请求框（15 秒倒计时），点【同意】立即走 BOTC_TellerHandover 交接，超时或点【拒绝】自动作废并私聊告知申请人；正在倒数正式开始、踢出投票中、说书人忙时拦截发起。
- 【说书人让位】说书人面板新增【让位】按钮（正式开始前）：点它再点一个玩家格即完成说书人交接；正式开始后不再提供指定交接，直接复用退出继承规则。玩家↔说书人格从普通换座里拆出独立通道，不再走原换座请求。
- 【说书人使用技能 · 入口迁移】说书人工具面板中的【使用技能】按钮移除，改为说书人点击魔典上自己的座位（格 1）触发；打开角色选择窗口的同时在私聊频道留一条系统提示。非夜间 / 未正式开始时仍只给屏幕提示。
- 【说书人使用技能 · 禁选获得能力类角色】说书人临时扮演时，哲学家（56）/ 失忆者（73）/ 食人族（74）/ 小精灵（86）/ 炼金术士（95）/ 变脸师（117）/ 瘟疫医生（137）从候选池直接排除，避免进入「再选一个角色」的嵌套流程与场上真身角色混淆。

### Bug 修复
- 【编译错误修复】修复拉取代码引入的 3 处未声明标识符导致 galaxy-checker 全量编译失败（级联报 99 个 undefFunction、UI 按钮全部消失）：`BOTC_ResetGameVars` 循环变量 `q` 未声明、`BOTC_SummonerSummon` 姑获鸟判断误用未声明变量 `t`（改为 `role`）、新增全局 `g_summonerRoleSel` 未声明。
- 【麻脸巫婆 · 生死无常弹窗时机】弹窗触发点从「所有恶魔行动完毕」改为「从第二晚起、夜序推进到典狱长（69）之后、书生（70）之前时插入」；场上无典狱长/书生时兜底在所有行动完毕时插入；第一晚不弹窗。
- 【麻脸巫婆 · 生死无常圆桌点选】修复第①步/第②步无法通过点击玩家座位选择目标：生死无常弹窗期间（`g_hagPhase`）说书人点座位改走圆桌多选 toggle，不再被当成普通目标选择。
- 【麻脸巫婆 · 生死无常步骤切换卡死】修复第②步无论选不选目标、点【确认选择】都无法推进、私聊栏反复弹系统提醒的问题：第①步完成后清零 `g_hagCandN`，避免第②步点确认时被误判回第①步而无限重弹。
- 【麻脸巫婆 · 生死无常候选名单提示】第①步公屏提示改为明确列出「今晚被恶魔刀命中即将死亡的目标为【XX、XX】」；候选为 0 时私聊频道先告知今晚无恶魔刀命中，再直接进入第②步。
- 【麻脸巫婆 · 生死无常重复弹窗】第②步结算（BOTC_HagResolve）后补清零「麻脸巫婆已造恶魔」标记 `g_hagNoDemonKill`，否则下次点【唤醒下一个】时弹窗条件仍成立、会重新弹第①步（候选已清零时直接跳到第②步，造成「造成死亡弹窗」重复打开）。
- 【麻脸巫婆 · 生死无常第②步目标限制】造成额外死亡时禁止三类目标：① 恶魔今晚刀命中的目标（由第①步统一处理）；② 已经死亡的玩家；③ 拥有无敌 / 免死保护的目标（走夜间免死预检 BOTC_NightDeathSure）。点中被拦截目标时给出对应提示且不加入选择；第①步不受此限。
- 【提名阶段 · 自提名保护】开局后的 10 秒禁止自提名改为独立倒计时，不再因他人发起提名或自由提名倒计时暂停而延长；关闭提名、重置和开启新一天时会正确停止并清理计时。
- 【夜间能力 · 误报取消】修复只有单一能力或没有待选能力时，切换聊天阶段 / 游戏阶段仍提示“已取消这次能力选择”的问题；只有真正打开多重能力选择面板后取消才提示并清理对应来源。
- 【技能目标 · 暗改后的选择回显】使节、半仙、掮客等能力实际改指目标后，施术者收到的“你选择了……”仍显示首次提交的原始目标，不再显示转移后的目标。原始选择改为按玩家独立保存，并在重新选择、天亮、换座和新局时正确清理或迁移；实际能力结算和说书人审计仍使用改指后的目标。
- 【隐士 · 认知显示与初始化】修复隐士认知身份的读取范围和首次发牌初始化，避免错误认知影响无关座位，或把尚未生成的认知身份索引 0 当成有效角色显示。
- 【换座位 · 说书人格拆出】普通玩家发起的换座请求禁止以说书人格（格 1）为目标；原换座流程碰到格子 1 会触发 BOTC_BoardSwitch 把已配板子、名字、私聊全部清回选板页的路径改为还原并提示走【让位】通道，不再清局。
- 【换座位 · 前置校验与锚点】同意换位前校验双方没有未关闭的技能面板 / 待结算弹窗；发请求时记录发起人所在格，15 秒窗口期内发起人若被第三次换位移动则请求作废并告知双方；对方掉线时统一提示「对方已离开游戏」，不再误判成「你换过位置了」。
- 【换座位 · 按格数组标注】97 个随人走的按格数组补标 [SEAT]，274 个按物理玩家 / 客户端记的数组补标 [PLAYER]；check 新增三条 lint：[SEAT] 数组必须在换位函数中对调、换位了的数组必须标 [SEAT]（反向抓到 g_deadDay 漏标）、对调临时变量类型必须与数组类型匹配。
- 【换座位 · 对调函数分组】BOTC_SwapPerSeatRuntime 按 bool / int / string 三段重排（逻辑不变，仅分组搬运），单格号重映射与二维数组循环对调单独成段；selftest 新增换座 lint 与换位双射回归测试。
- 【新开局 · 技能面板残留清理】BOTC_ResetGameVars 第二局清理补上 g_skillPicking / g_limitedAsk / g_poAsk 清零，避免上一局夜间面板正开着时结算导致第二局开局前换座位被误判「正在使用技能」。
- 【自定义剧本 · 带自定义私货商人/灯神开局卡死】选包含 1000+ 自定义传奇/奇遇角色的自定义剧本点【开始说书】，15 秒倒计时走完后无事发生、按钮变回「开始说书」仍停在选剧本页：根因是 g_legacyOn 数组只有 179 个槽（0..178），写入自定义角色编号 1000+ 时越界中断 BOTC_BoardFinish。数组扩容到 bool[1200]，清零循环和传奇播报扫描同步扩到 1199。
- 【自定义角色 · 传奇/奇遇拆分】自定义角色编辑器的阵营按钮从 5 个（镇民/外来者/爪牙/恶魔/传奇奇遇合并）拆成 6 个（镇民/外来者/爪牙/恶魔/传奇/奇遇）；图标选择器顶部分类按钮同步拆分；传奇/奇遇分类下新建角色默认图标用私货商人 130；存档读取不再把 team=5 强制转成 team=4，旧存档 team=4 仍保留为传奇；传奇/奇遇分类下「规则内容」单输入框模式对 team=4 和 team=5 同时生效。
- 【自定义角色 · 图标弹窗分类按钮无响应】g_gridCatRole / g_gridCatN 数组尺寸未随拆分扩容：t=5（奇遇）写入时索引 5*128+N 越界，渲染直接中断导致图标按钮点击无反应。数组从 int[640] / int[5] 扩容到 int[768] / int[6]，BOTC_GridCatalogClear / BOTC_SummonerGridCatalog 清理循环同步扩容；BOTC_CIconPickOpen 里 curT 强制写成 4 的逻辑修正为 team=4→curT=4、team=5→curT=5。
- 【自定义角色 · 图标默认值与分类互斥】新建角色默认图标按阵营精确匹配：传奇（team=4）默认灯神 176、奇遇（team=5）默认私货商人 130、其余默认失忆者 73；图标匹配按阵营严格限制（传奇只能用传奇图标、奇遇只能用奇遇图标），不再允许跨界。打开传奇角色的图标弹窗时顶部只显示「传奇」按钮、隐藏「奇遇」；打开奇遇角色的图标弹窗时顶部只显示「奇遇」按钮、隐藏「传奇」；点击路由同步加守卫。
- 【自定义角色 · 图标弹窗布局修复】弹窗宽 2000 + x=320 在 1920×1080 渲染坐标系下超出右边界 400 像素，导致背景只覆盖左半、右侧「取消」按钮被切一半、整体偏左不居中。弹窗改为 1600×880 水平居中（x=160），内部元素（分类按钮、图标网格、翻页按钮组）按新坐标系重排并按显示数量动态居中。
- 【自定义角色编辑器 · 右编辑区左移与底部按钮重构】右侧编辑区整体从 x=1140 左移到 x=1000，避免贴近屏幕右边缘；底部按钮重构：「新建」→「新建角色」、「删除当前」→「删除角色」、「保存当前」+「关闭」合并为「保存并关闭」（复用 BOTC_CMgrClose 已带保存的逻辑），排序从左到右为新建角色 → 删除角色 → 保存并关闭。
- 【自定义剧本 · 槽位选择守卫】进入自定义剧本面板后、未点底部 1..6 槽位前：允许浏览角色分类、翻页、查看图标，但点击左侧角色图标（BOTC_CustomToggle）或右侧已选面板取消（BOTC_CustomUnpick）会提示「请先点击底部 1..6 的槽位」，不修改 g_csel。
- 【暴风捕手 · 分类迁移】暴风捕手（113）从传奇（team=4）移到奇遇（team=5），分类自动落到奇遇角色按钮下，传奇清单只保留灯神 176。
- 【自定义角色 · 图标弹窗黑屏覆盖】打开图标弹窗前先隐藏 g_cMgrDlg（自定义角色编辑器），关闭弹窗时再恢复编辑器并重新渲染，避免编辑器背景透过 botc_black.dds 弹窗边缘露出。
- 【关键词上色 · 灯神】灯神加入传奇金色（255,215,0）关键词上色表，与哨兵、圣洁之魂、天使、革命者同色。
- 【开局播报 · 传奇/奇遇拆分】BOTC_LegacyAnnounce 原逻辑只播【传奇角色】且 team=5 的私货商人 / 暴风捕手 / 自定义 1000+ 全部跳过，导致开局公屏看不到这些规则。改为拆成两条独立播报：【传奇角色】本局有：xxx（team=4）、【奇遇角色】本局有：xxx（team=5），没有对应分类时不播空句。
- 【自定义板 · 选用文案】【自定义板 X】已选用提示文案从「（传奇角色 Y 个）」改为「（传奇角色+奇遇角色共计 Y 个）」，因为 lg 本来就是 team=4+team=5 合计，旧文案会让玩家误以为只算了传奇。
- 【开局播报 · 播报名规范化】新增 BOTC_LegacyDisplayName：自定义角色 1000+ 按图标反查标准名播报（图标 176→灯神、图标 130→私货商人）；邪恶茶会（173）/ 疯子助手（175）在清单里也统一叫「私货商人」（它们都使用私货商人 130 的图标）；规则说明播报（【私货商人·邪恶茶会】…）不受影响。

## 2026-12-10

### 角色与机制
- 【随机配板 · 竞选加权入座】Rs 最终把角色分配给座位时，按恶魔、爪牙、外来者、镇民及其它阵营顺序读取玩家保存在 Bank 中的竞选偏好，并调用与主发牌一致的角色竞选权重加权随机。竞选只影响“人—角色”的分配，不影响角色进入板子的概率，也不影响三个不在场身份的候选；主发牌的场次经验权重和特殊角色分支保持不变。
- 【镜像双子（64）· 阵营校验与对立双子补唤醒】建立或重选配对时校验双方真实阵营必须相反；若双方之后变成同阵营，旧 token 和配对立即作废，镜像双子会在自己的角色 64 夜序重新选择，即使已经进入后续夜晚也能醒来。若同阵营在当夜该位次已经走过之后才出现，会在下一次自动推进时优先补醒，不必等到下一夜；提前完成重选则不会重复唤醒。确认配对后，对立双子会另获得一次只接收双子信息的额外唤醒，不占用或跳过其本人正常技能；天亮前未完成的信息直接补发，换座时同步迁移配对和待唤醒状态。
- 【首夜邪恶情报 · 合并发送】普通首夜链上的爪牙、提线木偶、国王、书生以及疯子对应的假情报会按原夜序收集，在第 20 位书生信息处理完后合并成一条私聊，没有的子句省略，额外的假疯子信息也并入同一条，避免通过消息到达顺序分辨来源；第 20 位前的书生中途补发不会提前拆散合并，罂粟等独立信息链仍在原链末处理。国王的真实信息只发给真恶魔，疯子的假国王座位改由说书人单独填写；国王不在场时，假国王提示只在有疯子时出现，不再自动发给所有恶魔。这套首夜合并情报进入白天时会直接清空尚未发送的缓存，不再天亮补发，也不影响后续夜晚独立的假刀目标通知。
- 【酿酒师 · 预写夜间信息】酿酒师提交的结构化预写信息会按当夜、对应角色和物理玩家保存。相关角色打开夜间信息面板时，说书人可选择使用预写内容或自行填写；使用后仅回填原面板，仍可核对、修改并按原流程发送。炼金术士、店小二以及洗衣妇等带座位输入的信息角色也会恢复对应角色或座位字段，不另设发送或跳过结算。取消、收回唤醒、换身份、换座、夜间重置及新局会清理对应记录或关闭询问，避免跨夜、跨座位误用。
- 【革命者（178）· 双人阵营裁定】任一名同伴被单独改变阵营时，说书人只能取消并恢复两人旧共同阵营，或让两人一起变为目标阵营，不再保留“稍后处理”或只刷新阵营快照、默认接受单人变化的处理。旧共同善良且目标为邪恶时，若圣洁之魂剩余邪恶名额不足，自动检测和手动确认都会取消本次变化并恢复两人共同善良。同拍双人变化、共同阵营选择及共同换牌等入口同步校验容量。

### 界面与操作
- 【说书人 · 直接点魔典填座位】固定 1～3 个座位的信息框支持直接点击圆桌玩家填入原有输入框，覆盖双座 / 单座功能信息、贵族三座、农夫、店小二、骑士、事务官、侍臣、贤者、半仙及哲学家醉酒等流程。空位按顺序填入，点击已填座位可清除，填满后需先清除再改选；筑梦师面板点击其他座位会直接更换目标，原有身份过滤、确认和结算校验不变。
- 【革命者（178）· 同伴私聊与房间伪装】已公开配对的两名同伴在公聊、提名和夜晚可申请二人私聊，仍须正常申请并经对方同意，原有审批、超时、冷却、屏蔽、忙状态和最终入房复查均保留；第三名非说书人加入后阶段例外失效，阶段切换仍解散旧房。公聊 / 提名且私聊不可见时，外部普通玩家把无说书人的有效二人房视为“革命者房间”，不显示同伴真名；夜晚无论可见性开关如何都对外部玩家隐藏，说书人在房时仍优先使用原有匿名显示。
- 【私聊窗 · 合并重复控件】13 个玩家座位的私聊黑底、边框、主窗口及 14 行文本和底色改为共用一套界面控件，减少重复对象；每名玩家仍只显示自己的私聊内容，文本颜色、换行、位置、显隐、说书人查看指定玩家日志及复盘过滤保持原有逻辑。各玩家的日志记录继续独立保存，五个日志数组按实际的 14 × 900 容量收缩，移除未使用的预留槽位。

### Bug 修复
- 【随机配板 / 不在场身份 · 范围、计数与重复确认】Rs 的点选、随机候选、当前身份回填、外来者校准、已选计数和最终收集统一使用 `BOTC_RsSelectableRole()`：普通角色为 `0..172 + 174`，自定义角色为已有名称的 `1000..1199`。计数与最终收集都扫描完整范围并去重，不再受当前板子清单或重复条目影响；人数与实际座位不符时只提示，不再提前取消或清空旧局，成功下发后的重复确认也不会再次重置和发牌，重新打开 Rs 面板才能再次主动配板。
- 【不在场身份 · 合法角色与新局清理】三个不在场身份的随机候选、手动选择、格子显示、确认和发送统一使用 Rs 可选范围，隐士（174）及有效自定义角色不再出现“可发送却显示成选身份”或被旧上限误拦。Rs 与主发牌现在共用三连清理流程，会清除上一局身份、按玩家保存的发送记录、目标状态和旧面板，避免新局残留。
- 【阴阳师 / 麻脸巫婆 · 取消返回】修复阴阳师四角色多选右上角取消被隐藏，以及麻脸巫婆认知身份选择的底部【取消】被隐藏、右上角取消不返回技能面板的问题。阴阳师从「多重能力」进入时取消返回能力选择，普通直接唤醒且无父面板时取消并关闭；麻脸巫婆取消酒鬼、疯子、悟道者或隐士的认知身份后返回原技能面板，并恢复已选目标与改造角色，可调整后再次确认。
- 【帽匠（120）· 失效状态下死亡不开茶会】修复中毒、醉酒等能力失效状态下，帽匠死亡仍登记并开启邪恶茶会的问题。现在死亡时会先判定能力是否正常；失效时不放置「今晚茶会」token、不登记夜间唤醒、不拉群，也不会进入后续换角流程，并向说书人说明本次不开启茶会。
- 【首夜信息 / 筑梦师 · 洗衣妇索引 0】修复未选择角色使用 `0` 作为哨兵，导致角色索引为 0 的洗衣妇被误判为未选择的问题。相关选择与发送校验改用 `-1` 表示未选择，现在可以正确选择、显示并发送洗衣妇。
- 【首夜邪恶情报 · 恶魔名单空点击】修复剧本中恶魔只会得知 2 个爪牙时，爪牙互认后第一次点击【唤醒下一个】没有反应、需要再点一次才继续合并发送名单的问题。仅缓存合并情报、没有说书人操作面板的步骤不再单独占用一次点击，会继续处理提线木偶及后续真实唤醒。
- 【公聊文本 · 乘号乱码与测试模式换行】修复【气球驾驶员×提线木偶】等文本中的 `×` 被按三字节字符切割，导致随机配板公告自动换行后出现问号的问题；同时修复不足 6 人的测试局开场公告未拆行、在公聊中显示省略号的问题，现在长公告会按可见宽度自动换行。
- 【不在场身份 · 取消开局 / 切板 / 结算重开】取消正式开始（含倒计时阶段）、切换剧本以及游戏结算后重新开始时，都会清空随机生成的三个不在场身份、按玩家保存的发放记录、发送目标和旧面板状态，避免上一剧本或上一局的三连身份残留。
- 【天使 · 开局前撤销添加】正式开局前在【添加传奇角色】面板取消已添加的天使时，不再向公聊播报“天使已被移除”；开局后的手动移除以及自动离开、拒绝庇护等原有公告和状态清理保持不变。

## 2026-12-09

### 界面与操作
- 【投票日志 · 公聊分类筛选与结算摘要】取消独立投票日志存储，「投票统计」改为读取公聊日志的分类筛选。每次提名结束时在公聊播报提名双方、赞成票与门槛，以及达标、待处决、并列最高票或未达门槛等结果；完整得票和投票人名单只留在「投票统计」，不再刷屏常驻公聊，也不进入系统消息页。时段分隔、覆盖提示和新局清理保持可用；街头风琴手的秘密票数仍只发给说书人，公开记录继续隐藏票数与投票人。
- 【系统信息 · 统一格式】正式开局后的公共播报、私聊、通知、字幕、时段与投票日志统一使用【流程】【信息】【提醒】【交互】【警告】【结果】【审计】七类前缀；角色、能力或工具来源改为正文开头的“名称：”，并保留正文内部标记、颜色、占位符和长文本换行。赛前文本、`----` 结构行、多行文本及玩家聊天保持原样，完整单行末尾的 ASCII 标点会保守转换为中文标点。

### 其他
- 【开发工具 · Agent 知识库与防回归检查】精简 AGENTS.md 并将详细规则按架构、角色、座位与 UI、昼夜流程和回归清单分类；新增函数索引、文档链接 / 命令 / 符号检查、6 个项目专用技能和 3 个项目审查 agent。补充静态文案 `text` 对象及关键清理顺序检查，地图业务逻辑未改动。
- 【开发流程 · 更新日志整理时机】日常代码或文档修改完成后不再立即更新 CHANGELOG 或腾讯文档；改为明确要求 Git 提交 / 推送时，在提交前统一审查并整理当日条目，CHANGELOG 随代码提交，推送成功后再增量同步腾讯文档。
- 【开发流程 · 默认不自动构建】日常代码修改完成后只运行必要的静态检查、单元测试和角色审计，不再自动执行 `build` 生成测试地图；只有明确要求构建、实测或发布时才执行 `build` / `inspect` / `test`，正式发布前的强制构建与核验保持不变。

### Bug 修复
- 【死亡与复活 · 结果留痕】补齐魔像、女巫致死以及画皮复活已公开死亡者的公共播报和时段记录，重要结果不再只显示为字幕或说书人私聊。
- 【随机配板 · 隐士（174）】隐士现已打通 Rs 的已选计数、外来者自动补齐 / 互换、当前身份恢复、随机候选过滤和最终发放链路，不再被普通角色上限遗漏。只有当前剧本或自定义角色池包含隐士时才会进入候选；全员追忆继续排除隐士，不会随本次调整放宽。
- 【板子编号 · BoardCount 边界】`BOTC_BoardCount()` 由 15 改为 17，明确表示当前最大板子编号为 17「牵丝戏」，不是可选板子总数；相关注释、开发文档和防回归测试已同步，既有选板入口与投票者数组不因该语义调整而扩容。

## 2026-12-08

### 角色与机制
- 【洗衣妇 / 图书管理员 / 调查员 · 信息 token 移除时机】三人放置的信息 token 不再因提交任意首夜信息而被统一清除，重复发送同一能力的信息时也只替换该能力者自己的旧标记；现在会在对应能力者死亡、离场、换身份，或其他角色借来的对应能力被替换、回收、失去时移除。多名能力者共同放置同一枚 token 时保留到最后一位来源消失，说书人手动增删的标记不纳入自动清理。
- 【夜间胜负 · 等死讯公开后结算】恶魔在夜晚死亡且场上已无其他恶魔时，不再立即判善良胜利，而是等天亮公布其死讯后再统一判胜负。夜间死亡以落账时的待公布状态为准；说书人撤销死亡时会同步清除该状态，本次不再公布死亡或触发后续结算。
- 【刺客（41）/ 教父（39）/ 画皮（155）× 恶魔目标二次确认】夜晚选中按真实阵营登记为恶魔的目标时，在任何目标即时效果之前先弹窗请说书人确认。同意后才继续原能力；拒绝或关闭弹窗则不消耗次数、不应用能力，清空本次目标、角色选择并重开技能面板，让玩家重新选择。同意标记在本次重入时立即消费，不会残留到后续技能。
- 【姑获鸟（168）· 处决获能流程】爪牙白天被处决时，只有清醒且能力正常的姑获鸟会记录本次处决；醉酒或中毒时不弹窗、也不消耗机会，夜晚行动前还会再复查一次清醒状态。清醒记录后，夜晚姑获鸟行动时只弹「获得 / 取消」确认，不再打开爪牙角色网格。选【获得】才赋予被处决爪牙的能力并在死者角色标记旁放置「获得能力」216；【取消】不获得能力、不消耗机会，之后仍可等待下一次处决。
- 【姑获鸟（168）· 216 记账与相克修复】① 删除全局限一次的 `g_guhuoUsed`，改为每名姑获鸟能力者用 `g_guhuoGrantSeat[她的座位] = 被处决爪牙座位` 独立记账，多个姑获鸟可同时各有一枚 216；② 216 只在姑获鸟本人死亡或离场时从对应死者角色标记旁移除并清零映射，因此复活后可再次触发，死者后续死亡 / 换身份不会误清，也不会因一只姑获鸟离场清掉其他人的标记；③ 镜像双子两条配对入口均已处理：双子方为姑获鸟能力者时，新对立双子只收到「场上有姑获鸟，但不知道是谁」，不再收到其座位与角色；④ 召唤师成功召唤姑获鸟后，召唤师本人通过 `BOTC_RoleForTeamNotInPlay(2)` 变成当前剧本中不在场的爪牙，找不到时保留原身份并提示说书人；⑤ 精神病患者处决猜拳入口保留姑获鸟真身排除，借到 84 能力的姑获鸟被处决时直接死亡。

- 【女巫（65）/ 洗脑师（66）× 恶魔目标二次确认】当女巫或洗脑师选中的目标按真实阵营登记为恶魔时，不再直接应用能力，而是先弹说书人通用判定弹窗（女巫标题「【女巫】X 选择了恶魔 Y：是否让他诅咒恶魔？」，洗脑师标题「【洗脑师】X 选择了恶魔 Y：是否让他洗脑恶魔？」）。说书人点【是：诅咒他 / 是：洗脑他】→ 正常应用诅咒 / 疯狂；点【否：让女巫重选 / 否：让洗脑师重选】或右上角 X → 不应用能力、清掉这次选择，并重弹对应技能面板（女巫回到单人目标面板，洗脑师回到「选目标1 + 选善良角色」的组合面板）让玩家重新选择目标。中毒 / 醉酒 / 酒鬼 / 提线木偶的能力失效分支不参与本次二次确认，仍按原有逻辑直接失效。
- 【炼金术士 · 借到爪牙能力二次确认】炼金术士使用借到的爪牙能力并确认目标后，不再直接结算，而是先询问说书人是否同意本次能力结算。说书人点【是：同意结算】后继续原有流程；点【否：退回重选】或关闭右上角弹窗时，不应用能力，清空本次目标和角色选择，重开对应技能面板并提示玩家重新选择。玩家自行取消或跨阶段关闭技能界面时，也会同步撤回尚未处理的说书人确认。精神病患者（84）与哥布林（99）的白天公开触发不参与该确认；间谍（18）、寡妇（75）沿用既有相克排除。
- 【精神病患者 · 小怪宝 / 姑获鸟相克】正在照看小怪宝（112）的精神病患者，以及获得精神病患者能力的姑获鸟（168），被处决时不再进入猜拳，也不能通过获胜或平局免死；姑获鸟相克已补入角色说明与相克表。
- 【革命者（178）· 首夜同伴选择】准备阶段不再强制选择搭档或阻止开局，手动点击革命者同伴标记也不会提前弹窗；现有 10 秒正式开始倒计时结束并进入首夜黄昏后，革命者会在第一次点击【自动唤醒下一个】时优先于天使和普通夜序进入结对流程，进入首夜时不自动弹窗。两名候选无需相邻，但必须是不同、在座且真实阵营相同的玩家，死亡但未退出者也可选择；点选第二人、最终确认和双方同意建立时都会校验真实阵营。两名候选各有 15 秒选择时间，未操作者超时默认同意；任一方明确拒绝则立即取消结伴并直接移除革命者，同时清理首夜待选状态、邀请弹窗和倒计时，不能再通过「唤醒下一个」重开。说书人在首夜双座位选择面板主动点【取消】时，改为公聊宣布革命者已移除，清理待选状态且本局不再自动重开；最终阵营复查失败仍可重选。不足 6 人的测试局允许选择补出的无客户端座位，此类座位自动同意，单人也可完成结对；双方均同意或超时默认同意后，公开结伴、共同阵营追踪及每局一次的伪装能力保持不变。
- 【首夜黄昏 · 天使 / 革命者】首夜新增明确的「黄昏」行动提示，作为入夜后的首个行动时段，排在爪牙 / 恶魔信息和全部普通角色夜序之前。同时启用天使与革命者时，先处理革命者的双座位邀请，待其结伴完成或拒绝移除后，再进入天使的庇护候选与玩家同意流程；夜序列表会显示尚未完成的「首夜黄昏·革命者 / 天使」。若本次所有庇护目标都明确拒绝，天使会自动离开并通报；只要有一人接受或超时默认接受，天使就继续保留。
- 【天使 · 首夜取消庇护】首夜夜晚说书人主动取消庇护玩家选择，或所有被选玩家均明确拒绝时，天使都会被移出游戏并在公聊频道通报，同时终止未完成的庇护流程、清除普通庇护标记，本局不再自动重开。阶段切换、收回唤醒的强制关窗和死亡责任人选择取消不会误触发移除。

- 【军团 · 秘密处决标记】每次提名投票统计后，系统只在至少有一名善良玩家投赞成票的目标中计算 119 的唯一最高票；达到处决门槛时自动放置或转移「即将被处决」（119）。纯邪恶票提名不参与 119 的最高票与平局竞争，不会顶掉此前的有效标记；合格目标中的最高票出现同票或未达门槛时自动撤除，处决完成及入夜 / 跨天清理也会移除。说书人强制发起提名时也会清空上一轮选票，避免旧票被带入新提名。提名阶段结束时，说书人会收到以 119 持有者为实际处决目标的提醒；没有标记时提示无人处决并进入夜晚。提醒不会改动明面待处决状态或自动处决玩家。
- 【军团（94）· 系列相克】统一接入「军团同时按爪牙登记」（新增 `BOTC_RegIsMinionLike`，真身或借到 94 能力的座位都算）与「造出军团时全邪恶玩家变 94」（新增 `BOTC_LegionConvertAll`，含已死亡座位，并补发一次军团互认）。工程师创造军团时调用全邪恶转化；军团已在场时工程师失去能力并私聊得知。帽匠造出军团时同样全邪恶转化并中止后续换角色询问，军团已在场时帽匠失去能力。召唤师召唤军团时全邪恶转化。传教士选中军团不再打「失去能力（125）」、军团保留能力，并由说书人裁定（新弹窗）是否告知传教士他选中了军团。吟游诗人处决军团时触发全员醉酒，但所有军团豁免醉酒保留能力，并由说书人裁定是否当晚告知吟游诗人。军团局投票时，狂热者与政客的有罪票会私聊提示说书人「可视为邪恶、若全是邪恶票则提名无效」。魔术师在场时军团名单已排除魔术师，并新增「军团与魔术师分组唤醒」的说书人提示。

- 【戏子（改）（169）· 在场互斥与麻脸巫婆】补齐间谍（18）、镜像双子（64）、寡妇（75）、召唤师（150）、蛊雕（162）与戏子（改）的双向互斥，覆盖手动配板、随机配板与发牌、说书人改角、身份交换及麻脸巫婆改造；正式开始校验同样拦截。麻脸巫婆不能创造戏子（改），她创造的邪恶玩家无论之后通过真身、哲学家、食人族、炼金术士、科学怪人还是说书人赋予能力，都不能获得戏子（改）的能力；酒鬼、疯子、悟道者、隐士等先选择认知身份的改造路径也已记录该来源。亡魂与暴乱目前没有可确认的角色 ID 和完整实装，暂未虚构接入，待对应角色开放后补齐。
- 【恶魔「想要死亡」· 戏子（改）相克】军团（94）、利维坦（127）、普卡（44）、僵怖（43）、牙噶巴卜（133）已实装求死示意：确认后不可反悔并立即通知说书人。非军团角色当天入夜走统一死亡结算并摆放对应死亡 token；军团在当晚军团夜序处理，具体分为下列的罂粟 / 魔术师投票分支与普通群聊确认分支。这五名恶魔的求死会无视僧侣、茶艺师等所有保护、无敌、替换与免死效果，并穿透僵怖首次假死，在入夜死亡结算时直接成为真正死亡；不会等到后续夜晚或复活后再次执行。集体死亡确认后，所有当前存活军团走同一强制真死入口并摆放军团死亡标记；取消或投票未通过后仍可继续一次当前军团原本的刀人流程。暴乱尚无角色 ID，暂未接入。
- 【军团 × 罂粟种植者（86）/ 魔术师（136）· 求死投票】只要任一上述角色仍存活（即使醉酒、中毒），军团求死就不再统一唤醒或建立群私聊，改为在军团夜序向所有仍在座且未退出的真实军团发起 15 秒投票，已死亡但未退出游戏的军团同样计入总人数并有投票资格。只有明确点【同意死亡】计入同意，反对、关闭投票框与超时未投均不计入同意票；通过条件为 `同意数 × 3 ≥ 军团总人数 × 2`（即达到 2/3，例如 3 人需 2 票、4 人需 3 票、6 人需 4 票）。投票后不可改票，说书人可看到实时票数和超时未投名单；通过后当前存活军团集体强制真死，未通过则继续正常军团刀人。无罂粟种植者或魔术师存活时，仍采用统一群私聊 + 说书人确认流程，确认或取消都会解散频道。当晚一旦取消或未通过，不再重复集合 / 投票，除非之后又有军团点击【想要死亡】发起新申请。

### 界面与操作
- 【革命者 · 首夜开始时机调整】进入首夜黄昏时只在夜序清单中登记「首夜黄昏·革命者」，不再立即弹出双座位选择面板；说书人第一次点击【自动唤醒下一个】后才开始结伴选择。革命者仍优先于天使和普通夜序，完成双方同意或明确移除后，再次点击才继续后续流程；选人、邀请、超时默认同意、拒绝与主动取消的原有处理不变。
- 【天使 / 革命者 · token 图标与同伴标记】「庇护」（220）与「不好的事」（221）改用天使金色光环小图标；「被当作其他」（223）改用革命者金色拳头小图标，不再直接缩放角色大头像。「革命者同伴」（222）仅保留内部配对、换位与阵营同步计算，不再显示在说书人魔典、圆桌或手动 token 面板，也不能通过真实 / 伪造魔典手动增删；「被当作其他」（223）的显示和点击入口不变。
- 【声称 / 猜测 · 想要死亡】戏子（改）存在于当前剧本时，面板新增【想要死亡】入口；所有玩家均可看到，但只有上述已实装且身份符合的角色能打开真正的二次确认框，其他身份点击只会收到不符合资格的提示，也不会占用公开声称冷却。已确认后按钮显示【已求死】，取消确认不会留下求死状态。
- 【魔典标记 · 军团处决提示】「即将被处决（军团）」（119）只由投票结算系统自动放置、转移和撤除，不再出现在说书人的 token 标记面板中，说书人不能通过面板、圆桌或伪造魔典手动放置、清除；「清除全部标记」和伪造魔典随机标记也不会触碰 119。已自动放置的标记仍会显示在说书人的真实魔典圆桌上，处决提醒逻辑保持不变。
- 【夜间信息 · 取消答案预填与真实答案提醒】厨师、共情者、侍女、钟表匠、数学家、神谕者和杂耍艺人的数字答题框不再自动填入脚本答案，打开时保持空白，由说书人手动填写要发给玩家的数字；脚本算出的真实答案改为只发给说书人的系统信息提示。上述角色与新增的卖花女孩、城镇公告员统一始终获得真实答案，不再因中毒、醉酒或信息错误隐藏，其中卖花女孩和城镇公告员提示真实的「是 / 否」。若能力因中毒、醉酒、酒鬼、提线木偶等未正常生效，系统会额外提醒说书人自行决定要发送的错误信息。引路人的自动检测「是 / 否」也改为通过系统提示发送到说书人私聊频道，不再显示在答题面板标题。

### Bug 修复
- 【传奇角色 · 革命者添加状态即时刷新】在剧本的传奇 / 奇遇角色列表中点击革命者后，按钮文字会立即在「未添加」与「已添加」之间切换，不再需要关闭并重新打开面板；移除革命者时同样即时刷新。
- 【夜间死讯 · 漏播报与漏红叉】修复部分夜间死亡在天亮排队时被二次死因校验误判为「已取消」，导致不自动通报死亡玩家、也不打红叉的问题。现在已登记的待公布死亡会正常进入天亮队列，普通红叉、僵怖首次假死等不写死因 token 的合法死亡不再被拦截；只有说书人明确撤销死亡、清除待公布状态时才取消公布。另修复镇长「是否替死」弹窗未处理就进入白天时，夜刀随强制关窗一起丢失的问题：现在会在清理弹窗之前视为无人替死，按原死亡目标补落账，再照常进入天亮公布。
- 【罂粟种植者（86）· 中毒 / 醉酒死亡仍触发互认】补齐说书人手动点击死亡类型 token 的真实死亡入口：现在与自动夜刀、普通死亡标记一致，在死亡状态和来源清理之前判定罂粟能力是否正常；中毒、醉酒、酒鬼或提线木偶状态下死亡不会再安排恶魔与爪牙互认。
- 【想要死亡 · 二次确认按钮】补上确认 / 取消弹窗的点击事件注册，按钮现在会真正执行对应操作；取消不登记求死，确认后不可撤回。
- 【戏子（改）· 醉酒标记时机与回收】确认发牌及正式开始的 10 秒倒计时阶段不再提前放置善良醉酒 token（217），倒计时结束进入首个夜晚时才统一结算；戏子（改）死亡、离场、换角，或哲学家、食人族、炼金术士、科学怪人、说书人赋予的相关能力被替换、回收后，也会立即重算并清除不再满足条件的标记，避免残留醉酒。
- 【痢蛭（100）× 主谋（42）· 醉酒 / 中毒期间宿主被处决】修复痢蛭能力失效时提前跳过主谋相克，恢复清醒 / 健康后仍因宿主死亡而殉葬的问题。现在处决发生时会记录当时有效的主谋相克，待痢蛭恢复后改为存活并失去能力；主谋之后死亡或能力失效不会撤销已经成立的处决结果。
- 【入殓师（166）× 痢蛭 · 当夜选宿主】修复刚转化的新痢蛭因「本夜不能攻击」而提前结束整个技能确认、无法选择宿主的问题。现在当晚仍会正常进入痢蛭的进场选宿主流程，只跳过恶魔攻击。
- 【悟道者 × 诺-达鲺】修复白天有玩家变成邪恶诺-达鲺后，邻近悟道者漏触发变身的问题；现在游戏开始后的白天与夜晚身份变化都会检测，开局已成型的诺-达鲺仍不触发。
- 【数学家 × 悟道者】移除悟道者受邪恶能力影响并正常变身时的数学家异常记录，正常角色变化不再被误记为能力未正常生效。
- 【村夫候选计数】修复悟道者变身及科学怪人授予能力时，候选过滤仍把死亡座位计入村夫数量的问题；现在与村夫醉酒同步的存活口径一致，只统计在场且未死亡的村夫。
- 【痢蛭（100）· 死亡后漏判胜负】修复宿主死亡后，痢蛭被打上红叉却没有重新检查胜负的问题；现在宿主死亡后的即时殉葬路径，以及痢蛭恢复清醒 / 健康时补处理死亡的路径，都会补做胜负判定，最后一只恶魔死亡或触发小怪宝特殊胜利时可正常结束游戏。
- 【随机配板 · 误发疯子真身】修复随机配板可能把疯子（38）直接作为普通真身发给玩家的问题。现在发现误发的 38 时，会改为其认知中的恶魔角色（优先使用本局已有恶魔，否则从当前剧本恶魔池选择），并自动打「是疯子」token（49）；没有可用恶魔时只提示说书人，不使用剧本外角色补齐。
- 【说书人日志 · 私聊日志下拉残留】修复展开「私聊日志」下拉框后直接关闭日志时，下拉框仍停留在屏幕上的问题；现在关闭日志会同步收起该下拉框。
- 【自己座位角色标记 · 选完又被还原】修复玩家打开自己座位的身份面板并选择角色后，魔典上仍不变化的问题。原因是重绘时的「本人座位跟随真值」逻辑会立刻覆盖手动选择；现在仅在真身或认知显示角色发生变化时自动同步，玩家手动修改的个人身份笔记会保留，清除标记也不会被立即还原。
- 【精神病患者 × 弄臣 / 水手 / 茶艺师 · 免死结算】修复白天击杀被这些保护挡住后，目标仍被公开红叉、播报死亡并触发月之子、呆瓜等死亡技能的问题；现在免死不会按已死亡公开结算，因此导致精神病患者能力未正常生效的保护也会计入数学家的异常记录。
- 【月之子 / 呆瓜 · 死亡公开日选择】修复真实死后能力可以拖到之后白天结算的问题。精神病患者等白天死因公开后，必须在死亡公开的同一个白天完成首次选择；隔日再点选或确认会被拦截且不结算。无能力者的冒充声称、已结算后的重复公开声称仍可每天进行，夜间死亡则在天亮公布死讯后的当天完成选择。
- 【普卡 · 醉酒 / 中毒期间的旧目标】修复普卡能力异常时，上一目标身上的「中毒（普卡）」标记虽保留、却仍被判定为实际中毒的问题。现在标记继续保留，但目标在普卡能力失效期间暂时恢复能力；普卡恢复清醒后毒效果恢复，并在下一次正常行动时结算旧目标死亡。异常夜选择的新目标不会顶替旧目标，驱魔人结算、借来的 / 赋予的普卡能力、来源离场及换座位引用也已同步处理。
- 【姑获鸟 × 驱魔人 · 授予能力唤醒】修复被驱魔人选中的姑获鸟在获得爪牙能力后，额外夜间唤醒也被一并拦截的问题；现在仅封锁姑获鸟自身的恶魔能力，已获得的爪牙能力仍照常唤醒。
- 【说书人工具 · 添加传奇角色】修复点击「添加传奇角色」没有反应、无法打开中途添加面板的问题。原因是按钮点击处理只接在提名阶段分发中，普通阶段会跳过；现已补上普通阶段入口，白天和夜晚均可正常打开。
- 【革命者 · 结伴目标弹窗】修复初始结对误用旧魔典多选 / 死亡目标流程、弹窗标题显示为「军团技能目标」的问题；现改为通用双座位目标面板，分别显示玩家 1、玩家 2，并提供「邀请双方」和「取消」操作，不再要求两名候选邻座。
- 【引路人 · 军团处决提示误检】修复引路人的邪恶能力检测把 119「即将被处决（军团）」当成夜间能力影响记录的问题；该 token 现已精确排除，街头风琴手的同名处决提示及其他 token 的检测规则不变。
- 【随机配板 / 随机不在场身份 · 禁止剧本外兜底】修复随机发牌在角色耗尽或抽取失败时，可能从全部角色中随机或固定补成洗衣妇（0）、恶魔（21）等剧本外身份的问题。现在实际座位与酒鬼、疯子、悟道者、隐士的认知身份都只从当前剧本的对应阵营抽取；确无候选时会提示并停止关键发牌，或保留原有真身，不再用剧本外角色补齐。随机不在场身份继续只从当前剧本的镇民 / 外来者生成，无神论者、疯子等出场限制及特殊角色的专属指定规则保持不变。
- 【伪造魔典 · 空剧本随机标记】修复当前未选剧本或自定义板未勾选任何角色（角色池为空）时，伪造魔典「随机标记」抽不出身份、也抽不出 token 的问题。空剧本时身份兜底不再只回退到 0..165 的内置角色，改为在全部有效角色 0..1199 范围内随机抽取；token 抽取也不再用「本剧本是否含该身份」过滤（空池时该判断恒为否，会把带角色归属的 token 全挡掉），空剧本时放行随机 token，确保伪造魔典至少能随机填满。
- 【变脸师（117）· 获得能力后当晚不被唤醒】修复变脸师在夜晚弹窗获得能力后，当晚不在借来角色的夜序被自动唤醒的漏洞。原因是 `BOTC_AttachGrant` 中真身变脸师改了说书人魔典标记（`BOTC_FaceMarkSet`）但没有同步设置 `g_seatFirstNight[q] = g_nightNum` 与 `g_autoWoke[q] = false`，导致主路径扫描算夜序时 `g_nightNum(2) <= g_seatFirstNight(1)` 为 false，只能走 `BOTC_NoOtherOf`；借来角色若只有首夜夜序（`g_noAllOther` 为 0）则完全无法唤醒。附加路径 `BOTC_GrantWakeOrder` 又因 `role == own`（魔典与附加能力同为借来的角色）返回 0 被跳过。已在 `BOTC_AttachGrant` 的真身变脸师分支补上 `g_seatFirstNight[q] = g_nightNum` 与 `g_autoWoke[q] = false`，与哲学家 `BOTC_PhiloPick` 的处理保持一致。
- 【变脸师（117）· 中毒/醉酒时弹窗增加说书人提醒】变脸师中毒 / 醉酒 / 酒鬼 / 提线木偶时仍照常弹出获得能力面板（规则如此），但现在会在弹面前私聊说书人「这个变脸师目前中毒 / 醉酒 / 酒鬼 / 提线木偶 → 这次借到的能力不会正确生效，发给他的信息你可以自由编造」，与食人族 `BOTC_CannPickOpen` 前的提醒口径一致。

## 2026-12-07

### 角色与机制
- 【天使（177）· 新传奇角色】新增传奇角色「天使」，使用金色光环图标，已加入除自定义剧本外的所有内置剧本传奇/奇遇面板并默认关闭；不进入普通角色池。
- 【天使 · 庇护流程】开局前添加天使后，首夜自动唤醒列表最前新增「天使夜序」；游戏途中可通过说书人工具面板的「添加传奇角色」立即添加。说书人可单选或多选庇护候选，被选玩家分别选择接受或拒绝，15 秒未操作自动接受；公聊只公布实际接受者并自动放置「庇护」（220），拒绝者不会被公布或放置标记。
- 【天使 · 萌新提醒与移除】开局前已添加天使时，进入首夜会私聊说书人本局场次少于 10 的真人萌新名单。说书人可在传奇角色列表再次点击天使将其移除并公聊通报；当场上公开存活人数（而非真实存活人数）降至 3/4 人时，天使也会自动离场并通报，庇护标记随之终止。
- 【天使 · 死亡追责】带庇护标记的玩家死亡并在白天公开后，系统按座位号依次请说书人选择一名负最大责任的玩家，自动放置「不好的事」（221），随后可选择立刻死亡、当天白天和夜晚失去能力、当天只能投弃权票，或取消后由说书人自定义惩罚。前三种惩罚会私聊告知目标；多个庇护死亡会排队处理。天使移除后仍保留尚未处理的死者庇护标记与「不好的事」，避免漏处理或丢失自定义惩罚提示。
- 【每日提名次数上限】每天成功发起的提名总次数上限为 max(4, 公开存活人数 / 2 向下取整)，报丧女妖的第二次提名也计入；取消选择目标不消耗次数，跨天、入夜与新局自动清零。每次进入提名阶段都会公告今日上限和当前剩余次数；达到上限后立即停止公聊自由提名倒计时，之后投票结束也不会恢复，并提醒说书人在本次提名结束后立即处决待处决玩家，若没有待处决玩家则进入黑夜；达到上限后仅隐藏玩家的【发起提名】入口，玩家自行选目标的底层入口也会拒绝新提名；说书人的【强制玩家发起提名】入口始终保留，可无视上限继续强制发起，成功后仍照常计入当日提名总数。回到自由阶段后，中央提示会说明玩家自行提名已达上限、说书人仍可强制发起。
- 【胜负结算口径 · 注释修正】说书人通过胜负控制面板手动宣布【善良胜利】/【邪恶胜利】/【平局】时（`g_manualWin = true`），异端分子（101）与戏子（改）（169）的胜负对调能力不再改写说书人指定的结果——此为既有代码行为，本次仅修正两处过时注释：原注释写「异端分子反转所有胜负、全覆盖无例外」，与 `!g_manualWin` 守卫的实际执行路径不符；现明确为「自动结算全覆盖，但手动宣布优先，对调能力让步」。政客（97）的落败转阵营弹窗在手动宣布阵营胜利时仍会触发（side 0/1），与既有行为一致。

### Bug 修复
- 【精神病患者 × 贞洁者 · 能力处决猜拳】修复精神病患者因提名贞洁者而被其能力处决时，可能直接死亡或与错误玩家猜拳的问题。现在这类由角色能力导致的处决会照常进入猜拳，并由说书人担任对手；自己提名自己时仍由说书人猜拳，普通提名处决仍由实际提名者猜拳。
- 【僵怖 × 炸弹人 · 假死残留】修复「僵怖处于假死状态（公开红叉 + 内部算活着）时，被炸弹人爆炸真死」的场景下 `g_zombFake` 残留为 true 的漏洞。原因是炸弹人爆炸的 pierce=true 短路掉了 `BOTC_ZombuulFake`，原本由该函数负责的 `g_zombFake=false` 清理不会执行，导致该座位在后续被 `BOTC_SeatDead` 继续判成活人，胜负判定 / 唤醒 / 技能检测全部错位。已在 `BOTC_MarkDeathRowTokCore` 真死落账前统一撤掉 `g_zombFake`：只要这次走通真死流程，无论之前是否假死过都回到纯死亡状态。
- 【僵怖 × 炸弹人 · 假死僵怖不再被爆炸队列选中】修复「炸弹人爆炸队列包含假死僵怖、导致僵怖被二次爆炸真死」的问题。按官方口径，假死僵怖在公开层面已被当作死亡（红叉已翻、全桌视他为死人），本就不该再被炸弹人波及；`BOTC_BoomKeepConfirm` 原本用 `BOTC_SeatDead`（内部真值算活）判定「已死亡」，导致假死僵怖既不进保留者也不被豁免，直接被塞进爆炸队列真死。已将炸弹人路径上 4 处「是否已死亡 / 是否能选为保留者」的判定统一从 `BOTC_SeatDead` 改为 `BOTC_SeatRegDead`（公开口径，假死僵怖算死）：① 三名保留者合法性校验；② 免死 token 快照过滤；③ 爆炸队列构建（顺时针扫座）；④ 排队期间复查。现在无论说书人是否选僵怖为保留者，假死僵怖都不会被炸弹人二次爆炸真死——他本来就已经"在墓地"。
- 【僵怖 × 炸弹人 · 真僵怖第一次死亡按假死处理】修复「还没假死过的真僵怖被炸弹人爆炸直接真死」的问题。原 `BOTC_BoomBlastKillOne` 调 `BOTC_MarkDeathRowTok` 时传 `pierce=true`，复用了「刺客那一刀穿死」的特例，把僵怖「第一次死亡假死」这条官方规则一并穿掉了。已改为 `pierce=false`：僵怖第一次死亡在 `BOTC_MarkDeathRowTokCore` 内被 `BOTC_ZombuulFake` 短路为假死（`g_zombUsed=true`、`g_zombFake=true`、打红叉、播死亡音效），后续公播「X 死亡」+ PeriodRecord + 魔典刷新照常跑，正好与僵怖假死"全桌看到他死了"的官方口径一致。刺客那一刀仍走自己的 `pierce=true` 路径，不受本次改动影响。

### 角色与机制
- 【私货商人 · 自定义角色创建】说书人可在自定义角色编辑器（1000..1199 槽位）中直接创建多个不同描述的私货商人角色，角色名自由填写，无需包含「私货商人」字样。游戏正式开始倒计时结束后，系统自动扫描本局自定义剧本中所有选中的 1000+ 自定义角色，凡图标基底为私货商人（130）的，均按「【私货商人·角色名】：XXX」格式依次播报各自的能力描述。无论说书人是否已选内置私货商人（130），播报时始终统一加「私货商人·」前缀。
- 【自定义剧本 · 隐藏内置私货商人】自定义剧本（board 7）的角色选择面板中不再显示内置私货商人（130），改由说书人在「传奇/奇遇」分类下创建自定义私货商人角色实现。
- 【灯神（176）· 自定义相克规则】以灯神（176）为图标基底的自定义角色，开局播报格式为「【灯神·角色名】：XXXXX」——第 1 条规则紧跟在冒号后，第 2、3 条规则另起行播报；编辑器为灯神保留 **3 个输入框**，标签分别为「相克规则1」「相克规则2（可选）」「相克规则3（可选）」，三条内容均会在开局公屏播报并自动折行。选择灯神图标时若原内容仍为占位文本，会自动替换为相克规则占位提示；私货商人（130）等其他传奇/奇遇角色仍只显示 1 个「规则内容」输入框，播报格式不变。

### 界面与操作
- 【精神病患者 · 猜拳出拳提示】修复精神病患者与说书人猜拳时，说书人无法通过系统信息得知其出拳选择的问题。现在精神病患者完成选择后，说书人会收到系统信息来源的出拳内容并写入系统消息日志，同时在全桌公告与猜拳面板显示后出现屏幕字幕，避免同帧被覆盖；该提示只发给说书人，不会向其他玩家泄露选择。
- 【提名流程 · 自提名与发言跳过保护】提名阶段开始后的前 10 秒禁止提名者提名自己；有人发起提名时，该计时与自由倒计时一起暂停。A 提名 B 后，A 的质疑发言前 5 秒、B 的反驳发言前 5 秒均禁止本人跳过；A 自己提名自己时，发言前 10 秒禁止跳过。说书人使用「跳过阶段」以及 60 秒发言超时后的系统推进不受限制。
- 【自定义角色编辑器 · 传奇/奇遇图标收紧】创建或编辑「传奇/奇遇」自定义角色时，图标选择弹窗现阶段仅开放私货商人（130）和灯神（176）；天使、哨兵、圣洁之魂、暴风捕手及其他私货商人变体等传奇/奇遇图标全部隐藏，不会出现在候选网格中，也无法通过点击候选格选中；同时将共用角色目录扩容至 5 类，修复传奇/奇遇分类的数组越界隐患。
- 【自定义角色编辑器 · 新增第 5 阵营「传奇/奇遇」】在原有镇民/外来者/爪牙/恶魔 4 个阵营按钮右侧新增第 5 个按钮「传奇/奇遇」（team=4）。选中该分类时：① 默认图标自动设为私货商人（130）；② 图标选择弹窗只允许选择传奇/奇遇（team=4/5）类的角色图标，不再混入镇民/外来者/爪牙/恶魔图标；③ 能力文本输入框从 3 个缩减为 1 个，标签文字由「能力文本1」改为「规则内容」；④ 角色名自由填写，无需包含「私货商人」字样，播报时自动加「私货商人·」前缀。
- 【自定义角色 · 角色名查重】所有 1000..1199 槽位的自定义角色名不能重复（不区分大小写）。说书人在编辑器中输入与其他已有角色同名的角色名时，系统弹出「角色名「XXX」已存在，请换一个不同的名字。」提示，拒绝写入并保留原角色名不变。
- 【酿酒师 · 预写信息弹窗】选择镇民后按目标角色显示对应控件：筑梦师分别选择善良与邪恶候选，祖母填写座位和角色，洗衣妇 / 图书管理员 / 调查员填写两个座位及对应身份，博学者填写两条信息，艺术家等是非角色直接选择是 / 否或阵营；渔夫及其他未单独适配的角色保留通用内容输入。提交内容仅转述给说书人记录，不会立即发给目标玩家，也不会触发真实技能结算。
- 【酿酒师 · 信息控件细化】厨师、共情者、侍女、钟表匠、数学家、神谕者、杂耍艺人、气球驾驶员、赏金猎人、唱诗男孩、女祭司、事务官使用单个数字 / 座位输入框；送葬者、守鸦人、小精灵、炼金术士、国王使用单个角色选择框；贤者、店小二、骑士填写两个座位，贵族填写三个座位；渔夫、郎中使用文本输入框；修行者直接选择顺时针或逆时针；阴阳师选择四个不同角色，其中两个善良、两个邪恶。贤者的第二个座位可留空，店小二与骑士的第二个座位必填且不能与第一座相同，贵族的三个座位均必填。
- 【酿酒师 · 可选镇民收紧】僧侣、贞洁者、猎手、士兵、镇长等无法通过该预写面板提供信息的角色已从首次可选镇民列表移除，「失忆的镇民」同时禁止在首次选角和后续角色网格中选择；该限制只作用于酿酒师模仿对象，不影响说书人正常使用这些角色或其他技能的角色选择。

## 2026-12-04

### 角色与机制
- 【食人族 × 酒鬼】死者真身是酒鬼（14）时，食人族不再自动获得「酒鬼能力」（酒鬼是认知偏差状态而非可使用技能），改为弹出专用面板：说书人从全部镇民中任选一个欺骗食人族（包括酒鬼自以为的那个角色），选完后这份能力自动标记为醉酒（`g_grantDrunkBy = true`），不会正确生效，信息可自由编造。取消则不获得任何能力。
- 【食人族手动选择 · 排除认知偏差本体】食人族手动选择能力面板（mode 47）的候选池中排除酒鬼（14）/ 疯子（38）/ 提线木偶（93）/ 悟道者（118），避免说书人误选后挂上空能力槽。
- 【自定义剧本 · 解除配板校验】自定义剧本（板子 7）点【游戏正式开始】时不再执行开局配板统一检测（外来者配比、邪恶人数配比、重复角色、认知偏差类型与唯一性、提线木偶邻座、堤丰之首 / 卡扎力 / 小怪宝 / 唱诗男孩 / 召唤师等特殊配比校验），也不再拦截「异端分子 × 痢蛭」克星互斥检查。内置剧本保持原校验不变。自定义剧本本就是说书人自由拼装，配比与互斥完全由说书人自行裁定。
- 【自定义剧本 · 解除不在场身份校验】自定义剧本（板子 7）中，「随机 3 个不在场身份」发给恶魔 / 疯子 / 告密者时，候选池不再要求候选角色「一定真不在场」：① 放开「本局已在场角色不参与随机不在场」过滤（原仅无神论者局允许抽到在场角色）；② 放开「认知偏差玩家以为的角色不参与」过滤。候选池仍只从自定义剧本清单内的镇民 / 外来者中抽取，仍不抽酒鬼 / 疯子 / 悟道者本人，3 个身份仍互不重复。

### 界面与操作
- 【自定义角色编辑器 · 图标候选过滤】图标选择弹窗自动过滤掉传奇角色（team=4：哨兵 88 / 圣洁之魂 89 / 暴风捕手 113）与奇遇角色（team=5：私货商人 130 / 私货商人·邪恶茶会 173 / 私货商人·疯子助手 175）的图标，这 6 个槽位在弹窗里直接隐藏、点击路由也做了二次校验，确保说书人只能从镇民 / 外来者 / 爪牙 / 恶魔的图标中为自定义角色选图标。
- 【自定义角色编辑器】自定义剧本页顶部新增第 7 个按钮「自定义角色」，说书人可在独立面板里创建任意数量（最多 200 个）的自定义角色：① 自定义角色分镇民 / 外来者 / 爪牙 / 恶魔 4 个阵营，点阵营按钮切换；② 角色名、能力文本均由说书人在两个输入框中自由填写；③ 图标可从 0..175 全部现有角色图标中任选（图标选择弹窗每页 64 个，3 页翻页），不选时默认使用失忆者（130）图标；④ 所有自定义角色的角色名、阵营、图标基底、能力文本写入说书人本人的 bank（section = `croles`），跨账号 / 跨场次持久化，进图时自动读回；⑤ 自定义角色出现在自定义剧本 4 个阵营的左盘块列表里，可像普通角色一样加入自定义剧本；⑥ 所有自定义角色不具备任何代码级自动唤醒 / 结算逻辑，完全由说书人手工裁决；⑦ 角色详情页对自定义角色单独走分支，只铺「【角色能力】+ 说书人写的能力文本 + 一行提示」，不再读百科九章节。

### Bug 修复
- 【报丧女妖 · 科怪离场后死亡能力被错误收回】修复「恶魔通过科学怪人获得报丧女妖能力 → 恶魔被刀死后触发报丧女妖死亡后能力 → 科学怪人后续离场（死亡/醉酒/中毒/换身份/红唇接位清空科怪来源）」的场景下，已触发的报丧女妖死亡后能力（`g_bansheePower=true` + token 208）被 `BOTC_BansheeDeadPower()` 错误收回的漏洞。原因是该函数每次都复查 `BOTC_HasAbility(q, 131)`，而科怪来源清空后 `BOTC_BoffinActiveFor(q, 131)` 返回 false，导致已生效的死亡后能力被当作「不再拥有报丧女妖能力」而失效。已改为：`g_bansheePower[q]` 已为 true 时不再复查持有资格，仅按自身醉酒/中毒（`BOTC_SeatImpaired`）判定是否失效；未触发过的场景仍走原路径（需持有报丧女妖能力）。符合百科「恶魔死亡后获得的死亡后触发能力应保留」（心上人同款规则）。
- 【不在场身份 · 发送校验索引错位】修复「随机 3 个不在场身份」后点发送给恶魔/爪牙时，明明抽到的角色不在场也不是认知偏差角色，却被系统误报「第 N 个身份已在场，或属于认知偏差玩家看到的身份」的问题。原因是 `g_bluffPick` 存储的是 1-based（角色索引 +1），而发送前的在场/认知偏差校验直接把这个值传给了 `BOTC_RoleInPlay` / `BOTC_RoleCogSeenInPlay`（这两个函数期望 0-based 索引），导致实际检查的是"下一个角色"而非真正抽到的角色。已在两处发送入口（发给所有恶魔、发给所有爪牙）统一修正为 `g_bluffPick[i] - 1`。
- 【道士（123）· 边缘情况对照 Wiki 修复】对照钟楼百科道士词条逐一验证并修复四处偏差：① 选中已死亡的恶魔不再触发道士死亡与恶魔醉酒（原代码仅判断 `BOTC_SeatTeam(t)==3`，未排除 `BOTC_SeatDead(t)` 的恶魔）；② 选中小怪宝看护者（`g_lmSeat`）时等效为选中恶魔，触发道士死亡与看护者醉酒（Wiki 规则细节原文）；③ 道士死亡被旅店老板/僧侣等免死保护挡住时，恶魔当晚不再被打醉酒 token（原代码先打醉酒 token 再标死亡，顺序颠倒；现改为先预查 `BOTC_DeathBlocker`，被挡则两者都不做）；④ 道士死亡或换身份离场时，只清除**自己打的**「醉酒（道士）」token 142（可能存在两个道士能力者：真身 + 食人族/哲学家借来的；新增 `g_dsSrc[14]` 记录来源座位，打 token 时记录、黎明清除时同步清、离场时只清自己的、换局时整体清零）。

### 界面与操作
- 【座位角色标记 · 取消 10 场门槛】玩家反馈「除全员追忆外的剧本无法修改自己座位上的角色标记」。原因是非全员追忆剧本里，玩家点自己座位标记时仍按旧规则卡「总场数 ≥ 10」放行，不足 10 场一律弹「不能修改自己的角色标记」并拒绝。改自己座位的标记本质是个人身份笔记 / 猜身份，现已取消该 10 场门槛：所有剧本下玩家都可以自由修改自己座位上的角色标记（作为个人笔记）；全员追忆（板子 13）仍保持「先猜出自己身份才能改标记」的独立玩法不变。
- 【传奇/奇遇面板 · 垂直滚动条】传奇/奇遇角色日益增多，原面板仅固定显示 4 行、每剧本槽位最多 4 个传奇/奇遇角色。已将面板扩容为 **640×470**，可视行扩展到 **6 行**，每剧本槽位上限从 4 升到 **6**；底部新增「▲ 上一页 / ▼ 下一页」翻页按钮与页码标签（「第 X / Y 页」），当传奇/奇遇角色超过 6 个时自动分页。仅 1 页时隐藏翻页按钮；切剧本时自动重置到第 1 页；页码越界时自动回第 1 页。

### 角色与机制

- 【私货商人·疯子助手（175）· 新角色】新增奇遇角色「私货商人·疯子助手」：开启后，疯子获得的爪牙信息与提线木偶信息（含假提线木偶）会同步私聊给全场所有真恶魔和真爪牙；提线木偶本人、疯子本人不会收到重复副本。挂在所有内置含疯子（38）的剧本（4/6/8/14/15/16/17）的传奇/奇遇面板上、默认关闭；自定义剧本的奇遇分类也可选用。无论疯子是否真的在场，开局都单独向全场播报该规则。首次开启时说书人会收到功能说明弹窗。
- 【隐士（174）· 新角色】新增外来者角色「隐士」：你拥有所有外来者能力。[-0~1外来者]。隐士同时拥有角色列表中所有其他外来者的能力（不含自身、全员追忆占位身份），认知偏差类（酒鬼14/疯子38）通过对应 token 判定是否拥有。
- 【隐士 · 认知偏差自动发放】剧本包含酒鬼（14）时，随机发牌出现的隐士自动打「是酒鬼」token（8）；剧本包含疯子（38）时，自动打「是疯子」token（49）。隐士真身始终为 174，认知偏差 token 仅表示他"以为自己是"的角色。
- 【隐士 · 设置调整】[-0~1外来者]：每局掷一次 50/50，掷到「-1」则外来者 -1、镇民 +1（卡扎力/堤丰之首/限在场时不叠加）。
- 【隐士 · 剧本校验】隐士（174）+ 酒鬼（14）+ 疯子（38）同时在场时阻止配板，提示「隐士会同时获得两种认知偏差，规则冲突」。
- 【隐士 · 认知偏差手动打标】说书人可手动给隐士打酒鬼（8）或疯子（49）认知偏差 token，不受「只能打在镇民/恶魔上」的限制。
- 【隐士 · 玩家视角】说书人魔典显示随机镇民（酒鬼偏差）或随机恶魔（疯子偏差）（以为的角色），只标记「是隐士」token(179)，不打酒鬼/疯子认知偏差 token；玩家魔典显示同一角色，与普通酒鬼/疯子同一套机制。
- 【手动改认知偏差 · 二次选择】说书人在魔典上直接把某座位身份改成酒鬼/疯子/悟道者/提线木偶时，自动弹出二次选择框列出该认知偏差对应的候选角色（酒鬼=镇民 / 疯子=恶魔 / 悟道者=外来者 / 提线木偶=镇民或外来者，仅限当前剧本角色），选择完成后该座位的魔典显示为选中的「以为的角色」并自动打上对应认知 token（是酒鬼8 / 是疯子49 / 是悟道者140 / 是提线木偶118），真身仍记录为认知偏差角色；点击「取消」则回退到修改前的旧身份。
- 【无神论者 · 胜负结算口径调整】无神论者在场时，说书人达成「只剩 ≤2 人存活且说书人未被处决」的特殊胜利（side=2）现在**只算说书人本人获胜**，真实在场的邪恶阵营玩家不再跟着一起算胜方。恭喜名单、结算积分、政客转阵营弹窗三处同步调整：① 恭喜面板不再把邪恶玩家加进胜方名单，仅显示说书人；② `BOTC_StatsRecord` 积分判定改为 side=2 时所有真实玩家统一按落败发 50 积分，邪恶玩家不再拿 100；③ 无神论者局不触发政客「转变阵营一起获胜」弹窗（因为已不存在可跟随的获胜阵营）。对应地，处决说书人时仍仅善良阵营获胜，与原逻辑保持一致。

## 2026-12-02

### Bug 修复
- 【日志容量 · 恢复扩大】静态文本改成字符串常量后，运行时对象池腾出约 2.3 万个名额，日志容量随之上调：公聊 3000→5000、私聊每人 800→900、投票 300→500（合计约 1.8 万条），打到后期不再过早挤掉第一天的信息。
- 【对象引用 · 静态文本改字符串】角色详情（20,590 条）、名词（2,057 条）、传奇（1,044 条）原本全部用 `StringToText` 在开局创建成 text 对象，常驻占用约 2.4 万个引用名额，实测只给日志留出约 2,600 条的余量。现已改为字符串常量数组（带颜色的条目改写为 `<c val>` 标记），内容与配色不变，运行时不再占用对象池，从而大幅提高日志可容纳的条数。

- 【全场时停 · 每拍空转降耗】维齐尔（141）与食人族（74）的状态同步改为「先做一次廉价判断，没有相关内容就整段跳过」：板子里没有这两个角色时，每拍不再执行几十次能力判定。食人族的状态同步同时在 tick 层按拍去重，同一次行动引发的 13 次魔典重绘只结算一次（处决钩子等直接调用点不受影响）。
- 【防死循环兜底】`BOTC_AbilityWorks` 与 `BOTC_SeatImpaired` 增加递归深度上限（64 层）：超过上限按「能力不生效 / 未受影响」返回，只截断递归，不再让整条脚本线程卡死。深度计数在每拍 tick 开头与换局时清零。
- 【全场卡死 · 聊天窗上色降耗】聊天窗每次重画都会把 26 行历史全部重新跑一遍关键词上色（`BOTC_KeyColor` 现在有 196 次全文替换），一条公聊要画 13 个玩家 × 26 行，约 6.6 万次替换。现在上色结果随消息缓存（`g_chatText`），写入时算一次、重画直接复用；换座位 / 重新取名 / 换局时用版本号让缓存失效重建，文案与颜色完全不变。这能显著降低每条公告的脚本耗时，减少后期消息积压。
- 【崩溃 · Galaxy 对象引用数溢出】实机 `ScriptError.txt` 抓到：`Galaxy目标引用数溢出`（`BOTC_ClearAllLogs`）。地图常驻对象本来就接近引擎上限（角色详情文本约 2 万条），上一版在清日志时一次创建 4200 个 text 对象把配额顶爆，所有触发器一起失效（按钮全死）。已删除这批对象创建；同时把日志容量下调（公聊 10000→3000、私聊 4600→800、投票 1000→300），给对象引用数留出余量，降低后期因日志累积再次溢出的概率。
- 【角色表 / 名词页 / 相克页 · 上色缓存】剧本角色表、名词页、相克页的正文是静态文本，原来每次翻页重画都要对每条长文重新跑 196 次关键词替换（一条能力表要画 20 多条）。现在按词条缓存上色结果，只算一次；快速翻页不再堆积脚本开销。
- 【酿酒师 · 输入框按钮无响应】修复酿酒师（172）输入信息时【确定】/【取消】点了没反应、输入框也关不掉的问题：这两个按钮的处理被写在「提名阶段锁」里面，而酿酒师是夜间角色（夜里 `g_phase == 0`），分支永远进不去。现在移到阶段锁外面；同时收回唤醒时会把他正在填的输入框一起收掉，不再留在屏幕上。
- 说明：本轮只做降耗与兜底，不改变任何角色的结算口径和文案；已知的六处重入闸门保持原样。

## 2026-11-29

### 角色与机制

- 【侍女 · 悟道者 / 红唇女郎唤醒】悟道者因自身能力在夜晚实际转变为镇民、红唇女郎在夜晚正常接刀成为新恶魔时，现在会纳入当夜侍女统计；白天转变与小怪宝仅移交照看权不计入，不新增跨夜唤醒或调整夜序。
- 【数学家 · 相克规则完善】修复酒鬼产生错误信息时数学家未记录「未正常生效」的问题：移除 `BOTC_MalfNote` 中对酒鬼的排除，现在酒鬼、提线木偶、悟道者产生错误信息或被邪恶能力影响时，数学家均能正确记录。侍女、引路人与数学家的相克规则此前已实现。
- 【数学家 · 不统计自己】数学家自己的信息错误不再记入「未正常生效」统计，`BOTC_MalfNote` 与 `BOTC_MalfMark` 均排除数学家自己。
- 【杂耍艺人 · 只按真实身份判定】杂耍艺人的猜测判定改为只按目标的真实角色计算，不再将登记层（间谍/陌客干扰）视为猜对。
- 【月之子 / 半兽人 · 陌客间谍弹窗】当场上存在陌客能力者或间谍能力者时，月之子与半兽人选中目标后弹窗由说书人选择判定结果；其他信息类角色（共情者、占卜师、神谕者等）自动检测仍按真实角色阵营进行。
- 【私货商人·邪恶茶会】新增奇遇角色：所有非自定义剧本的传奇／奇遇面板均可添加且默认关闭，自定义剧本也可选用。开启后进入首夜会独立向全场公告，与其他私货商人公告分条显示；首夜所有夜序结束后建立包含除提线木偶外所有爪牙和恶魔的茶会私聊，说书人再次点击【唤醒下一个】或完成夜序的推进按钮时自动解散。当前恶魔为小怪宝，或场上存在罂粟种植者能力者或魔术师能力者时，不建立该茶会。
- 【半兽人 · 失足标记】失足标记只能放置在善良角色身上，现在可以放置在半兽人自己；若持有者后续变为邪恶阵营，系统会立即移除旧标记并重新随机放置到一名善良玩家身上。
- 【占卜师 · 干扰项】随机配板自动指定干扰项时，不再排除占卜师自己，干扰项可以放置在占卜师本人身上；候选池仍仅限定为善良阵营的镇民或外来者（排除陌客）。若干扰项持有者后续变为邪恶阵营，系统会立即移除旧标记并重新随机放置到一名善良玩家身上。
- 【借用能力 · 被动标记联动】失忆者、食人族、小精灵或变脸师获得占卜师、半兽人、店小二或解谜大师的能力时，会自动补齐对应的干扰项、失足、熟客／醉酒或醉酒标记；食人族替换能力、变脸师每夜恢复身份等失去对应能力的路径，会按角色离场清理标记。解谜大师与店小二造成的醉酒在来源死亡后仍然保留，非死亡离场时才移除。
- 【赏金猎人 · 镇民转邪恶概率】镇民加入邪恶的随机目标改为先按能力分类抽档：60% 主动能力者＋无主动能力者，30% 一次性技能＋一次性信息位，10% 持续信息位；抽中组内等概率选择一名玩家。空组不参与抽档，其权重按比例分给其余非空组；三组均为空时仍在全体其他镇民中等概率兜底。真赏金猎人与通过哲学家／失忆者获得该能力的角色共用此规则。
- 【赏金猎人 × 哲学家 · 相克】哲学家获得了赏金猎人的能力时，可能会有一名镇民玩家转变为邪恶。随机挑人规则与配板阶段一致；场上已经有镇民被转为邪恶（例如真赏金猎人在场、配板阶段已经转过）时跳过，不重复转。中毒/醉酒浪费一次机会、真身酒鬼/提线木偶、以及借来哲学家能力的分支均不触发。
- 【赏金猎人 × 失忆者 · 相克】失忆者获得了赏金猎人的能力时，同样可能会有一名镇民玩家转变为邪恶，随机规则与上面相同；含失忆者借到哲学家能力后再选赏金猎人的情况。
- 【哲学家 · 多名同角色玩家】哲学家获得能力时，若场上有多名真身为该角色的玩家，不再自动让座位号最小的那名玩家醉酒，改为弹窗让说书人输入座位号指定醉酒目标；候选列表会在弹窗文案中列出。只有 1 名候选时仍自动选定，无需弹窗；输入非候选座位号会提示并保留弹窗，取消弹窗时回退到座位号最小的同角色玩家。
- 【侍臣 · 多名同角色玩家】侍臣选择角色后，若场上有多名登记为该角色的玩家，不再进入魔典点选确认，改为弹窗列出候选座位并由说书人输入座位号指定其中一名醉酒；只有 1 名候选时仍自动结算。输入非候选座位号会提示并保留弹窗，取消弹窗时回退到座位号最小的同角色玩家。

### 界面与操作

- 【取名 · 停用随机彩色】取名阶段不再创建或显示【随机彩色】按钮，说书人的等待提示不再引导使用该功能；自选名、留空随机取名及手动颜色代码校验保持不变。
- 【三个不在场身份 · 分校验范围】发送给恶魔或爪牙前会按最新身份与认知标记复核，拦截在场角色及认知偏差玩家看到的身份；手动发送给指定玩家、发送给疯子不限制，可发送在场角色。无神论者局仍按既有规则允许重复身份。
- 【私聊 / 邀请 · 静默答复】发起私聊或邀请加入后，只要对方没有同意，一律不再向发起人反馈任何信息——取消原先到 15 秒超时点统一弹出的「对方没有在 15 秒内回应，私聊请求已自动取消。」；拒绝 / 超时 / 对方忙 / 房间忙 / 人数已满等失败情况都只停留在「已向 X 发出私聊请求，等待对方同意。」的等待提示，不再额外弹取消提示。
- 【私聊 / 邀请 · 冷却时机】发起私聊和邀请加入的 15 秒重复申请冷却，改为从发起那一刻起开始计时，不再等对方选择（拒绝 / 超时）后才补记；邀请未发出即失败（对方忙、已在别处私聊、房间忙、人数已满）的路径也从发起瞬间记 15 秒。
- 【加入私聊 · 先问被点成员】玩家想加入某私聊房间、点到的是房间里的普通成员（而非房主）时，先询问该成员是否同意；成员同意后，再向房主发起加入审批，而不是直接问房主。被点成员拒绝或 15 秒超时均静默取消，不通知发起人。
- 【邪恶茶会 · 1 分钟提醒】小怪宝恶人频道、帽匠死亡茶会与私货商人·邪恶茶会开始满 1 分钟后，系统会自动在茶会频道里提醒所有成员（含说书人）：「当前已经私聊 1 分钟，过长的茶会可能会让其他玩家获得额外信息，夜晚时间不宜过长。」每条频道只提醒一次，不重复刷屏；频道在 1 分钟内已解散则不提醒。

### 其他

- 【工具链 · Galaxy 检查器替换】`tools\botc.cmd check` 的语法检查改由随仓库内置的
  galaxy-checker（`tools/vendor/galaxy_checker`，GPL-3.0）完成，新增类型检查、原生函数
  签名校验和全局/局部内存上限校验；同一份脚本检查耗时由约 3 分钟降到约 16 秒。
  项目专有规则（BOM/CRLF、板子数组容量、`TriggerCreate` 回调签名、空格补齐损坏、
  角色扫描上限）保持不变，只跑这批规则可加 `--fast`（约 3 秒）。
- 【工具链 · 地图检查】`tools\botc.cmd inspect` 在列出包内成员和依赖之后，会用同一套检查器
  按图内依赖检查整张地图的 `MapScript.galaxy`，有 error 时返回非零退出码。
- 【工具链 · 官方库】内置 Build 98370 官方库精简集在 `tools/vendor/galaxy_libs/98370`；
  需要按 `Triggers` 在内存中重建整图脚本时，用 `BOTC_GALAXY_LIBS` 指向完整官方库目录。

### 新剧本

- 新增剧本【牵丝戏】（板子 17，作者 终身误，25 个角色 + 圣洁之魂）：镇民 图书管理员 / 祖母 / 钦天监 / 侍女 / 舞蛇人 / 气球驾驶员 / 神谕者 / 狸猫 / 博学者 / 戏法师 / 变脸师 / 偃师 / 戏子（改）；外来者 疯子 / 逆臣 / 酒鬼 / 入殓师；爪牙 酿酒师 / 红唇女郎 / 画皮 / 提线木偶；恶魔 小恶魔 / 亡骨魔 / 痢蛭 / 姑获鸟。入口在「更多剧本」第 2 页第 2 格，封面用题字图生成 `botc_board_qsx.dds`（背景透明）。板子号上限扩到 17：选板 / 开始说书 / 随机配板等 14 处 `b > 16` 校验与 `-board` 命令同步放行，点击选中会正常打钩、可以开始。
- 【聊天上色】`BOTC_KeyColor` 自动补齐未登记的角色名：梼杌 / 姑获鸟（恶魔红）、戏子（改）/ 狸猫 / 偃师（镇民蓝）、失忆的镇民 / 外来者 / 爪牙 / 恶魔（按阵营）、限（爪牙橙）；之前这些新角色在聊天里是白色。

### 新角色

- 新增爪牙角色【酿酒师】（角色索引 172，山雨欲来）：每个夜晚，你要选择一个镇民角色：当他下一次通过自身能力获取信息时，改为得知你给出的信息。实现方式：到了酿酒师的行动轮次，唤醒酿酒师玩家本人，由他在身份网格里选择一名镇民角色（提示只写「选择一名镇民角色」），然后给他弹输入框，输入的信息会私聊发给说书人：「酿酒师选择让 X 得知信息：…」。新增身份 / 夜序图标与官网详情页；角色索引扩到 172（数组 173、扫描上限与夜序表同步）。聊天关键词表补充「酿酒师」橙色。
- 新增镇民角色【偃师】（角色索引 171，山雨欲来）：如果你在夜晚死亡，你与一名存活爪牙玩家交换角色。只在夜间被杀死时触发，变成活尸不算；交换只换身份不换阵营，双方都会得知新身份；没有存活爪牙时照常死亡；交换发生在死亡结算之后，不会当晚再次触发。新增身份 / 夜序图标与详情页；角色索引整体扩到 171（数组 172、扫描上限与夜序表同步）。

### 合并上游

- 合并发布者 PR #28「修改私聊功能」：私聊请求失败改为在原 15 秒超时点统一提示、失败冷却从收到提示开始计时、请求代次（`g_pmGen`）保证阶段切换 / 换座 / 重开时过期提示不补发；发起私聊 / 邀请 / 加入的提示不再暴露内部状态；私聊会话建立、加入、邀请、拒绝、作废流程按上游口径调整；`BOTC_LeftCleanup` / `BOTC_Init` / 阶段 UI 切换同步上游。仅动私聊与请求相关代码，角色 167~171 与本地修复保持不变。
- 【角色编号冲突 · 私货商人·邪恶茶会迁移】保留上游 167 梼杌、168 姑获鸟、169 戏子（改）、170 狸猫、171 偃师、172 酿酒师，将本地私货商人·邪恶茶会由 167 迁移至 173；角色数组容量统一扩至 174，普通角色发牌与技能边界仍保持 172，茶会继续只按奇遇角色接入。茶会详情页改占用未使用的 21158～21161 行，避开上游梼杌详情；双方剧本、角色能力、借能力结算与相克规则均保留。
- 【合并验证】`tools\botc.cmd check`、地图构建与构建产物 `inspect` 均通过，未启动星际争霸 II；82 项完整测试中 76 项通过，剩余 4 个失败和 2 个错误均在合并前可复现，本次合并相关定向测试全部通过。

### Bug 修复

- 【随机配板 · 外来者设置修正】统一基础人数与角色修正的结算顺序：基础外来者为 0 时先按既有 75% 概率增加 1 名，再应用角色修正。男爵 `+2`、方古 `+1`、亡骨魔 `-1`、饕餮 `+1`、赶尸人 `-1` 强制生效；教父严格按 `-1/+1`、气球驾驶员按 `0/+1`、哨兵按 `-1/0/+1`、巡山人按 `0/+1` 结算。删除角色修正后的「4 外来者降为 3」「超过 4 强制降为 4」等覆盖，最终只按座位物理上限收敛。
- 【随机发牌 / 手动随机 / 开局校验 · 配比统一】三条路径共用相同的外来者数量规则，开局校验按各角色的离散调整方向逐项验证，不再把教父「不调整」误当成合法配比。提线木偶的假气球驾驶员、假巡山人参与对应校验，教父只认真身；手动随机在全部角色抽完后同步实际外来者与镇民张数，避免后抽角色改变设置结果。
- 【军团 / 卡扎力 / 堤丰之首 / 限 · 特殊外来者配比】军团仍最多配置 1 名外来者；卡扎力、堤丰之首与限沿用各自的任意外来者数量规则并跳过普通配比校验。卡扎力按随机目标减去当前已有外来者数补差，不再把目标误当作额外新增数量。
- 【悟道者 · 认知外来者】修复剧本内外来者候选耗尽后，兜底从全局外来者池补牌、可能给剧本外圣徒的问题：候选耗尽时改为从当前剧本镇民中选择替代真牌，不再发放剧本外认知身份；首夜认知角色网格与最终写入同步增加当前剧本校验，无神论者局允许重复但也不得越过剧本范围。
- 【小怪宝 · 手动更换恶魔】修复随机到小怪宝后，说书人在开局前把一名爪牙改成其他恶魔，仍被残留的小怪宝状态按「0 恶魔、额外 1 爪牙」校验而阻止开始的问题：改放普通恶魔时同步退出小怪宝状态、清空照看座位与残留 token，合法普通阵容可正常开始。
- 【教父 · 外来者双向配比】手动配板的随机选择现在会按本局掷到的方向实际应用外来者 `+1/-1` 名额；该方向仅作为随机初始配比，说书人手动改成另一方向后仍可通过开局校验，提示文案同步明确两个方向均可使用。
- 【猎手 × 痢蛭 × 间谍】修复间谍作为痢蛭宿主时被「猎手 × 间谍」自动免死逻辑覆盖的问题：清醒且能力可用的猎手选择存活宿主时，现在优先按「猎手 × 痢蛭」相克结算宿主死亡；普通间谍目标仍自动不死亡，说书人提示同步修正。
- 【酿酒师 · 输入框确认】修复酿酒师输入信息窗口高度不足导致【确定】/【取消】按钮超出父窗口、点击无效的问题；扩大窗口高度后按钮命中区域完整可用。
- 【疯子 · 首夜假恶魔】自认的恶魔首夜有行动时（例如痢蛭选宿主），按「自认恶魔首夜顺位 − 1」唤醒，排在真恶魔之前，不再固定挤在第 15 位（早于恶魔信息 / 提线木偶，容易被看穿）。
- 【红唇女郎 · 接位变错恶魔】红叉类死亡（如痢蛭宿主死亡后痢蛭立刻红叉、普通红叉等）不经过 `BOTC_MarkDeathRowTok`，`g_demonKind` 会停在旧值（新局默认小恶魔）；现在 `BOTC_MarkDeadPlain` 落地死亡前按真实角色补记，红唇 / 传位会变成实际死掉的那只恶魔。
- 【角色索引】整体扩到 171（数组 172、扫描上限与夜序表同步），狸猫（170）详情页与夜序保持上一版。

## 2026-11-28

### 新角色

- 新增镇民角色【戏子（改）】（角色索引 169，山雨欲来）：其他善良玩家醉酒（旅行者除外），你们互相认识且无法转变阵营，对调胜负结果，即使你失去能力。
- 入夜时为所有善良玩家刷新「醉酒（戏子（改））」标记；首个夜晚的爪牙 / 恶魔互认之后，向所有善良玩家发送「戏子（改）在场，X 是善良玩家」互认信息（疯子不参与）。
- 相克：疯子不会因为戏子（改）参与互认、也不会醉酒；国王 / 告密者 / 落难少女 / 书生 / 无神论者不会醉酒；哥布林 / 恐惧之灵 / 无神论者产生的胜负不会被对调。
- 新增身份 / 夜序 / token 图标；角色索引整体扩到 169（数组 170、扫描上限与夜序表同步）。
- 新增镇民角色【狸猫】（角色索引 170）：每个夜晚*选择一名玩家，如果他是善良角色且当晚被邪恶角色杀死，狸猫和他交换角色；新增身份 / 夜序 / token 图标，角色索引扩到 170（数组 171、扫描上限同步）。

### Bug 修复

- 【狸猫 · 夜序】按《夜晚行动顺序一览》把狸猫的其他夜行动顺序从 66 改到第 20 位（巫师之后、赌徒之前），首夜仍不行动。
- 【狸猫 · 角色详情】角色能力的具体介绍改为官网原文：角色简介、范例、运作方式、提示标记（太子）、规则细节与相克规则、角色信息全部按钟楼百科录入。
- 【狸猫 · 角色能力表】补上 `g_tipAbility[170]`（之前为空，角色能力表里狸猫的介绍是空白）。
- 【狸猫 × 活尸】狸猫选中的玩家如果当晚被邪恶角色能力杀死并成为活尸，不再与狸猫交换身份。
- 【狸猫 · 图标】修复角色 170 的三张图标（身份 128×128 / 夜序 85×85 / token 48×48）DDS 头格式错误（像素格式标志是 0xff0000、caps 为 0、文件短 12 字节）、游戏读不出贴图的问题；按标准 128 字节头（未压缩 BGRA）重新生成。

- 【戏子（改）· 善良醉酒】确认发放身份、正式开始进入第 1 夜时都会立刻同步「醉酒（戏子（改））」标记（之前首夜不经过 BOTC_NightGo，第一天看不到标记）；哲学家 / 食人族 / 失忆者等获得戏子能力的瞬间也会立刻同步，并在当夜补发互认信息（同一夜只发一次）。
- 【戏子（改）· 脚本编译】修复把 `actor` 当局部变量名、与 SC2 编译器的保留类型冲突，导致 `BOTC_CustomLogic.galaxy` 报「语法错误」、整份脚本不执行的问题；`tools\botc.cmd check` 新增保留字检查，构建前即可拦住同类错误。

## 2026-11-27

### 新角色

- 新增恶魔角色【梼杌】（角色索引 167）：首夜跳过爪牙、恶魔与提线木偶信息；每晚选择玩家令其死亡；被处决时可让一名存活且具有能力的爪牙失去能力并替代死亡。
- 新增梼杌角色图标、夜晚图标与失能标记素材；失能标记沿用传教士的不可唤醒与被动能力失效判定。
- 暂不加入梼杌相克规则，待后续单独实现。
- 新增恶魔角色【姑获鸟】（角色索引 168，山雨欲来）：每个夜晚*选择一名玩家令其死亡；每局游戏限一次，当爪牙（或互动干扰类角色）死于处决的瞬间，由说书人在身份网格中选择一名爪牙，姑获鸟获得他的能力（仍保持姑获鸟，夜间在该能力被唤醒时可用）。
- 姑获鸟新增身份图标（128×128）、夜序图标（85×85）、token 图标（48×48），以及「死亡（姑获鸟）」「获得能力（姑获鸟）」两枚标记；角色索引整体扩到 168，相关数组长度扩到 169、扫描上限与夜序表同步。
- 【梼杌 · 夜间击杀】补上梼杌的击杀结算：夜间确认目标后走恶魔击杀统一通道（僧侣保护、免死、士兵、镇长替死、恶魔死亡与传位照常判定），不再出现「选了人却不死、也没有死亡标记」；新增「死亡（梼杌）」死亡标记（token 214，48×48 图标）。

### Bug 修复

- 【提线木偶 · 我该做什么】修复提线木偶的帮助页「我该做什么？」错误显示爪牙版指引的问题：现在按他自以为的身份阵营显示，与角色名 / 能力页保持一致。
- 【画皮 · 复活】画皮阻止死亡并复活目标后，不再恢复目标的任何东西：一次性能力、首夜（首夜信息位、祖母等不会再次触发）、声称（猎手 / 造谣者 / 月之子 / 呆瓜 / 杂耍艺人）全部保持原样；说书人手动复活画皮选中目标 / 画皮活尸时同样不刷新。
- 【梼杌 · 图标素材】修复梼杌三张图标（身份 128×128、夜序 85×85、失能标记 48×48）DDS 头写成 132 字节、标志位与 pitch 错误导致游戏读不到贴图的问题：统一改写为标准 128 字节头（未压缩 BGRA，对齐 148..166 的既有格式）。
- 【梼杌 · 处决播报】处决替死时的公开播报与时段记录改为与其他角色一致（「被处决了，但不知道为什么，他并没有死亡。」/「被处决（没有死亡）」），不再出现「梼杌替死」字样。
- 【脚本初始化 · 角色上限漏扩数组】修复角色上限扩到 167 后 `g_roleDeathTok` / `g_csel` / `g_rsPick` / `g_scrUsed` 仍按 167 声明、初始化却写到下标 167 的问题：地图载入后 `BOTC_GrimInitData()` 报「正在尝试访问超过数组边界的元素」，初始化中断，界面与按钮全部不出现。同步把 `g_faceEver` 座位步长由 164 扩到 168，角色扫描循环统一到 168。
- 【构建自检 · 循环下标越界】`tools\botc.cmd check` 新增「循环变量作数组下标、循环上限超过容量」检查，角色上限扫描提示扩到 167，避免下次新增角色再静默崩在初始化。


## 2026-11-26

### 修复

- 【界面全部消失 · 初始化数组越界】修复进入地图后所有自定义按钮／面板都不出现的问题：私聊日志容量按每人 5000 条扩到 14×5000＝70000 时，单个数组长度超过 Galaxy 上限 65536，运行时被截断；地图初始化清空日志时直接报「正在尝试访问超过数组边界的元素」，后续建界面的流程全部中断。现容量改为每人 4600 条（14×4600＝64400），并在数组声明处注明「单数组长度必须小于 65536」，避免以后再把容量调回越界值；公聊 10000 条、投票 1000 条不变。

### 界面与操作

- 【竞选角色 · 七选项下拉框】原 4 个独立竞选按钮改为 1 个下拉框，选项依次为不竞选、竞选善良阵营、
  竞选邪恶阵营、竞选镇民／外来者／爪牙／恶魔角色。所有玩家默认不竞选；关闭（保存）后写入本地，
  说书人下一次【随机配板】时重新同步各玩家存档，保存后立即生效（不再需要重进剧本或地图）。
- 【聊天与日志 · 重开清理】切换剧本、重新开始，以及游戏正式开始倒计时结束进入第 1 夜时，都会清空公聊及所有人（含说书人）的私聊频道和可回看日志；取消游戏正式开始不再清空上述频道与日志。
- 【阶段切换 · 阅读面板保留】说书人确认下发角色、倒计时进入第 1 夜，以及进入白天、私聊、公聊、夜晚或提名阶段时，不再强制关闭魔典、日志、剧本角色表／夜间行动顺序表／失忆角色表、游戏帮助、规则百科、竞选角色和笔记；除提名阶段外不再自动展开魔典，提名阶段则强制为全员展开且无法关闭，离开提名后恢复自由开关；确认下发角色后仍会强制打开游戏帮助的【我的角色】页面。
- 【说书人评分 · 本局积分领取条件】玩家在结算阶段成功给说书人评分后，才会获得本局积分：获胜 100、未获胜 50（含手动平局）；未评分不发放，重复评分不会重复获得。测试局及说书人退出导致的不计分平局仍不发放，说书人的评分积分、声望和平均分统计保持不变。
- 【胜负控制 · 手动平局】说书人胜负面板新增【平局】按钮，可直接宣布本局所有玩家平局、没有胜者；手动平局正常计入场次，所有参与玩家成功评分后各增加 50 积分且不增加任何阵营胜场。说书人退出导致的不计分平局规则保持不变。
- 【规则百科 · 入口按钮】点击【规则百科】可打开面板，面板已打开时再次点击同一按钮即可关闭。
- 【教父 · 手选外来者】多选网格中的已选角色保留在原位，并在左上角显示绿色勾选；再次点击可取消选择，勾选与已选数量同步刷新。
- 【阴阳师 · 四角色选择】改用与教父相同的身份多选网格，可同屏选择并取消角色；选满 2 个善良和 2 个邪恶角色后点击【确定（发送）】统一发送，未满足数量或阵营要求时保留面板并提示，仍只发送四个角色且不区分哪两个在场。
- 【日志容量与复盘清理】公聊日志上限由 7200 条提升至 10000 条，每人私聊日志由 1800 条提升至 4600 条，投票日志最终容量调整为 1000 条；删除旧复盘正文、身份快照及上一局白天私聊备份，新复盘直接显示说书人本局私聊日志并保留结算时星际名快照；「复盘日志」仅在胜负结算阶段提供，重新开始后自动退出复盘视图，不再保留或显示上一局复盘。
- 【邪恶频道 · 记录清理】删除已停用的邪恶小窗、200 条记录及第一天投票残留；邪恶阵营人数与座位统计等角色机制不变。
- 【随机配板 · 精简说书人提示】不再显示持续信息位与一次性信息位／能力者的实际数量、目标数量及剧本候选数量统计；信息位配额计算与随机配板逻辑保持不变。
- 【夜序答题框 · 脚本预填答案】厨师、共情者、侍女、钟表匠、数学家、神谕者、杂耍艺人的数字框打开时，脚本已把答案填进输入框，说书人可直接确定或改掉：
  - 钟表匠预填恶魔与最近爪牙的距离；数学家预填带「未正常生效」标记的人数；杂耍艺人按当天公开猜测自动算出猜对几个（真身或登记层对上均算猜对）。
  - 只有能力正常生效且没有涡流／熊孩子／活尸等信息错误时才预填；中毒、醉酒、提线木偶等情况下输入框留空，仍由说书人自行拟答案。
  - 弹窗下方提示行会注明是否已预填，以及是否必须发错误信息。
- 【夜序 / 说书人弹窗 · 逐级返回】多级弹窗取消或点右上角 X 不再「一取消全消失」，改为回到上一级：
  - 夜序：从「是否发动」询问进入的侍臣 / 哲学家 / 工程师子面板，取消后回到该询问；工程师选角色网格关闭后回到工程师面板；「多重能力」菜单点开的子面板取消后回到能力选择菜单。
  - 夜序：麻脸巫婆选「酒鬼 / 疯子 / 悟道者」的认知身份面板取消后回到她的技能面板重新选择，本次改造不再直接作废。
  - 说书人：筑梦师 / 洗衣妇等答题框点开的身份网格取消后回到原答题框；授予角色、伪装 3 个不在场身份、帽匠询问同样逐级返回，已选内容保持不变。
  - 阴阳师多选取消仍按原规则直接清空本次选择；新一局自动清空返回栈。
- 【起名规则 · 星际名与名称占用】禁止起与其他在座真人（含说书人）相同的星际名称，但仍可使用自己的星际名称；玩家重名、星际名称及官方随机名称库的比较统一忽略英文字母大小写。
- 【起名规则 · 纯数字限制】禁止使用数值为 0～999 的纯数字名称，包含带前导零的写法；1000 及以上的纯数字名称不受此限制。

### 角色与机制

- 【侍女 · 自身能力转阵营唤醒】莽夫、异教领袖因自身能力实际转变阵营，以及逆臣在其不共戴天目标被处决后本人实际转为邪恶时，现在会记录为当夜因自身能力醒来，侍女检测可正确计数；阵营未变时不计入，逆臣本人被处决后仅其目标转邪恶也不计入。
- 【魔像 / 贞洁者 / 猎手 · 陌客与间谍自动相克】场上没有无神论者时：魔像能力者提名间谍能力者，延迟 1～5 秒后自动判定间谍能力者死亡；陌客能力者提名贞洁者，延迟 1～5 秒后自动判定陌客能力者不被处决；猎手声称并选择间谍能力者，延迟 1～5 秒后自动判定间谍能力者不死亡。三种情况均不弹窗，也不受伪装登记阵营影响；无神论者在场时仍由说书人手动裁定，5 秒真值兜底保持不变。
- 【竞选角色 · 权重规则】不竞选无加成；善良阵营使镇民和外来者基础权重 ×1.5，邪恶阵营使爪牙和恶魔
  基础权重 ×1.5；竞选镇民／外来者／爪牙／恶魔角色分别使对应类型基础权重 ×2。特殊归类为：
  酒鬼＝善良／镇民，悟道者＝善良／外来者，疯子＝邪恶／恶魔，提线木偶＝善良／镇民／外来者。
  善良角色发牌按「类别 × 类别内角色」两段加权，无竞选时保持原概率。
- 【陌客 / 间谍 · 特殊相克超时兜底】陌客能力者或间谍能力者涉及猎手声称、贞洁者被提名或魔像提名的说书人手动判定时，若 5 秒未选择，将按其真实角色类型（镇民／外来者／爪牙／恶魔）自动判定，不再使用伪装登记结果；猎手 × 陌客原有的 15 秒默认否同步改为 5 秒真值兜底，其他特殊相克规则不变。
- 【猎手 / 精神病患者 / 贞洁者 / 魔像 · 判定节奏与无神论者兜底】猎手与精神病患者声称的自动判定延迟由 1～15 秒统一缩短为 1～5 秒，贞洁者与魔像提名判定继续保持 1～5 秒；无神论者在场时，四种能力的说书人手动判定弹窗若 5 秒未选择，将按对应自动判定结果结算，不再无限等待或默认无事发生；其他特殊相克的手动裁定规则保持不变。
- 【书生 · 已猜测标记】删除旧「已被猜测（书生）」，重做「已猜测（书生）」：
  - 所有真恶魔与所有书生共用一次真实猜测机会；猜错时所有书生能力者分别记录，猜中任意一名时恶魔获得一次夜间额外行动，其余未猜中的能力者分别记录。共享机会由独立持久状态记录，不再以标记是否仍存在为准。
  - 行动后或对应能力者当晚中毒／醉酒时，标记移回该能力者，黎明不再清除；游戏结束或能力者换身份、离场时，只清除以他为来源的标记，不影响其他能力者。能力者死亡后仍保留能力和标记，恶魔仍可猜测他。
- 【获得能力 · 借能力场景同步排除自身真身】哲学家、炼金术士、失忆者、食人族、变脸师、小精灵等角色通过借用他人能力再获得新能力时，选择网格会同步排除自己的真身角色，避免借能力绕回自己；食人族自动获得善良处决者能力时，若死者与自身真身角色相同则改为手动选择，不再自动获得。
- 【店小二 / 解谜大师 · 醉酒目标规则调整】醉酒标记放置规则更新：
  - 仅自动放置在镇民角色上，不会放置在外来者／爪牙／恶魔身上；若不存在清醒的镇民，则允许放置在中毒／醉酒的镇民身上。
  - 不会放置在店小二／解谜大师自己身上，同时排除失忆者。
  - 概率分类调整：持续信息位 20%、一次性信息位＋一次性能力者 50%、主动能力者 30%。
  - 一次性能力者（侍臣／教授／艺术家／巡山人／工程师／渔夫／鸩／杂技演员／猎手）重新纳入加权池，与一次性信息位合并计算 50% 权重。

### Bug 修复

- 【脚本编译 · 按钮全部消失】修复同一批角色改动引用未声明的 g_alive、未定义的 BOTC_Alive 与 BOTC_HasTok，导致整份脚本编译失败且游戏内按钮全部不显示的问题；两处存活判定统一改用现有死亡状态函数，额外死亡目标存活判定改用同一口径，三处复活 token 查询改用现有 token 函数。
- 【书生 · 猜测资格与共享机会】未获告知书生在场的真恶魔不能消耗猜测机会，也不会通过无效目标反馈提前识别书生；多名真恶魔与多名书生共用一次真实猜测机会，中毒／醉酒的真恶魔提交后同样消耗。机会改为本局独立持久状态，不再因标记清理、换夜或来源离场而恢复；后续恶魔仍只收到普通提交反馈，不会得知猜测结果或其他恶魔是否已耗用机会。
- 【书生 · 恶魔负面能力与死亡归因】真恶魔执行书生额外死亡时，士兵免疫、僧侣保护和魔鬼代言人免死会正常生效；疯子或已变为非恶魔的执行者不套用这层保护。最终死亡仍记录为非恶魔攻击，不触发亡骨魔保留被杀爪牙能力，也不触发守鸦人、贤者、报丧女妖等恶魔攻击联动。
- 【书生 · 中途告知、死亡获得与额外死亡时机】书生中途被创造或玩家中途获得书生能力时，尚未得知的恶魔会在当夜补收「书生在场」；按座位持久记录已告知状态，不再随单夜标记漏发或重复发送。区分存活时获得与死亡时才获得能力：后者不会触发告知、不能被恶魔猜测，也不能产生额外死亡；存活时获得后再死亡仍保持有效。猜中后的额外死亡会等待该恶魔当晚普通行动结束，并持久记录普通行动完成夜号；上述状态随换座位迁移，在新一局、换夜和变脸师恢复身份时正确重置或同步。
- 【解谜大师 · 猜测判定与死亡限制】只有猜中携带「醉酒（解谜大师）」标记的玩家才算猜对；清醒健康的能力者猜中时，说书人必须填写恶魔座位，未猜中时必须填写非恶魔座位，中毒／醉酒时仍由说书人裁定。死亡能力者不能再通过公开猜测、夜间猜测或说书人手动唤醒进行猜测，解谜大师死亡后其造成的醉酒仍然持续。
- 【解谜大师 · 已猜测标记归属】「已猜测」改为放在实际发动能力的玩家身上，不再错放给真解谜大师或被其他能力者消耗；能力者死亡或离场时只收回自己的标记，真解谜大师离场不会误清其他能力者的记录。
- 【教授 · 复活当夜夜序】修复教授复活镇民后，自动夜序会重新唤醒夜序早于教授的角色的问题；现在这类角色当夜不再补醒，夜序在教授之后的角色仍会在当晚后续正常行动。
- 【沙巴洛斯 / 哈迪寂亚 · 复活当夜夜序】修复两种恶魔复活镇民后仍按教授夜序判断是否补醒的问题；现在分别以沙巴洛斯、哈迪寂亚的夜序为界，早于复活来源的镇民当夜不再补醒，晚于复活来源的镇民在当晚后续正常行动。
- 【随机配板 · 座位未分配角色】修复随机配板有小概率出现一个或多个座位没有身份的问题：善良角色发座时，「死亡＋无主动能力者 ≤ 2」的重抽分支用同一个循环变量遍历角色池，把外层按座位发牌的座位下标一起改掉，导致跳过或重复处理座位，最后留下空身份。现重抽分支改用独立下标，并在发座结束后补一层兜底：仍有空身份的善良座位会补发本局未使用的镇民，绝不留下空座位。

## 2026-11-25

### 角色与机制

- 【随机配板 · 信息位配额重做】随机配板与随机三个不在场身份完全解耦。持续信息位按剧本候选数独立抽取：0 个不调整，1 个时 50% 发 1 个，2 个时 70% 发 1 个 / 30% 发 2 个，3 个及以上时 50% 发 2 个 / 50% 发 3 个；一次性信息位与一次性能力者合计 0 / 1 / 2 / 3 个各占 25%，候选或镇民格不足时按实际上限缩减。
- 【随机配板 · 主动能力与兜底上限】主动能力者不另设数量上限，优先满足持续信息位和一次性角色配额；死亡能力者与无主动能力者仍合计至多 2 个，只在没有不破坏前述配额的补位角色时突破上限。
- 【随机不在场身份 · 独立优先持续信息位】不再读取随机配板的预选或锁定结果；剩余候选中有持续信息位时必发 1～2 个，其余位置先随机镇民、不足再用外来者补齐，并继续排除酒鬼、疯子、无神论者及认知偏差假身份。

### Bug 修复

- 【自定义剧本 · 16:10 分辨率】修复“选用此剧本”按钮从屏幕右边界开始、导致仅显示“保存”的问题；两个按钮改为右侧上下排列并右对齐，16:10 与 16:9 下均可完整显示，存档槽位与按钮功能不变。

## 2026-11-24

### 界面与操作

- 【踢出投票 · 跨阶段保留】踢出玩家的投票不再随阶段变化（切昼夜 / 进提名 / 切公聊私聊）被强制取消：
  60 秒倒计时和【是】【否】按钮继续保留，投票可跨阶段走完；开局前、取消开局、切换剧本等重开路径仍照常作废。
- 【公聊 / 私聊倒计时 · 字号】倒计时文字由 16 号调整为 20 号常规字体，不加粗；公聊与私聊共用同一字号。
- 【日志 × 时段计时 · 面板层级】说书人【时段计时（填秒数）】面板调整到日志面板下层，打开日志时不再被倒计时设置面板遮挡；计时与日志功能不变。
- 【时段计时 · 输入框加高】说书人填写秒数的输入框由 30 加高至 40，数字不再被上下裁切；「秒数」标签垂直居中，下方说明文字同步下移避让。
- 【随机配板 · 精简说书人提示】不再向说书人私聊发送「配板 × 不在场」的持续信息位预选／降级提示，以及失忆者因善良玩家总场数不足而替换角色的提示；持续信息位规划、降级和失忆者替换逻辑保持不变。
- 【随机配板 · 精简说书人提示】隐藏军团、麻脸巫婆、通用外来者收敛、疯子、酒鬼认知兜底、村夫及精神病患者联动的说书人系统提醒；相关配板、概率与角色替换逻辑保持不变。

### 角色与机制

- 【获得能力 · 不能获得自身能力】哲学家不能选择哲学家、失忆者不能选择失忆者、食人族不能选择食人族、
  变脸师不能选择变脸师，小精灵、炼金术士、瘟疫医生同样不能选择自身角色。以上角色的能力被其他角色借走后
  再进入嵌套选择（如食人族借到哲学家能力后再选一层）时，同样会把借能力那位自己的角色从网格里剔除。
- 【镇民 · 信息／能力分类】猎手、艺术家、渔夫、杂技演员、巡山人调整为一次性能力者（共 9 名）；小精灵、异教领袖、变脸师、戏法师调整为主动能力者（共 23 名）。原“夜间能力者”更名为“主动能力者”，删除“白天能力者”分类；随机发牌、认知偏差和不在场身份分层同步读取新分类。
- 【失忆者 · 首夜能力选择夜序】首夜选择能力改为在失忆者自己的夜序进行，位于科学怪人之后、哲学家之前；此步只提醒说书人决定能力，不唤醒失忆者本人。选定后再按所得能力决定当晚是否唤醒、何时唤醒，以及唤醒后的行动或信息内容。
- 【镇民 · 信息／能力分类】杂技演员、艺术家和渔夫调整为白天能力者，杂耍艺人调整为夜间能力者；原“一次性信息者／一次性能力者”拆分为一次性信息者（15 名）和一次性能力者（侍臣、教授、工程师、鸩）。随机发牌的一次性能力者档位、持续信息位补位及赏金猎人优先目标同步使用新分类；店小二与解谜大师的 70% 醉酒目标权重仅保留一次性信息者。
- 【随机配板 · 持续信息位 × 不在场身份联动】随机配板的持续信息位数量不再独立决定，而是与首夜发送给恶魔的 3 个不在场身份做一体化规划。剧本持续信息位总数 ≥ 3 个时，不在场身份**必发 1 个**持续信息位，配板内 70% 概率 2 个持续信息位、30% 概率 1 个；剧本持续信息位总数 < 3 个时，不在场 50% 概率发 1 个，配板 50% 概率 1 个 / 50% 概率 2 个，并在总和超出剧本容量时自动降级。随机不在场身份面板的分层规则同步改为先锁死 BOTC_Deal 预选的那个持续信息位，再从非持续信息位里按优先级抽满剩余 2 个。
- 【随机配板 · 死亡能力者与无主动能力者上限】随机配板中死亡能力者（守鸦人 / 贤者 / 报丧女妖）与无主动能力者（贞洁者 / 士兵 / 镇长 / 吟游诗人 / 茶艺师 / 和平主义者 / 弄臣 / 农夫 / 无神论者 / 罂粟种植者 / 唱诗男孩 / 魔术师 / 半仙）合起来在同一剧本里**至多同时出现 2 个**。该限制在配板层面（g_scrRole，所有角色调整逻辑结束后、发座前）执行，多余的 4/6 角色替换为其他可用镇民；发座阶段保留兜底校验但不会因此跳过座位。
- 【随机配板 · 与总场数 / 失忆者场次门槛兼容】持续信息位补位阶段新增失忆者保护：不再用失忆者的座位替换成持续信息位，确保后续「失忆者只发给 20 场以上玩家」的门槛检查总能找到失忆者；玩家总场数发座规则（恶魔优先 ≥20 场、爪牙优先 ≥10 场、萌新 <5 场优先拿安全角色）与失忆者 20 场门槛在新规则下全部保持生效，无冲突。
- 【随机配板 · 无神论者概率】当前剧本包含无神论者时，其进入随机配板的基础概率由 25% 调整为 5%；军团局的取消规则与酒鬼、提线木偶的认知偏差判定保持不变。
- 【随机配板 · 认知偏差角色概率】酒鬼与提线木偶「以为自己是」的假身份改为按分类加权抽取：持续信息位 20%、一次性信息者 / 一次性能力者 40%、主动能力者 30%、死亡能力者 10%，前四类都没有候选时才退回无主动能力 / 其他镇民。持续信息位假身份不占用真实配板的持续信息位保底名额；酒鬼抽到死亡能力者时占用「死亡能力者 + 无主动能力者 ≤ 2」的上限，提线木偶的假身份不占用。
- 【随机配板 · 疯子概率】疯子登场改为每局独立掷一次 10% 判定，通过后直接把疯子钉进一个外来者格，不再按每次抽牌打折；疯子认知恶魔仍保持 90% 为真恶魔、10% 为另一只恶魔，且永远不会认知为小怪宝。
- 【随机配板 · 悟道者认知外来者】悟道者「以为自己是」的外来者改为在本剧本外来者池里等概率抽取，不再反复调用分层抽牌导致各外来者概率不一致。
- 【随机配板 · 认知偏差与不在场身份去重】认知偏差假身份不会与随后被设置调整强制换进场的角色重复（气球驾驶员 +1、村夫骰子、无神论者、唱诗男孩换国王、巡山人换落难少女）；卡扎力、召唤师、气球驾驶员×提线木偶换进场时也会避开认知偏差假身份；不在场身份面板即使剧本清单里出现重复条目，发出的 3 个身份也不会重复。
- 【小怪宝 · 是恶魔 token 全场互斥】「是恶魔（小怪宝）」标记全场仅限一人携带：说书人给新座位打上该标记时，
  自动撤掉上一个携带者的标记并私聊提醒说书人，新携带者会收到「今晚由你来照看小怪宝」的私聊提醒。
- 【小怪宝 · 邪恶茶会选携带者】夜晚唤醒爪牙开邪恶茶会时（首夜与后续夜一致），自动向说书人弹出携带者点选面板：
  点选在场玩家并确认后，「是恶魔（小怪宝）」自动挪给新携带者并私聊告知他本人；点【取消】则不更换携带者。
  携带者未确认或取消前，【唤醒下一个】会被拦截并提示先完成选择。
- 【邪恶茶会 · 唤醒下一个自动解散房间】小怪宝与帽匠的邪恶茶会频道在点【唤醒下一个】继续夜序时自动解散，
  不再整晚保留；成员照常公聊与参与后续唤醒。

- 【随机配板 · 疯子概率】原本会抽中疯子的发牌改为仅 10% 保留，其余情况改抽其他可用外来者；
  军团局不再叠加旧的 25% 过滤，手动发放身份不受影响。
- 【随机配板 · 疯子认知恶魔】疯子认知恶魔与真实恶魔不同的概率由 25% 降为 10%；
  普通恶魔替换与军团优先分支共用同一次判定，避免概率叠加，无神论者局的特殊随机认知规则不变。
- 【镇民 · 引路人 · 自动检测】确认目标后自动检查所选玩家身上的标记：若带有邪恶角色能力造成的影响
  （如赶尸人活尸、普卡／投毒者中毒、各恶魔死亡标记、魅惑、诅咒、疯狂、角色变化、被选择等），
  说书人面板会直接显示「自动检测：是 / 否」供核对；失去能力、已使用等自身记账标记不计入，
  通用 token 无法归因也不计入；爪牙 / 恶魔角色但当前为善良阵营时同样不计入。
  角色已经不在场时，这类 token 通常随角色离场消失，也不参与检测。说书人仍可手动改答。
- 【食人族 · 善良处决自动获得能力】白天死于处决的玩家是善良阵营、且食人族自身清醒健康时，
  夜间自动获得该死者的能力，不再弹出角色选择面板；说书人仍会收到自动获得的能力提醒。
  食人族中毒 / 醉酒 / 酒鬼 / 提线木偶时，保留原手动选择面板，且获得的能力不会正确生效，
  发给食人族的信息可由说书人自由编造。
- 【牙噶巴卜 · 猎手 / 精神病患者声称自动判定】场上存在牙噶巴卜时，猎手声称与精神病患者声称
  一律改为自动判定，不再弹出说书人手动选择窗口；真能力者自动执行击杀（或无事发生），
  假声称者自动判定为无事发生，全部走 1..15 秒随机延迟的自动结算流程。无神论者在场时，
  所有声称仍保留说书人手动弹窗。
- 【异教领袖 · 已退出玩家不计入教派投票】中途退出的玩家不再计入教派投票里需要同意的善良角色名单，
  投票只统计仍在场的善良玩家（正常死亡的善良玩家仍要投）；在场善良玩家全部同意即可判胜。
- 【已退出玩家 · 不可作为目标】夜间能力选目标、白天声称选目标（猎手 / 精神病患者 / 月之子 / 呆瓜 /
  落难少女 / 猜书生 / 猜醉酒 / 炼金术士等）、占卜师验人、典狱长判罚、镇长替死等所有选人环节，
  都不再允许点选已经退出游戏的玩家；点到保留的退出座位时会提示「该玩家已经退出游戏」。

### Bug 修复

- 【全部按钮消失】修复随机不在场身份逻辑误用 Galaxy 不支持的三元表达式，导致整份地图脚本编译失败、所有自定义按钮不显示的问题；持续信息位预选后的抽取规则不变。
- 【传教士 × 小怪宝】修复正在照看小怪宝的爪牙被传教士选中时，因被识别为恶魔而未失去爪牙能力的问题；现在会正常封锁其爪牙能力，同时保留小怪宝的恶魔能力与夜间死亡结算。
- 【随机配板 · 认知偏差与外来者数量】疯子、酒鬼、悟道者和提线木偶的认知身份不再参与真实配板及外来者数量调整，例如疯子以为自己是亡骨魔时不会再令外来者 -1；仅保留提线木偶与巡山人、气球管理员的相克规则例外。
- 【界面文字 · 字号恢复】更换新字体时被缩为 16 号的原有 20 号文字全部恢复为 20 号，包括面板文字与「爽朗的大笑！」富文本；保留新字体与常规字重，原本 16 号及其他字号不变。
- 【取消正式开始 · 保留彩名】说书人在倒计时或游戏进行中取消正式开始时，不再清空玩家名称、自选名和颜色代码；
  原本已使用彩名的玩家继续保持彩色显示，全场魔典的角色标记与 token 标记仍按原逻辑清空。
- 【随机配板 · 悟道者认知角色重复】修复剧本外来者全部发完后，备用候选池仍可能把真实逆臣等在场角色再次发成「悟道者 · 逆臣」的问题；普通局备用候选同样避开已用角色，没有可用认知卡时改发未使用镇民，无神论者局的重复例外不变。
- 【私聊面板 · 标题下蓝色横条】移除成员较多时仍显示的旧横向滚动条，避免在「进行中的私聊」标题下出现蓝色横条；成员翻页继续统一使用标题右侧的左右按钮。
- 【魔典 · 蓝叉 / 黑叉紫色条框】修正玩家退出后的蓝叉与死人票用完后的黑叉纹理头，避免游戏显示紫色占位条框；正常死亡红叉及投票规则不变。
- 【教父 · 首夜外来者询问窗】修正说书人弹窗的右锚点偏移方向，使弹窗在魔典内水平居中，不再向右侧超出魔典边框；弹窗按钮与后续角色选择流程不变。

### 其他

- 【资源清理】移除 3 个已确定不再引用的旧素材：私聊滚动条轨道 / 滑块与旧魔典边框；保留可能预留的角色 token，现有界面与功能不变。

## 2026-11-23

### 界面与操作

- 【入场取名 · 黑名单内容】移除内置的 86 条敏感词内容列表；黑名单子串校验功能与取名检查流程保留，
  当前词库为空，不内置任何词条。
- 【入场取名 · 禁用特殊字符】名字的可见文字只允许中文、英文字母和数字，空格、标点、Emoji 及其它特殊字符均不可用。
  合法彩名仍可保留颜色标签，但会先去标签再统一检查空名、长度、官方保留名、座位号、说书人重名、玩家重名、
  字符和黑名单，不能用颜色代码绕过规则；内部随机取名及官方随机名发放流程不变。
- 【自由取名 · 禁止空格】名字的开头、中间或结尾包含半角 / 全角空格时直接拒绝，并明确提示「名字不能包含空格」；
  输入框同步注明该限制。校验在去除颜色标签后执行，彩色名字不能绕过；留空随机取名流程不变。
- 【工程验证】本次改动通过 77 项 Python 单元测试、Galaxy `check`、SC2Map 构建和地图内容 `inspect` 检查。
- 【声称/猜测 · 取消还原】在声称面板里打开戏法师 / 造谣者 / 杂耍艺人的入口后直接点【取消】，
  【声称/猜测】按钮文字不再停在「声称中 / 猜测中」，立即还原成【声称/猜测】。
- 【聊天 · 清空时机】点【游戏正式开始】不再立刻清空聊天栏：按 10 秒倒计时进入第 1 夜时
  才清空准备阶段的公聊 / 私聊记录，倒计时期间大家还能看到之前的聊天；倒计时中途点
  【取消正式开始】也不再清空，准备阶段记录原样保留。
- 【日志 · 正文字体】日志面板正文列表改用与公聊 / 私聊相同的 `ModLeftSize20` 字体样式，
  玩家对话、系统信息和日志正文的字号与字体表现保持一致。
- 【日志 · 搜索框】移除输入关键词后出现的右侧【X】清空按钮，搜索输入与关键词过滤保持不变。
- 【日志 · 玩家私聊实时刷新】说书人通过【私聊日志】查看指定玩家时，该玩家收到的新发言会自动追加到当前日志列表，
  无需关闭后重新打开；沿用分帧流式追加，不整段重画，也不改变当前滚动位置。
- 【日志 · 玩家私聊座位号】修复说书人查看指定玩家私聊日志时，发言人座位号与魔典不一致的问题；
  实时日志按当前座位映射换算逻辑格子，不再误用未生成或已过期的复盘快照。
- 【夜间唤醒 · 提线木偶提醒】剧本里不含提线木偶（93）时，首夜不再保留提线木偶自己的
  第 19 位步骤，也不再向说书人发「到达其首夜行动轮次」「本局没有可告知恶魔的提线木偶」
  「本次没有额外发送假提线信息」这些提醒；剧本包含提线木偶、只是本局没发到时仍保留原提示。

### 角色与机制

- 【月之子 / 呆瓜 · 死后声称规则回调】两种声称入口恢复为对剧本含对应角色或失忆者时的所有死亡玩家显示，
  不再限制只能在死亡公开的当天使用；每种声称每人每天一次，假声称同样占用次数，天亮重置。
  已经结算过的真实能力不会重复生效，但不再阻止玩家在后续白天继续公开声称。
- 【猎手 / 魔像 × 间谍能力者】猎手白天声称猎杀间谍能力者、魔像提名间谍能力者时不再弹说书人
  判定窗，直接按规则自动结算：猎手只能猎杀恶魔，间谍登记不成恶魔，所以无事发生；魔像提名
  非恶魔即击杀，所以该间谍能力者一定死亡。陌客能力者仍按原逻辑弹窗由说书人裁定，无神论者局
  和牙噶巴卜的假声称也维持原来的弹窗规则。
- 【贞洁者 × 陌客能力者】陌客能力者提名贞洁者能力者时不再弹说书人判定窗：陌客只会登记成
  外来者 / 爪牙 / 恶魔，永远不算镇民、不会触发处决，直接按无事发生自动结算；间谍能力者
  提名贞洁者仍弹窗由说书人裁定。
- 【哲学家 · 中毒/醉酒获得能力】哲学家在中毒/醉酒时使用获得能力，仍然不会真的获得该能力、
  一次性机会照常浪费；现在在中毒/醉酒解除之前，他依旧会按所选角色的夜序被唤醒（该角色这一夜
  有行动才醒），面板照常打开、选择照常记录，但这次行动按不生效处理。这段中毒 / 醉酒一旦解除，
  这次唤醒就永久结束：之后再次中毒 / 醉酒也不会再按该角色唤醒，因为他并没有获得这份能力。
  身份离场或换身份后这份记录一并作废。
- 【借来的能力 · 多名持有者】哲学家 / 炼金术士的借用记录由单一全局值改为按座位分别保存：
  无神论者、失忆者或说书人【赋予能力】等造成同局出现多名哲学家 / 炼金术士能力持有者时，
  各自借到的角色分别生效；每名哲学家只让自己选中角色的真实持有者醉酒，不再只算最后一位，
  也不会因为别人换身份 / 离场而一起失联。记录在该座位换身份、死亡离场和新一局时单独清空；
  顺带修正「洗衣妇（角色索引 0）」被旧的 0 值哨兵当成「没选」的问题。
- 【食人族 · 多名持有者】食人族的能力获取改为按座位记「今晚已发」：同局有多名食人族能力持有者
  （无神论者、失忆者、说书人赋予等）时，处决后的那一夜每人各获得一次能力，不再只发给第一个、
  其余座位被跳过。「饱餐」持有人当前是邪恶阵营时的自动中毒，也改为给每个存活且持有食人族能力的
  座位都挂「中毒（食人族）」。同时清掉已不再写入的旧全局 `g_cannRole`，能力判定统一走能力层
  与借用记录。
- 【一次性能力 · 失效提示】每局限一次 / 一次性触发的主动能力因中毒、醉酒或提线木偶而
  不生效时，说书人私聊提示现在会一并写明玩家原本选择的目标：哲学家选的角色、侍臣选的角色、
  教授选中的死者、女裁缝选的两名玩家（答案可随便给）、杂耍艺人的猜测（猜对个数可随便填）、
  守夜人 / 月之子 / 呆瓜 / 魔像 / 刺客的目标、贞洁者收到的提名者、工程师选的恶魔或爪牙、
  鸩选的镇民角色、
  炼金术士借的角色、麻脸巫婆要改造的玩家与角色、召唤师要召唤的玩家与恶魔、解谜大师猜的座位等。
  例如「魔像 中毒/酒鬼 → 这一刀自动按不生效处理（他原本提名了 [5]某某）」。
  原本已带目标的猎手、落难少女、书生猜测等保持不变。
- 【博学者 · 随机发牌场次限制】取消随机配板时「博学者只发给总场数 ≥ 10 场善良座位」的限制：
  博学者现在与其他善良角色一样按类别概率发座，不会再因为局内没有满 10 场的玩家而被换成
  别的角色；失忆者（73）的 ≥ 20 场限制保持不变。

### Bug 修复

- 【逆臣】修复中毒/醉酒时首夜无法放置「不共戴天」的问题；现在仍按所选目标放置，但仅在本人或目标当天被处决、且逆臣在对应夜序能力可生效（已解除中毒/醉酒）时才转邪恶，否则清除本次待结算并跳过。
- 【教父 · 选择自己时说书人提示】修复教父夜间选择自己为目标后，说书人收不到目标选择系统信息的问题。
  现在确认目标后会先私聊提示「【教父】X 选择了：Y。」，再按原规则结算；选择自己时也不会因自我死亡结算丢失提示，
  击杀条件与中毒 / 醉酒判定不变。
- 【引路人 × 侍女 · 相克计数】修复侍女夜序早于引路人时，正确答案漏算尚未实际唤醒的存活引路人的问题。
  侍女所选目标中存在存活引路人能力者时，该目标必定计为今晚已因自身能力被唤醒；正确答案与作答校验共用同一计算。
- 【半兽人 · 死亡后失足标记复活】修复半兽人当晚死亡后，来源清理已移除「失足」标记，
  身份同步却仍把死亡半兽人当作中途入场、反复随机补放新标记的问题；现在只有场上仍有存活的真实半兽人时
  才允许补放，死亡清理结果不会被后续同步撤销。
- 【自定义剧本页 · 说书人信息】进入自定义剧本编辑页面后，不再显示顶部的当前说书人名称和说书人称号；
  返回选剧本页面后恢复显示，其他页面的说书人信息保持不变。
- 【取名阶段 · 说书人随机彩色提示】说书人仍然需要账号积分 ≥ 1000 才能使用【随机彩色】
  给自己的战网名上色；积分不足、看不到按钮时，等待文字不再提示「可用下方【随机彩色】」，
  只在确实能用时才显示这句引导。
- 【自定义剧本页 · 翻页按钮】修复进入自定义剧本页面后，屏幕上方仍残留「更多剧本」的
  「‹ 上一页 / 下一页 ›」按钮和页码文字的问题：打开自定义编辑器时与分类按钮一并隐藏，
  返回选板页后由选板页重绘按当前分类正常恢复。
- 【猎手声称 · 失去能力标记错位】修复假声称猎手被说书人放行击杀后，会在假声称者（例如帽匠）
  身上错打「失去能力（猎手）」token 的问题：现在只有真正拥有猎手能力（含中毒 / 醉酒的猎手、
  哲学家 / 食人族 / 科学怪人 / 说书人赋予借到的猎手）或魔典上就写着猎手的座位才会打这枚标记。
  纯假声称不再留下错位 token，避免该座位以后真的借到猎手能力时被这枚旧标记卡住；
  这枚错位 token 本身也不会影响牙噶巴卜 / 造谣者等死亡 token 的天亮结算，天亮结算改为按死亡标记兜底。
- 【造谣者 · 死因分类】造谣者点死的玩家改按「夜间 · 其他」记录，不再当成恶魔攻击：
  不会被僧侣的保护挡下，也不会误触发唱诗男孩 / 祖母这类「死于恶魔」的判定；
  「死亡（造谣者）」token 与死亡类型和手动打 token 的口径保持一致。
- 【魔像 · 无神论者局】无神论者在场、按魔典上写的魔像判定时，提名后同样打「无法提名 101」，
  与真有魔像能力的座位一样一局只能发起一次提名，不再重复发起。
- 【借来的能力 · 已用掉记录】哲学家 / 食人族 / 说书人赋予借到的猎手、贞洁者、教授、刺客、
  弄臣、侍臣、女裁缝、艺术家、巡山人、工程师、渔夫、魔像、灵言师、守夜人能力用掉后，
  即使真身角色随后死亡或离场，这枚「失去能力 / 无法提名」记录也只保留在借用者自己那一格，
  不会被真身离场清理一起抹掉而凭空多出一次机会；换身份时仍会正常清掉。
- 【日志 · 搜索框 X 按钮】修复日志关键词搜索框右侧的清空按钮点了没反应：X 原来压在输入框
  矩形里，鼠标点击被 EditBox 吃掉；现在输入框右边缘收窄，X 单独占据右侧空白，能正常清空
  关键词并立即恢复完整日志。同时 X 的显隐改为只在状态真正变化时才切换，避免每拍重设
  可见性把点击打断。

### 其他

- 【开发与自检流程 · 自动智能体与技能】开发、调试和自检现在会按任务自动匹配并使用
  `.github/agents/` 中的智能体及 `.agents/skills/` 中的技能；Galaxy 任务默认使用通用专家与
  语言基础技能，专项任务自动叠加对应专家。自检增加智能体复核差异与构建结果的步骤，
  并明确 `inspect` 必须检查本次构建地图；智能体结论仍不能替代工具检查或游戏内验收。

## 2026-11-22

### Bug 修复

- 【日志 · 搜索框报错】修复本局第一次打开日志时 `BOTC_Click_Func` 触发错误
  （`StringLength` 取不到字符串、值 0）的问题：日志关键词缓存的全局字符串数组
  默认是 null，现在建面板时统一初始化成空串，首次打开日志的背景渲染不再中断。
- 【全员追忆 · 座位标记身份】修复全员追忆剧本里游戏正式开始后，玩家点击圆桌座位标记身份
  没有效果的问题：玩家自己那份魔典上的身份笔记改为按所选角色原样保存，不再被「失忆的镇民 /
  外来者 / 爪牙 / 恶魔」占位卡遮罩压掉；魔典重绘也不再按说书人真值行回写玩家自己那一格，
  刚标记的身份不会被立刻改回占位卡。身份转变仍由原有的同步逻辑单独写入。
- 【全员追忆 · 身份转变显示】正式开始前，无论说书人怎么修改玩家角色，玩家自己那份魔典
  仍一律压成「失忆的镇民 / 外来者 / 爪牙 / 恶魔」；进入第 1 夜（正式开始）后，说书人手动改身份、
  方古首次攻击传刀、理发师 / 舞蛇人 / 麻脸巫婆等一切身份转变都会直接把玩家的角色标记
  换成真实新身份，和其他剧本的魔典标记变换保持一致（例：外来者玩家自己魔典上是「失忆的外来者」，
  被方古传刀后自动变成方古）。
- 【换座位 · 请求校验】说书人【确认发放】身份后、或已经开始【游戏正式开始】的 10 秒倒计时后，
  不再受理新的换座位请求；已经弹出的请求在点【同意】时也会重新校验，确认发放 / 倒计时 /
  发起人中途退出都会直接作废，避免把已经下发的身份搬到别人身上或把目标换到空位。
- 【玩家退出 · 收尾】玩家因主动离开、掉线、强退或被投票踢出时，除播报和蓝叉外，
  还会同步退出全部私聊（房主退出照常顺位继承）、收掉与他有关的私聊请求 / 加入申请 /
  邀请 / 换座位请求，并清掉他那一格还在进行的选人、声称与投票状态；
  选剧本 / 取名 / 准备阶段也会正常检测退出（不再依赖尚未重排的座位表）。
- 【说书人退出 · 交接】正式开始前说书人退出时，候选人改为按物理玩家号 1..13 评选，
  并列时取玩家号较小者；队伍1 玩家当说书人、玩家1 是普通参与者时，玩家1 也能被选中接手。
  说书人退出同样会摘掉他的私聊和未处理请求，避免其他人继续等一个已经不在的房主审批。
- 【牙噶巴卜 · 借来的能力】修复科学怪人给的、或说书人【赋予能力】挂上的牙噶巴卜能力
  只在拿到谜语的那一夜行动、之后每个夜晚都不再结算死亡的问题：魔典上不是牙噶巴卜的座位，
  现在也会在每天夜里走到 133 的夜序位次时，按他白天在公聊说出秘密短语的次数提醒说书人；
  只要他活着、清醒健康且至少说出过 1 次，就照常弹出死亡目标选择窗（打「死亡（牙噶巴卜）」）。
- 【牙噶巴卜 · 红唇女郎继承】恶魔牙噶巴卜死亡、红唇女郎接刀变成新牙噶巴卜时，旧谜语立刻作废、
  不再统计旧关键词；继承的当晚（白天处决则在下一个夜晚）算作新牙噶巴卜的首夜，会重新让他拿一段
  新谜语，从第二天起按新关键词统计。已经死亡的旧牙噶巴卜座位不再参与夜间那一步的提醒。
- 【天亮结算 · 死亡标记兜底】修复夜里打上的死亡 token（如「死亡（牙噶巴卜）」「死亡（造谣者）」）
  偶尔不会在天亮自动公布的偶发问题：天亮排队前除了看「待公布死亡」，还会按说书人真值行
  再扫一遍死亡标记，只要这一格挂着死亡标记、又没公开死亡、不是活尸、不是僵怖假死，
  就补进天亮队列统一补红叉并播报，并在说书人私聊里留一行补结算说明。
  覆盖手动打 token 时被镇长 / 画皮等挂在待裁定、或中途清死又重打导致待公布状态丢失的情况；
  造谣者 / 牙噶巴卜 / 小怪宝这类夜间死亡选择面板如果拖到进入白天之后才点确认，也改为当场公开
  红叉与死亡播报，不再只写一条「等天亮公布」而永远不公布。
- 【钦天监（165）】修「相同」按钮点了没反应：两份点击分发器里只有一份处理了第三个按钮
  （`g_miYes3`），实际生效的那份漏了它 —— 同一行代码顺带修好将军的「均势」。
- 【聊天渲染】把新角色「阴阳师」「钦天监」补进关键词上色表（`BOTC_KeyColor`），
  聊天 / 日志 / 能力表里的角色名不再显示成灰色。
- 【进图后脚本全部停摆 · 已修】19:49 那次写入把脚本弄坏成三处：
  ① 一行中文注释的 `//` 丢了（`ScriptError` 报的 18033 行 `g_morticianLeechNoAttack = 0;（用户 …`），
  编译器把中文当代码；② `BOTC_ArtInit()` 整个函数被删；③ 规则百科 `BOTC_WikiInit()` 里除第一节外
  全部正文被替换成空格填充。已从 02:10 的备份恢复百科与拓展阅读文本、补回 `//`、
  并去掉只声明没定义的 `BOTC_TimerTypeNext`。现在 `check` 通过、编译错误清零。
- 【各怀鬼胎（板子 16）· 数组越界】排查时发现 16 号板子的角色池写 `g_boardRole[4096~4120]`，
  而数组只开到 4096（16 张板子 × 256），一并扩到 4352（17 × 256）。
- 【静态检查器】新增四条规则：`数组[(N * 256) + M]` 板子下标越界、代码区出现任何非 ASCII 字符
  （漏写 `//` 的典型症状）、连续 20 行以上只有空格的「填充段」（文件被截断的痕迹）、
  以及「声明了但没定义却还在调用」的函数。

### 界面与操作

- 【判定弹窗 · 魔典居中】说书人的猎手 / 贞洁者 / 魔像 / 精神病患者、利维坦×陌客、
  教父×陌客、教父首夜外来者、理发师、麻脸巫婆、镇长、政客、和平主义者、修行者、赌徒、
  说书人通用判定以及间谍 / 寡妇看魔典的选择框，全部从屏幕正中改回魔典正中
  （魔典 1053 宽、贴右、纵向 -70；684 宽弹窗右锚点内缩 185）；
  间谍 / 寡妇看完魔典后的【抄录 / 不抄录】选择框、换座位请求框同样改为魔典居中。
- 【字体 · 统一为 blackhand】全界面常规文字改用 blackhand-rewrite 的字体方案：
  聊天、按钮、面板、魔典等原先使用 20 / 16 号粗体的文字统一为 16 号常规字；
  大提示、提名大字、结算句等特大号文字保持原样。
- 【字体 · 名字斜体】新增 Lora 拉丁斜体与思源黑体中文斜体两套内置字体
  （`Fonts/BH-Serif-Italic.ttf`、`Fonts/BH-CJK-Italic.ttf`）以及
  `NewFontStyles.SC2Style`；玩家名里写 `<i>…</i>` 时，纯拉丁名自动用 Lora 斜体，
  含中文的名字自动用中文斜体，公聊、私聊、日志、魔典和提示条同步生效。
- 【聊天窗 · 字号】公聊、私聊窗正文从 16 号放大到 20 号常规字，行高和窗口尺寸保持不变。
- 【聊天窗 · 黑手样式】公聊、私聊窗改用 blackhand-rewrite 的聊天样式：
  边框换成 `border-transportslot-filled` 九宫格边框（原来的银色直边 + 圆角块不再用于聊天窗）；
  每条聊天记录背后增加 50% 透明的纯色底条，系统信息用高亮蓝底、玩家发言按消息交替两条深色底纹。
  聊天窗的尺寸、位置、黑底透明度（`bg` 指令）以及名字颜色规则保持不变。
- 【聊天窗 · 底色调暗】根据实测反馈，聊天行底条整体压暗约一半：玩家发言改为
  `#0A0A14` / `#051014` 交替，系统信息的高亮蓝底改为 `#0C243C`；公聊和私聊同步生效。
- 【座位颜色 · blackhand 配色池】座位颜色改用 blackhand-rewrite 仓库 1..15 号玩家的原生色号：
  选剧本页只看物理座位号固定取色（座位 N = 色号 N），不随机；进入剧本后说书人固定红色，
  其余玩家每局从 2..15 号颜色里随机分配。公聊、私聊、日志、提示条、魔典和伪造魔典里的
  名字颜色同步生效。
- 【日志 · 关键词搜索】日志顶部最右侧新增搜索框：输入关键词后只显示当前日志视图里
  含该关键词的记录，玩家发言、说书人信息与系统消息一并参与过滤；输入框有文字时
  最右边出现 X，点 X 立即清空并恢复完整日志。
- 【日志 · 搜索框加高】日志顶部的搜索框由 30 加高到 40，文字不再上下被截断；
  「搜索：」标签和清空按钮垂直居中，日志列表相应下移 6 像素。
- 【日志 · 居中与拖动】日志面板从屏幕右上角改为屏幕正中心，顶部留出 24 像素高的拖动条
  （带「日志」小标题），按住顶部即可拖动面板，位置在本局内记忆；查看 / 私聊日志 / 搜索
  那一排控件整体下移 24 像素，日志列表高度不变。两个下拉（查看、私聊日志）也跟着面板移动。
- 【日志 · 与魔典共存】日志与魔典不再互斥：打开日志不再收起魔典，打开魔典也不再关闭日志。
  面板层次调整为「剧本角色表之下、魔典之上」，同时开着时日志压在魔典上面，剧本角色表
  仍压在日志上面。
- 【选板页 · 恢复每行 6 张】撤销为塞下第 13 张板子做的「每行 7 张」紧凑排法（封面会挤在一起），
  恢复原来的 6 列 × 2 行、310 间距、320 宽按钮。
- 【选板页 · 更多剧本翻页】更多剧本改成每页 12 格，分类按钮右边新增「‹ 上一页 / 下一页 ›」和
  页码文字（更多剧本 1 / 2），只有说书人能翻；第 2 页第 1 格是 16「各怀鬼胎」。
- 【各怀鬼胎选不了 · 已修】之前把它放在第 13 格，但点击循环只扫 0..11 号格，所以点它没反应；
  翻页后它落在第 2 页第 1 格，点击路径恢复正常。
- 【各怀鬼胎打钩后开始说书没反应 · 已修】`BOTC_BoardStart()` 还写死 `g_boardSel > 15` 就提示
  「说书人还没有选择剧本」；改成 16，同时把 `-board` 测试命令上限、`BOTC_BoardWinner()` 的板子循环一并扩到 16。

### 角色与机制

- 【全员追忆 · 猜角色】猜角色改为只跟「你眼前的身份」比对：酒鬼 / 疯子 / 提线木偶 /
  悟道者猜中他以为的那个角色就算猜对，不需要猜出本体；猜角色网格按他眼前这张身份所属
  阵营列出——失忆的镇民只见镇民、失忆的外来者只见外来者、失忆的爪牙只见爪牙、
  失忆的恶魔只见恶魔；酒鬼 / 疯子 / 提线木偶 / 悟道者的本体不出现在网格里；
  猜对后自己那一格只显示表面身份，不揭穿本体。
- 【全员追忆 · 座位标记】游戏正式开始后，玩家必须先猜出自己的角色（或被系统告知身份转变），
  才能修改自己座位的角色标记；没猜出之前点自己那一格只提示先猜角色。
- 【全员追忆 · 身份转变】说书人手动改身份、方古传刀、麻脸巫婆、理发师交换等带【身份转变】
  系统提醒的转变，视为玩家已经知道自己的新身份：自动解锁他自己那一格的标记修改，
  【猜角色】入口同时隐藏。
- 【死亡标记 · 互斥】同一名玩家身上只能保留一枚死亡标记：手动点新的死亡 token 时
  自动撤掉旧的死亡 token，只把死因改成新的，不会把已经死亡的玩家复活；
  说书人魔典、玩家自己那份魔典和伪造魔典统一按这条处理。
- 【入殓师 × 痢蛭 · 死亡改为天亮公布】原来入夜时 `BOTC_MorticianLeechNightResolve()` 直接
  `BOTC_MarkDeadPlain()`，红叉和死亡当场公开；现在改成 `BOTC_MarkDeathRowTok()` 的夜间待公布路径：
  入夜只记「夜间死亡」token（说书人魔典可见），天亮队列再播「昨晚，X 死亡」。
- 【悟道者（118）· 认知外来者限定本剧本】随机发牌时如果本剧本外来者都发完了，旧代码会退到
  13..16 抽一张，新板子会出「陌客」（陌客并不在板上）。现在先在本剧本外来者池里重抽（允许重复，
  仍排除酒鬼 14 / 疯子 38），剧本里真的一个外来者都没有时才用旧兜底。
- 【各怀鬼胎（板子 16）· 新剧本】新增 16 号板子「各怀鬼胎」（剧本作者 纸船）：
  13 镇民（钦天监、阴阳师、厨师、水手、侍女、舞蛇人、引路人、和尚、半兽人、神谕者、女裁缝、猎手、悟道者）/
  4 外来者（莽夫、疯子、入殓师、逆臣）/ 4 爪牙（赶尸人、教父、男爵、提线木偶）/
  4 恶魔（普卡、诺-达鲺、亡骨魔、痢蛭）。选板页「更多剧本」第 13 格，封面用题字 logo
  `botc_board_ghgt.dds`；板子总数由 14 变 15，选板格每行改为 7 张。
- 【入殓师（166）· 新角色】新增外来者「入殓师」：如果入殓师本人提名了一名恶魔、且这名恶魔死于
  这次处决，他会在处决结算的当场变成那个邪恶的恶魔（未排进夜序、不等待夜间唤醒）；
  恶魔死亡后剩余非旅行者少于 5 人时不触发；中毒 / 醉酒 / 死亡 / 能力失效或死亡被挡下时不触发。
  角色名同步补进关键词上色表。
- 【赶尸人（126）· 活尸重做移植】把上一版的活尸实现整合到新版本：首次真实死亡改为进入活尸
  （广场仍显示存活、能力失效、不播报死亡、不触发守鸦人 / 贤者等死亡夜序），
  第二次死亡才按新的死因公开；相邻目标改为顺时针 / 逆时针分别寻找最近的当前镇民。
- 【赶尸人（126）· 处决播报】活尸被处决但没死时，公屏文案与魔鬼代言人、和平主义者、弄臣、
  水手、茶艺师、痢蛭、维齐尔统一为「被处决了，但不知道为什么，他并没有死亡」，不暴露来源。
- 【赶尸人（126）· 自定义剧本】取消自定义剧本角色池里的隐藏：爪牙分类可以选到赶尸人，
  选中后正常进入当前板子与【赋予能力】。
- 【赶尸人（126）· 中毒 / 醉酒 / 死亡】补上能力失效的适配：赶尸人本人中毒、醉酒、死亡、离场
  或被换掉身份后，他保着的活尸会立刻按真实死亡处理 —— 白天当场按座位号依次播报
  「【死亡】X 死亡」并打红叉，和白天死亡播报同一口径；发生在夜里则先排进天亮死亡队列，
  天亮后按座位号依次播报。能力失效期间新死的相邻镇民不再进入活尸。
- 【钦天监（165）· 新角色】新增镇民「钦天监」：首个夜晚唤醒后弹答题框，说书人三选一
  （顺时针 / 逆时针 / 相同，顺时针 = 座位号递增方向）；提示行给出脚本按当前场上情况算出的判断
  （两个方向最近邪恶玩家的距离，已死亡玩家参与计算、空位跳过），并在他相邻有邪恶玩家时明确提醒
  「必须给错误答案」，中毒 / 醉酒 / 涡流等信息错误来源也会提示可以随便给。选中后私聊告知
  「【信息】你得知顺时针。」/「逆时针。」/「相同。」。
  角色详情页照抄钟楼百科（背景故事 / 角色能力 / 角色简介 / 范例 / 运作方式 / 角色信息）。
  只在首夜行动，夜序 73（店小二 / 村夫之后），不加入任何现有剧本名单。角色索引容量同步扩到 165
  （数组 166），补 `botc_role165.dds` / `botc_night165.dds` 与角色规格。
- 【阴阳师（164）· 新角色】新增镇民「阴阳师」：首个夜晚唤醒后给说书人弹四格技能面板（前两格善良、
  后两格邪恶），点某一格打开角色网格挑角色，四个角色不重复、仅限当前剧本；选好点【确认（发送）】
  私聊告诉阴阳师这四个角色名。**不自动校验在场数量**，由说书人按官网自行决定（中毒 / 醉酒 / 假能力
  时直接发错误信息）。角色详情页完全照抄钟楼百科（背景故事 / 角色能力 / 角色简介 / 范例 / 运作方式 /
  提示标记 / 规则细节 / 角色信息共 38 行），能力文本为「……两个邪恶角色，其中有且只有两个角色在场。」；
  私聊里的角色名按阵营色渲染（善良天蓝 / 爪牙橙 / 恶魔红 / 传奇金），信息文本为
  「【信息】你得知，侍女，送葬者，蛊雕，方古。」，名单式信息不再被套上「」。只在首夜行动，
  夜序空位 69（气球驾驶员之后、郎中之前），不加入任何现有剧本名单。角色索引容量同步扩到 164
  （数组 165），补 `botc_role164.dds` / `botc_night164.dds` 与角色规格。
- 【传教士（103）· 失去能力 = 中毒 / 醉酒】传教士封锁的爪牙不再只是「不能因自身能力被唤醒」：
  `BOTC_SeatImpaired()` 把「失去能力（传教士）」等同中毒 / 醉酒，**被动能力也一并失效**。
  赶尸人的活尸因此不再被保住（白天立即按座位号公开死亡、夜里排到天亮播报），
  其他角色的被动能力同样按失效处理；传教士死亡 / 失去能力后封锁自动解除（token 125 只在他
  存活清醒期间生效）。

### 其他

- 【入殓师（166）· 素材】补 `botc_role166.dds`（128×128）/ `botc_night166.dds`（85×85）
  两张图标，原图存 `assets/source/role_166_mortician.png`。
- 【资源】补回赶尸人的 `botc_role126.dds` / `botc_night126.dds` / `botc_tk126.dds` 三张素材
  （新版本仓库里缺失，构建时会注入）。

## 2026-11-21

### 界面与操作

- 【异教领袖 · 死后声称】死亡玩家不能再声称异教领袖：死后声称面板不再提供该入口，
  只有活着的玩家能从【声称】面板发起；点击拦截处也会对死亡玩家给出提示。
- 【声称 / 猜测 · 按钮精简】声称 / 猜测面板与死后声称面板不再显示【屏蔽】【踢出玩家】，
  两个入口只在身份标记面板保留。
- 【取名阶段 · 系统提示】取名阶段弹出的全部系统提示（发言被拦截、名字为空 / 超长 / 重名、
  纯数字名字、与说书人重名、彩色名积分不足、说书人不能取名等）统一加金色【取名阶段】前缀，
  正文里不再重复「取名阶段」字样；提示仍走公聊、全员可见。
- 【取名阶段 · 提示去重】取名阶段的系统提示按「玩家 + 提示内容」去重：同一名玩家反复点确认、
  连续输错名字或连点彩色名按钮时，同一条提示只播报一次，不再重复刷屏；不同提示互不影响，
  进入新一局取名阶段后重新计数。
- 【-handles / 结算句柄 · 颜色】-handles 列表与结算阶段自动公布的句柄列表统一跳过系统关键词
  自动上色；星际名称改按该玩家所在座位的座位颜色显示，Battle.net 句柄统一白色。
- 【说书人魔典 · 电脑 / 假座位】电脑和补位的假座位没有真实 Battle.net 名称，说书人魔典上
  原来会回退成开局分配的随机名，看起来和真人一样；现在改为按座位编号显示「玩家N」，
  真人座位仍显示真实星际名，伪造魔典同步生效。
- 【选剧本页 · 离开提示】选剧本 / 取名阶段关闭了系统关键词上色，玩家离开时公聊播报的
  「离开了小镇」原本是白字；现在播报时直接预着色为红色，选板页与游戏内显示一致。
- 【取名阶段 · 说书人随机彩色】说书人仍然不能取名、保持战网名，但现在可以使用
  【随机彩色】按钮给战网名逐字上色；再次点击恢复普通战网名，换上其他说书人后旧说书人
  的彩名会自动清掉并回到普通玩家随机名，不会暴露真身。
- 【异教领袖 · 夜间弹窗按钮】夜间改阵营弹窗的左右按钮文字过长会被截断成省略号，
  去掉玩家名，只保留「左邻 [座位]（善良 / 邪恶）」「右邻 [座位]（善良 / 邪恶）」。
- 【猜书生 · 提交反馈】恶魔在【声称 / 猜测】里点【猜书生】并选好座位后，本人会收到
  「已将你猜测的座位号 X 提交给说书人」的私聊反馈；假声称同样收到，不暴露真身。
- 【猜醉酒 · 提交反馈】解谜大师点【猜醉酒】并选好座位后，本人会收到
  「已将你猜测的座位号 X 提交给说书人」的私聊反馈；假声称同样收到，不暴露真身。

### 角色与机制

- 【疯子 × 书生】疯子使用【猜书生】时，无论猜没猜中都会私聊通知说书人；猜中书生时，
  当晚在恶魔的书生夜序（第 152 位）下面紧接插入一次疯子的假行动：照常唤醒、照常选一名玩家，
  但确认后不产生任何死亡，也不告知真恶魔；天亮或新一局会清掉这次待办，当晚身份已不是疯子
  或已经死亡则自动作废。
- 【随机发牌 · 善良角色按场次概率】删除「总场数 < 5 场的座位优先拿萌新友好角色」的规则，
  改为按玩家总场数分档决定善良阵营角色类别：0–4 场 60% 外来者 / 40% 一次性能力者；
  5–9 场 50% 外来者 / 30% 一次性能力者 / 10% 夜间能力者 / 10% 持续信息位；
  10–14 场 40% / 20% / 20% / 20%；15–19 场 30% / 20% / 30% / 20%；
  ≥20 场 20% / 20% / 30% / 30%。竞选对应角色类型仍按 ×2 加权，剧本配比不变。
- 【随机发牌 · 博学者场次门槛】博学者只发放给总场数 ≥ 10 场的善良玩家；
  局内没有合格座位时本局不出现博学者，自动改发另一名镇民并私聊提示说书人。
- 【店小二 · 首夜告知 / 改选熟客 / 假扮】首夜唤醒先弹窗问说书人要不要把当前「熟客 / 醉酒」
  两个座位号告诉他；点【取消】后只让说书人选一名玩家作为新的熟客（不能是「醉酒」标记的
  那一人），系统自动把「熟客」标移过去，再把「醉酒」和「熟客」两个座位号一起告诉他，
  只发两个座号、不说明谁醉酒谁是熟客。中毒 / 醉酒 / 涡流等信息错误时标题会明确提示
  应点【取消】改选，给出错误信息；酒鬼 / 提线木偶假扮的店小二不再放任何标记，唤醒时
  直接弹双输入框，由说书人选择两名玩家告知。
- 【店小二 · 标记缺失】熟客 / 醉酒标记缺失时恢复双输入框：先填两名玩家，确认后再从这两人
  里选一人成为醉酒，系统自动移除旧标记并放好新的「醉酒」「熟客」；店小二本人不能作为
  他得知的两名玩家之一。
- 【店小二 · 中毒 / 醉酒延迟生效】店小二自己中毒或醉酒时，「醉酒」标记照常放，但要等他
  恢复健康清醒后才真正生效，避免他能力失效期间凭空让一名玩家醉酒。
- 【店小二 · 中途被创造自动结算】理发师等把某名玩家中途变成店小二时，立即自动挑好
  熟客 / 醉酒并放标，不再只提醒说书人手动放置；同一次换身份里不会误清新座位刚放好的标记。
- 【店小二 · 标记延迟的私聊提醒】店小二中毒 / 醉酒导致「醉酒」标记暂不生效、以及他恢复
  健康清醒后标记重新开始生效时，都会私聊提醒说书人一次并说明是哪名玩家，不再需要
  说书人自己盯着这枚标记的状态变化。
- 【狂热者 · 自动投有罪】存活 ≥ 5 人时，狂热者投过有罪票后不能再改成弃权（试一次会收到
  私聊提醒，每个白天只提醒一次）；一直没投或投了弃权的，会在 10 秒投票倒计时里的随机时刻
  自动记成有罪票，之后同样不能改弃权。中毒 / 醉酒、悟道者与提线木偶等魔典上显示为狂热者
  的玩家也按同一套逻辑处理。

### Bug 修复

- 【间谍 / 寡妇 · 发送魔典按钮消失】开局洗座后，物理玩家号和魔典格子号不再一一对应，
  但按钮显隐仍拿物理玩家号去查按格子记录的在场表，导致部分间谍 / 寡妇被误判成不在场、
  【发送魔典】整条藏掉。现在先按 `g_who` 反查本人真正坐的格子，再用这一格判在场与能力；
  抄录 / 不抄录同一次选择结束后也会立刻刷新按钮，不必等到下一次切换提名阶段才出现。
- 【灵言师 · 关键词作废】灵言师死亡、中途退出或被理发师等换走身份后，原关键词立即作废：
  不再监听公聊 / 私聊里说出关键词的玩家，也不会在对应的灵言师夜序把之前说出关键词的玩家
  转为邪恶。关键词只跟随首夜拿到它的那一格；灵言师中毒 / 醉酒仍按原规则保留监听与顺延结算。
- 【灵言师 · 换身份后重新发词】理发师等换身份把灵言师换到另一名玩家身上时，新灵言师当晚按
  「他作为灵言师的第一个夜晚」补一次唤醒并收到新关键词；已经用掉能力（失去能力标记）的座位
  换回灵言师时不再发词。
- 【异教领袖 · 夜间位次】食人族、失忆者、变脸师、说书人赋予等借来的异教领袖，以及哲学家 /
  麻脸巫婆把真身改出来的异教领袖，统一按「这份能力的首个夜晚」排队：获得能力或转变身份的那一夜
  走正常异教领袖的首夜位次，后续夜晚走其他夜晚位次，不再直接落到第 114 位。
- 【间谍 / 陌客能力者 · 投票提醒】间谍 / 陌客能力者投出有罪票时的说书人私聊提醒，
  改为只在场上存在维齐尔、军团或狂热者的能力者时才发出；三者都不在场时，善良票怎么算
  都不影响结算，这条提示不再打扰说书人。
- 【解谜大师 · 猜测改由说书人手动作答】白天从【声称 / 猜测】公开猜醉酒，以及夜间技能面板猜人，
  都不再由系统自动发恶魔编号：两条入口都弹说书人输入框，无论猜没猜中都由说书人自己填要告诉他的
  座位号，标题里附带当前「醉酒（解谜大师）」标记在谁身上作参考。说书人日志按填的编号是不是恶魔
  分别记成「猜中 · 恶魔座位号」或「错误信息」，猜中的情况不再被误标成错误信息。
- 【座位 / token · 有人退出后标记全部不结算】12 人进图、在选剧本页走掉一名玩家时，
  「确认发放」会遍历全部 2..13 格，只按 `g_who` 有没有人判：隐藏格 / 退出玩家的空位会被
  当成一名玩家处理。一旦隐藏格指回说书人本人，说书人真值行会被整行清空；退出玩家的那一格
  也会被打开帮助面板。结果就是魔典上身份 / token 看着正常或能点亮，却不再进入任何结算
  （死亡 token 打到天亮也不死亡、开局自动标记与夜间标记都无效）。现在发放只处理真正在座的
  格子（`g_seatOn`），并显式跳过指回说书人的隐藏格；洗座时隐藏格与多余空位统一记 0，
  洗座后、正式开局前、确认发放前都会先重排整圈，保证 `g_seatOn` 与 `g_who` 一致；
  复盘公开魔典也按同一口径跳过空位。

### 其他

- 【日志容量 · 扩容】公聊日志由 3600 条提升到 7200 条、每人私聊日志由 900 条提升到 1800 条、
  投票统计由 900 行提升到 1800 行，日志列表显示上限由 20000 项提升到 40000 项。
  复盘日志直接读取说书人私聊日志，因此赛后能回看的私聊记录同步翻倍。容量改为集中常量维护。
- 【日志 · 环形缓冲】公聊 / 每人私聊 / 投票日志写满后不再一次性搬移整段记录，改为环形缓冲：
  新消息直接覆盖最旧一格、只前移读取基准，单次写入的回卷成本从「每 1200 条搬 6000×3 个槽」
  降为 0 次搬移，消除回卷瞬间的卡顿峰值。容量不变（公聊 7200、私聊 1800、投票 1800），
  日志、私聊窗、复盘和投票页的读取顺序与原来一致。

## 2026-11-20

### 界面与操作

- 【换座位 · 与说书人格换位】任何玩家和说书人格（格子 1）换位成功后，视为说书人换人：
  立刻按【切换板子】那套流程回到选剧本页面，清掉当前已配身份、清空日志与全场魔典、
  解散全部私聊；重新选剧本后会重新洗座、重新取名，不在换人后的页面上继续发牌。
  只有和普通玩家换座位时保持原来的就地重刷。
- 【游戏配置 · 公聊公告换行】说书人在选剧本页修改私聊可见性 / 游戏内名称 / 换座位后，
  系统公聊公告改为按可见宽度自动换行：原来「说书人把游戏内名称设为随机名称：本局跳过取名阶段…」
  这类长句会超出公聊边框被裁掉，现在按标点断行，续行按【游戏配置】前缀宽度缩进对齐。
- 【身份告示 · 三种通用提示】玩家收到的身份 / 阵营变化私聊只保留三种：只变角色
  「【身份转变】你的身份转变：X。」、只变阵营「【阵营转变】你的阵营转变为邪恶 / 善良。」、
  角色与阵营同时改变「【身份转变】你的身份转变：邪恶 / 善良的X。」。莽夫、逆臣、政客等原本带
  角色名前缀的提示统一替换成对应的通用文案，不再通过提示暴露能力来源。
- 【-handles · 权限与显示】聊天指令 -handles 改为只有说书人可用，且只在点【开始说书】
  进入剧本后响应，选剧本页发指令不再有任何输出（原来选剧本页私聊关闭时会把句柄发到公聊）。
  列表改为按魔典座位号逐行输出「座位号 [N] 星际名称：句柄」，座位号与句柄一一对应，
  不再按物理玩家号顺序显示。
- 【-handles · 颜色】句柄列表不再受系统关键词自动上色影响：星际名称里带「邪恶」「善良」
  这类字不会再被染成阵营色；名称与句柄统一按该座位玩家的原生颜色显示。
- 【结算阶段 · 公开句柄】胜负结算自动把真实魔典（身份 + token）公开给全场之后，公聊额外
  逐行公布全场座位号、星际名称与 Battle.net 句柄；中途退出 / 被踢出 / 掉线的玩家也照样列出，
  名称与句柄取退出前留下的快照。
- 【说书人魔典 · 恒显星际名】不论本局开启自由取名 / 随机名称 / 星际名称，说书人自己的魔典
  （含伪造魔典）座位名一律显示真实 Battle.net 名称，方便说书人核对真人。
  间谍 / 寡妇偷看这份魔典时仍按本局取名模式显示昵称，不会因为看过说书人魔典就拿到其他玩家的星际名。
- 【说书人日志 · 恒显星际名】说书人的日志正文、顶部「查看：X」过滤项和自动换行宽度统一按
  真实 Battle.net 名称计算；其他玩家日志继续跟随本局取名模式，复盘日志仍对所有玩家显示星际名。
- 【日志 · 复盘日志】不再单独记录复盘日志，复盘页改为直接读取说书人本局收到的私聊信息；
  结算面板【重新开始】左边对所有人新增【复盘日志】按钮，点击直接打开「日志 → 复盘日志」页，
  顶部【查看】下拉在结算阶段也多了「复盘日志」一项。
- 【日志 · 私聊日志下拉】删除原说书人的【全部私聊】日志入口，改为在日志顶部「查看：X」右侧
  新增说书人专用下拉【私聊日志：X ▼】：点开后按 1..12 号玩家列出在场人员，选中即直接读取
  该玩家已保存的私聊记录，不再另存一份日志，也不需要手动写入；选「不查看私聊日志」
  回到所有公聊记录。非说书人不显示这枚下拉。
- 【日志 · 复盘日志入口】删除日志顶部【私聊日志】右边的【复盘日志】按钮，统一从顶部
  「查看：X ▼」下拉最后一行的「复盘日志」进入；结算阶段的【复盘日志】按钮保持不变。
- 【结算面板 · 按钮居中】【复盘日志】+【重新开始】两个按钮向左平移，改为以屏幕中线左右对称，
  不再整体偏在右侧。
- 【结算面板 · 复盘日志收起弹窗】结算阶段点【复盘日志】时先自动收起结算面板、恭喜横幅、
  说书人评分、公开魔典、剧本角色表 / 夜序、游戏帮助和笔记，避免挡住日志列表；
  关闭日志后结算面板、公开魔典与评分面板自动放回。

### 角色与机制

- 【间谍 / 寡妇 · 唤醒看魔典】取消「被唤醒后延迟 1～5 秒自动摊开说书人魔典」，
  改为唤醒后立刻由说书人弹窗三选一：给真实魔典 / 给伪造魔典 / 点 X 取消不给看。
  不再区分是否中毒 / 醉酒 / 提线木偶，所有状态都走同一个弹窗；取消后什么都不展示，
  之后仍按能力是否生效进入寡妇下毒面板或直接结束查看。说书人自己用【使用技能】发动
  间谍能力时没有可展示的对象，仍直接摊开说书人魔典。
- 【间谍 / 寡妇 · 是否抄录】看完真实魔典或伪造魔典后，两名能力者都能自己选择【抄录】/【不抄录】；
  抄录伪造魔典时保存的是伪造内容。中毒 / 醉酒等能力失效的情况同样会弹抄录选择。
- 【寡妇 · 下毒面板不再被状态拦住】看完真实 / 伪造魔典后，不论选不选抄录、是否中毒 / 醉酒 / 提线木偶，
  都会进入下毒目标面板；能力失效时照常选目标，但目标不会中毒，也不会有善良角色被通知「寡妇在场」。
  说书人点 X 取消查看魔典时仍按取消处理，暂时不进入下毒面板。
- 【小怪宝 · 唤醒爪牙的时机】不再在游戏正式开始 / 每次入夜第一拍立刻把爪牙拉进恶人频道，
  改为排到小怪宝自己的夜序位再唤醒所有爪牙选择照看者：首夜在传教士之后、痢蛭之前；
  第二夜起在痢蛭之后、牙噶巴卜之前。首夜只确认照看者、不结算死亡。
- 【小怪宝 · 第二夜起的死亡结算】爪牙在小怪宝夜序位选完照看者后，下一次点【唤醒下一个】
  才由说书人点选今晚因小怪宝能力死亡的玩家（沿用原「选择一名玩家」面板），不再与拉群同拍弹出。
- 【月之子 / 呆瓜 · 声称时间窗】保持原来「任何死人都能声称、每人每天一次」的规则，
  额外要求只在本人死亡被公开的那个白天才能声称：白天死亡须在入夜前完成，夜间死亡须在
  天亮公布后的当天完成。过了这一天，死后声称面板里不再显示月之子 / 呆瓜入口，
  从强制选择面板补点同样会被拦下；活尸在夜里公开死亡时按天亮后的那个白天计算。
- 【说书人退出 · 交接与平局封盘】游戏正式开始前说书人退出，仍按说书人场次最高者自动继承
  （并列取玩家号较小者，已退出 / 电脑不参与）；正式开始后不再自动交接，改为立刻进入结算：
  本局按平局显示，不算任何阵营胜利、不累加场次与积分、不能给离开的说书人评分，并自动公开
  真实魔典（身份 + token）供全场赛后复盘；平局结算后禁止点击【重新开始】，持续停留在结算阶段。
- 【政客 · 多名落败时只能有一人转变】政客所在阵营落败且能力生效时仍按原流程询问；
  但当场上同时存在多名落败政客（未中毒 / 醉酒，且不是提线木偶、悟道者、酒鬼，含哲学家 /
  食人族 / 说书人赋予等借来的能力）时，不再逐个弹「是 / 否」，改为一个单选面板：
  说书人点其中一名让他转变阵营并获胜（其余政客都不转变），或点【取消】/ X 让全部政客
  都不转变；只有一名落败政客时仍是原来的【是：转变阵营并获胜】/【否：不转变】判定框。
- 【疯子 · 假提线木偶填座校验】说书人给疯子补发「某玩家是提线木偶」时，填的座位号
  不能与刚才发给疯子的爪牙座位重复，也不能是疯子自己；两种情况都会提示并留在弹窗里重新填。
- 【店小二 · 醉酒目标权重】随机配板挑「谁醉酒」时改为按权重抽取：一次性信息者 70%、
  持续信息位 20%、夜间能力者 10%。只有这三类都不在场时才等概率兜底，且仍优先挑未中毒 /
  未醉酒的善良玩家；说书人手动填两名玩家的流程不受影响。
- 【解谜大师 · 醉酒目标权重】首夜开局设置调整挑「谁醉酒」时同样改为按权重抽取：
  一次性信息者 70%、持续信息位 20%、夜间能力者 10%；只有这三类都不在场时才在其余
  善良镇民里等概率兜底，无神论者仍然不会被自动标记。
- 【店小二 / 解谜大师 · 醉酒目标收紧】两枚醉酒标记统一改为只从善良镇民里挑：一定排除
  本人与死者，避开认知偏差角色（酒鬼 / 疯子 / 提线木偶 / 悟道者）和无神论者，并优先挑
  未中毒 / 未醉酒的座位；70% / 20% / 10% 的加权规则不变。店小二不再回退到外来者或邪恶玩家。

### Bug 修复

- 【间谍 / 寡妇 · 抄录后改不了魔典标记】抄录说书人魔典后，本人魔典显示的是抄录快照，
  但在圆桌上改角色标记和 token 标记只写进了自己原本那一行，被快照盖住，看起来像被锁死。
  现在抄录状态下改身份 / 清除身份 / 打撤 token / 清除全部 token 都会同步写进快照行，
  圆桌和 token 面板立即显示修改结果，一键发送魔典也按改后的快照内容发送。
- 【换座位 · 换走说书人后圆桌少一格】玩家1 不在大厅、由 2..13 号位的人顺位当说书人时，
  只要他再和别人换座位，旧说书人会被座位表的排除条件整格剔掉，圆桌少一格、人也消失。
  座位表排除改为按格子判断，与洗座口径一致；说书人换人后同时清掉原来的幽灵格并把
  隐藏座位号归零，重新选剧本洗座不会再漏玩家。
- 【换座位 · 假座位请求空等】人数不足 6 人时补出来的假座位也能点，对它发起换座位请求
  没有人能同意，只能白等 15 秒超时。现在发送前会校验目标必须是真人且在场，否则直接提示。
- 【异教领袖 · 教派投票】面板上的【投票】/【弃权】原来写进一张独立的教派票表，
  而结算与「还没投的善良玩家」名单读的是原生提名票表，导致所有人即使都点了【投票】，
  20 秒到点仍按「有人没投」判负、名单也一直挂着未投玩家。现在写入与读取统一用同一张
  原生票表，点完立即刷新座位上的投票标记，全员同意后正常按提议人阵营判胜。
- 【界面兜底 · 按钮全部消失】新增两条兜底，防止「隐藏界面后恢复被错误中断」导致满屏无按钮：
  取名页改为先把取名框显示出来、再收其余界面，避免 BOTC_IntroBegin 中途出错时连取名框都没有；
  0.5 秒心跳里检查选板 / 取名以外阶段是否有真人的按钮栏仍不可见，发现异常时自动补调
  BOTC_ShowAllUI() 把按钮放回来（最多每 10 秒补一次）。
- 【剧本角色表 / 失忆角色表 · 类别翻页】某一类角色多到需要翻页时，类别内 `<`、`>`
  两枚按钮原来每次重绘都会先隐藏再显示，指针正停在按钮上时紧接着的一次点击会被吞掉，
  表现为「点一次没反应、要多点几下才翻页」。现在只在显示状态真正变化时才切可见性，
  翻页过程中不再反复隐藏 / 显示这两枚按钮，点一下即翻一页。
- 【踢出玩家 · 投票资格与门槛】投票踢人改为除被踢者以外全员都能投，说书人也能投
  （原来只有发起人就是说书人时才能投）；门槛改成「可投票人数的 2/3（向上取整）」，
  分母为场上除被踢者以外的全部玩家并含说书人。例如全场 13 人、踢其中一名 → 12 名投票
  玩家，需要 8 票才踢出。
- 【异教领袖 · 声称入口】板子包含异教领袖时，【声称/猜测】面板里的异教领袖入口现在固定显示，
  不再因为打开面板那一刻处于提名阶段、当天已处决或私聊阶段而隐藏：原来入口按「打开面板的时间点」
  判断，20 秒教派投票期间（阶段临时切到投票）才打开面板的玩家会看不到入口，造成同一时刻
  有的玩家有、有的没有。提名 / 已处决 / 私聊阶段的限制改为点击入口时统一提示；
  死后声称面板的异教领袖入口同样固定显示。
- 【小精灵 · 夜间顺序】所有借到小精灵能力的座位（失忆者选完能力、食人族、变脸师、说书人赋予等）
  一律只在**小精灵自己的夜间顺序**被唤醒并发「得知一个在场的镇民」，不再提前发放：原来选完能力
  会立刻先发一次信息，到小精灵夜序又唤醒一次。
- 【异教领袖 · 夜间改阵营弹窗居中】说书人选择异教领袖变成相邻玩家阵营的弹窗改回魔典正中央
  （按魔典 1053 宽、贴右、纵向 -70 对齐，684 宽弹窗右锚点内缩 185），不再停在屏幕正中。
- 【阵营转变 · 通用信息统一】所有「只改阵营、不改身份」的路径（说书人手动打善良 / 邪恶 token、异教领袖、
  狐媚娘、食人魔×陌客、赏金猎人设置调整等）统一私聊「【阵营转变】你的阵营转变为邪恶 / 善良。」，
  不再混用「【身份转变】你的阵营转变为…」与「【阵营变化】你转变为…阵营」两套措辞；
  异教领袖的告知同样使用这一条（不显示角色名前缀），阵营没变、点 X、未作答时仍不给任何提醒。
- 【异教领袖 × 麻脸巫婆 · 相克改为跟身份走】被麻脸巫婆创造的邪恶异教领袖不能再因自身能力转回善良：
  原来靠「角色变化（麻脸巫婆）」token 74 判定，而它会在麻脸巫婆下一次行动时被统一清掉，导致相克从下一夜起失效；
  现在改为在创造时记一条跟着身份走的标记（换身份 / 新局自动清），并同步修正「被她改过、后来才成为
  异教领袖」的座位被误判成被创造的邪恶异教领袖的问题。
- 【疯子 · 统一改走能力层】4 处仍按真身 38 判断疯子的逻辑全部改为能力层判定：哲学家借到疯子
  （token 49）、食人族吃到疯子的座位现在同样算疯子。影响：不在场身份池会取哲学疯子的那一组；
  疯子的假痢蛭不再被放上「中毒（痢蛭）」「不会死亡」；处决哲学疯子 / 食人族疯子时只做认知提醒，
  不再弹夜间能力选择。
- 【驱魔人 × 普卡】驱魔人封刀普卡时改为按能力层判断，食人族 / 说书人赋予获得普卡能力的座位
  也会正常结算「被挡刀 → 普卡毒」。
- 【异教领袖 · 教派胜利】说书人手动结算「-教派胜」改为按能力层找异教领袖，哲学家 / 食人族 /
  科学怪人借来的异教领袖能力同样能判胜，不再只看真身 106。
- 【逆臣 · 借来的能力】第二夜起「不唤醒、只结算阵营转变」的判定改为魔典身份或能力层任一命中：
  哲学家 / 食人族 / 说书人赋予借来的逆臣能力现在会正常结算阵营转变，不再被拉进一条没有操作的私聊；
  酒鬼 / 悟道者等认知层座位仍只轮到位次、什么都不做。
- 【逆臣 · 借来的首夜】「第二夜起不唤醒」不再按全局第几夜判，改按该座位拿到能力后的首夜判：
  哲学家 / 麻脸巫婆 / 变脸师 / 说书人赋予在第 2 夜或更晚借到逆臣能力时，那一夜算他的首夜，
  会正常唤醒并选择「不共戴天」目标；从下一夜起才只结算阵营转变。真身逆臣行为不变
  （首夜选目标，第 2 夜起不唤醒）。
- 【食人族 · 吃到逆臣】借到逆臣能力的那一夜算他的首夜：当晚会按逆臣的首夜顺序唤醒他，
  选择一名玩家放置「不共戴天」，并给说书人一条明确提示；从下一夜起才只结算阵营转变。
  食人族之后换吃别的能力时，「不共戴天」和待结算状态一起清掉，不再留下无法结算的标记。

## 2026-11-18

### 界面与操作

- 【名字显示 · 统一跟随取名模式】聊天栏、魔典座位（含伪造魔典）、日志正文与日志顶部
  「查看」统一按说书人设置：自由取名 / 随机名称在局内显示昵称、结算后回退真实星际名；
  星际名称始终显示战网名。已退出玩家沿用退出前的昵称或缓存战网名，换座位与队伍 1 玩家
  强制当说书人后也按新座位实时刷新；说书人本人始终显示战网名。
- 【测试模式 · 人数不足 6 人】进入游戏时真玩家总数（说书人 + 5 名玩家）不足 6 人，则公聊
  提示本局为测试模式；该局不记录场次统计与积分，也不弹说书人评分、不累计决赛圈声望。
- 【魔典 · 不足 6 人补满假座位】进入地图总人数不足 6 人时，魔典玩家座位补满 12 个假座位
  （不对应任何真玩家）；6 人及以上按真实在场人数显示，不再自动补位。
- 【说书人 · 队伍1 为空按场数接手】进入地图时大厅「说书人」队伍为空，则由说书人场数最高的
  真玩家当说书人（场次相同取玩家号较小的）；说书人一定是真玩家座位。
- 【智能说书 · 删除残留 / 取消人机座位】删除玩家1 是电脑即自动说书的残留逻辑（自动选板、
  模式切换与诊断开关）；电脑座位不再进入魔典、洗座位、发牌与投票。
- 【日志 · 顶部下拉】日志面板顶部的查看选项统一改名为「所有公聊记录 / 所有私聊记录 /
  系统记录 / 投票统计」，并按「所有公聊记录 → 所有私聊记录 → 系统记录 → 投票统计 →
  说书人 → 1 号到 12 号玩家记录」的顺序排列；下拉默认选中项与选中后的视图一一对应，
  不再出现选「所有私聊记录」却显示系统记录、选「系统记录」却显示投票统计的错位。
- 【私聊面板 · 恢复自己的座位标题】左上角私聊面板【收起】右侧恢复显示自己的座位标题，
  改为显示真实星际名称，座位号与魔典保持同一口径（`编号 [星际名]`，说书人格显示
  「说书人 [星际名]」）；换座位、重新洗座以及大厅队伍1 的玩家被强制指定为说书人后
  都会按新的座位映射实时刷新。
- 【提名阶段 · 固定公聊】进入提名阶段后隐藏说书人的【进入公聊阶段 / 进入私聊阶段】切换按钮，
  提名 / 发言 / 投票期间不再显示；进入提名时若仍处于私聊阶段，自动切回公聊阶段，结束提名后按钮恢复。
- 【正式开始 / 取消正式开始 · 保留阅读面板】10 秒倒计时结束后正式开局、或点击取消正式开始时，
  不再强制关闭玩家已打开的日志、魔典、剧本角色表、游戏帮助和笔记，改由玩家自行收起。
- 【日志 · 复盘停用】日志【复盘】按说书人【全部私聊】的口径彻底停用：入口此前已不再显示，
  现在过程记录、身份快照与换局备份也全部不再写入（BOTC_RpAdd / BOTC_RpCapture /
  BOTC_RpSaveLast 直接返回），对局中不再产生任何复盘数据。
- 【原生界面 · APM 数值】右下角那个随点击变化的 APM / CPM 数值又冒出来了：游戏运行时会
  重新把 LeaderPanel 设为可见并重算锚点，原来的 Visible=false 会被盖掉。现在整块 LeaderPanel
  连同 APM / CPM 两个子帧都补上 Alpha=0，任何情况下都不再显示。
- 【日志 · 过滤视图加载更快】「所有公聊记录 / 系统记录」里按「查看某玩家」筛选时，被过滤掉的行
  只读取判断、不再占用绘制预算，只显示某一名玩家时有效记录会更快铺满列表；每拍仍限制最多
  扫 800 行，整表几乎全被过滤时也不会把一帧占满。
- 【日志 · 历史截断提示】日志写满回卷时会静默丢掉最旧一段（公聊 1200 条、私聊和投票各 300 条），
  现在打开日志时会在列表最上方显示「（较早的 N 条记录已省略）」，按当前视图分别统计公聊、
  私聊或投票被丢弃的条数，不再让人误以为记录凭空消失。
- 【私聊 · 非私聊阶段只能找说书人】公聊阶段、提名阶段和夜晚阶段，玩家向非说书人发起私聊
  一律被拦下，只在发起人这边提示当前阶段不能私聊（夜晚提示只能等说书人来找）；对方
  （包括说书人所在房间里的房主和其他成员）不会收到任何请求框或「想与你私聊」的提醒，
  也不会暴露对方是否正在和说书人私聊。点说书人本人 / 从列表选中含说书人的私聊仍然只提醒说书人。
- 【token 标记 · 排序】手动给玩家打 token 时，置顶顺序调整为：善良 / 邪恶 → 是酒鬼 / 是疯子 /
  是提线木偶 / 是炼金术士 / 是哲学家 / 是悟道者 → 恶魔造成的死亡 / 爪牙造成的死亡 /
  其他角色造成的死亡 → 恶魔的无敌 / 爪牙的无敌 / 其他角色的无敌；其余 token 按名称升序排列。
- 【查看座位 · token 顺序】说书人「查看座位」输出的 token 文本改为与手动打 token 面板共用同一套
  置顶顺序，不再按 0..255 原始槽位排列，死亡类会稳定排在免死 / 无敌之前。

### 角色与机制

- 【僧侣 × 恶魔持续效果】被僧侣保护的玩家当晚免疫恶魔的非击杀类能力：诺-达鲺、普卡、亡骨魔、
  痢蛭、混沌造成的持续中毒不再生效，能力可以正常使用、获得的信息也正确；涡流带来全场镇民的
  信息错误同样被挡住。保护标记天亮清除后这些持续效果自动恢复；投毒者、寡妇、舞蛇人、限、
  食人族、蛊雕等非恶魔来源的中毒不受影响。
- 【炸弹人 · 顺序爆炸】被处决后仍由说书人选择三名保留玩家；其余玩家改为以炸弹人为起点顺时针
  每 3 秒炸死一名，带免死 / 保护 token 的座位跳过，全部结算完再开始 10 秒指向投票；
  已死亡玩家（包括已经用掉死人票的）同样可以参与这次指向投票。
- 【炸弹人 · 只认处决】只有被处决才会触发，魔像、精神病患者等其他方式死亡不触发；
  被处决但因魔鬼代言人、和平主义者、水手、弄臣、痢蛭、画皮等能力没有死亡时，能力仍然触发，
  场上可能留下多于三名存活玩家。
- 【死人票 · 红叉变黑叉】游戏正式开始后，玩家第一次死亡时自动在真值行放一枚所有人
  （含说书人）都不可见的「投票标记」token；用掉唯一的死人票后立即移除该标记，全桌魔典上的
  红叉同步变成黑叉。黑叉玩家复活后再次死亡仍是黑叉，死人票不会随复活重新获得；中途退出
  游戏的玩家继续显示蓝叉，且不占用投票标记。
- 【炸弹人 · 专属死亡标记】被炸弹人炸死的玩家改用新增的「死亡（炸弹人）」token（炸弹人头像），
  不再借用魔像的死亡标记。
- 【教父 · 首夜外来者】去掉唤醒后 1~5 秒的随机延迟，教父在首夜被唤醒时立刻给说书人弹出
  外来者确认框；中毒 / 醉酒也照常弹窗，另在私聊提醒应发放错误信息。弹窗位置改为魔典正中。

### Bug 修复

- 【token 排序 · 死亡 / 无敌分组不生效】修正 token 面板置顶排序里死亡、无敌分组永远不进组的
  问题：Galaxy 的 `StringFind` 命中字符串开头返回 1（1-based），原判断写成 `== 0` 导致所有
  前缀匹配失败，死亡和无敌 token 全部落进「其余」按名称升序。改为 `== 1` 后，恶魔 / 爪牙 /
  其他角色的死亡与无敌分组会正常排在免死、无敌之前，「查看座位」的 token 文本也同步生效。
- 【日志 · 查看下拉越界报错】日志顶部「查看」下拉每次打开都刷一行 `DialogControlSelectItem`
  参数超出界限（值 -1）的触发器报错：控件行号是 1 起算的，打开日志时又按「当前视图行 - 1」
  去选，默认停在「所有公聊记录」就变成传 0，SC2 内部算成 -1 直接中断本拍线程，下一拍继续
  重试、反复报错。现在直接传 1 起算的行号，并且在调用前先把待选行清掉，即使报错也不会
  每 0.5 秒重复一次。
- 【进图后所有按钮消失】修复进入地图时界面一个按钮都不出现：炸弹人顺序爆炸的
  `BOTC_BoomKeepConfirm` 里用了 `string order;`，而 `order` 是 Galaxy 的保留类型名，
  整个自定义脚本编译失败（ScriptError 报 `MapScript.galaxy` 语法错误），所有按钮都不创建。
  该局部变量改名为 `blastOrder`。另把新增的退出玩家星际名快照 `g_leftNameP` 在 `BOTC_Init`
  里与其他字符串数组一起初始化为空串，避免空座位走到 `BOTC_BattleNameText` 时对 null
  调 `StringToText` 报错。
- 【颜色标签 · 宽度少算一个字】修正聊天 / 日志宽度统计里颜色标签的 1-based 下标错位：
  `BOTC_TextUnitEnd` 把 `>` 后面一个字吞进标签单元、`BOTC_PlainWidth` 又多跳一个字，
  带颜色名字的可见宽度会少算、中文还会从半个字开始扫描，导致日志续行和聊天换行提前或错位。
  现在按 `StringFind` 的 1-based 口径正确停在 `>` 上。
- 【身份面板 · 阵营转变不提示】说书人只点身份面板上的【善良 / 邪恶】按钮改阵营时，不再静默生效：
  阵营（按当事人认知层面）真的变了就私聊当事人「【身份转变】你的阵营转变为善良 / 邪恶。」，
  同时记一条复盘；改角色造成的阵营变化仍按原逻辑带「善良的 / 邪恶的」前缀告知。
- 【操作反馈 · 连点宏合并】点按钮 / 选身份 / 技能确认等高频操作反馈，同一玩家连续收到
  完全相同的提示时只显示一次、其余跳过（新增 g_subLast 按玩家记录上次消息，BOTC_NoticeSub
  去重）。连点或按键宏在一小段时间内连发几百条相同提示的场景，不再每条都写私聊框 + 重画
  14 行 + 弹字幕，避免同帧累积大量 UI 文本写入诱发时停。
- 【时停 · 字符串空值初始化】修复运行时错误导致的「时停」：全局 string 变量 / 数组在 Galaxy 里
  默认是 0（null）而不是空串，对 null 调 StringFind / StringCompare / StringLength 会直接抛错、
  中断当前触发器——开局初始化（token 名称表）、倒计时（名字快照）、聊天（灵言师 / 牙噶巴卜语音词）
  都踩中过。现在 token 表先整体清成空串再逐条赋值，倒计时用的名字快照和聊天用的语音词在开局
  统一初始化为空串；日志视图下拉的初始选中延后到下一拍、等列表就绪后再选，避免越界报错中断整次点击。
- 【方古 × 呆瓜 / 月之子】方古首次攻击呆瓜或月之子、触发了传刀使对方变成方古后，该玩家不再触发
  原本呆瓜 / 月之子的死亡能力，也不再自动弹出「选择技能目标」的声称选择面板
  （BOTC_MoonChildCheck / BOTC_KlutzCheck 顶部加入 g_fangSkipSeat 跳过，与心上人 / 理发师一致）。
- 【日志 · 流式读取】日志改为按来源「读游标」流式读取：打开 / 换页签只登记刷新，每 1/16 秒
  从公聊、私聊、投票三个来源按绝对位置读一批（单人 320 条/拍，多人每人 80 条），3600 行公聊
  约 0.7 秒铺满；加载中途来新消息只是在游标后面多出几行，不再重扫整张表、也不整段重画。
  日志写满回卷时只前移存储起点，已看过的内容不会重画，也不会出现短暂错行。
- 【镜像双子 · 醉酒中毒】镜像双子醉酒 / 中毒时能力不生效，处决善良那只不再触发邪恶胜利，
  改为私聊提醒说书人「特殊胜利不触发」；双子能力判定统一改走能力层，炼金术士 / 哲学家 /
  食人族借到双子能力也一并算数。
- 【换说书人 · 人数统计】换说书人后老说书人（物理 1 号）被移到 2..13 格时，邪恶人数统计和
  圣洁之魂的判定改用席位占用（g_seatOn）判断，不再把他漏算或误算。
- 【镇长 × 镜像双子】两只镜像双子都还活着时，善良镇长凑满 3 人不再直接特胜，
  改为私聊提醒说书人「善良胜利不触发」；邪恶镇长不受影响。
- 【公聊 / 私聊切换提示】切换频道和被锁定在私聊时的提示改走 NoticeSub：屏幕照常提示，
  但不写日志页、不触发私聊框重画，避免连点切换把日志和聊天窗拖慢。
- 【疯子 · 小怪宝局认知卡】随机配板抽到小怪宝（112）时，恶魔那一格会被改发爪牙，魔典里找不到
  任何恶魔，疯子的认知卡停在「疯子」自己身上、旁边还挂着「是疯子」token。现在改为从本剧本
  恶魔池里随机挑另一只恶魔让他认知（不会认知自己是小怪宝），角色卡和「是疯子」token 恢复正常。
- 【堤丰之首 × 圣洁之魂 · 上限】开局邪恶总数改用席位占用（g_seatOn）统计，不再按物理玩家号排除：
  换座位后老说书人（物理 1 号）坐进 2..13 格且是邪恶时会被漏算，导致堤丰之首局开局 4 名邪恶
  只记成 3 名、圣洁之魂上限跟着算成 4。现在按实际开局人数 +1，堤丰之首局（10~12 人）上限为 5。
- 【随机配板 · 贵族重复】随机配板时不会再同时出现真贵族和「以为自己是贵族」的提线木偶：
  提线木偶的假身份除排除在场角色外，还会排除本局已经发出的角色牌（无神论者局允许重复，保持原样），
  避免发牌瞬间座位表未填全导致漏判。
- 【堤丰之首 × 提线木偶 · 邻座】恶魔为堤丰之首时，提线木偶现在会自动换到恶魔邻座：
  堤丰之首局恶魔两侧本就是爪牙，提线木偶允许与那一侧的爪牙互换座位后再对齐，
  不会因为「没有善良邻居可换」而一直留在远处。
- 【日志 · 查看下拉错位一格】再次点开【查看 ▼】时，下拉里高亮的选项总是比当前查看的视图
  上一格（看「所有私聊记录」却高亮「所有公聊记录」），点那行也没反应。原因是打开下拉时
  记录的目标行多减了 1，`DialogControlSelectItem` 和 `GetSelectedItem` 一样从 1 起算，
  结果控件被选到上一行，而它恰好等于控件的基线选中项、点它不产生选中变化。现在按实际行号
  （1 起算）选中，下拉高亮与当前视图一致，改选其它视图也立即生效。
- 【取名 · 彩色代码外溢】取名时只写 `<c val="RRGGBB">名字`、漏写 `</c>`，颜色会顺着聊天
  前缀一直染到正文和后续日志行（该玩家打字整段变粉）。现在名字入库前统一收口：多余的
  `</c>` 丢弃、未闭合的颜色标签在名字末尾自动补足，名字本身仍按填写的颜色显示，聊天正文
  不再继承名字颜色。

### 其他

- 【检查工具 · 触发回调校验】`botc check` 新增 TriggerCreate 回调签名校验：注册的 `BOTC_*` 回调
  必须真实存在，且签名必须是 `bool (bool testConds, bool runActions)`；以前误写成 `void ()`
  时定时器根本不会运行（日志补画不动、公聊/私聊切换冷却卡死），现在会在检查阶段直接报错。
- 【测试 · 日志流式读取】新增 Node 运行时测试 `tools/tests/log_runtime.test.cjs`，直接执行正式
  Galaxy 日志函数体，覆盖：打开只登记刷新、单人 320 条/拍、13 人分摊、公聊 / 私聊 / 投票回卷、
  屏蔽与时段标记、页签切换、切换冷却、复盘不递归、单次绘制失败不卡调度、新局清理。
- 【文档】补充《日志卡死修复核查_2026-11-17》，记录日志卡死问题的定位与修复依据。

## 2026-11-17

### 界面与操作

- 【日志 · 查看入口全收进顶部下拉】日志面板底部只保留【关闭日志】，【公聊记录】【私聊记录】
  【投票统计】三枚按钮删除，全部改到顶部【查看 ▼】下拉里切换。下拉固定顺序为
  所有玩家、系统消息、投票统计、私聊信息、说书人、在场玩家；打开时高亮当前正在看的视图。
- 【日志 · 私聊信息固定全部】下拉里的【私聊信息】固定显示自己在所有私聊房间里的完整记录，
  不再随【查看某玩家】只保留与某个人的对话。
- 【日志 · 彻底停用全部私聊】说书人的【全部私聊】入口永久隐藏，并且不再记录任何私聊消息、
  房间事件与成员快照（存档入口直接返回），对局中不再产生相关写入开销。
  日志【复盘】入口仍保持暂时停用，恢复时只需把对应停用开关改回关闭。
- 【切换剧本】正式开始之前位于屏幕顶部最右侧的说书人按钮，文字由【切换板子】改为【切换剧本】，
  点击后的行为不变（收回已下发身份、收起重置弹窗、重新打开选剧本页面）。
- 【游戏配置】选剧本页右上角新增【游戏配置】按钮，位于【竞选角色】左侧；所有玩家都能看到并打开，
  只在选剧本页显示，进入取名阶段和剧本后都自动收起。面板统一读取说书人的配置，其他玩家只能查看，
  只有说书人可以修改；说书人每次修改后都会在公聊实时公布修改内容。
- 【游戏配置 · 换座位】新增【换座位】开关，默认关闭；开启后才会显示并受理【换座位】按钮与换座请求，
  设置按说书人账号保存。
- 【私聊可见性】不再单独放在选板页右上角，入口移入【游戏配置】面板；开启 / 关闭效果与
  跨局保存逻辑保持不变，修改后公聊公布。
- 【游戏内名称】新增三选一循环按钮：自由取名 / 随机名称 / 星际名称。
  - 自由取名：正常进入取名阶段，由玩家自行输入名字。
  - 随机名称：跳过取名阶段，直接以随机名称进入剧本。
  - 星际名称：跳过取名阶段，直接以星际争霸名称进入剧本。
  - 设置按说书人账号保存，下次进图或换说书人后自动恢复；未保存过时默认为自由取名。
- 【私聊 · 满员仍提醒被点玩家】房间人数达到上限后，点房间里某位成员发起私聊时，
  不再给房主弹同意框，但仍会提醒该成员「谁想和你私聊」；同时不再向发起者提示具体人数上限。
- 【私聊 · 发起冷却】对同一名玩家发起私聊，无论成功与否都先记 5 秒冷却；被拒绝仍为 15 秒，
  超时自动拒绝只记 5 秒。房主拒绝等同于帮被点成员拒绝，冷却记在被发起私聊的玩家身上，
  不记在房主头上。
- 【操作提示 · 只进私聊框、不进日志页】点按钮 / 回车时冒出来的系统提示（技能确认、选身份、聊天拦截、
  说书人答题框、私聊 / 邀请 / 屏蔽、超时提醒、配比提示等）照常显示在屏幕左边的私聊框里，
  但不写入日志缓存，不进【日志 → 私聊信息 / 系统消息】页签，不占用日志内容上限；
  只有非点击路径的系统信息（发牌、天亮结算、说书人判定等）才写私聊记录留档，剧本以外仍改走公聊。
- 【复盘 · 过滤夜间系统提示】复盘的「过程记录」不再收录夜晚唤醒 / 收回技能这类操作提示
  （「你被唤醒了」「说书人收回了你的技能」），夜晚段只保留真正的技能选择和信息记录。
- 【取名阶段 · 禁止聊天提示只给本人】取名阶段拦截公聊 / 私聊 / 邪恶小窗发言时的提示，
  改为只向发起人弹屏幕字幕，不再公屏公告给全场，也不再写入公聊历史。
- 【自定义剧本 · 按钮提示只给说书人】自定义剧本页里的清空、分类上限、相克拦截、
  保存成功、开始游戏校验、暴风捕手选保护对象等提示，改为只向说书人弹屏幕字幕，
  不再公屏公告给全场，也不再写入公聊历史。
- 【角色标记 · 阵营点下即生效】点玩家座位打开的身份面板里，【善良 / 邪恶】按钮已有角色时
  点下就立刻给该玩家打上对应阵营标记（善良 14 / 邪恶 15），两者互斥，再点一次取消；
  还没有角色标记时先记下这次选择（按钮显示 √），等选到角色后再打上 token。
  圣洁之魂在场的邪恶名额限制同样作用于这个按钮：名额已满时拒绝转为邪恶并提示，
  且不会顺手清掉玩家原有的阵营标记。
- 【角色标记 · 认知偏差先点后选】玩家还没有角色标记时，点【酒鬼 / 疯子 / 悟道者 /
  提线木偶】不再直接拒绝，而是先记下这次选择并显示为待生效；随后选到符合校验的角色
  （酒鬼=镇民、疯子=恶魔、悟道者=外来者、提线木偶=善良角色）才真正打上 token，
  选到不符合的角色则丢弃并提示，四枚依旧互斥。
- 【角色标记 · 排序】标记面板不再按内部槽位号排列，改为按名称升序；第一组是死亡类
  （死亡 / 死于今日），第二组是所有免死类（无敌 / 不会死亡 / 免死 / 处决不死 / 首次未死），
  其余 token 按名称升序排在后面。原来隐藏的「死亡（处决）」「死亡（夜间·其他）」「无敌」
  仍不手动显示。
- 【说书人魔典 · 真实星际名称】说书人自己看到的魔典（含伪造魔典）座位名改为始终显示
  玩家的真实星际名称，不再显示玩家取名；公聊 / 私聊频道中的名字、日志内容以及
  间谍 / 寡妇偷看的魔典仍显示玩家取名，互不影响。
- 【说书人日志 · 顶部过滤只看星际真名】说书人日志面板顶部的「查看」按钮和下拉列表
  不再显示「玩家取名（真名）」，只显示玩家的真实星际名称；其他玩家的日志保持
  游戏中显示取名、游戏结算后显示真实战网名。
- 【日志 · 系统消息并入顶部过滤】日志底部的【系统消息】页签移除，改为顶部「查看」
  下拉列表里的最后一项；内容与原页签一致（公聊里的系统行 + 自己私聊里的系统行），
  按钮文字显示「查看：系统消息」。从系统消息再选回某位玩家或「所有玩家」时
  回到公聊记录，底部三个分类按钮与【关闭日志】依次左移补位。
- 【日志 · 换局清空历史】点【游戏正式开始】（校验通过、开始 10 秒倒计时那一刻）、
  【取消正式开始】、【切换剧本】以及结算页【重新开始】时，公聊记录 / 我的私聊 /
  投票统计 / 全部私聊的历史内容全部清空，聊天窗与私聊框同步刷新；
  【复盘】记录不受影响，本局与上一局的复盘仍可正常查看。
- 【场次统计 · 名次与换行】统计页恢复按总场次从高到低排序，并在名字前填写名次：
  总场次最高的是 1，依次排到最低的 13；每名玩家拆成「名次 + 名字 / 场次 /
  平均分·声望·积分」三行，长战网名不会再挤掉末尾的积分、导致出现省略号。
- 【开局场次播报 · 只报真人】开局进入第一夜时的【场次】播报不再列出电脑 / 人机座位，
  只播报实际进入对局的真实玩家（含说书人）的场数。
- 【取名 · 只保留随机彩色】取名阶段的【渐变彩色】按钮不再显示，只保留【随机彩色】；
  积分 ≥ 1000 的玩家仍可正常使用随机彩色，其余取名流程不变。
- 【日志 · 单人加载更快】日志分帧加载改为自适应预算：只有一名玩家打开日志时，
  把整批绘制预算都拨给这一名玩家，单人翻长日志明显加快；多人同时打开时仍按人数均分预算，
  不互相挤占、不影响日志完整性。

### 角色与机制

- 【说书人退出 · 暂停自动交接】说书人因掉线、主动退出、被投票踢出等任何原因离开游戏后，
  暂时不再自动把说书人交给其他玩家；说书人身份保持不变，不会再把说书人转给场上玩家。
  对局中无人接替时，说书人座位按中途退出处理：保留座位到结算，魔典右上角「说书人」
  那一格的叉显示为蓝色，与普通退出玩家一致。
- 【灵言师 · 关键词监听】说出关键词的善良玩家不再要求存活，已死亡的善良玩家说出关键词
  同样会被记录并在后续夜晚结算；同时「说书人所在的私聊频道」里说出关键词也纳入监听，
  不再只统计公聊。仍然只记录第一位说出关键词的玩家，结算顺延与中毒 / 醉酒判定不变。
- 【角色详情页 · 补齐伪装成X / 对抗X】从剧本角色表点进详情页时，部分角色此前看不到第九节
  「伪装成X」（善良角色）或「对抗X」（邪恶角色）。现补齐 14 个善良角色（店小二、郎中、变脸师、
  悟道者、逆臣、杂技演员、熊孩子、书生、引路人、使节、半仙、掮客、酒保、和尚）的「伪装成X」，
  以及 8 个邪恶角色（混沌、街头风琴手、召唤师、狐媚娘、饕餮、画皮、蛊雕、典狱长）的「对抗X」；
  现在从剧本角色表点进时按阵营正常显示对应第九节。

### Bug 修复

- 【日志 · 切到「所有玩家」卡顿】点【查看 ▼ → 所有玩家】时会在点击这一帧里先筛完几千条公聊、
  再画 160 个列表项，手感明显卡住。现在切页只清空列表并标记待收集，真正的筛选和第一批绘制
  交给 1/16 秒定时器在下一拍完成，点击立即返回；同时在没有屏蔽关系时跳过逐行屏蔽判断，
  不再对每条公聊调用一次屏蔽函数。
- 【界面 · 所有按钮消失】修复进图后整张地图一个按钮都不显示的问题。原因是日志私聊记录
  去掉【查看某玩家】过滤时，一并删掉了 `BOTC_PmStoreRaw` 的局部变量 `int w` 声明，
  但下面仍保留 `g_pmWith[...] = w;` 的写入，Galaxy 编译报未定义变量，
  整份自定义脚本不运行，地图只留默认界面。现已恢复该声明和坐标换算。
- 【复盘 · 上一局名字串人】看上一局复盘时名字可能张冠李戴，现已修正三处：
  ① 私聊段的说话人前缀按结算时拍下的「物理座位 → 格子 + 真名」快照解析，
  新局洗座后不会再显示成现在坐在那一格的人；
  ② 说书人格（第 1 格）也纳入真名快照，换说书人后上一局复盘里的「说书人」不会变成新说书人；
  ③ 复盘快照为空时不再借用当前占位者的名字，改为显示格子编号，避免上一局的空位显示成新局的人。
- 【聊天切换 · 切换提示恢复】按 Tab 或点【聊天：公聊 / 私聊】切换成功后，本人聊天窗重新出现
  「已切到【私聊】/ 已切回【公聊】」这条系统提示并留在私聊记录里，不再只是一闪而过的屏幕字幕。
  切换仍保留每人 250 毫秒冷却，连点 / 连按只处理一次。
- 【聊天切换 · 连点导致全场卡死】反复点【聊天：公聊/私聊（Tab切换）】按钮（或按住鼠标宏、
  连按 Tab）会让聊天卡住、所有按钮失去响应。原因是每切一次都往私聊历史里写一条提示，
  顺带刷新全局日志版本号并重画 14 行私聊窗，历史满后还要整段搬移旧记录。
  现在：① 切换提示只刷新本人的私聊记录，不再动全场公聊日志与其他人的加载；
  ② 鼠标和 Tab 共用每人 250 毫秒的冷却，超出的重复操作直接忽略。
- 【日志加载 · 不再被别人的私聊打断】私聊记录改为按玩家单独记版本号，别人收到私聊不会再让
  你正在加载的大日志被判成「有更新」而清空重来；日志分帧的每拍预算改为轮转分配，
  不会再被前几位玩家的加载任务一直占满。
- 【僵怖 · 假死后的投票与提名】按角色详情页的官方文本修正：看似死亡的僵怖算作已死者，
  下一次投票会用掉那张死人票（一局一次，改弃权不消耗），并且不能再发起提名；
  报丧女妖的死亡后提名 / 双票能力不受影响，第二次死亡后的真死仍按原死亡规则处理。
  此前假死状态被整段当成活人，导致僵怖可以反复投票、也能发起提名，被玩家当成
  「死人还能投票」的漏洞。
- 【狂热者 · 改为限时随机强制投票】存活 ≥ 5 人时的「必须投票」仍要玩家本人投有罪票：
  进入 10 秒投票倒计时先私下提醒本人，点【弃权】不记录、只提示本人；
  倒计时前 5 秒内（10→5 秒这一段）随机挑一个时间点，狂热者还没投有罪票就由系统强制
  记成有罪票并私聊提醒说书人。不再等到投票结束才补票，也不会替已自己投过的人改票。
- 【随机配板 · 清空旧提示】反复点【随机配板】时，说书人私聊窗里上一次自动换行出来的
  第二行（配比提示的续行）不再残留：续行改为带标记存储，清空旧提示时按标记连同首行一起删掉。
- 【聊天自动换行 · 彩名不再把正文挤成碎片】起了彩色名字（逐字颜色标签）或名字很长的玩家
  发言时，续行会出现「一小截文字 + 一大片空白」：说话人前缀宽度被算到几十个半角，
  首行容量被压到最小值，续行再按这个宽度缩进。现在说话人名字先去掉颜色标签、只按可见文字
  量宽度并封顶，公聊 / 私聊 / 日志的换行前缀宽度也统一封顶，正文每行保持正常长度。
- 【日志按钮 · 点了只收起魔典、不出面板】对局中部分玩家点【日志】后魔典收起、日志面板不出现。
  日志改为先显示面板再填内容，长局渲染再慢也不会整次点击卡在渲染上、面板始终能弹出来，
  内容由分帧继续补齐。
- 【游戏配置 · 入口按钮根本没建出来】补上选剧本页【游戏配置】入口按钮的创建：此前只写了
  显隐与点击逻辑，按钮本身没有创建，导致说书人界面刷新（BOTC_NomUI）和选板页渲染拿到无效
  对话框句柄后整段中断，连带出现按钮/面板状态更新不完整的问题。
- 【聊天切换 · 切一次后再也切不动】修复点过一次【聊天：公聊 / 私聊（Tab切换）】后再点就完全
  没反应的问题。原因是日志分帧那个 1/16 秒定时器函数写成了 `void ()`，不符合 `TriggerCreate`
  要求的 `bool (bool testConds, bool runActions)` 签名，定时器实际不会执行，切换冷却永远停在
  4 拍。改为标准签名后，冷却能正常递减；日志分帧的后续补画也随之恢复。
- 【日志分帧 · 重跑预算修正】日志加载中途有新增记录时触发的「清空重跑」会把每拍绘制预算
  误改成 160 项，破坏公平轮转的预算记账；现去掉该多余赋值，重跑沿用外层分配的预算，
  并给私聊负索引读取补上边界检查，私聊记录批量回卷时不再读到旧数据。
- 【提示只弹字幕看不到】剧本以外（自定义剧本页的清空 / 相克 / 上限 / 暴风捕手 / 保存 / 开始校验、
  取名页的禁止聊天）与游戏内（邪恶小窗开关、天亮收回技能、熊孩子）的提示，此前统一只弹屏幕
  字幕，被全屏编辑器挡住看不到；而保存、清空等操作本身不改变界面，缺少文字提示就完全没有
  反馈。现将剧本以外提示改走公聊（系统信息全员可见）、游戏内提示改走 BOTC_NoticeBox
  （只在频道显示一次、不进日志页），并删除只弹字幕的 BOTC_SubMsg 函数及其前置声明。
- 【私聊 · 批量写入统一重绘】时段切换、私聊解散 / 结束、邀请失效等一次性给多名玩家写私聊
  提示的场景，改为先把提示全部写进记录、结束后统一重绘一次私聊框（新增 g_pmBatch 开关，
  BOTC_PmStoreRaw 在批量期间只入缓冲、不逐条重画）。与公聊的批量公告同理，避免一次切换 /
  解散放大成十几次私聊框重绘、同帧累积大量 UI 文本写入，进而诱发时停。

### 其他

- 【代码清理 · 失效的日志标记（保留未删）】「只进聊天框、不进日志」的 g_pmBoxOnly（12,600 个
  布尔）与 g_pmBoxOnlyNow 标记仍有写入来源（BOTC_Notice 点击路径、BOTC_NoticeBox），故保留；
  历史写入、搬移与日志过滤的配套代码也一并保留，本次未做删除。
- 【代码清理 · 旧实现残留】删除脚本内已无任何调用点的 33 个旧函数：旧版不在场身份发放
  （BOTC_BluffSend 系列、BOTC_BluffRestricted、BOTC_BluffAskStart、BOTC_PickOutOfPlayGood 等）、
  旧厨师 / 共情统计（BOTC_ChefNear、BOTC_ChefCount、BOTC_EmpathCount 系列、BOTC_RegAs 系列）、
  特写入口（BOTC_Spec 系列）、身份图文本（BOTC_Art 系列）、能力分类（BOTC_RoleAbilCat 系列）。
- 【代码清理 · 第二批】再删 60 个零调用函数（约 1,660 行）：智能说书遗留的概率与口供
  （WrongCount、UtRealChance、UtDemonChance、InfoIsLie、SeatClaim、PacifistSave、TinkerRoll、
  MayorBounce、GossipNightResolve）、被统一实现取代的旧面板（CerenOpen、HagOpen、NanaPick、
  SabalosRevive、SabalosRegurgPick、KillSeat、PoisonClear、BartenderAnswer 等）、
  旧入口（TellerPickStart、BalPickSet、GfPickSet、Laugh 的备份副本）、旧查询与对账辅助
  （ChefCountTrue、ChefPairStr、ChefOddStr、EmpSeatEvil、JugglerCorrect、Boffin 系列等），
  以及因此级联失去调用者的 9 个辅助函数。脚本内现在只剩 BOTC_Init 与 BOTC_EditDone_Func
  两个零调用函数（后者为有意保留的备用回车上屏入口）。
- 【工程 · 修复 CI 单元测试】修复 3 处过时锚点导致的单元测试失败：取名 / 洗座流程重构后，
  「洗座 → 随机名 → 清日志」的顺序断言改从 BOTC_EnterScript 读取；普卡两个回归测试的结束
  锚点由已删除的注释改为 BOTC_SabalosResolve 函数定义。`python -m unittest discover -s tools\tests`
  恢复全部通过。

## 2026-11-16

### 角色与机制

- 【月之子 / 呆瓜 · 声称改为每天一次】死后声称次数由「每人全局仅限一次」改为
  「每人每天仅限一次」，天亮自动重置；本局能力结算仍然只结算一次，复活后照旧重置。
- 【月之子 / 呆瓜 · 提名阶段声称延迟公布】与造谣者一致：在提名阶段内完成死后声称时，
  不再立即公屏播报，改为先记入待公布队列，等提名阶段结束后固定 1 秒自动出现在公聊；
  提交时只提示本人「已记录，提名阶段结束后公布」。目标选择与能力结算仍即时生效。
- 【声称队列 · 入夜前一次播完】说书人直接点【进入夜晚】时，提名阶段排队还没播完的
  造谣者 / 杂耍艺人 / 戏法师 / 月之子 / 呆瓜声称会在入夜前的 5 秒倒计时之前一次性全部
  播出，不再带到夜晚的公聊里刷；手滑退出再进提名时仍沿用原来的剩余倒计时，暂停后继续。
- 【声称队列 · 结算与容量】分出胜负时，队列里剩下的条目会在胜负公告之前一次性播完，
  不会漏掉，也不会在胜利面板出来之后继续刷；队列上限由 24 条扩到 64 条，
  万一满员会私聊提醒说书人，不再静默丢弃。
- 【声称队列 · 公布节奏】退出提名阶段后的延迟由随机 1~3 秒改为固定 1 秒，
  之后每条声称的间隔由 2 秒缩短为 0.5 秒，排队较多时也能更快播完。
- 【声称队列 · 等待猜拳结果】精神病患者被处决进入猜拳时，排队中的声称暂停公布；
  等猜拳结果在公聊公布后，再过 1 秒按 0.5 秒间隔继续逐条播出，不会插在猜拳过程里。
- 【落难少女 · 猜测改用「已被猜测」标记记账】猜中判定改为：目标必须是**存活、能力生效、
  且没有带「已被猜测」102** 的落难少女能力者；带着 102 的目标不算猜对，必须猜没带标记的那个；
  同时有两名没带 102 的落难少女时，猜中任意一个都判邪恶胜。猜错（含猜了已带 102 的落难少女）
  会给**所有存活的落难少女能力者**挂上 102，之后爪牙再猜都不能赢。标记随该能力者死亡或离场移除，
  所以她死亡（失去能力）期间猜不到、复活（重新获得能力）后爪牙的这一次机会自动重置；
  死亡期间的猜测不会留下标记。猜测的爪牙自身中毒 / 醉酒不影响是否猜对。
- 【落难少女 · 规则对齐】按百科修正三处：① 巡山人只把**真正的落难少女**变成镇民，
  食人族 / 哲学家 / 炼金术士等借来的能力不再被误变；② 军团按爪牙处理，首夜同样得知
  「落难少女在场」并可公开猜测（红唇女郎等继位成其他恶魔的爪牙仍不能猜）；③ 中途从
  非爪牙变成爪牙的玩家（理发师交换、沙巴洛斯复活等）会补发一次「落难少女在场」，
  已告知过的不重复打扰。另外，落难少女经身份转变不再是落难少女后，间谍 / 寡妇相克带来的
  「中毒」会随之结束（投毒者等其他来源同时占着这一格中毒时保留）。
- 【疯子 · 认知僵怖不再因死亡停止唤醒】按钟楼百科「认知覆盖」口径，疯子以为自己是僵怖时，
  认知覆盖不因死亡终止：即使已经死亡，也仍按僵怖的节拍继续被唤醒（白天有人死亡 → 当晚
  跳过；其余夜晚照常叫醒选人，选择照旧不产生任何死亡），只有离场或换身份才终止认知覆盖。
  此前死亡后会被死亡拦截直接跳过，等于用「醒不醒」暴露了他不是真僵怖。
- 【疯子 · 认知僵怖第二次死亡后停止唤醒】按僵怖的节拍照常演完整套流程：第一次死亡后
  继续按僵怖节拍唤醒；第二次死亡（尸体再被处决，或再次被记死亡）起不再自动唤醒，
  如同真僵怖第二次死亡去世。复活后重新进场，仍按第一次死亡继续唤醒；
  「是疯子」标记和魔典认知不会因死亡清除。

### Bug 修复

- 【日志 / 全部私聊 · 长时间卡顿】打开【日志】的任一页签或说书人【全部私聊】时，
  不再一次性把整份存档塞进列表（几千次宽度计算 + 控件写入会让整帧卡住，表现为聊天和
  按钮一起失效）。现在改为**分帧加载**：先把整份日志收集成待办，再由 1/16 秒定时器
  每拍补画 160 项，约 1~2 秒补齐，期间可以正常操作；日志内容不做任何截断，
  画完后仍是完整历史，照旧上下滚动查看。
- 【复盘 · 分帧加载】复盘也改成分帧加载：先画「开局真实身份」，再逐拍补画**完整**的
  过程记录、白天私聊和结束真实身份，不再只取最近 600 条。几千行复盘打开时不再卡住，
  画完就是本局全部历史；中途关掉页签会立即停止补画。
- 【复盘 · 名字标记按玩家分开】复盘的「强制显示星际名」标记改成每名玩家各一份，
  一个人正在分帧看复盘时，其他人刷新日志不会被误改成星际名。
- 【日志列表 · 项数上限】日志列表原来在数组回卷时只删一项、而一条记录可能拆成多行，
  长时间对局后列表会越积越多、越到后期越卡。现在按每名玩家记录列表项数，
  超过 20000 项才从最旧一项删（正常对局不会触发，日志仍保持完整），重画面板时计数归零。
- 【日志存储 · 批量回卷】公聊记录扩到 3600 条、每人私聊记录扩到 900 条、投票统计 900 条、
  全部私聊 1500 条、复盘过程记录 2400 条；写满后一次丢掉最旧一段再继续，
  不再每条新消息都整段搬移上千行，长局后期写日志的开销基本消失。
- 【时段记录 · 只写在座真人】夜间 / 白天切换的时段分隔记录只发给在座玩家
  （含中途退出保留的座位），空位不再各写一份私聊。
- 【日志渲染 · 少算两遍宽度】能整行放下的记录直接绘制，不再先识别前缀再算前缀宽度；
  配合分帧加载，几千行日志的打开速度更快。
- 【日志分帧 · 每拍预算】多人同时打开日志时，每 1/16 秒合计最多补画 320 项
  （每人最多 80 项），避免十几个人同时加载叠加成一次卡顿。
- 【炸弹人 · 批量公告合并聊天重绘】一次爆炸的十几条公告原来每条都重画 13 人的聊天窗
  （每条约 338 次文本写入）；现在先全部写入记录，最后统一重画一次，
  同帧文本写入从约 4000 次降到约 340 次。
- 【防死循环 · 断行循环兜底】公聊 / 私聊 / 日志 / 角色详情 / 私货商人播报的换行循环
  增加 `end < pos` 兜底：断行函数一旦返回不前进的位置就立即结束本次拆行，
  不会再因为异常参数把整局脚本卡在同一个 while 里。
- 【防死循环 · 科学怪人嵌套来源】新增 `g_boffinEval` 重入闸门：两格互为嵌套科怪来源时
  直接断开递归，不再无限互调导致全场时停；换局自动清零。
- 【防死循环 · 活尸 / 画皮来源】新增 `g_liveCorpseEval` 闸门：活尸的来源互相指向时
  按「来源不可用」断开递归；换局自动清零。
- 【结算 · 封盘幂等】`BOTC_WinFinalize` 增加 `g_winFinalized` 保护：政客待答时
  `BOTC_PhaseUiForceClose` 与 `BOTC_ChatModeSet(2)` 的嵌套回调不会把同一局封盘两遍
  （面板、计时器、结算音效只走一次）；新局 / 重新开始 / 取消正式开始后复位。

## 2026-11-15

### 界面与操作

- 【结算阶段 · 禁用私聊与快进】游戏结算后收起【发起私聊】【请求加入】和【快进到提名】按钮，
  点入口只会提示「游戏已结算」，复盘阶段只能公聊；胜负一出就解散全部私聊频道
  （包括说书人自己开的房间），重新开始后恢复。
- 【换座位 · 播报显示原始座位与名字】换座位成功后的公聊播报、说书人私聊留档和提示条，
  改为显示换位前双方的「座位号 + 名字」，不再按换完之后的格子显示新坐进来的人；
  涉及说书人格的「说书人格换人了」播报同样固定为换位前的两人。
- 【换座位 / 换说书人 · 说书人也带名字】换座位请求框、「已发出请求」「已经收到请求」「拒绝」
  等提示，以及【换说书人】播报，涉及说书人格时不再只写「说书人」，改为显示
  「[说书人] + 名字」。
- 【座位名字颜色 · 说书人固定红 · 玩家每局随机】说书人在剧本内名字固定为红色；12 名玩家的名字颜色
  改成每次进入剧本随机分配，不再按座位固定色号。玩家仍用 SC2 原生色，只去掉红（说书人专用）、
  紫、紫罗兰这三种，用浅绿 / 深灰 / 深粉补齐 12 色。公聊、私聊、日志、提示条里的名字颜色同步生效。
- 【剧本角色表 · 三种视图按钮统一到右下角】【夜间行动顺序】按钮从左上角移到右下角，
  与【上一页 / 下一页 / 关闭】同一行；【失忆角色表】入口从底部按钮栏并入面板右下角，
  只在当前剧本包含失忆者时显示（全员追忆除外）。三种视图右下角布局统一为
  「左切换 / 右夜间行动顺序」：剧本角色表页是【失忆角色表】+【夜间行动顺序】；
  失忆角色表页是【剧本角色表】（点击切回）+【夜间行动顺序】（点击进夜序页）；
  夜间顺序页最右边是【剧本角色表】，左边是本剧本含失忆者时才有的【失忆角色表】。
  夜间顺序页的页码文字移到面板底部整行显示，固定文案「显示第 X - Y 行（共 N 行）」，
  改用普通标签创建，不再出现逐字打字的特效，打开或翻页时一次显示完整。
- 【伪造魔典 · 入口移入说书人工具】原魔典按钮上方的【伪造魔典】按钮移到【说书人工具】面板
  第二行；仍是本剧本包含间谍或寡妇、且未处于选剧本页时才显示，点开后面板照旧只对说书人可见。
- 【提名阶段 · 禁止屏蔽与踢出玩家】进入提名环节后不能再发起新的屏蔽或踢出玩家，
  点【屏蔽】/【踢出玩家】只提示「提名阶段不能屏蔽玩家 / 不能踢出玩家」；
  之前已经建立的屏蔽仍可解除（点【屏蔽】后选已屏蔽的座位，或身份面板上的【解除屏蔽】），
  被挡下的操作不消耗屏蔽冷却。
- 【取名 · 彩色名字按钮】取名输入框下方新增【渐变彩色】和【随机彩色】两个互斥按钮，
  只有积分 ≥ 1000 的玩家能看到；【渐变彩色】按字序呈红→黄→绿→青→蓝→紫渐变，
  【随机彩色】每个字随机取一个明亮颜色。先取名后勾选会立即重上色，先勾选再取名则在
  确认时上色（聊天里能直接看到自己的彩色名字）。两项默认都不勾选、不写入存档，
  每局重新开始自动清空。
- 【伪造魔典 · 随机标记减少 token】随机标记身份时不再给每名玩家都打 token，
  改为约 60% 的座位没有 token、30% 打 1 枚、10% 打 2 枚，伪造魔典不再满屏标记。
- 【夜晚打开的魔典 · 天亮不再自动关闭】夜晚阶段已经摊开的魔典，进入白天后继续保持打开，
  不会再被「天亮自动弹魔典」的阅读页判断收掉；只有昨晚没开魔典、又正在看日志 /
  剧本角色表 / 游戏帮助 / 夜序的人，天亮时才不自动弹魔典。

### 角色与机制

- 【开局配板检测 · 配比角色多方向放行】教父、气球驾驶员、哨兵在场时，外来者配比不再按
  随机配板掷到并显示的方向锁死，按各自全部合法方向放行：
  - 教父：外来者 ±1（如显示 +1 的 3 名外来者时，说书人手动改成 -1 的 1 名也能开始）；
  - 气球驾驶员：外来者 +0 / +1；
  - 传奇角色哨兵：外来者 -1 / 0 / +1。
  多个角色同时在场的调整量按增量区间叠加。检测不再把外来者数量压到 4 以内：
  只要角色池和人数允许，说书人手动配出 5 名甚至更多外来者也能正式开始，
  4 上限只约束随机配板。
- 【赏金猎人 · 配板阶段转邪恶】随机配板或手动配板收尾时就把「邪恶」token 放到说书人
  魔典上（和酒鬼的「是酒鬼」token 一样），不再等到【确认发放】；选择转邪恶的镇民时
  优先从「一次性技能 / 夜间能力」的镇民里随机挑一名，场上没有这类角色时再退回全部
  镇民随机，赏金猎人本人不参与。场上存在赏金猎人、但没有任何镇民带「邪恶」token 时，
  点【游戏正式开始】会被配板检测拦下，提示「赏金猎人必须在场时有一名镇民已标记为「邪恶」」。
- 【随机配板 · 座位权重调整】恶魔、爪牙、失忆者和善良角色改用新的座位权重：
  - 恶魔：0..4 场 = 1、5..9 场 = 5、10..14 场 = 10、15..19 场 = 15、≥20 场 = 20；
  - 爪牙：0..4 场 = 5、5..9 场 = 10、10..14 场 = 15、≥15 场 = 20；
  - 善良座位（镇民 / 外来者）：基础权重统一为 20；
  - 失忆者不再使用恶魔 / 爪牙权重，改按善良座位权重分配，仍只发给总场数 ≥20 的玩家；
  - 参与对应「竞选角色类型」的座位权重由 ×1.5 提高到 ×2；
  - 删除「上一场没当邪恶，本次权重 ×1.2」的软换边机制。
- 【提名说书人 · 仅限无神论者剧本】当前剧本不含无神论者时，玩家发起提名后点「说书人」
  那一格只会提示「当前剧本没有无神论者：不能提名说书人」，不再成立提名；
  剧本含无神论者（含全员追忆）时仍可正常提名说书人。
- 【无神论者局 · 贞洁者 / 魔像判定】无神论者在场时，贞洁者与魔像一律交给说书人弹窗拍板：
  魔典上写着贞洁者 / 魔像的座位，以及真正拥有对应能力（哲学家 / 食人族 / 炼金术士 /
  科学怪人 / 说书人赋予）的座位都会弹窗，不看中毒醉酒，也不再按提名者登记阵营、
  目标是否间谍 / 陌客能力者自动过滤。
- 【方古 · 首次转化的外来者不触发死亡能力】方古首次击杀外来者时，外来者不是死亡而是
  当场变成邪恶的方古，因此他的「死亡时」能力一律不触发（心上人不会让任何人醉酒、
  理发师不会开交换面板），整套流程只剩「老方古死亡 + 新方古上位」。

### Bug 修复

- 【炸弹人 · 日志写入合并】同一批爆炸死亡只写一条时段记录（每人【死亡】播报和说书人
  【死亡类型】保留），避免十几个座位各写一条时、在日志接近上限的情况下同一帧搬移几十万条
  记录并重绘 13 人的聊天与日志，导致整局卡住；复盘里仍能看到这几个座位在同一时段死亡。
- 【炸弹人 / 画皮 × 哲学家 · 全场时停】修复炸弹人爆炸让「哲学家」变成画皮活尸后，
  「活尸是否算活着」与「画皮是否醉酒」互相递归判定，脚本线程卡死、全场聊天和所有按钮
  同时无响应的问题；哲学家醉酒判定加入重入保护，递归时按「无人醉酒」返回，
  外层结论仍按完整流程结算。
- 【日志 · 查看下拉】点【查看 ▼】时改为先显示下拉面板、再选中第 0 行。原来面板还藏着就
  调 `DialogControlSelectItem`，运行期会抛「参数超出界限（值 -1）」，整次点击中断、
  下拉打不开。

## 2026-11-14

### 界面与操作

- 【全员追忆 · 隐藏失忆角色表入口】全员追忆（板子 13）里所有玩家只看到占位身份，
  不再显示【失忆角色表】按钮，避免和占位卡机制混用。
- 【取名 · 禁止与说书人重名】取名阶段玩家不能再使用与说书人战网名完全相同的名字
  （比较前会去掉颜色标签）；随机取名兜底和开局统一分配随机名时也会跳过说书人的战网名，
  避免出现玩家与说书人同名。
- 【取名 · 禁止 1~12 纯数字】取名阶段玩家不能把名字设成 1~12 的纯数字（和座位编号
  重名），确认时会提示「名字不能使用 1~12 的纯数字，请换一个。」
- 【踢出玩家 · 冷却改为按被踢目标累计】不再全场共用一个 60 秒冷却，改为只看被选择踢出的玩家：
  对同一人第一次 60 秒，之后每重复发起一次再 +60 秒（第 2 次 120 秒、第 3 次 180 秒……），
  不看是谁发起的；被投票踢出过 / 正在冷却的人，任何人都能立刻对其余玩家正常发起投票。
  冷却提示会写成「对 X 的冷却中：还需 N 秒」。对局重新开始时全部重置。
- 【异教领袖 · 夜间改阵营弹窗】弹窗从屏幕右侧改到魔典正中央，说书人的【左邻】/【右邻】/
  右上角 X 更醒目，也不会再和猎手、和平主义者、理发师等右侧判定框挤在一起。
- 【夜序本人操作时强制清场】轮到某名玩家的夜间行动、需要他本人弹窗选目标 / 作答时
  （技能面板、选择角色网格、街头风琴手是否发动等），自动收起他的日志、剧本角色表
  （含夜序视图）、游戏帮助和笔记，并把他的魔典摊开，避免阅读类窗口盖住弹窗。
  只处理玩家本人，说书人格和空座不受影响。
- 【说书人弹窗时同样清场】说书人自己需要弹窗选择时（身份标记网格、token 面板、
  说书人工具、夜间信息答题框、贵族 / 工程师 / 农夫 / 多重能力选择、技能面板、
  猎手与精神病患者、赌徒、利维坦×陌客等判定弹窗），无论白天还是夜晚，都先收起他的
  日志、剧本角色表（含夜序视图）、游戏帮助和笔记，再把他的魔典摊开。
- 【月之子 / 呆瓜 死后强制声称】能力者死亡时立刻弹出的强制选择面板（不可取消），
  以及死后【声称】打开的死亡声称网格，同样先收起他的日志、剧本角色表、游戏帮助和笔记，
  并把他的魔典摊开。
- 【选座操作 · 15 秒超时兜底】屏蔽、踢出玩家、换座位、发起私聊、邀请加入这些需要在魔典上
  点座位的操作，进入后如果 15 秒内没有点任何座位，自动按「取消」处理并私聊提示本人，
  不再一直卡在选座状态；中途点座位 / 再点一次按钮取消都不会误触发。
- 【私聊房间人数上限】房间人数上限改为「当前存活人数 ÷ 3 向下取整，最少 2 人」
  （12 人存活上限 4 人，10 人存活上限 3 人）；达到上限后房间自动拒绝新的加入申请，
  房主也无法再邀请玩家加入。说书人为房主的房间不限人数，说书人可以进入已经满员的房间，
  且说书人本人不计入房间人数。
- 【提名阶段 · 声称入口收窄】进入提名阶段后，【声称/猜测】面板只保留猎手、猜落难少女、
  哥布林、维齐尔，以及猜书生 / 猜醉酒 / 全员追忆猜角色这些猜测入口；精神病患者、
  炼金术士、异教领袖的声称入口一并收起（死后声称面板不受影响）。
- 【提名阶段 · 消息类声称改为预输入】造谣者、杂耍艺人、戏法师在提名阶段提交的公开声明
  不再当场发到公聊，改为先记录；提名阶段结束后延迟 1~3 秒开始，按提交顺序逐条公布，
  每条之间间隔 2 秒。当天次数、造谣者夜间结算和杂耍艺人记账仍然按提交时立即生效。
- 【失忆角色表】剧本里包含失忆者时，【剧本角色表】按钮正上方新增【失忆角色表】入口
  （选剧本 / 取名阶段不显示）。点开复用剧本角色表的窗口，再点一次关闭；只有两页：
  第 1 页镇民，第 2 页外来者 + 爪牙（不显示恶魔），左上角没有【夜间行动顺序】切换。
  表内镇民 / 外来者 / 爪牙与失忆者首夜可以选择的能力使用同一套黑名单，改动那边这里自动同步。
- 【失忆角色表 · 面板共用】剧本角色表或夜间行动顺序已经打开时，点【失忆角色表】直接把当前
  面板切成失忆表，不再重新打开、位置不跳；从失忆表点【剧本角色表】也原地切回正常视图。
- 【角色表 · 镇民翻页按钮下移】镇民角色多到需要翻页时，镇民一栏的左右翻页按钮原来压在
  最后一行（祖母等）的能力介绍上，现下移到表格底部注释上方的空白行；剧本角色表与
  失忆角色表同步调整。
- 【将军 · 唤醒弹窗改三选一】唤醒将军时，说书人不再手写输入框，改为直接点【善良优势】/
  【邪恶优势】/【均势】三个按钮，点完即按标准文本私聊发给将军本人。
- 【取名 · 上限改为 7 个字】取名输入最多 7 个字（按去掉颜色标签后的可见字符计算），
  超长确认时提示「名字不能为空，且最多 7 个字。」，取名提示文字同步标注上限。
- 【私聊面板 · 去掉标题名字】左上角私聊面板的【收起】按钮右侧不再显示「[座位号] 自己的名字」，
  该行标题已删除。

### 角色与机制

- 【猜落难 / 呆瓜 / 月之子 · 禁止选自己】这三类公开选择都不能把目标选为发起人本人，
  点到自己时只提示「不能选择自己」，不消耗当天的声称机会。
- 【月之子 / 呆瓜 · 只能选存活玩家】这两类公开选择与死后的强制选择面板都只能选存活玩家，
  已经打上公开红叉（含僵怖假死）或内部已死亡的座位都会被拒绝，并提示重新选择。
- 【精神病患者 · 猜拳当日封锁声称】精神病患者能力者一旦进行自己的猜拳（公开选人并等说书人
  裁定），无论最终输赢，当天都不能再发起任何声称，即使当天还没用过其他声称。
- 【异教领袖 · 声称时机收窄】除提名阶段外，当天已经有玩家被处决、或当前处于私聊阶段时，
  也不能再声称异教领袖（入口在面板里一并隐藏）。
- 【赏金猎人 · 转邪恶提前到配板阶段】转邪恶不再等到首夜由说书人手动点人：确认发放身份时
  自动从场上随机选一名镇民（不含赏金猎人本人）打上「邪恶」标记、清掉「善良」标记并解除配对；
  首夜最早那一步不再弹选择框，只私聊提醒被转的玩家「【阵营转变】你现在是邪恶阵营」
  （与其他阵营转变使用同一条通用通知），并同步提醒说书人。
  夜序第 71 位仍正常唤醒赏金猎人并告知一名邪恶玩家的座位。没有可选镇民时不产生转阵营，
  并在说书人私聊里说明。
- 【教父 · 首夜外来者改为说书人确认】首夜唤醒教父能力者后不再自动发信息：延迟 1~5 秒弹窗
  把场上外来者列给说书人（按真实身份，变脸师临时借来的外观不算），由说书人选择：
  - 【是：照此告知】→ 私聊教父「【信息】你得知月之子,莽夫,疯子」，角色名之间用英文逗号分隔；
    场上没有外来者时告知「没有外来者」。
  - 【取消：自己选】/ 右上角 X → 打开角色网格，从本剧本的外来者里点选 0~4 个（再点一次取消选中，
    最多 4 个），点【确定（发送）】才发出；一个都不选直接点确定 = 告知他「没有外来者」。
  - 网格里再点【取消】→ 什么都不发。
  教父中毒 / 醉酒时，唤醒的同时在私聊提醒说书人「这次应当给他错误的外来者信息」。
- 【送葬者 · 改为全部由说书人发信息】不再自动私聊被处决者的角色：无论清醒还是中毒 / 醉酒 / 酒鬼 /
  提线木偶 / 涡流信息错误，唤醒后都由说书人从身份网格里选一个角色发给他，点【取消】则什么都不告诉他。
  打开网格时会私聊提醒说书人：白天被处决者的真实身份；能力失效时提示「可以给他错误的信息」，
  带「信息错误（涡流）」时提示「必须给他错误的信息」。被处决者是真陌客 / 真间谍不再特殊处理，
  同样由说书人自行选择要报的角色；当天没有因处决而死亡的玩家时，提醒说书人可以什么都不给。
- 【游戏正式开始 · 配板统一检测】点【游戏正式开始】时新增一组开局校验，任一条不满足都只私聊 +
  弹窗提醒说书人，不进入 10 秒倒计时：
  - 外来者配比：按人数基数自动叠加男爵（+2）、教父（±1）、方古（+1）、亡骨魔（-1）、饕餮（+1）、
    赶尸人（-1）、气球驾驶员（+0/+1）、传奇角色哨兵（-1 / 0 / +1），以及巡山人强制加入落难少女带来的
    名额变化；军团、堤丰之首、卡扎力、限和全员追忆局跳过此条。
  - 有巡山人（含提线木偶以为自己是巡山人）却没有落难少女时不能开始。
  - 无神论在场时场上不能存在任何邪恶角色。
  - 非无神论局不允许重复角色（认知偏差显示的身份也计入；疯子的认知恶魔与真恶魔允许相同，
    军团、村夫本身允许多名）。
  - 认知偏差类型校验：酒鬼只能以为自己是镇民，提线木偶只能以为自己是镇民或外来者，
    疯子只能以为自己是恶魔，悟道者只能以为自己是外来者。
  - 「是酒鬼」「是提线木偶」「是疯子」「是悟道者」标记都不允许复数。
  - 提线木偶必须与恶魔相邻（小怪宝局以小怪宝本人为锚点）。
  - 恶魔为堤丰之首时，爪牙数必须为人数基数 +1，全部邪恶角色连续相邻且恶魔坐在邪恶段正中。
  - 卡扎力局必须恰好 1 名恶魔，且不能有爪牙。
  - 唱诗男孩在场时必须同时有国王。
  - 召唤师在场时开局不能有恶魔（初始恶魔位已被替换成镇民）。
  - 小怪宝局不能有其他恶魔，且爪牙数必须为人数基数 +1（小怪宝标记本身不计入其他恶魔）。
  - 村夫最多 3 名；赏金猎人设置阶段最多把 1 名镇民转为邪恶，没有赏金猎人时不能预先转邪恶。
  - 科学怪人在场时必须有恶魔（召唤师、小怪宝局除外）。
  - 圣洁之魂在场时，场上邪恶角色最多比开局配比多 1 名；军团、堤丰之首、卡扎力、召唤师、
    小怪宝和全员追忆局跳过此条。
- 【随机配板 · 卡扎力 / 堤丰之首 / 限外来者数量】随机配板（魔典【随机配板】与手动配板面板的
  随机发放两条路径）抽到卡扎力（135）、堤丰之首（111），或爪牙里有限（147）时，
  外来者数量不再固定按人数配比表，改为在 0..4 之间随机：0 和 4 各 12.5%，1 / 2 / 3 各 25%；
  名额差额在镇民里增减，场上总人数不变，外来者池不足时自动收敛到实际可发数量。
  - 气球驾驶员，以及「提线木偶以为自己是气球驾驶员」的 +0/+1 不参与叠加：外来者数量以随机 0..4 为准，
    不再把气球驾驶员强行钉进场，也不额外增加外来者；配板检测仍保留这两种情况的 ±1 容差。
- 【造谣者 · 声明长度收紧到 20 个汉字】公开声明的输入上限由约 40 个汉字改为 20 个汉字
  （按全角 2 / 半角 1 的显示宽度判定，超长退回并提示「声明太长」），输入框标题和提示同步更新。
- 【月之子 / 呆瓜 · 移除 60 秒兜底】死后选人不再有 60 秒超时，也不会在超时后由说书人点魔典
  座位代为选择；选择面板一直等能力者本人确认，说书人不再有代选入口。
- 【无神论者 / 牙噶巴卜 · 贞洁者/魔像/猎手/精神病判定】无神论者在场时，四个角色一律弹窗，
  不论能力真假都由说书人选择是否触发；只有牙噶巴卜在场时，真正拥有对应能力则自动结算
  （贞洁者按处决自动触发，魔像 / 猎手 / 精神病走自动判定），没有对应能力的猎手 / 精神病
  假声称才弹窗交给说书人判定。

### Bug 修复

- 【-handles · 退出座位】句柄列表对中途退出（已离开）的真人座位不再直接调用
  `PlayerHandle()`：这种座位同样没有 gameUser，会报错并中断整条聊天触发器的处理；
  现在跳过取句柄，回退到战网名 / 「座位N」。
- 【提线木偶 × 气球驾驶员 · 配板钉人】修复随机配板里只要板子包含气球驾驶员（72）就会把他
  强制钉进场的问题：现在只有掷到 +1、且不是卡扎力 / 堤丰之首 / 限局时才会钉进场并 +1；
  后三种情况保持外来者随机 0..4，不额外增加外来者。
- 【月之子 / 呆瓜 · 入夜收起强制选择面板】能力者死亡后弹出的强制选择面板会在进入夜晚时
  强制关闭（这个选择只在白天有效，入夜即视为放弃，说书人可手动处理）；
  关闭时只收这一个选择面板，日志、魔典、剧本角色表、游戏帮助和笔记等阅读页面一律不动。
- 【和平主义者 × 精神病患者】登记为善良的精神病患者被处决、猜拳输掉后，现在也会正常
  弹出和平主义者判定框；此前猜拳分支直接进入处决结算，绕过了「是否让他不死」的弹窗。
  默认邪恶的精神病患者不受影响。
- 【说书人判定弹窗 · 非 1 号位说书人】和平主义者、利维坦×陌客、教父×陌客、理发师的
  确认框改为每次显示时按当前说书人重发按钮显隐；此前按钮按建图时的说书人（玩家 1）绑定，
  当说书人是大厅「队伍1」的其他玩家、或发生说书人交接后，弹窗只有标题、没有按钮。
- 【和平主义者 · 处决弹窗】弹窗改为固定在魔典正中，不再挤在画面右侧；同时去掉按建图时
  说书人逐控件控制按钮显隐的写法，改为整块弹窗只对当前说书人显示、按钮保持默认可见，
  避免说书人不是物理玩家 1 时「是：不死 / 否：照常处决」两个按钮整片不显示。
  弹窗出现前会先收起说书人的日志、剧本角色表、游戏帮助和笔记。
- 【判定弹窗 · 统一居中】猎手 / 贞洁者 / 魔像 / 精神病患者、利维坦×陌客、教父×陌客、
  理发师、麻脸巫婆、镇长、修行者、赌徒、说书人通用判定（侍臣 / 吟游诗人×无神论者）
  全部从画面右侧挪到魔典正中；利维坦与教父两个框上下错开 90 像素，同时出现时不会互相遮盖。
- 【判定弹窗 · 右上角 X】猎手 / 贞洁者 / 魔像 / 精神病患者、贵族、工程师、农夫、多重能力
  选择的右上角 X 不再按建图时的说书人单独隐藏，改为跟随弹窗一起显示；此前说书人不是
  物理玩家 1（大厅「队伍1」的其他人、或发生说书人交接）时 X 会消失。
- 【月之子 / 呆瓜 · 换位后的待结算目标】换座位 / 换说书人时，正在等待天亮结算的月之子
  座位号（以及呆瓜的对应记录）没有跟着格子一起搬运，导致月之子选完人后若发生换位，
  天亮结算会按旧格号读取目标，可能结算到错误的人或直接不生效。现在换位时一并跟随对调。
- 【旅店老板 · 能力失效后立刻收回「不会死亡」】旅店老板选完两名目标后，若本人之后中毒 /
  醉酒 / 变成提线木偶，能力立即失效，两名目标身上的「不会死亡」标记当场收回（说书人私聊
  同步提示）；他让其中一人「醉酒」的标记已经生效，仍保留到黄昏。选自己导致自己醉酒时，
  另一名目标同样不再安全。起步就中毒 / 醉酒 / 提线木偶时依旧不放置任何标记，也不再弹
  二选一醉酒面板。
- 【不在场身份 · 持续信息位至多 1 个】随机发放 3 个不在场身份时，持续信息位（共情者、
  占卜师这类每夜持续产出信息的镇民）最多只出现 1 个，其余名额优先给有夜间 / 白天能力的
  镇民；候选池只剩持续信息位时才兜底填满。恶魔、疯子、告密者、手动发送等所有随机入口
  共用这一规则。
- 【夜间答题框 · 右上角 X 丢失】共情者 / 厨师 / 占卜师等信息的答题框，右上角 X 原先按建图时
  的说书人（玩家 1）单独隐藏，说书人不是物理玩家 1 或发生说书人交接后，答题框只有标题和
  输入框、没有 X。现在 X 保持默认可见，跟随弹窗一起显示（父弹窗仍只对当前说书人打开）。

## 2026-11-13

### 界面与操作

- 【-laugh】冷却改为全场（含说书人）共用 60 秒；个人连续使用再额外累加 30 秒：第 1 次
  60 秒、第 2 次 90 秒、第 3 次 120 秒……个人冷却走完后继续空闲 60 秒，连续计数清零。
  冷却期间再发指令不再静默，改为私聊提示本人「【-laugh】还在冷却中，请等待 N 秒后再试」。
  新一局清空个人冷却与连续计数。
- 【选剧本 · 开始说书】选剧本页右下角按钮文案由【开始】改为【开始说书】，点击后开始 10 秒
  倒计时，按钮同时变为【取消说书】，再点一次即可取消倒计时并留在选剧本页重新选剧本；
  倒计时期间不能更换剧本或切换分类（点了会在公聊提示先点【取消说书】，全员可见）。没有选中剧本时点
  【开始说书】改为公聊公告，所有玩家都能看到「说书人还没有选择剧本」。
- 【剧本以外禁用私聊】选剧本页、取名页、自定义剧本页期间关闭私聊频道：不能切到【私聊】
  （Tab 与 `-私聊` 指令都会被拨回公聊），原本发进私聊的系统提示 / 系统消息统一改发公聊，
  全员可见；`BOTC_PmStore` 及 `Notice` / `NoticeKeep` / `NoticeBox` / `SendPm` 在此阶段
  全部走公聊。取名结束、进入准备阶段后恢复正常公聊 / 私聊规则。
- 【剧本以外只显示星际名称】点【开始说书】之前（选剧本页 / 自定义剧本页）座位名只显示
  星际战网名，不带座位号；说书人格额外带「说书人」前缀。进入剧本后（含取名 / 准备阶段，
  无论是否正式开局）立即显示「座位号 + 起名阶段起的名字或随机名字」。
  每次进入剧本都会重新随机分配座位（仍由取名结束后的洗座完成）。
- 【起名播报】「X 进入了小镇」「旧名字 改名成了 新名字」改为整行原样显示，不再经过
  「玩家N」占位替换，因此不会在名字前面带上座位号，也不会因名字含关键词被染色。
- 【取名阶段】选板后的 20 秒取名阶段改为屏幕中央输入框 + 【确认】按钮：填写名字后点击
  【确认】即完成取名，输入框留空直接确认则从随机名库分配一个未占用的名字；两种方式都会
  公屏播报「X 进入了小镇」。说书人不显示输入框和按钮，只显示「请等待其他玩家设置名称」。
  取名阶段不再接受聊天指令取名（`-名字` 失效），倒计时移到输入框下方显示。
- 【换座位】暂时关闭游戏内的换座位功能：顶部不再出现【换座位】按钮，请求入口也一并不予受理，
  恢复正常时把 `g_swapOff` 改回 `false` 即可。
- 【取名阶段 · 重名与改名】名字按「先到先得」判重（比较去掉颜色标签后的可见文字），后输入
  同名者会收到「这个名字已被其他玩家使用，请更换」；确认后输入框保留，倒计时结束前可继续
  改名。第一次确认公屏播报「X 进入了小镇」，之后改名播报「旧名字 改名成了 新名字」。
- 【取名阶段 · 颜色代码门槛】只有账号积分 ≥ 1000 的玩家才能在名字里使用
  `<c val="RRGGBB">…</c>` 颜色标签；积分不足时颜色标签会在确认时自动过滤，只保留文字。
  彩色名字不再叠加座位色，避免嵌套颜色标签把名字后面的聊天正文染色。
- 【取名阶段 · 禁止聊天】取名阶段公聊、私聊、邪恶小窗全部禁言：公聊在
  `BOTC_ChatDo` / `BOTC_PubSay` 双重拦截，私聊与邪恶小窗发送入口也加了阶段判断，
  发言只提示「取名阶段禁止聊天」；取名提示文字同步标注本阶段禁止聊天。
- 【首夜信息位答题框】祖母 / 洗衣妇 / 图书管理员 / 调查员等填了座位号但还没选身份就点
  【确定（发给他）】时，提示由「先点【选...】挑一个身份。」改为「请选择一个角色。」
- 【教父 · 提示文案】去掉说书人私聊里教父提示的 Markdown 星号：配比方向改为
  「外来者 +1、镇民 -1」「外来者 -1、镇民 +1」，入夜提示改为「今晚可以动手（今天有外来者死亡）」
  「今晚不能动手（今天没有外来者死亡）」，聊天框里不再显示 `**`。
- 【杂耍艺人 · 夜间答题框】说书人夜间填写「他今天猜对了几个」时只接受 0~5 的整数，
  超出范围点【确定】会提示「只能填 0~5」并保留弹窗，不再把 6 以上的数字当成 9 发出去；
  标题与提示行同步标注 0~5 的范围。
- 【侍女 · 夜间答题框】说书人夜间填写「两人中几个被唤醒」时只接受 0、1、2，
  超出范围点【确定】会提示「只能填 0、1 或 2」并保留弹窗，标题同步标注可填范围。
- 【正式开始前的 token 限制】游戏正式开始前，说书人给玩家打 token 只允许
  「是酒鬼 / 是疯子 / 是悟道者 / 是提线木偶」这四枚认知偏差标记；点其他任何 token
  （中毒、醉酒、免死、占卜师干扰项等）都会提示「游戏正式开始前只能标记
  『是酒鬼 / 是疯子 / 是悟道者 / 是提线木偶』」并拒绝。撤掉已有 token 不受限制。
- 【剧本以外关闭关键词上色】选剧本页、取名页、自定义剧本页期间，聊天窗里的系统行
  不再按角色名 / 镇民 / 外来者 / 爪牙 / 恶魔 / 善良 / 邪恶等关键词自动上色，
  整行只显示系统提示的灰色；进入剧本后恢复正常的关键词着色。
- 【token 文字完整显示】魔典座位上、伪造魔典和说书人格里的 token 标签宽度由 68 加宽到 84，
  5 个字的 token 短名（如「未正常生效」「即将被处决」「是炼金术士」）也能完整显示，
  不再被截成省略号；短名本身的字号和位置不变。数学家（50）的「未正常生效」短名保持不变。
- 【结算画面 · 真实星际名】分出胜负后不再补随机名，桌面、魔典、聊天与玩家日志里的所有人
  一律显示各自的星际战网名；结算 / 复盘阶段也不会被重新随机成剧本名字。
  说书人日志保持原样，仍显示「昵称（星际名）」。
- 【复盘日志 · 始终星际名】复盘页里的所有名字固定显示星际战网名，不显示起名阶段的昵称；
  名字按结算时的座位快照取，换局重新洗座后再看上一局复盘也不会串到别人身上。
- 【结算画面 · 固定公聊】结算时如果还处在私聊阶段会自动切回公聊并解散私聊，所有人的
  聊天输入同步拨回公聊；【进入夜晚】【进入提名环节】【切换聊天阶段】三颗按钮收起，
  说书人不能再切回私聊阶段或提名阶段。
- 【日志自动换行】日志列表里放不下的整行（投票统计、复盘、说书人带战网 ID 的名字等）
  不再被裁成省略号，改为按日志列表框宽度自动拆成多行，续行保持原来的说话人缩进。
- 【跨阶段保留阅读弹窗】游戏正式开始以后，切换公聊 / 私聊阶段、进入提名阶段、进入夜晚或
  进入白天时，不再强制关闭日志、魔典、剧本角色表、游戏帮助和笔记：已经打开的窗口原样保留，
  由玩家自己收起。天亮自动弹出的魔典同样会跳过正在看日志 / 剧本角色表 / 游戏帮助 / 夜序的人，
  不会盖住他们已打开的页面。开局前（配板 / 准备阶段）和取消正式开始仍然会全部收起。

### 角色与机制

- 【在场判定 · 只看真身】「这个角色在不在场」改为只看真实身份：酒鬼（14）、疯子（38）、
  提线木偶（93）、悟道者（118）魔典上「以为自己是」的那张卡，以及哲学家、炼金术士、
  科学怪人、食人族、说书人赋予等借能力、变脸师临时改写出来的魔典标记，都不再算该角色在场。
  影响所有按在场判定的逻辑，包括不在场身份的抽取与分发、相克提示、卡扎力等「挑一个不在场
  角色」的结算，以及麻脸巫婆的「已经在场 → 无事发生」。因此场上存在「以为自己是筑梦师的
  酒鬼」时，麻脸巫婆可以把另一名玩家真正变成筑梦师，落难少女是否在场的判定与跨阵营改造的
  二次确认条件同步生效。改造成功时玩家端照旧不会收到任何提示。
- 【随机不在场身份】随机发放的三个不在场身份不再抽取场上酒鬼、疯子、提线木偶、悟道者
  「以为自己是」的那些角色，避免把别人的假身份当成不在场身份发出去；真实在场的角色照旧排除。
- 【疯子 · 告知恶魔】疯子选完目标点击【确认】后立即私聊所有真恶魔，告知疯子今晚选择了谁，
  不再等恶魔自己被唤醒后再延迟 1..3 秒发送；疯子中毒 / 醉酒时仍不发送，只给说书人留一行记录。
- 【堤丰之首 · 发牌】设置不再真实交换玩家座位：随机配板 / 随机发牌时直接把堤丰之首与全部
  爪牙发到圆桌上一段连续相邻的座位，恶魔坐这段邪恶的正中（偶数名邪恶时取中间偏左那个位），
  玩家坐的格子不再被搬动。「设置 +1 爪牙」也改为直接并入配比（多抽一名爪牙、少发一个善良
  角色），说书人私聊只播报最终的邪恶座位范围。
- 【炼金术士 · 死亡】「是炼金术士」标记（123）改为死亡时一并删除，同时把说书人魔典上的
  角色标记还原成炼金术士（96）；此前死亡只还原显示、标记会留在座位上。换身份仍按原逻辑
  清标记并写入新身份。
- 【投毒者能力 · 多来源独立】投毒者、炼金术士借到投毒者、以及其他拥有投毒者能力的角色
  改为按来源座位各自记录自己那份毒：某个来源换目标、死亡或离场只收回他自己毒的那一名玩家，
  其他来源的毒不受影响；同一名玩家被多个来源同时毒着时，中毒标记保留到最后一个来源撤掉为止。
  黄昏到期、换座位时的记录迁移也改为逐个来源处理。
- 【异端分子 × 痢蛭 · 克星互斥】互为克星的异端分子（101）与痢蛭（100）同一时间只能有
  其中一个在场，共三层拦截：随机配板（一键随机板子与「随机发牌」两条路径）抽到其中一个后
  不再抽另一个，兜底补位也不会让两者同场；点【游戏正式开始】时再校验一次，两者同时在场的
  话私聊提醒说书人「请把其中一个换掉」，并拦下本次正式开始；麻脸巫婆改造时，若场上已存在
  其中一个，把目标改成另一个会直接失败（排除目标本人），只私聊提示说书人，玩家端不收到
  任何提示。
- 【莽夫 · 能力失效判定】莽夫自己中毒 / 醉酒 / 失去能力时，不再触发「首个用自身能力选中他的
  玩家醉酒、他转变为该玩家阵营」，改为按能力是否真正生效判定，而不是只看是否拥有能力。
- 【莽夫 · 选人入口补齐】掮客、引路人、画皮用自身夜间能力选中莽夫时同样走完整判定：选中者
  当场醉酒到下一个黄昏，莽夫转为对方阵营；此前这三条选人分支在判定之前就提前返回。
  哈迪寂亚的第三个目标也纳入判定，选中莽夫则当场醉酒，这一次三人选择整体失效。
- 【莽夫 × 麻脸巫婆】被麻脸巫婆创造的邪恶莽夫即使被善良玩家选中，也不会因自身能力转为善良，
  保持邪恶（与异教领袖同一口径），并私聊提示说书人。
- 【莽夫 × 月之子】月之子改为按「公开选人那一刻」的阵营判定：选中莽夫时他是善良，则之后夜里
  莽夫无论怎么改阵营都会被杀死；选中时不是善良，则夜里转成善良也不会死。换座位时该记录同步迁移。
- 【莽夫 · 死亡撤醉酒】莽夫死亡 / 离场后，他给出的「醉酒（莽夫）」61 立即消失，不用等到下一个
  黄昏；覆盖夜刀、处决、手动红叉、炸弹人、镇长替死等全部死亡入口。判定放在痢蛭宿主结算之后，
  痢蛭仍按「醉酒随莽夫死亡消失」跟着宿主一起死。
- 【莽夫 · 多份能力各自记录】哲学家 / 食人族 / 科学怪人等再获得一份莽夫能力时，每一份莽夫各自
  记录「今夜首个选中者」，互不占用；换座位时这份记录跟着人一起迁移。
- 【书生 · 中毒 / 醉酒】按角色说明补齐：恶魔猜中书生后，若当晚书生中毒 / 醉酒，「已猜测」
  视作移到魔典正中央，恶魔不能借此额外杀人，也不会收到额外行动；说书人私聊会提示本次作废。
- 【书生 · 猜测机会全局共享】多名恶魔共享同一次猜书生机会：只要有一名真恶魔用过，无论书生
  是否中毒 / 醉酒、猜没猜中，这次机会都算用掉，之后其他恶魔再猜不再结算（只在说书人私聊留记录）。
- 【落难少女 · 机会消耗】只要是真爪牙公开猜过，无论落难少女是否中毒 / 醉酒、这次猜没猜中，
  全局这一次机会都统一算用掉，之后其他爪牙再猜都不能靠落难少女获胜；猜的人当天仍只能猜一次。
- 【落难少女 · 假声称】非爪牙（含中毒 / 醉酒的假声称）公开猜落难少女只在公聊播报，不再额外
  私聊提醒说书人。
- 【魔像 · 专属死亡标记】魔像提名造成的死亡改打自己那一格死亡 token「死亡（魔像）」，
  使用魔像角色头像，不再借用精神病患者 / 猎手的白天死亡标记；说书人和玩家 token 面板中
  只有魔像在场（或在板子里）时才列出这一格。

### Bug 修复

- 【全场时停 · 三处运行时脚本错误】修复会让触发器线程报错中断、表现成所有玩家按钮和聊天
  同时无响应的三处问题：① `BOTC_NameSubstText()` / `BOTC_LogNameSubstText()` 对 1..13
  号位无条件调用 `PlayerHandle()`，电脑 / 空 / 已退出座位没有 gameUser 会直接报错，而这两个
  函数是所有聊天、日志、座位名的公共渲染路径 —— 现在先判 `PlayerType(p) == 1` 且未退出，
  否则回退到战网名 / 「座位N」；② 选剧本页的【开始说书】按钮是控件，却用了 `DialogSetVisible`，
  改成 `DialogControlSetVisible`（初始化建页、倒计时刷新和自定义剧本页共 4 处），选剧本页
  不再报错卡住；③ `BOTC_Init()` 未初始化全局字符串数组 `g_dispName` / `g_introName`，
  取名阶段随机名还没分配时 `BOTC_SeatNameText()` 的 `StringLength` 会拿到空值报错，现在
  开局统一写成空串。
- 【提线木偶 · 认知身份的夜间唤醒】提线木偶以为自己是贵族这类首夜信息角色时，首夜不再被
  第 19 位的「告知恶魔谁是提线木偶」步骤挡掉：该步骤只在他今晚的魔典身份没有行动（或魔典上
  仍是提线木偶本人）时才标记「已唤醒」，因此贵族（首夜第 67 位）这类靠后的认知身份会照常
  自动唤醒，并按贵族流程弹填三个座位的框。
- 【女祭司 · 座位号校验】说书人夜间填写女祭司要告知的座位号时，填 13 及以上的数字
  不再被静默改成 9 号座位发出，而是当场提示「女祭司要给一个 1~12 的玩家座位号」
  并保留弹窗；填 0 或负数同样拦截。原因是通用数字题的 `n > 12 → 9` 兜底判断排在
  女祭司的 1~12 校验之前，现已把座位号校验提前到兜底之前。
- 【说书人答题弹窗】修复上一个玩家的答案残留到下一个弹窗：所有共用答题框（共情者、厨师、
  占卜师、钟表匠、数学家、神谕者、杂耍艺人、气球驾驶员、赏金猎人、女祭司、贵族、灵言师、
  贤者等）在打开前统一清空四个输入框，不再带着上一位玩家的数字或文字出现；脚本按规则
  预填的答案（如贤者的正确选项、数学家的预填值）不受影响。
- 【疯子 · 假提线木偶】取消第 19 位的「假提线木偶」填写框后，不再重复追问「是否告知一名
  假疯子」：假疯子追问已在第 15 位假爪牙确认后问过一次，重复弹出会让说书人以为漏填。
  取消只记录「本次不发送」，已确认的爪牙信息仍照常一次性发给疯子。
- 【提线木偶 · 罂粟种植者】「谁是提线木偶」改为每局只告知恶魔一次：罂粟局首夜已按第 19 位
  正常发送，罂粟种植者死亡后的邪恶互认不再重复发送同一条；用【快捷发送互认】时若已经把
  提线木偶随恶魔消息发出，同样不会在后续互认里重复。
- 【游戏中突然全场时停】修复「痢蛭」把「哲学家」选为宿主时的无限递归：宿主中毒判定
  会回头问痢蛭是否清醒，而痢蛭的醉酒判定又要看哲学家的中毒状态，两者互相调用导致脚本
  线程卡死，所有玩家（含说书人）按钮和聊天全部无响应。现在给
  `BOTC_LleechPoisonOn()` 加重入保护，递归被截断，正常对局的中毒 / 醉酒结果不变。
- 【进入游戏后按钮全部消失】修复两处 Galaxy 编译错误导致整份自定义脚本不生效：
  炸弹人指向投票结算里 `tie` 是整型却直接用在 `&&` 条件中；食人族判定处决阵营时
  把布尔数组 `g_cannFedEvil[a]` 传给了需要整型参数的 `BOTC_AlignName()`。
  两处修正后地图可正常编译，开局界面与按钮恢复显示。
- 【说书人名字 / 称号】修复开局后「当前说书人：X」和称号仍挂在中上方的问题：
  取名阶段结束放回界面时不再重新显示这块提示，显隐统一由选剧本页状态控制，
  现在只有选剧本页面能看到说书人名字和称号。
- 【结算存档】结算写档前补检查 bank 句柄：如果某个座位在脚本启动时还是空的、之后才有人
  坐下，该座位的存档句柄从没抓到过，场次 / 积分 / 声望会静默写进空句柄而丢失。新增
  `BOTC_BankEnsure()`，在结算累计、玩家评分、决赛圈声望写入、开局场次播报、随机发牌权重
  读取和竞选角色偏好保存前，对缺失句柄的座位补一次 `BankLoad`；句柄正常时直接返回，
  不影响平时的缓存优先逻辑，也不会额外走网络。统计页的场次快照同样在读取前补加载，
  避免这类座位播报成 0 场、配板权重失真或偏好丢失。`BOTC_BankInit()` 改为全部加载完成
  后才标记已初始化，避免中途失败后再也不重试。
- 【结算存档 · 落盘与统计刷新】结算后的场次 / 积分落盘由每拍 2 个账号提高到 4 个，
  13 人约 2 秒写完，减少胜负后立刻退出导致的漏存窗口；统计页快照改为每局开局重取一次，
  重新开始后的下一局就能看到上一局结算后的场次、声望和积分，局内数字仍然冻结不跳变。
- 【入场取名 · 改名播报】改名不再重复触发「进入了小镇」：新增独立的已播报标记
  `g_introAnnounced`，每个玩家第一次成功取名才播报进入小镇，之后无论改成自选名还是
  留空重摇随机名，都只播报「旧名字 改名成了 新名字」。
- 【存档 · 掉线防卡死】`BOTC_BankInit()` / `BOTC_BankEnsure()` 在发起
  `BankLoad` + `BankWait` 前先跳过已离开 / 掉线的普通座位（说书人本人保留，
  避免 `BOTC_MyBank()` 拿到空句柄）：`BankWait` 是阻塞等待且没有超时参数，
  掉线玩家的 Battle.net 同步不返回时会把整条脚本线程卡住，表现为全场按钮和
  聊天同时无响应。这类座位不再读档，等它重新进房时再由 `BOTC_BankEnsure()` 补；
  在线玩家的开局读档、结算补读档与缓存优先逻辑都不变。
- 【哲学家 · 持续检测】补齐「醉酒（哲学家）」90 的动态判定：哲学家被「心上人」
  （醉酒 82）或「酒保」（醉酒 196）弄醉时同样算醉酒，原本被他醉酒的玩家立即失去
  「醉酒（哲学家）」标记，等哲学家恢复清醒后再自动补回；哲学家死亡 / 离场时
  「是哲学家」70、全部「醉酒（哲学家）」和选角记录一并收回，本局不再补回。
  选中的角色不在场时不放标记、该角色中途上场（被创造或换入）时立即补上，
  这两条仍由持续检测负责。原因是这两个醉酒来源此前只写进了
  `BOTC_SeatIsDrunk()`，没有进入 `BOTC_SeatIsDrunkRaw()`，哲学家的失效判定漏判。
- 【莽夫 · 醉酒来源漏判】`BOTC_GoonDrunkOnly()` 的醉酒清单补齐店小二 136、道士 142、
  鸩 144、街头风琴手 164、酒保 196。此前这五份醉酒没列进去，被莽夫那一下的刺客 /
  沙巴洛斯等会被误判成「只有莽夫那一份」，本该失效的击杀照常结算。
- 【变脸师 · 临时借来的角色不算在场】新增 `BOTC_SeatRealRole()`：带「是变脸师」205
  且 `g_faceBase` 有备份时，把临时改写的魔典标记还原成变脸师本人（117）。
  `BOTC_RoleInPlay()`、`BOTC_SeatOfRole()`、`BOTC_SeatOfRoleNot()`、桌面的
  `BOTC_SeatIsDrunkRaw()` 以及村夫 / 半兽人 / 熊孩子的持续检测都改用它，
  避免变脸师借来的那张牌被当成真的在场（哲学家的醉酒落到变脸师、
  熊孩子「捣蛋」打到变脸师、村夫计数多算一个等）。
- 【中毒来源漏判】`BOTC_SeatIsPoisonedOther()` 补入混沌 138，痢蛭判断自己是否中毒时
  不再漏掉「中毒（混沌）」这一份。
- 【莽夫 × 刺客】恢复夜间确认目标时统一的莽夫判定：`BOTC_SkillConfirmCore()` 里调用
  `BOTC_GoonTouch()` 的那一段在重构后丢失，实际只剩沙巴洛斯 / 饕餮 / 奥赫会触发。
  现在任何用夜间技能选中莽夫的玩家都会被记为「今夜第一个选他的人」：普通恶魔打莽夫
  会被醉酒挡下，刺客刺莽夫则是「刺客醉酒，但莽夫照样死亡并转为邪恶」。
  莽夫的私聊提示同步补上刺客这一刀的例外说明。
- 【痢蛭 · 中毒标记口径】按官方标记描述重写痢蛭的中毒 / 醉酒处理：首夜他选中一名存活玩家后，
  无论目标能不能真的中毒、也无论痢蛭自己是否中毒 / 醉酒，都照样在该玩家身上放「中毒（痢蛭）」
  120；不满足生效条件时等同「倒转放置」的提示标记，只记录「被痢蛭选择过」，没有任何效果。
  当他恢复清醒健康后，这名玩家仍然会成为宿主（同时恢复中毒与痢蛭的免死）。
  120 只在痢蛭死亡 / 离场时移除，不再因为他自己中毒 / 醉酒而收回，也不再重新选宿主。
  另修正两点：士兵 / 莽夫被选为宿主时不会因痢蛭中毒（倒转口径，但宿主死亡痢蛭仍会死）；
  「不会死亡（痢蛭）」改为每次现算，痢蛭中毒 / 醉酒时这条免死同步失效，
  不再因为 122 标记已经打上而一直无敌。
- 【痢蛭 · 恢复清醒时宿主已死】补上官方规则的后半段：宿主在痢蛭中毒 / 醉酒期间死亡时，
  痢蛭当时不受影响；等他恢复清醒 / 健康，宿主已经是尸体 → 当场打红叉死亡。
  新增 `BOTC_LleechRecoverCheck()` 挂在 0.5 秒 tick 上，一恢复就结算。
- 【痢蛭 × 莽夫 · 首日处决】莽夫被选为宿主后，他给痢蛭的「醉酒（莽夫）」会随莽夫死亡
  一起消失：首日处决莽夫时，痢蛭当场跟着死亡，不再因为处决当下还带着醉酒而逃掉。
- 【猎手 × 痢蛭 · 只看宿主标记】猎手选择的对象只要是痢蛭首夜选过的宿主（120 一直在）
  就能打；痢蛭自己中毒 / 醉酒不再阻止这条相克（只影响宿主死后痢蛭跟不跟着死）。
- 【痢蛭 · 中途被创造】游戏中途被创造（麻脸巫婆 / 赋予能力）的痢蛭还没有宿主时，
  按官方「进场能力」口径先补选一次宿主（当夜不额外刀人），之后照常每夜刀人；
  驱魔人点名也不会再把它拦成「没有宿主」，使节 / 半仙 / 掮客的改指保护同步覆盖这一次补选。
- 【换座位 · 说书人名字错位】与说书人换座位后不再出现名字错位：说书人格恒显示新说书人
  自己的星际战网名，不再沿用 / 继承原来的玩家名；被换下来的旧说书人原来没有随机名，
  现在换位收尾立即从名字库补一个未占用的随机名（选剧本页、取名阶段之外的准备阶段也补），
  名字、聊天、字幕和魔典不再显示空名或暴露战网名。换说书人（含说书人退出自动交接）
  同样走这套兜底。
- 【哲学家 → 失忆者】哲学家选到「失忆者」时不再只得到一个没有任何能力的白板：选完角色后
  立刻为说书人弹出与失忆者首夜相同的角色网格，由说书人挑一项真正生效的能力（取消同样按
  「DIY 能力」处理）；借用哲学家能力的座位（食人族 / 变脸师等）选到失忆者也走同一流程。
  同时记录失忆者的选择已完成，避免下次点【唤醒下一个】时被当成首夜失忆者重复弹窗。

## 2026-11-12

### 界面与操作

- 【说书人日志】日志中的其他玩家改为「显示名（真实战网 ID）」格式，例如
  `[3] 雷诺（QWER）`；该真实 ID 只在对当前说书人渲染日志时追加，聊天窗、座位、
  公屏字幕和其他玩家自己的日志仍显示普通名字。
- 【-handles】句柄列表直接标注物理玩家号，例如「2：QWER」，不再按圆桌逻辑座位号显示，
  并省略“物理座位”文字；列表直接读取 Battle.net 句柄 / 战网名，不使用随机名或自选名，
  句柄颜色与场次统计一致，使用星际原生玩家颜色。
  场次统计也继续固定读取 Battle.net 名字。
- 【随机取名】随机名库由 50 个欧洲小镇译名替换为 37 个星际争霸角色名；洗牌、补名和
  不重名逻辑同步按新名单容量调整，其中“芬利”替换为“泰凯斯”。
- 【选板入场】选择剧本改为在剧本按钮上打钩，不再点击后立刻开局；说书人使用屏幕右下角
  【开始】确认。点击后先走 10 秒准备倒计时，按钮变为【取消】，取消会保留已勾选剧本；
  倒计时复用公聊 / 私聊计时器的同一套显示控件，平时显示在【开始】按钮正下方，
  数字逐秒更新（10 → 9 → … → 1），只在开始与结束时切换显隐，避免数字之间出现空窗。
  进入自定义剧本编辑界面时由编辑器自身强制隐藏【开始】按钮，返回普通选板页后再恢复。
  倒计时走完再进入 20 秒取名阶段：此时先清空一次聊天记录，再隐藏全部按钮以及聊天框的
  底图和边框，但保留聊天文字；
  同一计时控件移到屏幕中央显示取名倒计时，下方显示「输入 -名字 以取名」提示，
  示例为「-好人」；
  正常发言被拦截；命令按完整 UTF-8 字节边界提取，兼容 ASCII / 全角横线，
  不再切坏名字第一个汉字；名字最多 20 个显示字符
  （中文按 2 计，即最多 10 个汉字），
  支持引擎颜色标签 `<c val="RRGGBB">文字</c>`，颜色值必须为 6 位十六进制，
  标签本身不计入长度；其他 HTML 标签仍会被拒绝。
  成功取名会记录「X 进入了小镇」。说书人禁用取名功能，始终显示战网名。
  倒计时结束后随机分配座位和名字，完成后再二次清空聊天：有自选名的玩家使用自选名，
  其余玩家从随机名库补充，所有显示名保持不重复。结算、取消正式开始和重新选板时
  立即恢复战网名。
- 【单机测试】玩家 1 是电脑时，选板页自动勾选板子 1【暗流涌动】并自动开始，
  真人坐在其他座位即可直接进入 20 秒取名阶段测试名字。
- 【座位随机】取名阶段结束后把在场玩家随机散布到 2..13 号逻辑座位；单玩家测试也会
  随机获得一个座位号，不再固定落在 1 号逻辑座位。
- 【防撞名】不能使用 37 个官方预设随机名（即使套了颜色标签也不行）；其他玩家已经使用
  完全相同的字符和颜色标签时同样拒绝。
- 【角色详情 · 无神论者】说书人查看无神论者（83）时，详情页新增第十节「对说书人的建议」，
  收录钟楼百科该词条的完整建议：为何无神论者对局没有邪恶角色、怎样良好 / 糟糕地运作，
  能不能加入邪恶角色或临时改规则，以及常见的高阶操作等；普通玩家看不到这一节。
- 【说书人座位 · 标记显示】说书人那一格现在会显示系统自动放上去的 token（如圣洁之魂的
  「禁止邪恶」），最多同时显示 3 个；这一格仍然没有【＋】，任何玩家（含说书人）都不能手动
  给说书人格打 / 撤 token，标记只由系统自动放置和移除。
- 【炸弹人 · 指向说书人】炸弹人爆炸后的 10 秒指向投票新增所有在座玩家可见的【指向说书人】
  按钮；说书人拿到唯一最高票时直接按「处决说书人」结算（无神论者在场 → 善良胜，否则邪恶胜），
  并列最高或最高票是其他座位时仍由说书人手动裁定。

### 角色与机制

- 【不在场身份】随机 3 个不在场角色时不再抽到无神论者、酒鬼、疯子、悟道者：
  恶魔 / 疯子 / 告密者的首夜不在场身份、说书人手动发送不在场身份、发送特定信息里的
  【随机】共用同一候选池，这四个角色一律排除（手动挑选仍可选）。
- 【寡妇】寡妇把自己选为下毒目标后，她会立刻进入中毒状态，此时不再弹出「选择一名善良
  玩家告知寡妇在场」的窗口，也不再提醒说书人；只有清醒状态下毒才会触发「寡妇在场」告知。
- 【疯子】真疯子的假刀目标改为在**真疯子选完目标并确定后**立即告知恶魔：疯子点【确认】时
  直接私聊所有真恶魔「【信息】疯子选择了X。」，不再等收回唤醒，也没有任何延迟。
  说书人手动给座位打「被选择（疯子）」同样在处理时立即告知。疯子中毒 / 醉酒时仍然什么都不发，
  食人族吃到的疯子仍会在消息里带上「某玩家是疯子」。
- 【疯子·假疯子】新增独立的「假疯子」夜序，插在真疯子被唤醒**之前**：到这一步先给说书人
  弹窗填写「假疯子今晚杀了谁」（奥赫疯子改填角色名，可多个），填完立刻私聊告知真疯子，
  再点【唤醒下一个】才真正唤醒他本人；同一夜只问一次，跳过 / 关闭面板视为这次不告知。
- 【随机配板 · 无神论者】剧本里有无神论者（83）时降低他出现的概率：真牌无神论者只在约
  1/4 的配板里被抽到；酒鬼 / 提线木偶认知「无神论者」的概率从 5% 降到 2%，两种认知偏差的
  兜底候选池同样按约 1/4 抽取；其他镇民都发完时仍会正常补上，不会卡住发牌。
- 【随机配板 · 无神论者调整】配板开始时先掷一次决定本局有没有无神论者（约 1/4）；
  无神论者在场时本局没有邪恶，赏金猎人（90）、莽夫（37）、政客（97）、异教领袖（106）、
  食人魔（148）这些会改变阵营的角色只有 5% 概率被抽中；军团局不参与这套配比。
  酒鬼和提线木偶的认知偏差「无神论者」都提高到 5%。
- 【能力失效 · 标记统一】酒鬼 / 提线木偶与中毒 / 醉酒统一走同一套「这次能力是否生效」判定，
  能力失效时不再放置对应标记：鸩（醉酒）、奥赫、沙巴洛斯、书生猜测、猎手、
  小精灵（疯狂）。
- 【水手】中毒 / 酒鬼 / 提线木偶时不再弹出【二选一醉酒】面板，也不会让任何人醉酒，
  说书人只会收到一条私聊提醒。
- 【店小二】酒鬼 / 提线木偶假扮的店小二不再在配板阶段放熟客 / 醉酒标记，
  首夜说书人手动填写两人也不会再落标记（信息照发）；【二选一醉酒】在水手 / 旅店老板 /
  店小二点确认时会再判一次施术者是否仍具能力，避免等待期间被下毒或换上提线木偶后仍然生效。
- 【设置调整只认真身】酒鬼 / 疯子「以为自己是」的角色，以及提线木偶以为自己是
  占卜师 / 解谜大师 / 赶尸人 / 唱诗男孩 / 堤丰之首时，不再触发对应的开局设置调整。
  气球驾驶员与巡山人按相克规则单独处理：提线木偶以为自己是气球驾驶员可能 +1 外来者，
  以为自己是巡山人时增加落难少女。
- 【气球驾驶员】掷到 +1 时钉进场的那一格不再被村夫 / 唱诗男孩顶掉，保证 +1 始终对应
  真牌气球驾驶员，不会被认知标记占用。
- 【痢蛭】疯子以为自己是痢蛭时，首夜不再放置「中毒（痢蛭）」120 / 「不会死亡」122；
  真痢蛭中毒 / 酒鬼仍按官网口径照常标记。
- 【提线木偶 × 相克】补齐钟楼相克规则：炼金术士在场时提线木偶有 25% 概率登场（触发时把
  一名普通爪牙的牌换成提线木偶）；提线木偶以为自己是巡山人时增加落难少女、以为自己是
  气球驾驶员时有 50% 概率 +1 外来者；魔术师存活时恶魔不再得知谁是提线木偶；数学家会把
  被唤醒的提线木偶记入「能力未正常生效」；提线木偶与恶魔邻座的调整在小怪宝局改用
  「小怪宝」当恶魔锚点，召唤师召唤出新恶魔后也会重新贴到恶魔邻座。
  瘟疫医生的相克已随其能力恢复单独实现；华灯系列的戏子 / 梼杌 / 姑获鸟尚未接入角色表，
  这三条相克暂不生效。
- 【瘟疫医生】恢复能力：死亡时（死亡那一刻没有中毒 / 醉酒）说书人从当前板子的爪牙里挑一个
  能力，夜间在魔典左侧点【说书人：X】自己发动；说书人已经拿到能力后不会被第二次瘟疫医生
  死亡重复覆盖，说书人离场 / 新局自动清空。
- 【瘟疫医生 · 相克】同步生效：男爵改为至多两名玩家变成外来者（说书人先从当前板子的外来者里
  挑角色、再填座位，最多两次）；炸弹人 / 镜像双子改为一名玩家变成该角色；提线木偶改为一名
  与存活恶魔邻座的善良玩家变成提线木偶；恐惧之灵 / 哥布林 / 红唇女郎 / 间谍 / 赶尸人 /
  狐媚娘 / 蛊雕改为一名存活爪牙获得该能力并私聊告知本人；场上没有存活爪牙时退回说书人自己获得。
  养蛊人 / 亡魂 尚未接入角色表，这两条相克暂不生效。
- 【瘟疫医生 × 精神病患者】说书人拿到精神病患者时不占用夜间【说书人：X】入口，
  改为白天点【声称/猜测】里新出现的精神病患者入口、再点一名玩家头像公开声称并发动；
  声称面板里的精神病患者槽位对说书人额外兜底显示，不依赖当前板子是否含 84。
- 【精神病患者 · 牙噶巴卜】真正拥有精神病患者能力的玩家（含哲学家 / 炼金术士 / 说书人赋予 /
  瘟疫医生给说书人）声称后不再弹说书人判定框，直接走 1~15 秒自动结算；只有没有这个能力的
  假声称，才在牙噶巴卜局弹窗让说书人选择是否触发。无神论者局仍保留弹窗。
- 【圣洁之魂 · 禁止邪恶】「禁止邪恶」标记的触发条件由「正好比开局多一名」放宽为
  「达到开局数 + 1 或更多」，一次结算连续多出两名邪恶玩家时标记也会正常出现；
  人数回落到开局数及以下时照旧自动移除。
- 【无神论者 · 说书人胜】中途转为邪恶阵营的玩家改为与说书人一起获胜：结算面板的
  「恭喜…获胜」同时列出说书人和这些邪恶玩家，场次积分按胜方 +100；政客在说书人胜
  （只剩两人存活）时也会弹出「是否转变阵营并一起获胜」，确认后转为邪恶阵营一同获胜。
  场上其余玩家仍按败方 +50。
- 【无神论者 · 可被醉酒/中毒】改回官网口径：无神论者（83）以及借到无神论者能力的玩家
  可以被正常醉酒 / 中毒（侍臣、旅店老板、吟游诗人、解谜大师、水手、心上人等照常生效）。
  一旦他失效且场上没有存活恶魔，立即判善良胜；角色详情「规则细节」同步写回官方说明。
- 【侍臣 × 无神论者】侍臣把无神论者选为目标时，弹窗由说书人决定这次醉酒是否生效；
  点【否】不会让侍臣重新选择，能力视为已经发动但失败（仍会打「失去能力（侍臣）」）。
- 【吟游诗人 × 无神论者】场上存在无神论者时，白天处决爪牙不再自动触发全员醉酒，
  改为弹窗由说书人决定；点【否】不触发。其余情况仍自动触发。
- 【解谜大师 × 无神论者】首夜自动挑选「一直醉酒」的目标时，永远跳过无神论者（83），
  不会把醉酒标记落在无神论者身上。
- 【无神论者 · 随机配板重复】无神论者在场时，随机配板不再强制角色唯一：同一镇民 / 外来者 /
  爪牙可以发给多名玩家；酒鬼、疯子、悟道者也可以重复出现多名，且各自的认知偏差（酒鬼以为的
  镇民、悟道者以为的外来者、疯子以为的恶魔）同样允许重复，既可以互相撞车也可以撞上在场角色。
  提线木偶、失忆者、无神论者以及气球驾驶员、卡扎力、召唤师、酒保等带全局设置状态的角色
  仍保持唯一，避免设置状态互相覆盖。多个酒鬼 / 悟道者在配板时各自拿到一张认知卡，
  悟道者若由无神论者清场补入，会在首夜依次弹窗补齐。
- 【疯子 · 多名首夜信息】无神论者局出现多名疯子时，首夜「疯子得知爪牙」只弹一次填表窗，
  填完的内容（含之后可选的提线木偶 / 假疯子补充信息）会一次性发给场上所有真疯子；
  哲学家 / 食人族借来的疯子仍不参与这份首夜信息。
- 【无神论者 · 疯子认知】无神论者局疯子的认知恶魔改为从当前剧本的全部恶魔里随机，
  包含刚被清掉的恶魔，不再只认袋里的真恶魔。
- 【无神论者 · 不在场随机】无神论者在场时，随机 3 个不在场身份可以抽到本局已经在场的
  镇民 / 外来者；无神论者、酒鬼、疯子、悟道者仍不参与。
- 【变脸师 · 能力池】变脸师（117）每晚可获得的角色从「镇民」扩大为本剧本的全部善良角色
  （镇民 + 外来者），仍排除变脸师本人、143..146 占位身份和这一局已经获得过的角色；
  通过哲学家 / 炼金术士借来的那一层选角同步放开（哲学家层为善良角色，炼金术士层保持爪牙）。
- 【变脸师 · 取消与永久失去】选能力弹窗的【取消】改为只放弃今晚（下个夜晚仍会询问）；
  新增【永久失去】按钮：说书人判定他没有疯狂且暴露了变脸师身份时点击，本局不再为他弹窗。
  上一夜获得的能力仍会在进入下一个夜晚时自动消失。
- 【间谍 / 陌客能力者 · 不再自动伪装判定】间谍（18）、陌客（15）以及借到这两种能力的
  座位，涉及以下能力时不再由脚本按伪装身份自动结算，统一弹说书人「是 / 否」判定：
  贞洁者被其提名、魔像提名其、猎手声称其、半兽人选择其、月之子声称其、驱魔人选择其、
  传教士选择其、教父在其白天死亡时、吟游诗人在其被处决时、茶艺师在其邻居死亡或处决时、
  教授选择其复活时、食人族在其被处决时。食人魔挚友、莽夫选人改为按真实阵营计算；
  送葬者遇到这类被处决者时改由说书人手动选角色；占卜师、祖母、杂耍艺人的信息全部由
  说书人手动填写发送；维齐尔 / 军团 / 狂热者统计到这类座位投票时只在私聊提醒说书人，
  由说书人最终裁定。食人族夜间发放能力改为每次都手动选角。赌徒选择的目标是
  陌客 / 间谍能力持有者时，无论猜什么角色都弹窗由说书人判定赌徒是否死亡。

### Bug 修复

- 【悟道者】首夜点完「以为的外来者」后立即补算常驻标记：诺-达鲺与悟道者开局相邻时
  不再出现「毒被挪到别的镇民、悟道者本人反而没毒」；选完同时清掉内部配置座位，
  悟道者之后被邪恶能力碰到能正常触发变身。
- 【悟道者】说书人手动认知偏差按钮不再允许把酒鬼 / 疯子当作悟道者以为的身份。
- 【悟道者】被邪恶能力碰到后的变身选角只列「不在场的镇民」：排除已在场镇民、悟道者自身
  与全员追忆占位身份；场上村夫已有 3 人时不能再选村夫。首夜「以为的外来者」同样优先只列
  未出场的外来者（一个可选项都没有时自动放开，避免面板空白）。

### Bug 修复

- 修复全员追忆局中玩家反复点击【魔典】会从真值行重新同步、泄露原本身份的问题；
  未猜对身份前始终只显示镇民 / 外来者 / 爪牙 / 恶魔四类占位卡，猜对后才揭示真实角色。
- 恢复活尸玩家选择目标后的中毒 / 醉酒式流程：目标仍会通知说书人并正常打开角色信息框，
  但能力层继续判定本次技能不生效。
- 恢复疯子自认典狱长时的典狱长夜序和假行动：不再放置「判罚」标记，也不会结算延迟死亡。
- 恢复首夜提线木偶信息延后发送：恶魔先只收到爪牙信息，到提线木偶第 19 位行动轮次再单独
  收到提线身份，随后询问是否给疯子发送假提线信息。
- 饕餮与典狱长的专属死亡 token 显示名恢复为「死亡」，图标仍分别使用各自角色图。
- 恢复所有玩家可用的 `-handles`：结果只私聊发送给发送者本人，按玩家原生颜色显示
  Battle.net ID；单机 / 离线为空时显示「本地玩家」，不再出现「玩家0」。

## 2026-11-11

### 界面与操作

- 【竞选角色】按钮固定在屏幕右上角【菜单】左边同一行，文案为【竞选角色】，剧本选择页和
  进入剧本后都持续显示（选择剧本页的【私聊可见性】下移一行避让）。
  面板内「参与镇民角色竞选 / 参与外来者角色竞选 / 参与爪牙角色竞选 /
  参与恶魔角色竞选」四个开关彼此独立，另有一个【关闭（保存）】。所有玩家默认四项全部参与，
  点一下变为不参与该类角色竞选，再点恢复。参与的类型在随机配板时提高该玩家拿到该类角色的
  权重（×1.5），镇民与外来者按座位参与状态加权、恶魔与爪牙按抽人权重加权。参与状态按账号
  存进玩家本地 bank（`opts/jrw`），退出地图、重新进图、换局都保持不变；随机配板只读取
  配板那一刻之前的参与状态，配板之后再修改只影响下一局。
- 【竞选角色 · 认知偏差归类】疯子、悟道者、提线木偶、酒鬼按「玩家以为的身份」参与竞选加权：
  疯子算恶魔竞选、悟道者算外来者竞选、提线木偶算镇民 / 外来者竞选、酒鬼算镇民竞选
  （只改这四个角色落在哪个座位，疯子 / 酒鬼仍是善良身份、提线木偶仍是爪牙）。
  【竞选角色类型】面板里新增一行说明这四个角色的归类。
- 【说书人工具 · 按钮布局】【手动唤醒】移回魔典左侧、紧挨着【开始唤醒 / 唤醒下一个】的
  右边，仅夜间对说书人显示，点一下即可进入点座位唤醒；【说书人工具】面板不再收录该按钮。
  面板内按钮同步重排为两行：第一行四种发送方式（自定义文本 / 玩家号 + 身份 / 发送互认 /
  快捷发送互认），第二行三种说书人操作（赋予能力 / 使用技能 / 标记能力使用），
  按钮等宽等距、左右对齐。
- 【说书人工具 · 标记能力使用】新增【标记能力使用】按钮：点一下按钮，再点一个圆桌座位，
  按该座位的真实身份自动切换对应的「失去能力」token（猎手、贞洁者、侍臣、教授、弄臣、
  刺客、女裁缝、艺术家、巡山人、工程师、渔夫、灵言师、传教士、守夜人）——
  没有就自动打上，已经有就自动取消。目标角色没有对应标记、或该座位还没有身份时，
  只私聊提醒说书人，不改任何数据。借来的能力（哲学家 / 食人族 / 说书人赋予）不改标记，
  仍按真实身份判断。按钮白天 / 夜间都可用，选完一个座位后自动退出选座位模式。
- 【全部私聊】说书人的【日志 → 全部私聊】补齐私聊房间的邀请与加入申请事件：
  房主点【邀请加入】后立即记录「X 邀请 Y 加入 Z 的私聊房间（等待对方同意）」；
  说书人强制拉人记录「X 把 Y 直接拉进私聊房间」；
  玩家主动申请加入记录「X 申请加入 Z 的私聊房间（等待房主同意）」。
  这些事件同时算作申请人 / 被邀请人的记录，说书人用【查看某玩家】筛选时也能看到
  与自己相关的邀请和申请，不再只有批准后的「加入了私聊房间」。
- 【开局场次提醒】公聊里的【场次】播报改为整行预着色：【场次】金色、场数天蓝、
  「萌新」橙色；这几行不再走关键词自动上色，玩家战网名里碰巧出现「邪恶」「善良」
  等字时不会被染成阵营色。系统消息页签、日志页签与截图用的字幕同步保持该配色。
  已删除末尾「场数少于 10 次的玩家视为萌新。」的总结提醒，不再发送。
- 【随机取名】进入地图时就给 13 个玩家号固定分配欧式小镇中文译名
  （本局内不重复，真人、电脑和单人测试空位都参与），说书人保留原战网名。
  名字整局一直沿用：换座位、换说书人、取消正式开始都不恢复战网名；点【重新开始】会重新分配
  一批新随机名。只有开局场数播报和场数统计页仍显示星际战网名。
- 【token 面板】整理手动标记列表：「死亡（处决）」「死亡（夜间·其他）」「醉酒」「无敌」
  不再出现在手动 token 面板（死亡类仍由死亡流程自动打，无敌仍参与免死判定）；
  删除「已投票」「屏蔽」「猜对了」三枚 token，死人票、屏蔽、全员追忆猜身份的功能本身不变；
  同时清掉废弃空槽 89、161 和「死亡（白天·恶魔）」23，死亡类型表同步压缩。
- 【日志 · 复盘】结算后日志面板顶部新增【复盘】页签（第一次结算前对所有人隐藏）：
  先列开局 12 名玩家的真实身份与阵营，认知偏差直接写成「食人族（酒鬼）」——
  前面是他以为的身份，括号里是真实身份；中间按「第 N 夜 / 第 N 天」分段，记录所有玩家
  确认的技能目标与角色、收到的全部信息、身份变化和阵营变化；白天找说书人咨询的角色
  （渔夫、博学者、艺术家、失忆者）另外整段列出每个白天与说书人的私聊；最后列结束时的
  真实身份，认知偏差、身份改变和阵营改变逐条标注。结算后的复盘会一直保留：新一局进行中
  打开【复盘】看到的仍是上一局，直到本局结算才替换成本局复盘。
- 【声称/猜测】按钮文字随当前操作变化：开始声称流程（猎手、精神病患者、造谣者、
  炼金术士、月之子、呆瓜）显示「声称中」，开始猜测流程（猜书生、猜醉酒、猜角色、
  猜落难、杂耍艺人、戏法师）显示「猜测中」，完成后恢复成「声称/猜测」；取消时同样
  立即还原。时机不对被拦下的声称（例如提名阶段点精神病患者）不会改变按钮文字。

### 角色与机制

- 【随机配板 · 镇民 / 外来者权重】镇民与外来者的座位分配新增基础权重 10，所有玩家初始一致；
  参与对应类型竞选（`opts/jrw` 对应位）后按 ×1.5 提高到 15。提线木偶在爪牙座位之间的
  竞选重排同步改为 10 / 15。失忆者（73）属于镇民，跟其他镇民一样使用基础权重 10
  （参与镇民竞选 15）。该权重与原 2 / 3 的比例一致，配板概率不变，便于后续统一调参。
- 【随机配板 · 失忆者 / 麻脸巫婆场数限制】随机配板时，失忆者（73）只发给总场数 ≥ 20 场的
  善良玩家，麻脸巫婆（67）只发给总场数 ≥ 20 场的爪牙玩家；局内没有符合条件的玩家时，
  本局不会出现对应角色：失忆者会换成别的镇民，麻脸巫婆会换成别的爪牙，并在说书人私聊提示。
  该限制只作用于随机配板，说书人手动改身份 / 赋予能力不受影响。
- 【全员追忆】猜对身份人数改为夜间自动播报：从第二夜起，每个夜间阶段开始时在公聊播报
  「【全员追忆】当前共计有 N 名玩家得知了自己的身份。」，N 为场上存活玩家中已经猜对
  自己身份的人数；场上存活玩家全部猜对的那一夜照常播报，之后进入夜晚不再播报。
  新一局重新开始统计与播报。
- 【随机发牌】软换边权重调整：恶魔位与爪牙位按场次加权抽人时，上一场不是邪恶角色的
  玩家权重由 ×1.5 降为 ×1.2（整数按 `(w*6)/5` 计算），仍然保留「上局善良这把更可能
  拿邪恶」的倾向，但降低幅度，避免连续多局反复把同一个人推去当邪恶。
- 【随机配板】外来者数量收敛：配比算完后 0 名和 4 名只各保留 25% 概率，其余情况
  0 名改为 1 名、4 名改为 3 名（多出 / 少发的名额在镇民里互补），1~3 名不受影响；
  5 名及以上一律先压回 4 名再按上面的概率处理，不会再出现 5 名外来者。
  军团局（外来者最多 1 名）不受影响。说书人私聊会收到调整记录。
- 【牙噶巴卜】秘密短语改为自动统计：首夜说书人发给他短语后，每个白天在公聊（非私聊频道）
  自动统计他本人说出这段短语的次数——单独说、夹在整句话里说都算，同一条消息里出现几次
  就记几次；中毒 / 醉酒时说出也照常计数。每天夜晚走到他的夜序位次时，说书人会收到
  「今天白天共说出秘密短语 N 次」以及他当前状态能否致死的提醒，死亡目标仍由说书人手动
  决定：只有夜晚结算时牙噶巴卜清醒健康，玩家才会因他的能力死亡；夜间中毒 / 醉酒时，
  即使白天是清醒健康地说出短语也不会有人因此死亡。白天一次也没说出、或他已死亡 /
  中毒 / 醉酒时，不再弹出死亡目标选择窗。新一局重新等首夜发短语。
- 【送葬者】清醒时改为自动发信息：白天有人死于处决后，夜里轮到他自己的夜序位时，
  延迟 1~5 秒自动私聊「【信息】你得知<角色>。」，同时给说书人记录一条已发送提醒，
  不再需要说书人手动从身份网格里挑角色；中毒 / 醉酒 / 酒鬼 / 提线木偶，
  或涡流（信息错误）生效时，仍弹身份网格由说书人手动选择。
  被处决者是真陌客 / 真间谍时同样弹身份网格，由说书人自己决定报什么角色。
  角色按「查身份」那一层结算：被处决的是酒鬼时展示酒鬼，其余角色按登记身份展示。
  说书人主动手动唤醒时保留手动选择；收回唤醒或天亮会取消还没到点的自动发送。
- 【灵言师】关键词改为「延后结算」：首夜说书人发词、收回夜间唤醒后开始监听公聊，
  记下第一个说出该词的善良存活玩家；该玩家不在当下转阵营，而是在下一个夜晚走到
  灵言师的夜序位次时才被私聊告知并转为邪恶（打「转为邪恶（灵言师）」标记）。
  灵言师在那一步中毒 / 醉酒时不会有人转阵营，但记录保留，顺延到他下一个清醒的夜晚；
  结算成功后灵言师本人失去能力（打「失去能力（灵言师）」），本局不再监听。
  名单已记为邪恶或邪恶名额被圣洁之魂占满时只提醒说书人、不再转阵营；新一局全部归零。
- 【圣洁之魂】「禁止邪恶」提示标记改为自动维护：场上邪恶玩家数量正好比开局设置多一名时，
  自动在说书人格旁打上标记（圣洁之魂是传奇角色、没有座位，按给说书人放 token 处理）；
  标记放置后只要有邪恶玩家转回善良阵营、邪恶人数回落到开局设置，就自动移除；
  圣洁之魂被移出本局时也会收掉标记。放置 / 移除都会私聊提醒说书人。
- 【失忆者】首夜能力选择网格改为黑名单制，下列角色不再作为失忆者的能力：
  认知偏差 / 无能力 / 自指：酒鬼（14）、疯子（38）、悟道者（118）、提线木偶（93）、失忆者自己（73）；
  身份与胜负条件类：陌客（15）、圣徒（16）、主谋（42）、政客（97）、异端分子（101）；
  规则依赖全场：无神论者（83）、巡山人（77）；
  开局设置类（首夜拿到时配置阶段已过）：男爵（20）、教父（39）、店小二（115）、召唤师（150）；
  依赖专属信息结构：间谍（18）、寡妇（75）；
  指定外来者：修补匠（35）、畸形秀演员（60）、心上人（61）、理发师（62）、呆瓜（63）、
  落难少女（82）、告密者（92）、帽匠（120）、瘟疫医生（137）、书生（152）、使节（157）、酒保（160）。
  其余镇民、外来者、爪牙（含当前剧本没有的）仍全部可选；
  改变他人身份 / 获得能力的元能力（哲学家、食人族、小精灵、炼金术士、变脸师、
  舞蛇人、麻脸巫婆）保持可选，只挂能力层、不改本人身份。
- 【造谣者】实战判定收紧：白天声称后，若能力者本人在自己的夜序到达前已死亡，
  或夜序到达时本人处于中毒 / 醉酒状态，则不再弹出让说书人选择死亡目标的窗口，
  自动跳过本次结算；入夜提醒也不再为已死亡的能力者播报。借来的造谣者能力同样处理。
- 【狂热者】投票改为确定性强制：存活 ≥ 5 人时，能力持有者在该次提名中没投票，
  10 秒投票倒计时一开始就由系统自动记成赞成票（不再等倒计时结束才补）；
  补票不提示玩家本人，只在说书人私聊里提醒是谁被自动补了票，玩家本人只会从投票结果
  看到自己变成了赞成票。
  倒计时期间能力持有者本人仍可正常点【投票】或【弃权】，但点【弃权】不给任何提示与反应，
  票面仍是未投，用来避免界面节奏暴露他的能力（存活 ≤ 4 人或已死亡时仍可正常弃权）。
  判定改为按能力层识别（哲学家 / 食人族 / 说书人赋予等借来的狂热者能力同样生效），
  且中毒 / 醉酒也照常强制，不再因为能力失效而放行。原「投票阶段每秒按概率替他点投票」
  的随机机制移除；存活 ≤ 4 人、已死亡的狂热者、教派投票均不受影响。
- 【食人族 × 狂热者 / 食人族 × 管家】补齐「食人族得知」相克：食人族（含哲学家、
  说书人赋予等借来的食人族能力）获得狂热者或管家能力时，本人会收到私聊
  「你得知：你获得了「X」能力。」；其他获得的能力仍然不告知，保持原规则。
- 【维齐尔 × 狂热者】投票结束时统计「善良玩家投票」默认把狂热者的赞成票当作邪恶阵营、
  不计入善良票；如果因此结论变成「无善良玩家投票」，说书人私聊会同时说明这一票来自
  狂热者、可按桌面口径自行判定为善良票。
- 【军团 × 狂热者】军团局「只有邪恶玩家投票则投票无效」的判定把狂热者的赞成票按邪恶
  处理；投票结束时若本场有狂热者投了赞成票，说书人私聊会提醒该票可视为邪恶，
  以及本场提名可能因此无效。
- 【店小二】「醉酒」token（136）改为跟角色来源走：店小二被换掉身份 / 被理发师等交换
  角色离场时，他给出的醉酒标记一并撤掉；店小二本人死亡时仍不清除，被标记玩家继续醉酒
  到本局结束。另外，该标记与认知偏差 token（酒鬼 / 疯子 / 提线木偶 / 悟道者）不同，
  不随玩家座位转移。
- 【半兽人】「失足」token（127）恢复为随来源清除：半兽人死亡或离场时撤掉全部失足标记，
  被标记玩家不再继续按邪恶阵营登记。
- 【解谜大师】「醉酒」token（129）改为按来源离场处理：解谜大师被换掉身份 / 被交换角色时
  撤掉他造成的醉酒；他本人死亡时保留，被标记玩家继续醉酒到本局结束。
- 【店小二 / 解谜大师】醉酒标记（136 / 129）的清除统一挂在「换身份 = 离场」上：即使本人先
  死亡、之后才被理发师 / 麻脸巫婆 / 说书人换掉身份，也照样撤掉醉酒标记；只有单纯死亡时才保留。
- 【提示标记移除时机】按角色详情页写的「移除时机」补齐来源离场清理：
  气球驾驶员「得知」（95）、落难少女「已被猜测」（102）随本人死亡或离场收回；
  限「大限将至 / 中毒」（168 / 169）在限死亡或离场时一并撤回（黄昏到期照旧）；
  小精灵「获得能力」（117）与书生「已被猜测」（180）只在小精灵 / 书生换身份离场时收回，
  本人死亡不清，小精灵那条伴随的得知记录同时归零。
- 【哲学家 / 小精灵 / 管家】继续对齐提示标记的「移除时机」：
  哲学家「醉酒」（90）与「是哲学家」（70）改为死亡或离场都收回，同时清掉能力记录，
  避免换身份后按旧记录把醉酒标记重新加回来；哲学家死亡时还会把说书人魔典上的身份
  还原成【哲学家】，送葬者 / 守鸦人 / 食人族读到的死者身份不再是借来的那个角色；
  小精灵「疯狂」（116）补上小精灵死亡或离场时移除；
  管家死亡或换身份时都清掉主人记录，新身份不会再被旧主人卡住投票。
- 【炼金术士 / 变脸师】死亡时同样还原说书人魔典上的身份标记：
  炼金术士借到爪牙能力后真值行显示的是那只爪牙，死亡时变回【炼金术士】；
  变脸师在临时变脸期间死亡，标记变回【变脸师】本人，并收掉「是变脸师」标记与临时状态。
  两者换身份（离场）都不还原，新身份照旧生效。
- 【随机发牌 · 疯子认知恶魔】疯子不再固定以为自己就是本局真恶魔：本剧本里还有别的
  恶魔时，随机发牌有 25% 概率让他以为自己是另一只恶魔（仅修改他魔典上的认知卡，
  真恶魔和真身疯子都不变），夜间选人数量和「假疯子刀人」的提示按他以为的恶魔结算。
  候选只取当前板子的恶魔池，排除本局真恶魔和全员追忆占位身份 143..146；
  原有的「军团 × 疯子」25% 认知军团仍保留。
- 【相克 · 猎手 × 痢蛭】补上相克结算：猎手白天选中痢蛭的宿主并真的开枪时，即使目标不是恶魔，
  宿主也会死亡，随后按宿主死亡连锁让痢蛭一并死亡（痢蛭中毒 / 醉酒时宿主不再算宿主，不触发）。
  自动判定与说书人手动拍板两条路径都生效，说书人私聊会记录相克触发。
- 【猎手】命中后不再公聊播报：删掉「X 的猎杀命中了恶魔！」/「命中了目标！」，枪响过场结束后
  只按正常死亡流程公布目标死亡。
- 【中途退出】主动退出、掉线、强制退出与被投票踢出的玩家（魔典上打蓝叉）不再触发任何
  角色的死亡技能：理发师不再开交换面板、守鸦人与帽匠不会被死亡唤醒，月之子、呆瓜、心上人、
  帽匠、痢蛭宿主连锁、罂粟种植者的邪恶互认也都不再触发。小精灵不会因得知的镇民退出而获得
  能力，白天退出也不再给僵怖 / 教父打「死于今日」（不占今天有人死、也不算处决外来者）。
  画皮、赶尸人、僵怖、维齐尔的「死亡时」保护与免死同样不再拦这些死亡标记，蓝叉照旧直接落地；
  死亡记录与胜负结算不受影响。
- 【恶魔掉线】恶魔主动退出 / 掉线 / 被投票踢出时仍按「恶魔死亡」处理红唇女郎接位：
  蓝叉落下后先走正常的恶魔消失判定，红唇女郎在场、清醒且恶魔死后存活人数 ≥4 就由她变成新恶魔
  （多人可选时照旧弹说书人选择框；小怪宝局由照看人接任）；没人能接位才判善良胜。
- 【食人魔 · 挚友】**新增「挚友」标记**：食人魔完成首个夜晚行动并选中一名玩家后，
  标记自动放在该玩家旁；食人魔始终与带标记的玩家同阵营，朋友的阵营之后发生变化时，
  食人魔会在半秒内跟着改变（判胜前也会先同步一次）。圣洁之魂的邪恶名额限制仍然生效；
  麻脸巫婆创造的邪恶食人魔不会因朋友是善良而变回善良；食人魔离场时标记自动移除。
- 【报丧女妖 · 具有能力】**新增「具有能力」标记**：报丧女妖被恶魔杀死、公开死亡且能力
  当前生效（清醒健康）时，标记自动放在她的角色标记旁；中毒 / 醉酒导致能力失效时不放。
  标记在报丧女妖离场前一直保留，死亡本身不会移除。
- 【帽匠 · 今晚茶会】**新增「今晚茶会」标记**：帽匠死亡且清醒健康时，标记自动放在他的
  角色标记旁；茶会换角色询问全部结束后自动移除。中毒 / 醉酒时能力失效，不放标记。

### Bug 修复

- 【token 图标】修正四枚新 token 的图标取图：变脸师「是变脸师」205、报丧女妖「具有能力」208、
  帽匠「今晚茶会」209、精神病患者「死亡」210 原先误用 128×128 的角色立绘，放进 43×43 的
  token 格子会显示不全或没有图标；现统一改用对应角色的 48×48 token 图标
  （`botc_tk117` / `botc_tk131` / `botc_tk120` / `botc_tk84`），与其它角色 token 口径一致。
- 【token 归属】补全三枚角色 token 的角色绑定：「中毒（痢蛭）」120 与「不会死亡（痢蛭）」122
  归到痢蛭（100），「恐惧」121 归到恐惧之灵（102）。此前它们的归属是 -1，被当成通用 token
  在任何板子上都列出来；现在只在本局板子有该角色时显示。
- 【猎手 · 免死挡枪】猎手白天打中带免死 / 保护的目标（无敌 176、宿主存活中的痢蛭本体、
  水手、旅店老板、茶艺师、弄臣、暴风捕手、维齐尔等）不再公屏显示死亡和红叉：
  开枪前统一询问免死判定，命中就只播「无事发生」并把原因写进说书人私聊，不进入枪声过场；
  猎手能力照常消耗，弄臣的一次性免死按赌徒那条口径真正用掉（打「失去能力（弄臣）」）。
- 【工程师】中毒 / 酒鬼 / 提线木偶时能力仍然生效：提交后仍会把场上全部恶魔或爪牙
  改成所选身份。现在两条提交路径在消耗「失去能力」token 后统一按能力层判定，
  失效时只私聊提醒说书人，不再改任何身份；一次性机会仍按原规则消耗。
- 【炼金术士】借能力与失效判定重做：真正的中毒 / 醉酒时选择后不借能力、不改标记、
  不发信息，只私聊提醒说书人；真身是酒鬼 / 提线木偶时照常可以选择并借到能力，
  但说书人魔典上的角色标记不改、也不打「是炼金术士」token，夜间借来的能力仍会被
  正常唤醒、按醉酒处理（不会正确生效），并私聊说明借到的是哪个角色。
- 【哲学家】真身是酒鬼 / 提线木偶时照常可以选择并借到能力：说书人魔典上的角色标记
  不改、不打「是哲学家」token、也不让在场那名角色醉酒；借来的能力夜间仍会按
  「附加能力」正常唤醒，但视为醉酒状态下使用，不会正确生效。
- 【变脸师】真身是酒鬼 / 提线木偶时以前夜间不会弹出镇民角色网格：现在魔典上写着
  变脸师就照常询问并借到能力（不改魔典角色标记），但这份借来的能力按醉酒处理，
  不会正确生效。
- 【逆臣】中毒 / 酒鬼 / 提线木偶时首夜仍会放置「不共戴天」标记；现在能力失效时不放
  标记，只私聊提醒说书人。
- 【引路人】中毒 / 酒鬼 / 提线木偶时照常给出答案但没有任何提示；现在弹出是非框时
  会私聊提醒说书人「请给错误答案」，答案本身照旧由说书人填。
- 【半兽人】不再对普通目标弹「让不让他杀」的说书人判定框，改为系统自动按登记层结算：
  目标登记成善良即死亡且当晚恶魔不造成死亡，登记成邪恶则不杀人、恶魔正常出刀
  （「失足」等登记干扰同样生效）；只有目标真身是陌客 / 间谍时才弹窗，由说书人点
  【击杀】或【不杀】决定（点 X 按不杀）；半兽人自身中毒 / 醉酒 / 是酒鬼 / 是提线木偶时
  能力失效——不杀人、恶魔正常出刀，并在落刀那一刻再判一次，弹窗期间被打上中毒也绝不生效。
- 【半兽人·失足】「失足」token 127 只在真身是半兽人时放置：酒鬼 / 提线木偶在魔典上
  显示为半兽人时不再放标记，中途被麻脸巫婆 / 理发师 / 舞蛇人 / 说书人改动上场时也
  不再补打；判定改用按真身查找的 BOTC_SeatOfRole(107)，不再用会把认知偏差显示
  也算在场的 BOTC_RoleInPlay(107)。
- 【国王】能力失效提示补上提线木偶：以前只在中毒 / 酒鬼时提醒说书人「随便给」，
  提线木偶没有提示；现在统一按能力层判定，三种状态都会提醒。

- 【疯子·假疯子】首夜把「假疯子」的座位号告知疯子后，第二晚起疯子被唤醒时不再
  弹出「假疯子今晚杀了谁」的填座窗口，导致疯子收不到后续夜晚的假疯子刀人信息。
  原因是这段判断按真值行读出 38 来识别疯子，而真疯子的真值行写的是他以为自己是的那只
  恶魔（真身靠「是疯子」token 记录），条件永远不成立；改为按能力层识别疯子，
  疯子每次被唤醒、在本人选刀之前都会照常弹窗。
- 【疯子·假疯子】弹窗文案改为「【假疯子】可选：填「假疯子」今晚杀了谁（1~12）；
  点【取消】跳过」，他以为自己是奥赫时同步为「【假疯子·奥赫】…角色名」；
  填完的目标仍只私聊给以为自己是恶魔的那名疯子，点【取消】什么都不发。
  首夜没把「谁是假疯子」告知疯子（点了取消）时，后续夜晚不再弹这个窗。
- 【疯子·假疯子】「假疯子今晚杀了谁」支持多目标：一个框里可以填多个座位号
  （英文逗号 / 空格 / 顿号分隔都认），按填写顺序去重后合成一条
  「【信息】疯子选择了A、B。」发给疯子，措辞和真疯子被唤醒时脚本发给恶魔的一致，
  因此珀「攻击三次」那一夜可以一次填 3 个，饕餮这类可选任意数量的恶魔也能一次填完；
  他以为自己是饕餮时多个目标之间用半角逗号，其余恶魔用顿号。只填一个座位与以前完全相同。
- 【月之子 / 呆瓜】死后声称改为两个限制：一是每名玩家全局仅限一次（假声称同样计入，
  复活后重置，之后点对应入口会被拦下并提示）；二是只能在死亡公开的那个白天声称——
  白天死亡（处决等）须在入夜前，夜间死亡须在天亮公布死讯后的当天白天，之后的白天
  一律不再允许。真月之子 / 真呆瓜死亡时仍由脚本立刻弹出选人面板：处决 / 白天死亡当场弹，
  夜间死亡在天亮公布瞬间弹（呆瓜原先只有活尸路径会自动弹，已补齐该分支）。
- 【店小二 / 酒保】玩家在自己那份魔典上给别的座位标身份（例如别人声称店小二时顺手记下）
  不再让说书人的私聊刷屏「成为店小二 / 酒保，请手动放置标记」：这类镜像行写入以前没有
  区分是不是说书人真值行，每个标过的人都会触发一条相同提醒；现在只有说书人真正改掉
  某座位的真身份时才会提醒一次，开局前店小二离场清理旧标记的结算也同样只认真值行。
- 【投毒者】首夜挂上的「中毒」token 白天不再有概率突然消失：玩家的镜像行写入（在别人
  声称投毒者时顺手给他那一格标身份，或说书人重标同一身份）以前会走换身份的清除分支，
  把全场的中毒 token 一起清掉并顺带清空 `g_nightPoison` / `g_poisonFrom` / `g_poisonDay`。
  现在这处清除只认说书人真值行、且身份确实发生变化时才执行，镜像标记与同身份重标都不再
  影响毒药；正常的「投毒者离场 / 换身份 / 黄昏到期」清除保持不变。
- 【诺-达鲺 / 涡流 / 店小二】配板阶段改身份不再提前打标：随机配板后、说书人还没点【确认发放】
  和【游戏正式开始】时，点玩家手动替换角色会立刻出现诺-达鲺的中毒、涡流的信息错误，
  以及店小二的熟客 / 醉酒 token。原因是改身份的收尾一律重算常驻标记、并且店小二离场分支
  会重跑配板随机；现在常驻标记只在游戏正式开始后重算，店小二开局前只清掉旧标记，
  正式开局时再由首夜结算统一放置。
- 【杂耍艺人】账簿查找与「白天猜过并死亡」的结算改为按能力层识别，哲学家、食人族、
  失忆者、变脸师借到杂耍艺人后，说书人也能看到其账簿并正常结算。
- 【教父×陌客】教父在场判定改用能力层：炼金术士借到教父时，陌客白天死亡仍会弹出
  「教父是否击杀」的判定窗口；夜间跳过唤醒的判断同步改按能力层，修复借来的教父
  在没有外来者死亡时仍被每夜唤醒的问题。
- 【沙巴洛斯】反刍随机排除「每局限一次」能力角色时，改为同时检查真身与借来的能力，
  借到猎手 / 侍臣 / 教授 / 刺客能力的玩家不会再被选为复生目标。
- 【召唤师】定位召唤师的逻辑改为按能力层查找，说书人通过【赋予能力】把召唤师能力
  给其他玩家后，开局替换初始恶魔、等待召唤等结算也能正确找到该玩家。
- 【贵族·中途换身份】只有首夜夜序的身份（贵族 76、洗衣妇、图书管理员、调查员、
  祖母等）在夜里被换到另一名玩家身上时，以前会整段漏掉当夜唤醒：新座位记录的
  「首夜」还是第 1 夜，按普通夜序表读成 0（本夜不唤醒）。现在换身份时若新身份
  只有首夜夜序，就把今晚记成他的第一个夜晚并补一次唤醒——即使那个首夜位次在
  当前夜间顺序游标里已经过去，也照常在本夜后续醒来并拿到信息，符合「贵族在游戏
  中途被创造，会在自己作为贵族的第一个夜晚得知信息」。同夜改身份但新身份有普通
  夜序的角色，仍按原来的「位次已过就不再行动」处理。
- 【提示标记 · 移除时机】按角色详情页「提示标记 → 移除时机」补齐自动清理：孙子（祖母）、
  干扰项（占卜师）以及各角色的「失去能力 / 已使用」记录（猎手、贞洁者、教授、刺客、
  弄臣、侍臣、女裁缝、艺术家、巡山人、工程师、渔夫、魔像「无法提名」、灵言师
  「转为邪恶 / 失去能力」、赏金猎人「得知」、解谜大师「已猜测」、鸩「醉酒」）现在都在
  来源角色死亡或换身份离场时自动移除，不再当成永久记录一直留在魔典上。
- 【灵言师】「转为邪恶」103 改为在当晚行动顺序结束（进入白天）时自动移除，以前从不清除，
  只能手动点掉；「失去能力」104 仍按灵言师死亡或离场时移除。
- 【鸩】「醉酒」144 不再每天黎明自动清除，改为按详情页在鸩死亡或离场时移除。
- 【酒保】「醉酒」196 的移除时机与详情页对齐：酒保死于处决时保留醉酒，非处决原因死亡
  或离场时立即撤掉；红叉死亡、死亡 token、夜间死亡三条记录死亡的路径都会马上同步。
- 【解谜大师 / 店小二 / 心上人】三份「醉酒」标记（129 / 136 / 82）统一为「离场时清除，
  与本人是否已经死亡无关」：只死亡不清（心上人正是死亡时才放标记），死亡之后被理发师、
  麻脸巫婆、说书人等换掉身份仍按离场清。清洗条件改按能力层 + 真值行判断，覆盖说书人
  赋予能力、哲学家 / 食人族借用和酒鬼 / 提线木偶假扮；同时修正店小二离场会误清解谜大师
  标记、解谜大师离场会误清店小二标记的问题。
- 【村夫】「醉酒」标记（126）改为「移走旧标记 + 统一用真实身份计数 + 该村夫离场即清除」：
  计数只认真正拥有村夫身份的存活玩家（哲学家 / 食人族 / 说书人赋予的村夫能力不再算进
  「村夫在场数量」，酒鬼 / 提线木偶的假村夫也不算）；原标记持有者死亡或被换掉身份时，
  先把旧标记撤掉，场上仍有 ≥2 名存活村夫就改放到另一名村夫，不足两名则不再放置，
  不再出现两名村夫各带一枚、或旧标记留在离场者身上的情况。清醒村夫离场不会收掉剩余
  醉酒村夫的标记（详情页「如果所有清醒的村夫都离场，剩余的醉酒村夫仍然保持醉酒状态」）。
- 【精神病患者】白天击杀改为留下专属死亡标记：以前复用「白天 / 非恶魔」那一格，魔典上会显示成
  猎手的「死亡（猎手）」token；现在新增「死亡（精神病患者）」token 210，使用精神病患者自己的
  头像，死因仍按白天死亡、非恶魔记录（守鸦人 / 贤者 / 各种死亡触发照常读取），
  复活与换局时和其他死亡标记一起清除。
- 【全场卡死】修复说书人掉线 / 被踢时可能全房同时失去响应的问题：交接说书人的流程挂在
  0.5 秒心跳里，会逐个玩家重新读取本地存档（`BankLoad` + `BankWait`）。只要有一份存档
  因为掉线或 Battle.net 同步没有返回，整条脚本线程就停在那里，聊天、按钮和心跳一起失效。
  现在心跳里只读开局已经加载好的存档缓存，不再发起阻塞读档；存档尚未就绪时按进房顺序
  兜底交接。私聊可见性设置同样改为读缓存，换说书人时不再阻塞。
- 【精神病患者】声称后不再出现「点了没反应」：目标被水手 / 旅店老板 / 茶艺师 / 弄臣 /
  暴风捕手 / 画皮等挡下导致没有死亡时，公屏补播「无事发生」，不再只有说书人能看到
  「死亡被挡」；点子时如果点到空座位（已退出 / 没人），提示「这个座位没有玩家」，
  不再静默返回。发起人本身不额外收到任何私聊提示。
- 【场次统计 / 竞选角色 / 决赛圈声望】局内不再阻塞读档：这三处原先打开面板或结算时会
  重新 `BankLoad` + `BankWait`，遇到玩家掉线或 Battle.net 同步不返回时可能连带卡住全场。
  现在统一走「缓存优先」：场次统计整局只读开局快照（`BOTC_StatsSnapTake()`），中途保存、
  声望变化都不会让页面数字跳变；竞选角色与决赛圈声望直接读写开局缓存。
  场数与声望仍照常写回并保存，退出重开下一局（重新进图）后才刷新显示。
- 【随机发牌】座位权重（场次 / 上一场邪恶 / 竞选角色参与类型）改为只读开局缓存，
  发牌时不再逐人 `BankLoad` + `BankWait`，避免开局发牌阶段因掉线同步卡住全场。
- 【场次结算】改为「纯缓存 + 延后保存」：结算时不再逐人重新读档，只把场次 / 阵营 / 积分
  写进开局缓存；`BankSave` 拆到之后的心跳里每拍最多写 2 个账号，点【重新开始】时先全部
  落盘。避免结算瞬间连续十几次写盘，也避免掉线同步卡住全场。
- 【开局场次播报】改为缓存优先：整段只在开头 `BOTC_BankInit()` 加载一次，之后按座位读缓存，
  不再逐人 `BankLoad` + `BankWait`。至此局内已经没有任何重复的阻断式读档。
- 【存档】删除已无调用的 `BOTC_BankReloadFor()`（逐人 `BankLoad` + `BankWait`），
  避免以后误用成局内阻断读档；现在全图只在开局 `BOTC_BankInit()` 读一次档。
- 【换身份 · 借来的能力】修复身份被换掉后借来的能力仍然残留的问题：失忆者（以及食人族 /
  小精灵 / 说书人【赋予能力】）挂在附加能力层的「舞蛇人」等能力，在本人身份被舞蛇人交换、
  理发师、麻脸巫婆或说书人改身份之后不会收回，变成恶魔的那名玩家仍被当作「拥有舞蛇人能力」。
  现在换身份时一并清空这份附加能力（含醉酒标记、当夜行动状态），并在说书人私聊记录里
  说明收回了哪项能力；哲学家 / 炼金术士那套独立借用记录不受影响。
- 【换身份 · 能力回收补齐】继续补齐换身份时的能力回收：食人族吃到疯子后留下的「以为自己是
  恶魔」状态（会让他继续按疯子夜序行动）、疯子收到的那份假能力、炼金术士借到的爪牙记录，
  都会跟着原身份一起收回。科学怪人赋予恶魔的能力仍按「接收者座位」保存，换身份后由说书人
  用【更换接收者】手动改指，行为不变。
- 【界面全部消失】修复进入地图后所有按钮都不出现：新增的 `g_statSavePend` 误写成
  `bool g_statSavePend[14]`，Galaxy 要求数组维度写在类型后，整份自定义脚本编译失败、
  所有界面都没机会创建。现已改为 `bool[14] g_statSavePend`，脚本恢复编译与初始化。

## 2026-11-10

### 界面与操作

- 屏幕上方【快进到提名】按钮加宽（190 → 262），「快进到提名 12/12」不再被截断；
  说书人那一行「快进提名票数」文字同步加宽。
- 角色标记 / 声称面板底部的【屏蔽 / 解除屏蔽】按钮加宽（105 → 170），
  切换成「解除屏蔽」时文字不再显示不全；同时左移让开【踢出玩家】。
- 屏幕右上角的【菜单】按钮文字改为居中显示，不再贴在按钮左侧。
- 开局场次播报补上说书人的总场数：第一次进入选板页时，公聊先播一行说书人自己的
  场次，再按座位播报全部玩家；少于 10 场同样标注「萌新」。
- 开局场次播报里的座位号和名字改为发送时就固定：每条写成「[编号] 战网名」的死字符串，
  不再留会在显示时重新翻译的占位符，之后换座位、换说书人都不会让已经发出去的场次统计
  跟着变化；名字为空时显示「空位」。
- 说书人的【全部私聊】新增私聊房间事件：建立私聊时记录谁向谁发起、房主是谁，
  以及之后谁加入了谁的房间、谁退出了谁的房间、房主变更和房间解散（含随阶段切换结束）；
  事件按当时的房间成员存快照，用【查看】选中某位玩家时，也能看到他参与过的所有房间事件。
- 【全部私聊】的【查看某玩家】改为按魔典格子取人：换座位后下拉列表和过滤不再错位，
  选中某位玩家时可以完整看到他所在的每一条私聊里自己和同房间其他人的发言，
  直到他退出该房间为止。
- 【伪造魔典】右上角新增【随机标记身份】【清除所有身份】两个按钮：
  - 【随机标记身份】：给伪造魔典里每名在场玩家随机标一个当前剧本的角色，并随机打
    0～3 枚本剧本会出现的 token。完全无视规则，身份可以重复、可以和本局真实身份无关；
  - 【清除所有身份】：一次性清空伪造魔典里 12 名玩家的全部伪造身份和伪造 token，
    不影响真实对局数据。
- 说书人【不在场身份】面板的发送目标收窄：【失忆者】在场不再自动把按钮变成
  【发送给特定玩家】、也不再冒出【所有爪牙】一项；只有场上真有【告密者】，或失忆者 /
  食人族 / 哲学家 / 炼金术士等真的获得了告密者能力时，才会出现【所有爪牙】。
  没有告密者功效、也没有疯子时，按钮仍是原来的【发送给所有恶魔】。
- 修正一批固定尺寸控件文字超出边框被截成省略号的问题：
  - 【公开声明】（造谣者）、【公开猜测】（杂耍艺人）的标题、自定义板左下角的【暴风捕手】
    提示改成和正文同号的小字，完整文字一行显示；
  - 夜间顺序表的说明文字与「显示第 X - Y 行（最长一栏 N 行）」页码、结算阶段
    「说书人已离开，本局评分取消。」加宽到能放下整句；
  - 魔典【声称/猜测】、工程师面板的【取消（不使用能力）】、赋予玩家的【取消（我自己处理）】、
    身份面板底部的【取消（…）】等按钮一并加宽，长文案不再显示不全；
  - 说书人答题框下方的两段长提示（已按白天猜测预填 / 带涡流·熊孩子·活尸要发错的那份）
    改写为更短的同义句，不再被裁掉后半截。
- 从【声称/猜测】（含死亡后的【声称】）面板点了【屏蔽】或【踢出玩家】之后，魔典上的
  【声称/猜测】按钮保持显示；此时再点一次即为取消这次选座，不必非得点中一个座位才能退出。
- 身份面板里的【屏蔽 / 解除屏蔽】不再对说书人隐藏：说书人也能看到这个按钮，
  点下去只提示「说书人无法屏蔽玩家。」，不会真的屏蔽。
- 【踢出玩家】投票弹窗在投完自己那一票后不再整个消失：只收起【是】【否】两个按钮，
  面板继续显示正在踢谁、实时「是 / 否」票数、剩余秒数，并新增一行「你已投：是 / 否」，
  不会再投完就看不到投票对象和双方票数。
- 踢出投票进行期间禁止换座位：【换座位】按钮点了只提示「踢出投票进行中，暂时不能换座位」；
  投票开始前已经进入选座状态、或已经收到换座位请求的，点座位 / 点同意都不会生效，
  请求直接作废，投票结束（踢出 / 作废 / 超时）后恢复正常。
- 【场次统计】每行的字段顺序调整：积分从「总场次」后面移到最末位，排在「声望」之后，
  现在的顺序是总场次、善良、邪恶、说书人、平均分、声望、积分。
- 【场次统计】说书人场数为 0 的玩家不再显示「平均分」和「声望」，即使其平均分、声望
  的累计值不为 0 也一并隐藏。
- 【日志】恢复实时刷新：日志打开期间，公聊记录、我的私聊、系统消息、投票统计和
  说书人的【全部私聊】都会随新消息立刻追加到列表末尾，不必关掉重开；追加只接新行、
  不整段重画，往上翻看历史时右侧滚动条不会再被拉回顶部。
- 魔典左上角的【声称/猜测】（含死亡后的【声称】）按钮收窄（300 → 240），
  不再压住圆桌最上方 1 号座位的头像框；进行中的提示文字相应缩短为「声称/猜测中」，
  收窄后仍能完整显示。

### 角色与机制

- 【失忆者】【食人族】【小精灵】【炼金术士】统一「获得别人能力不改玩家本人魔典」：
  这类能力一律记在能力层（`g_grantRoleBy` / 炼金术士的 `g_alcBorrow` + 「是炼金术士」标记），
  玩家自己那份魔典上的角色标记始终保留角色本人。炼金术士借到爪牙能力后，说书人魔典上
  把角色标记换成借到的爪牙并放「是炼金术士」标记，他本人魔典仍显示【炼金术士】。
  失忆者、食人族、小精灵原本就不改标记，保持不变。
- 【变脸师】获得能力改为：第二夜起每晚由说书人弹窗决定是否给予一个本剧本镇民角色的能力
  （同一局已经拿到过的角色不再出现，含经【哲学家】【炼金术士】再选一层的情况；是否判定
  「疯狂」由说书人点弹窗决定，代码不读白天发言）。点中角色后，说书人魔典上的角色标记
  临时改成该角色，并在说书人魔典上额外放一枚「是变脸师」标记；进入下一个夜晚立刻变回
  变脸师并清掉该标记，他本人魔典始终显示【变脸师】。弹窗点【取消】视为疯狂失败，本局不再
  询问这个座位；另一名借用变脸师能力的玩家不受影响，仍会每晚单独询问。
- 【套娃获得能力不改标记】：失忆者、食人族、小精灵、哲学家、炼金术士等借到「本身还能再获得
  别人能力」的角色（哲学家、炼金术士、变脸师、失忆者、食人族、小精灵等）时，一律只在能力层
  记账，说书人真值行和玩家自己那份魔典的角色标记都保持不变。例如变脸师借到哲学家能力后，
  说书人魔典上标记为【哲学家】并放「是变脸师」标记；他再用哲学家的能力选另一项能力时，
  标记仍是【哲学家】、token 仍是「是变脸师」，只是能力层换成新选的那项能力，不会二次改标记。
  借用变脸师能力的座位仍然每晚参与弹窗、记录当夜能力并在下一夜失效，但不再把魔典标记临时
  改成所选角色、也不打「是变脸师」标记；只有真身是变脸师的座位才改标记并放 token，次夜自动还原。
- 【军团】夜间技能目标恢复为任意数量：不再限制 0～2 名，说书人点一名选一名、
  再点一次取消该目标；确认后按点选顺序逐个打「死亡（军团）」。
- 【军团】技能目标弹窗新增「已选玩家」列表：每点一次圆桌座位，弹窗中间就实时列出
  当前已选的座位编号和战网名，标题同步显示「已选 N 人」，不用再凭记忆确认选了谁。
- 【小怪宝】【造谣者】【赏金猎人】改为和筑梦师同款的技能目标面板：点座位后选中的玩家
  直接显示在「目标1」槽里，点【确认】结算、点【取消】这一次就不发动；
  小怪宝 / 造谣者确认后打「死亡（小怪宝）」「死亡（造谣者）」，赏金猎人确认后把该玩家
  转为邪恶（只能选仍然存活且善良阵营的玩家）。
- 【牙噶巴卜】死亡目标改为和【军团】同款的弹窗：点圆桌座位选人、再点一次取消，人数不限，
  弹窗中间实时列出已选的座位编号和战网名；确认后逐个打「死亡（牙噶巴卜）」。
  首夜只告知秘密短语、不弹死亡目标选择。
- 【军团】随机配板放开军团数量：12 人局可出现 7～9 名军团（以前固定最多 7 名），
  善良角色相应减少，外来者仍然最多 1 名；初始军团越多，善良阵营里出现
  【罂粟种植者】的概率越高（7 / 8 / 9 名分别约 25% / 50% / 75%，
  剧本里没有罂粟或没有镇民位时不生效），配比提示会写明本局罂粟是否在场；
  气球驾驶员、村夫和持续信息保底不会顶掉已经确定的罂粟种植者。
- 【间谍】【寡妇】夜间不再需要点【使用技能】看魔典：被唤醒后等 1～5 秒自动摊开
  说书人的实时真魔典并让玩家选择是否抄录（说书人私聊会先提示这几秒不要急着点下一名）；
  中毒 / 醉酒时仍由说书人弹窗选择给真实魔典还是伪造魔典，寡妇抄录选完才进入下毒面板。
- 【间谍】【寡妇】中毒 / 醉酒时的弹窗补上兜底：说书人 5 秒内没有点真实 / 伪造魔典，
  自动按【伪造魔典】把魔典展示给该玩家；如果伪造魔典里 12 名玩家一个身份都没标记，
  会先自动随机标记一次再发出去，不会让玩家看到一张空白的伪造魔典。
- 【失忆者】首夜的能力选择放开到爪牙：除了全部善良角色，现在还能选到全部爪牙能力
  （含本局不在场的），分类里会多出「爪牙」一栏；恶魔、提线木偶（本身没有能力）和
  酒鬼 / 疯子 / 悟道者这几种认知偏差角色仍然不在可选范围内。
- 【军团】随机配板补充疯子与赏金猎人的搭配规则：
  - 剧本里同时有【军团】和【疯子】、且真恶魔不是军团时，疯子有约 1/4 概率以为自己是
    「军团」；这时首夜第 15 位按军团口径让说书人手动填写 1～4 名善良玩家，
    与该局真有军团时的处理一致，不会再退回「填爪牙」。
  - 初始军团为 7 名时，小概率（约 1/4）直接加入【赏金猎人】（占镇民位）。
  - 初始军团为 8 / 9 名时不再抽入真正的【赏金猎人】，改为约 5% 概率加入
    「酒鬼·赏金猎人」：酒鬼以为自己是赏金猎人（占外来者位），配比提示会写明。
- 【失忆者】随机配板改为按场次权重挑座位：与恶魔、爪牙共用同一张总场数权重表
  （<5 场 = 1、5～9 场 = 5、10～15 场 = 10、16～20 场 = 15、>20 场 = 20），
  场上经验较多的玩家更容易拿到失忆者；失忆者不参与软换边，不会因为上一场
  扮演过邪恶阵营而降低中签概率。
- 【半仙】改选目标明确允许**已经死亡的邪恶玩家**：候选只要求该座位还在场、登记为邪恶，
  死亡与否不影响；说书人私聊与错误提示同步写明这一点。
- 【政客】改为在胜负封盘前弹窗：只要场上还有拥有政客能力且能力生效的玩家（含哲学家、
  食人族、说书人赋予等借来的能力），并且他所在阵营即将落败，就询问说书人「是否让他
  转变阵营并一起获胜」。点【是】把该玩家写成获胜那一侧的阵营，本局随获胜方一起计入
  胜负、积分和复盘；点【否】不改变，按原来的结果结算。自动结算与说书人点
  【善良胜】【邪恶胜】走同一个出口，两种情况都会询问；「说书人胜」没有另一个阵营
  可转，不弹窗；有多份政客能力时逐个询问。
- 【确认发放】按钮改成可切换状态：点一次下发全部身份后，按钮文字变为【取消下发】，
  再点一次收回所有玩家魔典上的身份标记（说书人的配板保留，可继续修改后重新下发）。
- 已下发状态下点【随机配板】会先自动取消下发，再重新随机分配，不会把旧身份留在玩家魔典上。
- 已下发状态下说书人手动修改玩家角色标记不再作废下发状态：玩家【我的角色】和魔典上的
  身份实时更新为新角色。
- 全员追忆剧本中，游戏正式开始前的一切角色标记修改（包括已确认下发后手动修改）在玩家
  自己那份魔典上仍只映射为「失忆的镇民 / 外来者 / 爪牙 / 恶魔」，不会提前显示真实角色。
- 【失忆者】获得能力后不再打「获得能力（失忆者）」token：选到角色或取消 DIY 都只由
  `g_grantRoleBy` 记录能力并正常生效，魔典上不再多出这枚标记，token 面板也不再列出。
- 【小精灵】首夜改为弹窗选一个在场且活着的镇民角色：说书人面板点【选镇民】后，
  身份网格只显示当前在场、存活且真实身份是镇民的角色（不在场、已死亡和非镇民不出现）；
  确认后自动给该角色对应的玩家打「疯狂（小精灵）」token，并私聊小精灵得知这个角色。
  被标记者死亡后，夜间由说书人确认是否让小精灵获得其能力：
  获得时把目标身上的「疯狂」换成小精灵身上的「获得能力（小精灵）」token；取消或不获得则
  不打标记，且本局不再询问（小精灵只有一次机会）。借到小精灵能力的玩家（如食人族）会
  独立走同一套流程：各自挑镇民、各自挂 token、各自确认，不受上一名小精灵是否获得能力影响。
- 【食人族】新增「饱餐（食人族）」提示标记：白天有人因处决死亡时，自动把这枚标记放到死者的
  角色标记旁；下一名玩家死于处决时转移过去，跨夜不消失，也不受食人族是否醉酒 / 中毒、
  当时是否已在场影响。食人族在游戏中途被创造（麻脸巫婆、理发师、舞蛇人、说书人改身份等）
  时会按当前状态补放标记，当晚仍照常检查能否获得被处决者的能力。
- 【食人族】「中毒（食人族）」改为跟随「饱餐」持有人的当前阵营：该玩家是邪恶阵营
  （包括处决后才转成邪恶的）时给食人族挂中毒；换成善良阵营、或下一名善良玩家死于处决时
  自动移除。中途被创造、且上一名死于处决者是邪恶时，同样会补上中毒标记。
- 【食人族】「饱餐」在场上没有食人族时不显示：白天处决后仍然照常自动记录到最后一名
  死于处决的玩家身上（数据保留、跨夜不清），但说书人和玩家的 token 面板与圆桌小格
  都不会显示这枚标记；场上真的出现食人族（真身，或失忆者、哲学家等借用能力者）
  后立刻显现出来，这名食人族再次死亡 / 离场则重新隐藏，下次再出现时照旧显示。
- 【食人族】夜里获得能力改为自动：食人族没中毒 / 醉酒时，直接自动获得「饱餐」持有者
  （最后一名死于处决的玩家）的能力，不再由说书人手动挑角色；只有食人族中毒 / 醉酒时
  才弹出身份网格，由说书人决定给哪项能力或取消不给。这一步按「谁拥有食人族能力」判定，
  失忆者、哲学家等借到食人族能力的座位同样会获得。
- 【洗脑师·疯狂】「疯狂」token 改为按来源座位分别记账，多个洗脑师（含失忆者、哲学家、
  食人族等借来的洗脑师能力）各自挂自己的那一份，互不覆盖：
  夜色里选中玩家和善良角色后立即在该玩家角色标记旁放置；此时洗脑师醉酒 / 中毒则不放置。
  标记保留到**下一个夜晚的黎明**才收走，因此洗脑师第二夜换目标时，上一夜的玩家在
  当天白天仍处于疯狂状态，仍可能因不够疯狂被处决；洗脑师死亡 / 离场 / 换身份时立刻撤掉
  他那一份标记。当剧本里存在【哥布林】时，洗脑师可以把目标洗脑成哥布林。
- 【麻脸巫婆】把场上唯一一名活着的恶魔熬成非恶魔角色时，会先弹窗问说书人：
  【是：让她重选】不进行这次改造，麻脸巫婆回到技能面板重新选目标与角色；
  【否：仍然改造】照常生效，之后场上不再有恶魔（点 X 等同让她重选）。
  场上有多名恶魔，或新身份本身也是恶魔时不弹窗。
- 【哲学家 / 变脸师】获得能力时不再改动玩家自己的魔典：玩家本人那份魔典上的「自己这一格」
  始终显示哲学家 / 变脸师本人；说书人魔典上照旧把该座位的角色标记换成获得的能力，
  并放置「是哲学家」/「是变脸师」标记（变脸师的标记与角色标记进入下一个夜晚自动还原；
  哲学家选酒鬼 / 疯子 / 悟道者的认知覆盖分支同样只改说书人魔典）。
- 【理发师】恶魔把自己和已死亡的玩家互换角色时，先弹窗让说书人决定：
  【是：允许交换】照常交换；【否：让他重选】/ 点右上角 X 拒绝，交换面板立刻还给这只恶魔
  重新选两名玩家。弹窗和说书人私聊都会写明后果：互换后恶魔会处于死亡状态，
  之后可能直接判善良胜。判的是「被换的那一方」是不是真死：恶魔本身是僵怖
  （含公开红叉的假死状态）也同样弹窗；只有另一方是假死僵怖（内部还活着）时
  才按普通交换、不弹窗。僵怖一旦被换进真正的死亡座位，照样是死的，不会复活。
  电脑说书人直接放行。
- 【食人族 × 疯子】补全互动：吃到疯子能力时由说书人在恶魔网格里指定「他现在以为自己是哪只
  恶魔」，本人收到对应认知信息；到疯子的夜序会像真疯子一样被唤醒、点一名玩家假刀（不产生
  任何死亡），结算后由脚本直接私聊告诉所有恶魔「这名玩家是疯子」以及他选择的目标。
- 【食人族 × 教授 / 沙巴洛斯】补全互动：食人族被教授或沙巴洛斯复活后，会在下一夜重新获得
  最近一次死于处决的玩家能力；即使那次处决不在当天也照样补发，说书人私聊会提示补发对象。
- 【食人族 × 杂耍艺人】修掉重复唤醒：借用杂耍艺人能力后，只有「当天公开猜测过、且这一局还
  没拿过结果」的那一夜才会被唤醒一次；没猜的那一夜不再空唤醒，拿过结果后也不会每夜重复唤醒。
- 【食人族 × 异教领袖 / 莽夫】补上阵营锁定判定：食人族因这两个能力改变阵营后，只要另一名
  无法改变阵营的玩家在它转回原阵营之前死于处决，食人族就锁定为当前阵营；锁定后说书人私聊
  会提示，之后异教领袖 / 莽夫再想改它的阵营一律不生效。
- 【疯子 × 假疯子】补全说书人可选的认知信息：给完疯子爪牙之后（提线木偶追问之后）可以再填
  一个座位，让他以为「这名玩家是疯子」，收到「【信息】你得知X 是疯子。」；只要首夜真的给了
  这个座位，此后每晚疯子被唤醒、还没点【使用技能】做「恶魔刀人」之前，说书人就会先被问一次
  是否再填一个座位，告诉他「【信息】疯子选择了Y。」（原来是在刀完之后才问，已提前到刀之前）；
  这句和真恶魔收到的格式一字不差，疯子不会因为措辞不同而察觉自己不是恶魔。
  他以为自己是【奥赫】时，这一步改成填一个角色名，同样告知「【信息】疯子选择了<角色>。」。
- 【疯子 × 科学怪人】新增说书人可选的假能力：当前剧本含【科学怪人】时，科学怪人这一步
  走完之后，说书人可以从镇民 / 外来者里挑一个角色发给疯子，他收到「【信息】你得知<角色>」。
  之后按这份假能力自己的夜序照常被唤醒、照常打开技能面板选人，这份能力按中毒 / 醉酒处理：
  面板和流程照常，说书人照常收到该角色应有的记录、信息位照常说书人填答案，但效果一律不生效
  （例如假【守夜人】选了一名玩家，对方收不到任何信息），说书人私聊也只提示这一次无效。
- 【疯子】首夜那几条假信息改为填完一次性发送：发给疯子的「爪牙」「提线木偶」「假疯子」
  三条不再各自点【确认】就立刻发出，而是先说书人依次填完（或跳过）整条链，
  由脚本在同一拍里一起发给疯子，和真恶魔一次性收到多条信息的样子一致，
  疯子没法再从消息到达的间隔看出这几条不是一起给的。中途被【唤醒下一个】打断时，
  已经确认的部分照常发出去，不会漏发爪牙名单。

### Bug 修复

- 修复【僵怖】身份被换走（理发师交换、麻脸巫婆、说书人改身份等）后假死状态留在原座位的问题：
  「已假死」/「第一次不会死已用」/「已假死」标记 58 现在会在身份离场时一并清掉，
  不会留下一个「已经不是僵怖却内部仍算活着」的假活座位；新拿到僵怖身份的座位从全新的
  「第一次不会死」开始，如果它本身已经死了，就照样是死的。
- 修复【村夫】的「醉酒（村夫）」标记只在开局设置时分配、之后不再跟随人数变化的问题：
  只要有第二名存活村夫中途上场（麻脸巫婆、理发师、舞蛇人、说书人改身份等），会自动补一枚
  标记；反过来村夫死亡、被换走或复活后不足两名时，会把标记摘掉。
- 修复【半兽人】中途上场时没有「失足」标记的问题：当半兽人被中途创造、而场上还没有这枚
  标记时，会按开局规则随机补一名存活善良玩家；标记本身仍按规则本局永久保留。
- 修复【掮客】熟客标记在两名熟客的阵营中途变得不一致时不会立即移除的问题：现在每次身份 /
  阵营变化都会重算，能力一失效就立刻撤掉熟客标记并私聊提醒说书人，不再等到天亮才清。
- 修复说书人点【确认发放】之前玩家的魔典就提前显示身份的问题：配板阶段手动修改角色标记
  只写说书人的真值行，玩家自己那份魔典对应格子保持空白，等说书人点【确认发放】才下发。
- 修复【疯子】新增的假疯子 / 假能力弹窗不会随【唤醒下一个】关闭的问题：点【唤醒下一个】或
  手动唤醒别人时，提线木偶追问、假疯子座位、假疯子刀人、奥赫角色名这几个框都会按【取消】
  收掉；提线木偶框被收掉时不再顺带弹出「假疯子」追问，假能力角色网格也一并按【跳过】收起，
  不会叠在下一位的唤醒面板上。
- 修复【红唇女郎】继承恶魔、【小恶魔】自刀传位后，当事人自己那份魔典仍显示旧身份的问题：
  身份转变时会把说书人真值行里的新身份（继承到哪只恶魔就写哪只）同步写进本人那一格，
  再刷新他的魔典；方古、理发师、麻脸巫婆和说书人手动改身份等路径一并覆盖。
- 补上【失忆者】等**借来**红唇女郎能力时的身份同步：以前只有原生红唇女郎接刀后
  自己那份魔典会变成新恶魔，靠借能力（失忆者、食人族、炼金术士等）拿到红唇的人
  自己那一格仍停在旧身份；现在魔典重绘时会把「自己这一格」按说书人真值行自愈一次，
  借来的红唇接刀后也会显示自己继承的那只恶魔（全员追忆仍按占位卡遮罩）。
- 修复【巡山人】等每局限一次的角色用掉能力后第二晚还能再用的问题：以前说书人手动唤醒
  不走自动唤醒的拦截，技能面板会退回成通用「选择一名玩家」面板，等于再发一次；
  现在限次角色用掉后，手动唤醒、电脑兜底和面板重开都会直接拦住，并私聊提醒说书人
  「一次性能力已经用掉了」。
- 修复大厅「队伍1」（说书人队）的玩家不是玩家1 本人时，开局后玩家1 被整圈漏掉的问题：
  以前随机座位只洗 2..13 号玩家，玩家1 会直接消失（少一个座位号），而说书人原来那一格
  又被强制隐藏，导致原来的人和新的说书人挤在同一个座位号上（共用一个名字）。
  现在玩家1 作为普通玩家一起参与随机座位，由他填进新说书人空出来的那一格，
  圈上人数和座位号都对齐；只有玩家1 本来就不在（不在场 / 是电脑）时才继续隐藏那一格。
- 修复「猜落难」的声称机会被所有爪牙共用的问题：以前某名爪牙当天猜过一次后，
  其他人当天的「猜落难」入口会一起消失，直到第二天才重新出现；现在改为每人每天各一次，
  用掉只影响本人，其他人当天照常可以声称（真假仍只在说书人结算层判定）。
  同时修正换座位时这两个每日标记按格子错误对调的问题。
- 修复主谋的两个边界问题：被亡骨魔杀死、带着「保留能力」标记的主谋现在也能在恶魔死于处决时
  触发「加时一夜 + 一天」（以前只认活着的主谋，相克说明等于没生效）；
  另外加时结束后的下一天亮不再因为判断条件缺一项而重新武装加时。
- 修复【失忆者】【食人族】【变脸师】【小精灵】的选能力弹窗底部出现两个取消按钮的问题：
  原来【清除身份】按钮被改写成「取消（…）」后，右下角的【取消】仍然显示；
  现在这类面板只保留带说明的那一个取消按钮，其余面板的【取消】照常显示。
  同时把最长的【变脸师】按钮文案缩短成「取消（保留能力）」，避免按钮宽度不够时被截断。
- 补上两处说书人收不到操作记录的问题：【引路人】选完三名玩家后，说书人私聊会立即收到
  「【引路人】X 选择了 …」；【炼金术士】在声称面板选完「间谍 / 寡妇」后，说书人也会收到
  「声称猜【…】，正在选择要猜的玩家」，不必等玩家再点头像才知道他声称了哪个。
- 修复【日志 → 查看玩家】下拉漏掉玩家1 的问题：在场判断用的是物理座位号，而座位显隐状态
  是按魔典格子记录的，玩家1 作为普通玩家（队伍1 由别人当说书人）时永远被判成不在场，
  全场都查不到他的记录；现在统一按格子判定，换座位后下拉和过滤也不会漏人。
- 修复说书人交接后【蛊雕】仍作用在旧座位的问题：自动交接和手动【换说书人】漏搬了蛊雕的
  上一夜位置和「蛊毒 / 盘璇」来源，之后按错误的格子结算；现在与【换座位】一致一并搬走。
- 修复换说书人后【间谍 / 寡妇】抄录的魔典错位的问题：抄录快照只保存了身份和 token，
  却没有跟着「格子 ↔ 坐的人」一起对调，新说书人接任后抄录里会把新说书人原来的身份
  继续挂在旧格子上，并配上已经离开的老说书人名字；现在抄录快照与真魔典同步换列，
  逐格都能对上。
- 修复跨阶段后被【奥赫】/【心上人】的残留状态劫持说书人技能的问题：说书人没结算完这两个
  面板就直接切换阶段（昼夜、进出提名、公聊私聊、正式开始 / 取消、换板）时，面板虽然被统一
  收掉，但「正在选人」标志没有清；之后说书人那一格的下一次技能会被当成奥赫补杀或心上人
  选人处理——目标槽被限成 1 个、点座位提示「不在可选范围内」、点【确认】被吞掉。
  现在阶段切换的统一收尾会一并清除这两个标志（`g_ojoAskSt` / `g_sweetBySt`）。
- 修复跨阶段后身份网格点击被上一次「获得能力」面板劫持的问题：失忆者 / 食人族 / 变脸师 /
  小精灵 / 哲学家嵌套 /【赋予能力】的选能力网格还开着时直接切换阶段（昼夜、进出提名、
  公聊私聊、正式开始 / 取消、换板），网格会被统一收掉，但「能力挂到哪个座位」的记录没有清；
  之后说书人在魔典上给任意座位标记身份、或打开任意身份网格点角色，都会被当成给上一个座位
  获得能力——身份标记静默失败，能力还挂到了不相干的人身上。现在阶段收尾会一并清掉这个记录。
- 换座位 / 换说书人时不再把没结算完的交互带过去：换人前正在进行的声称、公开猜测、各种选座
  （邀请加入、踢人投票、换座请求、私聊请求、处决 / 死亡标记、伪造魔典）以及说书人的判定弹窗、
  夜间答题框和工具面板都会静默收起；夜间唤醒链和玩家已经打开的技能选人面板照旧按新座位
  重新绑定，不会因为换人丢掉已选好的目标。
- 修复私聊「加入申请 / 邀请」在房间状态变化后变成无效弹窗的问题：A 想和 B 私聊，而 B 正在
  C 的房间里，C 收到的加入申请在 C 退出房间后点【是】或【否】都没有意义；现在只要房主离开
  房间、申请人或被点成员进出别的私聊、邀请人或被邀请人换了房间，待处理的加入申请 / 邀请
  会自动作废并通知双方，0.5 秒内生效，不再等 15 秒超时；这类自动作废不记 15 秒拒绝冷却。
- 修复提名阶段被提名者的反驳被直接跳过的问题：以前只要刚点过【结束发言】的那个人
  （提名者）的点击再落到同一颗按钮上，就会把下一位的发言整段跳掉；现在陈述阶段只认提名者、
  反驳阶段只认被提名者，并且每进入一段发言的前 1 秒不接受推进，连点或上一段遗留的计时
  都不会把反驳直接跳过去。
- 修复疯子·假能力相关改动引入的脚本编译错误（把 int 返回值直接当布尔条件使用），
  该错误会让整个自定义脚本不运行、进入游戏后所有按钮消失。

## 2026-11-09

### 界面与操作

- 日志面板新增说书人专用的【全部私聊】按钮：按发送顺序回看本局所有玩家的私聊内容
  （含公聊 / 私聊 / 夜晚等时段分隔标记），并按与私聊记录一致的宽度自动换行；
  配合上方【查看】下拉可只看某一名玩家参与的私聊（他说的和收到的都保留），
  选「所有玩家」则显示全部；该按钮对其他玩家完全隐藏，新局开始时记录自动清空。
- 更新星际 II 加载页正文：游戏帮助提示改为「点击屏幕底侧的【游戏帮助】」，
  「【角色能力表】」改为「【剧本角色表】」；原「更新」列表整体删除，
  改为「更新详情请进群查看 / 群号：1126086657」。
- 屏幕右上角新增常驻【菜单】按钮（对所有玩家可见，压在所有面板之上）：
  点它直接打开星际自带的 F10 菜单，可从中选择离开游戏、返回大厅或调整设置，
  解决部分玩家不知道用 F10 快捷键、找不到退出游戏入口的问题。
- 【发送给特定玩家】弹窗的【所有疯子】只在场上真的有疯子时出现：场上仅有失忆者时，
  不再连带显示这一项，只保留【所有恶魔】【所有爪牙】和【取消】。
- 说书人点击玩家后的角色标记面板在【身份阵营】下方新增【认知偏差】一栏：
  酒鬼、疯子、悟道者、提线木偶四个按钮互斥，点一下给该玩家打上对应 token，再点一次取消；
  当前剧本没有对应角色时不显示该按钮。只有镇民能打「是酒鬼」，只有恶魔能打「是疯子」，
  只有外来者能打「是悟道者」，只有善良角色能打「是提线木偶」，其余情况会提示原因。
- 认知偏差 token 的阵营限制同样作用于说书人手动打标记：在 token 面板直接给玩家打
  「是酒鬼 / 是疯子 / 是悟道者 / 是提线木偶」时，若该玩家当前标记的身份阵营不匹配，
  会提示并拒绝；撤掉 token 不受限制。
- 【菜单】按钮改到整个屏幕的最右上角，与顶部那排按钮同高，不再贴在魔典面板的右上角。
- 夜间几个「打死亡 token」的非唤醒位次改为说书人点选死亡目标：军团可点 0～2 名玩家、
  小怪宝从第二个夜晚起点 0～1 名玩家、造谣者点 1 名玩家，面板都带取消，
  点【取消】或 X 就是本次无人死亡；牙噶巴卜仍按提示由说书人手动打死亡 token，
  修补匠不再提醒。

### 角色与机制

- 赏金猎人首夜「设置调整」改为弹窗：说书人直接在魔典上点一名善良阵营玩家，
  把他转为邪恶，点邪恶阵营的座位会被拒绝并提示；圣洁之魂在场且邪恶人数已达上限时，
  这一步不再把任何人转为邪恶，只私聊告知说书人。逆臣、狐媚娘的入红结算同样受限。
- 帽匠死亡后的茶会新增换角色环节：拉完茶会后依次询问每名入会的邪恶玩家是否更换角色，
  选【否】保持不变；选【是】时恶魔只弹恶魔角色、爪牙只弹爪牙角色。
  爪牙不允许出现两个相同角色，已经死亡的爪牙也算重复，撞重名时会把这一位排到队尾，
  可以先让死亡的爪牙换掉，再把另一名爪牙变成他。
- 失忆者首夜的能力选择面板不再列出酒鬼、疯子、悟道者这类认知偏差角色，
  避免失忆者拿到「以为自己是别人」的能力后无法正常结算。
- 声称 / 猜测不再给假声称说书人提醒：造谣者、杂耍艺人、异教领袖的公开声称仍然照常公屏播报，
  但只有真正拥有对应能力（含哲学家、食人族、科学怪人、说书人赋予等借来的能力）的玩家声称时，
  才会在说书人私聊频道留提醒；没有能力的玩家（含假声称）不再产生私聊提醒，
  避免说书人靠私聊节奏分辨真假。
- 优化魔像与贞洁者的判定流程：场上没有无神论者时，贞洁者第一次被镇民提名改为自动处决提名者，
  不再弹说书人面板；场上既没有无神论者、也没有牙噶巴卜时，魔像提名的目标改为自动判定，
  登记不是恶魔就死亡、是恶魔则无事发生。两者都在 1～5 秒后自动结算，
  中毒 / 醉酒时仍按能力不生效处理，免死效果照常生效。
- 优化间谍与寡妇查看魔典：改为按「是否拥有对应能力」判定，不再只认魔典上写的身份。
  真间谍 / 真寡妇、麻脸巫婆造出来的、说书人换上去的，以及哲学家、食人族、科学怪人、
  嵌套或【赋予能力】借到间谍 / 寡妇能力的玩家，夜间都能正常被唤醒并查看说书人魔典，
  借到能力的人也会出现【使用技能】按钮，抄录后的【发送魔典】同样按能力开放。
  炼金术士仍按相克处理拿不到这两个能力；罂粟种植者、魔术师、落难少女、传教士等
  原有相克关系保持不变。
- 月之子改为自动结算：他死亡后公开声称到一名登记为非邪恶（善良）的玩家时，天亮由脚本
  自动给对方打上「死亡（月之子）」token 并正常公开，不再在夜序 78 给说书人
  「请手动打上死亡 token」的提醒。同时修复选人结果在进入夜晚、切换阶段时被清空，
  导致天亮不结算的问题。
- 诺-达鲺与店小二的初始标记时机改为游戏正式开始、进入首夜时结算：随机发牌 / 手动配板
  期间不再提前打上两侧「中毒（诺-达鲺）」和「熟客（店小二）/ 醉酒（店小二）」，
  避免配板阶段改身份后留下过期标记；首夜唤醒前仍会先算好诺-达鲺的毒，店小二挑醉酒时
  依旧会避开已中毒的座位。
- 调整开局标记时机：占卜师干扰项、半兽人「失足」、解谜大师「醉酒」，以及水手 / 弄臣 /
  茶艺师 / 酒保 / 暴风捕手 / 涡流的常驻标记，全部改为游戏正式开始、进入第一夜时立刻结算；
  随机发牌 / 手动配板 / 确认发放阶段不再提前打标。酒鬼、疯子、悟道者、提线木偶的
  认知偏差 token 仍在配板阶段打上，玩家拿到身份时就能看到自己的认知偏差。
- 炼金术士能力者（哲学家、食人族、失忆者、变脸师、小精灵、【赋予能力】等借到炼金术士能力的人）
  在面板里选出爪牙能力后，系统会在其私聊频道发送「【信息】你得知XX」，
  明确告知他获得的是哪一只爪牙的能力（真身炼金术士原有的告知保持不变）。
- 按相克关系，炼金术士无法获得提线木偶的能力：炼金术士（含借到炼金术士能力的玩家、
  科学怪人嵌套炼金术士）的爪牙能力选择面板里不再显示提线木偶，
  避免误选后出现「炼金术士拥有提线木偶能力」的错误状态。
- 工程师改为工程师本人选择：使用技能后由工程师自己选恶魔或爪牙，不再由说书人代选。
  选恶魔时挑 1 个恶魔角色，点选即立刻结算——该恶魔不在场则场上所有存活恶魔换成它，
  已在场则无事发生；选爪牙时挑 2 个不同爪牙角色后点【确定】提交，
  两个角色都在场无事发生，只有 1 个在场时直接把另一名爪牙换成不在场的那个，
  两个都不在场才由说书人对前两名存活爪牙指派谁变哪一个；场上仅 1 名爪牙时，
  由说书人在两个选中角色里二选一。无论结果如何工程师本人都不会收到改变成功的提示。

### Bug 修复

- 修复手动打「善良 / 邪恶」token 时阵营转变私聊漏发的问题：说书人先把异教领袖身上的
  「邪恶」token 撤掉、再打上「善良」token 时，撤掉那一步已经让阵营变回善良，
  后一步就被误判成「本来就认为自己是善良阵营」而不私聊玩家。现在打上或撤掉这两枚
  token 都会检查阵营是否真的改变，异教领袖转回善良等操作都会正常私聊告知当事人。
- 修复红唇女郎接位时错误变成小恶魔的问题：说书人在夜间给奥赫等恶魔手动打上
  「死亡（造谣者）」这类角色专属死因 token 时，现在会正确记住死掉的是哪一只恶魔，
  红唇女郎接位后变成同一只恶魔（奥赫），不再退回默认的小恶魔。
- 修复夜间换身份后的唤醒判定：理发师、麻脸巫婆、帽匠等把玩家换成新角色时，若新角色的
  夜序位次已经过去（含正好是当前这一步），该玩家当晚不再被唤醒；若还没到，则在本夜后续
  正常唤醒，即使他已经以旧身份行动过也会再醒一次。麻脸巫婆的「首个夜晚」记录改为在写入
  新身份之前生效，避免同一夜第二次改身份时按首夜顺序算错位次。
- 修复正式开局后反复重算配板阶段随机标记的问题：酒保、店小二在游戏进行中因身份变化再次
  成为该角色时，不再重新随机熟客 / 醉酒的位置，说书人手动调整过的标记也不会被定时覆盖；
  中途新出现的这两个角色改为私聊提醒说书人自行放置对应标记。
- 优化发起私聊的拒绝冷却归属：玩家 B 对正在他人私聊房间里的玩家 A 发起私聊、由房主拒绝后，
  15 秒重复申请冷却改为记在被点的玩家 A 身上，而不是记在房主身上；
  从私聊列表申请加入时仍按房主计算冷却。
- 修复「夜间不唤醒、不私聊」的夜序节点只提醒一次的问题：造谣者、修补匠、小怪宝、军团、
  牙噶巴卜等角色的「请手动打上死亡 token」提醒，原来整局只在第一次到达该位次时出现，
  之后每一夜都被跳过；现在按夜重置，只要该角色在场，每晚到达自己的夜序位次都会重新提醒。
  另外造谣者只有在当天真的公开声明过造谣时才会在这个位次提醒，没声明的夜晚不再凭空要求
  结算死亡。
- 修复月之子结算时不消耗弄臣一次免死的问题：月之子选到带「首次未死（弄臣）」的玩家时，
  这一次仍然不死，但弄臣的一次免死会正常用掉（撤掉「首次未死」、打上「失去能力（弄臣）」），
  不会一直免疫；带「无敌」token 的玩家仍按说书人手动标记处理，不消耗。
- 修复首夜固定信息弹窗不随唤醒关闭的问题：给疯子填写假爪牙、追问提线木偶、询问是否告诉
  疯子「书生在场」或「国王在场」的弹窗，原来点【唤醒下一个】或【手动唤醒】后会一直留在屏幕上，
  现在离开这一步时自动按【取消】收掉（本次不发送）。
- 修复赌徒选人限制与内置文案不一致的问题：赌徒原来在选目标、按【确认】两处都会拦下
  已死亡玩家（含当晚刚死、天亮才公布的目标），而角色百科写的是可以选择任何玩家，
  甚至可以是赌徒自己。现在这两处限制都已移除，赌徒可以正常选择死亡玩家进行猜测。

## 2026-11-08

### 界面与操作

- 右上角的【日志】【魔典】【剧本角色表】【游戏帮助】【笔记】改成开关式：面板已经打开时，
  再点同一个按钮就会把它收起来，不用再去面板里找关闭按钮。
- 【手动唤醒】从说书人魔典移入【说书人工具】面板，与【赋予能力】【使用技能】放在一起；
  仅夜间显示，点完自动收起面板，可直接点圆桌座位唤醒或收回唤醒，按钮仍会显示「唤醒中」。
- 屏蔽星际自带的「发送标记」：Alt + 左键点地面、或按住拖出上下左右方向箭头的提示标记
  不再显示，画面和小地图上的标记一起收掉，其他操作不受影响。
- 「发送标记」的提示音也一起静音了，Alt + 左键操作不再有任何声音；入夜那声提示音改用
  `Ping2`，不再依赖被静音的原生 ping 音效。
- 新增【提名阶段】结束倒计时：进入提名阶段时公聊报「【提名阶段】倒计时30秒」，之后 20 秒、
  10 秒各报一次，最后 10 秒每秒报一次；到 0 只在说书人私聊里提醒——有待处决玩家时提示去
  处理该玩家，没有待处决时提示直接进入夜晚。有人点【发起提名】后倒计时暂停，取消或本轮投票
  结束再继续；本轮投票未达标时接着剩余时间（不足 10 秒补到 10 秒），达标时不论之前剩多少
  都从 10 秒重新数。
- 优化【屏蔽】：屏蔽只隐藏对方在此之后新说的话，屏蔽之前对方在公聊里发过的内容仍保留在
  【日志 → 公聊记录】里可以回看；屏蔽期间对方说的话即使之后解除屏蔽也不再显示在日志里，
  解除屏蔽只恢复此后的新发言。
- 【屏蔽】不再影响私聊记录：屏蔽拆开两人共同私聊时只是结束会话，屏蔽之前双方发过的私聊
  全部保留在【日志 → 私聊记录】里可以回看，双方还会在私聊记录里收到一条说明，
  提示去【日志 → 私聊记录】查看这段历史。
- 移除说书人右下角的「不在场身份（疯子）」面板：现在统一用一块不在场身份面板，
  通过【发送给特定玩家】→【所有疯子】就能把同一组不在场身份同时发给恶魔和疯子，
  不再单独维护第二块面板及【随机 3 个（疯子）】【发送给疯子】按钮。
- 不在场身份面板右上角那个按钮改为按场上实际情况变化：游戏正式开始后才显示；场上没有
  疯子、告密者、失忆者时仍是一键【发送给所有恶魔】；场上有疯子时改为【发送给特定玩家】，
  弹窗里多出【所有疯子】；场上有告密者时多出【所有爪牙】；场上有失忆者时两项都出现。
  判断依据从「剧本可选池里有这个角色」改成「场上真的有这个角色」。
- 优化私聊发起体验：点一名正在别人私聊里的玩家想和他私聊时，加入申请仍然只发给房主，
  但被点的那名玩家本人也会收到「X 想与你私聊，加入申请已发给房主」的提醒，
  不再出现对方完全不知道有人在找他的情况；如果被点的人本身就是房主，仍只弹一次审批框。
- 左上角「进行中的私聊」不再响应鼠标滚轮：滚轮上下的横向移动去掉，改用左右按钮或拖动
  横向滚动条查看成员，其余滚轮操作不受影响。
- 结算阶段的给说书人打分改为锁定本局说书人：打分面板一弹出就记住当时的说书人，
  说书人此时退出游戏会立刻收起所有人的打分面板并提示「说书人已离开，本局评分取消。」，
  分数不会再记到自动接任的新说书人头上；面板弹出前说书人已经离开时也不再发打分面板。
- 身份标记 / 声称面板底部的【踢出玩家】按钮加宽，四字标题不再被边框截断。
- 【说书人工具】改成开关式：面板打开后再点一次【说书人工具】直接收起面板，不用再去
  面板里点【关闭】；正处在「点座位选收件人」「等待发送不在场身份」等状态时点它，
  仍按原来的取消逻辑提示并退出等待。
- 不在场身份面板右上角的【发送给特定玩家】也改成开关式：目标弹窗打开后再点一次这个
  按钮直接收起，不用再点弹窗里的【取消】；点弹窗里的具体目标照常发送并收起。
- 魔典上的【强制玩家发起提名】同样改成开关式：弹窗打开后再点一次按钮直接收起，
  不用再点弹窗里的【取消】；点【发起提名】照常结算。
- 魔典上方的【伪造魔典】也改成开关式：窗口打开后再点一次按钮直接收起；收起时连带把
  它下面的伪造身份网格、伪造 token 面板一起关掉，不留孤立弹窗。
- 魔典上的【声称/猜测】也改成开关式：面板打开后再点一次按钮直接收起，不用再去点弹窗里
  的关闭按钮；面板里的身份网格随面板一起关掉。
- 【声称/猜测】里点开的后续步骤也都能用同一个按钮取消：造谣者输入框、杂耍艺人的 5 组
  猜测（含其中的选身份网格）、全员追忆的【猜角色】、落难少女的【猜落难】、炼金术士的
  【猜间谍/寡妇】（连说书人那边正在替他挑借来的爪牙一起收起），以及猎手 / 精神病患者 /
  月之子 / 呆瓜 / 猜书生 / 猜醉酒点头像的阶段，再点一次按钮即取消。维齐尔、哥布林、
  异教领袖点击就公开播报，发出后不可撤回。
- 选板页的【添加传奇角色】同样改成开关式：面板打开后再点一次按钮直接收起，不用再点
  面板里的【关闭】。
- 【自定义文本】【玩家号 + 身份】【发送互认】【赋予能力】【使用技能】【手动唤醒】
  都是点完就收起面板、进入等待状态，此时再点一次【说书人工具】会取消这次操作并给出
  「已取消，没有发给任何人」等提示，不会重新打开工具面板；【快捷发送互认】是立即发送，
  没有等待状态。
- 【善良】/【邪恶】两枚 token 互为相克：同一个玩家身上只能留其中一枚，打上其中一枚时
  自动顶掉另一枚；真魔典、伪造魔典和玩家自己魔典上的标记都按这条处理，阵营因此改变时
  仍会私聊提醒该玩家「你现在是善良 / 邪恶阵营」。
- 右下角不在场身份面板的【发送】在游戏正式开始前隐藏，准备阶段只能先点【随机 3 个】或
  逐个选 3 个身份，正式开始后按钮才出现；点它也不会误触发发送。
- 【唤醒下一个】的连点冷却从 3 秒缩短为 1 秒：正常顺着夜序往下点几乎不用等，
  只挡住手抖连点导致刚唤醒的人被立刻收回、直接跳到下一位。
- 【强制玩家发起提名】的用法提示改到点开按钮时就发：弹窗刚弹出即在说书人私聊里说明
  目标1 / 目标2 分别该选谁、点【发起提名】后的效果；点【取消】或 X 只提示「已取消」。
- 【手动唤醒】不再让按钮一直停在「唤醒中」：点【手动唤醒】后只需再点一次座位，选完立即
  释放等待状态。当时没人醒着就直接唤醒该座位，并把【唤醒下一个】临时改成【结束手动唤醒】，
  点它即可收回这次手动唤醒；当时已有玩家正在行动，则把这次手动唤醒排到下一个唤醒顺序，
  收掉当前玩家后下一次点【唤醒下一个】先唤醒他。插入结算的手动唤醒不会把按钮改成
  【结束手动唤醒】；本夜所有玩家均已行动完毕时，主按钮文字变为【已行动完毕】。
- 修复本夜已全部行动完毕（按钮显示【已行动完毕】）时再手动唤醒并点【结束手动唤醒】，
  主按钮会错误退回【唤醒下一个】：现在收回这次手动唤醒后仍显示【已行动完毕】。
- 跨阶段统一强制收尾：游戏正式开始、取消正式开始、切板子、公聊 ↔ 私聊切换、进入提名阶段、
  进入夜晚、进入白天、重新开始时，自动收起全场所有正在弹出的面板和正在进行的选择状态，
  包括「发起私聊正在点座位」「加入私聊 / 邀请加入正在点座位」「换座位正在点座位」「踢人 /
  屏蔽正在点座位」、处决与死亡标记选人、换说书人、发送特定信息、赋予能力、使用技能、手动唤醒、
  不在场身份、互认、伪造魔典选目标，以及夜间唤醒链上的全部答题框和角色专用选人面板；
  尚未选完的目标一律按未发动处理，回到新阶段时不会残留上一阶段的人员或身份选择。
- 精简地图加载页正文：删掉底部的「更新：」历史版本列表，只保留玩法提示
  （点【游戏帮助】、看【角色能力表】、输入 -laugh）。
- 加载页正文措辞调整：「【角色能力表】」改为「【剧本角色表】」，
  「点击右侧的【游戏帮助】」改为「点击屏幕底侧的【游戏帮助】」。
- 说书人魔典按钮【随机发牌】改名为【随机配板】；【手动配板】面板里的【随机发放】
  改名为【随机选择】，正式开始前的「还有座位没发牌」提示同步改为提示【随机配板】。
- 【结束手动唤醒】点完就恢复成原来的按钮文字（【唤醒下一个】/【开始唤醒】），
  不会一直停在「结束手动唤醒」；夜间自由阶段点这个按钮也能正常结束本次手动唤醒。
- 踢出说书人不再出现两条离场播报：只保留「【踢出】说书人 已被投票踢出游戏。」，
  交接给其他玩家时不再补播「离开了小镇」，也不会被随后的退出检测再播一遍；
  同时说书人离开不再打蓝色死亡标记，只做自动交接，座位保持原样。
- 开局前踢出玩家也不再播两条：只显示「【踢出】X 已被投票踢出游戏。」，座位仍按退出
  流程直接删掉，不再补播「离开了小镇」；开局后踢出玩家本来就只有踢出这一条，
  蓝叉、座位保留到结算和存活判定的处理都不变。

### 角色与机制

- 【祖母】不再在夜间顺序里出现「非唤醒 · 请手动打上死亡 token」的提醒：孙子被恶魔杀死时
  由系统自动判定并给祖母打上死亡标记，说书人不需要再手动操作这一步。
- 【哨兵】不再依赖说书人手动选配比：只要他被加进本局，每次随机发牌都会随机掷出
  「外来者 -1 / 不变 / +1」其中一种，结果会私聊告诉说书人；无论掷到哪一档，外来者数量
  仍然被限制在 1-4 名，镇民也不会被压到 0 名，放不下时按「不变」处理。手动配板的名额表
  同样按这一局掷到的方向计算，外来者同样限制在 1-4 名。
- 【圣洁之魂】真正生效：只要他被加进本局，游戏过程中全场邪恶玩家总数（无论生死）
  最多只能比开局设置的邪恶人数多一名；名额用完后，新的玩家无法再加入邪恶阵营——
  莽夫、狐媚娘、食人魔、异教领袖、逆臣、方古转化和召唤师召唤恶魔都会被拦下并私聊
  说明结果，说书人在魔典上手动打【邪恶】token 也会被拒绝并提示「邪恶玩家已达上限」。
- 【巡山人】在场时，随机发牌一定保证场上有【落难少女】：大概率把随机一名外来者换成
  落难少女（外来者数量不变）；小概率改为把一名「无主动能力 / 一次性能力」的镇民转成
  外来者落难少女（外来者 +1、镇民 -1）。没有可换的外来者时直接走镇民这条路，保证不会
  出现「有巡山人却没有落难少女」。酒鬼、疯子也可以被换，换走时会自动去掉他们身上的
  「是酒鬼」/「是疯子」token，不会出现「落难少女带着酒鬼/疯子标记」；悟道者这类认知覆盖
  座位不参与替换。换完会私聊告诉说书人落难少女在哪个座位、配比怎么变。
- 【诺-达鲺】的「中毒（诺-达鲺）」标记改为在随机配板 / 随机发牌一落到座位时就直接打上，
  不用再等说书人点【确认发放】之后才出现；两侧中毒位置变化时仍会私聊告诉说书人。
- 【店小二】配板时挑「醉酒（店小二）」目标会优先避开已经中毒或醉酒的玩家
  （例如诺-达鲺两侧刚被打上中毒的镇民）；只有场上的候选全都被影响时，才照旧按
  一次性能力者 > 夜间能力者 > 持续信息位的顺序挑。

### Bug 修复

- 修复旅店老板 / 水手选完两名玩家后弹出的「谁醉酒」二选一框不会自动消失的问题：
  说书人没答就点【唤醒下一个】或【进入白天】时，这个框会一直挂在屏幕上，
  下一位的答题框还会叠在它上面。现在收回这次唤醒或进入白天时按「不选 = 这次谁也不醉」
  静默收起，并清掉这次的选择记录，不会再留一个点不动的框。
- 修复【异教领袖】教派投票期间直接点【进入夜晚】会导致投票卡死、之后整个白天都看不到
  【进入提名环节】的问题：入夜时自动作废这一轮教派投票并恢复界面，第二天可以正常开提名。
- 【引路人】的回答改成和卖花女孩同一口径：玩家收到的是【信息】你得知「是」/「否」，
  是蓝色、否红色，不再显示成带句号且没有颜色的旧样式。
- 修复剧本里有书生（例如板子 14「成双成对」）但本局没发到书生时，首夜仍会给所有真恶魔发
  「书生在场」假信息的问题：现在只有书生真的在场（真身或借来的能力）才会让恶魔得知；
  没发到书生时，只要场上有疯子，说书人仍可以选择是否把「书生在场」告诉疯子。
- 修复通过哲学家、食人族、炼金术士或说书人【赋予能力】拿到旅店老板能力的人死亡 / 离场后，
  他放下的「醉酒」标记仍留在被选玩家身上的问题：现在按这次醉酒的实际施加者收掉，
  不再只认旅店老板本人的真身。
- 修复食人族吃下当天被处决的教授后，当晚【唤醒下一名玩家】不会自动唤醒他的问题：
  教授只在「其他夜」顺序表里有位置，之前把获得能力的当晚一律当成首夜，导致夜序算出 0；
  现在首夜顺序为空的能力会自动回退到正常夜序。
- 食人族吃到疯子改为只做认知提醒：处决时仍由说书人从恶魔里挑一只，但只会私聊告诉食人族
  「你现在把自己当成邪恶阵营的恶魔X」，不再改他的魔典身份、不打「是疯子」/「是食人族」标记、
  不进入疯子夜序、不产生假刀，夜里也不再弹「选择他获得的能力」面板。
- 修复首次进入游戏或随机发牌导致座位变化时，公聊误播所有玩家「离开了小镇」、说书人还会被
  连续交接的问题：在场判定改为「曾经确认在场过的玩家再次消失才算离开」，进图头几拍和发牌
  重排座位的瞬间不再把还没加载完的真人当成已退出。
- 修复换座位 / 换说书人后【发送魔典】按钮显隐不刷新的问题：按钮状态还停留在换位前，
  新说书人（尤其是原本没抄录过魔典的间谍 / 寡妇）拿不到按钮，旧说书人却一直挂着；
  换位收尾现在按新座位重算，说书人始终可见，间谍 / 寡妇按是否抄录过真魔典显示。
- 修复进图后所有按钮都不显示的问题：【说书人工具】【强制发起提名】和不在场身份面板
  【发送给特定玩家】三处「再点一次收起面板」的判断，面板可见性只传了对话框、漏了玩家参数，
  脚本编译不通过导致整个自定义脚本不运行、所有界面都没建出来；补齐玩家参数后恢复。
  同时补上【传奇 / 奇遇角色】面板和【伪造魔典】的同类漏参，避免再次出现进图后全部界面消失。
- 修复手动唤醒一名玩家（例如贵族）后点【结束手动唤醒】，再点【唤醒下一个】时这个玩家
  又被自动夜序唤醒一次的问题：结束手动唤醒只是收回面板，这次行动仍算「今晚已行动」，
  不再清掉该标记。
- 修复唤醒阶段排队插入一次手动唤醒（例如教授）后，再点【唤醒下一个】不会收回这名玩家、
  他一直是唤醒状态的问题：这时再点【手动唤醒】选他会变成「取消唤醒」，说书人看到
  「夜间收回他的技能」。排队插入的手动唤醒现在和自动唤醒一样，在下一次
  【唤醒下一个】开头被收回。
- 修复点击【取消正式开始】后，说书人魔典上仍留着【开始唤醒】【说书人工具】【胜负】
  【声称/猜测】等只有正式开始后才出现的按钮的问题：取消时把昼夜标记一并归零（夜里取消
  也按准备阶段处理，按钮和光照都回到开局前），并重新刷新这几组按钮。
- 修复杂耍艺人在提名阶段前填写的公开猜测在进入提名阶段时被清空的问题：阶段切换只收起
  面板，保留每位玩家已经填好的座位与身份草稿；提交、主动取消、入夜和开新局时仍会正常清理。
- 修复已有爪牙公开猜错落难少女后，下一天另一名爪牙再猜中仍会错误判定邪恶获胜的问题：
  「已猜错」改为整局保持，只在重新发牌 / 开新局时重置。

## 2026-11-07

### 界面与操作

- 【赋予能力】从说书人魔典左侧移入【说书人工具】面板：点【说书人工具】后可在面板里
  直接打开赋予能力，与【使用技能】等入口放在一起；赋予 / 回收 / 醉酒等结算流程不变，
  魔典左侧原位置由【说书人工具】按钮占用。
- 换座位请求弹窗不再逐字显示：请求人名字填进去后立即整段出现，不用再等「打印机」式
  一个字一个字打出来。
- 底部新增【踢出玩家】按钮，并且只在两个面板出现：身份标记面板和声称 / 猜测面板
  （含死后声称），其他用到身份网格的窗口一律不显示。该按钮所有人可用（包括说书人）：
  在身份标记面板里点它，对正在查看的这名玩家发起已有的投票踢人；在声称 / 猜测面板里
  点它，则进入原来的「点一个座位发起踢出投票」流程，说书人自己也能用这条路径发起
  「投票踢出说书人」。所有人共用一个冷却，任意一人用掉后 1 分钟内谁都不能再点，
  冷却中点按会提示还需多少秒。
- 【屏蔽】按钮同步加入声称 / 猜测面板（含死后声称），所有人可见；在这里点它不直接
  切换关系，而是进入原来的「点一个座位进行屏蔽 / 解除屏蔽」流程，屏蔽本身的限制
  （说书人不能屏蔽/被屏蔽、每人 5 秒冷却、不能屏蔽自己等）保持不变。
- 修复身份标记面板的【屏蔽】显示与点击错位：判断「自己 / 别人」以及按钮文字此前按逻辑格
  号直接比较，换座位后会在自己的面板上冒出【屏蔽】、在别人的面板上却看不到；现在统一按
  该格实际坐着的玩家判断。点击【屏蔽】也恢复为直接屏蔽 / 解除屏蔽正在查看的这名玩家，
  不再二次要求选人；只有在声称 / 猜测这类没有具体目标的网格里才进入选座位流程。
- 新增【伪造魔典】：剧本包含间谍或寡妇时，说书人魔典按钮上方出现【伪造魔典】入口，
  点击后居中打开一份伪造魔典，可随意修改 12 个座位的身份标记和 token 标记，
  数据与真实魔典、真实对局完全隔离；点【关闭伪造魔典】即保存，本局内保留。
- 中毒或醉酒的间谍、寡妇查看说书人魔典时，说书人现在会收到弹窗，可自行选择给对方看
  真实魔典还是伪造魔典（右上角 X 为不展示）；所选内容看完后仍按原有流程处理，
  能力失效时不额外发放抄录或下毒结果。
- 不在场身份面板的 3 个身份槽位（含首夜手选不在场善良角色）打开角色标记网格时，
  底部不再显示【屏蔽 / 解除屏蔽】按钮；该按钮只在点玩家座位修改身份标记时出现。
- 【疯子】首夜填写假爪牙的弹窗标题不再固定写「爪牙1~4」，改为按当前剧本实际可填的
  框数显示（默认 2 个，剧本含堤丰之首或魔术师各 +1，最多 4 个）；说书人私聊里的提示
  同步改成实际的爪牙数量，避免标题与画面上露出的输入框数量不一致。
- 【待处决】标记改为动态跟随全场被投票数最高、且票数达标的唯一玩家（说书人格也计算在内），
  票数变化后自动移到新的最高票座位；两名玩家并列最高票时不再显示标记，
  说书人投票日志里会写明「并列最高票，未标记待处决」。
- 公聊 / 私聊换行改为按渲染可见宽度计算（中文全角算 2、半角算 1，颜色和样式标签不占宽）：
  首行容量按各自窗口内容区宽度减去名字和座位号前缀，能单行就不换行；需要换行时优先在
  不超过容量的最后一个中英文标点后断开（标点留行尾、不留在行首），没有标点时逐字符累加，
  并尽量不拆开英文单词和数字。续行不再重复名字前缀，改为按前缀宽度缩进对齐，
  中英文混排和长英文名都不会再提前断行或超出窗口。
- 大厅「队伍1」（地图里就是「说书人」队）里的玩家，现在会在首次进入游戏时被强制设为
  说书人，不再只看玩家 1 的槽位有没有人；判定只在进入地图时执行一次，之后玩家与说书人
  换座位、点【重新开始】都不会再次改动说书人。
- 继续收掉原生界面残留：右上角【盟友】入口和资源交易入口（连同它们打开的两个对话框）
  已经隐藏；右下角那个随点击变化、平时显示 0 的 APM 数值也一并藏掉。
- 角色详情页第九节改为按「被查看的角色」显示，不再看查看者自己的阵营：所有玩家点善良角色
  都看到【伪装成X】，点邪恶角色都看到【对抗X】。该节只在从剧本角色表 / 角色能力表点进来看
  某个角色时出现；从【我的角色】【游戏帮助】打开自己那份页面时一律不显示。

### 角色与机制

- 【随机发牌】恶魔位与爪牙位改用同一张场次权重表：总场数 < 5 为 1；5..9 为 5；
  10..15 为 10；16..20 为 15；> 20 为 20；上一场不是邪恶的玩家再 ×1.5 作为软换边。
- 【精神病患者】处决猜拳不再依赖「需要猜拳」token：该 token 已从标记面板移除，
  发牌和游戏中途改成 / 变离精神病患者时也不再自动打标或撤标。
- 【精神病患者】猜拳触发改为按能力层判断：哲学家、食人族、炼金术士、科学怪人借到
  或说书人赋予的精神病患者能力，被提名处决时同样进入猜拳；中毒、醉酒或能力来源
  离场时不猜拳，直接走正常处决。
- 角色详情页扩展为钟楼百科的九个章节：背景故事、角色能力、角色简介、范例、运作方式、
  提示标记、规则细节、提示与技巧、第九节，覆盖 159 个角色（钟楼百科现有全部具名词条）。
  说书人打开任意角色详情页可看到全部章节；普通玩家只看得到【角色能力】【角色简介】
  【规则细节】三段，其余章节对玩家隐藏。
- 百科第九节按玩家阵营分流：【对抗XX】给善良阵营玩家看，【伪装成XX】给邪恶阵营
  （爪牙 / 恶魔）玩家看，说书人两节都看。本轮补齐此前缺失的 89 个角色【伪装成XX】
  章节，加上已有的 42 个【对抗XX】，两个阵营的玩家都能看到对应内容。
- 角色能力表（剧本角色表）每行显示的能力句改为直接读取百科能力原文，与详情页保持一致。
- 私货商人（130）仍按说书人自定义文本实时生成，不套用百科正文；失忆占位身份（143..146）
  保持原有占位说明。
- 百科本身没有【规则细节】章节的 40 个角色（小恶魔、刺客、水手、赌徒、造谣者、茶艺师、
  弄臣、修补匠、月之子、珀、筑梦师、神谕者、女裁缝、畸形秀演员、心上人、呆瓜、女巫、
  诺-达鲺、渔夫、灵言师、哨兵、圣洁之魂、将军、巫师、半兽人、唱诗男孩、暴风捕手、
  修行者、郎中、变脸师、混沌、骑士、女祭司、杂技演员、奥赫、鹰身女妖、事务官、限、
  熊孩子、酒保）玩家侧只显示【角色能力】【角色简介】；百科没有第九节的角色
  两档玩家侧都不额外显示，说书人侧也不显示该章节，不自行编造内容。
- 【异教领袖（106）】改为夜间被动结算：到他自己的夜序位次时不再唤醒、也不私聊他，
  而是给说书人弹窗，让说书人选择把他变成左邻或右邻存活玩家的阵营；相邻检测跳过尸体，
  只看活人（连续死亡时顺延到最近的一名存活玩家），左右都没有活人则当晚不改变阵营。
  右侧 X = 当晚不改变；天亮仍未作答同样按不改变处理。每名异教领袖每夜只弹一次，
  能力失效（中毒 / 醉酒 / 失去能力）时不弹窗。麻脸巫婆创造出来的邪恶异教领袖、
  以及恶魔通过科学怪人借到的异教领袖能力，仍不能因此变成善良阵营。

### Bug 修复

- 修复换局（【取消正式开始】/ 结算页【重新开始】）后玩家仍挂着上一局三个不在场身份的问题：
  换局复位时把两块「不在场身份」面板对全场收起，清掉每人收到的最新一组和「收到过」记录，
  再只给说书人重开空面板；玩家要等说书人下一次发送后才会再看到，同一人重复发送始终只保留最新一份。
- 修复说书人与其他玩家换座位后，新说书人右下角没有「不在场身份」面板的问题：换位收尾时
  先把两块面板一起收掉再重发给当前说书人，并在函数末尾统一重开一次父对话框。
- 修复「不在场身份（疯子）」那块面板从来不对说书人显示的问题：它的父对话框以前只在发给
  疯子本人时打开，说书人这边三个身份槽和【随机 3 个（疯子）】【发送给疯子】虽然被设为可见，
  父对话框不可见时也不会渲染。现在开局、换座位、换说书人和选完板子后都会一起放回来。
- 【珀】前置询问点【否】时会正常选择憋刀并进入下一夜三目标状态，不再被“恶魔目标不可取消”
  校验拦截并重复弹出错误提示。
- 【典狱长】新增「死亡（典狱长）」token；因判罚结算死亡的玩家会记录该死因。上一批无人死于处决时，
  说书人会收到独立的「技能目标」弹窗并直接点选一名判罚玩家，该操作不会改写本夜新选择的判罚目标。
- 【小怪宝 / 军团】到达各自非唤醒行动位次时会弹出死亡目标面板：小怪宝选择一名玩家，
  军团可点选任意数量玩家；确认后分别打上「死亡（小怪宝）」或「死亡（军团）」。
- 【小怪宝】首夜正式开始后会立即自动打开恶人频道；照看者的夜序改为按实际照看关系识别，
  全员追忆等没有玩家真实持有角色 112 的剧本也会正常显示小怪宝行动。
- 修复【伪造魔典】入口跑到选板页的问题：点【切换板子】打开选择剧本页面时，
  伪造魔典入口和伪造魔典窗口会随魔典一起收起；选定新剧本后才按该剧本是否包含
  间谍 / 寡妇重新显示。
- 修复食人魔（148）【背景故事】丢失的问题：百科原文里的动作描写被当成标签清掉，
  详情页只剩「「 ' 」」三行；改为用全角尖括号还原「<咽口水>」「<咧嘴笑>」
  「</咽口水>」，不再被界面当成标记解析。
- 修复私货商人（130）详情页只剩标题和空白的问题：同步自定义规则的循环漏了闭合
  花括号，导致后续整段角色文本被重复执行、130 的能力正文和【角色简介】没有写回
  详情页。现在按百科原文重新折行写入，并保留全员追忆下的占位说明分支。
- 修复华灯初上 / 山雨欲来角色（115..163）的详情页被旧三段文本覆盖的问题：
  删除了私货商人同步函数里重复的旧版重建块，这些角色只保留九章节详情页，
  说书人看全部章节、玩家看【角色能力】【角色简介】【规则细节】不再被降级。
- 修复玩家夜间收到的「你得知…」消息没有加「」的问题：判断前缀时误用了 0 起始下标，
  实际字符串查找命中首字符返回 1，导致整段包装逻辑从未生效。现在「你得知是 / 否」
  显示为「你得知「是」」「你得知「否」」（仍是蓝 / 红），数字、座位与角色等结果
  统一显示为「你得知「…」」；「【信息】」标签也不会再重复叠两层。
- 解谜大师（109）的错误信息不再带「谁是恶魔」字样，也不再自动把 1~12 转成
  「N 是恶魔」：说书人填什么就原样发什么。猜中时也只发恶魔的座位号，
  两种情况玩家看到的都是「你得知「…」」。说书人侧的填写提示同步改为
  「填一条错误信息给他」。
- 修复强制关闭客户端、网络掉线、被星际原生投票踢出时座位直接消失的问题：
  这三种情况人已经不在「在场玩家」里，但玩家状态不一定变成「已离开」，
  原来的判断漏掉后座位被当成空位删掉。现在统一按「这名玩家还在不在游戏里」判断，
  和主动退出一样保留座位、播报「离开了小镇」并打蓝叉，结算页点【重新开始】后才移除。
- 修复换座位后可能看到「换到自己原来座位上那个人」身份的问题：说书人还在微调、
  没点【确认发放】时，换位的行列对调会把别人已经指派好的身份搬到自己的魔典上。
  现在换位前先记下谁本来就看得见自己的身份，换完只给这些人重写自己那一格，
  原本空白的人整行清空，不会再提前露出别人的身份；换说书人走同一套收尾。

## 2026-11-06

### 界面与操作

- 随机发牌不再把上一次的发牌提示留在说书人私聊窗：重复点【随机发牌】（或随机配板）时，
  会先清掉上一次写入的说书人私聊提示（配比、认知覆盖、堤丰之首、提线木偶、召唤师、
  限、不在场身份、酒保、店小二等设置说明），只保留本次发牌产生的内容。
- 屏蔽入口放在「修改角色标记」弹窗底部：点对方座位 → 身份面板底部有个【屏蔽】按钮
  （已屏蔽时文字变成【解除屏蔽】；说书人、自己、说书人格上不显示）。点一下直接完成
  屏蔽 / 解除屏蔽并关闭弹窗。屏蔽成功时会在自己的魔典上给对方挂一枚「屏蔽」token
  （说书人不能手动 toggle，解除屏蔽 / 新一局 / 结算时自动清除）。屏蔽后会自动拒绝
  对方发起的私聊、加入私聊和邀请加入请求，对方会收到被屏蔽的提示，自己也不再收到对方
  在公聊里的发言和公聊字幕；屏蔽与解除都会在公聊里播报。
- 屏蔽后自动拆开共同私聊：屏蔽生效的瞬间，如果两人还在同一条私聊里，双方都会被移出
  这条私聊（其余成员继续留在房里；只剩一人时按【退出私聊】同一口径自动结束；被移出的是
  房主时，由剩余非说书人成员中玩家号最小者继承房主）。两人都会收到「因屏蔽关系，
  你与对方的共同私聊已结束」的提示，房内其他成员也会看到两人退出的说明。
- 屏蔽关系不跨局：进入新一局时自动重置，胜负结算时自动解除所有玩家的屏蔽，复盘阶段
  所有人都能看到全部发言。
- 屏蔽只在玩家之间生效：说书人不能用【屏蔽】，玩家也不能在魔典上把说书人格选为屏蔽对象。
- 【我的角色】只在说书人点过【确认发放】之后才显示自己的角色；说书人配板、随机配板、
  手动改身份等准备阶段打开游戏帮助，只提示「（说书人尚未发放身份）」，不再提前暴露身份。
  游戏正式开始后不受影响。
- 新增防刷屏机制：同一名玩家两次【声称】之间至少间隔 15 秒，倒计时以这条声称被公开
  播报到公聊的那一刻开始计算（打开面板或输入内容不计时）；声称面板里的「猜解谜」
  改名为「猜醉酒」，只有猜书生、猜醉酒和全员追忆（第 13 号板子）专属的猜角色算「猜测」、
  不占冷却，其他剧本不会出现猜角色入口，猜落难、戏法师等其余入口一律并入声称的
  15 秒间隔。【快进到提名 / 取消快进】按钮同一名玩家内置 5 秒冷却（投票和取消共用）；
  【屏蔽 / 解除屏蔽】同一名玩家内置 5 秒冷却，换目标或先屏蔽再解除同样要等 5 秒。
- 公聊频道新增刷屏检测：白天或黑夜在公聊频道 5 秒内连发 5 条即视为刷屏，
  自动禁言 15 秒，禁言期间发送的公聊不会发出去；私聊频道和提名阶段的发言不参与检测。
  冷却与禁言在进入新一局时全部清零。
- 选板页在每张剧本下方新增两行红色难度文字：「玩家难度：」与「说书人难度：」，
  按 1～5 颗星显示；自定义剧本入口不显示难度。
- 新增【规则百科】：游戏帮助面板底部新增入口，把钟楼 wiki 的规则概要、重要细节、
  术语汇总、给说书人的建议、规则解释、相克规则、可以但不建议、夜晚行动顺序一览、
  隐性规则、规则调整提前公示十个页面搬进游戏。面板左侧切换分类，右侧用滚轮翻阅，
  所有玩家随时可查；【规则解释】可直接念给第一次玩的新玩家听。
- 【添加传奇角色】按钮和弹窗改为最后创建，弹窗现在盖在魔典、日志和帮助面板之上，
  不再被魔典遮住。
- 换座位请求框从魔典底部下方的无背景小条改成屏幕正中的醒目弹窗：带底框、标题、
  「XXX 想与你交换座位」正文和 15 秒自动拒绝说明，【同意】/【拒绝】按钮同步放大。
- 【不在场身份】面板高度保持原样，原【发送给所有恶魔】按钮按当前剧本自动变形：剧本里
  没有告密者也没有疯子时仍是一键发给所有恶魔；剧本包含告密者或疯子时，按钮文案改为
  【发送给特定玩家】，点击后在屏幕正中弹出选择窗，按条件列出【所有恶魔】【所有爪牙】
  （有告密者时）【所有疯子】（有疯子时）以及【取消】，有几个条件就出现几个按钮。
  三种发送都把面板上已选的 3 个身份统一发送，不逐人重新随机；发给爪牙时排除提线木偶，
  发给疯子时同时包含真疯子与借了疯子能力的哲学家。
- 【添加传奇 / 奇遇角色】弹窗的按钮只显示两种状态：未添加的显示【未添加】，已添加的显示
  【已添加】，点一下仍然在两种状态之间切换。
- 游戏正式开始前，玩家不能再修改任何座位的角色标记和 token：点身份面板提示
  「游戏正式开始前不能修改角色标记。」，点 token 面板或圆桌上的 token 提示
  「游戏正式开始前不能修改标记。」；说书人不受影响，正式开始后恢复原有规则。
- 说书人不能再给自己的格子标记角色（点说书人格只提示改用新入口）；原来「给自己标记角色后
  出现的【使用技能】按钮」一并取消。【发送特定信息】面板新增【使用技能】：夜间点击后先选
  一个本剧本存在的角色，再像玩家一样正常走该角色的夜间行动（技能面板、信息面板、私聊、
  token 全部照常）；白天点击只提示「只能在夜间使用」，选中夜间没有行动的角色提示
  「该角色夜间没有行动能力」。祖母、店小二、调查员这类由说书人给信息的角色，信息也照常
  发给说书人自己接收；天亮和开新局自动清掉这次临时扮演的角色。选择角色的弹窗只保留
  右上角 X 关闭，底部不再显示【取消】按钮。
- 【发送特定信息】按钮改名为【说书人工具】，面板标题同步改名；面板内原有三种发送特定信息
  方式、快捷发送互认、使用技能全部不变。相关提示文字（说书人格不能标记角色、发送成功回执、
  不在场身份取消提示）一并改为新名称。
- 【场次统计】新增「积分」一列，按账号累计：每正常完成一局，胜方阵营的每名玩家 +100 分、
  败方阵营 +50 分；说书人按每名玩家结局面板的打分累计（1 星 +10、2 星 +15、3 星 +20、
  4 星 +25、5 星 +30），每名玩家每局只计一次。
- 【场次统计】列表改为从上往下按总场次从高到低排列，场次相同按玩家号从小到大排列
  （空座位仍保留一行，排到列表末尾）。
- 游戏正式开始之前，说书人魔典面板上的【处决标记】【死亡标记】按钮隐藏；正式开始后恢复显示。
- 【取消正式开始】（含结算页【重新开始】）等同回到刚进游戏：玩家们和说书人的魔典一起
  清空，全部身份标记、token、红叉、待公布状态、复盘快照和死亡标记一并归零，死亡玩家随之
  回到存活，说书人若正停在【处决中 / 死亡中】也会退出并还原按钮文字，不会把上一把的状态
  带进下一局。
- 【取消正式开始】【切换板子】以及倒计时中撤销开始时，玩家和说书人还开着的夜间唤醒弹窗
  全部静默关闭：玩家技能面板、身份网格，说书人的信息答题框、贵族、工程师、农夫、多重能力、
  街头风琴手、修行者、赌徒、饕餮等面板一起收起，不结算、不发送消息。
- 【唤醒下一个】内置 3 秒冷却：每按一次后按钮要等 3 秒才能再按，期间连点只提示还需多少秒，
  不再把刚唤醒的玩家立刻收回、直接跳到下一位；冷却在进入白天和开新局时归零。

### 角色与机制

- 【疯子】给疯子发假爪牙信息的弹窗改为按当前剧本可填上限显示输入框：默认 2 个，
  剧本包含堤丰之首或魔术师时各 +1（无论是否在场），最多 4 个；多出来的框直接隐藏并居中排版。
- 【疯子·提线木偶】追问「是否再告诉疯子一名提线木偶」改为只在填写的爪牙数正好等于
  当前剧本上限 -1 时才弹（例如上限 2 个、填了 1 个），并且剧本本身含提线木偶；
  其余情况直接跳过，不再弹空的选择窗。
- 【疯子·提线木偶】填写的提线木偶座位不能和刚发给疯子的爪牙座位重复；重复时提醒
  说书人并留在弹窗里重新填写，不会发送。
- 【军团·随机发牌】抽到军团（94）时军团数量上限改为 7 名，善良角色 = 总人数 - 军团数：
  12 人局固定 7 名军团 + 5 名善良，不再出现 8~9 名军团的极端配比；善良角色里的外来者
  数量最多 1 名（0 或 1），可以整场没有外来者。
- 【军团·随机发牌】抽到军团时，如果剧本里有赏金猎人（90）、酒鬼（14）、疯子（38），
  这三名善良角色的抽取概率降到约 1/4，降低军团局出现不适配善良角色的概率；
  剧本里只剩这几名候选时仍会正常发牌。
- 【全员追忆】正式开始前玩家自己那份魔典按阵营固定映射为「失忆的镇民 / 失忆的外来者 /
  失忆的爪牙 / 失忆的恶魔」；进入第 1 夜（正式开始）后，理发师、麻脸巫婆、说书人手动改、
  方古击杀等一切身份转变都直接让玩家魔典显示真实新身份，私聊按阵营变化决定是否带
  「善良的 / 邪恶的」前缀（阵营不变只报角色名）。麻脸巫婆的认知覆盖（疯子以为自己是那只恶魔、
  悟道者以为自己是那个外来者、酒鬼以为自己是那个镇民）在正式开始前被占位卡遮住，
  正式开始后直接显示认知覆盖角色名。真值行、夜间唤醒与角色能力始终按说书人魔典结算。
- 【失忆者】只要在当前剧本里，无论是否在场，玩家的 token 标记面板都开放全部 token；
  失忆者通过能力层借用其他角色能力后，相关自动 token（送葬者 / 食人族的「死于今日」、
  僵怖、教父、数学家、女裁缝 / 城镇公告员的标记等）改为按能力持有者正常打点。
- 【随机发牌】的恶魔 / 爪牙座位改为按总场数加权随机：多人同为 10 场以上（爪牙为 5 场以上）
  时不再永远落在场次最高的同几个人身上，反复点【随机发牌】会轮流变化；
  上一场已经邪恶的玩家权重降到 1/3，5 场以下的萌新权重最低，仍尽量不拿邪恶角色。
- 新增镇民「信息/能力分类」数据表：一次性信息者（20 个）、持续信息位（18 个）、夜间能力者（20 个）、
  死亡能力者（3 个）、白天能力者（5 个）、无主动能力者（13 个），79 个镇民全部归类完毕；
  供随机发牌等按分类挑选身份的逻辑调用，游戏内表现不变。
- 信息/能力分类新增「其他镇民」保险机制：是镇民但没有归入前六类时默认落入「其他镇民」，
  避免今后新增镇民忘记分类时被逻辑跳过；失忆的镇民等占位身份不参与分类。
- 新增外来者「阵营影响分类」数据表：对善良正面（2 个）、对善良负面（16 个）、
  对善良没什么影响（4 个）、也许能获得信息（4 个），26 个外来者全部归类完毕；
  忘记分类的外来者自动兜底为「其他外来者」，失忆的外来者等占位身份不参与分类。
- 新增爪牙「上手难度分类」数据表：操作难度高（6 个，镜像双子/麻脸巫婆/提线木偶/巫师/召唤师/画皮）、
  操作简单适合萌新（24 个），30 个爪牙全部归类完毕；忘记分类的爪牙自动兜底为「其他爪牙」，
  失忆的爪牙等占位身份不参与分类。
- 新增恶魔「强度分级」数据表：T0 混沌、T0.5 方古、T1 强势稳定（9 个）、T2 中等（7 个）、
  T3 偏弱/娱乐向（3 个），游戏内 21 个恶魔全部归类完毕；忘记分类的恶魔自动兜底为「其他恶魔」，
  失忆的恶魔等占位身份不参与分类。
- 新增钟楼百科「角色能力类别总览」数据表：按 wiki 总览页顺序收录拜访说书人、保护、暴露角色、
  持续检测型能力、处决、额外死亡、疯狂、复活、更换选择目标、公开触发能力、获得能力、获取信息、
  互动干扰、回溯型能力、进场能力、角色变化、邻近、免死、能力效果干扰、认知覆盖、设置调整、
  死后能力保留、死亡触发能力、特殊胜利失败条件、提名、投票、限次能力、影响、阵营转变、中毒、
  醉酒共 31 个分类，逐条对应到游戏内已有角色（同一角色可属于多个类别）。这是独立的数据层，
  只供后续功能按标签查询，不替代镇民 / 外来者 / 爪牙 / 恶魔等既有阵营与分类判定，游戏内表现不变。
- 随机发牌规则改读镇民分类表：萌新（总场数 < 5）优先分配改为「一次性信息者 + 无主动能力者」；
  持续信息保底、酒鬼/提线木偶认知偏差分层、不在场身份抽取、解谜大师目标分层统一改读
  持续信息位等新分类，不再各自维护硬编码角色名单。
- 继续清理分类相关的硬编码角色名单：造谣者与镇长的替死者优先级、占卜师假干扰项权重、
  解谜大师醉酒目标分层、恶魔 3 个伪装的「受限身份」判定，统一改读随机发牌同款镇民分类表
  （一次性信息者 / 持续信息位 / 死亡能力 / 无主动能力），今后新增镇民只维护分类数据即可。
- 【全员追忆】剧本新增「猜角色」按钮：在声称/猜测面板里，每名玩家每天限一次，
  点后弹出仅含自己阵营真实角色的面板，选一个角色与自身真实身份比对。猜对时自己
  魔典上的占位身份卡直接替换成真角色卡，说书人魔典上自动放一个专属 token「猜对了」；
  猜错只给「猜错了」的反馈。无论对错，说书人私聊都会收到猜测内容和正确答案。
  猜对过的玩家本局剩余时间内自动失去「猜角色」按钮，新局重置。
- 【和平主义者】处决善良角色时改为弹窗让说书人决定是否触发：场上存在和平主义者能力
  （通过能力层，支持借来的能力）且和平主义者存活清醒时，处决善良玩家（含陌客、间谍）
  会弹窗让说书人选【是：不死】或【否：照常处决】。目标已有「无敌」token 或已带
  「处决不死」token 时不弹窗。说书人选【是】时自动给目标打「处决不死（和平主义者）」
  token 并走免死播报；选【否】/ 点 X 时照常处决。
- 【精神病患者】被处决进入猜拳时自动退出提名阶段，避免猜拳期间其他人继续提名干扰；
  取消猜拳的超时自动选择，轮到谁就必须由本人点击石头 / 剪刀 / 布；若猜拳还没结束时
  说书人进入夜晚，猜拳弹窗会自动关闭并通知说书人。
- 【店小二】的「熟客」「醉酒」标记改为配板阶段就放好：随机发牌或手动配板完成后，
  如果店小二在场，自动选一名善良玩家打「熟客」，再选另一名善良玩家打「醉酒」；
  醉酒目标优先一次性能力者，其次夜间能力者，最后持续信息位，并且两枚标记都尽量不选疯子（38）。
  判定同时认认知身份与借用能力，所以酒鬼 / 提线木偶假扮的店小二也会放标记：这类假店小二
  的「熟客」允许是邪恶角色，「醉酒」仍优先落在善良玩家身上；只有场上没有善良目标时才退到邪恶。
  中途被创造时同样立即补放。
- 【店小二】首夜唤醒统一为先弹窗询问：无论店小二是否清醒，说书人都会先看到当前
  「熟客」「醉酒」两名玩家的座位号确认框；店小二中毒 / 醉酒 / 处于涡流等信息错误状态时，
  框里会额外提醒说书人应点【取消】。点【取消】后由说书人自己填两名玩家发给他，
  再从这两人里选一名成为新的「醉酒」，另一名自动成为新的「熟客」，旧的熟客 / 醉酒标记
  一并移除；面板不提供取消，点 X 也会重新弹出要求选择。店小二本人只拿到两个座位号，
  不会知道谁是醉酒的。
- 【店小二】死亡后不再清除「醉酒（店小二）」标记：被标记的玩家会一直醉酒到本局结束，
  即使店小二已经死亡或被换掉身份也不会解除；「熟客」仍随店小二离场清除。
  角色详情页与能力描述同步改为「直到本局结束，店小二死亡也不会解除」。
- 外来者角色详情页（【角色能力】/【角色简介】/【规则细节】）统一按钟楼百科现有词条重写，
  覆盖管家、酒鬼、陌客、圣徒、修补匠、月之子、莽夫、疯子、畸形秀演员、心上人、理发师、
  呆瓜、魔像、落难少女、告密者、政客、异端分子、解谜大师、狂热者、帽匠、瘟疫医生、
  食人魔共 22 个角色；补齐原先缺失的「相克规则」等条目，百科没有规则细节的角色显示
  「无额外规则。」。自研外来者（逆臣 / 书生 / 使节 / 酒保）与失忆占位身份保持原样。
- 镇民角色详情页（【角色能力】/【角色简介】/【规则细节】）统一按钟楼百科现有词条重写，
  覆盖洗衣妇、图书管理员、调查员、厨师、共情者、占卜师、送葬者、僧侣、守鸦人、贞洁者、
  猎手、士兵、镇长、祖母、水手、侍女、驱魔人、旅店老板、赌徒、造谣者、侍臣、教授、
  吟游诗人、茶艺师、和平主义者、弄臣、钟表匠、筑梦师、舞蛇人、数学家、卖花女孩、
  城镇公告员、神谕者、博学者、女裁缝、哲学家、艺术家、杂耍艺人、贤者、气球驾驶员、
  失忆者、食人族、贵族、巡山人、工程师、渔夫、农夫、无神论者、灵言师、赏金猎人、
  小精灵、炼金术士、将军、传教士、国王、村夫、异教领袖、半兽人、唱诗男孩、修行者、
  店小二、郎中、变脸师、悟道者、骑士、道士、鸩、女祭司、赶尸人、杂技演员、报丧女妖、
  魔术师、事务官、戏法师、熊孩子、引路人、半仙、掮客、和尚共 79 个角色；能力句、简介
  与规则细节以 wiki 原文为准，词条用「运作方式」章节的角色按该章内容补齐「规则细节」。
- 恶魔角色详情页（【角色能力】/【角色简介】/【规则细节】）与角色能力表统一按钟楼百科
  现有词条重写，覆盖小恶魔、僵怖、普卡、沙巴洛斯、珀、方古、亡骨魔、诺-达鲺、涡流、
  哈迪寂亚、军团、痢蛭、堤丰之首、小怪宝、混沌、利维坦、牙噶巴卜、奥赫、卡扎力
  共 19 个角色；利维坦的能力改为「在第五个白天结束时，邪恶阵营获胜」，
  不再使用旧版「持有第五天提示时」的描述。
- 华灯初上 / 山雨欲来角色的详情页与角色能力表统一按钟楼百科词条重写，覆盖店小二、郎中、
  变脸师、悟道者、逆臣、混沌、道士、鸩、赶尸人、熊孩子、书生、狐媚娘、饕餮、画皮、
  引路人、使节、半仙、掮客、酒保、和尚、蛊雕、典狱长共 22 个角色；能力句以 wiki 原文为准
  （鸩由「醉酒并死亡」更正为「中毒并死亡」），【角色简介】【规则细节】补齐 wiki 全文，
  未完成的道士 / 鸩 / 赶尸人也一并更新。
- 传奇 / 奇遇角色的角色能力表与详情页按钟楼百科现有词条同步：哨兵、圣洁之魂的角色能力、
  角色简介、规则细节核对后与百科一致；暴风捕手的角色能力表改为百科原文
  「如果该角色在场，他只能死于处决」，不再使用「不会因夜间死亡而死亡」的游戏改写版；
  私货商人补齐百科「角色简介」（自定义角色与自定义规则介绍、可同时包含多个自定义内容、
  只有切换到不含自定义角色的剧本才会移除等），本局自定义规则文本仍优先显示，
  简介只在其后空间足够时追加。
- 爪牙角色详情页（【角色能力】/【角色简介】/【规则细节】）统一按钟楼百科现有词条重写，
  覆盖投毒者、间谍、红唇女郎、男爵、教父、魔鬼代言人、刺客、主谋、镜像双子、女巫、
  洗脑师、麻脸巫婆、哥布林、寡妇、街头风琴手、精神病患者、科学怪人、恐惧之灵、
  灵言师、提线木偶、维齐尔、巫师、限、鹰身女妖、炸弹人、召唤师共 26 个角色；
  能力句、简介与规则细节以 wiki 原文为准，百科没有规则细节的角色显示「无额外规则。」。
  自研爪牙（狐媚娘 / 画皮 / 蛊雕等）保持原样；wiki 爪牙页中的「亡魂」游戏内未实装，跳过。
- 暴风捕手（113）的免死机制按百科口径修正为「只能死于处决」：被宣布的那个善良角色
  携带「免死（暴风捕手）」时，处决仍会正常死亡，其余一切死因（夜间恶魔击杀、猎手 / 女巫 /
  魔像等白天死亡）都不再死亡；此前该标记只挡夜间死亡。
- 「随机 3 个不在场身份」的镇民分层改为读取游戏内镇民分类（持续信息 / 夜间能力 /
  白天能力 / 一次性信息 / 死亡能力 / 无主动能力 / 其他镇民），与随机发牌、认知偏差
  共用同一张分类表，不再按行动类型硬编码；外来者仍作为最后兜底。
- 【罂粟种植者 × 间谍 / 寡妇】补齐相克实现：罂粟种植者存活且能力生效时，间谍无法查看
  说书人的魔典；寡妇同样看不了魔典，但下毒能力不受影响，直接进入选目标面板。
- 【炼金术士 × 间谍 / 寡妇】按相克规则，炼金术士不会获得间谍或寡妇的能力：借用面板里
  这两只不再出现，本应获得时改为该角色一定在场；面板打开时会私聊提醒说书人按此处理。
- 【间谍 / 寡妇 · 查看魔典】不再一接到就把当时那份只读快照自动同步到自己魔典上：改为先把
  说书人的实时真魔典摊开，同时在屏幕正中弹出「是否抄录魔典」，由本人选【抄录】或
  【不抄录】。【抄录】把此刻的魔典（身份 + 全部 token）存成快照，此后自己那份魔典继续
  显示它；【不抄录】看完即恢复自己那份魔典，不保存快照。无论选哪个，选择结果都会写进
  说书人私聊。
- 【寡妇】行动顺序调整为：先看魔典 → 选择是否抄录 → 选完（无论抄录与否）再进入下毒
  目标面板；抄录与否不影响下毒能力。借能力者（炼金术士 / 哲学家 / 食人族）借来的间谍 /
  寡妇仍不展示真魔典，借来的寡妇直接进入下毒面板。
- 【身份转变提示】改为按玩家自己的认知判断：改身份（理发师、麻脸巫婆、方古、说书人手改等）
  之后，先比较玩家原先以为的角色和阵营，认知角色、认知阵营都没变就不发私聊提示，只在
  说书人私聊说明「认知没有变化 → 不通知」；认知角色或阵营有变化才通知，且只有认知阵营
  变化时才加「善良的 / 邪恶的」前缀。据此：疯子受灵言师效果转邪恶、疯子以为自己是方古后
  被方古转化都不再提示；提线木偶以为自己是占卜师、被麻脸巫婆变成占卜师或酒鬼占卜师时
  提示「邪恶的占卜师」；善良哲学家被变成疯子且以为自己是小恶魔时提示「小恶魔」，阵营不变。
- 手动给座位切换「善良阵营 / 邪恶阵营」token 时同样按玩家认知判断：本来认知就是该阵营就
  不提示，避免疯子、提线木偶等认知覆盖角色被重复打扰。
- 随机发牌的座位权重调整：移除恶魔位「>20 场」和爪牙位「≥10 场」的额外加成，恶魔位只保留
  ≥5 场权重 5、≥10 场权重 20，爪牙位只保留 ≥5 场权重 10；上一场不是邪恶玩家的权重加成
  从 ×3 降到 ×1.5（整数按 (w*3)/2 计算），软化换边倾向。
- 罂粟种植者死亡后的邪恶互认改为自动发送：白天死亡时，当晚走到罂粟自己的夜序位自动
  发出互认信息（爪牙与恶魔互相认识，提线木偶不参与；恶魔额外得知谁是提线木偶；
  有疯子时按首夜口径让说书人填写假爪牙）；夜间死亡时，当前玩家行动结束后立刻插入
  一次罂粟互认顺序。军团局按军团互认处理；小怪宝且场上没有恶魔时跳过。

### 其他

- 内嵌钟楼百科「拓展阅读」十篇文章的完整正文（纯文字，已去掉目录、图片和外链）：
  「规则」与「理念」、设计师的平衡天书、超越暗流涌动、成为一个好说书人的经历、
  逻辑一片混乱？、染·钟楼谜团是一款策略游戏、国内玩家的错误理解、疯狂的小精灵、
  有趣的巫师、相克更新。入口在【规则百科】左下角，点【拓展阅读】进入：左侧十篇文章按钮
  切换文章，右侧列表用滚轮翻阅全文，左下角【规则百科】返回原面板；每个玩家各自记住
  上次看到哪一篇。

### Bug 修复

- 修复进入地图后没有任何按钮的问题：间谍 / 寡妇「是否抄录魔典」的弹窗逻辑把布尔值
  赋给了整型局部变量，游戏读取脚本时报类型错误，整份自定义脚本不执行。
- 疯子拿到假爪牙信息后，只有当前剧本的板子包含提线木偶时才会追问「是否告诉疯子
  一名提线木偶」；剧本里没有提线木偶时直接跳过，不再多弹一次空的选择窗。剧本含
  提线木偶时仍由说书人自行决定发不发，不检查场上是否真有提线木偶。
- 修复失忆者获得食人族能力后，白天有人被处决却不会自动打上「死于今日」token 的问题；
  食人族的中毒标记也会正确落到借到该能力的玩家身上。
- 修复【随机发牌】时巡山人把疯子座位换成落难少女、却留下「是疯子」token 的问题；
  疯子与酒鬼一样不再作为落难少女的替换目标。
- 【取消正式开始】和【切换板子】后清空全场魔典（**包括说书人魔典**）上的角色标记和
  token 标记，回到「还没发牌」的干净状态，避免上一把 / 上一张板子的角色和标记残留；
  取消后需要重新发牌或手动标记身份。

## 2026-11-05

### 剧本

- 新增第 15 号板子「移花接木 v2.1.0」：13 名镇民、4 名外来者、4 名爪牙、4 名恶魔，
  加入更多剧本页的最后一个槽位，并使用独立题字封面。

### 界面与操作

- 【添加传奇 / 奇遇角色】面板的弹窗层级调整到魔典和日志之上，不再被它们遮住；
  面板按钮只显示「未添加」「已添加」两种状态，去掉了多余的括号提示。
- 修复私聊列表已经用省略号截断、但左右翻看按钮不出现的问题：可见宽度改为按真实
  战网名计算，并把阈值下调到 40 个字符，成员多或名字长时标题行右侧会出现左右箭头。

### 角色与能力

- 帽匠死于白天后的茶会不再在入夜唤醒阶段第一拍抢先开启，改为走到帽匠自己的夜序位
  （第 3 位）时自动把说书人、恶魔和全部爪牙（提线木偶除外）拉进同一条私聊；
  死于夜间时仍在击杀阶段结束后的下一个唤醒位插入。
- 教父与陌客同时在场时，陌客在白天死亡（含处决）会弹出说书人判定框：【是】算作
  外来者死亡、今晚教父可以杀人；【否】或右上角 X 不算。进入夜晚前仍未作答按不算处理。
- 间谍 / 寡妇查看说书人魔典时，不再自动把当时那份魔典的只读快照同步到自己的魔典显示；
  改为在他们看到说书人**实时真魔典**的同时，弹出「是否抄录魔典」选择窗：
  点【抄录】= 把当前魔典快照复制一份到自己此后的魔典显示，点【不抄录】= 看完就完、
  不保存快照。**无论抄录与否，说书人都会得知间谍 / 寡妇的选择**。
  寡妇流程顺序调整为：先看魔典 → 弹抄录选择 → 选完（无论抄录与否）再进中毒目标选择面板；
  抄录与否不影响下毒能力。借能力者（炼金术士 / 哲学家 / 食人族）仍按原有规则不展示真魔典，
  借来的寡妇直接进下毒。
- 补齐罂粟种植者的相克实现：罂粟存活且能力生效时，间谍无法查看说书人魔典；
  寡妇同样无法查看魔典，但下毒能力不受影响，直接进入选目标面板。炼金术士本应获得
  间谍 / 寡妇能力时改为间谍 / 寡妇一定在场，炼金术士不会拥有该能力。
- 疯子拿到假爪牙信息后，只有本局剧本包含提线木偶时才会弹出「是否告诉疯子一名提线木偶」
  的追问；剧本里没有提线木偶时直接跳过，不再多弹一次空选择窗。剧本含提线木偶时仍由
  说书人自行决定发不发，不检查场上是否真有提线木偶。
- 引路人确认目标后会稳定弹出独立的“是 / 否”回答面板；蛊雕行动前会先清空残留答题框，
  说书人不会再看到数学家的旧面板或空白面板。
- 普卡在中毒、醉酒、活尸或能力失效时选择的玩家不会中毒，也不会替换上一名目标；
  上一次正常生效时选择的玩家会继续保持中毒，直到普卡下一次正常行动时毒发。
- 驱魔人选中普卡时，普卡当晚不能再选择新目标；若普卡能力正常生效，上一名目标会立即
  毒发并打上「死亡（普卡）」，随后解除该目标身上的普卡之毒。普卡自身能力失效时，
  旧目标不会死亡并继续保持中毒。
- 补全当前角色池缺少的 16 条相克规则说明，并接入引路人/侍女、鸩/罂粟种植者、
  悟道者/数学家、悟道者/村夫、典狱长/召唤师、蛊雕/炼金术士以及痢蛭与三种改选角色的
  对应运行时限制。

### 魔典与标记

- 新增通用标记「已投票」：死亡玩家唯一的一张死人票真正计入票数后，自动打在**说书人**
  魔典的对应座位上；其他观察者的魔典不自动同步，需要各自手动标记。
- 恢复说书人右下角的【不在场身份】手动发送面板；【发送特定信息】中不再提供
  【发送不在场身份】入口。首夜弹窗取消后也会提示从右下角面板发送。
- 「已投票」绑定的是「这名玩家 + 这一整局」：死人票用掉后永久消耗，复活后说书人魔典上的
  标记也不会自动去除，之后再死不会重新获得第二张死人票。新局照常清空。
- 【全员追忆】中【我的角色】改为显示玩家自己魔典上给本人标记的身份，不再读取真值行，
  避免把真实角色泄露给玩家。
- 身份转变后自动刷新当事人自己那份魔典：方古传刀、理发师交换、麻脸巫婆、舞蛇人、
  食人族等转变不再需要玩家重新打开魔典才看到新身份；说书人手工改身份、提线木偶中途
  换位时，被改动的玩家和另一名被交换的玩家同样会即时刷新。
  失忆者、哲学家等只是获得能力的角色保持原有身份标记不变。

### 私聊与阶段

- 修复私聊成员栏的左右翻看按钮被文字长度阈值误隐藏的问题；只要房间成员超过
  房主加一人，就会显示并使用左右翻看。横向滚动条改为深色轨道与绿色滑块，
  拖动时滑块和成员文字会实时更新；鼠标位于私聊面板内时上下滚动滚轮也会左右查看成员。
- 剧本角色表与夜间行动顺序改为每名玩家各有一份独立窗口，拖动位置不再互相影响。
- 说书人主动加入别人的私聊时只作为普通成员，不再接管房主；说书人永远不会补位成为房主，
  房主缺失或退出时由其他玩家中玩家号最小者补位或继承。
- 含说书人的私聊对其他玩家匿名显示：只看到「说书人」在这条私聊里，房主和其余成员不可见。
- 玩家在私聊列表选中含说书人的房间点【请求加入】，只视为想和说书人单独私聊，只提醒说书人，
  不再向房主发加入审批；要加入房间本身，需发起私聊后点房主或其他非说书人成员。
- 阶段切换只保留说书人担任房主的私聊；说书人只是成员的私聊同样解散。
- 说书人的【邀请加入】改为按阶段区分：私聊阶段以外（公聊、提名、夜晚、游戏开始之前）
  点座位即把对方强制拉进当前私聊，无需对方同意；只有在私聊阶段邀请时，才要求对方
  不在其他私聊并等待对方同意。说书人即使只是当前私聊的普通成员也能使用【邀请加入】。

### 说书人声望

- 进入白天后场上存活人数为 4 人或 3 人时，视为决赛圈，给当前说书人额外 **+50 声望**；
  每局仅限一次（4 人时已加过，第二天 3 人不再加）。

### 结算与评分

- 游戏结算后的评分提示在打分完成后不再被省略号截断，「已评分：X 分，感谢反馈。」
  会完整显示。

### 界面与操作

- 说书人魔典按钮上方新增 **「伪造魔典」** 入口按钮，说书人专用；
  打开后是一套独立的魔典面板，12 名玩家均为空角色、空 token，说书人可以
  在上面自由做任意角色标记和 token 标记，**完全不影响真实对局数据**。
  关闭按钮复用魔典的关闭逻辑。

### 角色与能力

- **中毒 / 醉酒 / 提线木偶的间谍和寡妇**不再直接显示「魔典打不开」；
  改由系统弹窗让说书人三选一：**给真实魔典 / 给伪造魔典 / 不给看**。
  选中伪造魔典时，玩家看到的是说书人事先在伪造魔典里布置的假身份和假 token；
  抄录 / 不抄录的选择照常进行。
  中毒寡妇看完伪造魔典点目标后会收到「你成功让 X 中毒了」的成功提示，
  **但真实魔典上不会挂上中毒 token 96**；说书人私聊会收到「伪中毒」的提醒，
  知晓实际没有下毒。
- **清醒（无中毒 / 无醉酒 / 非提线木偶）的间谍和寡妇**进入夜间行动阶段后，
  不再立刻弹真魔典，而是**延迟 1-3 秒**（随机）后自动弹出说书人的实时真魔典。
  说书人私聊里会收到延迟秒数提醒。

### 魔典与标记

- 伪造魔典数据独立于真实魔典：身份标记存 `g_fakeMark`，token 存 `g_fakeTok`，
  渲染层在 `g_grimFakeOn[ob]` 标志下自动切换数据源，不触碰真实对局的 `g_mark` / `g_tokOn`。
- 换局时伪造魔典自动全量清空（身份归零、token 全关、延迟和二选一弹窗状态重置）。

## 2026-11-04

### 角色与能力

- 造谣者的公开声明限制为最多约 40 个汉字（120 字节），超长时退回并提示缩短，
  防止有人借声明夹带只有少数人看得懂的暗号；公聊播报按完整标点自动换行，
  长声明不再被裁成省略号。
- 工程师能力改为分步面板：先选「恶魔（1 个）」或「爪牙（2 个）」，再在只含本剧本
  对应阵营角色的身份网格中选角色（选爪牙时两次不可重复），确认提交后才结算。
  选恶魔时，存活恶魔原本不是所选角色就直接变成该角色；选爪牙时由说书人二选一，
  决定谁变成第一个爪牙角色、另一位变成剩下的那个。工程师自己看不到是否改变成功。
  点【取消（不使用能力）】不消耗能力，只有确认提交后才获得「失去能力」标记。
- 杂耍艺人白天公开猜测后，脚本按他提交的「座位 + 身份」逐条核对，夜间唤醒时把
  「猜对几个」直接预填进说书人的答题框（说书人仍可自己改掉）；猜对几个的最终判断
  仍由说书人决定，数学家不按这个数字自动记「未正常生效」。
- 杂耍艺人白天公开猜测后当天死亡时，当晚由获得其能力的玩家（如食人族）代替他
  获得「猜对几个」的信息，同样按原杂耍艺人白天提交的猜测预填数字。
- 【声称】按钮改为【声称/猜测】，弹窗第二行新增两个公开猜测入口（每人每局限用一次）：
  - 【猜书生】任何玩家都能点，只有恶魔（清醒、未中毒醉酒）猜测有效。有效时真书生必得
    「已被猜测（书生）」标记；若猜中，恶魔再得「已猜测」标记，当夜按书生夜序额外杀一次。
  - 【猜解谜】任何玩家都能点，只有解谜大师或借到该能力者有效。有效时真解谜大师得
    「已猜测（解谜大师）」标记，并由说书人弹窗填一个座位号，猜对猜错、是否中毒醉酒均由
    说书人自己判断后发出。
  - 普通剧本只有书生或解谜大师在板子上时才显示对应入口；剧本里存在失忆者时两个都显示。
- 数学家唤醒时，答题框直接预填脚本算好的「能力未正常生效人数」，说书人可直接确定或改掉。
- 恶魔选定的目标不能再取消，但可以选择尸体；由说书人决定死亡的恶魔（小怪宝、军团、
  牙噶巴卜）以及需要说书人另行结算的召唤师、饕餮不受此限。珀仍可暂停一晚不出刀，
  但下一晚必须选三个目标击杀，目标可以是尸体。
- 小怪宝、军团、牙噶巴卜的夜间阶段新增非唤醒、非私聊的提醒步骤，直接提示说书人为
  对应座位打上死亡 token；小怪宝照看者同样按小怪宝的夜序提醒。
- 哥布林只有在「自己被提名后的反驳阶段」或「自己提名自己」时才能声称；进入投票倒计时
  （含最后 10 秒）后不能声称，每人每天限一次。任何人都能声称，但只有真实哥布林
  且当天死于处决时才触发胜利。
- 炼金术士的公开声称改为「当天处决之后、进入夜晚之前」可声称，每人每天限一次。
- 猎手、造谣者、杂耍艺人、猜落难、戏法师可在白天任意阶段声称，每人每天限一次；
  精神病患者、异教领袖只能在提名阶段以外声称，每人每天限一次。以上均对所有玩家开放入口，
  只有真实角色（清醒、未中毒醉酒）声称才生效。猜落难里爪牙共用的一次公开猜测机会
  也随天亮每天刷新。
- 红唇女郎继承诺-达鲺、麻脸巫婆把玩家变成诺-达鲺时，会立即重算诺-达鲺的邻近中毒：
  旧恶魔周围的中毒标记清除，新恶魔周围的标记重新生成。
- 当前剧本存在书生或国王时，无论是否在场，说书人都可以在对应首夜步骤选择是否发出
  假信息：向存活恶魔告知「书生在场」或「某玩家是国王」，实际内容由说书人自行决定。
- 疯子是否得知「国王在场」改为与书生一致：首夜发送爪牙座位号后，由说书人弹窗选择
  是否再告诉疯子；点【取消】或 X 视为不告诉。
- 寡妇在清醒状态下选择其他玩家中毒后，弹窗由说书人挑选一名善良玩家（按真实阵营判断），
  让他得知「寡妇在场」；说书人可点【取消】不告知。寡妇中毒、醉酒或能力失效时不再弹窗。
- 帽匠死亡后的茶会改为全程自动建房，不再需要说书人逐个私聊邪恶玩家：
  - 帽匠死于白天时，入夜唤醒阶段的第一件事就自动把说书人、恶魔和全部爪牙（提线木偶除外）
    拉进同一条私聊，后续走到帽匠夜序时也会兜底补开一次。
  - 帽匠死于夜间时，以「死亡时正在行动的那个夜序」为界，下一次唤醒就插入茶会，
    不再等本夜全部击杀角色行动完；若死亡发生在夜序之外，则下一步立即开。
  - 茶会换角色仍由说书人在魔典上手动修改，脚本只负责把人拉进群；待开的茶会按夜号校验，
    不会跨夜或跨局残留。

### 随机发牌

- 随机发牌按总场次调整座位：恶魔优先分给总场数达到 10 场的玩家（军团除外），
  爪牙优先分给达到 5 场的玩家（卡扎力除外），少于 5 场的萌新优先获得无主动能力或
  只有首夜信息的善良角色，上一局扮演邪恶的玩家尽量不再连任邪恶。这些只影响随机发牌，
  说书人仍可手动改角色。
- 善良阵营尽量保证 1~2 名持续信息角色（占卜师、共情者、筑梦师、博学者、造谣者等），
  剧本没有这类角色时跳过。
- 配置阶段会改动外来者数量的角色在板时，避免出现 0 或 5 个外来者的极端配比。
- 酒鬼、提线木偶的认知偏差身份优先首夜信息或只能发动一次的能力，小概率为持续信息位
  （不计入持续信息保底）；不选纯被动、难以察觉异常的角色和失忆者，剧本有无神论者时
  小概率出现，提线木偶的假身份尽量选镇民，且不再与在场角色重复。
- 精神病患者、魔像、罂粟种植者同在本剧本且本局分到精神病患者时，极大概率再补一名
  魔像或罂粟种植者（优先魔像）。
- 传奇角色（哨兵、圣洁之魂）与奇遇角色（私货商人）不再进入全员追忆的可选角色池，
  只按传奇角色规则生效，不能被发牌或手动选给玩家。

### 规则修复

- 修复利维坦在第五天白天还没点【进入夜晚】就突然判定存活胜利的问题：
  现在只在第五天处决结束、点【进入夜晚】时结算；若当时中毒或醉酒，
  则保留第五天提示，延迟到第六天白天或能力恢复时立即判胜。
- 进入提名阶段时只解散不含说书人的私聊；说书人所在的私聊整间保留，
  房间成员也不会被拨回公聊。
- 昼夜切换（含正式开局进入第 1 夜）统一解散全部私聊，准备阶段残留的私聊不带入夜晚。
- 夜间、公聊阶段、提名阶段不再受理白天残留的私聊申请：已有的请求框随阶段切换一起清掉，
  此后的申请直接按超时自动拒绝处理（说书人例外，仍可被主动联系）。
- 场次统计只在胜负结算时累计一次：每名玩家总场次 +1，随后按阵营再记善良 / 邪恶 +1，
  说书人记说书人场次 +1；同一次结算不会重复写入。
- 白天声称的入夜触发统一改为「真正拥有该能力」：假声称只照常公聊播报，不会在入夜
  向说书人提示，也不会进入夜序；真身，以及哲学家换来的身份、食人族 / 失忆者 / 变脸师 /
  炼金术士借来的能力、说书人【赋予能力】给的能力同样触发（造谣者、杂耍艺人）。
- 杂耍艺人的旧「猜测正确」标记（token 89）已从标记表、可见性例外和天亮清理中移除，
  不再占用魔典格位。
- 被投票踢出的玩家不再丢座位：对局已开始时，与被踢玩家主动退出一样保留座位、名字和
  日志记录，并画蓝叉留到说书人点【重新开始】；未开局时仍按原流程直接删座。
- 【最后一推】提示分成两段：白天场上只剩 4 人时提示「找不到恶魔并处决，邪恶阵营有可能
  获得胜利」；只剩 3 人时提示「邪恶阵营极大概率获得胜利」，不会重复播报。
- 修复【强制玩家发起提名】选中目标整体顺延一位的问题：列表控件返回的是 1 基下标
  （0 表示未选），原代码直接用它查目标数组，导致选 1 号提名 2 号实际变成 2 号提名 3 号；
  现在取回选中项后先换算成 0 基下标再匹配目标。
- 统一所有公开声称的结算口径：任何玩家都能声称，但只有真正拥有该能力的人才生效，
  包括哲学家、食人族、失忆者、变脸师、炼金术士借来的能力和说书人【赋予能力】。
  据此修正了 4 处误判：
  - 精神病患者原先不论真假都会弹出「杀死 / 不杀死」，说书人点【是】就能让假声称者
    杀人；现在假声称、中毒或醉酒只能点【否】，私聊也会标明原因。
  - 猜书生原先只按真实身份查找书生，借到书生能力的玩家永远不会被猜中；现在改按
    能力层查找，猜中后照常给恶魔「已猜测」标记并触发书生的额外击杀。
  - 造谣者的入夜提示、杂耍艺人的入夜唤醒改按能力层判定，借到能力的玩家也能拿到
    信息；假声称仍然只播报，不提示、不唤醒。
  - 哥布林被处决判胜本来就按能力层，但假声称时私聊会误写成「被处决即获胜」；
    现在假声称只写「只是声称」。维齐尔的声称同样会标明真伪，由说书人决定是否公开票数。
- 取消正式开始、以及结算页点【重新开始】时，现在会强制结束所有私聊房间，
  包括说书人自己发起或所在的私聊，不再留下准备阶段的残留会话。
- 【快捷发送互认】的提线木偶处理修正：提线木偶本人不再收到恶魔 / 爪牙名单；
  恶魔在互认文本末尾额外收到「提线木偶：X」；魔术师在场时仍按相克口径不泄露提线木偶。

### 界面与操作

- 修复进入地图后全部按钮消失的问题：倒计时提示缓存原先用 `text` 与 `string`
  直接比较，导致整份地图脚本编译失败、所有界面不创建；现已统一为 `text`，界面恢复。
- 【声称/猜测】与【标记角色身份】共用的身份网格弹窗改为屏幕正中显示。
- 【剧本角色表】可与【日志】【魔典】同时打开：打开日志或魔典不再收起角色表，
  打开角色表也不再收起日志或魔典；日志与魔典之间仍保持互斥。
- 私聊的【邀请加入】【解散私聊】改为对当前私聊的房主开放（不再只限于说书人）：
  邀请后需要对方在 15 秒内同意，超时自动取消并进入冷却；房主只能邀请不在其他私聊、
  且没有正在处理其他私聊请求或邀请的玩家，失败时只提示邀请失败、不暴露对方在与谁私聊；
  目标正在处理别人的弹窗时邀请直接失败；邀请说书人加入同样按这套规则处理。
  会话结束或房主转移时，尚未完成的邀请自动作废；解散提示改为「已被房主解散」。
- 【声称/猜测】弹窗底部不再显示「清除身份」按钮。
- 私聊成员列表不再用滚轮或拖动滑块左右翻看：成员名字超出私聊框时，标题行右侧出现
  `<` `>` 两个按钮逐个翻看，翻到最右端按钮也不会消失；名字放得下时按钮隐藏。
- 私聊面板宽度从 620 收到 500，右侧不再挡住顶部的【聊天：公聊/私聊】切换按钮，
  面板内的标题、成员列表与【邀请加入】【解散私聊】相应左移。
- 提名阶段被提名过的玩家，有票时显示票数，没有票时显示「被提名」。
- 说书人座位不再显示给自己打 token 的 ＋ 按钮，并整体右移，仍保持在魔典边框内。
- 玩家提名说书人后，说书人座位同样显示「被提名」或「X 票」，票数过半时显示待处决标记。
- 说书人点【进入夜晚】后不再强制弹出夜间行动顺序窗口，改为自动在说书人的私聊频道
  提醒本夜可以唤醒谁、按什么顺序行动；之后首次点【唤醒下一个】不会重复发这条提醒。
  正式开局直接进入第 1 夜时同样会写入，首夜不再缺少这份清单。
- 日志弹窗的【看某玩家】改为选项框：按钮直接显示当前查看目标
  （所有玩家 / 说书人 / 某座位玩家名字），右侧带下拉箭头，点击展开选择。
- 【发送特定信息】在【发送互认】下方新增【快捷发送互认】：一键让除提线木偶以外的
  恶魔和爪牙互认；军团局则在每名军团玩家的魔典上标出其他军团并私聊提醒。
- Token 87 / 88 的短名改为「有罪」「发起提名」，不再因名字过长显示省略号：
  白天有恶魔投出有罪票时给卖花女孩打「有罪」，有爪牙发起提名时给城镇公告员打
  「发起提名」，两者都持续到第二天白天。
- 【笔记】弹窗置顶（高于其他面板），首次打开位于屏幕正中心，按住顶部可随意拖动；
  局内记住关闭时的位置，再次打开回到原处，重开地图后重置；笔记与所有页面共存，
  打开日志 / 魔典 / 剧本角色表 / 帮助都不会收起笔记，打开笔记也不会收起它们。
- 修正笔记与剧本角色表「按住顶部拖不动」的问题：原先按 1920×1080 计算标题栏位置，
  与星际实际的内部 UI 坐标系（高度固定 1200、宽度随画面比例变化）不符，判定区整体
  偏上偏左，永远点不中；现在 16:9 / 16:10 / 4:3 与旧坐标都兼容，命中标题栏即可拖动。
- 右上角【角色能力表】改名为【剧本角色表】；原【夜间行动顺序】按钮并入该弹窗
  左上角顶部，两个视图可互相切换；关闭按钮统一从右下角移到【下一页】右边；
  弹窗首次打开居中、按住顶部可拖动、局内记住位置（退出地图重置），层级低于笔记；
  剧本角色表与夜间顺序视图现在是同一个 1180×1080 窗口、共用同一份位置，
  切换视图只是换内容，拖动其中任一视图都会带着另一个一起移动。
- 【游戏帮助】弹窗提到剧本角色表之上、笔记之下；删除【角色能力】按钮，底部按钮
  从左往右依次为【我的角色】【游戏帮助】【场次统计】，最右侧固定为【关闭】；
  首次打开默认显示自己的角色详情；帮助与剧本角色表可同时打开，
  点剧本角色表里的角色条目可直接在帮助弹窗中查看其详细介绍。
- 【我的角色】改为始终显示自己的真实身份，不再跟随玩家自己那份魔典上可被改写的
  身份标记；全员追忆的失忆占位也不会再显示成真实身份页。酒鬼、疯子、悟道者、
  提线木偶这类存在认知偏差的角色仍显示他们「以为自己是」的身份。
- 【游戏帮助】弹窗左上角标题随入口切换：点【游戏帮助】显示「游戏帮助」，
  点剧本角色表里的角色显示「角色介绍」，点【我的角色】显示「我的角色是」，
  点【场次统计】显示「场次统计」；从场次统计 / 规则页点角色也会正确切回角色介绍。
- 随机配板 / 随机发牌时先清空说书人私聊记录里上一次留下的随机提示（含自动换行的续行），
  避免反复随机后提示堆满私聊频道。
- 选板页「当前说书人：X」下方的说书人称号改为所有玩家可见：按账号 bank 的声望值
  「stats/rep」与说书人场次「s」取最高等级（见习、新锐、进阶、熟练、资深、卓越、
  精英、大师、宗师、首席），不再读取可覆盖的 title 字段。
- 结算面板正文下方新增说书人评分框：除说书人外的在场玩家可打 1..5 分，每局每人一次。
  评分累计到说书人账号 bank，统计页每名玩家行末新增「平均分 X.X（N 次）」；
  说书人按分数增减声望（1 分 -5、2 分 +0、3 分 +5、4 分 +10、5 分 +15，最低 0），
  声望显示在平均分后面。
- 私聊改为房主制：发起私聊的玩家成为房主；说书人无视成员限制直接加入，
  并立即接管房主直到主动退出；房主退出后由剩余成员继承（说书人优先，否则玩家号最小），
  房间列表里房主的名字排在最前；加入已有私聊只需房主同意。
- 私聊请求与被拒绝后的冷却都限时 15 秒：对方 15 秒未应答自动拒绝；被拒绝的发起人
  15 秒内不能对同一玩家重复申请；对方正在处理请求时，新的申请不会再顶掉已有的选项框。
- 私聊可见性关闭时，含说书人的私聊会以匿名条目对全场显示：只列出房主（说书人）
  和「成员不可见」，不显示其他成员，让玩家知道说书人正在与人私聊；夜晚仍按原规则隐藏。
- 夜晚玩家可以点【发起私聊】后选择说书人：不会进入私聊房间，改为向说书人发出
  「X 在夜晚请求与你私聊」的提醒，由说书人自行决定何时去找他；同一玩家 15 秒内
  不能重复提醒。
- 换座位请求同样 15 秒无操作自动拒绝，处理期间不会被其他玩家的换座申请顶替。
- 说书人屏幕右下角不再显示「不在场身份」面板（恶魔与疯子两份的选角 / 发送控件一并隐藏，
  已收到身份的玩家仍在右下角看到自己的 3 个身份）。发送入口改为【发送特定信息】中的
  【发送不在场身份】（最新流程见下方独立面板条目）。
- 首夜恶魔互认爪牙时，同时给说书人弹出「首夜不在场身份」窗口，可预先选择 3 个不在场善良身份
  一键发送；队列依次为全场所有恶魔 → 疯子 → 告密者在场时逐个真爪牙（提线木偶除外）。
  每个收件人可点【随机 3 个】自动填充、点身份格手动选，【发送】发给当前收件人，
  【取消】后可从【发送特定信息 → 发送不在场身份】手动发送；罂粟种植者在场时只跳过互认，
  不在场身份仍照常发给恶魔与疯子，告密者也会给爪牙弹窗。
- 随机不在场身份的优先级调整为：不在场的持续信息位优先，其次是夜间或白天有主动能力的角色，
  再次是首夜信息位或夜间不唤醒的角色，最后才用外来者兜底，尽量少出现外来者。
- 【发送不在场身份】新增【随机 3 个】按钮，随机规则与首夜发给恶魔的一致。
- 【发送不在场身份】和首夜「不在场身份」弹窗的 3 个身份格改为正方形身份卡：
  卡片中间显示角色头像，左下角显示角色名；未选择时头像留空并显示「选身份」。
- 修复首夜「不在场身份」弹窗在首个夜晚（自由阶段）所有按钮点不动的问题：
  点击处理原先只挂在提名阶段，现已补到自由阶段的点击分发路径。
- 系统私聊的【信息】正文统一包进「」：所有「【信息】你得知…」改为
  「【信息】你得知「…」」；只回答「是」时显示蓝色，回答「否」时显示红色。
- 【发送不在场身份】改为独立面板，不再与【发送特定信息】共用窗口：说书人点【发送不在场身份】
  后弹出带 3 张身份卡、【随机 3 个】【发送】【取消】的单独面板；点【发送】后面板收起，
  直接点一名玩家的座位即可发送，同时会在私聊频道提醒「不想发送就再点【发送特定信息】取消」；
  再点一次【发送特定信息】会取消本次发送并提示「已取消，没有发给任何人」，不再重新打开面板。
  原先【随机 3 个】点不动的问题随之修复。
- 【不在场身份】发送后会在说书人私聊频道逐条记录「已发给哪位玩家：哪 3 个角色」，
  首夜自动发送（恶魔 / 疯子 / 告密者爪牙）与手动发送都生效，说书人不用再靠
  记忆或翻面板核对发给谁。
- 同一玩家多次收到不在场身份时，以最新一次为准整组覆盖旧的 3 个身份；残留的旧疯子
  专用面板会一并收起，疯子假信息也改为读取该玩家自己最新的一份，不再读到别人的。
- 【发送魔典】按钮现在对间谍与寡妇开放：他们看到的是真魔典快照，可把自己那份标注发到私聊。
- 【手动唤醒】按钮点击后文字改为「唤醒中」；再次点击目标收回唤醒时，会同步解散本次
  说书人与该座位发起的夜间私聊。
- 选板页的【官方剧本】/【更多剧本】分类切换改为只有说书人可点，其他玩家同步显示
  说书人当前所在的那一页（进游戏默认官方剧本页，说书人切到更多剧本后全场一起切换）。
- 身份选择弹窗按场景切换布局：非全员追忆剧本且不是全角色选择时，回到四栏同页设计
  （镇民 / 外来者 / 爪牙 / 恶魔一页显示）；全员追忆剧本、以及失忆者首夜选择全部善良
  角色等覆盖全角色的场景，使用分类角色样式。
- 彻底修复提名阶段下方「（剩余 X 秒）」倒计时闪烁：真正原因是创建这行标签时开了
  「逐字显示」（2 秒），每改一次文字都会从头一个字一个字重写；秒数每秒变一次，
  于是整行先消失再从头开始逐字出现，永远只能看到前几个字。现在提名提示行与秒数行
  都改为不逐字显示，文字立即完整出现。教派提议的「剩余 20 秒」同属这一问题，一并修复。
  另外界面重建时不再先把秒数清空再等下一次刷新（会空闪半秒），并让选提名对象的
  阶段 2 倒计时在重建后立即补画。
- 单人游戏（其他座位是空位或电脑）时，魔典座位、聊天与日志里的玩家名字不再整块空白：
  没有战网名的座位自动按编号显示为「玩家1」「玩家2」……「玩家12」。
- 全员场次播报改为首次进入游戏（打开选板页）时提示一次，不再等到游戏正式开始时播报；
  结算页点【重新开始】也不会重复显示。

### 声称与判定

- 猎手、精神病患者的声称不再一律弹出说书人窗口：只有当前剧本在场「牙噶巴卜」或
  「无神论者」时才弹窗，且不管发起人是不是真角色，说书人都可以选择【是】或【否】。
- 其他情况下，这两类声称在提交后 1～15 秒内随机自动结算：真正拥有对应能力（清醒、
  未中毒醉酒、猎手还没用掉一次性机会）判定为【是】，没有能力或中毒 / 醉酒判定为【否】，
  并在公屏播报结果；猎手的目标若不是登记为恶魔，同样按无事发生处理（这一次仍算用掉机会）。
- 上一名猎手 / 精神病患者的声称还在自动结算或击杀过场期间，其他玩家不能重复声称。
- 修复精神病患者在白天声称时能杀死带【无敌】标记的玩家；现在带【无敌】的目标不会被
  猎手或精神病患者击杀，击杀失败时公屏播报【说书人】：无事发生。
- 公屏中所有「无事发生」统一改为【说书人】：无事发生。
- 猎手、精神病、书生、解谜大师、落难少女、月之子、呆瓜、炼金术士、戏法师、哥布林、
  维齐尔的声称不再为假声称 / 没有对应能力的人向说书人写私聊提醒；只有真正拥有该能力
  的人声称时才有提醒，其中中毒 / 醉酒 / 失去能力会额外标明能力失效。

## 2026-11-03

### 角色与能力

- 失忆者：当前剧本存在失忆者时，无论其是否在场，【声称】面板都会开放全部角色的声称入口；
  死亡玩家的声称列表也包含月之子、呆瓜等原本受限的角色。
- 失忆者：首夜在普通唤醒之前先由说书人为他选择一项能力，候选为全部善良角色（含当前剧本没有的角色）；
  选中后能力按正常夜序自动唤醒，说书人点【取消】则视为 DIY 能力。无论哪种结果都会打上
  「获得能力（失忆者）」标记。
- 食人族：白天有邪恶角色死于处决时自动打「中毒」，持续到下一次有玩家死于处决；
  白天有人死于处决且食人族存活时，当夜优先由说书人从本剧本全部角色中为他发放能力。
- 食人族即使中毒或醉酒也会获得能力，但使用能力时仍按中毒 / 醉酒失效；
  获得新能力时会同时失去上一次获得的能力。
- 变脸师：每夜在普通唤醒之前先由说书人决定是否给他一项本剧本角色的能力，可取消；
  给与后进入正常夜序，并失去上一次获得的能力。
- 小精灵：得知的镇民死亡后，由说书人决定是否获得其能力，可点【取消】不获得。
- 食人族 / 失忆者 / 变脸师等借来的能力若选到哲学家或炼金术士，改为继续选择下一层能力，
  只获得真实能力，不再替换自身角色标记，也不打「是哲学家」「是炼金术士」标记。
- 哲学家在获得能力前已中毒或醉酒时不再获得能力，且全局仅限一次的机会会被消耗，
  也不会让在场该角色醉酒。
- 旅店老板中毒或醉酒时整条能力失效：不再保护目标、不放置醉酒标记，
  也不再弹出【二选一醉酒】选择面板。

### 界面与操作

- 身份网格改为四分类按钮（镇民 / 外来者 / 爪牙 / 恶魔）放在弹窗左上角，
  单类角色过多时用左下角【上一页 / 下一页】翻页，【清除身份】【取消】移到右下角。
- Token 面板新增通用「无敌」标记：被标记者夜间与白天都不会死亡。
  该标记不属于任何角色能力，系统不会自动放置，仅作为说书人的备用手段。
- 麻脸巫婆把玩家变成落难少女时，改由说书人选择一名玩家成为落难少女；
  理发师交换涉及落难少女时同样由说书人在两名被交换者中指定，取消则不交换。
- 麻脸巫婆进行跨阵营身份改造（善良↔邪恶，或改成同阵营未在场角色）时弹出二次确认；
  说书人点【否】后她需要重新选择目标与角色。

### 规则修复

- 修复送葬者自动唤醒判断误写成僧侣索引 7 的问题：送葬者改为 6，僧侣不再被误跳过。
- 魔像因理发师等能力换成其他身份后，自动移除原座位的「无法提名」token。
- 多份异端分子能力现在按次数叠加对调：2 份互相抵消，3 份相当于对调一次。
- 玩家聊天（公聊 / 私聊 / 邪恶频道）不再解析 `<c val="…">` 彩色文字，防止伪造系统提示配色。
- 夜晚私聊中，说书人点【退出私聊】等同于解散整个会话，不会留下没有说书人的私聊房间。

### 界面与操作

- 玩家现在可以给自己标记 token；仍然不能修改自己座位的角色标记。
- 左上角「进行中的私聊」名字过多时，可用鼠标滚轮横向查看完整成员列表。
- 私聊频道默认不可见：没有保存过设置的说书人默认关闭私聊可见性，只看到自己所在的私聊。
- 游戏进行中退出的玩家不再显示「（已退出）」：座位与名字保留到结算，
  活着退出补蓝叉，已经死亡的把红叉改成蓝叉。
- 说书人退出后的继承规则调整：未开始取说书场次最高者；进行中优先取死亡玩家中
  场次 ≥ 5 的最高者，没有则取善良阵营场次最高者。
- 【邀请加入】【解散私聊】按钮加宽，私聊面板同步加宽，按钮文字不再被裁成省略号。
- 私聊频道支持自动换行：玩家发言和系统消息过长时按完整标点断行、续行缩进，
  不再超出私聊栏或被裁掉。
- 提名阶段「某玩家提名某玩家」和玩家陈述 / 反驳提示改为居中显示在魔典中间偏上，
  不再压住两侧座位；剩余秒数单独一行居中显示，玩家名字过长也不会挡住倒计时。
- 说书人魔典的处决标记左边新增【强制玩家发起提名】按钮：弹窗选择目标1（今天还没
  发起提名的活人，或能力生效且还有次数的报丧女妖）和目标2（今天还没被提名过的玩家，
  可以是死者），确认后按正常提名流程让目标1对目标2发起提名；取消时私聊说明用法。
- 处决 / 死亡按钮点击后分别显示「处决中」「死亡中」且不再被裁成省略号，
  同时在私聊说明如何操作与再次点击取消；死亡标记额外支持对已死亡玩家复活，
  并对已经退出的玩家无效。
- 公聊发言自动换行改为只在完整标点之后断行：长句不再偶发空出一行，也不会把汉字切成半个后
  在下一行开头显示「?」；私货商人播报和角色详情页复用同一套断行，心理博弈等长规则不再出问号。
- 向正在和其他人私聊的玩家发起私聊时不再暴露房主是谁：发起人只看到「已发出加入请求」，
  加入申请只通知房主本人，房间内其他成员不再收到提醒。

## 2026-11-02

### 角色信息

- 提线木偶在场时，恶魔在恶魔与爪牙互认阶段额外得知「某玩家是提线木偶」。
- 疯子在场时，说书人可在发送爪牙座位号后，选择是否再告诉疯子「某玩家是提线木偶」。
- 书生与疯子同时在场时，说书人可选择把「书生在场」也告诉疯子。
- 疯子收到爪牙座位号后，「是否告诉疯子存在提线木偶」的选择框不再要求场上真有提线木偶。

### 规则修复

- 利维坦局处决陌客时改由说书人弹窗判定阵营：点【是】按善良计入，点【否】/ X 不计入；
  进入夜晚仍未作答按不计入处理。
- 修复占卜师两个目标无法选中的问题：说书人换座位后，1 号位玩家点圆桌座位不再无响应。
- 修复理发师被哈迪寂亚击杀后，其能力阶段无法更换 2 名玩家的角色、误提示「必须选择 3 个目标」。
- 熊孩子选完镇民角色后，说书人一定能看到「捣蛋」落在了哪些座位；选中的角色不在场时明确提示
  「场上没有持牌者、暂无人获得捣蛋」，该角色后来进场时仍会生效。
- 白天被处决死亡的玩家，只有在场上存在送葬者或食人族时才会自动打「死于今日」标记。
- 红唇女郎接任恶魔后，科学怪人会在下一夜重新被唤醒，为新恶魔重新发放能力。
- 修复提名阶段 10 秒投票倒计时被上一段发言计时器提前结束的问题。
- 死亡爪牙现在也能公开猜测落难少女，并占用本局爪牙共用的一次猜测机会。

### 界面与操作

- 玩家在技能面板选目标期间，禁止该玩家修改角色标记和 token 标记，点【确认】/【取消】后恢复。
- 收回玩家的夜间唤醒时，他还没选完的身份网格和专用行动面板会一并关闭，默认按「不发动」处理。
- 任何人向说书人发起私聊时，会话房主固定为说书人，不再由发起人担任房主。
- 对某个私聊成员发起私聊按「加入该私聊」处理，由房主审批；房主退出后才按剩余成员继承。
- 私聊阶段 → 公聊阶段切换时，仍在私聊里的玩家保持【私聊】模式，不再被强行拨回公聊；
  没有私聊对象时回车只弹提示、内容不会进公聊，想公聊按 Tab 或点【聊天】按钮自己切。
- 开局正式开始时，公聊一次性播报全部玩家的总场数，并提示少于 10 场的玩家为萌新。
- 开始计时时公聊播报「公聊/私聊阶段进行 X 分钟」；倒计时结束后在说书人私聊窗单独提醒
  「公聊/私聊阶段已结束，请手动切换聊天阶段」。
- 私聊可见性开关按说书人账号保存，重新进图或换说书人后继续沿用，不再每局重置。
- 说书人魔典在提名阶段只保留加宽的【强制下一阶段】，不再显示【结束发言】。
- 发起提名后 10 秒内没有选择目标会自动取消，并在 5 秒内不能再次发起。
- 从夜晚进入白天后，若场上只剩 3 或 4 人，全场播报【最后一推】提醒，并单独提醒说书人延长聊天时间。
- 玩家因复活机制重新进场时，白天不再播报“重新进场后下一夜又算首夜、首夜信息位可再被唤醒”的说明。
- 角色能力表弹窗整体向右偏移，避免与左侧私聊窗口重叠。
- 日志弹窗把【看某玩家】移到顶部，公聊 / 私聊 / 投票统计 / 系统消息 / 关闭仍保留在底部；
  重新打开日志时保留之前的分类画面和已选中的查看对象。

## 2026-11-01

### 界面与操作

- 选板页按「官方剧本 / 更多剧本」分两页；自定义剧本站更多剧本第一格。
- 选板页移除手动人数修正，按实际在场玩家自动统计并只读显示。
- 顶部开局提示改为「当前说书人：X」，只在选板页显示。
- 【聊天：公聊/私聊】按钮文案补充「（Tab切换）」，并加宽到能显示完整提示。
- 公聊窗、私聊窗改用银色圆角外框。
- 计时器阶段文字自动识别当前公聊/私聊，不再提供手动阶段选择按钮。
- 说书人的阶段切换按钮文案改为「进入公聊阶段 / 进入私聊阶段」。
- 【发送魔典】只在说书人自己的魔典上显示。
- 结算面板的【继续】改为【重新开始】，点击后回到选板页。

### 规则修复

- 利维坦局处决陌客、或被「失足」标记的玩家，不再计入“处决善良角色”。
- 赌徒猜陌客（登记值为陌客/爪牙/恶魔）、猜间谍（登记值为间谍/镇民/外来者）改由说书人弹窗判定。
- 修正随机分配角色时可能出现的「酒鬼 + 落难少女」组合。
- 投毒 token 不再无故消失，只随真投毒者离场或换身份清除。
- 「失足」「醉酒（解谜大师）」「醉酒（店小二）」token 在本局内永久保留。
- 发牌后换座位、取消正式游戏后，不再看到别人的角色。
- 非说书人不能修改自己座位的角色标记，也不能给自己座位标记 token。

### 说书人

- 赏金猎人首夜拆成两个夜序：先仅提醒说书人把一名镇民转为邪恶，之后才正常唤醒并告知邪恶座位。
- 猎手 / 精神病患者的判定弹窗限时 15 秒，未作答自动按「否」；弹窗未收起时其他玩家不能发起同类声称。
- 判定类弹窗（猎手 / 精神病 / 贞洁者 / 魔像、修行者、赌徒）右上角固定有 X，等同「否」或「不发动」。
- 夜间唤醒面板（信息位答题框、贵族、工程师、农夫、多重能力选择）右上角固定有 X，等同原有「取消 / 关闭」。

### 玩家离开

- 游戏未开始时退出：直接删除其座位。
- 游戏已开始后退出：按退出死亡处理并画蓝叉（正常死亡仍是红叉），座位保留到本局结算后再移除。
- 已死亡的玩家退出：不再重复处理，保持红叉。
- 说书人退出同样在公聊播报「离开了小镇」，并按场内玩家说书人场次最高者自动交接说书人（优先存活者，并列取玩家号较小者，已退出玩家不参与）。

### 聊天

- 过长发言自动换行（按 UTF-8 字节安全切分，续行缩进），不再出现省略号或被截断的半个汉字。

### 素材与工具

- 新增 `assets/game/botc_exec_blue.dds`（蓝叉）、`botc_frame_silver.dds` 及四个圆角素材。
- 更新选板页分页相关的工具测试。
- `AGENTS.md` 同步本轮全部规则与防回归条目。

### 待实测

- 多人联机验证中途退出、说书人退出与自动交接。
- 检查各新弹窗右上角 X 的位置与点击范围。
- 首夜「不在场身份」弹窗的四个按钮与三个身份卡点击、头像和名字显示。
- 不在场身份发送后的说书人私聊记录；同一玩家重复收到时只保留最新 3 个身份。
- 私聊面板左收后不再遮挡【聊天：公聊/私聊】开关；翻到成员列表最右端按钮仍可点。
