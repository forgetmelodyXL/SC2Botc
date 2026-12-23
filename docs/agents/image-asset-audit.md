# 图片资源审计（只读，2026-12-18）

> **状态（2026-12-19 订正）**：本文是 2026-12-18 的只读审计快照，基线 `main` 的 `a9ddfe3`，数字与清单都按当时仓库计；
> 下文保持原样，现状以脚本、素材与实测为准。约 4.32 MiB / 98 个 DDS 的基数、§2.3 的覆盖率、§4.1 的孤儿清单与
> §4.3 的缺失项此后已有变化。
>
> 已过期或已处理：① `botc_tk174.dds` 已补齐（9,344 B），§0 与 §4.3 的「疑似缺失」不再成立；
> ② 179 公主 / 180 亡魂 / 181 暴乱的角色图已入库（`assets/game/botc_role179.dds` / `botc_role180.dds` /
> `botc_role181.dds`，各 65,664 B），170–178 的角色图与夜序图当时已在库；这三位的夜序图
> `botc_night179/180/181.dds` 仍缺，`BOTC_NightIconName()` 拼接取不到文件时控件为空白，
> 缺口清单见 [icon-usage-and-fallback.md](icon-usage-and-fallback.md)；
> ③ 130 私货商人的身份图与夜序图不在当时的 30 个清单里，2026-12-18 已按标准规格重做入库
> （65,664 / 29,028 B，仍为未压缩 BGRA、无 mipmap）；④ 2026-12-19「P0 · 孤儿素材清理」删除了 §4.1 的
> 6 个孤儿 DDS 与 2 个 PNG（`botc_tk149/150/156/158.dds`、`ui_sess_knob/track` 的 DDS 与 PNG）；
> ⑤ 现总量 99 个 DDS / 4,791,580 B（角色图 34、夜序图 31、token 图 22），`assets/source` 37 个 PNG，
> §5.3 的 3,364,152 B 压缩收益需按新基数重算。
>
> 仍成立：BGRA 未压缩且无 mipmap；`assets/source` 与 `assets/game` 会漂移；LFS 指针可能被当图片打进地图；
> 126 号只有 DDS、没有 PNG 源图；`base/BOTC.SC2Map` 才是资产大头；图集 / 合图在本项目里做不到。
>
> **2026-12-23 增量（未重算本文快照）**：新增 18「毕业考试」封面 `assets/game/botc_board_byks.dds`
> （262,272 B）与源图 `assets/source/board_18_biyekaoshi.png`（254,207 B），均为 LFS；上文文件数 / 总量仍是
> 2026-12-18 的基数。

审计对象：`assets/game`、`assets/source`、`data/local_assets`、`base/BOTC.SC2Map` 及构建实际收集的图片。
审计基线：main `a9ddfe3`。本次**没有**改资源、没有提交、没有 `build` / `inspect` / 实机。

---

## 0. 结论先行

**有优化空间，但方向不是「图太大」，而是「格式 + 孤儿 + 同一张图画三遍」。**

| 判断 | 数字 | 依据 |
| --- | --- | --- |
| 仓库内可注入图片 | 98 个 DDS，**4,527,032 B（4.32 MiB）** | `assets/game` 实测（LFS pointer 的 `size` 字段） |
| 仓库内源图 | 36 个 PNG，1,423,972 B（1.36 MiB） | `assets/source`，不注入地图 |
| 全部图片格式 | **未压缩 BGRA 32bpp、无 mipmap** | `botc_board_xili.dds` 头实测；其余 97 个按「文件字节 = 128 + W×H×4」逐一对齐推断 |
| 尺寸是否超标 | **基本不超标**，128/85/48/256 分别对应 112/85/43/256 控件 | 见第 3 节；1080p 下控制约 0.90×单位，1440p 约 1.20×，4K 约 1.80× |
| 确定孤儿 | 6 个 DDS + 2 个 PNG，**45,824 B** | 脚本无字面量、无拼接可达，且单测已断言相关特性被移除 |
| 疑似缺失 | `botc_tk174.dds` 被 `g_tokIcon[179]` 引用但仓库无此文件 | 需实机确认隐士 token 图标是否空白 |
| 格式重制收益上限 | **3,364,152 B（74.3%）** | 全部 98 个 DDS 转 BC3/DXT5；MPQ 已压缩，实际收益要 build 后测 |
| 结构去重收益 | **1,095,096 B（24.2%）** | 夜序图 30 个 + token 图 24 个与角色图同源，可只留角色图 |
| 真正的资产大头不在此仓库 | `base/BOTC.SC2Map` 当前体积 **67,227,178 B**（底图瘦身后，LFS pointer 的 `size`），内含约 400+ 张老图 | 见第 7 节限制 |

一句话：**「256 封面塞进 230 控件」的降采样不建议做**（1080p 省 0.25 MB，1440p/4K 直接糊）；性价比最高的是删 6 个孤儿、把 BGRA 换成 DXT5、以及评估「夜序/token 复用角色图」这一项需要改脚本的结构调整。

---

## 1. 方法与证据等级

| 等级 | 含义 | 覆盖 |
| --- | --- | --- |
| **实测** | 直接解析文件字节 | `assets/game/botc_board_xili.dds`（唯一被拉取的运行图）、`assets/source/board_200_xili.png` |
| **推断（高置信）** | LFS pointer 的 `size` 与 128 字节 DDS 头逐一对齐，且宽度与脚本控件尺寸互证 | 其余 97 个 DDS |
| **不可测** | LFS 对象未拉取 / 文件不在仓库 | `base/BOTC.SC2Map` 内部成员、依赖 Mod 内的老图、`data/local_assets`（本检出不存在） |

