"""自定义 token 方案 V6：醉酒 / 中毒能力自动化（2026-12-26）。

V6 只接「醉酒 / 中毒」这一档（kind 3，方案 D3 已拍板合并为一档：同一枚 token
同时算醉酒与中毒），口径与内置 230「中毒（通用）」/ 231「醉酒（通用）」以及
手动 7「中毒」同权：
  1. 放置即生效：`BOTC_TokIsImpairTok` / `BOTC_SeatHasImpairMark` /
     `BOTC_SeatIsDrunkRaw` / `BOTC_SeatIsPoisonedOther` 四个既有收口都认它，
     所以 `BOTC_SeatImpaired` / `BOTC_AbilityWorks` 自动失效，不新写结算。
  2. 撤标即恢复：毒醉状态只存在 `g_cTokOn` 里，没有第二份记账，撤掉标记当拍就恢复。
  3. 无神论者同口径：在场存活的无神论者被拦在写入之前，提示与内置毒醉同一句；
     「撤掉」照常放行（拦截只针对「打上」）。
  4. 哲学家同步不误清：`BOTC_PhiloDrunkSync` 只维护 token 90，不读写自定义块；
     哲学家本人被自定义毒醉弄失效时，他选的角自然不再被算作醉酒（口径与内置一致）。
  5. 与 230 / 231 并存：判定互不覆盖、显示互不顶替（230 只中毒、231 只醉酒，
     自定义那枚两者都算）。
  6. 与 V4 / V5 共存：kind 1 / 2 仍只走死亡 / 复活链路，不被当成毒醉；
     kind 3 也不会被死亡 / 复活扫描认成自己那一档。
  7. 清理与接线：换局 / 换板（`BOTC_CustomTokRelease`）清掉标记即等于没有毒醉；
     0..255 内置槽的 `g_tokKind` 恒为 0，内置毒醉名单（230 / 231 等）一行未改。

行为用例在 galaxy_lite 里执行脚本的真实函数体；接线用结构断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, param_names, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BLOCK_SIZE = 196 * 256
TELLER = 1
SEAT = 3
OTHER = 5
ATHEIST = 4
CUSTOM = 256
CUSTOM_DEATH = 257
CUSTOM_REVIVE = 258
CUSTOM_IMPAIR = 259

DEMON_ROLE = 21                     # 小恶魔：恶魔阵营
ATHEIST_ROLE = 83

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

# 脚本里执行的「真实函数体」：判定链 + 放置入口 + 死亡 / 复活档的扫描（共存用）
REAL = (
    "BOTC_TokStored",
    "BOTC_TokGet",
    "BOTC_TokSet",
    "BOTC_TokKindOf",
    "BOTC_TokCustomImpairOn",
    "BOTC_TokCustomLive",
    "BOTC_TokIsImpairTok",
    "BOTC_SeatHasCustomImpairTok",
    "BOTC_SeatHasImpairMark",
    "BOTC_SeatHasCustomDeathTok",
    "BOTC_SeatHasCustomReviveTok",
    "BOTC_AtheistBlockTokAdd",
    "BOTC_AtheistImpairImmune",
    "BOTC_DemonAliveOn",
    "BOTC_SeatIsDrunkRaw",
    "BOTC_SeatIsDrunk",
    "BOTC_SeatIsPoisonedOther",
    "BOTC_SeatIsPoisoned",
    "BOTC_SeatImpaired",
    "BOTC_SeatImpairedCore",
    "BOTC_SeatImpairedRaw",
    "BOTC_ProtectTokOn",
    "BOTC_MonkSafe",
    "BOTC_PhiloDrunkTargetFor",
    "BOTC_PhiloDrunkTargetOf",
    "BOTC_TokCustomToggle",
    "BOTC_CustomTokRelease",
)

_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(SCRIPT.read_text(encoding="utf-8-sig"))
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def flat(name: str) -> str:
    return " ".join(function_body(name).split())


def strip_comments(text: str) -> str:
    """只去掉注释、保留字符串字面量的函数体，供 galaxy_lite 执行。"""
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


_LOCATE_CACHE: dict[str, tuple[int, int]] = {}


def _locate(name: str) -> tuple[int, int]:
    if name not in _LOCATE_CACHE:
        clean = clean_source()
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(clean, opening)
            if closing < 0:
                continue
            _LOCATE_CACHE[name] = (opening, closing)
            break
        else:
            raise AssertionError(f"脚本里找不到函数 {name}()")
    return _LOCATE_CACHE[name]


def code_body(name: str) -> str:
    opening, closing = _locate(name)
    return strip_comments(SCRIPT.read_text(encoding="utf-8-sig")[opening + 1 : closing])


def str_array(size: int, label: str) -> Array:
    arr = Array(size, label)
    arr.data = [""] * size
    return arr


def int_array(size: int, label: str, default: int = 0) -> Array:
    arr = Array(size, label)
    arr.data = [default] * size
    return arr


class ImpairHarness:
    """执行脚本真实的「自定义毒醉 token」链路。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_teller"] = TELLER
        self.scope["g_tokOn"] = Array(BLOCK_SIZE, "g_tokOn")
        self.scope["g_cTokOn"] = Array(BLOCK_SIZE, "g_cTokOn")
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
        self.scope["g_nightNum"] = 1
        self.scope["g_seatOn"] = Array(14, "g_seatOn")
        for seat in range(2, 14):
            self.scope["g_seatOn"].set(seat, True)
        for name in ("g_deadShown", "g_liveCorpse", "g_deadByCTok", "g_philoRoleBy", "g_philoDrunkChosen"):
            self.scope[name] = Array(14, name)
        self.scope["g_mayorAskCTok"] = 0          # 【V4 派生】释放时清掉挂起中的自定义死亡
        self.scope["g_athImmuneEval"] = 0
        self.scope["g_athImpairNight"] = -1
        self.scope["g_athImpairSeat"] = 0
        self.scope["g_philoDrunkEval"] = 0
        self.scope["g_impairedDepth"] = 0
        self.scope["g_lmOn"] = False
        self.scope["g_lmSeat"] = 0
        self.scope["g_dxeSeat"] = 0
        self.roles = {}
        self.dead = set()
        self.philo_targets = set()
        self.calls = {"notice": [], "atheist_notice": [], "apply": [], "revive": [], "grim": 0}
        self.funcs = {
            "BOTC_SeatRealRole": lambda q: self.roles.get(q, 0),
            "BOTC_SeatTrueRole": lambda q: self.roles.get(q, 0),
            "BOTC_RoleTeam": lambda r: 3 if r == DEMON_ROLE else 0,
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 1000,
            "BOTC_SettledDead": lambda q: q in self.dead,
            "BOTC_SeatDead": lambda q: q in self.dead,
            "BOTC_SeatAlign": lambda q: 0,
            "BOTC_SeatOfRoleNot": lambda r, skip: 0,
            "BOTC_DxeDrunkOn": lambda q: bool(self.scope["g_tokOn"].get(self.slot(q, 136))),
            "BOTC_PukkaPoisonOn": lambda: True,
            "BOTC_HarmTokFromDemon": lambda q, t: False,
            "BOTC_LleechPoisonOn": lambda: False,
            "BOTC_AngelSkillBlocked": lambda q: False,
            "BOTC_HermitCogImpaired": lambda q: False,
            "BOTC_MissionaryActive": lambda: False,
            "BOTC_NameStr": lambda q: f"{q}号",
            "BOTC_Notice": self.notice,
            "BOTC_NoticeKeep": self.notice,
            "BOTC_PmStore": lambda p, s: None,
            "BOTC_GrimRender": lambda ob: self.calls.__setitem__("grim", self.calls["grim"] + 1),
            "BOTC_AtheistImpairNotice": self.atheist_notice,
            "BOTC_CustomTokApply": self.custom_apply,
            "BOTC_CustomReviveApply": self.custom_revive,
            "BOTC_ClearDeath": lambda q: None,
        }
        self._load_real()
        self.scope["g_tokWho"].set(TELLER, SEAT)

    def _load_real(self) -> None:
        clean = clean_source()
        for name in REAL:
            body = code_body(name)
            params = param_names(clean, name)
            self.funcs[name] = lambda *args, _b=body, _p=params: run_function_body(
                _b, self.scope, self.funcs, _p, args
            )

    # ── 可观测替身 ─────────────────────────────────────────────
    def notice(self, player: int, message: str) -> None:
        self.calls["notice"].append((player, message))

    def atheist_notice(self, seat: int, kind: int, t: int) -> None:
        self.calls["atheist_notice"].append((seat, kind, t))

    def custom_apply(self, q: int, t: int, on: bool) -> None:
        self.calls["apply"].append((q, t, on))

    def custom_revive(self, q: int, t: int) -> None:
        self.calls["revive"].append((q, t))

    # ── 索引与查询 ─────────────────────────────────────────────
    @staticmethod
    def slot(seat: int, token: int) -> int:
        return ((TELLER * 14) + seat) * 256 + token

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    def assign(self, kinds) -> None:
        """按顺序分配自定义 token（下标 0 起 = 256 起），kinds = 每枚的能力档。"""
        for index, kind in enumerate(kinds):
            token = CUSTOM + index
            self.scope["g_tokName"].set(token, f"自定义{index}")
            self.scope["g_tokShort"].set(token, f"自{index}")
            self.scope["g_tokIcon"].set(token, "botc_role301.dds")
            self.scope["g_tokRole"].set(token, 301)
            self.scope["g_tokBindRole"].set(token, 301)
            self.scope["g_tokKind"].set(token, kind)
            self.scope["g_cTokAlloc"].set(index, 301)
        self.scope["g_cTokN"] = len(kinds)

    def set_kind(self, token: int, kind: int) -> None:
        self.scope["g_tokKind"].set(token, kind)

    def toggle(self, token: int, seat: int = SEAT, teller: int = TELLER) -> None:
        self.scope["g_tokWho"].set(teller, seat)
        self.call("BOTC_TokCustomToggle", teller, token)

    def marked(self, token: int, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_TokGet", TELLER, seat, token))

    def set_builtin(self, seat: int, token: int, on: bool) -> None:
        self.scope["g_tokOn"].set(self.slot(seat, token), on)

    def drunk(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatIsDrunk", seat))

    def drunk_raw(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatIsDrunkRaw", seat))

    def poisoned(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatIsPoisoned", seat))

    def poisoned_other(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatIsPoisonedOther", seat))

    def impaired(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatImpairedCore", seat))

    def impair_mark(self, seat: int = SEAT) -> bool:
        return bool(self.call("BOTC_SeatHasImpairMark", seat))

    def is_impair_tok(self, token: int) -> bool:
        return bool(self.call("BOTC_TokIsImpairTok", token))


class KindScanTests(unittest.TestCase):
    """① 判定清单：kind 3 才算毒醉，其它档位与 0..255 内置槽不受影响。"""

    def setUp(self) -> None:
        self.h = ImpairHarness()
        self.h.assign([0, 1, 2, 3])

    def test_impair_kind_is_listed(self) -> None:
        self.assertTrue(self.h.is_impair_tok(CUSTOM + 3))

    def test_other_kinds_are_not_listed(self) -> None:
        for token in (CUSTOM, CUSTOM_DEATH, CUSTOM_REVIVE):
            with self.subTest(token=token):
                self.assertFalse(self.h.is_impair_tok(token))

    def test_builtin_slots_are_untouched_by_the_kind_table(self) -> None:
        """0..255 的 g_tokKind 恒为 0：230 / 231 仍只靠原来的名单。"""
        for token in (7, 24, 230, 231):
            with self.subTest(token=token):
                self.assertTrue(self.h.is_impair_tok(token))
        for token in (50, 125, 177, 224):
            with self.subTest(token=token):
                self.assertFalse(self.h.is_impair_tok(token))

    def test_custom_kind_helper_rejects_builtin_slots(self) -> None:
        self.h.set_kind(230, 3)                    # 就算有人误写内置槽，也不许按自定义判定
        self.assertFalse(bool(self.h.call("BOTC_TokCustomImpairOn", 230)))
        self.assertTrue(bool(self.h.call("BOTC_TokCustomImpairOn", CUSTOM + 3)))

    def test_live_slot_requires_name_and_allocation(self) -> None:
        self.assertTrue(bool(self.h.call("BOTC_TokCustomLive", CUSTOM + 3)))
        self.assertFalse(bool(self.h.call("BOTC_TokCustomLive", CUSTOM + 4)))   # 超出 g_cTokN


class PlacementTests(unittest.TestCase):
    """② 放置即失效、撤标即恢复。"""

    def setUp(self) -> None:
        self.h = ImpairHarness()
        self.h.assign([0, 3])

    def test_before_placement_seat_is_healthy(self) -> None:
        self.assertFalse(self.h.drunk())
        self.assertFalse(self.h.poisoned())
        self.assertFalse(self.h.impaired())
        self.assertFalse(self.h.impair_mark())

    def test_placement_fails_ability_immediately(self) -> None:
        self.h.toggle(CUSTOM + 1)
        self.assertTrue(self.h.marked(CUSTOM + 1))
        # 合并档：醉酒与中毒都算（方案 D3）
        self.assertTrue(self.h.drunk_raw())
        self.assertTrue(self.h.drunk())
        self.assertTrue(self.h.poisoned_other())
        self.assertTrue(self.h.poisoned())
        self.assertTrue(self.h.impaired())            # BOTC_SeatImpairedCore → 能力失效
        self.assertTrue(self.h.impair_mark())
        self.assertEqual(self.h.calls["apply"], [(SEAT, CUSTOM + 1, True)])

    def test_revoke_restores_ability_at_once(self) -> None:
        self.h.toggle(CUSTOM + 1)
        self.h.toggle(CUSTOM + 1)
        self.assertFalse(self.h.marked(CUSTOM + 1))
        self.assertFalse(self.h.drunk())
        self.assertFalse(self.h.poisoned())
        self.assertFalse(self.h.impaired())
        self.assertFalse(self.h.impair_mark())

    def test_kind0_token_does_not_impair(self) -> None:
        self.h.toggle(CUSTOM)
        self.assertTrue(self.h.marked(CUSTOM))
        self.assertFalse(self.h.drunk())
        self.assertFalse(self.h.poisoned())
        self.assertFalse(self.h.impaired())
        self.assertFalse(self.h.impair_mark())

    def test_only_the_marked_seat_is_affected(self) -> None:
        self.h.toggle(CUSTOM + 1, seat=OTHER)
        self.assertTrue(self.h.impaired(OTHER))
        self.assertFalse(self.h.impaired(SEAT))

    def test_player_side_placement_is_refused(self) -> None:
        self.h.toggle(CUSTOM + 1, teller=OTHER)
        self.assertFalse(self.h.marked(CUSTOM + 1, seat=SEAT))
        self.assertFalse(self.h.impaired())
        self.assertTrue(any("仅说书人" in text for _, text in self.h.calls["notice"]))


class AtheistTests(unittest.TestCase):
    """③ 无神论者：在场存活时被拦，撤掉照常；标记仍在也一律不算毒醉。"""

    def setUp(self) -> None:
        self.h = ImpairHarness()
        self.h.assign([0, 3])
        self.h.roles[ATHEIST] = ATHEIST_ROLE

    def test_placement_on_atheist_is_blocked(self) -> None:
        # 回归：拦截函数若仍用 g_tokOn 的 256 步长直算，256+ 会读到「隔壁座位那一行」的槽位；
        #   把那一格点亮，旧写法就会误判成「已经亮着 = 这次点的是撤掉」从而放行。
        self.h.set_builtin(ATHEIST + 1, 1, True)
        self.h.toggle(CUSTOM + 1, seat=ATHEIST)
        self.assertFalse(self.h.marked(CUSTOM + 1, seat=ATHEIST))
        self.assertEqual(self.h.calls["atheist_notice"], [(ATHEIST, 2, CUSTOM + 1)])
        self.assertFalse(self.h.impaired(ATHEIST))

    def test_removing_an_existing_mark_is_allowed(self) -> None:
        """回归：BOTC_AtheistBlockTokAdd 必须走 BOTC_TokGet，否则撤不掉 256+ 的标记。"""
        self.h.roles[6] = DEMON_ROLE                     # 场上有存活恶魔 → 无神论者不免疫
        self.h.toggle(CUSTOM + 1, seat=ATHEIST)
        self.assertTrue(self.h.marked(CUSTOM + 1, seat=ATHEIST))
        self.h.roles[6] = 0                              # 恶魔离场 → 恢复免疫
        self.h.toggle(CUSTOM + 1, seat=ATHEIST)          # 这次点的是撤掉，必须放行
        self.assertFalse(self.h.marked(CUSTOM + 1, seat=ATHEIST))
        self.assertEqual(self.h.calls["atheist_notice"], [])

    def test_non_impair_custom_token_is_not_blocked(self) -> None:
        self.h.toggle(CUSTOM, seat=ATHEIST)              # kind 0
        self.assertTrue(self.h.marked(CUSTOM, seat=ATHEIST))
        self.assertEqual(self.h.calls["atheist_notice"], [])

    def test_mark_on_atheist_never_counts_as_impair(self) -> None:
        self.h.scope["g_cTokOn"].set((((TELLER * 14) + ATHEIST) * 256) + 1, True)
        self.assertTrue(self.h.marked(CUSTOM + 1, seat=ATHEIST))
        self.assertFalse(self.h.drunk(ATHEIST))
        self.assertFalse(self.h.poisoned(ATHEIST))
        self.assertFalse(self.h.impaired(ATHEIST))

    def test_dead_atheist_is_not_immune(self) -> None:
        self.h.dead.add(ATHEIST)
        self.h.toggle(CUSTOM + 1, seat=ATHEIST)
        self.assertTrue(self.h.marked(CUSTOM + 1, seat=ATHEIST))
        self.assertTrue(self.h.impaired(ATHEIST))


class PhilosopherTests(unittest.TestCase):
    """④ 哲学家链路：不误清自定义标记，且哲学家被毒醉时他的目标自然不再醉酒。"""

    def setUp(self) -> None:
        self.h = ImpairHarness()
        self.h.assign([3])
        self.h.roles[SEAT] = 56                            # 哲学家
        self.h.roles[OTHER] = 0
        self.h.scope["g_philoRoleBy"].set(SEAT, 1)         # 选的角 = 角色 0
        self.h.scope["g_philoDrunkChosen"].set(SEAT, OTHER)
        self.h.set_builtin(SEAT, 70, True)                 # 「是哲学家」70

    def test_target_is_drunk_while_philosopher_is_healthy(self) -> None:
        self.assertEqual(int(self.h.call("BOTC_PhiloDrunkTargetFor", SEAT)), OTHER)
        self.assertTrue(self.h.drunk(OTHER))

    def test_impairing_the_philosopher_cancels_his_target(self) -> None:
        self.h.toggle(CUSTOM, seat=SEAT)
        self.assertTrue(self.h.impaired(SEAT))
        self.assertEqual(int(self.h.call("BOTC_PhiloDrunkTargetFor", SEAT)), 0)
        self.assertFalse(self.h.drunk(OTHER))

    def test_custom_mark_is_not_cleared_by_philo_sync(self) -> None:
        self.h.toggle(CUSTOM, seat=SEAT)
        body = function_body("BOTC_PhiloDrunkSync")
        self.assertNotIn("g_cTokOn", body)
        self.assertNotIn("c_tokKindImpair", body)
        self.assertNotIn("BOTC_TokSet", body)
        self.assertTrue(self.h.marked(CUSTOM, seat=SEAT))  # 同步只维护 90，不碰自定义块

    def test_impair_scan_never_writes_tokens(self) -> None:
        for name in ("BOTC_SeatHasCustomImpairTok", "BOTC_TokCustomImpairOn", "BOTC_SeatHasImpairMark"):
            with self.subTest(function=name):
                self.assertNotIn("BOTC_TokSet", flat(name))
                self.assertNotIn("= false", flat(name))


class CoexistTests(unittest.TestCase):
    """⑤ 与内置 230 / 231 并存、与 V4 / V5 的 kind 1 / 2 互不干扰。"""

    def setUp(self) -> None:
        self.h = ImpairHarness()
        self.h.assign([1, 2, 3])

    def test_builtin_and_custom_marks_do_not_override(self) -> None:
        self.h.set_builtin(SEAT, 230, True)               # 通用中毒（只中毒）
        self.assertFalse(self.h.drunk())
        self.assertTrue(self.h.poisoned())
        self.h.toggle(CUSTOM + 2)
        self.assertTrue(self.h.drunk())
        self.assertTrue(self.h.poisoned())
        self.h.toggle(CUSTOM + 2)                         # 撤掉自定义那枚
        self.assertFalse(self.h.marked(CUSTOM + 2, seat=SEAT))
        self.assertFalse(self.h.drunk())
        self.assertTrue(self.h.poisoned())                # 230 照旧

    def test_builtin_drunk_still_works(self) -> None:
        self.h.set_builtin(SEAT, 231, True)
        self.assertTrue(self.h.drunk())
        self.assertFalse(self.h.poisoned())

    def test_death_and_revive_kinds_are_not_impair(self) -> None:
        self.h.toggle(CUSTOM)
        self.h.toggle(CUSTOM + 1)
        self.assertFalse(self.h.drunk())
        self.assertFalse(self.h.poisoned())
        self.assertFalse(self.h.impaired())
        self.assertFalse(self.h.impair_mark())
        self.assertTrue(bool(self.h.call("BOTC_SeatHasCustomDeathTok", SEAT)))
        self.assertTrue(bool(self.h.call("BOTC_SeatHasCustomReviveTok", SEAT)))

    def test_impair_kind_is_not_seen_by_death_or_revive_scan(self) -> None:
        self.h.toggle(CUSTOM + 2)
        self.assertFalse(bool(self.h.call("BOTC_SeatHasCustomDeathTok", SEAT)))
        self.assertFalse(bool(self.h.call("BOTC_SeatHasCustomReviveTok", SEAT)))


class ResetTests(unittest.TestCase):
    """⑥ 换局 / 换板 / 角色变化：分配释放后不留毒醉状态。"""

    def test_release_clears_marks_and_state(self) -> None:
        h = ImpairHarness()
        h.assign([3])
        h.toggle(CUSTOM)
        self.assertTrue(h.impaired())
        h.call("BOTC_CustomTokRelease")
        self.assertEqual(int(h.scope["g_cTokN"]), 0)
        self.assertFalse(h.marked(CUSTOM))
        self.assertFalse(h.impaired())
        self.assertFalse(h.impair_mark())
        self.assertEqual(h.scope["g_tokKind"].get(CUSTOM), 0)

    def test_release_before_start_is_quiet(self) -> None:
        h = ImpairHarness()
        h.assign([3])
        h.scope["g_started"] = False
        h.scope["g_deadByCTok"].set(SEAT, True)
        h.call("BOTC_CustomTokRelease")
        self.assertEqual(h.calls["grim"], 0)
        self.assertEqual(int(h.scope["g_cTokN"]), 0)

    def test_grim_clear_all_rows_clears_custom_block(self) -> None:
        body = flat("BOTC_GrimClearAllRows")
        self.assertIn("g_cTokOn[(((ob * 14) + t) * 256) + k] = false;", body)
        self.assertIn("BOTC_CustomTokRelease();", body)


class WiringTests(unittest.TestCase):
    """⑦ 接线：四个收口、放置入口的拦截顺序、能力失效链、没有新增记账。"""

    def test_tok_is_impair_reads_custom_kind(self) -> None:
        body = flat("BOTC_TokIsImpairTok")
        self.assertIn("BOTC_TokCustomImpairOn(t)", body)
        self.assertIn("t == 230", body)                    # 内置名单原样保留
        self.assertIn("t == 231", body)

    def test_seat_has_impair_mark_scans_custom_block(self) -> None:
        body = flat("BOTC_SeatHasImpairMark")
        self.assertIn("BOTC_SeatHasCustomImpairTok(q)", body)
        self.assertLess(body.index("BOTC_SeatHasCustomImpairTok(q)"), body.index("return BOTC_PhiloDrunkTargetOf(q)"))

    def test_drunk_and_poisoned_sources_include_custom(self) -> None:
        self.assertIn("BOTC_SeatHasCustomImpairTok(q)", flat("BOTC_SeatIsDrunkRaw"))
        poison = flat("BOTC_SeatIsPoisonedOther")
        self.assertEqual(poison.count("BOTC_SeatHasCustomImpairTok(q)"), 2)   # 僧侣分支 + 普通分支
        self.assertLess(poison.index("BOTC_SeatHasCustomImpairTok(q)"), poison.rindex("return ("))

    def test_ability_chain_is_reused_not_rewritten(self) -> None:
        core = flat("BOTC_SeatImpairedCore")
        self.assertIn("BOTC_SeatIsDrunk(q)", core)
        self.assertIn("BOTC_SeatIsPoisoned(q)", core)
        self.assertIn("BOTC_SeatIsPoisonedOther(q)", flat("BOTC_SeatIsPoisoned"))
        works = flat("BOTC_AbilityWorksCore")
        self.assertIn("BOTC_SeatImpaired(q)", works)

    def test_placement_blocks_before_writing(self) -> None:
        body = flat("BOTC_TokCustomToggle")
        guard = body.index("BOTC_AtheistBlockTokAdd(ob, seat, t)")
        write = body.index("BOTC_TokSet(ob, seat, t, on);")
        self.assertLess(guard, write, "拦截必须在写入之前")
        self.assertIn("BOTC_AtheistImpairNotice(seat, 2, t)", body)
        # 只有「打上」才拦：guard 在 on 判断里
        self.assertIn("if (on && BOTC_AtheistBlockTokAdd(ob, seat, t))", body)

    def test_atheist_guard_reads_tokens_through_accessor(self) -> None:
        body = flat("BOTC_AtheistBlockTokAdd")
        self.assertIn("BOTC_TokGet(ob, seat, t)", body)
        self.assertNotIn("g_tokOn[", body)                  # 256+ 用 256 步长直算会读到隔壁座位

    def test_no_new_state_added(self) -> None:
        clean = clean_source()
        self.assertNotIn("g_cTokImpair", clean)
        self.assertNotIn("g_tokImpair", clean)
        self.assertIn("int[512]     g_tokKind;", clean)


if __name__ == "__main__":
    unittest.main()
