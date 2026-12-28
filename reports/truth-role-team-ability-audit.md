# 「真实身份 / 真实阵营 / 当前能力持有者」口径混用审计

- 审计对象：`scripts/BOTC.galaxy`（138,123 行 / 8,562,503 字节），HEAD `91600b6`，与 `origin/main` 一致，工作树干净。
- 范围：只读审计，未改代码、未 build、未提交。
- 标注约定：
  - **[已确认]** 代码路径可直接推出错误结果，或口径边界明显越界；
  - **[待确认]** 依赖规则解释 / 需要一局实机或说书人裁定才能定案，但代码里两套口径确实并存；
  - **[命名]** 命名混乱、暂无行为错误。

---

## 一、访问器 / 字段清单（以实际代码为准）

| 访问器 / 字段 | 定义位置 | 返回什么 | 数据源 | 应该用在哪 | 不要用在哪 |
| --- | --- | --- | --- | --- | --- |
| `BOTC_SeatTrueRole(q)` | `scripts/BOTC.galaxy:53483` | 说书人真值行上的「真身」，但会按 token 反向还原认知偏差 | `g_mark[(g_teller*14)+q]` + token 179/118/140/70/97/123/49/134 + `g_hermitSeat` | 真身、阵营基准、在场判定、判胜负、在场名单 | 变脸期间「谁真的在场上」（用 `SeatRealRole`）；「有没有某项能力」（用 `HasAbility`） |
| `BOTC_SeatRealRole(q)` | `53559` | `SeatTrueRole` 再用 `205`/`g_faceBase` 还原变脸师临时借来的角色 | `g_faceBase[q]` | 「这个角色是否真的在场 / 是不是这个座位本人」 | 变脸师当夜使用借来能力（那一层就该读借来的角色） |
| `BOTC_ActRoleOf(p)` | `73092` | 「此刻正在使用 / 扮演哪份能力」 | 哲学家假行动 → 说书人扮演 → 疯子假能力 → 科学怪人 → 嵌套 → 赋予能力，末位回落 `g_mark` | 夜间面板、动作为哪个角色跑、夜序插入 | 身份、阵营、在场名单 |
| `BOTC_HasAbility(q, role)` | `53673` | 是否**拥有**该能力 | 真身 / 隐士全套外来者 / 科学怪人 / `g_grantRoleBy` / token 70+`g_philoRoleBy` / token 97+`g_grantRoleBy` / token 123+`g_alcBorrowBy`，并拦 token 224 | 能力是否可用、被动是否生效、唤醒资格、相克 | 身份、阵营、显示、在场名单 |
| `BOTC_AbilityLost(q, role)` / `BOTC_SeatAbilityLost(q)` | `53596` / `53623` | 一次性已用 / 通用失能 | token 224 + 各角色一次性 token；`SeatAbilityLost` 先用 `ActRoleOf`，再回落 `g_mark` | 技能面板与效果统一入口 | 阵营、身份 |
| `BOTC_RoleTeam(r)` / `BOTC_RoleAlign(r)` | `53419` / `53429` | 角色属性表里的类别（0 镇民/1 外来者/2 爪牙/3 恶魔/4 传奇/5 奇遇）与固有阵营 | `g_roleTeam[]` / `g_roleAlign[]` | 纯角色索引的属性查询 | 座位判定（必须配 `SeatTrueRole`/`SeatRealRole`） |
| `BOTC_SeatTeam(q)` | `53573` | `RoleTeam(SeatTrueRole(q))`，即**角色类别**，不是阵营 | 同 `SeatTrueRole` | 「是不是镇民 / 爪牙 / 恶魔」这类类别判定 | 「善良 / 邪恶」判定（用 `SeatAlign`）；变脸期间（应走 `SeatRealRole`） |
| `BOTC_SeatAlign(q)` → `BOTC_RawSeatAlign(q)` | `53754` / `53768` | 真实阵营 | `SeatTrueRole` + 革命者 `RevAlignOf` + token 14/15 + 戏子（改）善良锁 + `RoleAlign` | 判胜负、共情者/圣洁之魂计数、转阵营 | 「玩家以为的阵营」（用 `PerceivedAlign`）；查验（用 `SeatRegAlign`） |
| `BOTC_PerceivedAlign(q)` | `53965` | 玩家认知阵营 | token 14/15 优先，其次酒鬼/疯子/木偶/悟道者按 `g_mark` | 身份转变提示、认知变化判定 | 判胜负、能力判定 |
| `BOTC_WinAlignOf(q)` | `53986` | 与 `SeatAlign` 完全相同的别名 | — | 判胜负（可保留） | 其它任何地方 |
| `BOTC_SeatRegTeam / SeatRegAlign / RegRoleOf(q)` | `55222` / `55226` / `55245` | 登记（查验）层，固定 `g_teller` 视角 | `BOTC_Pair*` 缓存 | 查验类能力、伪装 | 真实阵营 / 真实身份 / 判胜负 / 生死 |
| `BOTC_PairTeam / PairAlign / PairSeenRole(ob,q)` | `55168` / `55176` / `55186` | 单观察者视角的登记结果 | `g_pair*` | 需要「某玩家眼里」的查验 | 全局判定 |
| `BOTC_ViewTeam / ViewAlign / ViewSeenRole(ob,q)` | `55195` / `55203` / `55211` | 观察者中毒/醉酒后的「看错」层 | `g_pairV*` | 信息发放 | 客观登记 / 真实状态 |
| `BOTC_SeatRoleStr(q)` | `50966` | 唤醒提示里显示的名字（`g_mark` + 酒鬼/疯子/悟道者后缀） | `g_mark` + `SeatTrueRole`/`IsLunatic` | 说书人唤醒提示 | 任何判定 |
| `BOTC_AmnesiaMaskRole / PlayerRoleView / AmnesiaSyncSeat` | `46107` / `46129` / `46145` | 全员追忆占位卡映射 / 玩家视角 / 写回镜像行 | 板 13 专用 | 板 13 玩家视角 | 其它板子的身份写回 |
| `BOTC_GrimShareMark / GrimShareRoleText(ob,q)` | `11816` / `11840` | 魔典某一行发送文本 | 精灵/寡妇快照优先，否则 `g_mark` + 若干 token | 一键发送魔典 | 判定 |
| `BOTC_IsMarionette(q)` | `122752` | `TrueRole == 93` | `SeatTrueRole` | 提线木偶专属流程 | 通用类别判定 |
| `BOTC_IsLunatic / LunaticRealSeat / RealLunaticSeat` | `69135` / `69151` / `69170` | 疯子（含借来的）/ 真疯子 / 真疯子座位 | token 49 + `g_cannLun` + `SeatTrueRole` | 疯子流程 | 身份 / 阵营 |
| `BOTC_RoleInPlay / RoleEffInPlay / RoleTrueInPlay / RoleCogSeenInPlay` | `55312` / `55332` / `55355` / `55382` | 真身在场 / 能力在场 / 真身在场（同义）/ 认知覆盖在场 | `SeatRealRole` / `HasAbility` / 同前者 / `SeatTrueRole`+`g_mark` | 配板与不在场身份 | 座位身份 |
| `BOTC_TokBindRoleOf / TokCustomTeam / CustomTokBoundDemon` | `49343` / `49780` / `50087` | 自定义 token 绑定的**定义角色**及其阵营 | `g_tokRole[]` / `g_tokBindRole[]` | 自定义 token 面板、死亡归因 | 与座位无关，别当座位状态 |
| `BOTC_SeatDead / SettledDead / PublicDead` | `50550` / `50526` / `50668` | 内部死亡 / 确定死亡（红叉+真死）/ 公开死亡 | 死亡 token + `g_deadShown` 等 | 见第二节 P1-9 | 混用会错判胜负 |
| `BOTC_DemonAliveOn()` | `54120` | 场上是否还有存活恶魔 | `SeatTrueRole` + `RoleTeam == 3` + `SettledDead` | 无神论者免疫、判胜辅助 | 判胜负主路径（主路径在 `BOTC_CheckWin:94556`） |
| `BOTC_NightOrderOf(q)` | `60645` | 该座位今晚的夜序位次 | `g_mark`（含疯子的特殊分支） | 唤醒排序 | 借用能力排序（另走 `GrantNightOrder`） |
| `BOTC_WakeKeyOfSeat(q)` | `60504` | 唤醒排序键 = 位次×100+sub | `NightOrderOf` + `g_mark` | 唤醒排序 | 判定 |
| `BOTC_CanWakeAt(q)` | `60069` | 能否被自动唤醒 | `g_mark` + 若干角色专属门槛 | 自动唤醒闸门 | 借用能力闸门（见 P0-3） |
| `BOTC_GrantNightOrder / GrantWakeOrder` | `73227` / `73334` | 借来能力的夜序 / 唤醒 | `g_grantRoleBy` | 食人族 / 失忆者 / 赋予能力 | 哲学家与变脸师（它们改 `g_mark`，走主路径） |
| `BOTC_SetSeatRole(ob, seat, role)` | `46152` | 唯一身份写入口：写真值行 + 玩家镜像行 | `g_mark` | 所有改身份 | 直接改 `g_mark`（会绕过 token 清理） |
| `BOTC_FaceMarkSet / FaceTokenSet / ChangeRoleMsg` | `40330` / `40339` / `90357` | 变脸临时改写 / 通知 | `g_mark` + token 205 | 变脸师、身份变化通知 | 判定 |

