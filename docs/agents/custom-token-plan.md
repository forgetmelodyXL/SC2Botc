# 自定义角色 token 方案（方案稿 · 待开发确认）

返回 [AGENTS.md](../../AGENTS.md)。相关现状见 [architecture.md](architecture.md)、[roles.md](roles.md)、[role-index.md](role-index.md)、[ui-and-sessions.md](ui-and-sessions.md)、[game-flow.md](game-flow.md)、[regression.md](regression.md)。

> **状态：方案稿，只做设计，未改源码。**
> 基线：`origin/main` = `5895b9f`（`scripts/BOTC.galaxy` 136,219 行）。
> 本文所有行号按该基线标注，实现时以代码为准。
> 本轮不执行 `build` / `inspect` / 实机验证，也不改 `scripts/BOTC.galaxy`。
> **用户 2026-12-26 已拍板 4 条口径**（死因归「夜间·其他 / 白天·非恶魔」、每角色最多 3 枚、醉酒中毒合并一档、仅说书人可放置），已写死进 §3、§4、§6、§8.0，不再作为待确认项。

## 0. 结论摘要

| 序号 | 结论 | 关键理由 |
| --- | --- | --- |
| 1 | token **槽位存储不能直接扩容成一块大数组** | `g_tokOn` 已是 `bool[50176]`（14×14×256），Galaxy 单数组上限 65536 → 每行最多约 334 槽；再乘 196 行必爆 |
| 2 | 采用**双块存储**：`0..255` 继续用 `g_tokOn`，新增 `g_cTokOn` 承载 `256..511` | 保持现有 1512 处 `* 256` 步长**一行不动**，风险最低；两块各自 < 65536 |
| 3 | ID 区间：`0..231` 内置已用 / `232..255` 内置预留 / `256..447` 自定义角色 token / `448..511` 原创 DLC 预留 | 与角色区间 `0..300 / 301..500 / 501..1000` 一一对应，且留未来第三块（`512..767`）扩展位 |
| 4 | 自定义 token **动态分配**，不按角色 ID 做算术映射 | 板 7 最多 128 个自定义角色（[L39498](../../scripts/BOTC.galaxy#L39498)），200 角色 × 多 token 远大于池容量，只能按"当前剧本在场角色"分配 |
| 5 | 能力只有 3 档：死亡 / 复活 / 醉酒中毒（外加默认「无」），**全部复用现有判定点**，不新写结算 | 现有死亡、复活、中毒 / 醉酒各自已有唯一收口（`BOTC_SeatDead` / `BOTC_PendingRevive` / `BOTC_SeatIsPoisonedOther` + `BOTC_SeatIsDrunkRaw`） |
| 6 | 默认「无」的 token 必须**物理隔离**：不进任何判定函数，只进显示与放置 | 否则"默认无逻辑"会被现有 token 白名单（如 224）意外带进唤醒 / 胜负链路 |
| 7 | 建议拆 6 个版本交付，先落"存储与区间"（零行为变化），再落 UI，最后逐档接自动化 | 一次只改一个功能；存储层是所有后续的前置依赖 |

**总体建议**：V1（存储与 ID 区间，不可见）→ V2（定义与持久化 + 编辑器入口）→ V3（面板分类页与放置 / 显示）→ V4（死亡）→ V5（复活）→ V6（醉酒中毒）。V4 起每一档都能独立验收，互不阻塞。

## 1. 需求与范围

### 1.1 对应三条需求

| 编号 | 用户需求 | 本文落点 |
| --- | --- | --- |
| R1 | 自定义角色页面里，选中一个自定义角色后可创建"该角色绑定"的自定义 token，图标取角色图标 | §4.3、§5.1 |
| R2 | 自定义 token 默认无自动化；下拉框可选死亡 / 复活 / 醉酒中毒；放置后与现有死亡、复活、中毒醉酒 token 行为一致 | §4、§6 |
| R3 | 内置 / 自定义 / 原创三类 token 各占独立 ID 区间 | §3 |

### 1.2 本次纳入（全部 6 个版本合计）

- token 槽位双块存储、ID 区间常量、元数据数组扩容到 512、能力（kind）表。
- 自定义角色 token 的定义、命名、能力选择、增删与 Bank 持久化（跟随角色库）。
- 编辑器入口（自定义角色编辑器内的 token 设置弹窗）与 token 面板的「自定义」分类页。
- 放置、撤销、魔典小格 / 座位信息显示、清除全部、换座、换局与换板清理。
- 死亡 / 复活 / 醉酒中毒三档自动化挂接。
- 对应单元测试与回归条目、专题文档同步。

### 1.3 本次不纳入

- 不改 256 步长（`* 256`）与现有 1512 处 `g_tokOn` 下标写法。
- 不做玩家侧（非说书人）放置自定义 token。
- 不做自定义 token 的伪造魔典 / 抄录快照显示（明确不支持）。
- 不做自定义 token 的夜序节点、自动触发、自动放置 / 自动移除（能力只有三档）。
- 不做原创 DLC（`501..1000`）token 的实际分配，只预留区间（当前 DLC 角色清单尚未接入）。
- 不做分享码扩展、跨局 token 状态持久化。
- 不改 230 / 231「通用中毒 / 通用醉酒」的现有行为。
- 不恢复 AI 说书、电脑玩家自动决策、自动选板。

## 2. 现状基线（按代码实测）

### 2.1 token 数据结构

| 项 | 现状 | 位置 |
| --- | --- | --- |
| 每行槽位 | `bool[50176] g_tokOn` = 14 观察者 × 14 格 × 256 槽；下标 `((观察者*14)+格)*256 + t` | [L3652](../../scripts/BOTC.galaxy#L3652) |
| 名称 / 短名 / 图标 | `string[256] g_tokName` / `g_tokShort` / `g_tokIcon` | [L3685-L3687](../../scripts/BOTC.galaxy#L3685-L3687) |
| 归属角色 | `int[256] g_tokRole`（-1 = 通用，永远可见） | [L3567](../../scripts/BOTC.galaxy#L3567) |
| 排序 | `int[256] g_tokOrder`，`BOTC_TokOrderBuild()` 按名称升序 | [L3688](../../scripts/BOTC.galaxy#L3688)、[L34221](../../scripts/BOTC.galaxy#L34221) |
| 面板控件 | 256 组（按钮 / 图标 / 小字），一页 7×5=35 格 | [L3566-L3570](../../scripts/BOTC.galaxy#L3566-L3570)、[L41916-L41928](../../scripts/BOTC.galaxy#L41916-L41928) |
| 分类页签 | `int[8] g_tokTabBtn`，底部 9 个按钮 = 7 页签 + 清除 + 关闭 | [L3589](../../scripts/BOTC.galaxy#L3589)、[L41940-L41955](../../scripts/BOTC.galaxy#L41940-L41955) |
| 最近使用 / 搜索 | `g_tokRecent[224]`、`g_tokFind[14]`、`g_tokFilter[14]`（7 全部 / 1..4 阵营 / 5 其他 / 6 已标记） | [L3582-L3591](../../scripts/BOTC.galaxy#L3582-L3591) |
| 伪造 / 快照 | `g_fakeTok[3584]`、`g_grimSnapTok[50176]`（均按 256 步长） | [L2970](../../scripts/BOTC.galaxy#L2970)、[L2942](../../scripts/BOTC.galaxy#L2942) |
| 换座暂存 | `bool[3584] g_swapTruthTok`（14 格 × 256） | [L3657](../../scripts/BOTC.galaxy#L3657) |

**已用 ID 现状**：内置 token 定义集中在 `BOTC_GrimInitData()`，当前最大编号是 **231**（`230` 中毒（通用）/ `231` 醉酒（通用）），定义块见 [L34890-L36745](../../scripts/BOTC.galaxy#L34890-L36745)；死亡类型表 28 条见 [L36380-L36421](../../scripts/BOTC.galaxy#L36380-L36421)。`232..255` 空闲。

### 2.2 可见性与放置收口

| 函数 | 作用 | 位置 |
| --- | --- | --- |
| `BOTC_TokHidden(t, ob)` | 魔典 / 座位是否画这枚 token（含角色在不在剧本、板 7 专属 230/231、内部记账槽） | [L49071-L49166](../../scripts/BOTC.galaxy#L49071-L49166) |
| `BOTC_IsHiddenTok(t)` | 圆桌小格 / 座位列表口径（比上一份宽） | [L49168-L49246](../../scripts/BOTC.galaxy#L49168-L49246) |
| `BOTC_TokVisibleFor(ob, t)` | token 面板候选（伪造魔典、传奇角色、自定义剧本专属项） | [L120043-L120079](../../scripts/BOTC.galaxy#L120043-L120079) |
| `BOTC_TokMatch(ob, t)` | 面板筛选（阵营 / 其他 / 已标记 / 搜索词） | [L120158-L120212](../../scripts/BOTC.galaxy#L120158-L120212) |
| `BOTC_TokRender(ob)` | 面板渲染（按 `g_tokOrder` 取第 k 个可见项填 35 格） | [L120214-L120350](../../scripts/BOTC.galaxy#L120214-L120350) |
| `BOTC_TokToggleAt(ob, seat, t)` | **唯一的真实放置 / 撤销入口**（拦截、互斥、记死亡、刷新） | [L120428-L120801](../../scripts/BOTC.galaxy#L120428-L120801) |
| `BOTC_TokClearAll(ob)` | 清除该格全部标记 | [L120803-L120856](../../scripts/BOTC.galaxy#L120803-L120856) |
| 面板点击路由 | 循环 256 个 `g_tokBtn[q]` → `BOTC_TokToggle(p, q)` | [L13724-L13729](../../scripts/BOTC.galaxy#L13724-L13729) |
| 魔典 4 小格 | 两轮绘制（先死亡类后其它），最多 4 枚 | [L42158-L42235](../../scripts/BOTC.galaxy#L42158-L42235) |
| 座位信息文本 | 按 `g_tokOrder` 拼 `g_tokShort` | [L91495-L91525](../../scripts/BOTC.galaxy#L91495-L91525) |
| 换局 / 换板清理 | `BOTC_GrimClearAllRows()` 清 13 观察者 × 14 格 × 256 | [L94184-L94204](../../scripts/BOTC.galaxy#L94184-L94204) |

### 2.3 死亡 token 的自动化路径（R2 需要复用的部分）

1. **放置即落账**：`BOTC_TokToggleAt` 里 `BOTC_IsDeathTok(t)` 为真 → `BOTC_SyncDeathFromTok(seat, t)` → 写 `g_deadKind / g_deadByDemon / g_deadType / g_deadNightNum / g_deadDay`，并设置 `g_deadPending`（夜间）或当场公开（白天）。见 [L120761-L120778](../../scripts/BOTC.galaxy#L120761-L120778)、[L49456-L49669](../../scripts/BOTC.galaxy#L49456-L49669)。
2. **谁算死**：`BOTC_SeatDead(q)` 依次判活尸 / 假死 / `g_deadShown` / 死因表 `g_deathTok[]` / `32..41` / `112` / `143` / `157`。见 [L49285-L49327](../../scripts/BOTC.galaxy#L49285-L49327)。
3. **夜里不唤醒**：`BOTC_WakeSkipNow` → `BOTC_CanWakeAt`，其中 `act != 4` 时 `BOTC_SeatDead(q)` 为真直接返回"已死，今晚不唤醒他"。见 [L58980-L58984](../../scripts/BOTC.galaxy#L58980-L58984)、[L77057-L77065](../../scripts/BOTC.galaxy#L77057-L77065)。（`act == 4` 是死亡触发型能力，仍会唤醒，保持不变。）
4. **天亮统一公开**：`BOTC_DawnResolve` 里三段队列——① 复活标记但没死 → 静默撤；② 复活标记 → kind 1；③ `g_deadPending` 或"挂着死亡标记但没登记" → kind 2，兜底扫描 `g_deathTok[] / 32..41 / 112 / 143 / 157`。见 [L91943-L92013](../../scripts/BOTC.galaxy#L91943-L92013)。
5. **死亡 token 互斥**：`BOTC_DeathTokClearOthers(row, keep, fake)` 只撤标记、不复活。见 [L49005-L49022](../../scripts/BOTC.galaxy#L49005-L49022)。

### 2.4 复活 token 的自动化路径

- `42 / 43 / 113` 是复活标记：**放上去本身不改生死**，但当夜按存活处理 → `BOTC_PendingRevive(q)` 读这三枚，`BOTC_SeatDead` 因此返回 false，当夜可被唤醒。见 [L49249-L49256](../../scripts/BOTC.galaxy#L49249-L49256)、[L49294-L49298](../../scripts/BOTC.galaxy#L49294-L49298)。
- 天亮队列 ① 撤"没死的复活标记"、② 排"已公开死亡的复活"，`BOTC_DawnRevealCore(q, 1)` 执行 `BOTC_ClearDeath` + `BOTC_RestoreOneShot` + 清 42/43/113 + 全观察者重绘 + 公屏播报。见 [L91949-L91973](../../scripts/BOTC.galaxy#L91949-L91973)、[L92097-L92119](../../scripts/BOTC.galaxy#L92097-L92119)。
- 白天的 113 走"立即复活"分支（`BOTC_DeathToggle` / `BOTC_ClearDeath`），见 [L120743-L120760](../../scripts/BOTC.galaxy#L120743-L120760)。

### 2.5 中毒 / 醉酒判定收口

| 函数 | 说明 | 位置 |
| --- | --- | --- |
| `BOTC_TokIsImpairTok(t)` | 一枚 token 是不是中毒 / 醉酒类（230 / 231 已在内） | [L52872-L52885](../../scripts/BOTC.galaxy#L52872-L52885) |
| `BOTC_SeatHasImpairMark(q)` | 这一格有没有毒醉标记（扫 0..255 + 哲学家目标） | [L52889-L52906](../../scripts/BOTC.galaxy#L52889-L52906) |
| `BOTC_AtheistBlockTokAdd(ob, seat, t)` | 手动打毒醉时对无神论者的拦截 | [L52908-L52925](../../scripts/BOTC.galaxy#L52908-L52925) |
| `BOTC_SeatIsDrunkRaw(q)` | 醉酒来源集合（24 / 231 / 217 / 53..55 / 59..62 …） | [L53016-L53071](../../scripts/BOTC.galaxy#L53016-L53071) |
| `BOTC_SeatIsPoisonedOther(q)` | 中毒来源集合（7 / 63 / 80 / 81 / 85 / 96 / 120 / 138 / 169 / 178 / 198 / 230） | [L53487-L53523](../../scripts/BOTC.galaxy#L53487-L53523) |
| `BOTC_SeatIsPoisoned(q)` | 包装（含痢蛭 / 混沌特例） | [L53556-L53589](../../scripts/BOTC.galaxy#L53556-L53589) |
| `BOTC_SeatImpairedCore(q)` | 能力失效总入口 → `SeatIsDrunk` → `SeatIsPoisoned` | [L53603-L53633](../../scripts/BOTC.galaxy#L53603-L53633) |

结论：**只要把自定义毒醉 token 接进 `BOTC_TokIsImpairTok` / `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsPoisonedOther` 三个点**，`BOTC_SeatImpaired` / `BOTC_AbilityWorks` / 语音唤醒提示 / 无神论者拦截 / 哲学家同步全部自动生效，不需要逐个角色改。

### 2.6 自定义角色体系（R1 的落点）

| 项 | 现状 | 位置 |
| --- | --- | --- |
| 角色 ID 区间常量 | 内置 `0..300`、自定义 `301..500`、DLC `501..1000`、旧自定义 `1000..1199` | [L1187-L1195](../../scripts/BOTC.galaxy#L1187-L1195) |
| 判定函数 | `BOTC_RoleIsCustom` / `BOTC_RoleIsDlc` / `BOTC_RoleIdValid` | [L52034-L52049](../../scripts/BOTC.galaxy#L52034-L52049) |
| 角色名 / 能力文本 / 图标 | `g_roleName` / `g_cRoleTip1..3` / `g_cRoleIcon`（图标存"基底角色 ID"） | [L850-L853](../../scripts/BOTC.galaxy#L850-L853) |
| 图标文件名 | `BOTC_IconName(r)`：自定义角色递归转到 `g_cRoleIcon[r]` 再拼 `botc_roleXX.dds` | [L7389-L7444](../../scripts/BOTC.galaxy#L7389-L7444) |
| 角色库持久化 | 章节 `croles`；键 `n{ID}` / `t{ID}` / `i{ID}` / `tip{ID}` / `tipb{ID}` / `tipc{ID}` / `oc{ID}` / `cl{ID}` / `ac{ID}` … | [L115649-L115744](../../scripts/BOTC.galaxy#L115649-L115744)、[L115746](../../scripts/BOTC.galaxy#L115746) |
| 编辑器 UI | 右侧编辑区（阵营按钮 / 角色名 / 3 条能力 / 图标预览 / 能力定义块 / 配板修正），底部 3 个按钮 | [L115009-L115109](../../scripts/BOTC.galaxy#L115009-L115109) |
| 进入剧本 | `BOTC_CustomSyncBoardRoles()`：板 7 时把"已勾选且可见"的自定义角色写进 `g_boardRole[7]`，**上限 128** | [L39484-L39507](../../scripts/BOTC.galaxy#L39484-L39507) |
| 剧本勾选与夜序 | `g_csel[1001]`、`BOTC_CustomOrdBuild()` | [L115453](../../scripts/BOTC.galaxy#L115453) |
| 自定义角色可见性 | `BOTC_CustomRoleVisible(r)`：301..500 只有角色名非空才算建出来 | [L113237-L113265](../../scripts/BOTC.galaxy#L113237-L113265) |

## 3. 三类 token 的 ID 区间方案

### 3.1 物理约束（决定方案形态）

- Galaxy 单数组 `< 65536`（`check` 有硬规则，见 `tools/galaxy_check.py` 的 `find_array_capacity_errors()`）。
- 每行槽位数组 = 14 观察者 × 14 格 × N 槽 = `196 × N`。现有 `N = 256` → 50176。
- 因为 `196 × N < 65536`，**单块最多 N ≈ 334 槽**；要更多 ID 只能"再加一块数组"，而不是把 N 调大（调到 512 会变成 100352，直接越界）。
- 现有代码里 `* 256` 步长出现 **1512 次**（`grep -c '\* 256) + '`），任何改动步长的方案都要动这 1512 处，风险与收益不成比例。

### 3.2 区间划分（推荐）

| 区间 | 用途 | 槽数 | 物理存储 | 状态 |
| --- | --- | --- | --- | --- |
| `0..231` | 内置角色 token（官方 + 华灯初上 + 山雨欲来 + 传奇 / 奇遇 + 通用） | 232 | `g_tokOn`（现有，步长 256） | 已占用 |
| `232..255` | **内置预留**（后续官方新增、传奇 / 奇遇补 token） | 24 | 同上 | 空闲 |
| `256..447` | **自定义角色 token**（绑定 `301..500`） | 192 | 新 `g_cTokOn`（步长 256） | 新增 |
| `448..511` | **原创 DLC 角色 token**（绑定 `501..1000`） | 64 | 同上 | 预留 |
| `512..767` | （未来）第三块，DLC 扩容 / 自定义扩容 | 256 | 新 `g_dTokOn`（步长 256） | 不做，只留编号规划 |

**与角色区间的兼容关系**：

- `0..231` / `232..255` ↔ 内置角色 `0..300`：token 的 `g_tokRole[t]` 只会填 `0..300` 或 `-1`。
- `256..447` ↔ 自定义角色 `301..500`：每个自定义 token 的 `g_tokRole[t]` 必须是 `301..500`，并由 `BOTC_RoleIsCustom()` 校验；`301..500` 之外的任何值一律视为非法分配并丢弃。
- `448..511` ↔ DLC `501..1000`：同一规则，`BOTC_RoleIsDlc()` 校验。
- 角色 ID 与 token ID **不是同一空间**，禁止 `token = 256 + role` 之类的算术映射（第 4 节说明原因）。区间只用来校验"这枚 token 属于哪一类"，具体槽位由分配表决定。

### 3.3 为什么不按角色 ID 算术映射

板 7 一条剧本最多 128 个自定义角色（[L39498](../../scripts/BOTC.galaxy#L39498)），若按"每角色固定 2 槽"就是 400 槽 > 192；按"每角色固定 1 槽"又违背 R1 的"多 token"诉求。因此：

- **池容量 192** 是"同一局最多同时可用 192 枚自定义 token"。
- 分配只针对**当前剧本在场**的角色（`BOTC_CustomSyncBoardRoles` 的同一口径），角色不在剧本里就不占槽，库里的定义照常保存。
- 超出 192 时按剧本顺序分配，超出部分不分配并给说书人一条提示（不静默丢）。

## 4. 数据模型与持久化

### 4.1 新增/调整的数组

| 数组 | 规模 | 说明 |
| --- | --- | --- |
| `bool[50176] g_cTokOn` | 196 × 256 | 自定义 / DLC token 的槽位（本地偏移 `t - 256`） |
| `string[512] g_tokName` / `g_tokShort` / `g_tokIcon` | 512 | 元数据扩到 512，`0..255` 语义不变 |
| `int[512] g_tokRole` | 512 | 归属角色（自定义 token 填 `301..500`） |
| `int[512] g_tokKind` | 512 | **新增**：`0` 无 / `1` 死亡 / `2` 复活 / `3` 醉酒中毒；`0..255` 恒为 `0`（内置 token 不走这张表，避免与现有硬编码判定打架） |
| `int[512] g_tokBindRole` | 512 | **新增**：仅自定义块有效，记录绑定的角色 ID（`-1` = 未分配） |
| `int[192] g_cTokAlloc` | 192 | **新增**：分配表，`g_cTokAlloc[槽本地偏移] = 角色 ID` |
| `int g_cTokN` | 1 | **新增**：本局已分配的自定义 token 数（`256 .. 256+g_cTokN-1` 有效） |
| `int[14*35] g_tokCellTok` | 490 | **新增**：面板「自定义」页的"格位 → token ID"映射（见 §5.2） |
| `bool[3584] g_swapCTok` | 14 × 256 | **新增**：换座暂存的自定义块（与 `g_swapTruthTok` 对齐） |

`g_tokName` 等从 256 扩到 512 后仍是单数组、远小于 65536；`g_cTokOn` = 50176 < 65536。**两块都不改步长**。

落地版本：`g_cTokOn` / `g_tokKind` / `g_tokBindRole` / `g_cTokAlloc` / `g_cTokN` / `g_swapCTok` 与元数据扩容属 **V1**；`g_tokCellTok` 属 **V3**；角色级定义数组（`g_cTokDefName` / `g_cTokDefShort` / `g_cTokDefKind` / `g_cTokDefN`）属 **V2**，见 §8.3。

### 4.2 访问器（新代码统一走这一层）

```galaxy
bool BOTC_TokIsCustomSlot (…);          // 拟新增：t >= 256 && t < 512
int  BOTC_TokIndex (…);                 // 拟新增：row = 观察者*14 + 格
bool BOTC_TokGet (…);                   // 拟新增：按块分派 g_tokOn / g_cTokOn
void BOTC_TokSet (…);                   // 拟新增：按块分派写入
```

- 现有 `0..255` 的 1512 处直读直写**保持原样**，不改。
- 新增代码（自定义 token 的放置 / 显示 / 判定）一律走访问器，避免漏改。

### 4.3 绑定关系与图标

- **绑定**：一个 token 只属于一个自定义角色。`g_tokBindRole[t] = 角色 ID`，`g_tokRole[t]` 同步写同一个值（复用现有"专属 token 只在剧本内有该角色时才列"的过滤，见 [L49137-L49165](../../scripts/BOTC.galaxy#L49137-L49165)）。
- **图标**：分配时直接写 `g_tokIcon[t] = BOTC_IconName(角色ID)`（[L7389](../../scripts/BOTC.galaxy#L7389)）。这样自动满足"用该角色图标作为 token 图标"，并且自定义角色换基底图标后只要重新分配就同步；**不新增图标键、不新增素材**。
- **名称**：`g_tokName[t]` = 用户填写的 token 名（默认「角色名」）；`g_tokShort[t]` = 用户填写的短名（默认取名称前 4 字）。两者都不填时用角色名兜底，避免 `BOTC_TokHidden` 的"空名 = 空槽"把它整枚藏掉（同 179 的教训，见 [roles.md](roles.md)）。

### 4.4 Bank 持久化

- 章节沿用角色库 `BOTC_CRoleSection()`（`croles`），**不新建章节**；键按角色 ID 拼，和现有 `n{ID}` / `i{ID}` 一致：

| 键 | 值 | 说明 |
| --- | --- | --- |
| `tk{ID}` | int | 该角色已定义的 token 数量（0..3）；无键 = 0 |
| `tkn{ID}_{i}` | string | 第 i 枚 token 的名称 |
| `tks{ID}_{i}` | string | 第 i 枚 token 的短名 |
| `tkk{ID}_{i}` | int | 第 i 枚 token 的能力（0 无 / 1 死亡 / 2 复活 / 3 醉酒中毒） |

- 写入点：`BOTC_CRolesSaveBank()`（[L115649](../../scripts/BOTC.galaxy#L115649)）——空槽（角色名 `""`）时与现有键一起删除，避免"删角色后 token 复活"。
- 读取点：`BOTC_CRolesLoadBank()`（[L115746](../../scripts/BOTC.galaxy#L115746)）——先清空全部 301..500 的 token 定义；能力值越界钳到 `0`；数量越界钳到 `0..3`。
- 旧档兼容：无 `tk*` 键 = 该角色没有自定义 token，无需迁移；不做旧键删除逻辑。
- `BOTC_AcctSeal()` 在同一个保存路径里已经统一处理，不新增校验键。

### 4.5 分配时机（必须是幂等的）

`BOTC_CustomTokSync`（拟新增）：

1. 先 `BOTC_CustomTokRelease`（拟新增）：清空 `g_cTokAlloc` / `g_cTokN` / `256..511` 的元数据与 `g_cTokOn`。
2. 若 `g_board != 7` → 直接返回（非自定义剧本没有任何自定义 token）。
3. 遍历 `g_boardRole[7]`（与 [L39490-L39503](../../scripts/BOTC.galaxy#L39490-L39503) 同序）：对每个 `BOTC_RoleIsCustom()` 且在剧本内的角色，按 `i = 0..tk{ID}-1` 依次分配 `t = 256 + g_cTokN`，写 `g_tokBindRole / g_tokRole / g_tokIcon / g_tokName / g_tokShort / g_tokKind`，`g_cTokN++`；到 192 停止并提示。
4. 刷新 `BOTC_TokOrderBuild()` 之外的自定义排序（自定义块按"角色名 → token 序号"排，见 §5.2）。

调用点：

- `BOTC_CustomSyncBoardRoles()` 末尾（选板 / 赋予能力 / 剧本切换都会经过它）；
- `BOTC_CRolesLoadBank()` 末尾（角色库读档后）；
- `BOTC_CustomOrdBuild()` 末尾（剧本勾选变化后）；
- 换板 / 换局（`BOTC_GrimClearAllRows()` 之后）。

**幂等要求**：多次调用结果一致；已放置的 token 位置在重算后可能改变槽号，所以任何"剧本 / 角色库变更"都必须先清空 token 行（现有换板流程已由 `BOTC_GrimClearAllRows()` 兜住），不允许跨分配版本保留旧槽位状态。

## 5. 创建入口与交互

### 5.1 编辑器：自定义 token 设置（R1）

- 在自定义角色编辑器右侧编辑区、图标预览块下方新增【自定义 token】按钮（`g_cMgrTokBtn`），位置建议 `(1000, 760)`，与【配板修正设置】同一套按钮风格（[L115095](../../scripts/BOTC.galaxy#L115095)）。
- 点击后打开二级弹窗（参照 `BOTC_CAdjBuild()` / `BOTC_CForcePickBuild()` 的建面板方式，[L115107-L115108](../../scripts/BOTC.galaxy#L115107-L115108)），内容：

| 区域 | 控件 | 规则 |
| --- | --- | --- |
| 标题 | 「自定义 token · 角色名」 | 未选中自定义角色时按钮不可见 |
| 行 1..3 | 名称输入框 + 能力下拉 + 【删除】 | 最多 3 枚 / 角色；空名称视为该行不启用 |
| 能力下拉 | 循环按钮切换：无 → 死亡 → 复活 → 醉酒/中毒 → 无 | 默认「无」；切换时立刻改 `g_tokKind`，不写盘 |
| 图标预览 | 59×59 角色图标（`BOTC_IconName(角色)`） | 只读，随选中角色变化 |
| 底部 | 【保存并关闭】/【关闭】 | 走 `BOTC_CRolesSaveBank()`（与角色保存同一路径） |

- 能力下拉用循环按钮而非原生下拉：项目里没有可用下拉控件，现有同类交互（阵营 / 筛选）都是循环按钮，保持一致。

### 5.2 面板：自定义分类页

- token 面板底部按钮从 9 个扩到 10 个：`全部 / 镇民 / 外来者 / 爪牙 / 恶魔 / 其他 / 已标记 / 自定义 / 清除全部 / 关闭`（`g_tokTabBtn` 从 `int[8]` 扩到 `int[9]`，[L3589](../../scripts/BOTC.galaxy#L3589)；按钮宽度按现有算法重算，[L41940-L41955](../../scripts/BOTC.galaxy#L41940-L41955)）。
- 新筛选值 `8`，仅 `g_board == 7` 且有自定义 token 时可见（无则置灰/不显示，复用 `BOTC_HasCustomRoleOnBoard()` 的思路，[L120141](../../scripts/BOTC.galaxy#L120141)）。
- 页内顺序：先按绑定角色的 `g_tokRole` 阵营（镇民→外来者→爪牙→恶魔）再按角色名，再按该角色的 token 序号；同一页 35 格。
- **控件复用**：不新增 256 组控件，改用"格位 → token ID"映射 `g_tokCellTok[14*35]`（每个观察者一份）。进入自定义页时按当前页把 35 个格位写成实际 token ID，其余置 `-1`；离开该页时全部置 `-1`。点击路由（[L13724-L13729](../../scripts/BOTC.galaxy#L13724-L13729)）在 `g_tokFilter[p] == 8` 时先查这张表再 `BOTC_TokToggle`，其它筛选值仍按原样 `q` 直取。

### 5.3 放置流程

1. 说书人点圆桌某座位的【＋】→ `BOTC_TokOpen(ob, seat)`（[L120383](../../scripts/BOTC.galaxy#L120383)）。
2. 切到「自定义」页 → 点某一格 → `BOTC_TokToggle(说书人, 格位)` → 路由按 `g_tokCellTok` 解析出 token ID（§5.2）→ `BOTC_TokToggleAt`。
3. `BOTC_TokToggleAt` 内新增自定义分支（在现有 `if (ob == g_teller)` 死亡处理之前）：
   - 只允许 `ob == g_teller`；其它观察者点自定义页直接忽略并提示。
   - 已亮 → 撤销：撤 token；若能力是死亡 → `BOTC_ClearDeath(seat)`（与内置死亡 token 撤除同口径）；若能力是复活 → 只撤标记，不改生死。
   - 未亮 → 放置：写 `g_cTokOn`，按能力分派（§6）。
   - 死亡类互斥：调 `BOTC_DeathTokClearOthers(row, t, false)` 的扩展版，把另一块里的死亡类也清掉。
4. 每次变化后 `BOTC_GrimRender` / `BOTC_TokRender` 各刷一次（沿用现有收尾）。

## 6. 三类能力如何挂接现有自动化

### 6.1 能力「无」（kind 0）：物理隔离

- 只写 `g_cTokOn`，**不进** `BOTC_IsDeathTok` / `BOTC_SeatDead` / `BOTC_PendingRevive` / `BOTC_TokIsImpairTok` 任何一处。
- 不自动放置、不自动移除、跨日保留；换局 / 换板 / 清除全部时清除。
- 与"通用失去能力 224"明确区分：224 会拦唤醒（[L58777-L58782](../../scripts/BOTC.galaxy#L58777-L58782)），自定义 kind 0 **不会**。
- 验收手段：静态测试断言"读 `g_cTokOn` 的函数只有白名单里的显示 / 放置 / 清理函数"。

### 6.2 能力「死亡」（kind 1）

| 环节 | 复用 / 新增 | 落点 |
| --- | --- | --- |
| 放置落账 | **复用** `BOTC_SyncDeathFromTokCore` 的收尾段；新增 `BOTC_CustomDeathTokApply`（拟新增）先按 `BOTC_DeathRowOf(kind, 0)` 取一行（夜间 → `kind=1`、白天 → `kind=2`，`byDemon=0`）写 `g_deadKind / g_deadByDemon / g_deadType / g_deadNightNum / g_deadDay`，再走"夜间 pending / 白天立即公开" | [L49456-L49669](../../scripts/BOTC.galaxy#L49456-L49669)、[L49644-L49653](../../scripts/BOTC.galaxy#L49644-L49653) |
| 谁算死 | **扩展** `BOTC_SeatDead` 末尾：加一次 `BOTC_SeatHasCustomDeathTok`（拟新增） | [L49285-L49327](../../scripts/BOTC.galaxy#L49285-L49327) |
| 夜里不唤醒 | 无需改：`BOTC_CanWakeAt` 读 `BOTC_SeatDead` | [L58980-L58984](../../scripts/BOTC.galaxy#L58980-L58984) |
| 天亮公开 | **扩展** 天亮队列 ③ 的兜底扫描：追加自定义死亡 token 扫描（与 `g_deathTok[]` 同权） | [L91988-L92006](../../scripts/BOTC.galaxy#L91988-L92006) |
| 死亡互斥 | **扩展** `BOTC_DeathTokClearOthers` 与 `BOTC_IsDeathTok`：`g_tokKind[t] == 1` 即视为死亡 token | [L48990-L49022](../../scripts/BOTC.galaxy#L48990-L49022) |
| 魔典小格优先级 | **扩展** 两处 `isD` 判定：`BOTC_IsDeathTok(t)` 已覆盖，无需单独改 | [L42196](../../scripts/BOTC.galaxy#L42196)、[L38477](../../scripts/BOTC.galaxy#L38477) |

**死因归因口径（需要开发确认）**：自定义死亡 token 一律 `byDemon = 0`，即不计入"恶魔击杀"。理由：它没有真实来源角色，若按恶魔击杀处理会误触发小恶魔自刀传位、教父"外来者死亡"、唱诗男孩国王被恶魔杀等联动。归因之后，送葬者 / 守鸦人读到的就是"夜间·其他"或"白天·非恶魔"，行为可预期。

### 6.3 能力「复活」（kind 2）

| 环节 | 复用 / 新增 | 落点 |
| --- | --- | --- |
| 当夜按存活 | **扩展** `BOTC_PendingRevive`：追加"自定义 kind 2 也返回 true"（新判定函数拟新增） | [L49249-L49256](../../scripts/BOTC.galaxy#L49249-L49256) |
| 当夜之后唤醒 | 无需改：`BOTC_SeatDead` 因上一条返回 false，`BOTC_CanWakeAt` 自然放行 | [L49294-L49298](../../scripts/BOTC.galaxy#L49294-L49298) |
| 天亮"没死就撤标" | **扩展** 队列 ①：把自定义复活 token 纳入判定与清除 | [L91949-L91961](../../scripts/BOTC.galaxy#L91949-L91961) |
| 天亮"自动复活" | **扩展** 队列 ② + `BOTC_DawnRevealCore(q, 1)` 的清除段：追加清自定义复活 token | [L91962-L91973](../../scripts/BOTC.galaxy#L91962-L91973)、[L92107-L92109](../../scripts/BOTC.galaxy#L92107-L92109) |
| 白天立即复活 | **新增**：kind 2 且 `!g_isNight` 且已公开死亡 → `BOTC_ClearDeath` + `BOTC_RestoreOneShot` + 提示（对齐 113 的白天分支） | [L120743-L120760](../../scripts/BOTC.galaxy#L120743-L120760) |
| 复活后夜序归类 | 无需改：`BOTC_RestoreOneShot` / `g_seatFirstNight` 已统一处理 | [L72179](../../scripts/BOTC.galaxy#L72179) |

### 6.4 能力「醉酒/中毒」（kind 3）

| 环节 | 复用 / 新增 | 落点 |
| --- | --- | --- |
| 这枚算不算毒醉 | **扩展** `BOTC_TokIsImpairTok`：`g_tokKind[t] == 3` 返回 true | [L52872-L52885](../../scripts/BOTC.galaxy#L52872-L52885) |
| 座位毒醉标记扫描 | **扩展** `BOTC_SeatHasImpairMark`：追加自定义块扫描 | [L52889-L52906](../../scripts/BOTC.galaxy#L52889-L52906) |
| 醉酒判定 | **扩展** `BOTC_SeatIsDrunkRaw`：追加自定义 kind 3 | [L53016-L53071](../../scripts/BOTC.galaxy#L53016-L53071) |
| 中毒判定 | **扩展** `BOTC_SeatIsPoisonedOther`：追加自定义 kind 3（放在"非僧侣保护"普通分支，与手动 token 7 同权） | [L53487-L53523](../../scripts/BOTC.galaxy#L53487-L53523) |
| 能力失效 | 无需改：`BOTC_SeatImpairedCore` 已串到上面两个函数 | [L53603-L53633](../../scripts/BOTC.galaxy#L53603-L53633) |
| 无神论者拦截 | 无需改：`BOTC_AtheistBlockTokAdd` 读 `BOTC_TokIsImpairTok` | [L52908-L52925](../../scripts/BOTC.galaxy#L52908-L52925) |
| 僧侣保护 / 借能力恶魔 | **不改**：自定义毒醉按"说书人手动"处理，不算恶魔造成（`BOTC_HarmTokFromDemon` 不认它） | [L53502-L53522](../../scripts/BOTC.galaxy#L53502-L53522) |

**口径（需确认）**：用户需求把"醉酒/中毒"写成一档，本文按**一枚 token 同时算中毒与醉酒**实现（`BOTC_SeatIsDrunkRaw` 与 `BOTC_SeatIsPoisonedOther` 都返回 true）。如需分开，另加 kind 4「醉酒」，属后续增量，不在本次范围。

### 6.5 显示与清理汇总（每个版本都要覆盖）

| 场景 | 处理 |
| --- | --- |
| 魔典 4 小格 | 在 [L42158-L42235](../../scripts/BOTC.galaxy#L42158-L42235) 的两轮循环里各加一次自定义块扫描；死亡类仍优先 |
| 座位信息文本 | 在 [L91501-L91522](../../scripts/BOTC.galaxy#L91501-L91522) 追加自定义块（按自定义排序） |
| 伪造魔典 / 抄录快照 | **不支持**，保持不显示（`g_fakeTok` / `g_grimSnapTok` 仍是 256 步长，不改） |
| 清除全部 | `BOTC_TokClearAll` 追加清 `g_cTokOn` 当前格；说书人分支同时 `BOTC_ClearDeath`（同现有） |
| 换座 | [L98244](../../scripts/BOTC.galaxy#L98244) / [L98376](../../scripts/BOTC.galaxy#L98376) / [L98534](../../scripts/BOTC.galaxy#L98534) 三处暂存与回写，追加 `g_swapCTok`（与 `g_swapTruthTok` 一一对应） |
| 换局 / 换板 | `BOTC_GrimClearAllRows()` 追加清 `g_cTokOn`（[L94184-L94204](../../scripts/BOTC.galaxy#L94184-L94204)），随后调 `BOTC_CustomTokRelease`（拟新增） |
| 换说书人 | 自定义 token 只写说书人真值行，换说书人沿用现有整行迁移；`g_cTokOn` 纳入同一迁移 |
| 角色被删除 / 改阵营 | 重新调 `BOTC_CustomTokSync`（拟新增）；已放置的旧槽标记由换板清理兜底 |

## 7. 单元测试与回归点

### 7.1 新增单元测试（`tools/tests/`，纯标准库）

| 文件 | 断言 |
| --- | --- |
| `test_custom_token_ranges.py` | `c_tokMax*` 常量与区间边界（231/232/255/256/447/448/511）连续且不重叠；`g_tokOn` 声明仍为 `50176` 且步长常量仍为 256（防止误改 1512 处）；`g_cTokOn` 声明 ≤ 65535；`g_tokName/g_tokShort/g_tokIcon/g_tokRole/g_tokKind` 声明为 512；`g_tokTabBtn` 扩到 9 |
| `test_custom_token_alloc.py` | 分配函数上限 192、按剧本顺序、`g_tokRole` 必须落在 `301..500`、非板 7 时 `g_cTokN == 0`、重复调用幂等（源码级规则校验，与 `test_role_id_ranges.py` 同风格） |
| `test_custom_token_persist.py` | Bank 键名格式 `tk{ID}` / `tkn{ID}_{i}` / `tks{ID}_{i}` / `tkk{ID}_{i}`；能力值钳制 0..3；空角色删键；`BOTC_CRolesSaveBank` 与 `LoadBank` 键集合一致 |
| `test_custom_token_isolation.py` | kind 0 隔离：读取 `g_cTokOn` 的函数必须在白名单内（显示 / 放置 / 清理 / 判定三档），且 `BOTC_SeatDead` / `BOTC_PendingRevive` / `BOTC_TokIsImpairTok` 里必须是"按 kind 判定"而非无条件读块 |

### 7.2 必须跑的质量门

- `tools/botc.cmd check`（完整版，不用 `--fast` 交付）+ `tools/botc.cmd selftest` + `tools/botc.cmd agents lint`。
- 不涉及角色规格，`role audit` / `role index --check` 无需重跑（若 V2 改了 `roles/` 才补）。
- 默认不 `build`；用户明确要求时再 `build` + `inspect`。

### 7.3 回归清单（补充到 [regression.md](regression.md)）

1. 板 1（暗流涌动）等非自定义剧本：token 面板不出现「自定义」页，`g_cTokN == 0`，行为与基线完全一致。
2. 板 7 剧本含 1 个自定义角色 + 1 枚 kind 0 token：能放置、能在魔典小格与座位信息看到、**不改变任何生死 / 中毒 / 唤醒结果**。
3. 同角色 3 枚 token 全建：面板按角色名连续显示 3 格，互不串位；删除中间一枚后剩余编号重排且不残留幽灵 token。
4. 剧本超过 192 枚自定义 token：按顺序分配前 192 枚，说书人收到截断提示，超出的不出现在面板。
5. kind 1 夜间放置：当夜该座位不再被唤醒（`act == 4` 死亡触发能力除外）、天亮统一公开红叉与死讯、胜负计数正确、提名 / 投票按已死处理。
6. kind 1 白天放置：当场公开死亡，红叉与死讯即时，重复放置不重复播报。
7. kind 1 与内置死亡 token 互斥：先内置后自定义、先自定义后内置，两种顺序都只保留一枚；撤掉自定义死亡 token 等于复活（死亡记录清除）。
8. kind 2 夜间放置：当夜按存活（可被唤醒、可被选为目标），天亮自动复活并撤掉红叉、恢复一次性能力。
9. kind 2 白天放置：立即复活，声音与播报同 113。
10. kind 2 放在没死的人身上：天亮静默撤标，无播报。
11. kind 3 放置：该座位能力失效（信息可错、技能不生效）、无神论者在场存活时被拦并提示、哲学家同步不误清。
12. 换座后自定义 token 跟着人走；换说书人后仍只出现在真值行；换局 / 换板 / 第二局全部清空，无残留。
13. 伪造魔典与抄录快照不显示自定义 token，且不因代码路径变化报错。
14. 与 230 / 231 并存：板 7 同时存在通用毒醉与自定义毒醉时，判定与显示互不覆盖。

## 8. 开发拆分（V1–V6 逐版本）

### 8.0 已确认口径（用户 2026-12-26 拍板，写死）

| 编号 | 确认内容 | 落点 |
| --- | --- | --- |
| D1 | 自定义死亡 token 的死因归「**夜间·其他**（`kind=1, byDemon=0`）/ **白天·非恶魔**（`kind=2, byDemon=0`）」 | §6.2、V4 |
| D2 | 每角色**最多 3 枚**自定义 token；本局池容量 192，超出按剧本顺序截断并提示 | §3.3、§4.1、V2 |
| D3 | 「醉酒/中毒」**合并为一档**能力（kind 3，同一枚 token 同时算中毒与醉酒） | §6.4、V6 |
| D4 | **仅说书人**可放置 / 撤销自定义 token，玩家侧入口一律拒绝并提示 | §5.3、V3 |

### 8.1 依赖、顺序与分支

依赖关系：`V1 → V2 → V3 → V4 → {V5, V6}`。**V4 必须先合入并验收，V5 / V6 才允许开始合并**（V4 动的是 `BOTC_SeatDead`，V5 / V6 都读它）。

| 版本 | 分支命名建议 | 前置 |
| --- | --- | --- |
| V1 | `feat/custom-token-v1-slot-range` | 无 |
| V2 | `feat/custom-token-v2-define-persist` | V1 已合入 |
| V3 | `feat/custom-token-v3-panel-place` | V2 已合入 |
| V4 | `feat/custom-token-v4-death` | V3 已合入 |
| V5 | `feat/custom-token-v5-revive` | V4 已合入（可先开发，合并必须排在 V4 之后） |
| V6 | `feat/custom-token-v6-impair` | V4 已合入（同上） |

流程：每版从最新 `origin/main` 切独立分支 → 只改本版范围 → 跑完整质量门 → 推分支，不主动合 main；一批任务结束后统一合并并清理已合入的远端分支。

### 8.2 V1 · 存储与 ID 区间（P0，玩家不可见）

**交付范围**

- 双块存储：新增 `g_cTokOn`，承载 `256..511`；`g_tokOn`（`0..255`）与步长 256 **一行不动**。
- 元数据扩容：`g_tokName` / `g_tokShort` / `g_tokIcon` / `g_tokRole` 从 256 → 512。
- 新表：`g_tokKind[512]`、`g_tokBindRole[512]`、`g_cTokAlloc[192]`、`g_cTokN`、`g_swapCTok[3584]`。
- 区间常量：`c_tokMax = 512`、`c_tokCustomBase = 256`、`c_tokCustomMax = 447`、`c_tokDlcBase = 448`、`c_tokDlcMax = 511`、`c_tokCustomPool = 192`、`c_tokPerRole = 3`。
- 清理挂接：换局 / 换板清自定义块；换座暂存与回写覆盖自定义块。

**明确不做**

- 不做任何自定义 token 定义、分配、UI、面板入口、能力判定。
- 不改 `g_tokOn` 声明、不改 stride、不动伪造魔典（`g_fakeTok`）与抄录快照（`g_grimSnapTok`）。
- 不改 `BOTC_TokOrderBuild` 的 256 循环。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_TokHidden` / `BOTC_IsHiddenTok` | 越界早退 `t > 255` → `t >= c_tokMax`；自定义块在 V1 恒为空名，仍会被"空名 = 空槽"藏掉 | [L49073-L49075](../../scripts/BOTC.galaxy#L49073-L49075)、[L49170-L49172](../../scripts/BOTC.galaxy#L49170-L49172) |
| `BOTC_GrimClearAllRows` | 追加清 `g_cTokOn` | [L94184-L94204](../../scripts/BOTC.galaxy#L94184-L94204) |
| 换座三处暂存 / 回写 | 追加 `g_swapCTok`，与 `g_swapTruthTok` 一一对应 | [L98244](../../scripts/BOTC.galaxy#L98244)、[L98376](../../scripts/BOTC.galaxy#L98376)、[L98534](../../scripts/BOTC.galaxy#L98534) |

**新函数（全部"拟新增"）**：`BOTC_TokIsCustomSlot`、`BOTC_TokIndex`、`BOTC_TokGet`、`BOTC_TokSet`、`BOTC_TokKindOf`、`BOTC_CustomTokRelease`（本版只做释放 / 清零，不做分配）。

**UI 与存储**：无 UI；无新增 Bank 键。

**可独立验收的标准**

1. `tools/botc.cmd check`（完整）、`selftest`、`agents lint` 全绿。
2. `grep -c '\* 256) + '` 结果仍为 1512（步长未被改）。
3. 任意剧本开一局：token 面板项数、可见性、死亡 / 复活 / 毒醉判定与基线一致（人工对照回归 1）。
4. `g_cTokN == 0`，`256..511` 名称全空，面板不出现自定义页签。
5. 换座、换说书人、换局后 `g_cTokOn` 全 false（可加临时调试输出自查，提交前删除）。

**单元测试与回归点**：`test_custom_token_ranges.py`（区间常量连续不重叠、`g_tokOn` 仍 50176、`g_cTokOn` ≤ 65535、元数据 512、1512 处步长守护）、`test_custom_token_isolation.py` 的"块未被业务函数读取"部分；回归 1 / 12 / 13。

**开工前需开发确认的实现前提**

- 块 1 是否一次给满 256 槽（而非先给 128），以及常量命名是否按 `c_tokMax` / `c_tokCustomBase` 一套走。
- `g_tokKind` / `g_tokBindRole` 是否要一并写进 `BOTC_AcctSeal` 的完整性口径（当前设计：不写，token 不在 acct 段）。
- 换座回写是否需要覆盖 `g_grimSnapTok` 的自定义部分（当前设计：不覆盖，快照不支持自定义块）。

### 8.3 V2 · 定义、持久化与编辑器入口

**交付范围**

- 角色级 token 定义：`g_cTokDefName` / `g_cTokDefShort` / `g_cTokDefKind`（各 `[1503]`，下标 `角色ID * 3 + i`）、`g_cTokDefN[1001]`。
- Bank 键：`tk{ID}`（数量）、`tkn{ID}_{i}`、`tks{ID}_{i}`、`tkk{ID}_{i}`，走角色库章节。
- 分配：`BOTC_CustomTokSync` / `BOTC_CustomTokRelease` 幂等同步，板 7 外不分配。
- 编辑器 UI：【自定义 token】按钮 + 二级弹窗（3 行，能力循环按钮，图标预览）。

**明确不做**

- 不做面板分类页、不做放置、不做任何能力自动化（kind 只存不用）。
- 不做图标单独选择（固定取角色图标）。
- 不做角色复制时的 token 定义复制（复制角色不复制 token，需手工重设）。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_CRolesSaveBank` | 写 `tk*` 键；空角色（`g_roleName[r] == ""`）时删除全部 `tk*` 键 | [L115649-L115744](../../scripts/BOTC.galaxy#L115649-L115744) |
| `BOTC_CRolesLoadBank` | 先清零 301..500 的全部 token 定义；读 `tk*`，数量钳 0..3、kind 钳 0..3 | [L115746](../../scripts/BOTC.galaxy#L115746) |
| `BOTC_CustomSyncBoardRoles` | 末尾调 `BOTC_CustomTokSync` | [L39484-L39507](../../scripts/BOTC.galaxy#L39484-L39507) |
| `BOTC_CustomOrdBuild` | 末尾调 `BOTC_CustomTokSync`（勾选变化后重算分配） | [L115453](../../scripts/BOTC.galaxy#L115453) |
| `BOTC_CMgrBuild` | 新增【自定义 token】按钮与二级弹窗控件 | [L115009-L115109](../../scripts/BOTC.galaxy#L115009-L115109) |
| `BOTC_CMgrDefBlockRefresh` / `BOTC_CMgrRender` | 按钮显隐（仅选中自定义角色时可见）与状态回填 | [L115113-L115136](../../scripts/BOTC.galaxy#L115113-L115136)、[L114892](../../scripts/BOTC.galaxy#L114892) |

**新函数（拟新增）**：`BOTC_CustomTokCountOf`、`BOTC_CustomTokDefGet`、`BOTC_CustomTokDefSet`、`BOTC_CustomTokSync`、`BOTC_CustomTokRelease`、`BOTC_CustomTokAlloc`、`BOTC_CTokBuild`、`BOTC_CTokRender`、`BOTC_CTokPickKind`、`BOTC_CTokSaveRow`、`BOTC_CTokClose`。

**UI 与存储**

- 编辑器右侧新增按钮（建议 `(1000, 760)`）+ 二级弹窗（标题 / 3 行名称+能力+删除 / 图标预览 / 保存并关闭）。
- Bank：新增 4 类键，**仅对 `tk > 0` 的角色写键**；空角色删键。

**可独立验收的标准**

1. 选中自定义角色 → 建 3 枚 token，分别取不同名称 / 短名 / 能力 → 保存并关闭 → 重新打开编辑器，内容完整回填。
2. 删除中间一枚后，剩余两枚序号重排无空洞，重开编辑器不出现幽灵 token。
3. 删除该角色（清空角色名）→ 保存 → Bank 中该 ID 的 `tk*` 键全部消失。
4. 切到板 7 且剧本勾选该角色 → `g_cTokN` 等于其有效 token 数；切到板 1 → `g_cTokN == 0`。
5. 剧本分配的 token 总数超过 192 → 前 192 枚分配成功、说书人收到截断提示、其余不出现在任何列表。
6. 手工改 Bank 把 kind 写成 9 / 数量写成 7 → 读档后钳到 0..3，不报错、不越界。

**单元测试与回归点**：`test_custom_token_persist.py`（键名格式、钳制、空角色删键、Save/Load 键集合一致）、`test_custom_token_alloc.py`（上限 192、按 `g_boardRole[7]` 顺序、`g_tokRole` 必须在 301..500、非板 7 为 0、重复调用幂等）；回归 2 / 3 / 4。

**开工前需开发确认的实现前提**

- `tk` / `tkn` / `tks` / `tkk` 前缀与角色库现有键（`n` / `t` / `i` / `tip` / `tipb` / `tipc` / `nm` / `ab` / `oc` / `cl` / `ac` / `aj` / `ad` / `fc` / `ff`）确认无前缀歧义（`t{ID}` 与 `tk{ID}` 需明确按"整个键名"比较，不能前缀匹配）。
- 编辑器二级弹窗坐标与 3 行布局是否按 2640×1512 画布微调。
- 分配表的顺序口径：按 `g_boardRole[7]` 顺序还是按角色 ID 升序（当前设计：`g_boardRole[7]`，与剧本显示一致）。

### 8.4 V3 · 面板分类页、放置与显示

**交付范围**

- 第 8 页签「自定义」（筛选值 8），底部按钮 9 → 10，`g_tokTabBtn` `int[8]` → `int[9]`。
- 控件复用映射 `g_tokCellTok[490]`（14 观察者 × 35 格）与点击路由分流。
- 放置 / 撤销（仅说书人）、魔典 4 小格、座位信息、清除全部。

**明确不做**

- 不做伪造魔典与抄录快照中的自定义 token。
- 不做玩家侧放置入口（点了给提示，不写 token）。
- 不做自定义页的"最近使用"独立列表（沿用现有 `g_tokRecent`，仅记录 ID）。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_BuildTok` | 建第 8 页签，底部按钮数 9 → 10，宽度按现有算法重算 | [L41894-L41956](../../scripts/BOTC.galaxy#L41894-L41956) |
| `BOTC_TokTabFilter` / `BOTC_TokTabName` | 增加值 8「自定义」 | [L41887-L41892](../../scripts/BOTC.galaxy#L41887-L41892)、[L41863](../../scripts/BOTC.galaxy#L41863) |
| `BOTC_TokRender` | 增加 `g_tokFilter[ob] == 8` 分支：按自定义排序取 35 格、写 `g_tokCellTok`、离开该页清 -1 | [L120214-L120350](../../scripts/BOTC.galaxy#L120214-L120350) |
| 点击路由 | `g_tokFilter[p] == 8` 时先查 `g_tokCellTok` 再 `BOTC_TokToggle` | [L13724-L13729](../../scripts/BOTC.galaxy#L13724-L13729) |
| `BOTC_TokToggleAt` | 新增自定义分支：仅 `ob == g_teller`；写 / 撤 `g_cTokOn`；死亡类走互斥；撤死亡类走 `BOTC_ClearDeath` | [L120428-L120801](../../scripts/BOTC.galaxy#L120428-L120801) |
| `BOTC_TokClearAll` | 追加清当前格的自定义块 | [L120803-L120856](../../scripts/BOTC.galaxy#L120803-L120856) |
| 魔典 4 小格 | 两轮循环各加一次自定义块扫描（死亡类优先） | [L42158-L42235](../../scripts/BOTC.galaxy#L42158-L42235) |
| 座位信息文本 | 追加自定义块（按自定义排序） | [L91495-L91525](../../scripts/BOTC.galaxy#L91495-L91525) |

**新函数（拟新增）**：`BOTC_TokCellReset`、`BOTC_TokCustomOrderBuild`、`BOTC_TokCustomMatch`、`BOTC_TokCustomRender`、`BOTC_TokCustomToggle`、`BOTC_TokCustomChip`。

**UI 与存储**

- UI：token 面板第 8 页签 + 自定义页渲染；编辑器与面板都不新增图片素材（图标复用角色图）。
- 存储：**不新增 Bank 键**；token 位置状态不进存档（与现有 token 一致）。

**可独立验收的标准**

1. 板 7 + 自定义角色 → 面板出现「自定义」页签；板 1 → 页签不出现。
2. 说书人给座位放一枚 kind 0 token → 魔典小格、圆桌小格、座位信息都能看到；该玩家生死、中毒、唤醒、胜负**完全不变**。
3. 同一座位放 2 枚不同角色的自定义 token → 两枚都显示，不互相顶掉。
4. 点【清除全部】→ 自定义 token 一并清掉，其它标记行为不变。
5. 玩家（非说书人）切到自定义页并点击 → 提示"仅说书人可放置"，不写 token、不发私聊。
6. 翻页 / 切分类来回切 → 不会把别的 token 打到错座位（`g_tokCellTok` 无残留）。

**单元测试与回归点**：`test_custom_token_panel.py`（页签数量 8+2、`g_tokCellTok` 尺寸与清空路径、仅说书人分支存在、`BOTC_TokMatch` 的 f==8 分支）；回归 2 / 12 / 13 / 14。

**开工前需开发确认的实现前提**

- 底部 10 个按钮在 1320 宽下的最小可读宽度（现有 9 个按钮每格 136，10 个约 122，是否可接受）。
- 自定义页是否复用顶部搜索框（当前设计：复用，按 token 名 / 角色名匹配）。
- 圆桌小格（非魔典）是否也要显示自定义 token（当前设计：随 `BOTC_IsHiddenTok` 一并显示，与内置一致）。

### 8.5 V4 · 死亡自动化（kind 1，必须先于 V5 / V6）

**交付范围**

- 放置即落账：夜间写 `g_deadPending`、白天当场公开；死因固定「夜间·其他 / 白天·非恶魔」（D1）。
- `BOTC_SeatDead` 认自定义死亡 token → 夜里不唤醒、胜负 / 提名 / 投票按已死处理。
- 天亮队列 ③ 兜底扫描覆盖自定义死亡 token；死亡 token 互斥跨两块生效。

**明确不做**

- 不写 `g_deathTok` / `g_deathN`（不新增死因大类，避免影响 `BOTC_DeathRowOf` 的兜底顺序）。
- 不写 `g_roleDeathTok`（它不是角色专属死因）。
- 不做 `byDemon = 1` 分支，也不给说书人"算恶魔击杀"的开关。
- 不拦截也不改写任何既有保护（僧侣 / 士兵 / 镇长 / 僵怖假死）；与内置死亡 token 一样只提示不硬拦。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_IsDeathTok` | `g_tokKind[t] == 1` 也返回 true | [L48990-L49001](../../scripts/BOTC.galaxy#L48990-L49001) |
| `BOTC_DeathTokClearOthers` | 循环覆盖两块；自定义死亡互斥同理 | [L49005-L49022](../../scripts/BOTC.galaxy#L49005-L49022) |
| `BOTC_SeatDead` | 末尾追加自定义死亡判定 | [L49285-L49327](../../scripts/BOTC.galaxy#L49285-L49327) |
| 天亮队列 ③ | 兜底扫描追加自定义死亡 token | [L91988-L92006](../../scripts/BOTC.galaxy#L91988-L92006) |
| `BOTC_TokToggleAt` | 自定义死亡分支：放置 → 落账；撤销 → `BOTC_ClearDeath` | [L120428-L120801](../../scripts/BOTC.galaxy#L120428-L120801) |
| `BOTC_SyncDeathFromTokCore` | 抽出可复用的"落账收尾"子段供自定义路径调用（不改变原有分支行为） | [L49462-L49669](../../scripts/BOTC.galaxy#L49462-L49669) |

**新函数（拟新增）**：`BOTC_SeatHasCustomDeathTok`、`BOTC_CustomDeathTokApply`、`BOTC_CustomDeathTokClear`。

**UI 与存储**：无新增控件、无新增 Bank 键（沿用 V3 的放置入口与 V2 的 kind 定义）。

**可独立验收的标准**

1. 夜间给存活玩家放 kind 1 → 当夜不再被【唤醒下一个】列出（`act == 4` 死亡触发能力除外）；天亮统一播报死讯 + 红叉，且只播一次。
2. 白天放 kind 1 → 当场公开死亡、红叉即时、声称面板立刻切死后条目。
3. 死亡后：胜负计数按已死、不能发起提名、死人票逻辑与内置死亡一致。
4. 与内置死亡 token 互斥：两种放置顺序都只保留一枚；撤掉自定义那枚等于复活（死亡记录清除）。
5. 送葬者 / 守鸦人读到的大类是「夜间·其他」/「白天·非恶魔」，教父不给"外来者死亡"记账，唱诗男孩不触发，僵怖不因它当天算"有人死"以外的额外联动错乱。
6. 保护类（僧侣 / 士兵 / 免死）只给提示，不阻止放置（与内置死亡 token 同口径）。

**单元测试与回归点**：`test_custom_token_death.py`（`BOTC_SeatDead` / `BOTC_IsDeathTok` / 队列③ 三处都引用自定义判定；`byDemon` 恒 0；夜间 pending 与白天立即公开两条路径都存在）；回归 5 / 6 / 7，另加"胜负 / 提名 / 投票"三条人工核对项。

**开工前需开发确认的实现前提**

- `act == 4` 的死亡触发能力角色（守鸦人 / 报丧女妖等）在被打上自定义死亡 token 后仍要唤醒 —— 确认沿用现有例外。
- 落账时 `g_deadType` 填哪一行：`BOTC_DeathRowOf(1, 0)` / `BOTC_DeathRowOf(2, 0)` 的返回值是否足够稳定（是否会因当前剧本缺该大类而落到第 0 行）。
- 是否需要把自定义死亡计入 `g_deathLearned` / 月之子 / 呆瓜 / 认知偏差死亡触发链路（当前设计：计入，与内置一致）。

### 8.6 V5 · 复活自动化（kind 2）

**交付范围**

- 当夜按存活：`BOTC_PendingRevive` 认自定义复活 token → 当夜可被唤醒 / 可被选为目标。
- 天亮：没死 → 静默撤标；已公开死亡 → 自动复活（撤红叉、恢复一次性能力、公屏播报）。
- 白天：已公开死亡 → 立即复活。

**明确不做**

- 不裁剪"复活当夜早于来源位次的角色不补醒"（自定义复活没有来源角色位次可比；`42 / 43 / 113` 的三条裁剪保持原样）。
- 不给自定义复活 token 加"复活后首夜重算"之外的任何新规（`g_seatFirstNight` 逻辑照现有）。
- 不改 `BOTC_ClearDeath` / `BOTC_RestoreOneShot` 的内部行为。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_PendingRevive` | 追加自定义 kind 2 判定 | [L49249-L49256](../../scripts/BOTC.galaxy#L49249-L49256) |
| 天亮队列 ① | "挂着复活标记但没死"判定与清除纳入自定义块 | [L91949-L91961](../../scripts/BOTC.galaxy#L91949-L91961) |
| 天亮队列 ② | 复活排队判定纳入自定义块 | [L91962-L91973](../../scripts/BOTC.galaxy#L91962-L91973) |
| `BOTC_DawnRevealCore` | kind 1 分支清 42/43/113 时一并清该座位的自定义复活 token | [L92097-L92119](../../scripts/BOTC.galaxy#L92097-L92119) |
| `BOTC_TokToggleAt` | 自定义复活分支：白天立即复活；夜间只标记 | [L120428-L120801](../../scripts/BOTC.galaxy#L120428-L120801) |
| `BOTC_WakeSkipNow` | 三条 `BOTC_ProtectTokOn(q, 42/43/113)` 保持不动（自定义不参与） | [L77057-L77081](../../scripts/BOTC.galaxy#L77057-L77081) |

**新函数（拟新增）**：`BOTC_SeatHasCustomReviveTok`、`BOTC_CustomReviveTokClear`、`BOTC_CustomReviveApply`。

**UI 与存储**：无新增控件与键；复活音效复用 `fuhuo` 与现有播报文案。

**可独立验收的标准**

1. 夜间给已公开死亡的玩家放 kind 2 → 当夜按存活（可被唤醒、可被选为目标、不计入胜负死亡数）。
2. 天亮 → 自动复活：红叉撤掉、播报一次、一次性能力恢复（限次能力可再用）。
3. 白天给已公开死亡的玩家放 kind 2 → 立即复活，无红叉残留。
4. 放在没死的人身上 → 天亮静默撤标，无播报、无公私聊输出。
5. 同时存在内置 42/43/113 与自定义复活 → 只复活一次、只播报一次，全部标记清干净。
6. 复活后当夜后续位次能正常唤醒（不被 `g_nightCursorOrd` 卡死）。

**单元测试与回归点**：`test_custom_token_revive.py`（`BOTC_PendingRevive` / 队列①② / `DawnRevealCore` 三处均引用自定义；清除路径覆盖 42/43/113 + 自定义）；回归 8 / 9 / 10。

**开工前需开发确认的实现前提**

- "自定义复活不裁剪夜序"是否接受（否则需要给自定义复活虚拟一个来源位次，会引入新配置项）。
- 天亮队列 ①②③ 的座位去重是否需要额外保护（同一座位同时挂自定义死亡 + 自定义复活时的先后语义：当前设计按现有顺序 ① ② ③，复活优先）。
- 复活后的私聊文案是否复用 `BOTC_InfoSeat` 的既有句式。

### 8.7 V6 · 醉酒中毒自动化（kind 3）

**交付范围**

- 一枚合并档 token 同时算中毒与醉酒（D3）。
- 能力失效链路全通：`BOTC_SeatImpaired` / `BOTC_AbilityWorks` 自动生效。
- 无神论者拦截、哲学家同步、毒醉提示与内置同口径。

**明确不做**

- 不拆分「中毒」/「醉酒」两个独立选项（用户已确认合并）。
- 不改 230 / 231 现有行为，不把自定义毒醉塞进 `BOTC_HarmTokFromDemon`（不算恶魔造成）。
- 不改僧侣保护对自定义毒醉的处理（不挡，与手动 token 7 同权）。
- 不做"毒醉自动到期"（自定义 token 只由说书人手动撤）。

**现有函数（改点）**

| 函数 | 改动 | 位置 |
| --- | --- | --- |
| `BOTC_TokIsImpairTok` | `g_tokKind[t] == 3` 返回 true | [L52872-L52885](../../scripts/BOTC.galaxy#L52872-L52885) |
| `BOTC_SeatHasImpairMark` | 追加自定义块扫描 | [L52889-L52906](../../scripts/BOTC.galaxy#L52889-L52906) |
| `BOTC_SeatIsDrunkRaw` | 追加自定义 kind 3 | [L53016-L53071](../../scripts/BOTC.galaxy#L53016-L53071) |
| `BOTC_SeatIsPoisonedOther` | 追加自定义 kind 3（放在"非僧侣保护"普通分支） | [L53487-L53523](../../scripts/BOTC.galaxy#L53487-L53523) |

**新函数（拟新增）**：`BOTC_SeatHasCustomImpairTok`、`BOTC_TokCustomImpairOn`。

**UI 与存储**：无新增控件与键；提示文案沿用 `BOTC_AtheistImpairNotice` 的 kind 2 分支。

**可独立验收的标准**

1. 放 kind 3 → 该座位能力失效：信息可错、主动技能不生效、被动不生效；夜间仍会被唤醒（面板照开）。
2. 玩家、说书人两侧显示一致；圆桌小格与座位信息都能看到这枚 token。
3. 在场存活的无神论者被放置 → 被拦并提示，与手动打内置毒醉的提示口径一致。
4. 哲学家相关链路（`BOTC_PhiloDrunkSync` / 醉酒（哲学家）90）不被自定义毒醉误清、误打。
5. 与 230 / 231 同时存在 → 判定不重复计数、显示不互相覆盖。
6. 撤掉自定义毒醉 → 能力立刻恢复（同一拍内 `BOTC_SeatImpaired` 回到 false）。

**单元测试与回归点**：`test_custom_token_impair.py`（三个判定点都引用自定义；kind 3 同时命中醉酒与中毒；`BOTC_TokIsImpairTok` 覆盖 256+ 入参；无神论者拦截路径）；回归 11 / 12 / 14。

**开工前需开发确认的实现前提**

- 合并档在提示文案里怎么称呼（「中毒 / 醉酒」并列，还是按 `BOTC_TokIsImpairTok` 的 kind 统一叫「中毒或醉酒」）。
- 自定义毒醉是否要参与"数学家 / 无神论者 / 涡流信息错误"等读 `BOTC_TokIsImpairTok` 的旁路（当前设计：参与，因为是同一枚判定）。
- `BOTC_SeatHasImpairMark` 的扫描成本（196 行 × 192 槽）是否可以接受，还是只在说书人侧按需计算。

### 8.8 每版通用交付要求

- 质量门：完整 `tools/botc.cmd check` + `selftest` + `agents lint`；涉及角色表 / 角色规格的版本才补 `role audit` / `role index --check`。
- 默认不 `build`、不 `inspect`、不启动游戏；用户明确要求发布时才补。
- 每版同步对应专题文档（见 §10），并在 `CHANGELOG.md` 当日分类里随代码提交汇总一次。
- 每版只改本版范围；发现跨版问题先记录，不在同一分支顺手改。


## 9. 不做项、风险与口径状态

### 9.1 不做（重申）

见 §1.3。特别强调：**不改 256 步长、不做玩家侧放置、不做伪造 / 快照显示、不做 DLC 实分配、不做 token 跨局持久化。**

### 9.2 风险

| 风险 | 影响 | 处置 |
| --- | --- | --- |
| `BOTC_SeatDead` 扩自定义死亡 | 胜负 / 提名 / 投票 / 黎明全链路 | 只在真值行生效，且 `g_tokKind == 1` 才计数；单独回归 5 / 7 |
| 自定义死亡无真实来源 | 送葬者 / 守鸦人 / 教父 / 僵怖 / 唱诗男孩读到错误大类 | **已按 D1 定死**：固定 `byDemon = 0`，按夜间·其他 / 白天·非恶魔落账；在回归里写明期望值 |
| 分配槽号随剧本变化 | 已放置的 token 会"换格" | 剧本 / 角色库变更一律先清 token 行（换板已由 `BOTC_GrimClearAllRows` 兜底）；面板每次打开前调 `BOTC_CustomTokSync`（拟新增）幂等重算 |
| 面板控件复用串页 | 点错格子打错 token | 非自定义页时把 `g_tokCellTok` 全置 -1；点击路由按 `g_tokFilter[p]` 分流 |
| 板 7 上限 128 角色 × 3 枚 > 192 池 | 高密度剧本无法全量分配 | **已按 D2 定死**：每角色 3 枚上限 + 顺序分配 + 说书人提示；后续可扩第三块（`512..767`） |
| `g_tokName` 扩 512 后旧逻辑越界 | 空指针 / 数组越界 | `BOTC_TokHidden` / `BOTC_IsHiddenTok` 的 `t > 255` 早退改为 `t >= 512`，并补单测 |
| Bank 键膨胀（最多 200 × 4 = 800 键） | 存档体积 | 可接受（现有角色库已按角色存 10+ 键）；仅对 `tk > 0` 的角色写键 |

### 9.3 口径状态

**已由用户 2026-12-26 拍板（写死，不再讨论）**：见 §8.0 的 D1–D4（死因归「夜间·其他 / 白天·非恶魔」、每角色最多 3 枚、醉酒中毒合并一档、仅说书人可放置）。

**仍留待开发工程师在对应版本开工前确认的，只剩实现前提**（不影响需求口径），逐条列在 §8.2–§8.7 每版末尾的"开工前需开发确认的实现前提"，例如：Bank 键前缀是否与 `t{ID}` 歧义、底部 10 按钮最小宽度、`g_deadType` 兜底行是否稳定、自定义复活是否裁剪夜序、合并档提示文案用词。

## 10. 文档同步清单（随各版本落地）

| 文档 | 需要补的内容 | 落地版本 |
| --- | --- | --- |
| [architecture.md](architecture.md) | 容量章节补 `g_cTokOn` 与双块存储约束（单块 ≤ 334 槽） | V1 |
| [role-index.md](role-index.md) | token 区间表补 `256..447` / `448..511`，注明与角色区间对应关系 | V1 |
| [roles.md](roles.md) | token 规则新增「自定义角色 token」一段：区间、kind、持久化键、自动化口径 | V2（定义 / 键）、V4–V6（各档自动化） |
| [ui-and-sessions.md](ui-and-sessions.md) | §6 补编辑器入口与「自定义 token 分类页」，把"256 槽"表述改为"双块 512" | V2（编辑器）、V3（面板） |
| [regression.md](regression.md) | 新增 §7.3 的 14 条 | V1 起逐版追加 |
| [function-navigation.md](function-navigation.md) | 补 `BOTC_TokGet`、`BOTC_TokSet`、`BOTC_CustomTokSync`、`BOTC_CustomTokRelease`、`BOTC_CustomTokAlloc`、`BOTC_TokCustomToggle`、`BOTC_CustomDeathTokApply`、`BOTC_CustomReviveApply`、`BOTC_SeatHasCustomImpairTok` | 各版随代码 |
| `CHANGELOG.md` | 仅在用户要求提交时，按当日分类汇总一次 | 各版 |
