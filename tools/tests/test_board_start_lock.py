"""开场后选剧本页锁定回归（2026-12-23）。

用户口径：点过【开始说书】之后，
1. 禁止【换说书人】按钮及相关功能，队列 / 申请全部自动拒绝，不能只藏按钮；
2. 点击【上一页】/【下一页】必须给出「已经开始说书」的可见提示，不能毫无反应。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
点击接线与调用顺序用源码位置锁定。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


def function_span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"找不到函数 {name}")


def body(name: str) -> str:
    start, end = function_span(name)
    return RAW[start:end]


def clean_body(name: str) -> str:
    start, end = function_span(name)
    return CLEAN[start:end]


def strip_comments(text: str) -> str:
    """只去注释、保留字符串字面量（galaxy_lite 需要读到真实的提示文本）。"""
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
            index += 2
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


def exec_body(name: str) -> str:
    return strip_comments(body(name))


def run(name: str, scope: dict, funcs: dict, params=None, args=()):
    return run_function_body(exec_body(name), scope, funcs, params, args)


BASE_LOCK_SCOPE = {
    "g_boardStarting": False,
    "g_introOn": False,
    "g_started": False,
    "g_phase": 0,
}


def lock_value(**overrides) -> bool:
    scope = dict(BASE_LOCK_SCOPE)
    scope.update(overrides)
    return bool(run("BOTC_BoardStartLocked", scope, {}))


class BoardStartLockPredicateTests(unittest.TestCase):
    """锁定条件覆盖倒计时 / 取名 / 正式开局 / 提名阶段。"""

    def test_clear_state_is_unlocked(self) -> None:
        self.assertFalse(lock_value())

    def test_countdown_locks(self) -> None:
        self.assertTrue(lock_value(g_boardStarting=True))

    def test_intro_locks(self) -> None:
        self.assertTrue(lock_value(g_introOn=True))

    def test_started_locks(self) -> None:
        self.assertTrue(lock_value(g_started=True))

    def test_phase_locks(self) -> None:
        self.assertTrue(lock_value(g_phase=1))


class SwapRejectAllTests(unittest.TestCase):
    """开场时把队列 / 正在应答的队首一起清掉，并只播一次公聊提示。"""

    def make_scope(self, values: list[int], head: int, tail: int, cur: int) -> dict:
        queue = Array(14)
        for index, value in enumerate(values):
            queue.set(index, value)
        return {
            "g_swapQueue": queue,
            "g_swapHead": head,
            "g_swapTail": tail,
            "g_swapCur": cur,
            "g_swapAskSec": 30,
            "g_chgDlg": 101,
            "g_swapPickDlg": 102,
        }

    def run_reject(self, scope: dict) -> list[str]:
        announced: list[str] = []

        def queue_clear() -> None:
            run(
                "BOTC_SwapQueueClear",
                scope,
                {
                    "DialogSetVisible": lambda *_: None,
                    "PlayerGroupAll": lambda: 0,
                },
            )

        run(
            "BOTC_SwapRejectAll",
            scope,
            {
                "BOTC_SwapQueueClear": queue_clear,
                "BOTC_PubAnnounce": lambda text: announced.append(text),
            },
            ["why"],
            ["说书已经开始，所有换说书人申请已自动拒绝。"],
        )
        return announced

    def test_pending_queue_and_current_request_are_cleared(self) -> None:
        scope = self.make_scope([3, 5, 7], 0, 3, 9)
        announced = self.run_reject(scope)
        self.assertEqual(len(announced), 1)
        self.assertIn("换说书人申请已自动拒绝", announced[0])
        self.assertEqual(list(scope["g_swapQueue"].data), [0] * 14)
        self.assertEqual(scope["g_swapHead"], 0)
        self.assertEqual(scope["g_swapTail"], 0)
        self.assertEqual(scope["g_swapCur"], 0)
        self.assertEqual(scope["g_swapAskSec"], 0)

    def test_empty_queue_is_silent(self) -> None:
        scope = self.make_scope([], 0, 0, 0)
        self.assertEqual(self.run_reject(scope), [])


class SwapEntryLockTests(unittest.TestCase):
    """按钮 / 玩家申请 / 说书人应答在锁定期都走拒绝分支。"""

    def test_player_application_is_rejected(self) -> None:
        notices: list[tuple[int, str]] = []
        calls: list[tuple] = []
        scope = {
            "g_boardStarting": True,
            "g_teller": 1,
            "g_cOpen": False,
            "g_cMgrOpen": False,
        }
        funcs = {
            "BOTC_BoardStartLocked": lambda: True,
            "BOTC_SwapRejectAll": lambda why: calls.append(("reject", why)),
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
            "BOTC_SwapPickRender": lambda p: calls.append(("pick", p)),
            "BOTC_SwapEnqueue": lambda p: calls.append(("enqueue", p)),
            "BOTC_SwapQueueFull": lambda: False,
            "BOTC_SwapAskRender": lambda: calls.append(("ask",)),
        }
        run("BOTC_SwapApply", scope, funcs, ["p"], [3])
        self.assertEqual(calls, [("reject", "说书已经开始，所有换说书人申请已自动拒绝。")])
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 3)
        self.assertIn("换说书人申请已关闭", notices[0][1])

    def test_teller_swap_button_is_rejected(self) -> None:
        notices: list[tuple[int, str]] = []
        calls: list[tuple] = []
        scope = {
            "g_boardStarting": True,
            "g_teller": 1,
            "g_cOpen": False,
            "g_cMgrOpen": False,
        }
        funcs = {
            "BOTC_BoardStartLocked": lambda: True,
            "BOTC_SwapRejectAll": lambda why: calls.append(("reject", why)),
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
            "BOTC_SwapPickRender": lambda p: calls.append(("pick", p)),
            "BOTC_SwapEnqueue": lambda p: calls.append(("enqueue", p)),
            "BOTC_SwapQueueFull": lambda: False,
            "BOTC_SwapAskRender": lambda: calls.append(("ask",)),
        }
        run("BOTC_SwapApply", scope, funcs, ["p"], [1])
        self.assertEqual(calls, [("reject", "说书已经开始，所有换说书人申请已自动拒绝。")])
        self.assertIn("不能换说书人", notices[0][1])

    def test_teller_answer_never_hands_over(self) -> None:
        notices: list[tuple[int, str]] = []
        calls: list[tuple] = []
        scope = {
            "g_boardStarting": True,
            "g_teller": 2,
            "g_swapCur": 3,
            "g_swapHead": 0,
            "g_swapTail": 0,
            "g_swapQueue": Array(14),
        }
        funcs = {
            "BOTC_BoardStartLocked": lambda: True,
            "BOTC_SwapRejectAll": lambda why: calls.append(("reject", why)),
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
            "BOTC_TellerHandover": lambda p, seat: calls.append(("handover", p, seat)),
            "BOTC_PlayerHere": lambda p: True,
            "BOTC_PosOf": lambda p: 3,
            "BOTC_SwapQueueClear": lambda: calls.append(("clear",)),
            "BOTC_SwapAskRender": lambda: calls.append(("ask",)),
        }
        run("BOTC_SwapAnswer", scope, funcs, ["p", "yes"], [2, True])
        self.assertEqual(calls, [("reject", "说书已经开始，所有换说书人申请已自动拒绝。")])
        self.assertEqual(notices, [(2, "已经开始说书，不能换说书人。")])


class PaginationFeedbackTests(unittest.TestCase):
    """锁定期点击上一页 / 下一页必须给说书人明确提示。"""

    def scope(self, **overrides) -> dict:
        scope = {
            "g_teller": 2,
            "g_boardPrevBtn": 10,
            "g_boardNextBtn": 11,
            "g_boardStarting": True,
            "g_introOn": False,
            "g_started": False,
            "g_phase": 0,
        }
        scope.update(overrides)
        return scope

    def click(self, scope: dict, p: int, control: int) -> tuple[bool, list]:
        notices: list[tuple[int, str]] = []
        funcs = {
            "BOTC_BoardStartLocked": lambda: run("BOTC_BoardStartLocked", scope, {}),
            "BOTC_Notice": lambda who, text: notices.append((who, text)),
        }
        result = run(
            "BOTC_BoardStartNavBlocked",
            scope,
            funcs,
            ["p", "c"],
            [p, control],
        )
        return bool(result), notices

    def test_prev_page_click_gets_visible_notice(self) -> None:
        result, notices = self.click(self.scope(), 2, 10)
        self.assertTrue(result)
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 2)
        self.assertIn("不能再翻页", notices[0][1])

    def test_next_page_click_gets_visible_notice(self) -> None:
        result, notices = self.click(self.scope(), 2, 11)
        self.assertTrue(result)
        self.assertIn("不能再翻页", notices[0][1])

    def test_started_state_also_gives_notice(self) -> None:
        result, notices = self.click(self.scope(g_boardStarting=False, g_started=True), 2, 10)
        self.assertTrue(result)
        self.assertEqual(len(notices), 1)

    def test_other_players_and_controls_stay_silent(self) -> None:
        self.assertEqual(self.click(self.scope(), 3, 10), (False, []))
        self.assertEqual(self.click(self.scope(), 2, 99), (False, []))

    def test_unlocked_state_does_not_block(self) -> None:
        result, notices = self.click(
            self.scope(g_boardStarting=False, g_introOn=False, g_started=False, g_phase=0),
            2,
            10,
        )
        self.assertFalse(result)
        self.assertEqual(notices, [])


class CancelStorytellerNotBlockedTests(unittest.TestCase):
    """【取消说书】不能被开场锁定拦住（2026-12-24）。

    用户口径：点过【开始说书】后再点【取消说书】必须回到未开说书状态，
    「无法更换说书人」的拦截只针对换说书人，不得覆盖取消路径。
    """

    def test_lock_guard_only_covers_swap_pick_rows(self) -> None:
        text = clean_body("BOTC_ClickDo")
        row = text.index("if (c == g_swapPickRow[q])")
        guard = text.index("BOTC_BoardStartLocked()")
        self.assertGreater(guard, row, "锁定守卫必须落在选人行内部")
        self.assertIn("BOTC_BoardStartLocked()", text[row:row + 400])

    def test_start_button_branch_still_cancels(self) -> None:
        text = clean_body("BOTC_ClickDo")
        branch = text.index("if (g_boardStarting) {")
        segment = text[branch:branch + 200]
        self.assertIn("c == g_boardStartBtn", segment)
        self.assertIn("BOTC_BoardStartCancel();", segment)

    def test_cancel_restores_unqueued_state(self) -> None:
        notices: list[tuple[int, str]] = []
        scope = {"g_boardStarting": True, "g_teller": 2}
        funcs = {
            "BOTC_StartCdStop": lambda: None,
            "BOTC_BoardStartBtnRender": lambda: None,
            "BOTC_SwapBoardRender": lambda: None,
            "BOTC_BoardNavRender": lambda: None,
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
        }
        run("BOTC_BoardStartCancel", scope, funcs)
        self.assertFalse(scope["g_boardStarting"])
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 2)
        self.assertIn("已取消说书", notices[0][1])

    def test_cancel_is_a_noop_when_not_starting(self) -> None:
        notices: list[tuple[int, str]] = []
        scope = {"g_boardStarting": False, "g_teller": 2}
        funcs = {"BOTC_Notice": lambda p, s: notices.append((p, s))}
        run("BOTC_BoardStartCancel", scope, funcs)
        self.assertEqual(notices, [])


class BoardStartWiringTests(unittest.TestCase):
    """开始 / 取消 / 失败分支与点击入口的接线位置。"""

    def test_start_rejects_queue_before_countdown(self) -> None:
        text = clean_body("BOTC_BoardStart")
        start = text.index("g_boardStarting = true;")
        reject = text.index("BOTC_SwapRejectAll(")
        hide = text.index("BOTC_SwapBoardRender();")
        self.assertLess(start, reject)
        self.assertLess(reject, hide)

    def test_cancel_and_failure_restore_buttons(self) -> None:
        cancel = clean_body("BOTC_BoardStartCancel")
        self.assertIn("BOTC_SwapBoardRender();", cancel)
        self.assertIn("BOTC_BoardNavRender();", cancel)
        go = clean_body("BOTC_BoardStartGo")
        self.assertEqual(go.count("BOTC_SwapBoardRender();"), 2)
        self.assertEqual(go.count("BOTC_BoardNavRender();"), 2)

    def test_click_checks_nav_feedback_before_swap_button(self) -> None:
        text = clean_body("BOTC_ClickDo")
        nav_guard = text.index("BOTC_BoardStartNavBlocked(p, c)")
        swap_button = text.index("if (c == g_chgBtn)")
        self.assertLess(nav_guard, swap_button)

    def test_click_pick_list_cannot_handover_after_start(self) -> None:
        text = clean_body("BOTC_ClickDo")
        row = text.index("if (c == g_swapPickRow[q])")
        guard = text.index("BOTC_BoardStartLocked()")
        plus = text.index("BOTC_TellerHandover", row)
        # 守卫必须在选人行内部、交接调用之前，不能挡在说书人所有点击的总入口上。
        self.assertGreater(guard, row)
        self.assertLess(guard, plus)

    def test_swap_entries_use_lock_guard(self) -> None:
        for name in ("BOTC_SwapApply", "BOTC_SwapAnswer"):
            text = clean_body(name)
            self.assertIn("BOTC_BoardStartLocked()", text, name)
            self.assertIn("BOTC_SwapRejectAll(", text, name)

    def test_handover_itself_refuses_after_official_start(self) -> None:
        text = clean_body("BOTC_TellerHandover")
        guard = text.index("if (g_started || g_phase != 0)")
        seat_check = text.index("if (seat < 2 || seat > 13)")
        self.assertLess(guard, seat_check)

    def test_automatic_handover_only_before_start(self) -> None:
        text = clean_body("BOTC_TellerLeftHandover")
        guard = text.index("if (!g_started)")
        handover = text.index("BOTC_TellerHandover(best, seat)")
        self.assertLess(guard, handover)


if __name__ == "__main__":
    unittest.main()
