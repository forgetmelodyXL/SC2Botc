"""「最后一推」提醒只走私聊说书人（2026-12-26）回归。

口径：
  * 触发条件原样保留 —— 天亮结算后按 `BOTC_AliveCountForFinalPush()` 数公开存活，
    4 人与 3 人各提醒一次（`g_finalPushDone` 记阶段），当夜排队复活的玩家仍按活人算；
  * 投递渠道只剩私聊说书人：不再 `BOTC_PubAnnounce`（公聊 + 全场字幕），
    也不再 `BOTC_NoticeKeep` / `UIDisplayMessage`；
  * 文案带判定时点的「真实存活 / 总人数」，不再出现「邪恶阵营可能获胜」这类结论。

行为用例用 galaxy_lite 直接执行脚本里的真实函数体（提醒 + 两个计数函数），
公聊 / 字幕与旧文案用源码结构断言。
"""

from __future__ import annotations

import re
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
SEAT_SLOTS = 14
TOKEN_SLOTS = 256
REVIVE_TOKENS = (42, 43, 113)

SCRIPT_TEXT = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(SCRIPT_TEXT)

# 旧提醒里被删掉的原话（任何一句再出现都算回退）
REMOVED_WORDINGS = (
    "本日若不能找出并处决恶魔",
    "邪恶阵营有可能获胜",
    "邪恶阵营极大概率获胜",
    "邪恶阵营有可能获得胜利",
    "邪恶阵营极大概率获得胜利",
    "这个白天如果找不出恶魔并处决",
)


