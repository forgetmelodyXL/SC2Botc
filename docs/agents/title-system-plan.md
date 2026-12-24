# 称号系统 · P0「完美毕业」实现说明

返回 [AGENTS.md](../../AGENTS.md)、[ui-and-sessions.md](ui-and-sessions.md)、[regression.md](regression.md)。

面向维护者的落地说明：为什么只有一个显示点、`title` 段怎样存、判定与授予在哪些函数里完成。
规则口径以本文件与 [regression.md](regression.md) 的「称号系统」一节为准。

## 1. 范围

- P0 只有第一个称号「完美毕业」，发放给**说书人账号**，按账号跨局保留。
- 与现有「说书人等级」（`BOTC_TellerTitle()`，按声望 `stats/rep` + 说书人场次 `stats/s`）并存：
  等级继续显示在选板页顶部「称号：」行，成就称号只做公聊前缀，两者互不改写。
- 不做称号面板、不做新窗口、不做跨局累计以外的排行或展示入口。

## 2. 显示（唯一落点）

| 位置 | 走哪个函数 | 是否带称号 |
| --- | --- | --- |
| 选剧本页公聊说话人 | `BOTC_NameSubstText()` → `BOTC_SayNameText()` | 是（`g_boardOpen`） |
| 名册 / 顶部「称号：」/【玩家配置】/ 场次播报 / 换说书人列表 / 魔典与面板标题 / 弹条 / 结算与复盘 | `BOTC_PlayerNameText()` 及其调用方 | 否 |
| 进入剧本后（取名 / 准备 / 对局 / 结算）的任何发言 | `BOTC_SayNameText()` 的非 boardOpen 分支 | 否 |

- `BOTC_SayNameText(seat)` 先按 `BOTC_PosOf()` 找到逻辑位置，再按 `g_who[pos]` 取**账号**的称号前缀：
  前缀插在 `BOTC_NameTag()` 之后，得到「[说书人] 完美毕业 张三」而不是「完美毕业 [说书人] 张三」。
  普通玩家在选板页没有编号标签，结果是「完美毕业 张三」。
- `BOTC_PlayerNameText()` 本体保持原样：系统公告里的「玩家N」占位名、魔典、结算面板都直接读它。
- 授予 / 重复获得后只 `g_chatVer = g_chatVer + 1`，由 `BOTC_ChatRender()` 的版本比对触发聊天窗重绘。

## 3. 存储：`BOTCSave2` 的 `title` 段

```
title/n        已用槽位数 0..16
title/t0..t15  槽位里的称号 id（当前只有 1 = 完美毕业）
title/c{id}    该称号累计获得次数（> 0 即视为拥有）
```

- 按账号跨局保留，旧档缺段 = 无称号；`n` 为负或超过 16 时按 0 / 16 读取，未知 id 只跳过。
- **不并入** `acct` 的 14 键校验和：`BOTC_AcctHash()` / `BOTC_AcctDigest()` 仍只算原 14 个键，
  称号不计入 `acct/sig`（称号不是经济数据，改档不影响校验结论）。
- `tools/bank_audit.py` 的 `KNOWN_KEYS["title"]` 已登记 `n`、`t0..t15`、`c1..c16`；
  漏登记会让正常存档被列为「未登记键」。
- 写盘统一走 `BOTC_BankEnsure()` → 改键 → `BOTC_AcctSeal()` → `BankSave()`，与现有约定一致。

## 4. 判定与授予

| 条件 | 实现 |
| --- | --- |
| 板号 = 18 | 开局快照 `g_titleBoardOk`（`BOTC_TitleGameBegin()`） |
| 12 名真实玩家 | `BOTC_TitleHumanSeatsOk()`：座位 2..13 全部 `g_seatOn` 且 `BOTC_SeatHasHuman()` |
| 全程无传奇 / 奇遇 | 开局快照 `g_titleLegacyN`（`g_legacyOn` 里 team 4/5 数量，含 183）；局中 `BOTC_LegacyRowToggle()` 打开过就 `g_titlePolluted`，但 `BOTC_TitleMidJoinExempt()` 放行的小提琴手（183）不计污染 |
| 天数 ≥ 3 | 授予时读 `g_dayNum` |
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
  里关掉；选板页点板 18 时给一条提示，正式开局时若仍开启再私聊说书人一条。
- 判定主体是纯函数 `BOTC_TitleGradOk()`（单测直接执行条件矩阵），
  `BOTC_TitleAwardOnRestart()` 只在说书人点【重新开始】时调用一次。
- 封盘报告在 `BOTC_TitleFinalize()`：逐条私聊 6 项条件 + `5 分评分进度：X/6` +
  退出 / 换说书人的作废项。
- 首次授予：公屏播报「【称号】… 达成全部条件，获得称号「完美毕业」！」；
  重复获得：不公告，`BOTC_TitleBump()` 累计次数并私聊说书人「已拥有」。
- 说书人已离开 / 不是真人 / 平局封盘（`g_winDraw`）都不发放。

## 5. 重置边界

- `BOTC_ResetGameVars()`：清 `g_titleLive` / 快照 / 评分计数 / 污染 / 手动胜利。
- `BOTC_BoardOpen()`：额外清 `g_titleSwap` / `g_titleQuit`——它们跨发牌、取消开始保留，
  只有回到新一轮选板才算新局；这样「局中途换过说书人 / 有人退出」不会被重新发牌洗掉。

## 6. 测试

`tools/tests/test_title_perfect_graduation.py`：

- 条件矩阵（10 种单条件失败 + 边界）；
- 评分计数与去重（结构守卫：写在 `BankSave` 之后、`g_ratedP` 之后、`pt > 0` 之前）；
- Bank 缺段 / 负 `n` / `n > 16` / 满槽 / 未知 id；
- 审计未知键（`title` 段正常键不算未登记，`title/zzz` 算）；
- 显示只在 `g_boardOpen`、说书人前缀在标签之后、`BOTC_PlayerNameText()` 未被改；
- 称号名截断（4 个汉字、ASCII、混排、空串）；
- 重复获得不公告、首次公告、说书人已离开不发放；
- 流程接线（点击回调记手动胜、封盘报告、重开授予、污染 / 退出 / 换说书人标记、重置）。
- 小提琴手局中免污染：开局带 183 仍计入快照、局中 183 不打标记、局中其它传奇 / 奇遇仍打标记、
  开局前与已封盘不记账、`BOTC_TitleMidJoinExempt()` 只放行 183。