本环境无 `git-lfs`（`git lfs` 不是命令），`tools/vendor/StormLib.dll` 同样是 131 字节 pointer，因此**无法**读 base map 成员、无法构建、无法 inspect。审计按用户要求只依据 pointer 的 `size` 与已知规范标注，不猜像素内容。

尺寸推断的自洽性（DDS = 128 字节头 + 裸 BGRA）：

| 文件组 | 字节 | 反解 W×H | 脚本控件 | 是否吻合 |
| --- | --- | --- | --- | --- |
| `botc_role*.dds` | 65,664 | 128×128 | 112×112 | 吻合（略大） |
| `botc_night*.dds` | 29,028 | 85×85 | 85×85 | 完全吻合，且脚本注释写明「85×85 小图」 |
| `botc_tk*.dds` | 9,344 | 48×48 | 43×43 | 吻合（略大） |
| `botc_board_*.dds` | 262,272 | 256×256 | 256×256 | 完全吻合（xili 实测为 256×256） |
| `botc_exec_black/blue.dds` | 65,664 | 128×128 | 112×112 | 吻合 |
| `botc_corner_*.dds` | 2,432 | 24×24 | 24×24 | 完全吻合 |
| `botc_frame_silver.dds` | 1,152 | 16×16 | 拉伸成 3×(w−40) | 吻合 |
| `ui_sess_knob/track.dds` | 4,224 | 32×32 | 无消费者 | 孤儿 |

---

## 2. 清单

### 2.1 总量

| 目录 | 图片数 | 真实字节 | 其中 LFS pointer | 是否进地图包 |
| --- | --- | --- | --- | --- |
| `assets/game` | 98（全 DDS） | 4,527,032 | 97（仅 `botc_board_xili.dds` 已拉取） | **是**，注入到包根 |
| `assets/source` | 36（全 PNG） | 1,423,972 | 35（仅 `board_200_xili.png` 已拉取） | 否 |
| `data/local_assets` | 0 | 0 | — | 本该是，但目录不存在（`.gitignore` 已忽略） |
| `base/BOTC.SC2Map` | 未知 | 67,227,178（pointer，底图瘦身后当前体积） | 是 | 作为构建底图整包复制 |

`assets/game` 里除图片外还有 7,460,982 B 非图片文件（CJK 字体 7,176,936 + 226,196、`*.SC2Layout`、`GameUIData.xml`、`SoundData.xml`、`GameStrings.txt`、`NewFontStyles.SC2Style`）。**所以要注入的整包素材是 11.99 MB，图片只占 37.8%，字体占 60%**——图片不是构建体积的第一矛盾。

### 2.2 分组清单

同一组内除路径外的所有字段一致，故按组列出并给出**穷举的索引集合**。

