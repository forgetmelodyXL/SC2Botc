"""面板点击「分段漏接」回归（2026-12-23）。

``BOTC_ClickDo()`` 的点击分发分成「提名阶段」（``g_phase != 0``）和「自由 / 夜晚」两段。
同一块面板只写进其中一段时，另一个阶段点下去会落到函数末尾：面板不收、结论不写、
流程不走。用户报的赌徒【死亡 / 存活】就是夜里（``g_phase == 0``）整段不执行。

本用例锁定统一收口后的接线：

* ``BOTC_ClickPanelShared()`` 是这些「白天 / 夜间 / 提名阶段都可能出现」的面板与
  说书人工具的唯一一份接线，``BOTC_ClickDo()`` 在分段之前只调用一次；
* 两段分发里不再保留同名分支（避免以后再出现只改一边的情况）；
* 直接执行真实函数体，覆盖夜间赌徒点击写回结论、说书人判定、修行者、猎手 /
  贞洁者 / 魔像右上角 X、戏法师面板在提名阶段对玩家的响应；
* 没有待判定面板时返回 ``false``，不吞无关点击；工具类按钮仍只认说书人。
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
PLAYER = 3

HANDLES = {
    "g_judgeYes": 201,
    "g_judgeNo": 202,
    "g_judgeX": 203,
    "g_gblDie": 211,
    "g_gblLive": 212,
    "g_gblX": 213,
    "g_sgB1": 221,
    "g_sgB2": 222,
    "g_sgX": 223,
    "g_slayYes": 231,
    "g_slayNo": 232,
    "g_slayNo2": 233,
    "g_slayX": 234,
    "g_alsaOk": 241,
    "g_alsaCancel": 242,
    "g_mezeAskYes": 281,
    "g_mezeAskNo": 282,
    "g_vizierAskYes": 291,
    "g_vizierAskNo": 292,
    "g_specProxyBtn": 272,
}
ALSA_TYPE_BASE = 251

# 这些句柄原来只写在其中一段，现在必须只在 BOTC_ClickPanelShared() 里接线。
SHARED_HANDLES = sorted(HANDLES) + ["g_alsaTypeBtn"]

_CLEAN: str | None = None


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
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


class SharedPanelHarness:
    """执行 BOTC_ClickPanelShared()，把面板结算函数换成记录器。"""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.funcs = {}
        for name in (
            "BOTC_JudgeAnswer",
            "BOTC_GblPick",
            "BOTC_GblClose",
            "BOTC_SgPick",
            "BOTC_SgClose",
            "BOTC_SlayAnswer",
            "BOTC_AlsaahirSubmit",
            "BOTC_AlsaahirCancel",
            "BOTC_AlsaahirTypeClick",
            "BOTC_MezeAnswer",
            "BOTC_VizierAskAnswer",
            "BOTC_TestProxyArm",
        ):
            self.funcs[name] = self._recorder(name)
        self.params = param_names(clean_source(), "BOTC_ClickPanelShared")
        self.body = function_body("BOTC_ClickPanelShared")

    def _recorder(self, name: str):
        def record(*args):
            self.calls.append((name,) + tuple(args))
            return None

        return record

    def scope(self, **overrides) -> dict:
        type_btns = Array(12, "g_alsaTypeBtn")
        for i in range(12):
            type_btns.set(i, ALSA_TYPE_BASE + i)
        scope = {
            "g_teller": TELLER,
            "g_judgeKind": 0,
            "g_gblSeat": 0,
            "g_sgSeat": 0,
            "g_mezeAskSeat": 0,
            "g_alsaTypeBtn": type_btns,
        }
        scope.update(HANDLES)
        scope.update(overrides)
        return scope

    def click(self, p: int, c: int, **overrides) -> bool:
        self.calls.clear()
        result = run_function_body(
            self.body,
            self.scope(**overrides),
            self.funcs,
            params=self.params,
            args=(p, c),
        )
        return bool(result)


class GamblerNightClickTests(unittest.TestCase):
    """赌徒判定面板：夜里 g_phase == 0 时点【死亡 / 存活 / X】必须写回结论。"""

    def test_die_marks_death_and_consumes_click(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_gblDie"], g_gblSeat=5))
        self.assertEqual(harness.calls, [("BOTC_GblPick", TELLER, 1)])

    def test_live_keeps_alive_and_consumes_click(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_gblLive"], g_gblSeat=5))
        self.assertEqual(harness.calls, [("BOTC_GblPick", TELLER, 0)])

    def test_x_closes_panel(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_gblX"], g_gblSeat=5))
        self.assertEqual(harness.calls, [("BOTC_GblClose",)])

    def test_no_pending_gambler_does_not_swallow(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(TELLER, HANDLES["g_gblDie"], g_gblSeat=0))
        self.assertEqual(harness.calls, [])


class JudgeClickTests(unittest.TestCase):
    """说书人【是 / 否】判定：白天与夜间都会弹，不能只接在提名段。"""

    def test_yes_answers_yes(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_judgeYes"], g_judgeKind=18))
        self.assertEqual(harness.calls, [("BOTC_JudgeAnswer", 1)])

    def test_no_and_x_answer_no(self) -> None:
        for handle in ("g_judgeNo", "g_judgeX"):
            with self.subTest(handle=handle):
                harness = SharedPanelHarness()
                self.assertTrue(harness.click(TELLER, HANDLES[handle], g_judgeKind=18))
                self.assertEqual(harness.calls, [("BOTC_JudgeAnswer", 0)])

    def test_no_pending_judge_does_not_swallow(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(TELLER, HANDLES["g_judgeYes"], g_judgeKind=0))
        self.assertEqual(harness.calls, [])


class AsceticClickTests(unittest.TestCase):
    """修行者（114）两选一：X 原来只在提名段，夜间点了没反应。"""

    def test_three_buttons(self) -> None:
        cases = [
            ("g_sgB1", ("BOTC_SgPick", TELLER, 1)),
            ("g_sgB2", ("BOTC_SgPick", TELLER, 2)),
            ("g_sgX", ("BOTC_SgClose",)),
        ]
        for handle, expected in cases:
            with self.subTest(handle=handle):
                harness = SharedPanelHarness()
                self.assertTrue(harness.click(TELLER, HANDLES[handle], g_sgSeat=6))
                self.assertEqual(harness.calls, [expected])

    def test_no_pending_ascetic_does_not_swallow(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(TELLER, HANDLES["g_sgX"], g_sgSeat=0))
        self.assertEqual(harness.calls, [])


class SlayClickTests(unittest.TestCase):
    """猎手 / 贞洁者 / 魔像：右上角 X 原来只在提名段，自由 / 夜晚点了没反应。"""

    def test_x_equals_no_for_teller(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_slayX"]))
        self.assertEqual(harness.calls, [("BOTC_SlayAnswer", 0)])

    def test_yes_and_no_still_work(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_slayYes"]))
        self.assertEqual(harness.calls, [("BOTC_SlayAnswer", 1)])
        self.assertTrue(harness.click(TELLER, HANDLES["g_slayNo2"]))
        self.assertEqual(harness.calls, [("BOTC_SlayAnswer", 0)])

    def test_only_teller_answers(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(PLAYER, HANDLES["g_slayX"]))
        self.assertEqual(harness.calls, [])


class MezephelesKeywordClickTests(unittest.TestCase):
    """灵言师（85）关键词确认：夜序在夜里弹出，必须走统一收口。"""

    def test_yes_and_no_answer_for_teller(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_mezeAskYes"], g_mezeAskSeat=4))
        self.assertEqual(harness.calls, [("BOTC_MezeAnswer", 1)])
        self.assertTrue(harness.click(TELLER, HANDLES["g_mezeAskNo"], g_mezeAskSeat=4))
        self.assertEqual(harness.calls, [("BOTC_MezeAnswer", 0)])

    def test_no_pending_ask_does_not_swallow(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(TELLER, HANDLES["g_mezeAskYes"], g_mezeAskSeat=0))
        self.assertEqual(harness.calls, [])

    def test_only_teller_answers(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(PLAYER, HANDLES["g_mezeAskNo"], g_mezeAskSeat=4))
        self.assertEqual(harness.calls, [])


class AlsaahirNominationClickTests(unittest.TestCase):
    """戏法师（149）：白天能力，提名阶段打开的面板按钮必须照常响应。"""

    def test_ok_cancel_and_type_rows_work_for_player(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(PLAYER, HANDLES["g_alsaOk"]))
        self.assertEqual(harness.calls, [("BOTC_AlsaahirSubmit", PLAYER)])
        self.assertTrue(harness.click(PLAYER, HANDLES["g_alsaCancel"]))
        self.assertEqual(harness.calls, [("BOTC_AlsaahirCancel", PLAYER)])
        self.assertTrue(harness.click(PLAYER, ALSA_TYPE_BASE + 4))
        self.assertEqual(harness.calls, [("BOTC_AlsaahirTypeClick", PLAYER, 4)])


class TellerToolClickTests(unittest.TestCase):
    """说书人工具（代理座位）：放在工具面板里，任何阶段都能打开。"""

    def test_teller_can_arm_proxy(self) -> None:
        harness = SharedPanelHarness()
        self.assertTrue(harness.click(TELLER, HANDLES["g_specProxyBtn"]))
        self.assertEqual(harness.calls, [("BOTC_TestProxyArm",)])

    def test_player_click_is_not_consumed(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(PLAYER, HANDLES["g_specProxyBtn"]))
        self.assertEqual(harness.calls, [])


class UnrelatedClickTests(unittest.TestCase):
    """没有待判定面板时不吞无关点击。"""

    def test_zero_control_and_unknown_control(self) -> None:
        harness = SharedPanelHarness()
        self.assertFalse(harness.click(TELLER, 0))
        self.assertFalse(harness.click(TELLER, 999))
        self.assertEqual(harness.calls, [])


class DispatchWiringTests(unittest.TestCase):
    """接线结构：统一收口只有一份，且在分段之前调用。"""

    def test_shared_helper_defined_once(self) -> None:
        source = load_script()
        self.assertEqual(source.count("bool BOTC_ClickPanelShared (int p, int c) {"), 1)

    def test_clickdo_calls_helper_once_before_phase_split(self) -> None:
        body = function_body("BOTC_ClickDo")
        self.assertEqual(body.count("BOTC_ClickPanelShared(p, c)"), 1)
        call_at = body.index("BOTC_ClickPanelShared(p, c)")
        split_at = body.index("if (g_phase != 0) {")
        self.assertLess(call_at, split_at, "统一收口必须排在提名阶段锁之前")

    def test_dispatch_sections_do_not_duplicate_shared_branches(self) -> None:
        body = function_body("BOTC_ClickDo")
        for handle in SHARED_HANDLES:
            with self.subTest(handle=handle):
                self.assertNotIn(f"c == {handle}", body, "两段分发里不应再各写一份")

    def test_helper_wires_every_shared_handle(self) -> None:
        body = function_body("BOTC_ClickPanelShared")
        for handle in SHARED_HANDLES:
            with self.subTest(handle=handle):
                self.assertIn(f"c == {handle}", body)

    def test_helper_keeps_panel_state_guards(self) -> None:
        body = function_body("BOTC_ClickPanelShared")
        self.assertIn("if (g_judgeKind != 0) {", body)
        self.assertIn("if (g_gblSeat >= 2) {", body)
        self.assertIn("if (g_sgSeat >= 2) {", body)
        self.assertIn("if (p == g_teller) {", body)


if __name__ == "__main__":
    unittest.main()