---

## 二、P0：会直接改变游戏结果

### P0-1 `BOTC_SetSeatRole` 的认知 token 清理被 `g_started` 挡住 → 配板阶段改身份静默失效 [已确认]

- 位置：`scripts/BOTC.galaxy:46208`（清理块入口）、`46278-46288`（清 8/13/49/70/97/118/123/140/179）、`46290-46295`（清 `g_hermitSeat`/`g_hermitBelieveRole`）。
- 现状：

```galaxy
if (ob == g_teller && g_started && oldR >= 0 && oldR != roleIdx) {
    ...
    g_tokOn[(((g_teller * 14) + seat) * 256) + 8] = false;
    ...
}
```

- 问题：随机发牌在**开局前**就打上 8（酒鬼，`:128223`）、49（疯子，`:128414`）、179（隐士，`:125320` / `BOTC_HermitCogSync`）。而 `BOTC_SeatTrueRole` 是 token 优先（`:53496-53546`）。配板 / 确认下发阶段（`g_started == false`）说书人把该座位改成别的角色时，`g_mark` 被写成新角色（`:46375` / `:46413`），但 8/49/179 全部残留 → `BOTC_SeatTrueRole` 仍读回 14/38/174，**新身份对所有判定无效**；同时玩家自己那份魔典已显示新角色（`:46413`），真值行与玩家行互相矛盾。
- 应改用：身份写入口无条件按「换身份 = 旧身份离场」清理认知 token（把 `g_started &&` 从条件里去掉，只保留 `ob == g_teller && oldR != roleIdx`）；死亡的 `dying` 分支已遵循同一原则（`:51308-51318`）。
- 影响面：配板阶段改身份（说书人改角、麻脸巫婆不可能在开局前、但手动配板 / `BOTC_RsApply` 之后手改很常见）→ 整局身份错、能力错、判胜负错。属于「配置即生效」的核心承诺被破坏。
- 建议修复：条件改为 `ob == g_teller && oldR != roleIdx`；对 `oldR == 14/38/93/118/174` 补一次提示，避免说书人以为改成功了但其实只改了显示。

