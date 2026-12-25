# 称号系统 · P0「完美毕业」实现说明

返回 [AGENTS.md](../../AGENTS.md)、[ui-and-sessions.md](ui-and-sessions.md)、[regression.md](regression.md)。

面向维护者的落地说明：为什么只有一个显示点、`title` 段怎样存、判定与授予在哪些函数里完成。
规则口径以本文件与 [regression.md](regression.md) 的「称号系统」一节为准。

## 1. 范围

- P0 只有第一个称号「完美毕业」，发放给**说书人账号**，按账号跨局保留。
- 与现有「说书人等级」（`BOTC_TellerTitle()`，按声望 `stats/rep` + 说书人场次 `stats/s`）并存：
  等级继续显示在选板页顶部「称号：」行，成就称号只做公聊前缀，两者互不改写。
- P1（2026-12-25）把切换入口放进现有【玩家配置】面板，**不新建称号面板、不加选剧本页独立按钮**，
  也不做跨局累计以外的排行或展示入口。

## 2. 显示（唯一落点）

| 位置 | 走哪个函数 | 是否带称号 |
| --- | --- | --- |
| 选剧本页公聊说话人 | `BOTC_NameSubstText()` → `BOTC_SayNameText()` | 是（`g_boardOpen`） |
| 名册 / 顶部「称号：」/【玩家配置】/ 场次播报 / 换说书人列表 / 魔典与面板标题 / 弹条 / 结算与复盘 | `BOTC_PlayerNameText()` 及其调用方 | 否 |
| 进入剧本后（取名 / 准备 / 对局 / 结算）的任何发言 | `BOTC_SayNameText()` 的非 boardOpen 分支 | 否 |

- `BOTC_SayNameText(seat)` 先按 `BOTC_PosOf()` 找到逻辑位置，再按 `g_who[pos]` 取**账号**的称号前缀：
  前缀插在 `BOTC_NameTag()` 之后，得到「[说书人] 完美毕业 张三」而不是「完美毕业 [说书人] 张三」。
  普通玩家在选板页没有编号标签，结果是「完美毕业 张三」。
- 前缀取的是**当前选择的称号**（`title/sel`，见第 7 节）：老档缺 `sel` 时回退到槽位里第一个已获得的称号，
  显式选「不显示称号」（`sel = 0`）时前缀为空。
- `BOTC_PlayerNameText()` 本体保持原样：系统公告里的「玩家N」占位名、魔典、结算面板都直接读它。
- 授予 / 重复获得后只 `g_chatVer = g_chatVer + 1`，由 `BOTC_ChatRender()` 的版本比对触发聊天窗重绘。

## 3. 存储：`BOTCSave2` 的 `title` 段

```
title/n        已用槽位数 0..16
title/t0..t15  槽位里的称号 id（当前只有 1 = 完美毕业）
title/c{id}    该称号累计获得次数（> 0 即视为拥有）
title/sel      当前显示的称号 id（0 = 不显示称号；缺 key = 老档，按第一个已获得称号显示）
```

- 按账号跨局保留，旧档缺段 = 无称号；`n` 为负或超过 16 时按 0 / 16 读取，未知 id 只跳过。
- `sel` 只接受 0 或**自己已拥有**的称号（`BOTC_TitleSetSel()`），未拥有的 id 直接拒绝、不写键；
  负数按 0 读；`sel` 指向的称号已经不在身上时按「不显示」处理，不会顶替成别的称号。
- **不并入** `acct` 的 14 键校验和：`BOTC_AcctHash()` / `BOTC_AcctDigest()` 仍只算原 14 个键，
  称号（含 `sel`）不计入 `acct/sig`（称号不是经济数据，改档不影响校验结论）。
- `tools/bank_audit.py` 的 `KNOWN_KEYS["title"]` 已登记 `n`、`sel`、`t0..t15`、`c1..c16`；
  漏登记会让正常存档被列为「未登记键」。
- 写盘统一走 `BOTC_BankEnsure()` → 改键 → `BOTC_AcctSeal()` → `BankSave()`，与现有约定一致。

## 4. 判定与授予

| 条件 | 实现 |
| --- | --- |
| 板号 = 18 | 开局快照 `g_titleBoardOk`（`BOTC_TitleGameBegin()`） |
| 12 名真实玩家 | `BOTC_TitleHumanSeatsOk()`：座位 2..13 全部 `g_seatOn` 且 `BOTC_SeatHasHuman()` |
| 全程无传奇 / 奇遇 | 开局快照 `g_titleLegacyN`（`g_legacyOn` 里 team 4/5 数量，含 183）；局中 `BOTC_LegacyRowToggle()` 打开过就 `g_titlePolluted`，但 `BOTC_TitleMidJoinExempt()` 放行的小提琴手（183）不计污染 |
| 天数 ≥ 3 | 封盘快照 `g_titleDayFinal`（`BOTC_TitleFinalize()` 里冻结 `g_dayNum`） |
| 封盘存活 ≤ 3 | `BOTC_TitleFinalize()` 里取一次 `BOTC_AliveCountTrue()` 存 `g_titleAliveFinal` |
| 手动宣布善良 / 邪恶胜 | `BOTC_WinAdminClick()` 点击回调置 `g_titleManualWin`（平局不置） |
| ≥ 6 人各打 5 分 | `BOTC_RateSubmit()` 写盘成功后累计 `g_titleRate5`（只认 `g_titleTellerPid`） |
| 无真人退出 / 换说书人 | `BOTC_TitleMarkLeave()` / `g_titleSwap`，任一为真即整局作废 |

