"""自定义 token 方案 V4：死亡能力自动化（2026-12-26，2026-12-27 派生口径修订）。

V4 只接「死亡」这一档（kind 1），口径与内置死亡 token / 真实死亡一致：
  1. 夜间放置：当夜不再被【唤醒下一个】列出（act == 4 的死亡触发能力仍唤醒），
     天亮进入死亡队列只公开一次（红叉 + 死讯 + 记录）。
  2. 白天放置：当场公开死亡；重复落账不会重复播报。
  3. 与内置死亡 token 互斥：两种放置顺序都只保留一枚，两边一起清。
  4. 死因归因（用户 2026-12-27 口径）：按 token 绑定的自定义角色判 ----
     绑定自定义恶魔（阵营 3）→ byDemon = 1，走恶魔击杀派生；否则 byDemon = 0，
     夜间「夜间 · 其他」、白天「白天 · 非恶魔」，不触发恶魔击杀派生。
  5. 保护与派生（用户 2026-12-27 口径）：落账统一走真实死亡入口 BOTC_MarkDeathQuietSrc，
     僵怖假死 / 镇长替死 / 僧侣（仅恶魔绑定）/ 士兵（仅恶魔绑定）都会生效；
     落账后再跑 BOTC_DeathTokTail 与 BOTC_DemonGoneCheck（受害者死亡派生）。
  6. 撤销 / 分配释放：连死亡记录一起清掉（等于复活），不留「没有标记支撑的死讯」。
  7. kind 0 / 2 / 3 本版仍然只写标记（复活留 V5、醉酒中毒留 V6）。

行为用例在 galaxy_lite 里执行脚本的真实函数体；接线用结构断言锁定。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, Interpreter, Parser, tokenize

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BLOCK_SIZE = 196 * 256
TELLER = 1
SEAT = 3
OTHER_SEAT = 4
CUSTOM = 256

CONSTANTS = {
    "c_tokIdCap": 512,
    "c_tokBuiltinUsedMax": 231,
    "c_tokCustomMin": 256,
    "c_tokCustomMax": 447,
    "c_tokCustomSlots": 192,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
}

# 死亡类型表（脚本里 BOTC_GrimInitData 的子集）：用来验死因归因与恶魔击杀派生链路。
DEATH_TOKENS = (16, 19, 21, 10)
DEATH_KINDS = (1, 1, 2, 3)          # 16 夜间·恶魔杀 / 19 夜间·其他 / 21 白天·非恶魔 / 10 处决
DEATH_BY_DEMON = (1, 0, 0, 0)
DEATH_IMP = (1, 0, 0, 0)            # 只有 16「死亡（小恶魔）」走自刀传位

REAL = (
    "BOTC_TokStored",
    "BOTC_TokKindOf",
    "BOTC_TokGet",
    "BOTC_TokSet",
    "BOTC_TokCustomLive",
    "BOTC_TokCustomToggle",
    "BOTC_SeatHasCustomDeathTok",
    "BOTC_IsDeathTok",
    "BOTC_DeathTokClearOthers",
    "BOTC_SeatDead",
    "BOTC_SeatRegDead",
    "BOTC_SettledDead",
    "BOTC_CanWakeAt",
    "BOTC_CustomTokApply",
    "BOTC_CustomTokBoundDemon",
    "BOTC_CustomDeathTokApply",
    "BOTC_CustomDeathTokClear",
    "BOTC_DeathTokTail",
    "BOTC_DawnRevealCore",
    "BOTC_CustomTokRelease",
)

_SOURCE_CACHE: dict[str, str] = {}


def load_script() -> str:
    if "source" not in _SOURCE_CACHE:
        _SOURCE_CACHE["source"] = SCRIPT.read_bytes().decode("utf-8-sig")
    return _SOURCE_CACHE["source"]


def load_clean() -> str:
    if "clean" not in _SOURCE_CACHE:
        _SOURCE_CACHE["clean"] = mask_galaxy_comments_and_strings(load_script())
    return _SOURCE_CACHE["clean"]


def _locate(name: str) -> tuple[int, int]:
    clean = load_clean()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def code_body(name: str) -> str:
    """只去掉注释、保留字符串字面量的函数体，供 galaxy_lite 执行。"""
    opening, closing = _locate(name)
    return strip_comments(load_script()[opening + 1 : closing])


def strip_comments(text: str) -> str:
    out: list[str] = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        nxt = text[index + 1] if index + 1 < size else "\0"
        if char == '"':
            out.append(char)
            index += 1
            while index < size:
                inner = text[index]
                out.append(inner)
                if inner == "\\" and index + 1 < size:
                    out.append(text[index + 1])
                    index += 2
                    continue
                index += 1
                if inner == '"':
                    break
            continue
        if char == "/" and nxt == "/":
            while index < size and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and nxt == "*":
            index += 2
            while index + 1 < size and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def masked_body(name: str) -> str:
    opening, closing = _locate(name)
    return load_clean()[opening + 1 : closing]


def declared_capacity(name: str) -> int:
    match = re.search(
        rf"^[ \t]*(?:bool|int|string)\s*\[\s*(\d+)\s*\]\s+{re.escape(name)}\s*;",
        load_clean(),
        re.MULTILINE,
    )
    if match is None:
        raise AssertionError(f"脚本里找不到数组声明 {name}")
    return int(match.group(1))


def str_array(size: int, label: str) -> Array:
    arr = Array(size, label)
    arr.data = [""] * size
    return arr


def int_array(size: int, label: str, default: int = 0) -> Array:
    arr = Array(size, label)
    arr.data = [default] * size
    return arr


_PARAM_CACHE: dict[str, tuple[str, ...]] = {}


def _param_names(name: str) -> tuple[str, ...]:
    if name not in _PARAM_CACHE:
        clean = load_clean()
        names: list[str] = []
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            header = clean[match.start() : opening]
            inner = header[header.index("(") + 1 : header.rindex(")")]
            names = [part.split()[-1] for part in inner.split(",") if part.strip()]
            break
        _PARAM_CACHE[name] = tuple(names)
    return _PARAM_CACHE[name]


class DeathHarness:
    """执行脚本里真实的自定义 token 死亡链路（SeatDead / 唤醒 / 落账 / 天亮公开）。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_teller"] = TELLER
        self.scope["g_tokOn"] = Array(BLOCK_SIZE, "g_tokOn")
        self.scope["g_cTokOn"] = Array(BLOCK_SIZE, "g_cTokOn")
        self.scope["g_grimSnapTok"] = Array(BLOCK_SIZE, "g_grimSnapTok")
        self.scope["g_fakeTok"] = Array(14 * 256, "g_fakeTok")
        self.scope["g_tokName"] = str_array(512, "g_tokName")
        self.scope["g_tokShort"] = str_array(512, "g_tokShort")
        self.scope["g_tokIcon"] = str_array(512, "g_tokIcon")
        self.scope["g_tokKind"] = Array(512, "g_tokKind")
        self.scope["g_tokRole"] = int_array(512, "g_tokRole", -1)
        self.scope["g_tokBindRole"] = int_array(512, "g_tokBindRole", -1)
        self.scope["g_tokWho"] = Array(14, "g_tokWho")
        self.scope["g_cTokAlloc"] = int_array(192, "g_cTokAlloc", -1)
        self.scope["g_cTokN"] = 0
        self.scope["g_cTokTruncNotified"] = False
        self.scope["g_board"] = 7
        self.scope["g_started"] = True
        self.scope["g_isNight"] = True
        self.scope["g_dayNum"] = 1
        self.scope["g_nightNum"] = 1
        # 死亡类型表
        self.scope["g_deathN"] = len(DEATH_TOKENS)
        self.scope["g_deathTok"] = Array(32, "g_deathTok")
        self.scope["g_deathKind"] = Array(32, "g_deathKind")
        self.scope["g_deathByDemon"] = Array(32, "g_deathByDemon")
        self.scope["g_deathImp"] = Array(32, "g_deathImp")
        for index, token in enumerate(DEATH_TOKENS):
            self.scope["g_deathTok"].set(index, token)
            self.scope["g_deathKind"].set(index, DEATH_KINDS[index])
            self.scope["g_deathByDemon"].set(index, DEATH_BY_DEMON[index])
            self.scope["g_deathImp"].set(index, DEATH_IMP[index])
        # 每格的死亡记录
        for name, default in (
            ("g_deadKind", 0),
            ("g_deadByDemon", 0),
            ("g_deadType", -1),
            ("g_deadNightNum", 0),
            ("g_deadDay", 0),
            ("g_deadClaimDay", -1),
            ("g_revFxCt", 0),
            ("g_zombUsed", 0),
            ("g_skinTarget", 0),
            ("g_seatFirstNight", 0),
        ):
            self.scope[name] = int_array(14, name, default)
        for name in (
            "g_deadShown",
            "g_deadPending",
            "g_deadByCTok",
            "g_liveCorpse",
            "g_liveCorpseLost",
            "g_zombFake",
            "g_deathLearned",
            "g_farmPending",
            "g_goonChosenBy",
            "g_levJinxLost",
            "g_riotJinxLost",
            "g_skinChainBroken",
            "g_leftDeadP",
            "g_hatDone",
            "g_levJinxWake",
            "g_riotJinxWake",
            "g_who",
        ):
            self.scope[name] = Array(14, name)
        for seat in range(14):
            self.scope["g_who"].set(seat, seat)
        self.scope["g_mark"] = Array(196, "g_mark")
        self.scope["g_roleAct"] = Array(200, "g_roleAct")
        self.scope["g_roleAct"].set(0, 1)          # 默认角色：夜晚主动
        # 【V4 派生口径】绑定角色的阵营表（3 = 恶魔）、保护与镇长替死的可控替身
        self.scope["g_roleTeam"] = int_array(1001, "g_roleTeam", 0)
        self.scope["g_mayorHold"] = False
        self.scope["g_mayorAskQ"] = 0
        self.scope["g_mayorAskCTok"] = 0
        self.soldier_seats: set[int] = set()       # BOTC_AbilityWorks(q, 11) 为真的座位
        self.monk_seats: set[int] = set()          # 带着「保护（僧侣）」的座位
        self.blocker_other = ""                    # 其它免死：只提示、不硬拦
        self.mayor_seat = 0                        # 会挂起镇长替死的座位
        self.mayor_calls: list[tuple[int, int, int]] = []
        self.abilities: set[tuple[int, int]] = set()   # BOTC_HasAbility(q, r) 为真的组合
        self.nana_calls: list[int] = []
        self.scope["g_exoBlock"] = 0
        self.scope["g_exoNight"] = 0
        self.scope["g_summonerDone"] = False
        self.scope["g_tcSeat"] = 0
        self.scope["g_tcPending"] = 0
        self.scope["g_twinA"] = 0
        self.scope["g_twinRemake"] = False
        self.scope["g_leftMark"] = False
        self.publishes: list[int] = []
        self.announces: list[str] = []
        self.dawn_announces: list[int] = []
        self.clear_calls: list[int] = []
        self.choirboy: list[int] = []
        self.pms: list[tuple[int, str]] = []
        self.notices: list[tuple[int, str]] = []
        self.compiled = {name: Parser(tokenize(code_body(name))).parse_program() for name in REAL}
        self.funcs: dict[str, object] = {
            "BOTC_LivingCorpseCountsAlive": lambda q: False,
            "BOTC_PendingRevive": lambda q: False,
            "BOTC_DeathRowOf": self.death_row_of,
            "BOTC_DeathBlocker": self.death_blocker,
            "BOTC_TokBindRoleOf": lambda t: int(self.scope["g_tokBindRole"].get(t)),
            "BOTC_RoleTeam": self.role_team,
            "BOTC_AbilityWorks": self.ability_works,
            "BOTC_MayorTakeOver": self.mayor_takeover,
            # 【硬约束】自定义死亡不得走内置角色的传位 / 判胜：真被调用就直接让用例失败。
            "BOTC_DemonGoneCheck": self.forbidden_demon_gone,
            "BOTC_CheckWin": self.forbidden_check_win,
            "BOTC_ZombuulFake": self.forbidden_zombuul_fake,
            "BOTC_NanaLinkCheck": lambda q: self.nana_calls.append(q),
            "BOTC_PublicDead": lambda q: bool(self.scope["g_deadShown"].get(q)),
            "BOTC_PublishDeathNow": self.publish,
            "BOTC_ClearDeath": self.clear_death,
            "BOTC_HasAbility": lambda q, r: (q, r) in self.abilities,
            "BOTC_KeepsAbilityAlive": lambda q: False,
            "BOTC_IsLunatic": lambda q: False,
            "BOTC_SomeoneDiedToday": lambda: False,
            "BOTC_BorrowedSpyWidow": lambda q, r: False,
            "BOTC_NightLimitUsed": lambda q, r: False,
            "BOTC_LeechHostMode": lambda q: False,
            "BOTC_WitchCanAct": lambda q: True,
            "BOTC_MissionaryActive": lambda: False,
            "BOTC_ChoirboyKingDead": lambda: False,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
            "BOTC_NameStr": lambda q: f"座位{q - 1}",
            "BOTC_Notice": self.notice,
            "BOTC_NoticeKeep": self.notice,
            # 【V6】放置入口在写入之前统一问一次「无神论者拦不拦」；本文件只测死亡档，不拦。
            "BOTC_AtheistBlockTokAdd": lambda ob, seat, t: False,
            "BOTC_AtheistImpairNotice": lambda seat, kind, t: None,
            "BOTC_PmStore": self.pm_store,
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_HatDeath": lambda q: None,
            "BOTC_BansheeAnnounce": lambda q: self.dawn_announces.append(q),
            "BOTC_ChoirboyCheck": lambda q: self.choirboy.append(q),
            "BOTC_BartenderSync": lambda: None,
            "BOTC_GoonRelease": lambda q: None,
            "BOTC_PlaySfx": lambda name: None,
            "BOTC_PubAnnounce": self.announces.append,
            "BOTC_PeriodRecord": lambda text: None,
            "BOTC_PeriodStr": lambda: "第 1 天",
            "BOTC_DeadKindStr": lambda q: "夜间死亡",
            "BOTC_DeclareRender": lambda: None,
            "BOTC_MoonChildCheck": lambda q, src: None,
            "BOTC_KlutzCheck": lambda q, src: None,
            "BOTC_CogDeathCheck": lambda q, src: None,
            "BOTC_SailorSync": lambda: None,
            "BOTC_LleechSync": lambda: None,
            "BOTC_TeaLadySync": lambda: None,
            "BOTC_VillageSync": lambda: None,
            "BOTC_DeadVoteMarkClear": lambda q: None,
            "BOTC_DeathChoiceEnd": lambda q: None,
            # 【V5 起】BOTC_TokCustomToggle 的放置入口会分派复活档；本文件只测死亡档，
            #   场景里目标都没死，真实函数同样空转，这里给一个空替身即可（不改本文件任何预期）。
            "BOTC_CustomReviveApply": lambda q, t: None,
        }
        for name in REAL:
            self.funcs[name] = self._make(name)
        self.scope["g_tokWho"].set(TELLER, SEAT)
        self.scope["g_mark"].set((TELLER * 14) + SEAT, 1)      # 角色 0（镇民）
        self.scope["g_mark"].set((TELLER * 14) + OTHER_SEAT, 1)

    # ── 脚本函数的真实执行 ─────────────────────────────────────
    def notice(self, player: int, message: str) -> None:
        self.notices.append((player, message))

    def pm_store(self, player: int, message: str) -> None:
        self.pms.append((player, message))

    def publish(self, q: int) -> None:
        """BOTC_PublishDeathNow 的可观测替身：记一次播报并公开红叉。"""
        self.publishes.append(q)
        self.scope["g_deadShown"].set(q, True)
        self.scope["g_deadPending"].set(q, False)

    def clear_death(self, q: int) -> None:
        """BOTC_ClearDeath 的可观测替身：清死亡记录（真实函数另有源码断言）。"""
        self.clear_calls.append(q)
        self.scope["g_deadShown"].set(q, False)
        self.scope["g_deadPending"].set(q, False)
        self.scope["g_deadByCTok"].set(q, False)
        self.scope["g_deadKind"].set(q, 0)
        self.scope["g_deadByDemon"].set(q, 0)
        self.scope["g_deadType"].set(q, -1)
        self.scope["g_deadNightNum"].set(q, 0)
        self.scope["g_deadDay"].set(q, 0)
        self.scope["g_deadClaimDay"].set(q, -1)

    def death_row_of(self, kind: int, by_demon: int) -> int:
        """与脚本同口径的最小实现：先精确匹配 (kind, byDemon)，再退到同 kind，最后 0。"""
        rows = range(len(DEATH_TOKENS))
        for row in rows:
            if DEATH_KINDS[row] == kind and DEATH_BY_DEMON[row] == by_demon:
                return row
        for row in rows:
            if DEATH_KINDS[row] == kind:
                return row
        return 0

    # ── 保护 / 镇长替死 / 硬约束闸门的替身 ─────────────────────
    def role_team(self, r: int) -> int:
        if r < 0 or r >= 1001:
            return -1
        return int(self.scope["g_roleTeam"].get(r))

    def ability_works(self, q: int, r: int) -> bool:
        """只模拟士兵（11）：本元素用例里其余能力一律按不生效。"""
        return r == 11 and q in self.soldier_seats

    def death_blocker(self, q: int, kind: int, by: int, ignore: bool) -> str:
        """与脚本同口径的最小实现：僧侣只在 byDemon == 1 时挡，其余免死走可配置项。"""
        if by == 1 and q in self.monk_seats:
            return "保护（僧侣）"
        return self.blocker_other

    def mayor_takeover(self, q: int, row: int, by: int, src_role: int, src: int,
                       tok_path: bool, tok: int) -> bool:
        self.mayor_calls.append((q, row, by))
        return q == self.mayor_seat

    def forbidden_demon_gone(self):
        raise AssertionError("自定义死亡不得走 BOTC_DemonGoneCheck（内置传位闸门）")

    def forbidden_check_win(self) -> None:
        raise AssertionError("自定义死亡不得在 V4 路径里判胜负")

    def forbidden_zombuul_fake(self, q: int) -> bool:
        raise AssertionError("自定义死亡不得走 BOTC_ZombuulFake（僵怖假死是内置角色能力）")

    def _make(self, name: str):
        def call(*args):
            interp = Interpreter(self.scope, self.funcs, lenient=False)
            for param, value in zip(_param_names(name), args):
                interp.frame.vars[param] = value
            return interp.run(self.compiled[name])

        return call

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    # ── 场景准备 ───────────────────────────────────────────────
    def assign(self, kinds, bind_role=301) -> None:
        """按顺序分配自定义 token（下标 0 起 = 256 起），kinds = 每枚的能力档。

        bind_role 可以是单个角色 ID，也可以是与 kinds 等长的列表（用来区分恶魔 / 非恶魔绑定）。
        """
        for index, kind in enumerate(kinds):
            token = CUSTOM + index
            role = bind_role if isinstance(bind_role, int) else bind_role[index]
            self.scope["g_tokName"].set(token, f"自定义{index}")
            self.scope["g_tokShort"].set(token, f"自{index}")
            self.scope["g_tokIcon"].set(token, "botc_role301.dds")
            self.scope["g_tokRole"].set(token, role)
            self.scope["g_tokBindRole"].set(token, role)
            self.scope["g_tokKind"].set(token, kind)
            self.scope["g_cTokAlloc"].set(index, role)
        self.scope["g_cTokN"] = len(kinds)

    def toggle(self, seat: int, token: int) -> None:
        self.scope["g_tokWho"].set(TELLER, seat)
        self.call("BOTC_TokCustomToggle", TELLER, token)

    def dawn_reveal(self, seat: int, kind: int) -> None:
        self.call("BOTC_DawnRevealCore", seat, kind)

    def seat_dead(self, seat: int) -> bool:
        return bool(self.call("BOTC_SeatDead", seat))

    def seat_reg_dead(self, seat: int) -> bool:
        return bool(self.call("BOTC_SeatRegDead", seat))

    def settled_dead(self, seat: int) -> bool:
        return bool(self.call("BOTC_SettledDead", seat))

    def can_wake(self, seat: int) -> bool:
        return bool(self.call("BOTC_CanWakeAt", seat))

    def marked(self, seat: int, token: int) -> bool:
        return bool(self.call("BOTC_TokGet", TELLER, seat, token))

    def builtin_tokens_on(self, seat: int) -> list[int]:
        row = (TELLER * 14) + seat
        return [t for t in range(256) if self.scope["g_tokOn"].get((row * 256) + t)]

    def custom_marks_on(self, seat: int) -> list[int]:
        return [t for t in range(CUSTOM, CUSTOM + 32) if self.marked(seat, t)]