### P0-2 变脸师借到外来者时，`BOTC_SeatTeam` 把真身镇民读成外来者 [已确认]

- 位置：`BOTC_SeatTeam` `:53573`；变脸师可借外来者 `:59566`（`RoleTeam 0 / 1` 都放行）；写入 `g_mark` `:40335`。
- 现状：

```galaxy
int BOTC_SeatTeam (int q) {
    return BOTC_RoleTeam(BOTC_SeatTrueRole(q));
}
```

- 问题：变脸师（117）是镇民，但变脸期间 `g_mark` 被改成借来的角色，`SeatTrueRole` 直接读回该角色。借到**外来者**时，`SeatTeam` 变成 1，所有「按角色类别找镇民」的调用点都把他排除/误算：
  - `BOTC_NextTownsfolk` `:92019-92032`（注释写「真身镇民」，实际按 `SeatTeam`）；
  - `BOTC_HunDunCheck` `:92841`（混沌：被恶魔杀的是不是镇民）；
  - `BOTC_LivingCorpseCountsAlive` `:84816`（赶尸人活尸是否算活）；
  - `BOTC_DxeDrunkValid` `:92392`（店小二醉酒候选必须是善良镇民）；
  - `BOTC_BountyEvilSeatAllowed` `:128600`、`BOTC_RevPick` 系 `:128465` / `:128528`（赏金猎人 / 革命者候选池）。
- 应改用：类别判定统一 `BOTC_RoleTeam(BOTC_SeatRealRole(q))`（等价于新增 `BOTC_SeatCategory(q)`），只有「变脸师当夜在用哪份能力」才读借来的角色。
- 影响面：混沌不触发 / 触发错人、邻居镇民类能力选错座位、店小二与赏金猎人候选池少人、活尸判定错 → 死亡与能力结果错。
- 建议修复：新增 `BOTC_SeatCategory(q)`，把上述 6 处改成它；`BOTC_SeatTeam` 保留为 `SeatCategory` 的别名并在注释里写明「类别≠阵营」。

### P0-3 借用能力绕开 `BOTC_CanWakeAt` 的角色级门槛 [已确认逻辑 / 待实机确认影响]

- 位置：`BOTC_CanWakeAt` `:60091`（`r = g_mark[...] - 1`）、`:60096-60126`（召唤师 150 / 女巫 65 / 巡山人 77 等门槛）；对照 `BOTC_GrantWakeOrder` `:73334-73351` 不经过这些门槛。
- 现状：

```galaxy
r = g_mark[(g_teller * 14) + q] - 1;
...
if (r == 65 && BOTC_HasAbility(q, 65) && !BOTC_WitchCanAct(q)) { return false; }
if (r == 77 && BOTC_HasAbility(q, 77) && g_tokOn[...+98]) { return false; }
```

- 问题：哲学家 / 变脸师改 `g_mark`，所以门槛能命中；食人族（74）、失忆者（73）、说书人【赋予能力】不改 `g_mark`，同一份能力走 `GrantNightOrder`，**这些角色级限制全部不生效**。例：食人族吃到女巫（65）后，只剩 3 名存活时仍可行动；吃到巡山人（77）后，一次性 token 98 的门槛不生效。
- 应改用：把角色级门槛抽成 `BOTC_RoleWakeGate(q, role)`，`CanWakeAt`（用 `g_mark`）与 `GrantWakeOrder`（用 `g_grantRoleBy`）都调用；或让 `GrantWakeOrder` 也过 `CanWakeAt` 的 role 参数版。
- 影响面：借用能力的可用次数 / 可用时机错，直接改变夜晚结果。
- 建议修复：新增按 `role` 参数化的门槛函数，两处共用；补 `role audit` 用例（食人族×女巫 / 失忆者×巡山人）。