- 两种时机分开判定（用户 2026-12-25）：
  - **开局配板阶段**：只认 `BOTC_TitleGameBegin()` 的快照 `g_titleLegacyN`，
    `BOTC_TitleLegacyOnCount()` 统计全部 team 4/5（含 183、含板 18 默认开启的 182），
    所以开局就带小提琴手同样拿不到称号。
  - **局中中途加入**：`BOTC_TitleLegacyPollute()` 只在对局进行中记账；
    `BOTC_TitleMidJoinExempt(r)` 目前只对 183 返回真（免污染，开了又关也免），
    177 天使 / 182 骗人精 / 178 革命者等其它传奇与奇遇局中打开仍算污染。
  - 开局前开 / 关（含 182 默认开启后手动关掉）不经过污染记账，只由开局快照裁定。
- 板 18 默认开启的 182 骗人精算「开启了传奇」：不改 `g_boardLegacy` 数据，由说书人在【添加传奇角色】
  里关掉；称号获取提示改在**进入剧本**时随 `BOTC_GraduationIntroHints()` 私聊说书人一条
  （2026-12-25 起不再在选板页弹本地提示），正式开局时若仍开启再由 `BOTC_TitleGameBegin()` 私聊一条。
- 判定主体是纯函数 `BOTC_TitleGradOk()`（单测直接执行条件矩阵）；授予入口是
  `BOTC_TitleAwardTry()`，**结算阶段随评分实时触发**（见下）。
- 封盘报告在 `BOTC_TitleFinalize()`：冻结硬条件（`g_titleAliveFinal` / `g_titleDayFinal`、
  说书人 `g_titleTellerPid`）后逐条私聊 6 项条件 + `5 分评分进度：X/6` +
  退出 / 换说书人的作废项。
- 授予时机（用户 2026-12-25 改）：封盘只冻结硬条件，不等【重新开始】。之后评分陆续到达，
  `BOTC_RateSubmit()` 在 `g_titleRate5` 加一之后立刻调 `BOTC_TitleAwardTry()`；
  **第 6 个 5 分到达且其余条件全部满足时就当场授予**并往公聊发一条
  「【称号】… 达成全部条件，获得称号「完美毕业」！」（沿用系统信息前缀与句末感叹号）。
- 同一局只处理一次：`g_titleAwarded` 在写盘前先置真，所以同局最多一次授予 / 累计，
  公聊公告也因此最多一条；条件还差（例如只到 5/6）时不置位、不作废，继续等后面的评分。
  评分满 6 之后又来第 7、8 个 5 分只静默跳过，不再写盘、不再播报。
- 【重新开始】只做兜底：`BOTC_TitleAwardOnRestart()` 现在只是一层
  `if (!g_titleLive) return;` → `BOTC_TitleAwardTry();` → `g_titleLive = false;`，
  自己不发公告；`g_titleAwarded` 已为真时兜底也不会再播。正常路径（6 人都打完了）在这里不会再有任何输出。
- 重复获得（同一说书人账号已拥有该称号）**完全静默**：不公聊、不私聊、不字幕、不再提示「已拥有」，
  `BOTC_TitleBump()` 只把 `title/c{id}` 的累计次数加一。
- 平局封盘（`g_winDraw`，含说书人退出后的平局）不授予：`BOTC_TitleFinalize()` 提前返回，
  `BOTC_TitleAwardTry()` 里也有一道显式拦截。说书人已离开 / 不是真人同样不发放。

## 5. 重置边界

- `BOTC_ResetGameVars()`：清 `g_titleLive` / `g_titleAwarded` / 快照（含 `g_titleDayFinal`）/
  评分计数 / 污染 / 手动胜利。
- `BOTC_TitleGameBegin()`：正式开局重新拍快照时同时把 `g_titleAwarded` 与 `g_titleDayFinal` 复位，
  保证「一局只授予一次」只在本局内生效。
- `BOTC_BoardOpen()`：额外清 `g_titleSwap` / `g_titleQuit`——它们跨发牌、取消开始保留，
  只有回到新一轮选板才算新局；这样「局中途换过说书人 / 有人退出」不会被重新发牌洗掉。

## 6. 测试

`tools/tests/test_title_perfect_graduation.py`：

- 条件矩阵（10 种单条件失败 + 边界）；
- 评分计数与去重（结构守卫：写在 `BankSave` 之后、`g_ratedP` 之后、`pt > 0` 之前，
  且第 6 个 5 分之后立刻调 `BOTC_TitleAwardTry()`）；