class DeathPlacementTests(unittest.TestCase):
    """① 放置落账：夜间 pending / 白天当场公开，且只播一次。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1])

    def test_night_place_waits_for_dawn(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.assertTrue(bool(self.h.scope["g_deadPending"].get(SEAT)))
        self.assertFalse(bool(self.h.scope["g_deadShown"].get(SEAT)))
        self.assertEqual(self.h.publishes, [])                 # 夜间不提前播报
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 1)
        self.assertEqual(int(self.h.scope["g_deadNightNum"].get(SEAT)), 1)
        self.assertEqual(int(self.h.scope["g_deadDay"].get(SEAT)), 0)

    def test_dawn_publishes_exactly_once(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(self.h.announces, [])                 # 夜里不提前播报
        self.h.dawn_reveal(SEAT, 2)
        self.assertEqual(len(self.h.announces), 1)
        self.assertIn("已死亡", self.h.announces[0])
        self.assertTrue(bool(self.h.scope["g_deadShown"].get(SEAT)))
        self.assertFalse(bool(self.h.scope["g_deadPending"].get(SEAT)))
        # 再走一次天亮队列（pending 已清）：同一格不会再播一次
        self.h.dawn_reveal(SEAT, 2)
        self.assertEqual(len(self.h.announces), 1)

    def test_day_place_publishes_immediately(self) -> None:
        self.h.scope["g_isNight"] = False
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(self.h.publishes, [SEAT])
        self.assertTrue(bool(self.h.scope["g_deadShown"].get(SEAT)))
        self.assertFalse(bool(self.h.scope["g_deadPending"].get(SEAT)))
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 2)   # 白天 · 非恶魔
        self.assertEqual(int(self.h.scope["g_deadDay"].get(SEAT)), 1)
        self.assertEqual(int(self.h.scope["g_deadNightNum"].get(SEAT)), 0)
        # 已经公开死亡后再落账一次：不重复播报
        self.h.call("BOTC_CustomDeathTokApply", SEAT, CUSTOM)
        self.assertEqual(self.h.publishes, [SEAT])

    def test_kind_without_death_only_flips_the_mark(self) -> None:
        self.h.assign([0, 2, 3])
        for token in (CUSTOM, CUSTOM + 1, CUSTOM + 2):
            with self.subTest(token=token):
                self.h.toggle(SEAT, token)
                self.assertTrue(self.h.marked(SEAT, token))
                self.assertFalse(self.h.seat_dead(SEAT))
                self.assertFalse(bool(self.h.scope["g_deadPending"].get(SEAT)))
                self.assertEqual(self.h.publishes, [])
                self.h.toggle(SEAT, token)
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)


class WakeAndStatusTests(unittest.TestCase):
    """② 夜里不唤醒；胜负 / 提名 / 投票按已死。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1, 0])

    def test_night_custom_death_blocks_wake(self) -> None:
        self.h.scope["g_isNight"] = True
        self.assertTrue(self.h.can_wake(SEAT))
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.can_wake(SEAT))
        # 同一座位上的 kind 0 token 不影响唤醒
        self.h.toggle(OTHER_SEAT, CUSTOM + 1)
        self.assertTrue(self.h.can_wake(OTHER_SEAT))

    def test_death_trigger_role_still_wakes(self) -> None:
        """act == 4（守鸦人这类死亡触发能力）沿用既有例外，仍会被唤醒。"""
        self.h.scope["g_isNight"] = True
        self.h.scope["g_roleAct"].set(0, 4)
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.can_wake(SEAT))

    def test_nomination_and_vote_treat_as_dead(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertTrue(self.h.seat_reg_dead(SEAT))
        # 夜里只登记待公布：胜负人数先不算，天亮公开后才算
        self.assertFalse(self.h.settled_dead(SEAT))
        self.h.dawn_reveal(SEAT, 2)
        self.assertTrue(self.h.settled_dead(SEAT))

    def test_day_death_settles_immediately(self) -> None:
        self.h.scope["g_isNight"] = False
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertTrue(self.h.settled_dead(SEAT))


class AttributionTests(unittest.TestCase):
    """③ 死因归因：非恶魔绑定一律 byDemon = 0，不误触发依赖恶魔击杀的链路。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1])

    def test_night_death_is_not_demon_kill(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 0)
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 1)   # 夜间
        # 自定义死亡不落内置死因行：传位闸门读的就是 g_deadType，-1 永远不匹配
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)
        self.assertEqual(self.h.choirboy, [])                  # 唱诗男孩不触发
        self.assertEqual(self.h.builtin_tokens_on(SEAT), [])   # 不写任何内置死亡标记

    def test_day_death_is_not_demon_kill(self) -> None:
        self.h.scope["g_isNight"] = False
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 0)
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 2)   # 白天
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)
        self.assertEqual(self.h.choirboy, [])
        # 不写「死于今日」57 / 「死于今日（教父）」56，也不写处决 / 恶魔那一格
        self.assertEqual(self.h.builtin_tokens_on(SEAT), [])


class ExclusiveTests(unittest.TestCase):
    """④ 与内置死亡 token 互斥（两种顺序都只留一枚）。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1])

    def _place_builtin(self, token: int) -> None:
        """按 BOTC_TokToggleAt 的顺序模拟内置死亡 token：先互斥、再点亮、再落账（byDemon 取表值）。"""
        row = (TELLER * 14) + SEAT
        self.h.call("BOTC_DeathTokClearOthers", row, token, False)
        self.h.scope["g_tokOn"].set((row * 256) + token, True)
        table = DEATH_TOKENS.index(token)
        self.h.scope["g_deadKind"].set(SEAT, DEATH_KINDS[table])
        self.h.scope["g_deadByDemon"].set(SEAT, DEATH_BY_DEMON[table])
        self.h.scope["g_deadType"].set(SEAT, table)
        self.h.scope["g_deadByCTok"].set(SEAT, False)          # SyncDeathFromTokCore 的口径
        self.h.scope["g_deadPending"].set(SEAT, True)

    def test_builtin_first_then_custom(self) -> None:
        self.h.scope["g_isNight"] = True
        self._place_builtin(16)
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.assertEqual(self.h.builtin_tokens_on(SEAT), [])   # 内置那一枚被撤掉
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 0)
        self.assertTrue(bool(self.h.scope["g_deadByCTok"].get(SEAT)))

    def test_custom_first_then_builtin(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self._place_builtin(16)
        self.assertEqual(self.h.custom_marks_on(SEAT), [])     # 自定义那一枚被撤掉
        self.assertTrue(self.h.marked(SEAT, 16))
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))

    def test_custom_death_tokens_exclude_each_other(self) -> None:
        self.h.assign([1, 1])
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.h.toggle(SEAT, CUSTOM + 1)
        self.assertEqual(self.h.custom_marks_on(SEAT), [CUSTOM + 1])