### P0-4 自定义死亡 token 的「恶魔击杀」归因由 token 定义角色决定，与凶手/能力来源无关 [已确认，属既定口径但为混用]

- 位置：`BOTC_CustomTokBoundDemon` `:50087-50093`；`BOTC_CustomDeathTokApply` `:50116-50129`、`:50136-50149`、`:50171-50173`。
- 现状：

```galaxy
by = 0;
if (BOTC_CustomTokBoundDemon(t)) { by = 1; }
...
if (by == 1 && BOTC_AbilityWorks(q, 11)) { ... }   // 士兵
blk = BOTC_DeathBlocker(q, kind, by, false);       // 僧侣
...
if (by == 1) { BOTC_NanaLinkCheck(q); }            // 祖母链死
```

- 问题：`by` 只由 token 定义绑定的角色类别决定，与「谁放的、由哪份能力造成」无关。于是：善良角色用自定义「恶魔」token 手动标记死亡 → 触发祖母链死 / 报丧女妖 / 贤者等恶魔击杀派生；自定义「爪牙」token 造成的死亡 → 不触发。内置路径是按**死因 token 行**（`g_deathByDemon`）归因，自定义路径按**定义角色**归因，两套口径并存。
- 应改用：与内置一致，按「本次死亡的来源能力角色」归因（放置入口把来源角色/座位传进来，或用 token 定义里显式的 `byDemon` 档），而不是用绑定角色类别反推。
- 影响面：祖母 22 连死、士兵 11 / 僧侣 9 免死、报丧女妖 131 死亡后能力。
- 建议修复：给 `BOTC_CustomDeathTokApply` 增加 `srcRole` 参数（与 `BOTC_MarkDeathQuietSrc` 一致），`by = RoleTeam(srcRole) == 3`；保留现有「绑定恶魔」作为兜底并提示说书人。

---

## 三、P1：会显示错信息 / 把真实身份泄露给玩家

### P1-1 全员追忆遮罩对 `>= 143` 直接放行，板 13 的 147–150 角色开局即泄露 [已确认]

- 位置：`BOTC_AmnesiaMaskRole` `:46109`；板 13 角色池 `:35359-35373`。
- 现状：

```galaxy
if (g_board != 13 || roleIdx < 0 || roleIdx >= 143) {
    return roleIdx;
}
```

- 问题：板 13 的池子是 `0..150`，只排除了 143–146 与 113/115/116/117/118/119/121/123/124/126。**147 限 / 148 食人魔 / 149 / 150 召唤师 都在池内**，却因为 `roleIdx >= 143` 被原样返回；写镜像行走 `:46372` / `:46396` → 玩家在猜角色前就看到自己的真实角色。
- 应改用：只跳过 143–146（占位卡本身），其余按 `BOTC_RoleTeam` 映射；`>= 143` 不能当「占位卡」判据。
- 影响面：板 13 全部含 147–150 的局，直接泄露真实身份。
- 建议修复：`if (g_board != 13 || roleIdx < 0 || (roleIdx >= 143 && roleIdx <= 146)) return roleIdx;`。

### P1-2 追忆遮罩按「真身」而非「认知身份」选占位卡 [已确认显示错，[待确认] 规则解释]

- 位置：`BOTC_AmnesiaMaskRole` `:46113-46116`；两条写入口 `:46372`（真实 `roleIdx`）与 `:97835` / `:98214`（按 `g_mark` 认知身份）。
- 现状：

```galaxy
if (roleIdx == 14 || roleIdx == 93) { return 143; }   // 一律「失忆的镇民」
if (roleIdx == 38) { return 146; }
if (roleIdx == 118) { return 144; }
```

- 问题：提线木偶（93）允许「以为自己是外来者」（`:40293` 注释、`:90569`），但这里固定映射 143（镇民占位）；同一张座位从不同写入口算出来的占位卡不一致。
- 应改用：占位卡按 `g_mark`（他以为的身份）所属类别映射；`Mask` 只负责「角色索引 → 占位卡」，不承担认知判断，认知判断放在 `PlayerRoleView`。
- 影响面：板 13 的提线木偶 / 酒鬼玩家看到的类别提示错，猜角色方向被误导。
- 建议修复：`BOTC_AmnesiaMaskRole` 改成纯类别映射；`PlayerRoleView` 先取 `BOTC_BelievedRole(seat)` 再映射。

### P1-3 `BOTC_SeatTrueRole` 的 179（是隐士）分支排在所有认知 token 之前 [已确认边界]

