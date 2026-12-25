"""炼金术士（95）· 设置阶段型爪牙能力回归（用户 2026-12-25）。

落地口径：
    · 剧本含炼金术士且同时含男爵 20 / 教父 39 / 赶尸人 126 / 限 147 之一时，
      随机配板阶段就随机固定他本局获得哪一个，不再等首夜让说书人挑；
    · 数量效果真正计入配板：男爵 +2 外来者 / -2 镇民、教父 ±1（方向配板时掷定）、
      赶尸人 -1 外来者 / +1 镇民、限按 0/1/2/3 概率表且抑制其它 ± 修正；
    · 进入游戏后自动发放能力（魔典行改成该爪牙、打 token 123、私聊告知），不再弹选择面板；
    · 开局配比校验读同一份记录，与真身同名角色按两份叠加；
    · 与「炼金术士 × 召唤师」相克互斥，同一局只命中一条。

行为用例在 galaxy_lite 里直接执行脚本真实函数体；接线（校验 / 收尾 / 换局清理）用源码结构断言锁定。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
TOKEN_SLOTS = 14 * 14 * 256
ALCHEMIST = 95
SUMMONER = 150
BARON = 20
GODFATHER = 39
CORPSE = 126
XAAN = 147
TOK_ALCHEMIST = 123


def raw_source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(raw_source())
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    out: list[str] = []
    index = 0
    in_string = False
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < len(text):
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "/":
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(raw_source()[start:end])


def body_of(name: str) -> str:
    start, end = function_span(name)
    return raw_source()[start:end]


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


def _role_names() -> Array:
    names = Array(200, "g_roleName")
    names.set(ALCHEMIST, "炼金术士")
    names.set(BARON, "男爵")
    names.set(GODFATHER, "教父")
    names.set(CORPSE, "赶尸人")
    names.set(XAAN, "限")
    return names


def base_scope() -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_seatOn": seat_on,
        "g_who": Array(14, "g_who"),
        "g_roleName": _role_names(),
        "g_mark": Array(14 * 14, "g_mark"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
        "g_faceShow": Array(14, "g_faceShow"),
        "g_grantRoleBy": Array(14, "g_grantRoleBy"),
        "g_alcStageBy": 0,
        "g_alcStageSeat": 0,
        "g_alcStageGfPlus": False,
        "g_alcStageOut": 0,
        "g_alcStageDone": False,
        "g_alcStageGrant": False,
    }


def run(name: str, scope: dict, funcs: dict | None = None, params=None, args=()):
    if funcs:
        scope.update(funcs)
    return run_function_body(function_body(name), scope, scope, params=params, args=args)


def board_func(roles: set[int]):
    return lambda r: r in roles


class BranchTest(unittest.TestCase):
    """【进入条件】只看剧本：含 95 + 四选一，且不与召唤师相克同场。"""

    def _branch(self, roles: set[int]) -> bool:
        scope = base_scope()
        return bool(run("BOTC_AlchemistStageBranch", scope, {"BOTC_BoardHasRole": board_func(roles)}))

    def test_each_stage_role_enables(self) -> None:
        for role in (BARON, GODFATHER, CORPSE, XAAN):
            with self.subTest(role=role):
                self.assertTrue(self._branch({ALCHEMIST, role}))

    def test_without_alchemist_does_not_enable(self) -> None:
        self.assertFalse(self._branch({BARON, GODFATHER}))

    def test_without_stage_role_does_not_enable(self) -> None:
        self.assertFalse(self._branch({ALCHEMIST, 17}))

    def test_summoner_jinx_takes_priority(self) -> None:
        self.assertFalse(self._branch({ALCHEMIST, SUMMONER, BARON}))


class PickTest(unittest.TestCase):
    """【配板随机】四选一；教父方向同时掷定。"""

    def _pick(self, roles: set[int], rolls: list[int]) -> dict:
        scope = base_scope()
        pool = list(rolls)

        def _rand(lo: int, hi: int) -> int:
            value = pool.pop(0) if pool else hi
            return max(lo, min(hi, value))

        funcs = {"BOTC_BoardHasRole": board_func(roles), "RandomInt": _rand}
        run("BOTC_AlchemistStagePick", scope, funcs)
        return scope

    def test_baron_adds_two(self) -> None:
        scope = self._pick({BARON, ALCHEMIST}, [1])
        self.assertEqual(scope["g_alcStageBy"], BARON + 1)
        self.assertEqual(scope["g_alcStageOut"], 2)

    def test_corpse_walker_minus_one(self) -> None:
        scope = self._pick({CORPSE, ALCHEMIST}, [1])
        self.assertEqual(scope["g_alcStageBy"], CORPSE + 1)
        self.assertEqual(scope["g_alcStageOut"], -1)

    def test_godfather_plus(self) -> None:
        scope = self._pick({GODFATHER, ALCHEMIST}, [1, 1])
        self.assertEqual(scope["g_alcStageBy"], GODFATHER + 1)
        self.assertTrue(scope["g_alcStageGfPlus"])
        self.assertEqual(scope["g_alcStageOut"], 1)

    def test_godfather_minus(self) -> None:
        scope = self._pick({GODFATHER, ALCHEMIST}, [1, 2])
        self.assertEqual(scope["g_alcStageBy"], GODFATHER + 1)
        self.assertFalse(scope["g_alcStageGfPlus"])
        self.assertEqual(scope["g_alcStageOut"], -1)

    def test_xaan_is_arbitrary_marker(self) -> None:
        scope = self._pick({XAAN, ALCHEMIST}, [1])
        self.assertEqual(scope["g_alcStageBy"], XAAN + 1)
        self.assertEqual(scope["g_alcStageOut"], -99)

    def test_four_candidates_roll_last(self) -> None:
        # 四个都在时每个候选各掷一次（n = 1..4）；最后一次掷到 1 表示选中最后一个候选（限）
        scope = self._pick({BARON, GODFATHER, CORPSE, XAAN, ALCHEMIST}, [1, 2, 3, 1])
        self.assertEqual(scope["g_alcStageBy"], XAAN + 1)

    def test_nothing_available_keeps_empty(self) -> None:
        scope = self._pick({ALCHEMIST}, [])
        self.assertEqual(scope["g_alcStageBy"], 0)


class HasTest(unittest.TestCase):
    """【校验共用入口】只认记录的座位 + 该座位还在座。"""

    def _scope(self, by: int, seat: int, seat_on: bool = True, atheist: bool = False) -> dict:
        scope = base_scope()
        scope["g_alcStageBy"] = by
        scope["g_alcStageSeat"] = seat
        scope["g_seatOn"].set(seat, seat_on)
        scope["BOTC_AtheistOn"] = lambda: atheist
        return scope

    def test_matching_role(self) -> None:
        scope = self._scope(BARON + 1, 5)
        self.assertTrue(bool(run("BOTC_AlchemistStageHas", scope, None, ["role"], [BARON])))

    def test_other_role(self) -> None:
        scope = self._scope(BARON + 1, 5)
        self.assertFalse(bool(run("BOTC_AlchemistStageHas", scope, None, ["role"], [GODFATHER])))

    def test_seat_gone(self) -> None:
        scope = self._scope(BARON + 1, 5, seat_on=False)
        self.assertFalse(bool(run("BOTC_AlchemistStageHas", scope, None, ["role"], [BARON])))

    def test_empty_record(self) -> None:
        scope = self._scope(0, 0)
        self.assertFalse(bool(run("BOTC_AlchemistStageHas", scope, None, ["role"], [BARON])))

    def test_atheist_game_ignores_effect(self) -> None:
        # 无神论局配比修正整体不生效，名额校准也会跳过 → 校验必须同样不认
        scope = self._scope(BARON + 1, 5, atheist=True)
        self.assertFalse(bool(run("BOTC_AlchemistStageHas", scope, None, ["role"], [BARON])))


class ComposeTest(unittest.TestCase):
    """【数量效果落座】按目标人数校准；限用概率表的绝对值，特殊口径不叠加。"""

    def _compose(self, by: int, out: int, cur: int, *,
                 atheist: bool = False, legion: bool = False, kazali: bool = False,
                 typhon: bool = False, real_xaan: bool = False, manual: bool = False,
                 roll: int = 1, after: int | None = None) -> dict:
        scope = base_scope()
        scope["g_alcStageBy"] = by
        scope["g_alcStageOut"] = out
        scope["g_seatN"] = 9
        self.sync = _Recorder()
        self.pm = _Recorder()
        roles = {94} if legion else set()
        if kazali:
            roles.add(135)
        if typhon:
            roles.add(111)
        if real_xaan:
            roles.add(XAAN)
        funcs = {
            "BOTC_BoardManualOnly": lambda: manual,
            "BOTC_AtheistOn": lambda: atheist,
            "BOTC_RoleInPlay": board_func(roles),
            "BOTC_AlchemistStageTeamN": lambda team: cur if team == 1 else (2 if team == 2 else 1),
            "BOTC_KazOutsiderRoll": lambda maxn, dem: roll,
            "BOTC_AlchemistStageSeatSync": self.sync,
            "BOTC_PmStore": self.pm,
            "IntToString": lambda v: str(v),
        }
        run("BOTC_AlchemistStageCompose", scope, funcs, ["s"], [5])
        return scope

    def test_baron_targets_two_more(self) -> None:
        self._compose(BARON + 1, 2, 2)
        self.assertEqual(self.sync.calls, [(4, 5)])

    def test_corpse_walker_targets_one_less(self) -> None:
        self._compose(CORPSE + 1, -1, 2)
        self.assertEqual(self.sync.calls, [(1, 5)])

    def test_godfather_plus_one(self) -> None:
        self._compose(GODFATHER + 1, 1, 1)
        self.assertEqual(self.sync.calls, [(2, 5)])

    def test_godfather_minus_one(self) -> None:
        self._compose(GODFATHER + 1, -1, 2)
        self.assertEqual(self.sync.calls, [(1, 5)])

    def test_xaan_uses_probability_table_absolutely(self) -> None:
        scope = self._compose(XAAN + 1, -99, 4, roll=1)
        self.assertEqual(self.sync.calls, [(1, 5)])
        self.assertEqual(scope["g_alcStageOut"], 1 - 4)

    def test_baron_never_exceeds_good_seats(self) -> None:
        # maxOut = 9 - 2 爪牙 - 1 恶魔 = 6；cur=5 + 2 → 夹到 6
        self._compose(BARON + 1, 2, 5)
        self.assertEqual(self.sync.calls, [(6, 5)])

    def test_atheist_skips_adjustment(self) -> None:
        self._compose(BARON + 1, 2, 2, atheist=True)
        self.assertEqual(self.sync.calls, [])

    def test_legion_skips_adjustment(self) -> None:
        self._compose(BARON + 1, 2, 2, legion=True)
        self.assertEqual(self.sync.calls, [])

    def test_kazali_skips_adjustment(self) -> None:
        self._compose(BARON + 1, 2, 2, kazali=True)
        self.assertEqual(self.sync.calls, [])

    def test_typhon_skips_adjustment(self) -> None:
        self._compose(BARON + 1, 2, 2, typhon=True)
        self.assertEqual(self.sync.calls, [])

    def test_real_xaan_skips_adjustment(self) -> None:
        self._compose(XAAN + 1, -99, 2, real_xaan=True)
        self.assertEqual(self.sync.calls, [])

    def test_manual_board_skips_adjustment(self) -> None:
        self._compose(BARON + 1, 2, 2, manual=True)
        self.assertEqual(self.sync.calls, [])


class GrantTest(unittest.TestCase):
    """【发放能力】魔典行改成该爪牙、打 token 123；首夜第 7 位才告知本人，配板阶段不私聊；重复调用无副作用。"""

    def _grant(self, by: int, seat: int) -> dict:
        scope = base_scope()
        scope["g_alcStageBy"] = by
        scope["g_alcStageSeat"] = seat
        self.info = _Recorder()
        self.pm = _Recorder()
        funcs = {
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
            "BOTC_InfoSeat": self.info,
            "BOTC_PmStore": self.pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        run("BOTC_AlchemistStageGrant", scope, funcs, ["s"], [seat])
        return scope

    def test_grants_baron(self) -> None:
        scope = self._grant(BARON + 1, 5)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), BARON + 1)
        self.assertTrue(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_ALCHEMIST))
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), BARON + 1)
        self.assertEqual(self.info.calls, [])
        pm_text = "".join(str(call[1]) for call in self.pm.calls if len(call) > 1)
        self.assertIn("首夜第 7 位", pm_text)
        self.assertIn("男爵", pm_text)

    def test_second_call_does_not_repeat_message(self) -> None:
        scope = self._grant(BARON + 1, 5)
        first_pm = len(self.pm.calls)
        run("BOTC_AlchemistStageGrant", scope, {
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
            "BOTC_InfoSeat": self.info,
            "BOTC_PmStore": self.pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
        }, ["s"], [5])
        self.assertEqual(len(self.info.calls), 0)
        self.assertEqual(len(self.pm.calls), first_pm)

    def test_face_show_keeps_mark(self) -> None:
        scope = base_scope()
        scope["g_alcStageBy"] = BARON + 1
        scope["g_alcStageSeat"] = 5
        scope["g_faceShow"].set(5, ALCHEMIST + 1)
        run("BOTC_AlchemistStageGrant", scope, {
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
            "BOTC_InfoSeat": _Recorder(),
            "BOTC_PmStore": _Recorder(),
            "BOTC_NameStr": lambda q: f"座位{q}",
        }, ["s"], [5])
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), 0)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), BARON + 1)


class EnsureTest(unittest.TestCase):
    """【收尾入口】没有真身炼金术士就不发放；召唤师相克优先。"""

    def _ensure(self, roles: set[int], truth: dict[int, int]) -> dict:
        scope = base_scope()
        self.pick = _Recorder()
        self.compose = _Recorder()
        self.grant = _Recorder()
        scope["_truth"] = truth

        def _seat_of_role(r: int) -> int:
            for seat, value in truth.items():
                if value == r:
                    return seat
            return 0

        def _pick() -> None:
            self.pick()
            scope["g_alcStageBy"] = BARON + 1
            scope["g_alcStageOut"] = 2

        funcs = {
            "BOTC_BoardHasRole": board_func(roles),
            "BOTC_SeatOfRole": _seat_of_role,
            "BOTC_AlchemistStageBranch": lambda: run_function_body(
                function_body("BOTC_AlchemistStageBranch"), scope, scope),
            "BOTC_AlchemistStagePick": _pick,
            "BOTC_AlchemistStageCompose": self.compose,
            "BOTC_AlchemistStageGrant": self.grant,
        }
        run("BOTC_AlchemistStageEnsure", scope, funcs)
        return scope

    def test_runs_once_for_true_alchemist(self) -> None:
        roles = {ALCHEMIST, BARON}
        scope = self._ensure(roles, {5: ALCHEMIST})
        self.assertEqual(scope["g_alcStageSeat"], 5)
        self.assertEqual(len(self.compose.calls), 1)
        self.assertEqual(len(self.grant.calls), 1)

    def test_no_true_alchemist_does_nothing(self) -> None:
        self._ensure({ALCHEMIST, BARON}, {5: 14})
        self.assertEqual(self.grant.calls, [])

    def test_summoner_board_does_nothing(self) -> None:
        self._ensure({ALCHEMIST, BARON, SUMMONER}, {5: ALCHEMIST})
        self.assertEqual(self.grant.calls, [])


class WiringTest(unittest.TestCase):
    """接线：配板收尾 / 确认发放 / 开局校验 / 换局清理。"""

    def test_setup_adjust_runs_stage_ensure(self) -> None:
        self.assertIn("BOTC_AlchemistStageEnsure();", body_of("BOTC_SetupAdjustRun"))

    def test_confirm_deal_runs_stage_ensure(self) -> None:
        self.assertIn("BOTC_AlchemistStageEnsure();", body_of("BOTC_ConfirmDeal"))

    def test_reset_clears_stage_state(self) -> None:
        body = body_of("BOTC_ResetGameVars")
        for symbol in ("g_alcStageBy = 0;", "g_alcStageSeat = 0;", "g_alcStageGfPlus = false;",
                       "g_alcStageOut = 0;", "g_alcStageDone = false;", "g_alcStageGrant = false;"):
            self.assertIn(symbol, body)

    def test_start_comp_check_reads_same_record(self) -> None:
        body = body_of("BOTC_StartCompCheck")
        self.assertIn("if (BOTC_AlchemistStageHas(147)) { skipOut = true; }", body)
        self.assertIn("if (BOTC_AlchemistStageHas(20)) { oc = oc + 2; }", body)
        self.assertIn("if (BOTC_AlchemistStageHas(39)) {", body)
        self.assertIn("if (BOTC_AlchemistStageHas(126)) { oc = oc - 1; }", body)
        # 同名角色叠加：真身判定与新记录同时存在，互不替代
        self.assertIn("if (BOTC_SeatOfRole(20) >= 2) { oc = oc + 2; }", body)
        self.assertIn("if (BOTC_SeatOfRole(126) >= 2) { oc = oc - 1; }", body)
        # 顺序：炼金术士的 oc ± N 是「发完牌后按实际座位多退少补」，必须排在隐士的 -0/-1
        #   枚举之前（隐士那一段只判「在座却算出 0 名」，不再预扣 1，2026-12-26 起）。
        self.assertLess(body.index("if (BOTC_AlchemistStageHas(20)) { oc = oc + 2; }"),
                        body.index("hermitOn = (BOTC_SeatOfRole(174) >= 2);"))
        self.assertIn("BOTC_OutsiderAllowMatch(oc, k, maxOc,", body)

    def test_xaan_setup_message_covers_borrowed(self) -> None:
        body = body_of("BOTC_XaanSetupSync")
        self.assertIn("BOTC_RoleTrueInPlay(147) || BOTC_AlchemistStageHas(147)", body)

    def test_grant_uses_existing_alchemist_skeleton(self) -> None:
        body = body_of("BOTC_AlchemistStageGrant")
        self.assertIn("g_alcBorrowBy[s] = g_alcStageBy;", body)
        self.assertIn("* 256) + 123] = true;", body)

    def test_pick_only_considers_four_roles(self) -> None:
        body = body_of("BOTC_AlchemistStagePick")
        for role in ("20", "39", "126", "147"):
            self.assertIn(f"BOTC_BoardHasRole({role})", body)


if __name__ == "__main__":
    unittest.main()