def function_body(name: str) -> str:
    """函数体原文（保留字符串与中文文案、去掉注释），给 galaxy_lite 执行用。"""
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            continue
        return strip_fixed_literals(strip_comments(SCRIPT_TEXT[opening + 1 : closing]))
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body_code(name: str) -> str:
    """函数体（字符串被遮成空白），给「不许调公聊」这类结构断言用。"""
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            continue
        return CLEAN[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_fixed_literals(text: str) -> str:
    """galaxy_lite 不认 `60.0` 这类定点字面量：只把整数值的定点数写成整数。"""
    return re.sub(r"(?<![\w.])(\d+)\.0(?![\d])", r"\1", text)


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释，保留字符串内容（galaxy_lite 不认注释）。"""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        char = text[i]
        nxt = text[i + 1] if i + 1 < n else "\0"
        if in_string:
            out.append(char)
            if char == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and nxt == "/":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


class _Env:
    """最后一推提醒用到的全局状态 + 桩函数（计数函数跑脚本真实实现）。"""

    def __init__(self) -> None:
        self.pms: list[tuple[int, str]] = []
        self.dead: set[int] = set()
        self.scope = {
            "g_teller": TELLER,
            "g_finalPushDone": 0,
            "g_seatOn": Array(SEAT_SLOTS, "g_seatOn"),
            "g_tokOn": Array(SEAT_SLOTS * SEAT_SLOTS * TOKEN_SLOTS, "g_tokOn"),
        }
        self.table: dict = {}
        self.table = {
            "BOTC_AliveCountForFinalPush": lambda: run_function_body(
                function_body("BOTC_AliveCountForFinalPush"), self.scope, self.table
            ),
            "BOTC_SeatCountForFinalPush": lambda: run_function_body(
                function_body("BOTC_SeatCountForFinalPush"), self.scope, self.table
            ),
            "BOTC_PublicDead": lambda q: q in self.dead,
            "IntToString": lambda n: str(n),
            "BOTC_PmStore": lambda p, s: self.pms.append((p, s)),
        }

    def seat(self, q: int, dead: bool = False) -> None:
        self.scope["g_seatOn"].set(q, True)
        if dead:
            self.dead.add(q)

    def revive_token(self, q: int) -> None:
        """挂上 42 / 43 / 113 这种「当夜排队复活」的 token（红叉还没撤）。"""
        self.scope["g_tokOn"].set(((TELLER * SEAT_SLOTS) + q) * TOKEN_SLOTS + REVIVE_TOKENS[0], True)

    def remind(self):
        return run_function_body(
            function_body("BOTC_FinalPushRemind"), self.scope, self.table
        )


def fill_board(env: _Env, total: int, dead: tuple = ()) -> None:
    """坐满 total 个玩家（座位 2 起），dead 里的座位打红叉。"""
    for index in range(total):
        env.seat(2 + index, dead=(2 + index) in dead)


class FinalPushChannelTests(unittest.TestCase):
    """渠道与文案：只留私聊，公聊 / 字幕 / 旧结论全部删干净。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.remind_code = function_body_code("BOTC_FinalPushRemind")
        cls.night_go_code = function_body_code("BOTC_NightGo")

    def test_reminder_never_touches_public_channels(self) -> None:
        self.assertNotIn("BOTC_PubAnnounce", self.remind_code)
        self.assertNotIn("BOTC_PubAnnouncePlain", self.remind_code)
        self.assertNotIn("BOTC_PubLineRaw", self.remind_code)
        self.assertNotIn("BOTC_NoticeKeep", self.remind_code)
        self.assertNotIn("BOTC_Notice(", self.remind_code)
        self.assertNotIn("UIDisplayMessage", self.remind_code, "字幕 / 提示条都不该再出现这条提醒")
        self.assertNotIn("c_messageAreaSubtitle", self.remind_code)

    def test_reminder_is_delivered_by_private_message(self) -> None:
        self.assertIn("BOTC_PmStore(g_teller,", self.remind_code, "提醒只能走私聊说书人")

    def test_day_transition_no_longer_announces_publicly(self) -> None:
        self.assertIn("BOTC_FinalPushRemind();", self.night_go_code)
        self.assertNotIn('BOTC_PubAnnounce("【最后一推】', SCRIPT_TEXT)

    def test_old_wording_removed(self) -> None:
        for wording in REMOVED_WORDINGS:
            self.assertNotIn(wording, SCRIPT_TEXT, f"旧文案没有删干净：{wording}")

    def test_message_keeps_required_sentence(self) -> None:
        self.assertIn("可能为最后一推", SCRIPT_TEXT)
        self.assertIn("建议适当延长本日的公聊时间", SCRIPT_TEXT)
        self.assertIn("当前场上存活 ", SCRIPT_TEXT)
        self.assertIn('"/" + IntToString(BOTC_SeatCountForFinalPush())', SCRIPT_TEXT)

    def test_trigger_condition_unchanged(self) -> None:
        self.assertIn("alive = BOTC_AliveCountForFinalPush();", self.remind_code)
        self.assertIn("g_finalPushDone = 1;", self.remind_code)
        self.assertIn("g_finalPushDone = 2;", self.remind_code)
        self.assertIn("if (alive == 4 && g_finalPushDone < 1)", self.remind_code)
        self.assertIn("else if (alive == 3)", self.remind_code)


class FinalPushBehaviourTests(unittest.TestCase):
    """跑真实函数体：人数取判定时点的真实存活，同一触发点每局只发一次。"""

    def test_four_alive_reports_real_alive_and_total(self) -> None:
        env = _Env()
        fill_board(env, 6, dead=(6, 7))
        env.remind()
        self.assertEqual(len(env.pms), 1)
        player, text = env.pms[0]
        self.assertEqual(player, TELLER, "私聊必须发给当前说书人")
        self.assertIn("当前场上存活 4/6 人", text)
        self.assertIn("可能为最后一推", text)
        self.assertIn("建议适当延长本日的公聊时间", text)
        self.assertNotIn("邪恶", text)

    def test_three_alive_reports_real_alive_and_total(self) -> None:
        env = _Env()
        fill_board(env, 5, dead=(5, 6))
        env.remind()
        self.assertEqual(len(env.pms), 1)
        self.assertIn("当前场上存活 3/5 人", env.pms[0][1])

    def test_same_trigger_point_is_not_repeated(self) -> None:
        env = _Env()
        fill_board(env, 6, dead=(6, 7))
        env.remind()
        env.remind()
        env.remind()
        self.assertEqual(len(env.pms), 1, "同一触发点只提醒一次，不许刷屏")

    def test_four_then_three_reminds_once_each(self) -> None:
        env = _Env()
        fill_board(env, 6)
        for q in (6, 7):
            env.seat(q, dead=True)
        env.remind()                       # 4 人：第一次
        env.dead.add(5)                    # 再死一个 → 3 人
        env.remind()                       # 3 人：第二次
        env.remind()                       # 仍是 3 人：不重复
        self.assertEqual(len(env.pms), 2)
        self.assertIn("当前场上存活 4/6 人", env.pms[0][1])
        self.assertIn("当前场上存活 3/6 人", env.pms[1][1])

    def test_jump_from_five_to_three_still_reminds(self) -> None:
        env = _Env()
        fill_board(env, 6, dead=(5,))
        env.remind()                       # 5 人：不触发
        self.assertEqual(env.pms, [])
        env.dead.add(6)                    # 直接掉到 3 人
        env.dead.add(7)
        env.remind()
        self.assertEqual(len(env.pms), 1)
        self.assertIn("当前场上存活 3/6 人", env.pms[0][1])

    def test_pending_revive_counts_as_alive(self) -> None:
        """触发条件保持不变：当夜排队复活的玩家（红叉未撤）仍算活人，不误报最后一推。"""
        env = _Env()
        fill_board(env, 6, dead=(4, 5, 6))
        env.revive_token(4)
        env.revive_token(5)
        env.remind()                       # 公开红叉 3 个，但 2 人当夜复活 → 实际 5 人，不触发
        self.assertEqual(env.pms, [])
        env.dead.add(7)                    # 再死一个 → 实际 4 人
        env.remind()
        self.assertEqual(len(env.pms), 1)
        self.assertIn("当前场上存活 4/6 人", env.pms[0][1])


if __name__ == "__main__":
    unittest.main()
