"""处决后【进入夜晚】5 秒锁定回归（2026-12-25）。

用户口径：
1. 说书人用【处决】真正发起一次处决之后，【进入夜晚】强制锁 5 秒，
   不管这次处决是否成功、目标最后有没有死亡；
2. 计时从点击那一刻起算；锁定期内点【进入夜晚】不执行，只提示剩余秒数；
3. 被「每日限处决一次」挡下的点击（当天已经处决过、本次不生效）不触发锁定；
4. 换局、重开、退出到剧本选择要清掉锁定，不能带到下一局；
5. 复用现有「0.5 秒一拍 + 点击只提示」的冷却写法，不另造计时器。

行为用例执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
点击接线、门禁顺序与重置点用源码位置锁定。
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
    """只去注释、保留字符串字面量（提示文本要原样读到）。"""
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


def run(name: str, scope: dict, funcs: dict, params=None, args=()):
    return run_function_body(strip_comments(body(name)), scope, funcs, params, args)


def lock_sec(ticks: int) -> int:
    return int(run("BOTC_ExecNightLockSec", {"g_execNightLock": ticks}, {}))


class LockTimerTests(unittest.TestCase):
    """计时 / 取整 / 清零三个小函数。"""

    def test_arm_starts_ten_ticks(self) -> None:
        scope = {"g_execNightLock": 0}
        run("BOTC_ExecNightLockArm", scope, {})
        self.assertEqual(scope["g_execNightLock"], 10, "10 拍 × 0.5 秒 = 5 秒")

    def test_reset_clears(self) -> None:
        scope = {"g_execNightLock": 7}
        run("BOTC_ExecNightLockReset", scope, {})
        self.assertEqual(scope["g_execNightLock"], 0)

    def test_remaining_seconds_round_up(self) -> None:
        self.assertEqual(lock_sec(10), 5)
        self.assertEqual(lock_sec(9), 5)
        self.assertEqual(lock_sec(8), 4)
        self.assertEqual(lock_sec(2), 1)
        self.assertEqual(lock_sec(1), 1)
        self.assertEqual(lock_sec(0), 0)


class NightClickBlockedTests(unittest.TestCase):
    """锁定期点【进入夜晚】：不执行切换，只提示剩余秒数。"""

    def gate_snippet(self) -> str:
        """从 BOTC_NightPending 里原样截出锁定门禁块（整函数含 1.0 浮点，解释器不解析整段）。"""
        text = strip_comments(body("BOTC_NightPending"))
        start = text.index("if (g_execNightLock > 0) {")
        end = matching_brace(text, text.index("{", start))
        self.assertGreater(end, start)
        return text[start:end + 1]

    def click(self, lock: int) -> tuple[list, list]:
        notices: list[tuple[int, str]] = []
        timer_calls: list[tuple] = []
        scope = {"g_execNightLock": lock, "g_teller": 2}
        funcs = {
            "BOTC_ExecNightLockSec": lambda: lock_sec(scope["g_execNightLock"]),
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
            "IntToString": lambda value: str(value),
            "TimerStart": lambda *args: timer_calls.append(args),
        }
        run_function_body(self.gate_snippet(), scope, funcs)
        return notices, timer_calls

    def test_locked_click_only_reports_remaining_seconds(self) -> None:
        notices, timer_calls = self.click(10)
        self.assertEqual(timer_calls, [], "锁定期内不得启动 5 秒入夜倒计时")
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 2)
        self.assertIn("处决后锁定", notices[0][1])
        self.assertIn("还需 5 秒", notices[0][1])

    def test_partial_lock_reports_ceil_seconds(self) -> None:
        notices, _ = self.click(3)
        self.assertIn("还需 2 秒", notices[0][1])

    def test_last_tick_reports_one_second(self) -> None:
        notices, _ = self.click(1)
        self.assertIn("还需 1 秒", notices[0][1])


class TickUnlockTests(unittest.TestCase):
    """BOTC_Tick_Func 里那段 0.5 秒一拍的递减与解锁提示。"""

    def snippet(self) -> str:
        text = strip_comments(body("BOTC_Tick_Func"))
        start = text.index("if (g_execNightLock > 0) {")
        end = matching_brace(text, text.index("{", start))
        self.assertGreater(end, start)
        return text[start:end + 1]

    def test_counts_down_without_notice(self) -> None:
        notices: list[tuple[int, str]] = []
        scope = {"g_execNightLock": 4, "g_teller": 2, "g_gameOver": False, "g_isNight": False}
        run_function_body(
            self.snippet(),
            scope,
            {"BOTC_Notice": lambda p, s: notices.append((p, s))},
        )
        self.assertEqual(scope["g_execNightLock"], 3)
        self.assertEqual(notices, [])

    def test_reaching_zero_announces_unlock(self) -> None:
        notices: list[tuple[int, str]] = []
        scope = {"g_execNightLock": 1, "g_teller": 2, "g_gameOver": False, "g_isNight": False}
        run_function_body(
            self.snippet(),
            scope,
            {"BOTC_Notice": lambda p, s: notices.append((p, s))},
        )
        self.assertEqual(scope["g_execNightLock"], 0)
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 2)
        self.assertIn("已解除", notices[0][1])
        self.assertIn("进入夜晚", notices[0][1])

    def test_unlock_is_silent_after_game_over(self) -> None:
        notices: list[tuple[int, str]] = []
        scope = {"g_execNightLock": 1, "g_teller": 2, "g_gameOver": True, "g_isNight": False}
        run_function_body(
            self.snippet(),
            scope,
            {"BOTC_Notice": lambda p, s: notices.append((p, s))},
        )
        self.assertEqual(scope["g_execNightLock"], 0)
        self.assertEqual(notices, [])


class ExecButtonWiringTests(unittest.TestCase):
    """只有【处决】按钮真正发起处决时才上锁；被每日名额挡下的点击不锁。"""

    def test_both_exec_seat_branches_arm_lock(self) -> None:
        text = clean_body("BOTC_ClickDo")
        self.assertEqual(text.count("BOTC_ExecNightLockArm();"), 2, "说书人那一格 + 玩家座位两条路径都要锁")

    def test_daily_limit_block_does_not_arm(self) -> None:
        text = clean_body("BOTC_ClickDo")
        guard = text.index("if (g_seatOn[q] && !g_execUsedToday)")
        arm = text.index("BOTC_ExecNightLockArm();", guard)
        exec_call = text.index("BOTC_ExecToggleAt(q, -1);", guard)
        self.assertLess(guard, arm)
        self.assertLess(arm, exec_call)

    def test_non_button_execution_paths_do_not_lock(self) -> None:
        self.assertNotIn("BOTC_ExecNightLockArm", clean_body("BOTC_ExecToggleAt"))
        self.assertNotIn("BOTC_ExecNightLockArm", clean_body("BOTC_VizierAskAnswer"))
        self.assertNotIn("BOTC_ExecNightLockArm", clean_body("BOTC_VirginKill"))


class NightGatePlacementTests(unittest.TestCase):
    """门禁落在 BOTC_NightPending 内，覆盖所有【进入夜晚】点击入口。"""

    def test_gate_precedes_night_pending_flag(self) -> None:
        text = clean_body("BOTC_NightPending")
        gate = text.index("if (g_execNightLock > 0)")
        flag = text.index("g_nightPend = true;")
        self.assertLess(gate, flag)

    def test_gate_only_covers_day_to_night(self) -> None:
        toggle = clean_body("BOTC_NightToggle")
        night_go = toggle.index("BOTC_NightGo();")
        pending = toggle.index("BOTC_NightPending();")
        self.assertLess(night_go, pending, "夜里→白天（进入白天）不走锁定")
        self.assertNotIn("g_execNightLock", toggle)

    def test_both_night_buttons_route_through_toggle(self) -> None:
        self.assertEqual(clean_body("BOTC_ClickDo").count("BOTC_NightToggle();"), 2)


class ResetWiringTests(unittest.TestCase):
    """换局 / 重开 / 退出到剧本选择清掉锁定。"""

    def test_reset_game_vars_clears_lock(self) -> None:
        self.assertIn("BOTC_ExecNightLockReset();", clean_body("BOTC_ResetGameVars"))

    def test_back_to_board_selection_clears_lock(self) -> None:
        text = clean_body("BOTC_BoardOpen")
        self.assertIn("BOTC_ExecNightLockReset();", text)
        self.assertLess(text.index("g_boardOpen = true;"), text.index("BOTC_ExecNightLockReset();"))

    def test_game_start_cancel_goes_through_reset_game_vars(self) -> None:
        self.assertIn("BOTC_ResetGameVars();", clean_body("BOTC_GameStartCancel"))


if __name__ == "__main__":
    unittest.main()