- 位置：`:53493-53497`（`g_hermitSeat` / token 179）；对照 `:53505`（118）、`:53526`（8）、`:53530`（140）、`:53533`（70）、`:53541`（123）。
- 问题：座位同时带 179 与 118/8/49 时（说书人手动补标、旧档残留、手改认知后再标木偶），一律读回 174；`BOTC_HasAbility` 再走 `HermitOutsiderAbility`（`:53701`）→ **获得剧本内全部外来者能力**。
- 应改用：与 118/93 一样，先按「明确改变真身的 token」判（118 → 93、8 → 14、49 → 38），179 只作为「隐士认知偏差」而非最高优先。
- 影响面：手动双标 / 旧档时，能力与阵营完全错位（且是「多给能力」，最难被发现）。
- 建议修复：把 179 分支移到 118/8/49 之后，或改成 `179 && !118 && !8 && !49`。

### P1-4 `BOTC_HasAbility` 里「赋予能力」早于「酒鬼/木偶/悟道者借不到能力」闸门 [已确认顺序 / [待确认] 是否应拦]

- 位置：`:53708`（`if (g_grantRoleBy[q] == role + 1) return true;`）与 `:53713`（`if (tr == 14 || tr == 93 || tr == 118) return false;`）。
- 问题：酒鬼 / 提线木偶 / 悟道者通过 70/97/123 借能力会被挡住，但通过 `g_grantRoleBy`（失忆者、说书人【赋予能力】、变脸师嵌套）会在 53708 直接返回 true，永远走不到 53713。同一句注释「这几位借不到能力」实际只对三种 token 成立。
- 应改用：若要贯彻「木偶/酒鬼借不到」，把 `tr` 判定提到 `g_grantRoleBy` 之前（并区分「赋予能力」是显式说书人覆盖，可另设白名单）。
- 影响面：`BOTC_RoleEffInPlay`（`:55346`）会把该角色算成「效果在场」（被动 token、不在场名单随之变化）；部分相克判定走 `HasAbility` 也会误判。
- 建议修复：先明确口径（显式赋予是否覆盖认知偏差），再调整顺序；`role audit` 补一条用例。

### P1-5 和平主义者用「登记层阵营」判善良，又用真身角色给陌客/间谍开后门 [待确认]

- 位置：`BOTC_PacifistAsk` `:87104`。
- 现状：

```galaxy
if (BOTC_SeatRegAlign(q) != 0 && BOTC_SeatTrueRole(q) != 15 && BOTC_SeatTrueRole(q) != 18) {
    return false;
}
```

- 问题：「被处决的是善良玩家」是**真实阵营**判定，这里走的是查验层（`g_pairAlign`），半兽人失足（`127`）/ 蛊雕蛊毒（`198`）/ 革命者伪装都会把善良玩家翻成邪恶 → 不弹窗、直接死；同时为了兼容陌客/间谍又临时读真身角色，两套口径混在一个条件里。
- 应改用：真实阵营 `BOTC_SeatAlign(q) == 0`；陌客/间谍不需要例外（他们本身就是善良）。
- 影响面：善良玩家被处决时是否免死 —— 直接改生死。
- 建议修复：改 `BOTC_SeatAlign`，并补「半兽人失足 + 和平主义者」的规则决策记录。

### P1-6 `BOTC_WakeSkipNow` 把 `NoOtherOf(SeatTrueRole)` 与 `NightOrderOf`（g_mark）混用 [已确认逻辑]

- 位置：`:78587` / `:78590` / `:78593`（复活当夜是否跳过）。
- 现状：

```galaxy
if (BOTC_ProtectTokOn(q, 42) && BOTC_NoOtherOf(BOTC_SeatTrueRole(q)) > 0
        && BOTC_NightOrderOf(q) < BOTC_NoOtherOf(30)) { return true; }
```

- 问题：左边用真身角色（酒鬼=14、木偶=93、哲学家=56、变脸=借来的角色），右边 `NightOrderOf(q)` 用 `g_mark`（酒鬼/木偶/哲学家都是「他以为的身份」）。两边不是同一份角色，比较结果无意义。
- 应改用：要么全用 `g_mark`（实际被唤醒的角色），要么全用 `ActRoleOf`；建议抽 `BOTC_SeatWakeRole(q)` 一处取口径。
- 影响面：被教授/沙巴洛斯/哈迪寂亚复活的认知偏差角色当夜是否补醒。
- 建议修复：`BOTC_NoOtherOf(BOTC_SeatWakeRole(q))`，与 `NightOrderOf` 同源。

### P1-7 发送魔典的真身标签链缺变脸师（205）与直写 174 [已确认显示错]

- 位置：`BOTC_GrimShareRoleText` `:11872-11891`（标签来源只有 70/8/49/97/123/118/140/134/179）。
- 问题：变脸师把真值行写成借来的角色（`:40335`），没有上述任何 token（205 不在链里）→ 说书人发送自己的魔典时显示「占卜师」而不是「占卜师（变脸师）」；同理「魔典直接写 174 的隐士」也不拼括号（注释里明确接受）。说书人据此可能把变脸师当成真占卜师。
- 应改用：标签链补 205（`是变脸师`）与「g_mark 直写 174 但真身 174」；标签口径统一走一个 `BOTC_SeatTrueLabel(q)`。
- 影响面：说书人信息（P1，不泄露给玩家）。
- 建议修复：新增统一标签函数，`GrimShareRoleText` / `SeatRoleStr` 共用。