| # | 路径模式 | 数量 | 格式 | 宽高 | 位深/压缩 | 单文件字节 | LFS | 用途 | 引用方（脚本 / 构建） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `assets/game/botc_role{126,148–172,174,176,177,178}.dds` | 30 | DDS | 128×128 | 32bpp A8R8G8B8，无压缩，mip=0 | 65,664 | 是 | 角色头像（魔典 / 标记 / 不在场身份 / 夜间唤醒） | `BOTC_IconName` [L6380-L6435](../../scripts/BOTC.galaxy#L6380-L6435)；调用点 L36052、L38074、L38426、L39647、L39695、L67995、L82746、L114571、L115975 |
| 2 | `assets/game/botc_night{126,148–172,174,176,177,178}.dds` | 30 | DDS | 85×85 | 32bpp，无压缩，mip=0 | 29,028 | 是 | 夜序表 / 角色列表小图 | `BOTC_NightIconName` [L6438-L6494](../../scripts/BOTC.galaxy#L6438-L6494)；调用点 L18084、L19098、L19484、L19548、L20653、L20681 |
| 3 | `assets/game/botc_tk{n}.dds`，n ∈ 126,148–163,167–170,177,220,223 | 24 | DDS | 48×48 | 32bpp，无压缩，mip=0 | 9,344 | 是 | 魔典 token 图标 | `g_tokIcon` 表 [L32893-L34353](../../scripts/BOTC.galaxy#L32893-L34353)；格子 `g_tokIconCtl` 43×43 [L39488](../../scripts/BOTC.galaxy#L39488-L39492)；渲染 L109725 |
| 4 | `assets/game/botc_board_{cscd,yhjm,ghgt,qsx,xili}.dds` | 5 | DDS | 256×256 | 32bpp，无压缩，mip=0 | 262,272 | 是（xili 已拉取，实测头一致） | 选板页封面（含透明底） | `BOTC_BoardPic` [L86966-L87030](../../scripts/BOTC.galaxy#L86966-L87030)；控件 `g_boardPic` 256×256 [L87437](../../scripts/BOTC.galaxy#L87437-L87442)；赋值 L90275、L90293 |
| 5 | `assets/game/botc_corner_{tl,tr,bl,br}.dds` | 4 | DDS | 24×24 | 32bpp，无压缩 | 2,432 | 是 | 面板四角 | `BOTC_FrameSilver` [L23993-L24001](../../scripts/BOTC.galaxy#L23993-L24001)；被 3 处面板调用（L38488、L115895、L115926） |
| 6 | `assets/game/botc_frame_silver.dds` | 1 | DDS | 16×16 | 32bpp，无压缩 | 1,152 | 是 | 面板银边（横向/纵向拉伸成 3px 线） | 同上 `BOTC_FrameSilver` L23994-L23997 |
| 7 | `assets/game/botc_exec_black.dds`、`botc_exec_blue.dds` | 2 | DDS | 128×128 | 32bpp，无压缩 | 65,664 | 是 | 死亡叉（黑 / 蓝两个配色） | `g_grimDead` 创建 L38688-L38692、渲染 L35957-L35963 / L39715-L39721；`g_saySeatDead` L38633、L39658 |
| 8 | `assets/game/ui_sess_knob.dds`、`ui_sess_track.dds` | 2 | DDS | 32×32 | 32bpp，无压缩 | 4,224 | 是 | **已删除的自绘滚动条余料** | 无；`tools/tests/test_tools.py` L1744-L1752 明确断言脚本里不得再出现 |
| 9 | `assets/source/board_{14_cscd,15_yihua,16_gehuaiguidai,200_xili,qiansixi}.png` | 5 | PNG | 未拉取（`board_200_xili` 实测 IHDR 256×256 RGBA8） | PNG，非交错 | 88,343–257,959 | 是 | 板子封面源图 | 不注入；对应运行图见 #4 |
| 10 | `assets/source/role_*.png`（29 个，148–172、174、176–178） | 29 | PNG | 未拉取 | PNG | 5,396–178,605 | 是 | 角色图标源图 | 不注入 |
| 11 | `assets/source/ui_sess_{knob,track}.png` | 2 | PNG | 未拉取 | PNG | 180 / 183 | 是 | 孤儿源图 | 无 |

> `assets/game` 里的图片是**「仓库增量 + 同名覆盖层」**，不是全集：脚本能请求 177 个角色图、177 个夜序图、129 个 token 图、18 个板子封面，仓库只提供约 17%~28%，其余来自 base map / 依赖 Mod（见 2.3）。

### 2.3 脚本请求 vs 仓库覆盖

| 类别 | 脚本可达 | 仓库提供 | 覆盖率 | 缺口去向 |
| --- | --- | --- | --- | --- |
| 角色图 `botc_roleNN` | **177**（0..172 + 174,176,177,178；173/175 在脚本里别名到 130） | 30 | 16.9% | base map / 依赖 Mod（`BOTC_IconName` 注释：打包在依赖的 Mod 里） |
| 夜序图 `botc_nightNN` | **177**（同上） | 30 | 16.9% | 同上 |
| token 图 `botc_tk*` | **129**（127 个数字号 + `tk_good`/`tk_evil`） | 24 | 18.6% | 同上 |
| 板子封面 | **18**（1..17 + 101） | 5 | 27.8% | 同上（`tb/bmr/sv/wf/ybkh/pg/custom/oe/cult/fengya/rochambeau/xinkou/quanyuan` 均不在仓库） |
| 其它 UI（`blank/black/exec/cd*/ability1/2/abstain/voted/todo`） | ≥ 12 个名字，`botc_cd` 还是运行时拼接 | 0 | 0% | base map |
| 边框/角/死亡叉 | 7 | 7 | 100% | — |

`botc_cdNN` 是**运行时拼接**：`"botc_cd" + IntToString(sec) + ".dds"`（[L116068](../../scripts/BOTC.galaxy#L116068)），字面量只出现 `botc_cd10.dds`，其余秒数无法靠字符串搜索判定是否有人用。

### 2.4 逐文件明细

见文末附录 A（134 行，按路径排序，含字节、像素、压缩、LFS 标记）。

---

## 3. 尺寸匹配

### 3.1 换算基准

脚本的坐标是「内部 UI 分辨率」：高度固定 1200，宽度 16:9 = 2133 / 16:10 = 1920 / 4:3 = 1600，另兼容 1920×1080（[L9402-L9429](../../scripts/BOTC.galaxy#L9402-L9429)，文档 [ui-interaction-conventions.md](../../ui-interaction-conventions.md) 3.2 节）。

所以 1080p（16:9）下 1 控件单位 ≈ **0.90 设备像素**（若客户端走 1920×1080 内部空间则 ≈1.00），1440p ≈ 1.20，4K ≈ 1.80。

**「256 封面塞进 230 控件」这个直觉是对的**：256 单位 × 0.9 = 230.4 px。但同时要看到，1440p 下同一个控件要 307 px、4K 下要 461 px——**按 1080p 裁到 230，等于给 1440p 以上直接降质**。

### 3.2 逐项对比

| 图 | 源 px | 控件单位 | 1080p 设备 px | 1440p | 2160p | 1080p 冗余 | 判断 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 角色图 | 128 | 112（魔典/标记/不在场/唤醒）、110（管理面板）、100（剧本角色表） | 100.8 | 134.4 | 201.6 | 1.27× | 折中，**不建议降**；4K 反而不足 |
| 夜序图 | 85 | 85 | 76.5 | 102 | 153 | 1.11× | 基本 1:1，不动 |
| token 图 | 48 | 43 | 38.7 | 51.6 | 77.4 | 1.24× | 折中，不动 |
| 板子封面 | 256 | 256 | 230.4 | 307.2 | 460.8 | 1.11× | 折中，**不建议降到 230** |
| 死亡叉 | 128 | 112 | 100.8 | 134.4 | 201.6 | 1.27× | 同角色图 |
| 四角 | 24 | 24 | 21.6 | 28.8 | 43.2 | 1.11× | 不动 |
| 银边 | 16 | 拉成 3×1360 的线 | 3 px 高 | 3.6 | 5.4 | — | 16×16 → 8×8/4×4 即可，但只省 768 B |

### 3.3 若坚持「按 1080p 降采样」的账

| 图 | 目标 | 单文件省 | 总量 |
| --- | --- | --- | --- |
| 角色图 30 | 128→112 | 15,360 | 460,800 |
| 夜序图 30 | 85→76 | 5,796 | 173,880 |
| token 24 | 48→40 | 2,816 | 67,584 |
| 板子 5 | 256→230（NPOT） | 50,544 | 252,720 |
| **合计** | | | **954,984 B** |

代价：1440p 起全部需要放大采样，又没有 mipmap，边缘会更脏。**收益/风险不划算，列为「不推荐」。**

---

## 4. 未使用 / 孤儿 / 重复 / 缺失 / 命名错位

### 4.1 确定未引用（可安全删）

判定方法：① 全文无对应 `.dds` 字面量；② `BOTC_IconName` / `BOTC_NightIconName` / `g_tokIcon` 三条运行时可拼接路径都到不了该编号；③ 单测已断言特性被移除。

| 文件 | 字节 | 判据 |
| --- | --- | --- |
| `assets/game/ui_sess_knob.dds` | 4,224 | 自绘滚动条已删除；[test_tools.py L1744-L1752](../../tools/tests/test_tools.py#L1744-L1752) 断言源码中不得出现 `ui_sess_knob.dds` |
| `assets/game/ui_sess_track.dds` | 4,224 | 同上 |
| `assets/game/botc_tk149.dds` | 9,344 | 无字面量；`g_tokRole` 没有任何条目指向 149 |
| `assets/game/botc_tk150.dds` | 9,344 | 同上（150 召唤师的 token 走的是别的图） |
| `assets/game/botc_tk156.dds` | 9,344 | 同上 |
| `assets/game/botc_tk158.dds` | 9,344 | 同上 |
| `assets/source/ui_sess_knob.png` | 180 | 源图对应上面已废弃的滚动条 |
| `assets/source/ui_sess_track.png` | 183 | 同上 |

合计 **45,824 B**（地图内）+ 363 B（`assets/source`，不影响包体）。

### 4.2 未找到引用但可能运行时拼接

| 类别 | 结论 |
| --- | --- |
| `botc_roleNN` 全系列 | **不能按字符串搜**。`BOTC_IconName` 用 `"botc_role" + IntToString(idx)` 拼接，0..172 全部可达；仓库里的 30 个全部有效，无孤儿。 |
| `botc_nightNN` | 同上，仓库 30 个全部有效。 |
| `botc_tkNN` | `g_tokIcon` 是字面量表，但 token 号 ≠ 角色号（例如 `g_tokIcon[207] = botc_tk148.dds`，207 是 token 槽位、148 是借用的角色图），所以**必须按 token 表反查**，不能按文件名猜。仓库 24 个里 20 个命中，4 个是 4.1 的孤儿。 |
| `botc_cdNN` | `"botc_cd" + IntToString(sec)` 拼接，任何秒数都可能存在；仓库无该类文件，全部在 base map。 |

### 4.3 疑似缺失

| 资源 | 证据 | 影响 |
| --- | --- | --- |
| `botc_tk174.dds` | `g_tokIcon[179] = "botc_tk174.dds"`（token「是隐士」，[L34290](../../scripts/BOTC.galaxy#L34290)），仓库无此文件；174 属于新角色，base map 冻结时不可能内含 | 若 base map / 依赖 Mod 也没有，隐士 token 图标会空白。**需实机确认** |
| `botc_role126` / `botc_night126` 的源图 | 仓库有 DDS，`assets/source` 无 `role_126_*.png` | 后续想改这个图标只能从 DDS 反推，**源图缺失** |

### 4.4 重复内容

- **哈希级重复：0**。134 个文件的 LFS oid 互不相同（含 2 个实体文件）。
- **内容级重复（同一张画三份）**：角色图 128²、夜序图 85²、token 图 48² 是同一套美术的三个尺寸，共 84 个文件、**3,959,616 B**，其中 1,095,096 B 属于「纯缩放副本」。按脚本注释「夜序小图跟身份图同一套编号规则」可判定同源，但**像素是否完全一致需美术确认**（LFS 未拉取，不能打开比对）。
- **近似重复**：`botc_exec.dds`（base map）/ `botc_exec_black.dds` / `botc_exec_blue.dds` 是同一死亡叉的三个配色，2 份在仓库占 131,328 B。

### 4.5 命名错位

| 现象 | 说明 | 风险 |
| --- | --- | --- |
| `assets/source/board_200_xili.png` → 运行图服务**板号 101** | 历史 200 已映射到 101（`BOTC_BoardValid` 规则） | 按旧号找资源会找不到，命名保留旧号易误导 |
| `assets/source/board_15_yihua.png` → `botc_board_yhjm.dds` | 移花接木：源图用「yihua」，运行图用首字母 `yhjm` | 两套缩写规则混用 |
| `botc_tk220.dds` / `botc_tk223.dds` | 编号是 **token id**（220/223），而其余 `tkNN` 都是**角色号**；对应角色是 177/178 | 与既有约定不一致，后续加 token 容易再错 |
| `botc_tk_good.dds` / `botc_tk_evil.dds` | 与 `tkNN` 数字命名混排 | 同上 |
| `board_16_gehuaiguidai.png` → `botc_board_ghgt.dds`、`board_qiansixi.png` → `botc_board_qsx.dds` | 拼音/首字母混用，但语义一致 | 可接受 |

---

## 5. 格式与打包

### 5.1 DDS 头（实测，`botc_board_xili.dds`）

```
magic                 "DDS "
header size           124（标准 128 字节头）
flags                 0x100F = CAPS|HEIGHT|WIDTH|PITCH|PIXELFORMAT
尺寸                  256×256
pitchOrLinearSize     1024（= 256 × 4）
mipMapCount           0            ← 无 mipmap
pixel format          flags 0x41，fourCC 0，RGBA bits 32
masks                 R=0x00FF0000 G=0x0000FF00 B=0x000000FF A=0xFF000000  ← A8R8G8B8
caps                  0x1000（仅 TEXTURE）
```

结论：**未压缩 32 位 BGRA，无 mipmap，无硬件压缩**。其余 97 个按「128 + W×H×4」字节恒等式推断同格式，且与控件尺寸互证。

### 5.2 无 mipmap 的两个后果

1. **缩小显示会抖动**：1080p 下 128px 图缩到 100.8px（0.79×）、256px 封面缩到 230.4px（0.90×），没有 mip 链，采样靠线性过滤硬扛，细线/文字边缘会闪。
2. **NPOT 挡住补 mip**：夜序图 85×85 不是 2 的幂，补齐 mip 链要改成 96 或 128（POT）。也就是说「加 mipmap」和「保持 85」只能二选一。

显存占用（驱动按未压缩纹理常驻）：角色 30×64 KiB + 板子 5×256 KiB + 夜序 30×28.2 KiB + token 24×9 KiB + 死亡叉 2×64 KiB ≈ **4.32 MiB**，与文件字节一致。转 BC3 后 ≈1.08 MiB。

### 5.3 压缩测算（BC3/DXT5，保留 alpha）

| 组 | 现状 | DXT5 | 单文件省 | 总量省 |
| --- | --- | --- | --- | --- |
| 角色 30 | 65,664 | 16,512 | 49,152 | 1,474,560 |
| 板子 5 | 262,272 | 65,664 | 196,608 | 983,040 |
| 夜序 30 | 29,028 | 7,872 | 21,156 | 634,680 |
| token 24 | 9,344 | 2,432 | 6,912 | 165,888 |
| 死亡叉 2 | 65,664 | 16,512 | 49,152 | 98,304 |
| 四角 4 | 2,432 | 704 | 1,728 | 6,912 |
| 银边 1 | 1,152 | 384 | 768 | 768 |
| **合计** | **4,527,032** | **1,162,880** | | **3,364,152（74.3%）** |

**必须打折看**：`build_map.py` 最后会 `archive.compact()`（[build_map.py L279-L280](../../tools/build_map.py#L279-L280)），MPQ 已用 zlib 压过一遍。BGRA 的平滑插画压缩率可能 50%+，DXT5 数据几乎不可再压，所以**包里实测收益会明显小于 3.36 MB**，只能靠 `build` + `inspect` 量。这也是本次未给出的数字。

### 5.4 PNG 源图是否该入库

- 现状：`assets/source` 36 个 PNG（1.36 MiB）走 LFS，**不参与构建**，是唯一可编辑源。
- 问题：**没有构建期转换**，DDS 是手工提交的产物，源图与产物会漂移。已出现证据：#4.3 的 126 号有 DDS 无 PNG；`ui_sess_*.png` 无对应消费者。
- 建议（不在本次执行）：保留 PNG，但补一个只读的 `tools` 子命令，校验「每个 DDS 有 PNG、每个 PNG 有 DDS、DDS 头合法、像素与控件尺寸档位一致」，让漂移在 CI 暴露。

### 5.5 构建收集顺序与覆盖

1. `TRACKED_ASSETS_DIR = assets/game`，`LOCAL_ASSETS_DIR = data/local_assets`（[botc_config.py L19-L28](../../tools/botc_config.py#L19-L28)）。
2. `collect_local_assets` 按 `sorted(root.rglob("*"))` 递归，跳过符号链接，**路径必须 ASCII**，并拒绝保留成员 `MapScript.galaxy` / `Triggers` / `BOTC_CustomLogic.galaxy`（[build_map.py L47-L67](../../tools/build_map.py#L47-L67)）。
3. `merge_asset_payloads(tracked, local)`：**先仓库、后本地**；同名成员直接 `ValueError("素材路径冲突")`（[L70-L84](../../tools/build_map.py#L70-L84)）。→ **`data/local_assets` 不能覆盖 `assets/game`，只能补不在仓库里的文件**，想本地改一张已有图必须改仓库文件或临时删掉它。
4. 复制 `base/BOTC.SC2Map` → 对每个成员 `put_file(member, path, replace=True)`（[L271-L278](../../tools/build_map.py#L271-L278)）→ **仓库素材按同名覆盖 base map 内的老图**。
5. `compact()` 重打包，最后逐成员回读比对字节（[L288-L315](../../tools/build_map.py#L288-L315)）。

**一个真实的坑**：回读只比字节、**不校验图片格式**。LFS 未拉取时，`assets/game/*.dds` 就是 129~131 字节的 pointer 文本，构建会一路通过回读校验，把这些 pointer 当图片塞进地图 → 进图全是空白贴图，且没有任何报错。建议构建前加 magic 校验（`DDS ` / `\x89PNG`），这是**防回归**，比省字节更重要。

### 5.6 图集 / 合图

**不建议做，且技术上做不到。** 这些图全部通过脚本 `libNtve_gf_SetDialogItemImage` / `CreateDialogItemImage` 按**整张纹理路径**绑定，dialog item 没有 UV 子区参数；只有 XML 布局的 `<Frame>` 才支持 `Texture` + 坐标裁剪，而本项目这些图标都是脚本创建的 dialog item。所以「30 张角色图拼成一张 1024×1024」在本项目里无法取子图。

---

## 6. 建议排序（收益 / 风险 / 工作量）

### P0 — 只改资源，零脚本风险

| # | 动作 | 收益 | 风险 | 工作量 |
| --- | --- | --- | --- | --- |
| 1 | 删 6 个孤儿 DDS（`ui_sess_knob`、`ui_sess_track`、`tk149`、`tk150`、`tk156`、`tk158`）+ 2 个孤儿 PNG | **45,824 B** | 极低（单测已断言滚动条移除；tk 四张已确认无 `g_tokRole` 指向） | 删文件 + 跑一次 `check` |
| 2 | 确认 `botc_tk174.dds` 是否真的缺 | 修一个可见缺陷 | 低 | 实机看「是隐士」token 图标 |
| 3 | 补 `role_126` 源图 | 消除源/产物漂移 | 低 | 美术导出 |

### P1 — 只改资源，需要实机视觉验收

| # | 动作 | 收益 | 风险 | 工作量 |
| --- | --- | --- | --- | --- |
| 4 | 98 个 DDS 全部转 BC3/DXT5（alpha 边缘保真），保持现有像素尺寸 | 上限 **3,364,152 B**，实测按 MPQ 后打 5~7 折估 | 中：DXT 压缩伪影、透明底 logo 边缘可能出现色块，**必须逐图肉眼验收** | 批量转换 + 逐图目检 + 一次完整 `check`/构建 |
| 5 | 银边 16×16 → 8×8 | 768 B | 极低 | 顺手 |
| 6 | 4K 场景反而应该**放大**角色图到 160~192 | 不是省字节，是画面 | 中：包体增加约 +50~80% | 需先明确目标用户的显示器分布 |

### P2 — 需要改脚本

| # | 动作 | 收益 | 风险 | 工作量 |
| --- | --- | --- | --- | --- |
| 7 | 夜序图 / token 图改为复用角色图（删 54 个文件，`BOTC_NightIconName` 与 `g_tokIcon` 全表改写） | **1,095,096 B** + 显存 ~1 MiB | **高**：128px 直接缩小到 85/43 且无 mip，会明显糊/闪；`g_tokIcon` 有 209 条赋值得整体核对 | 改两个函数 + 全表 + 实机逐屏验收 |
| 8 | 死亡叉三个配色合并为一张 + 染色 | 98,304 B（仓库部分） | 中：SC2 dialog item 染色能否复现当前观感未验证 | 需实机试色 |
| 9 | 补构建期图片 magic 校验 | 0 B，防「LFS 未拉取打空图」事故 | 低 | 小工具改动 + 单测 |

### 明确不做

- **板子封面 256 → 230**：省 252,720 B，1440p/4K 全糊。
- **图集合图**：dialog item 无 UV 子区，做不到。
- **按 1080p 全面降采样**：合计 954,984 B，代价是 1440p 以上整体降质。

---

## 7. 本次未覆盖 / 静态无法判定

1. **`base/BOTC.SC2Map` 内部成员完全未审计**（底图瘦身后当前体积 67,227,178 B，LFS pointer，无 `git-lfs`、无 StormLib）。按脚本请求量推算，约 **147 角色图 + 147 夜序图 + 105 token + 13 板子封面 + 约 10 个 UI 图**都在里面；若同样是无压缩 BGRA，估算 15~20 MB 图片，**这才是包体的主要图片成本**。要量化必须 `git lfs pull` 后 `inspect`。
2. **依赖 Mod 的图片**：`BOTC_IconName` 注释写「打包在依赖的 Mod 里」，该 Mod 不在本仓库，未审计。
3. **像素内容一律未打开**：夜序/token 是否与角色图完全同源、exec 三色能否染色替代、DXT5 后的观感，全部需要拉取 LFS + 实机目检。
4. **MPQ 压缩后的实际体积**：未 `build`，74.3% 只是未压缩理论上限。
5. **UI 缩放档位**：1080p 可能是 0.90（2133 内部空间）也可能 1.00（1920 内部空间），脚本两种都兼容；本报告按 0.90 给主值、备注 1.00，实机不同缩放设置下会差 10%。
6. **4K / 21:9 观感**：脚本只兜底四种分辨率，超宽屏与 4K 的图标清晰度未验证。

---

## 8. 复现命令（只读）

```bash
# 图片清单 + LFS pointer 真实字节
find assets -type f \( -name '*.dds' -o -name '*.png' \) -printf '%s\t%p\n' | sort -k2

# 解析 pointer 的 size / oid（本报告用的口径）
python3 - <<'PY'
import pathlib
for p in sorted(pathlib.Path('assets').rglob('*')):
    if p.suffix.lower() not in ('.dds', '.png'):
        continue
    head = p.read_bytes()[:200]
    if head.startswith(b'version https://git-lfs'):
        size = [l for l in head.decode().splitlines() if l.startswith('size ')][0]
        print(p, 'LFS', size)
    else:
        print(p, 'REAL', p.stat().st_size)
PY

# DDS 头（已拉取的文件才可用）
python3 - <<'PY'
import struct
b = open('assets/game/botc_board_xili.dds', 'rb').read()
size, flags, h, w, pitch = struct.unpack('<5I', b[4:24])
mips = struct.unpack('<I', b[4+24:4+28])[0]
print(len(b), w, h, pitch, mips, hex(flags))
PY
```

---

## 附录 A：逐文件明细

| 文件 | 真实字节 | 像素 | 格式 | 磁盘形态 | 用途 / 引用 |
| --- | ---: | --- | --- | --- | --- |
| `assets/game/botc_board_cscd.dds` | 262,272 | 256×256 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 选板封面（板 14）· BOTC_BoardPic |
| `assets/game/botc_board_ghgt.dds` | 262,272 | 256×256 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 选板封面（板 16）· BOTC_BoardPic |
| `assets/game/botc_board_qsx.dds` | 262,272 | 256×256 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 选板封面（板 17）· BOTC_BoardPic |
| `assets/game/botc_board_xili.dds` | 262,272 | 256×256 | DDS 32bpp BGRA，无压缩，mip=0 | **实体文件** | 选板封面（板 101）· BOTC_BoardPic |
| `assets/game/botc_board_yhjm.dds` | 262,272 | 256×256 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 选板封面（板 15）· BOTC_BoardPic |
| `assets/game/botc_corner_bl.dds` | 2,432 | 24×24 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 面板角 · BOTC_FrameSilver |
| `assets/game/botc_corner_br.dds` | 2,432 | 24×24 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 面板角 · BOTC_FrameSilver |
| `assets/game/botc_corner_tl.dds` | 2,432 | 24×24 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 面板角 · BOTC_FrameSilver |
| `assets/game/botc_corner_tr.dds` | 2,432 | 24×24 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 面板角 · BOTC_FrameSilver |
| `assets/game/botc_exec_black.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 死亡叉 · g_grimDead / g_saySeatDead |
| `assets/game/botc_exec_blue.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 死亡叉 · g_grimDead / g_saySeatDead |
| `assets/game/botc_frame_silver.dds` | 1,152 | 16×16 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 面板银边 · BOTC_FrameSilver |
| `assets/game/botc_night126.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 126）· BOTC_NightIconName |
| `assets/game/botc_night148.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 148）· BOTC_NightIconName |
| `assets/game/botc_night149.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 149）· BOTC_NightIconName |
| `assets/game/botc_night150.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 150）· BOTC_NightIconName |
| `assets/game/botc_night151.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 151）· BOTC_NightIconName |
| `assets/game/botc_night152.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 152）· BOTC_NightIconName |
| `assets/game/botc_night153.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 153）· BOTC_NightIconName |
| `assets/game/botc_night154.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 154）· BOTC_NightIconName |
| `assets/game/botc_night155.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 155）· BOTC_NightIconName |
| `assets/game/botc_night156.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 156）· BOTC_NightIconName |
| `assets/game/botc_night157.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 157）· BOTC_NightIconName |
| `assets/game/botc_night158.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 158）· BOTC_NightIconName |
| `assets/game/botc_night159.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 159）· BOTC_NightIconName |
| `assets/game/botc_night160.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 160）· BOTC_NightIconName |
| `assets/game/botc_night161.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 161）· BOTC_NightIconName |
| `assets/game/botc_night162.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 162）· BOTC_NightIconName |
| `assets/game/botc_night163.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 163）· BOTC_NightIconName |
| `assets/game/botc_night164.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 164）· BOTC_NightIconName |
| `assets/game/botc_night165.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 165）· BOTC_NightIconName |
| `assets/game/botc_night166.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 166）· BOTC_NightIconName |
| `assets/game/botc_night167.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 167）· BOTC_NightIconName |
| `assets/game/botc_night168.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 168）· BOTC_NightIconName |
| `assets/game/botc_night169.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 169）· BOTC_NightIconName |
| `assets/game/botc_night170.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 170）· BOTC_NightIconName |
| `assets/game/botc_night171.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 171）· BOTC_NightIconName |
| `assets/game/botc_night172.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 172）· BOTC_NightIconName |
| `assets/game/botc_night174.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 174）· BOTC_NightIconName |
| `assets/game/botc_night176.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 176）· BOTC_NightIconName |
| `assets/game/botc_night177.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 177）· BOTC_NightIconName |
| `assets/game/botc_night178.dds` | 29,028 | 85×85 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 夜序图（角色 178）· BOTC_NightIconName |
| `assets/game/botc_role126.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 126）· BOTC_IconName |
| `assets/game/botc_role148.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 148）· BOTC_IconName |
| `assets/game/botc_role149.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 149）· BOTC_IconName |
| `assets/game/botc_role150.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 150）· BOTC_IconName |
| `assets/game/botc_role151.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 151）· BOTC_IconName |
| `assets/game/botc_role152.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 152）· BOTC_IconName |
| `assets/game/botc_role153.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 153）· BOTC_IconName |
| `assets/game/botc_role154.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 154）· BOTC_IconName |
| `assets/game/botc_role155.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 155）· BOTC_IconName |
| `assets/game/botc_role156.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 156）· BOTC_IconName |
| `assets/game/botc_role157.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 157）· BOTC_IconName |
| `assets/game/botc_role158.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 158）· BOTC_IconName |
| `assets/game/botc_role159.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 159）· BOTC_IconName |
| `assets/game/botc_role160.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 160）· BOTC_IconName |
| `assets/game/botc_role161.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 161）· BOTC_IconName |
| `assets/game/botc_role162.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 162）· BOTC_IconName |
| `assets/game/botc_role163.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 163）· BOTC_IconName |
| `assets/game/botc_role164.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 164）· BOTC_IconName |
| `assets/game/botc_role165.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 165）· BOTC_IconName |
| `assets/game/botc_role166.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 166）· BOTC_IconName |
| `assets/game/botc_role167.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 167）· BOTC_IconName |
| `assets/game/botc_role168.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 168）· BOTC_IconName |
| `assets/game/botc_role169.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 169）· BOTC_IconName |
| `assets/game/botc_role170.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 170）· BOTC_IconName |
| `assets/game/botc_role171.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 171）· BOTC_IconName |
| `assets/game/botc_role172.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 172）· BOTC_IconName |
| `assets/game/botc_role174.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 174）· BOTC_IconName |
| `assets/game/botc_role176.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 176）· BOTC_IconName |
| `assets/game/botc_role177.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 177）· BOTC_IconName |
| `assets/game/botc_role178.dds` | 65,664 | 128×128 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | 角色图（角色 178）· BOTC_IconName |
| `assets/game/botc_tk126.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（126）· g_tokIcon |
| `assets/game/botc_tk148.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（148）· g_tokIcon |
| `assets/game/botc_tk149.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（149）· g_tokIcon |
| `assets/game/botc_tk150.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（150）· g_tokIcon |
| `assets/game/botc_tk151.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（151）· g_tokIcon |
| `assets/game/botc_tk152.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（152）· g_tokIcon |
| `assets/game/botc_tk153.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（153）· g_tokIcon |
| `assets/game/botc_tk154.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（154）· g_tokIcon |
| `assets/game/botc_tk155.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（155）· g_tokIcon |
| `assets/game/botc_tk156.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（156）· g_tokIcon |
| `assets/game/botc_tk157.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（157）· g_tokIcon |
| `assets/game/botc_tk158.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（158）· g_tokIcon |
| `assets/game/botc_tk159.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（159）· g_tokIcon |
| `assets/game/botc_tk160.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（160）· g_tokIcon |
| `assets/game/botc_tk161.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（161）· g_tokIcon |
| `assets/game/botc_tk162.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（162）· g_tokIcon |
| `assets/game/botc_tk163.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（163）· g_tokIcon |
| `assets/game/botc_tk167.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（167）· g_tokIcon |
| `assets/game/botc_tk168.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（168）· g_tokIcon |
| `assets/game/botc_tk169.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（169）· g_tokIcon |
| `assets/game/botc_tk170.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（170）· g_tokIcon |
| `assets/game/botc_tk177.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（177）· g_tokIcon |
| `assets/game/botc_tk220.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（220）· g_tokIcon |
| `assets/game/botc_tk223.dds` | 9,344 | 48×48 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | token 图标（223）· g_tokIcon |
| `assets/game/ui_sess_knob.dds` | 4,224 | 32×32 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | **孤儿**（滚动条已移除） |
| `assets/game/ui_sess_track.dds` | 4,224 | 32×32 | DDS 32bpp BGRA，无压缩，mip=0 | LFS pointer（未拉取） | **孤儿**（滚动条已移除） |
| `assets/source/board_14_cscd.png` | 111,869 | 未拉取 | PNG | LFS pointer（未拉取） | 板子源图（不注入） |
| `assets/source/board_15_yihua.png` | 149,149 | 未拉取 | PNG | LFS pointer（未拉取） | 板子源图（不注入） |
| `assets/source/board_16_gehuaiguidai.png` | 52,727 | 未拉取 | PNG | LFS pointer（未拉取） | 板子源图（不注入） |
| `assets/source/board_200_xili.png` | 88,343 | 256×256 | PNG RGBA8 | **实体文件** | 板子源图（不注入） |
| `assets/source/board_qiansixi.png` | 257,959 | 未拉取 | PNG | LFS pointer（未拉取） | 板子源图（不注入） |
| `assets/source/role_148_ogre.png` | 5,396 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_149_alsaahir.png` | 9,813 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_150_summoner.png` | 10,064 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_151_rascal.png` | 9,004 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_152_pedant.png` | 25,832 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_153_vixen.png` | 12,114 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_154_taotie.png` | 12,381 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_155_paintedskin.png` | 18,462 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_156_guide.png` | 8,468 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_157_envoy.png` | 11,679 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_158_half_immortal.png` | 11,865 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_159_broker.png` | 13,561 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_160_bartender.png` | 31,917 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_161_heshang.png` | 178,605 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_162_gudiao.png` | 15,157 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_163_warden.png` | 14,189 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_164_yinyang.png` | 12,291 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_165_qintianjian.png` | 8,752 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_166_mortician.png` | 9,754 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_167_taowu.png` | 14,812 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_168_guhuoniao.png` | 13,663 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_169_actor.png` | 13,534 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_170_limao.png` | 13,259 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_171_yanshi.png` | 129,009 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_172_brewer.png` | 13,796 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_174_hermit.png` | 14,135 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_176_djinn.png` | 67,276 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_177_angel.png` | 45,820 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/role_178_revolutionary.png` | 18,954 | 未拉取 | PNG | LFS pointer（未拉取） | 角色源图（不注入） |
| `assets/source/ui_sess_knob.png` | 180 | 未拉取 | PNG | LFS pointer（未拉取） | **孤儿**（滚动条已移除） |
| `assets/source/ui_sess_track.png` | 183 | 未拉取 | PNG | LFS pointer（未拉取） | **孤儿**（滚动条已移除） |
