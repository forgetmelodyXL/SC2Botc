"""戏子（改）（169）：本人死亡不解除「全体善良醉酒」，只有离场才移除。

2026-12-24 用户口径（角色页原文）：
    · 【角色能力】「其他善良玩家醉酒（旅行者除外），你们互相认识且无法转变阵营，
      对调胜负结果，即使你失去能力。」
    · 【角色简介】「除旅行者和戏子（改）以外的善良玩家都会在整局游戏中醉酒」
    · 【提示标记 · 善良醉酒】「在为首个夜晚做准备时放置给善良玩家；戏子（改）离场时移除。」
    -> 死亡（仍留在游戏里）不撤 217；中途退出（离场）才撤。

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_ActorSync 函数体。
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

TELLER = 1
ACTOR = 4
GOOD_A = 2
GOOD_B = 3
GOOD_C = 5
DRUNK_TOKEN = 217


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def strip_comments(source: str) -> str:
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
    start, end = function_span(source, name)
    return strip_comments(source)[start:end]


def tok(seat: int, token: int) -> int:
    return ((TELLER * 14) + seat) * 256 + token


class ActorHarness:
    def __init__(self, dead: bool = True, left: bool = False) -> None:
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        seat_on = Array(14, "g_seatOn")
        for seat in (GOOD_A, GOOD_B, ACTOR, GOOD_C):
            seat_on.set(seat, True)
        self.scope = {
            "g_teller": TELLER,
            "g_tokOn": self.tokens,
            "g_seatOn": seat_on,
            "g_deadShown": Array(14, "g_deadShown"),
        }
        self.scope["g_deadShown"].set(ACTOR, dead)
        self.funcs = {
            # 【毕业考试（18）· 不自动分配 token】BOTC_ActorSync 现在先问板号（板 18 直接返回），
            #   这里按「其它剧本」跑，保持原有醉酒 token 口径。
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_HasAbility": lambda q, r: q == ACTOR and r == 169,
            "BOTC_TargetLeft": lambda q: left and q == ACTOR,
            "BOTC_SeatDead": lambda q: dead and q == ACTOR,
            "BOTC_SeatAlign": lambda q: 0,
            "BOTC_ActorDrunkImmune": lambda q: 0,
            "BOTC_GrimRender": lambda ob: None,
        }

    def run(self, body: str) -> None:
        run_function_body(body, self.scope, self.funcs)


class ActorDeathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_ActorSync")

    def test_dead_actor_keeps_good_players_drunk(self) -> None:
        harness = ActorHarness(dead=True, left=False)
        harness.run(self.body)
        for seat in (GOOD_A, GOOD_B, GOOD_C):
            self.assertTrue(harness.tokens.get(tok(seat, DRUNK_TOKEN)), seat)
        self.assertFalse(harness.tokens.get(tok(ACTOR, DRUNK_TOKEN)))

    def test_left_actor_removes_drunk(self) -> None:
        harness = ActorHarness(dead=False, left=True)
        harness.run(self.body)
        for seat in (GOOD_A, GOOD_B, ACTOR, GOOD_C):
            self.assertFalse(harness.tokens.get(tok(seat, DRUNK_TOKEN)), seat)

    def test_absent_actor_removes_drunk(self) -> None:
        harness = ActorHarness(dead=False, left=False)
        harness.scope["g_seatOn"].set(ACTOR, False)
        harness.run(self.body)
        self.assertFalse(harness.tokens.get(tok(GOOD_A, DRUNK_TOKEN)))


class ActorDeathStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_ActorSync")

    def test_actor_lookup_no_longer_requires_alive(self) -> None:
        self.assertIn("if (BOTC_HasAbility(q, 169)) {", self.body)
        self.assertNotIn("!BOTC_SeatDead(q) && BOTC_HasAbility(q, 169)", self.body)

    def test_actor_lookup_excludes_left_players(self) -> None:
        self.assertIn("BOTC_TargetLeft(q)", self.body)


if __name__ == "__main__":
    unittest.main()