### P1-8 `BOTC_SeatRoleStr` 只给酒鬼/疯子/悟道者加括号，木偶/哲学家/食人族/炼金术士不加 [已确认显示错]

- 位置：`:50984-50992`。
- 问题：提线木偶（`g_mark` = 他以为的镇民）、哲学家（`g_mark` = 借来的角色）在唤醒提示里直接显示成普通镇民名；说书人看不到「这是木偶/哲学家」的提示（只能去魔典看 token）。
- 应改用：与 P1-7 共用一个「显示名 + 真身标签」函数，覆盖 93/56/74/95/117。
- 影响面：唤醒提示（说书人）读错人。
- 建议修复：`SeatRoleStr` 改为 `RoleNameShown(q) + "（" + TrueLabel(q) + "）"`。

### P1-9 死亡三口径并存：`SeatDead` / `SettledDead` / `PublicDead`，且活尸只认镇民 [待确认]

- 位置：`BOTC_SettledDead` `:50526`、`BOTC_SeatDead` `:50550`、`BOTC_PublicDead` `:50668`、`BOTC_LivingCorpseCountsAlive` `:84796`（`:84816` 要求 `SeatTeam == 0`）。
- 问题：
  1. 判胜负 / 恶魔存活 / 圣洁之魂用 `SettledDead`，能力互动用 `SeatDead`，公开播报用 `PublicDead` —— 三份实现各自维护，僵怖 / 待复活 / 活尸分支都要在三处对齐；
  2. 赶尸人活尸只对「角色类别 = 镇民」生效（`:84816`），外来者尸体被排除；文档 / 角色能力文本是否支持这个收窄需要确认。
- 应改用：一个内部状态机（`g_deadState`）派生三个只读访问器，分支只写一处；活尸的类别条件按角色文本决定（若应为「任意善良玩家」就改 `SeatAlign`）。
- 影响面：判胜负人数、被唤醒资格、公开显示。
- 建议修复：先补「活尸类别」规则结论，再做状态机重构（本轮不动）。

### P1-10 `BOTC_RoleInPlay`（RealRole）与 `BOTC_RoleCogSeenInPlay`（TrueRole + g_mark）对变脸师的分工留下空洞 [已确认逻辑]

- 位置：`BOTC_RoleInPlay` `:55312-55326`（`SeatRealRole`）、`BOTC_RoleCogSeenInPlay` `:55382-55402`。
- 问题：变脸师借到 X 时，`RoleInPlay(X)` 与 `RoleCogSeenInPlay(X)` 都是 false，但魔典上明明写着 X。随机不在场身份 / 伪装池（`BOTC_RoleForTeamNotInPlay`）可能再发一次 X → 场上出现两张同名卡（一张是变脸师临时卡）。注释里只对「酒鬼/木偶/悟道者」做了说明，没覆盖变脸。
- 应改用：新增 `BOTC_RoleShownOnGrim(r)`（按 `g_mark`）供「不在场身份 / 伪装池」排除，`RoleInPlay` 继续只表真身。
- 影响面：不在场身份 / 间谍寡妇伪装池出现重复角色（信息矛盾）。
- 建议修复：伪装池与不在场身份统一走「真身 + 魔典显示」两者的并集。

### P1-11 唤醒提示与 `BOTC_CanWakeAt` 对「说书人自己那一格」口径不同 [已确认]

- 位置：`BOTC_ActRoleOf` `:73102-73107`（p==1 认 `g_tellCastRole` / `g_pdRole`）、`BOTC_HasAbility` `:53692`（只认 `g_pdRole`）、`BOTC_SeatTrueRole(1)` 在 `g_mark` 为 0 时返回 -1（`:53487-53489`）。
- 问题：说书人用【使用技能】临时扮演角色时，`ActRoleOf(1)` 有角色、`HasAbility(1, role)` 为 false、`SeatTrueRole(1)` 为 -1；任何走 `HasAbility` 的相克 / 被动 / 目标合法性判定都会把说书人当「没有能力的人」。
- 应改用：说书人扮演层在 `HasAbility` 里也读 `g_tellCastRole`（或统一由 `ActRoleOf` 派生）。
- 影响面：-t 测试 / 说书人代跑能力时的判定不一致（不是正式对局，但会误导验收）。
- 建议修复：`HasAbility` 增加 `q == 1 && g_tellCastRole == role + 1` 分支。

### P1-12 自定义角色在「追忆 / 身份同步 / 非唤醒节点」等索引区间仍是 172 硬边界 [已确认边界，实际影响小]

