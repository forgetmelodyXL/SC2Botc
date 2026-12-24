"""管家（13）投票口径：主人没投票 / 撤票时，管家的票仍然有效。

2026-12-24 用户口径（角色页原文）：
    · 【规则细节】「即使管家作弊投票，他的票也仍然会被统计并且有效。」
    · 【运作方式】「如果管家不小心进行了违规投票，仍统计管家的票。」
    · 【规则细节】「即使管家的投票被说书人统计后主人在自己的票被统计之前又把手放下，
      管家的票依然会被计算且不算作弊。」
    · 相克 · 街头风琴手：「管家可以自由举手投票，但只在他的主人投票时他的票才会被统计。」
      -> 闭眼投票那一份仍由 BOTC_ButlerVoteCounts 处理，本用例不改。

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_VoteSet 函数体。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BUTLER = 13
MASTER = 5
OTHER = 7


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def strip_comments(source: str) -> str:
    """只把注释替换成空格，保留字符串字面量（长度与原文一致）。"""
    chars = list(source)
    in_line = False
    in_block = False
    in_string = False
    escaped = False
    i = 0
    while i < len(source):
        char = source[i]
        following = source[i + 1] if i + 1 < len(source) else "\0"
        if in_line:
            if char in "\r\n":
                in_line = False
            else:
                chars[i] = " "
            i += 1
            continue
        if in_block:
            if char == "*" and following == "/":
                chars[i] = " "
                chars[i + 1] = " "
                in_block = False
                i += 2
            else:
                if char not in "\r\n":
                    chars[i] = " "
                i += 1
            continue
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == "/" and following == "/":
            chars[i] = " "
            chars[i + 1] = " "
            in_line = True
            i += 2
            continue
        if char == "/" and following == "*":
            chars[i] = " "
            chars[i + 1] = " "
            in_block = True
            i += 2
            continue
        if char == '"':
            in_string = True
        i += 1
    return "".join(chars)


def function_span(source: str, name: str) -> tuple[int, int]:
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def code_body(source: str, name: str) -> str:
    """取函数体：去掉注释、保留字符串（供 galaxy_lite 执行带文案的函数）。"""
    start, end = function_span(source, name)
    return strip_comments(source)[start:end]


def raw_body(source: str, name: str) -> str:
    start, end = function_span(source, name)
    return source[start:end]


class ButlerVoteHarness:
    def __init__(self) -> None:
        self.vote = Array(14, "g_vote")
        self.was_dead = Array(14, "g_voteWasDead")
        self.dead_used = Array(14, "g_deadVoteUsed")
        self.notices: list[str] = []
        self.scope = {
            "g_vote": self.vote,
            "g_voteWasDead": self.was_dead,
            "g_deadVoteUsed": self.dead_used,
            "g_phase": 5,
            "g_cultOn": False,
            "g_butlerSeat": BUTLER,
            "g_butlerMaster": MASTER,
            "g_zealotWarnDay": -1,
            "g_dayNum": 2,
        }
        self.funcs = {
            "BOTC_SeatPid": lambda seat: seat,
            "BOTC_Notice": lambda p, s: self.notices.append(s),
            "BOTC_InfoSend": lambda p, s, tag: None,
            "BOTC_NomUI": lambda: None,
            "BOTC_AngelVoteBlocked": lambda p: False,
            "BOTC_BansheeDeadPower": lambda p: False,
            "BOTC_SeatRegDead": lambda p: False,
            "BOTC_OrganActive": lambda: False,
            "BOTC_SeatImpaired": lambda p: False,
            "BOTC_ZealotMustVote": lambda p: False,
            "BOTC_SeatTrueRole": lambda p: 0,
            "BOTC_RoleTeam": lambda r: 0,
            "BOTC_TokMarkRole": lambda r, t, s: None,
            "BOTC_NameStr": lambda p: f"{p}号",
        }

    def run(self, body: str, seat: int, value: int) -> None:
        run_function_body(body, self.scope, self.funcs, ["p", "v"], [seat, value])


class ButlerVoteCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_VoteSet")

    def test_vote_stays_when_master_has_not_voted(self) -> None:
        # 主人还没投，管家先投有罪票：票照记，不再强改成弃权。
        harness = ButlerVoteHarness()
        harness.vote.set(MASTER, 0)
        harness.run(self.body, BUTLER, 1)
        self.assertEqual(harness.vote.get(BUTLER), 1)
        self.assertTrue(any("仍然统计有效" in s for s in harness.notices))

    def test_vote_stays_when_master_voted_abstain(self) -> None:
        harness = ButlerVoteHarness()
        harness.vote.set(MASTER, 2)
        harness.run(self.body, BUTLER, 1)
        self.assertEqual(harness.vote.get(BUTLER), 1)

    def test_master_abstaining_does_not_clear_butler_vote(self) -> None:
        # 管家先投有罪票，主人随后改投弃权：管家的票不被收回。
        harness = ButlerVoteHarness()
        harness.vote.set(BUTLER, 1)
        harness.run(self.body, MASTER, 2)
        self.assertEqual(harness.vote.get(BUTLER), 1)
        self.assertEqual(harness.vote.get(MASTER), 2)

    def test_master_voting_yes_keeps_butler_vote(self) -> None:
        harness = ButlerVoteHarness()
        harness.vote.set(MASTER, 1)
        harness.run(self.body, BUTLER, 1)
        self.assertEqual(harness.vote.get(BUTLER), 1)

    def test_unrelated_seat_is_untouched(self) -> None:
        harness = ButlerVoteHarness()
        harness.vote.set(MASTER, 0)
        harness.run(self.body, OTHER, 1)
        self.assertEqual(harness.vote.get(OTHER), 1)
        self.assertEqual(harness.vote.get(BUTLER), 0)


class ButlerVoteStructureTests(unittest.TestCase):
    """防止 BOTC_VoteSet 又把管家的票改回弃权。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()

    def test_no_forced_abstain_for_butler(self) -> None:
        body = code_body(self.source, "BOTC_VoteSet")
        self.assertNotIn("g_vote[p] = 2;", body)
        self.assertNotIn("g_vote[g_butlerSeat] = 2;", body)

    def test_night_notice_matches_page(self) -> None:
        self.assertIn("即使违规投票，票仍然会被统计", self.source)


if __name__ == "__main__":
    unittest.main()