class RevokeTests(unittest.TestCase):
    """⑤ 撤销 / 分配释放：连死亡记录一起清掉。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1])

    def test_revoke_equals_revive(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertFalse(bool(self.h.scope["g_deadPending"].get(SEAT)))
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)
        self.assertEqual(self.h.publishes, [])                  # 夜里撤标不播报

    def test_release_clears_death_while_started(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.h.call("BOTC_CustomTokRelease")
        self.assertEqual(int(self.h.scope["g_cTokN"]), 0)
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))
        self.assertIn(SEAT, self.h.clear_calls)

    def test_release_before_start_only_clears_the_flag(self) -> None:
        self.h.scope["g_started"] = False
        self.h.scope["g_deadByCTok"].set(SEAT, True)
        self.h.call("BOTC_CustomTokRelease")
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))
        self.assertEqual(self.h.clear_calls, [])


class WiringTests(unittest.TestCase):
    """⑥ 结构接线：判定 / 互斥 / 天亮兜底 / 清理 / 换座。"""

    def test_flag_array_is_per_seat_and_swapped(self) -> None:
        self.assertEqual(declared_capacity("g_deadByCTok"), 14)
        swap = masked_body("BOTC_SeatSwap")
        self.assertIn("g_deadByCTok[x]", swap)
        self.assertIn("g_deadByCTok[y]", swap)
        handover = masked_body("BOTC_TellerHandover")
        self.assertIn("g_deadByCTok[posOld]", handover)
        self.assertIn("g_deadByCTok[seat]", handover)
        self.assertIn("g_deadByCTok[i] = false;", masked_body("BOTC_ResetGameVars"))

    def test_seat_dead_reads_custom_death_token(self) -> None:
        body = masked_body("BOTC_SeatDead")
        self.assertIn("BOTC_SeatHasCustomDeathTok(q)", body)

    def test_is_death_tok_covers_kind_death(self) -> None:
        body = masked_body("BOTC_IsDeathTok")
        self.assertIn("BOTC_TokKindOf(t) == c_tokKindDeath", body)

    def test_death_token_exclusion_covers_custom_block(self) -> None:
        body = masked_body("BOTC_DeathTokClearOthers")
        self.assertIn("c_tokCustomMin", body)
        self.assertIn("c_tokCustomMax", body)
        self.assertIn("BOTC_TokKindOf(t) != c_tokKindDeath", body)
        # 伪造魔典不承载自定义块：fake 分支必须先返回，不能走进自定义块的循环
        fake_at = body.index("if (fake)")
        self.assertLess(fake_at, body.index("c_tokCustomMin"))
        self.assertIn("return;", body[fake_at : body.index("c_tokCustomMin")])

    def test_dawn_queue_scans_custom_death_tokens(self) -> None:
        body = masked_body("BOTC_DawnResolveCore")
        self.assertIn("if (!hasTok && BOTC_SeatHasCustomDeathTok(q))", body)

    def test_clear_death_clears_custom_marks_and_flag(self) -> None:
        body = masked_body("BOTC_ClearDeath")
        self.assertIn("g_deadByCTok[q] = false;", body)
        self.assertIn("BOTC_TokKindOf(t) != c_tokKindDeath", body)
        self.assertIn("BOTC_TokSet(g_teller, q, t, false);", body)

    def test_sync_death_from_tok_marks_record_source(self) -> None:
        body = masked_body("BOTC_SyncDeathFromTokCore")
        self.assertIn("g_deadByCTok[q] = false;", body)
        self.assertIn("BOTC_DeathTokTail(q, t);", body)

    def test_release_clears_death_state(self) -> None:
        body = masked_body("BOTC_CustomTokRelease")
        self.assertIn("if (g_deadByCTok[q])", body)
        self.assertIn("BOTC_ClearDeath(q);", body)
        self.assertLess(body.index("if (g_deadByCTok[q])"), body.index("g_cTokN = 0;"))

    def test_toggle_dispatches_by_kind(self) -> None:
        toggle = masked_body("BOTC_TokCustomToggle")
        self.assertIn("BOTC_CustomTokApply(seat, t, on);", toggle)
        apply_body = masked_body("BOTC_CustomTokApply")
        self.assertIn("c_tokKindDeath", apply_body)
        # V4 只接死亡档：复活 / 醉酒中毒仍然空转
        self.assertNotIn("c_tokKindRevive", apply_body)
        self.assertNotIn("c_tokKindImpair", apply_body)

    def test_custom_death_apply_keeps_only_the_three_derivatives(self) -> None:
        body = masked_body("BOTC_CustomDeathTokApply")
        # ① 归因看绑定的自定义角色（恶魔 → byDemon = 1），不再写死 0
        self.assertIn("BOTC_CustomTokBoundDemon(t)", body)
        self.assertIn("by = 1;", body)
        # ② 镇长替死与内置死亡 token 同一条通道
        self.assertIn("BOTC_MayorTakeOver(q, row, by, -1, 0, false, -1)", body)
        # ③ 僧侣 / 士兵：士兵显式判，僧侣走 BOTC_DeathBlocker（只认 byDemon == 1）
        self.assertIn("if (by == 1 && BOTC_AbilityWorks(q, 11))", body)
        self.assertIn("BOTC_DeathBlocker(q, kind, by, false)", body)
        self.assertIn('if (blk == "保护（僧侣）")', code_body("BOTC_CustomDeathTokApply"))
        self.assertIn("g_deadByCTok[q] = true;", body)
        self.assertIn("BOTC_DeathTokTail(q, -1);", body)
        # 恶魔击杀派生：祖母联动只在恶魔归因时跑
        self.assertIn("if (by == 1) {", body)
        self.assertIn("BOTC_NanaLinkCheck(q);", body)
        # 不新增死因大类：只读死亡表取大类，不写 g_deathTok / g_deathN / g_roleDeathTok
        for forbidden in ("g_deathTok", "g_deathN", "g_roleDeathTok"):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)
        # 硬约束：不碰内置角色的传位 / 僵怖假死 / 判胜
        for forbidden in ("BOTC_ZombuulFake", "BOTC_DemonGoneCheck", "BOTC_CheckWin",
                          "BOTC_MarkDeathQuietSrc", "BOTC_MarkDeathRowTok"):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)

    def test_protection_marks_are_reverted_when_death_blocked(self) -> None:
        body = masked_body("BOTC_CustomDeathTokApply")
        # 士兵 / 僧侣挡住时要把刚放上的标记撤掉，否则 BOTC_SeatDead 会靠标记判成死
        soldier = body[body.index("BOTC_AbilityWorks(q, 11)") : body.index("BOTC_DeathBlocker(q, kind, by, false)")]
        self.assertIn("BOTC_TokSet(g_teller, q, t, false);", soldier)
        raw = code_body("BOTC_CustomDeathTokApply")
        monk = raw[raw.index('if (blk == "保护（僧侣）")') : raw.index('if (blk != "")')]
        self.assertIn("BOTC_TokSet(g_teller, q, t, false);", monk)

    def test_tail_is_shared_with_builtin_path(self) -> None:
        body = masked_body("BOTC_DeathTokTail")
        self.assertIn("g_deadPending[q] = true;", body)
        self.assertIn("BOTC_PublishDeathNow(q);", body)
        self.assertIn("&& g_deadKind[q] == 1", body)          # 农夫仍只认夜间死亡
        self.assertIn("if (g_deathTok[k] != t) { continue; }", body)   # 内置死亡 token 仍按 token 查表
        # 自定义死亡（t < 0）没有内置死因行：唱诗男孩改按这一格记下的死因大类 / 归因判断
        self.assertIn("if (t < 0) {", body)
        self.assertIn("g_deadKind[q] == 1 && g_deadByDemon[q] == 1", body)


# 绑定角色：401 = 自定义恶魔（阵营 3），400 = 自定义非恶魔（阵营 0）
DEMON_ROLE = 401
PLAIN_ROLE = 400


class DemonAttributionTests(unittest.TestCase):
    """⑦ 归因：只有「绑定自定义恶魔」才按恶魔能力造成，才触发恶魔击杀派生。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1, 1], bind_role=[DEMON_ROLE, PLAIN_ROLE])
        self.h.scope["g_roleTeam"].set(DEMON_ROLE, 3)
        self.h.scope["g_roleTeam"].set(PLAIN_ROLE, 0)
        self.h.scope["g_isNight"] = True

    def test_demon_bound_token_is_demon_kill(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 1)
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 1)
        # 贤者（59）醒来要的两条前提：被恶魔杀 + 死亡夜 = 今晚
        self.assertEqual(int(self.h.scope["g_deadNightNum"].get(SEAT)), int(self.h.scope["g_nightNum"]))
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertEqual(self.h.nana_calls, [SEAT])          # 恶魔击杀派生（祖母联动）照常触发

    def test_plain_bound_token_is_not_demon_kill(self) -> None:
        self.h.toggle(OTHER_SEAT, CUSTOM + 1)
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(OTHER_SEAT)), 0)
        self.assertEqual(self.h.nana_calls, [])              # 不触发恶魔击杀派生
        self.assertTrue(self.h.seat_dead(OTHER_SEAT))        # 但死亡本身照常成立

    def test_day_death_keeps_attribution(self) -> None:
        self.h.scope["g_isNight"] = False
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(int(self.h.scope["g_deadKind"].get(SEAT)), 2)     # 白天
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 1)  # 仍是恶魔能力造成
        self.assertEqual(int(self.h.scope["g_deadDay"].get(SEAT)), int(self.h.scope["g_dayNum"]))

    def test_soldier_immune_only_for_demon_binding(self) -> None:
        self.h.soldier_seats.add(SEAT)
        self.h.soldier_seats.add(OTHER_SEAT)
        self.h.toggle(SEAT, CUSTOM)                     # 恶魔绑定 → 士兵免疫
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertEqual(self.h.custom_marks_on(SEAT), [])                 # 保护生效：标记撤掉
        self.assertTrue(any("士兵" in text for _, text in self.h.pms))
        self.h.toggle(OTHER_SEAT, CUSTOM + 1)           # 非恶魔绑定 → 士兵不免疫
        self.assertTrue(self.h.seat_dead(OTHER_SEAT))

    def test_monk_protection_only_for_demon_binding(self) -> None:
        self.h.monk_seats.add(SEAT)
        self.h.monk_seats.add(OTHER_SEAT)
        self.h.toggle(OTHER_SEAT, CUSTOM + 1)           # 非恶魔绑定：僧侣不挡
        self.assertTrue(self.h.seat_dead(OTHER_SEAT))
        self.h.toggle(SEAT, CUSTOM)                     # 恶魔绑定：僧侣挡住
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertEqual(self.h.custom_marks_on(SEAT), [])
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))

    def test_choirboy_only_for_demon_binding(self) -> None:
        self.h.abilities.add((SEAT, 104))          # 唱诗男孩（108）在场上
        self.h.abilities.add((OTHER_SEAT, 104))
        self.h.toggle(SEAT, CUSTOM)                # 恶魔绑定 → 国王被恶魔杀，提醒说书人
        self.assertEqual(self.h.choirboy, [SEAT])
        self.h.toggle(OTHER_SEAT, CUSTOM + 1)      # 非恶魔绑定 → 不提醒
        self.assertEqual(self.h.choirboy, [SEAT])

    def test_other_immunity_is_only_a_notice(self) -> None:
        self.h.blocker_other = "不会死亡（水手）"
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))         # 沿用 V4 口径：只提示，不硬拦
        self.assertTrue(any("不会死亡（水手）" in text for _, text in self.h.pms))
        self.assertFalse(any("不生效" in text for _, text in self.h.pms))


