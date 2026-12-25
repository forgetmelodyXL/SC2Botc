"""哲学家 / 侍臣 / 工程师「一次性能力 · 是否发动」在单人测试局的代理回归（2026-12-25）。

缺陷：单人测试局里补出来的假座位没有客户端。点【是】之后

* ``BOTC_PhiloOpen()`` / ``BOTC_CourtierOpen()`` 用 ``PlayerGroupSingle(g_who[格])`` 投递角色网格，
  假座位的客户端不存在 → 网格谁也没看见；询问框在上一行已经被关掉，私聊也没有记录，
  表现成「点【是】没有反应，只能点【否】」；
* 网格的点击状态 ``g_pickMode`` 也按假座位记账，就算强行显示，说书人点角色也命不中；
* 「取消 / 右上角 X 回到是否发动」的返回栈按 ``g_who[格]`` 记账、按 ``BOTC_PosOf(操作者)`` 还原，
  代理时会还原到说书人格 1；
* 中毒 / 醉酒浪费那一次只置 ``g_philoUsed``、不打 token 70，只查 token 会让这个座位以后再弹
  「是否发动」，点【是】被 ``BOTC_PhiloOpen`` 静默吞掉，点【否】还错误提示「机会仍然保留」。

本用例锁定七组回归：

1. 假座位：网格与点击交给说书人（``g_pickMode[g_teller] == 8``、``g_pickWho[g_teller] == 格子``）；
2. 正常真人局：网格仍发给本人，行为与改前一致；
3. 换座：网格发给这一格上的真人，结算格仍是 ``g_pickWho``；
4. 取消两条路径：底部取消仍有提示；右上角 X 按记下的格子（不是 ``BOTC_PosOf`` 的说书人格）还原；
5. 中毒 / 醉酒浪费后：不再弹询问，``BOTC_PhiloOpen`` 不再静默，提示不再说「机会仍然保留」；
6. 侍臣 / 工程师：与哲学家同一口径（含 ``BOTC_EngPlayer`` 改为 ``BOTC_SeatPid``）；
7. 权限：假座位面板仍只允许说书人代点，非说书人不被放行。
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
from galaxy_lite import Array, param_names, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TELLER = 1
PHILO_SEAT = 5
HUMAN = 7
SWAPPED = 9

_CLEAN: str | None = None
_RAW: str | None = None


def load_raw() -> str:
    global _RAW
    if _RAW is None:
        _RAW = SCRIPT.read_text(encoding="utf-8-sig")
    return _RAW


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_raw())
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
    """在遮罩后的源码上定位函数体，返回在原文里同样有效的 [start, end)。"""
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            break
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < len(text):
                cur = text[i]
                out.append(cur)
                if cur == "\\" and i + 1 < len(text):
                    out.append(text[i + 1])
                    i += 2
                    continue
                i += 1
                if cur == '"':
                    break
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            newline = text.find("\n", i)
            if newline < 0:
                break
            out.append("\n")
            i = newline + 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
            closing = text.find("*/", i + 2)
            i = len(text) if closing < 0 else closing + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def function_body(name: str) -> str:
    """去掉注释、保留字符串的真实函数体：既能执行，也能做源码断言。"""
    start, end = function_span(name)
    return strip_comments(load_raw()[start:end])


def block_at(source: str, anchor: str) -> str:
    start = source.index(anchor)
    opening = source.index("{", start)
    closing = matching_brace(source, opening)
    if closing < 0:
        raise AssertionError(f"{anchor} 括号不匹配")
    return source[opening : closing + 1]


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def func(self, name: str):
        def record(*args):
            self.calls.append((name,) + tuple(args))
            return 0

        return record

    def named(self, name: str) -> list[tuple]:
        return [call for call in self.calls if call[0] == name]


def identity_text(*args):
    return args


def picker_group(pid):
    return ("group", pid)


class PhiloOpenHarness:
    """执行真实 BOTC_PhiloOpen()，把投递 / 记账的叶子函数换成记录器。"""

    def __init__(self, seat_pid: int) -> None:
        self.rec = Recorder()
        self.scope = {
            "g_teller": TELLER,
            "g_philoUsed": Array(14, "g_philoUsed"),
            "g_grantActing": Array(14, "g_grantActing"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickWho": Array(14, "g_pickWho"),
            "g_pickAttachSeat": Array(14, "g_pickAttachSeat"),
            "g_pickDlg": 900,
            "g_pickTitle": 901,
            "g_pickClear": 902,
        }
        self.funcs = {
            "BOTC_SeatPid": lambda p: seat_pid,
            "BOTC_PickFilter": self.rec.func("BOTC_PickFilter"),
            "libNtve_gf_SetDialogItemText": self.rec.func("SetItemText"),
            "StringToText": identity_text,
            "PlayerGroupSingle": picker_group,
            "DialogSetVisible": self.rec.func("DialogSetVisible"),
            "BOTC_TellerFocus": self.rec.func("BOTC_TellerFocus"),
            "BOTC_PmStore": self.rec.func("BOTC_PmStore"),
            "BOTC_NameStr": lambda seat: f"座位{seat}",
        }
        self.params = param_names(clean_source(), "BOTC_PhiloOpen")
        self.body = function_body("BOTC_PhiloOpen")

    def open(self, seat: int = PHILO_SEAT):
        return run_function_body(self.body, self.scope, self.funcs, self.params, (seat,))


class TestFakeSeatRoutesToTeller(unittest.TestCase):
    """第 1 组：单人测试局假座位的网格与点击都交给说书人。"""

    def test_grid_and_click_state_go_to_teller(self) -> None:
        h = PhiloOpenHarness(seat_pid=TELLER)
        h.open()
        self.assertEqual(h.scope["g_pickMode"].get(TELLER), 8)
        self.assertEqual(h.scope["g_pickWho"].get(TELLER), PHILO_SEAT)
        self.assertEqual(h.scope["g_pickMode"].get(PHILO_SEAT), 0)
        self.assertEqual(
            h.rec.named("DialogSetVisible"),
            [("DialogSetVisible", 900, ("group", TELLER), True)],
        )
        self.assertEqual(h.rec.named("BOTC_PickFilter"), [("BOTC_PickFilter", TELLER, True)])
        self.assertEqual(len(h.rec.named("BOTC_TellerFocus")), 1)

    def test_grid_text_is_set_for_teller(self) -> None:
        h = PhiloOpenHarness(seat_pid=TELLER)
        h.open()
        groups = [call[3] for call in h.rec.named("SetItemText")]
        self.assertTrue(groups)
        for group in groups:
            self.assertEqual(group, ("group", TELLER))


class TestNormalGameUnchanged(unittest.TestCase):
    """第 2 组：正常真人局网格仍发给本人，不摊开说书人魔典。"""

    def test_human_seat_keeps_own_client(self) -> None:
        h = PhiloOpenHarness(seat_pid=HUMAN)
        h.open()
        self.assertEqual(h.scope["g_pickMode"].get(HUMAN), 8)
        self.assertEqual(h.scope["g_pickWho"].get(HUMAN), PHILO_SEAT)
        self.assertEqual(h.scope["g_pickMode"].get(TELLER), 0)
        self.assertEqual(
            h.rec.named("DialogSetVisible"),
            [("DialogSetVisible", 900, ("group", HUMAN), True)],
        )
        self.assertEqual(h.rec.named("BOTC_TellerFocus"), [])


class TestSeatSwapRouting(unittest.TestCase):
    """第 3 组：换座后网格发给这一格上的真人，结算格仍是 g_pickWho。"""

    def test_swapped_human_keeps_seat_in_pick_who(self) -> None:
        h = PhiloOpenHarness(seat_pid=SWAPPED)
        h.open()
        self.assertEqual(h.scope["g_pickMode"].get(SWAPPED), 8)
        self.assertEqual(h.scope["g_pickWho"].get(SWAPPED), PHILO_SEAT)
        self.assertIn(
            ("DialogSetVisible", 900, ("group", SWAPPED), True),
            h.rec.named("DialogSetVisible"),
        )
        self.assertEqual(h.rec.named("BOTC_TellerFocus"), [])


class TestCancelPaths(unittest.TestCase):
    """第 4 组：底部取消仍有提示；右上角 X 按记下的格子还原询问。"""

    def test_bottom_cancel_keeps_notice(self) -> None:
        mode8 = block_at(function_body("BOTC_PickChoose"), "if (g_pickMode[ob] == 8) {")
        self.assertIn('BOTC_NoticeSub(ob, "【哲学家】这次先不选', mode8)
        self.assertIn("BOTC_PhiloPick(q, idx);", mode8)
        self.assertIn("q = g_pickWho[ob];", mode8)
        self.assertNotIn("BOTC_PosOf(ob), idx", mode8)

    def test_top_x_restores_recorded_seat(self) -> None:
        rec = Recorder()
        scope = {
            "g_nbackN": Array(14, "g_nbackN"),
            "g_nbackKind": Array(56, "g_nbackKind"),
            "g_nbackSeat": Array(56, "g_nbackSeat"),
        }
        funcs = {
            "BOTC_LimitedAskOpen": rec.func("BOTC_LimitedAskOpen"),
            "BOTC_EngOpen": rec.func("BOTC_EngOpen"),
            "BOTC_PosOf": lambda p: TELLER,   # 代理时 PosOf(说书人) = 说书人格 1
        }
        scope["g_nbackN"].set(TELLER, 1)
        scope["g_nbackKind"].set((TELLER * 4) + 0, 1)
        scope["g_nbackSeat"].set((TELLER * 4) + 0, PHILO_SEAT)
        params = param_names(clean_source(), "BOTC_NightBackRestore")
        run_function_body(
            function_body("BOTC_NightBackRestore"),
            scope,
            funcs,
            params,
            (TELLER,),
        )
        self.assertEqual(rec.named("BOTC_LimitedAskOpen"), [("BOTC_LimitedAskOpen", PHILO_SEAT)])

    def test_top_x_falls_back_when_seat_missing(self) -> None:
        rec = Recorder()
        scope = {
            "g_nbackN": Array(14, "g_nbackN"),
            "g_nbackKind": Array(56, "g_nbackKind"),
            "g_nbackSeat": Array(56, "g_nbackSeat"),
        }
        funcs = {
            "BOTC_LimitedAskOpen": rec.func("BOTC_LimitedAskOpen"),
            "BOTC_EngOpen": rec.func("BOTC_EngOpen"),
            "BOTC_PosOf": lambda p: 4,
        }
        scope["g_nbackN"].set(3, 1)
        scope["g_nbackKind"].set((3 * 4) + 0, 1)
        scope["g_nbackSeat"].set((3 * 4) + 0, 0)
        params = param_names(clean_source(), "BOTC_NightBackRestore")
        run_function_body(
            function_body("BOTC_NightBackRestore"),
            scope,
            funcs,
            params,
            (3,),
        )
        self.assertEqual(rec.named("BOTC_LimitedAskOpen"), [("BOTC_LimitedAskOpen", 4)])


class TestSpentPhiloNoPrompt(unittest.TestCase):
    """第 5 组：中毒 / 醉酒浪费后不再弹询问，也不再静默 / 错报「机会仍然保留」。"""

    def night_limit_used(self, used: bool, token70: bool) -> bool:
        scope = {
            "g_teller": TELLER,
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_courtUsed": Array(14, "g_courtUsed"),
            "g_profUsed": Array(14, "g_profUsed"),
            "g_assiUsed": Array(14, "g_assiUsed"),
            "g_philoUsed": Array(14, "g_philoUsed"),
        }
        scope["g_philoUsed"].set(PHILO_SEAT, used)
        scope["g_tokOn"].set((((TELLER * 14) + PHILO_SEAT) * 256) + 70, token70)
        funcs = {"BOTC_RoleIsCustom": lambda r: False}
        params = param_names(clean_source(), "BOTC_NightLimitUsed")
        return run_function_body(
            function_body("BOTC_NightLimitUsed"),
            scope,
            funcs,
            params,
            (PHILO_SEAT, 56),
        )

    def test_wasted_philosopher_counts_as_used(self) -> None:
        self.assertTrue(self.night_limit_used(used=True, token70=False))

    def test_token_still_counts_as_used(self) -> None:
        self.assertTrue(self.night_limit_used(used=False, token70=True))

    def test_fresh_philosopher_still_available(self) -> None:
        self.assertFalse(self.night_limit_used(used=False, token70=False))

    def test_wake_entry_checks_philo_used(self) -> None:
        wake = function_body("BOTC_WakeApply")
        block = block_at(wake, "if (r == 56 && !BOTC_ProtectTokOn(q, 70)) {")
        self.assertIn("g_philoUsed[q]", block)
        self.assertIn("BOTC_LimitedAskOpen(q);", block)

    def test_philo_open_no_longer_silent(self) -> None:
        h = PhiloOpenHarness(seat_pid=TELLER)
        h.scope["g_philoUsed"].set(PHILO_SEAT, True)
        h.open()
        logs = h.rec.named("BOTC_PmStore")
        self.assertEqual(len(logs), 1)
        self.assertIn("已经用掉", logs[0][2])
        self.assertEqual(h.rec.named("DialogSetVisible"), [])
        self.assertEqual(h.scope["g_pickMode"].get(TELLER), 0)

    def decline(self, used: bool):
        rec = Recorder()
        scope = {
            "g_teller": TELLER,
            "g_limitedAsk": Array(14, "g_limitedAsk"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_skillT1": Array(14, "g_skillT1"),
            "g_skillT2": Array(14, "g_skillT2"),
            "g_skillT3": Array(14, "g_skillT3"),
            "g_skillDlg": Array(14, "g_skillDlg"),
            "g_philoUsed": Array(14, "g_philoUsed"),
        }
        scope["g_limitedAsk"].set(PHILO_SEAT, True)
        scope["g_philoUsed"].set(PHILO_SEAT, used)
        funcs = {
            "BOTC_ActRoleOf": lambda p: 56,
            "BOTC_SeatGroup": picker_group,
            "DialogSetVisible": rec.func("DialogSetVisible"),
            "BOTC_SeatPid": lambda p: TELLER,
            "BOTC_Notice": rec.func("BOTC_Notice"),
            "BOTC_PmStore": rec.func("BOTC_PmStore"),
            "BOTC_NameStr": lambda seat: f"座位{seat}",
            "BOTC_GudiaoAnswer": rec.func("BOTC_GudiaoAnswer"),
        }
        params = param_names(clean_source(), "BOTC_LimitedDecline")
        run_function_body(
            function_body("BOTC_LimitedDecline"),
            scope,
            funcs,
            params,
            (PHILO_SEAT,),
        )
        return [call[2] for call in rec.named("BOTC_PmStore")]

    def test_decline_message_does_not_promise_second_chance(self) -> None:
        logs = self.decline(used=True)
        self.assertEqual(len(logs), 1)
        self.assertIn("已经用掉", logs[0])
        self.assertNotIn("仍然保留", logs[0])

    def test_decline_message_unchanged_for_fresh_philosopher(self) -> None:
        logs = self.decline(used=False)
        self.assertEqual(len(logs), 1)
        self.assertIn("仍然保留", logs[0])


class TestCourtierAndEngineerSameFix(unittest.TestCase):
    """第 6 组：侍臣 / 工程师与哲学家同一口径。"""

    def courtier_open(self, seat_pid: int):
        rec = Recorder()
        scope = {
            "g_teller": TELLER,
            "g_courtUsed": Array(14, "g_courtUsed"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickWho": Array(14, "g_pickWho"),
            "g_pickDlg": 900,
            "g_pickTitle": 901,
            "g_pickClear": 902,
        }
        funcs = {
            "BOTC_SeatPid": lambda p: seat_pid,
            "BOTC_Notice": rec.func("BOTC_Notice"),
            "BOTC_PickFilter": rec.func("BOTC_PickFilter"),
            "libNtve_gf_SetDialogItemText": rec.func("SetItemText"),
            "StringToText": identity_text,
            "PlayerGroupSingle": picker_group,
            "BOTC_TellerFocus": rec.func("BOTC_TellerFocus"),
            "DialogSetVisible": rec.func("DialogSetVisible"),
        }
        params = param_names(clean_source(), "BOTC_CourtierOpen")
        run_function_body(
            function_body("BOTC_CourtierOpen"),
            scope,
            funcs,
            params,
            (PHILO_SEAT,),
        )
        return rec, scope

    def test_courtier_fake_seat_goes_to_teller(self) -> None:
        rec, scope = self.courtier_open(TELLER)
        self.assertEqual(scope["g_pickMode"].get(TELLER), 5)
        self.assertEqual(scope["g_pickWho"].get(TELLER), PHILO_SEAT)
        self.assertEqual(
            rec.named("DialogSetVisible"),
            [("DialogSetVisible", 900, ("group", TELLER), True)],
        )
        self.assertEqual(len(rec.named("BOTC_TellerFocus")), 1)

    def test_courtier_human_seat_unchanged(self) -> None:
        rec, scope = self.courtier_open(HUMAN)
        self.assertEqual(scope["g_pickMode"].get(HUMAN), 5)
        self.assertEqual(scope["g_pickWho"].get(HUMAN), PHILO_SEAT)
        self.assertEqual(
            rec.named("DialogSetVisible"),
            [("DialogSetVisible", 900, ("group", HUMAN), True)],
        )
        self.assertEqual(rec.named("BOTC_TellerFocus"), [])

    def test_courtier_click_uses_recorded_seat(self) -> None:
        mode5 = block_at(function_body("BOTC_PickChoose"), "if (g_pickMode[ob] == 5) {")
        self.assertIn("q = g_pickWho[ob];", mode5)
        self.assertIn("BOTC_CourtierPick(q, idx);", mode5)
        self.assertNotIn("BOTC_CourtierPick(BOTC_PosOf(ob), idx)", mode5)

    def eng_player(self, seat_pid: int, engine_seat: int = PHILO_SEAT) -> int:
        scope = {"g_engSeat": engine_seat}
        funcs = {"BOTC_SeatPid": lambda p: seat_pid}
        params = param_names(clean_source(), "BOTC_EngPlayer")
        return run_function_body(
            function_body("BOTC_EngPlayer"),
            scope,
            funcs,
            params,
            (),
        )

    def test_eng_player_fake_seat_goes_to_teller(self) -> None:
        self.assertEqual(self.eng_player(TELLER), TELLER)

    def test_eng_player_human_seat_unchanged(self) -> None:
        self.assertEqual(self.eng_player(HUMAN), HUMAN)

    def test_eng_player_rejects_empty_seat(self) -> None:
        self.assertEqual(self.eng_player(TELLER, engine_seat=0), 0)
        self.assertEqual(self.eng_player(0), 0)

    def test_eng_open_panel_goes_to_teller(self) -> None:
        rec = Recorder()
        scope = {
            "g_teller": TELLER,
            "g_engSeat": 0,
            "g_engStage": 0,
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_engDlg": 700,
            "g_engTitle": 701,
            "g_engBtn1": 702,
            "g_engBtn2": 703,
            "g_engBtn3": 704,
            "g_engClose": 705,
            "g_engX": 706,
        }
        funcs = {
            "BOTC_TellerFocus": rec.func("BOTC_TellerFocus"),
            "BOTC_EngReset": rec.func("BOTC_EngReset"),
            "BOTC_EngPlayer": lambda: TELLER,
            "BOTC_LegionOn": lambda: False,
            "BOTC_GrimRender": rec.func("BOTC_GrimRender"),
            "BOTC_InfoSeat": rec.func("BOTC_InfoSeat"),
            "BOTC_PmStore": rec.func("BOTC_PmStore"),
            "BOTC_NameStr": lambda seat: f"座位{seat}",
            "libNtve_gf_SetDialogItemText": rec.func("SetItemText"),
            "StringToText": identity_text,
            "PlayerGroupSingle": picker_group,
            "DialogControlSetVisible": rec.func("DialogControlSetVisible"),
            "DialogSetVisible": rec.func("DialogSetVisible"),
        }
        params = param_names(clean_source(), "BOTC_EngOpen")
        run_function_body(
            function_body("BOTC_EngOpen"),
            scope,
            funcs,
            params,
            (PHILO_SEAT,),
        )
        self.assertEqual(
            rec.named("DialogSetVisible"),
            [("DialogSetVisible", 700, ("group", TELLER), True)],
        )


class TestNonTellerPermissionGuard(unittest.TestCase):
    """第 7 组：假座位面板仍只允许说书人代点，非说书人不被放行。"""

    def test_skill_control_guards_kept(self) -> None:
        body = function_body("BOTC_SkillClickControl")
        self.assertIn("if (p != g_who[q] && p != g_teller) {", body)
        self.assertIn("if (BOTC_TestSoloOn() && !BOTC_SeatHasHuman(q) && p != g_teller) {", body)

    def test_philo_open_never_targets_non_operator(self) -> None:
        body = function_body("BOTC_PhiloOpen")
        self.assertIn("op = BOTC_SeatPid(p);", body)
        self.assertNotIn("PlayerGroupSingle(cp)", body)
        self.assertNotIn("g_who[p]", body)


if __name__ == "__main__":
    unittest.main()
