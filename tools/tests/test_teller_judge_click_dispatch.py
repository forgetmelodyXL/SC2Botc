"""说书人【是 / 否】判定面板的「创建 + 回调注册」回归锁（2026-12-23）。

玩家反馈两处同源缺陷：
    · 炼金术士借到洗脑师（66）能力后，说书人在二次确认弹窗点「是 / 否」没有反应；
    · 洗脑师把恶魔选为目标时，说书人二次确认弹窗点「是 / 否」没有反应。

根因：`BOTC_JudgeAsk()` 这块面板绝大多数在**夜里**弹出（夜里 `g_phase == 0`），
而 `BOTC_ClickDo()` 里「提名阶段」那一段（`if (g_phase != 0)`）整段不执行；
自由 / 夜晚那一段分发表当时没有 `g_judgeYes / g_judgeNo / g_judgeX` 的分支，
于是命中按钮的点击一路落到函数末尾的 `return true;`，既不写回结论也不继续流程。

覆盖口径：
    · `BOTC_JudgeClick()` 只为说书人、只在有待判定时接住三个按钮，并写回结论；
    · `BOTC_ClickDo()` 的「提名阶段」与「自由 / 夜晚」两段都必须调用它；
    · 面板创建时三个按钮的句柄确实登记到 `g_judgeYes / g_judgeNo / g_judgeX`；
    · 两个反馈入口（kind 22 / kind 32）确实走同一块面板，并在答复里继续原流程。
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
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
PLAYER = 5


class Source:
    """按函数名取脚本里的真实函数体（注释 / 字符串遮罩与原文本两份）。"""

    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)

    @classmethod
    def body(cls, name: str, raw: bool = False) -> str:
        for match in FUNCTION_DEF.finditer(cls.clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(cls.clean, opening)
            if closing < 0:
                raise AssertionError(f"{name}() 的大括号没有闭合")
            source = cls.text if raw else cls.clean
            return source[opening + 1 : closing]
        raise AssertionError(f"脚本里找不到函数 {name}()")


class JudgeClickTests(unittest.TestCase):
    """BOTC_JudgeClick：按钮 → 结论写回，且只认说书人。"""

    def click(self, control: str, p: int = TELLER, kind: int = 22) -> tuple[bool, list[int]]:
        answers: list[int] = []
        scope = {
            "g_teller": TELLER,
            "g_judgeKind": kind,
            "g_judgeYes": 101,
            "g_judgeNo": 102,
            "g_judgeX": 103,
        }
        handled = run_function_body(
            Source.body("BOTC_JudgeClick"),
            scope,
            {"BOTC_JudgeAnswer": lambda yes: answers.append(yes)},
            params=["p", "c"],
            args=(p, {"yes": 101, "no": 102, "x": 103, "other": 999}[control]),
        )
        return bool(handled), answers

    def test_yes_writes_back_confirm(self) -> None:
        handled, answers = self.click("yes")
        self.assertTrue(handled)
        self.assertEqual(answers, [1])

    def test_no_and_x_write_back_cancel(self) -> None:
        for control in ("no", "x"):
            with self.subTest(control=control):
                handled, answers = self.click(control)
                self.assertTrue(handled)
                self.assertEqual(answers, [0])

    def test_unrelated_control_is_not_swallowed(self) -> None:
        handled, answers = self.click("other")
        self.assertFalse(handled)
        self.assertEqual(answers, [])

    def test_no_pending_judge_ignores_buttons(self) -> None:
        # 面板已经答完（kind 清 0）后残留的重复点击不能二次结算
        handled, answers = self.click("yes", kind=0)
        self.assertFalse(handled)
        self.assertEqual(answers, [])

    def test_other_players_cannot_answer_teller_panel(self) -> None:
        for control in ("yes", "no", "x"):
            with self.subTest(control=control):
                handled, answers = self.click(control, p=PLAYER)
                self.assertFalse(handled)
                self.assertEqual(answers, [])


class DispatchWiringTests(unittest.TestCase):
    """两段分发表都必须把这三个按钮接住（本缺陷的回归锁）。"""

    def dispatch_regions(self) -> tuple[str, str]:
        body = Source.body("BOTC_ClickDo")
        start = body.index("if (g_phase != 0) {")
        closing = matching_brace(body, start + body[start:].index("{"))
        self.assertGreater(closing, start)
        return body[: closing + 1], body[closing + 1 :]

    def test_night_region_dispatches_judge_buttons(self) -> None:
        night = self.dispatch_regions()[1]
        self.assertIn("BOTC_JudgeClick(p, c)", night)

    def test_nomination_region_dispatches_judge_buttons(self) -> None:
        nomination = self.dispatch_regions()[0]
        self.assertIn("BOTC_JudgeClick(p, c)", nomination)

    def test_no_inline_button_compare_left_in_dispatch(self) -> None:
        # 只保留一份实现：分发器里不再自己比 g_judgeYes / g_judgeNo / g_judgeX
        body = Source.body("BOTC_ClickDo")
        for control in ("g_judgeYes", "g_judgeNo", "g_judgeX", "g_judgeKind"):
            with self.subTest(control=control):
                self.assertNotIn(control, body)

    def test_night_region_covers_skill_confirm_too(self) -> None:
        # 两条反馈都是「玩家点确认 → 弹判定」：确认按钮本身必须在夜间段有分发
        night = self.dispatch_regions()[1]
        self.assertIn("c == g_skillOk[BOTC_PosOf(p)]", night)


class PanelBuildTests(unittest.TestCase):
    """创建与回调登记：按钮句柄必须写进分发器比较的那几个全局。"""

    def test_build_registers_three_buttons_on_judge_dialog(self) -> None:
        build = Source.body("BOTC_BuildJudgeDecide")
        self.assertIn("g_judgeDlg = DialogLastCreated();", build)
        for name in ("g_judgeYes", "g_judgeNo", "g_judgeX"):
            with self.subTest(name=name):
                self.assertIn(f"{name} = BOTC_NewButton(g_judgeDlg", build)

    def test_ask_shows_panel_to_teller_only(self) -> None:
        ask = Source.body("BOTC_JudgeAsk")
        self.assertIn("DialogSetVisible(g_judgeDlg, PlayerGroupSingle(g_teller), true);", ask)

    def test_answer_hides_panel_for_everyone(self) -> None:
        answer = Source.body("BOTC_JudgeAnswer")
        self.assertIn("DialogSetVisible(g_judgeDlg, PlayerGroupAll(), false);", answer)


class ReportedEntryTests(unittest.TestCase):
    """两条反馈的入口：确实走同一块面板，答复后继续原流程。"""

    def test_alchemist_borrowed_ability_asks_kind_32(self) -> None:
        core = Source.body("BOTC_SkillConfirmCore")
        self.assertIn("BOTC_JudgeAsk(32,", core)
        self.assertLess(core.index("g_alcJudgePass != p"), core.index("BOTC_JudgeAsk(32,"))

    def test_brainwasher_demon_target_asks_kind_22(self) -> None:
        combo = Source.body("BOTC_ComboResolve")
        self.assertIn("BOTC_JudgeAsk(22,", combo)
        self.assertLess(combo.index("BOTC_SeatTeam(t) == 3"), combo.index("BOTC_JudgeAsk(22,"))

    def test_answer_continues_original_flow(self) -> None:
        answer = Source.body("BOTC_JudgeAnswer")
        self.assertIn("BOTC_CerenApply(a, b, c);", answer)      # kind 22 确认
        self.assertIn("BOTC_SkillConfirm(a);", answer)          # kind 32 确认
        self.assertIn("BOTC_LunaticAskAnswer(yes);", answer)    # kind 35 确认


if __name__ == "__main__":
    unittest.main()