class NoBuiltinAbilityLeakTests(unittest.TestCase):
    """⑧ 硬约束：自定义角色自身没有「小恶魔传位」和「僵怖假死」能力，V4 路径不得放行。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1], bind_role=DEMON_ROLE)
        self.h.scope["g_roleTeam"].set(DEMON_ROLE, 3)
        self.h.scope["g_isNight"] = True

    def test_custom_death_never_records_builtin_death_row(self) -> None:
        # 座位真身是小恶魔（21），归因也是恶魔，但 g_deadType 必须保持 -1：
        #   BOTC_DemonGoneCheck 的传位闸门读的就是这一格，-1 永远不匹配。
        self.h.scope["g_mark"].set((TELLER * 14) + SEAT, 22)
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 1)
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)

    def test_zombuul_seat_dies_without_fake(self) -> None:
        # 座位真身是僵怖（43）：自定义死亡直接落账，不消耗假死、不写待公布假死
        self.h.scope["g_mark"].set((TELLER * 14) + SEAT, 44)
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertFalse(bool(self.h.scope["g_zombFake"].get(SEAT)))
        self.assertFalse(any("假死" in text for _, text in self.h.pms))

    def test_succession_gate_is_untouched(self) -> None:
        body = masked_body("BOTC_DemonGoneCheck")
        self.assertIn("g_deathImp[g_deadType[demonSeat]] == 1", body)   # 内置闸门原样
        self.assertNotIn("g_deadByCTok", body)
        self.assertNotIn("BOTC_DeathImpBlade", body)

    def test_custom_apply_never_calls_builtin_ability_hooks(self) -> None:
        body = masked_body("BOTC_CustomDeathTokApply")
        self.assertIn("g_deadType[q] = -1;", body)
        for forbidden in ("BOTC_ZombuulFake", "BOTC_DemonGoneCheck", "BOTC_CheckWin"):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)


class MayorAndProtectionTests(unittest.TestCase):
    """⑨ 镇长替死：与内置死亡 token 同一条通道；标记与死亡记录的关系保持一致。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1])
        self.h.scope["g_isNight"] = True

    def test_mayor_hold_keeps_mark_until_answer(self) -> None:
        self.h.mayor_seat = SEAT
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(int(self.h.scope["g_mayorAskCTok"]), CUSTOM)   # 记住是哪一枚自定义 token
        self.assertTrue(self.h.marked(SEAT, CUSTOM))                   # 标记留着等回答
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))  # 还没落账
        self.assertEqual(int(self.h.scope["g_deadType"].get(SEAT)), -1)
        # 说书人答「否」：镇长自己死 → 重放自定义落账
        self.h.mayor_seat = 0
        self.h.call("BOTC_CustomDeathTokApply", SEAT, CUSTOM)
        self.assertTrue(bool(self.h.scope["g_deadByCTok"].get(SEAT)))
        self.assertTrue(self.h.seat_dead(SEAT))

    def test_day_death_does_not_ask_mayor(self) -> None:
        self.h.scope["g_isNight"] = False
        self.h.mayor_seat = SEAT
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(self.h.mayor_calls, [])         # 镇长只挡夜间死亡
        self.assertTrue(self.h.seat_dead(SEAT))

    def test_mayor_wiring_replays_custom_path(self) -> None:
        victim = masked_body("BOTC_MayorVictimAt")
        self.assertIn("BOTC_TokSet(g_teller, q, g_mayorAskCTok, false);", victim)
        self.assertIn("BOTC_TokSet(g_teller, v, g_mayorAskCTok, true);", victim)
        self.assertIn("BOTC_CustomDeathTokApply(v, g_mayorAskCTok);", victim)
        resolve = masked_body("BOTC_MayorResolveSelf")
        self.assertIn("g_mayorAskCTok >= c_tokCustomMin", resolve)
        self.assertIn("BOTC_CustomDeathTokApply(q, g_mayorAskCTok);", resolve)
        self.assertIn("g_mayorAskCTok = 0;", masked_body("BOTC_MayorClear"))
        self.assertIn("g_mayorAskCTok = 0;", masked_body("BOTC_CustomTokRelease"))


class DemonRevokeCleanupTests(unittest.TestCase):
    """⑩ 撤标 / 换局：恶魔绑定那一份也要把死亡记录与挂起状态清干净。"""

    def setUp(self) -> None:
        self.h = DeathHarness()
        self.h.assign([1], bind_role=DEMON_ROLE)
        self.h.scope["g_roleTeam"].set(DEMON_ROLE, 3)
        self.h.scope["g_isNight"] = True

    def test_revoke_demon_death(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.seat_dead(SEAT))
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertFalse(bool(self.h.scope["g_deadByCTok"].get(SEAT)))
        self.assertEqual(int(self.h.scope["g_deadByDemon"].get(SEAT)), 0)

    def test_release_clears_demon_death(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.h.call("BOTC_CustomTokRelease")
        self.assertEqual(int(self.h.scope["g_cTokN"]), 0)
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertIn(SEAT, self.h.clear_calls)
        self.assertEqual(int(self.h.scope["g_mayorAskCTok"]), 0)


if __name__ == "__main__":
    unittest.main()