- 位置：`BOTC_AmnesiaSyncSeat` `:46146`（`roleIdx > 172`）、`BOTC_XaanSetupSync` `:55421-55422`（外来者只数 `0..172` 与 174）、`BOTC_GrantLostByRoleChange` `:39948`（`old <= 172 || old == 182`）。
- 问题：自定义角色（301..500）与 DLC（501..1000）在这些「按角色索引区间」的分支里被当成「不存在 / 不是该类别」；`AmnesiaSyncSeat` 因板 13 不含自定义角色暂无影响，但 `XaanSetupSync`（限 147）在板 7 里数外来者会漏掉自定义外来者，进而**算错触发夜**。
- 应改用：区间判断改 `BOTC_RoleIdValid` + `BOTC_RoleTeam`，不要再用 `<= 172` 代替「内置角色」。
- 影响面：限的触发夜、借来能力回收的提示、夜序键。
- 建议修复：抽 `BOTC_RoleIsBuiltinPlayable(r)` 与「按 team 判类别」两个助手，逐处替换。

### P1-13 自定义角色 team 4/5（传奇/奇遇）占座时按「善良」参与判胜负 [待确认]

- 位置：`BOTC_RoleTeam` `:53419`、`BOTC_RoleAlign` `:53429`（team 4/5 的 `g_roleAlign` 默认 0）、`BOTC_CheckWin` `:94563`、`BOTC_SettledDead` 判胜循环、`BOTC_EvilTotalAll` `:53809`。
- 问题：自定义角色可以设成 team 4/5（`CRolesLoadBank` `:117458-117463`），`RoleAlign` 落在 0 → 判胜时算善良；若说书人把传奇/奇遇卡发给某个座位，善良阵营永远差一人，邪恶也无法通过「杀光善良」结束。
- 应改用：判胜 / 邪恶计数只认 `RoleTeam 0..3`，team 4/5 单独处理（不进玩家胜负统计）。
- 影响面：生存人数与胜负判定。
- 建议修复：在 `CheckWin` 与 `EvilTotalAll` 里显式跳过 team 4/5，并提示说书人。

### P1-14 军团（94）「既恶魔又爪牙」的补丁散落在 30+ 处 `RoleTeam == 2` 判定里 [待确认漏点]

- 位置：抽样 `:131658`（已补 `|| TrueRole == 94`）、`:129538`、`:88411`，对照 `:78157`（`RoleTeam(...) != 2` 未见 94 例外）。
- 问题：「是否爪牙」没有统一访问器，靠每处手写 `RoleTeam(...) == 2 || TrueRole(...) == 94`；漏一处就影响传教士 / 吟游诗人 / 公告员 / 投票类判定。
- 应改用：统一 `BOTC_IsMinionLike(q)`（已有雏形 `BOTC_RegIsMinionLike` `:55271`，但它按登记层），并让所有「爪牙」判定走它。
- 影响面：军团局的能力目标与投票统计。
- 建议修复：新增 `BOTC_SeatIsMinionLike(q)`（真身层），逐一替换。

---

## 四、P2：命名 / 重复访问器（暂无行为错误）

| 编号 | 位置 | 问题 | 建议 |
| --- | --- | --- | --- |
| P2-1 | `BOTC_SeatTeam` `:53573`（355 处调用） | 名字是「阵营」，语义是「角色类别」；与 `SeatAlign` 成对出现时极易误用（P0-2 就是典型后果） | 改名 `BOTC_SeatCategory`，`SeatTeam` 保留 alias 并标注 deprecated |
| P2-2 | `BOTC_WinAlignOf` `:53986` | 与 `BOTC_SeatAlign` 完全同义，多一层间接 | 合并，只留 `SeatAlign`（或反过来只留 `WinAlignOf`） |
| P2-3 | `BOTC_RoleTrueInPlay` `:55355` | 与 `BOTC_RoleInPlay` 同义（注释已承认「直接复用」） | 删除其一 |
| P2-4 | `BOTC_SeatRealRole` `:53559` vs `BOTC_SeatTrueRole` `:53483` | 「Real」才是真身，「True」反而是魔典显示+认知还原；20+ 处只差一个词 | 改名 `BOTC_SeatIdentityRole`（真身）与 `BOTC_SeatCardRole`（魔典牌） |
| P2-5 | 索引硬编码 | `172/173/174/181/143..146` 散落 `:53518`、`:53780`、`:54137`、`:90623`、`:128465`、`:46146` | 抽 `c_roleBuiltinMax` / `c_rolePlaceholderMin/Max` / `c_roleHermit` 常量，配 `BOTC_RoleIsPlayable` |
| P2-6 | 登记层 8 个入口 | `PairTeam/PairAlign/PairSeenRole` + `ViewTeam/ViewAlign/ViewSeenRole` + `SeatRegTeam/SeatRegAlign/RegRoleOf` 并存，缺「该用哪个」的文档 | 统一为 `BOTC_SeatReg*(ob,q)`，无 `ob` 的旧接口标注为「说书人视角」并限制调用面 |
| P2-7 | 追忆三入口 | `AmnesiaMaskRole`（映射）/ `PlayerRoleView`（含隐士）/ `AmnesiaSyncSeat`（写 g_mark）职责重叠，两个调用点分别传 `roleIdx` 与 `g_mark` | 收敛为 `Mask(role)` + `View(seat)` 两层，写回只走 `SetSeatRole` |
| P2-8 | `BOTC_SeatAbilityLost` `:53623` | 先用 `ActRoleOf`、再回落 `g_mark` 判「一次性已用」，等于同时认两个角色 | 明确只认「当前能力角色」，回落逻辑加注释或删掉 |
| P2-9 | `BOTC_SeatTrueRole` `:53483` | 单函数承担「真身还原 + 认知还原 + 变脸读取」三件事，注释长达 70 行 | 拆 `SeatIdentity`（真身）/ `SeatBelieved`（认知）/ `SeatBorrowed`（变脸），三者组合出旧接口 |
| P2-10 | `g_hermitSeat` `:2164` 附近（单值） | 无神论者局可能有多个隐士，靠 token 179 兜底；`PlayerRoleView` `:46134` 已兼容，但其它读 `g_hermitSeat` 的地方（`:46291`、`:44753`、`:91012`）只认一个 | 改为「隐士座位列表」或全部走 `BOTC_IsHermitSeat(q)` |

