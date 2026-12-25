"""《毕业考试》（板 18）进入剧本三条提示回归（2026-12-25）。

用户口径：
    · 称号获取 / 胜负手动宣布 / 本剧本纯手动 三条提示改到「进入剧本」（选中板 18、进入配板 / 准备
      阶段，取名结束或跳过取名那一刻）立刻私聊说书人各发一次；正式入夜不再补发，避免同一条出现两次；
    · 一局内不重复，重开 / 重新进入剧本可以再发一次；
    · 三条都只走说书人私聊，不进公聊、不进字幕；
    · 非 18 剧本完全不受影响（一条都不发，选板页也不再弹称号提示）。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
进入剧本 / 入夜这类大函数用结构断言。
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

HINT_FUNC = "BOTC_GraduationIntroHints"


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


def executable_body(name: str) -> str:
    """函数体去掉注释但保留字符串，交给 galaxy_lite 解析执行。"""
    text = body(name)
    out = []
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


def run_body(name: str, scope: dict, funcs: dict, params=None, args=()):
    return run_function_body(executable_body(name), scope, funcs, params, args)


def collecting_funcs(sent: list, board_18: bool = True) -> dict:
    return {
        "BOTC_BoardManualOnly": lambda: board_18,
        "BOTC_PmStore": lambda p, text: sent.append((p, text)),
        "BOTC_PubAnnounce": lambda text: sent.append(("PUBLIC", text)),
        "BOTC_BigNotice": lambda text: sent.append(("SUBTITLE", text)),
        "BOTC_Notice": lambda p, text: sent.append(("NOTICE", text)),
    }


class IntroHintTests(unittest.TestCase):
    """进入剧本那一刻三条提示都发、且只发一次。"""

    def test_three_hints_sent_once_to_teller(self) -> None:
        sent: list = []
        scope = {"g_teller": 1, "g_gradIntroHinted": False}
        funcs = collecting_funcs(sent)
        run_body(HINT_FUNC, scope, funcs)
        run_body(HINT_FUNC, scope, funcs)
        run_body(HINT_FUNC, scope, funcs)
        self.assertEqual(len(sent), 3, sent)
        self.assertEqual([p for p, _ in sent], [1, 1, 1])
        joined = "\n".join(text for _, text in sent)
        self.assertIn("【称号·完美毕业】本剧本可争取称号", joined)
        self.assertIn("胜负必须由你手动宣布", joined)
        self.assertIn("纯手动说书", joined)
        self.assertIn("发起私聊", joined)

    def test_three_topics_are_separate_messages(self) -> None:
        sent: list = []
        run_body(HINT_FUNC, {"g_teller": 1, "g_gradIntroHinted": False}, collecting_funcs(sent))
        topics = {"称号": 0, "胜负": 0, "纯手动": 0}
        for _, text in sent:
            if "称号·完美毕业" in text:
                topics["称号"] += 1
            if "胜负必须由你手动宣布" in text:
                topics["胜负"] += 1
            if "纯手动说书" in text:
                topics["纯手动"] += 1
        self.assertEqual(topics, {"称号": 1, "胜负": 1, "纯手动": 1}, sent)

    def test_private_chat_only(self) -> None:
        text = body(HINT_FUNC)
        self.assertIn("BOTC_PmStore(g_teller", text)
        for other in ("BOTC_PubAnnounce", "BOTC_BigNotice", "UIDisplayMessage", "BOTC_Notice(", "BOTC_NoticeKeep"):
            self.assertNotIn(other, text, other)

    def test_entering_script_before_game_start(self) -> None:
        # 进入剧本（配板 / 准备阶段）就要发，不能等 g_started（正式开局）或入夜
        text = body(HINT_FUNC)
        self.assertNotIn("g_started", text)
        self.assertNotIn("g_isNight", text)
        self.assertNotIn("g_nightNum", text)


class TimingTests(unittest.TestCase):
    """触发点：进入剧本发一次；入夜不补发；重开可再发。"""

    def test_called_from_entering_script(self) -> None:
        enter = body("BOTC_EnterScript")
        self.assertIn(HINT_FUNC + "();", enter)
        # 必须排在清空聊天之后，否则刚发的提示会被清掉
        self.assertLess(enter.index("BOTC_ClearAllLogs();"), enter.index(HINT_FUNC + "();"))

    def test_both_entry_paths_use_enter_script(self) -> None:
        # 取名结束与跳过取名（随机名 / 星际名）都走 BOTC_EnterScript，两条路都能收到
        self.assertIn("BOTC_EnterScript(", body("BOTC_IntroFinish"))
        self.assertIn("BOTC_EnterScript(", body("BOTC_QuickStart"))

    def test_no_resend_at_first_night(self) -> None:
        self.assertNotIn(HINT_FUNC + "();", body("BOTC_GameStartGo"))
        self.assertNotIn(HINT_FUNC + "();", body("BOTC_NightGo"))
        # 旧的入夜一次性函数已整块删除，不会留两套入口
        self.assertNotIn("BOTC_ManualWinHintOnce", RAW)

    def test_reentry_can_send_again(self) -> None:
        sent: list = []
        scope = {"g_teller": 1, "g_gradIntroHinted": False}
        funcs = collecting_funcs(sent)
        run_body(HINT_FUNC, scope, funcs)
        self.assertEqual(len(sent), 3, sent)
        # 一局内重复调用不再发
        run_body(HINT_FUNC, scope, funcs)
        self.assertEqual(len(sent), 3, sent)
        # 重开 / 重新进入剧本：BOTC_BoardOpen 把标记清回假 → 再发一次
        scope["g_gradIntroHinted"] = False
        run_body(HINT_FUNC, scope, funcs)
        self.assertEqual(len(sent), 6, sent)

    def test_flag_reset_points(self) -> None:
        for name in ("BOTC_BoardOpen", "BOTC_ResetGameVars", "BOTC_GrimInitData"):
            self.assertIn("g_gradIntroHinted = false;", body(name), name)


class OtherBoardTests(unittest.TestCase):
    """非 18 剧本完全不受影响。"""

    def test_silent_on_other_boards(self) -> None:
        for board in (1, 2, 7, 13, 17, 19, 20, 21, 101):
            sent: list = []
            run_body(
                HINT_FUNC,
                {"g_teller": 1, "g_gradIntroHinted": False},
                {
                    "BOTC_BoardManualOnly": lambda: False,
                    "BOTC_PmStore": lambda p, text: sent.append((p, text)),
                },
            )
            self.assertEqual(sent, [], board)

    def test_board_select_no_longer_holds_title_hint(self) -> None:
        # 称号获取提示已从「选中板子的本地提示」移进进入剧本的三条私聊，不能两处都发
        select = body("BOTC_BoardSelect")
        self.assertNotIn("本剧本可争取称号", select)
        self.assertNotIn("BOTC_Notice(g_teller", select)

    def test_board_18_gate_is_shared_switch(self) -> None:
        self.assertIn("if (!BOTC_BoardManualOnly()) {", body(HINT_FUNC))
        self.assertIn("return (g_board == 18);", body("BOTC_BoardManualOnly"))

    def test_other_boards_still_settle_automatically(self) -> None:
        show_win = body("BOTC_ShowWin")
        self.assertIn("if (BOTC_BoardManualOnly() && !g_manualWin) {", show_win)


if __name__ == "__main__":
    unittest.main()