- 授予时机：第 6 个 5 分到达即授予且公聊公告一条、第 7 / 8 个 5 分零播报零写盘、
  评分未满 6 人不授予也不置 `g_titleAwarded`、重复获得零播报（不公聊 / 不私聊）、
  重开兜底不重复公告、条件不满足（人数 / 传奇污染 / 天数 / 存活 / 平局 / 换说书人 /
  退出 / 非手动胜负 / 非板 18）时不授予、说书人已离开不授予、全脚本只有两个
  `BOTC_TitleAwardTry()` 调用点且公告只写在它里面；
- Bank 缺段 / 负 `n` / `n > 16` / 满槽 / 未知 id；
- 审计未知键（`title` 段正常键不算未登记，`title/zzz` 算）；
- 显示只在 `g_boardOpen`、说书人前缀在标签之后、`BOTC_PlayerNameText()` 未被改；
- 称号名截断（4 个汉字、ASCII、混排、空串）；
- 流程接线（点击回调记手动胜、封盘冻结存活数 / 天数并报告、重开兜底、污染 / 退出 /
  换说书人标记、重置与开局复位）。
- 小提琴手局中免污染：开局带 183 仍计入快照、局中 183 不打标记、局中其它传奇 / 奇遇仍打标记、
  开局前与已封盘不记账、`BOTC_TitleMidJoinExempt()` 只放行 183。

`tools/tests/test_title_menu_p1.py`（P1 切换入口，35 条）：

- 存储：缺 `sel` 回退第一个已获得、显式 0 不回退、选中项生效、失效项不顶替、负数按 0、
  只接受 0 / 已拥有、`acct` 校验和与 `BOTC_AcctHash()` 不含 `sel`；
- 前缀：选剧本页按当前选择、老档回退、选了不显示时为空、局中一次都不读 `title`；
- 点选：写 `title/sel` + `BOTC_AcctSeal()` + `BankSave()` + `g_chatVer` + 重建按钮、局中拒绝并提示、
  未拥有拒绝、只写点击者自己的 bank（说书人没有代改他人的路径）；
- 列表：随已获得数量扩展（1 / 16 个称号）、没有称号整块隐藏、局中整块隐藏、选中项加 `> ` 前缀、
  按钮文案不写死称号名；
- 接线：面板建 17 颗隐藏按钮、打开面板重建、`BOTC_ClickDo` 分发、只在 `g_boardOpen` 渲染、
  先 seal 后 save、没有独立的称号入口按钮 / 面板；
- 审计：`KNOWN_KEYS["title"]` 含 `sel`，正常档不刷未登记键。

## 7. P1 · 称号切换入口（【玩家配置】）

| 项 | 实现 |
| --- | --- |
| 入口 | 现有【玩家配置】面板（`g_jrDlg[p]`）下半部分，说明行 `g_jrTitleLbl[p]` + 按钮网格 `g_jrTitleBtn` / `g_jrTitleBtnId`（`p * c_titleMenuMax + i`） |
| 列表内容 | 第一项固定「不显示称号」（id 0），其后按 `title/t0..t15` 槽位顺序列**自己已获得**的称号（`BOTC_TitleCountOf() > 0`） |
| 扩展方式 | 按钮数量上限 `c_titleMenuMax = 17`（1 + 16 个称号槽），内容全部来自 `BOTC_TitleName()` / `title` 段，UI 不写死任何称号名 |
| 无称号 | 整块（说明行 + 全部按钮）隐藏，比「空下拉框置灰」少一屏，也不会出现能点但没反馈的项 |
| 局中 | `!g_boardOpen` 时整块隐藏；万一收到点击，`BOTC_TitlePick()` 拒绝并提示「称号只能在选剧本页切换，进入剧本后不能修改。」 |
| 归属 | 按钮按物理玩家各建一份（`PlayerGroupSingle(p)`），点击者 `p` 就是写盘账号；说书人没有代改别人的入口，自己的称号也在自己那份面板里改 |
| 写档 | `BOTC_TitleSetSel()` → `BOTC_AcctSeal()` → `BankSave()`；随后 `g_chatVer += 1` 并按 P0 路径对本人的聊天窗 `BOTC_ChatRender(p)`，前缀当场生效（其他人按版本号在下一条消息时跟上），不需要重开面板或重进地图 |
| 当前选择 | 按钮文案加 `> ` 前缀标记当前项；说明行显示「当前「称号名」」/「当前不显示」 |

- 相关函数：`BOTC_JrTitleRender()`（重建）、`BOTC_JrTitleSetBtn()` / `BOTC_JrTitleHideAll()`（单颗 / 整块）、
  `BOTC_JrTitleClick()`（点击分发）、`BOTC_TitlePick()`（写档 + 刷新）、
  `BOTC_TitleSelRaw()` / `BOTC_TitleSelGet()` / `BOTC_TitleSetSel()`（读写与回退）。
- `BOTC_JrOpen()` 每次打开面板都调 `BOTC_JrTitleRender(p)`，所以授予后 / 换局后的列表自动跟上。