---

## 五、建议的统一命名 / 访问器分层（本轮不改代码）

```
L0 角色属性（只吃角色索引）
   BOTC_RoleTeam(r) / BOTC_RoleAlign(r) / BOTC_RoleName(r)
   BOTC_RoleIsBuiltin(r) / BOTC_RoleIsPlayable(r) / BOTC_RoleIsPlaceholder(r)

L1 座位身份（真值行）
   BOTC_SeatIdentity(q)     ← 现 SeatRealRole（真身，含变脸还原）
   BOTC_SeatCardRole(q)     ← 现 g_mark（魔典上写的那张牌）
   BOTC_SeatBelievedRole(q) ← 现 BelievedRole / g_mark 的认知分支

L2 阵营
   BOTC_SeatTrueAlign(q)    ← 现 SeatAlign（真实）
   BOTC_SeatPerceivedAlign(q) ← 现 PerceivedAlign（认知）
   BOTC_SeatWinAlign(q)     ← 判胜负（与 TrueAlign 同实现，保留语义词）

L3 类别（原 SeatTeam）
   BOTC_SeatCategory(q)     = RoleTeam(SeatIdentity(q))
   BOTC_SeatIsMinionLike(q) = Category==2 || 军团 94
   BOTC_SeatIsDemon(q)      = Category==3

L4 能力
   BOTC_SeatOwnsAbility(q, r)   ← 现 HasAbility（事实：有没有）
   BOTC_SeatAbilityWorks(q, r)  ← 现 AbilityWorks/SkillWorks（这次生不生效）
   BOTC_SeatAbilityLost(q)      ← 一次性/失能

L5 查验（必须带观察者）
   BOTC_SeatRegTeamFor(ob, q) / RegAlignFor / RegRoleFor
   BOTC_SeatViewTeamFor(ob, q) / ViewAlignFor / ViewRoleFor
   BOTC_SeatReg*(q) 仅作为「说书人视角」的薄封装，且注释禁止在能力判定里使用

L6 生死
   BOTC_SeatDeadInternal(q) / BOTC_SeatDeadSettled(q) / BOTC_SeatDeadPublic(q)

L7 夜序
   BOTC_SeatWakeRole(q)   ← 决定「今晚按谁醒」的唯一口径（g_mark + 疯子/小怪宝）
   BOTC_SeatWakeOrder(q)  ← 现 NightOrderOf
   BOTC_RoleWakeGate(q, r)← 角色级门槛（女巫/巡山人/召唤师…），主路径与借用路径共用

L8 写入口
   BOTC_SetSeatRole(ob, seat, role)  ← 唯一写入口，任何来源都走它
   BOTC_SetSeatBelief(seat, role)    ← 只改认知层（Insider：酒鬼/木偶/悟道者/隐士）
```

落地顺序建议（下一轮再做）：先做 P0-1（token 清理门槛）与 P1-1（追忆遮罩），再抽 `L3 类别` + `L7 夜序` 两个访问器替换 6 + 3 个调用点，最后做 P2 改名（保留 alias 一个版本，避免大范围不可审的 diff）。

---

## 六、本轮未做 / 需要决策的点

- 未执行 `check` / `build` / `inspect` / `selftest`（只读审计，按要求不动代码、不构建）。
- 需要说书人 / 规则侧拍板的三处口径：
  1. 半兽人「失足」是否应当影响和平主义者（P1-5）；
  2. 说书人【赋予能力】是否应当穿透「酒鬼/提线木偶/悟道者借不到能力」（P1-4）；
  3. 自定义死亡 token 的「恶魔击杀」归因按定义角色还是按来源能力（P0-4）。
- 军团 94 的漏点（P1-14）只做了抽样，建议单独跑一次全量 `RoleTeam(...) == 2` 清单核对。
