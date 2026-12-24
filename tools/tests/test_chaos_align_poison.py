"""混沌（121）：阵营变化后按当前阵营重算中毒。

2026-12-24 用户口径（角色页【角色简介】原文）：
    「在效果期间，如果玩家转变为了善良阵营，就会立即中毒。如果玩家转变为了邪恶阵营，
      就会立即解除中毒。（旅行者除外，本图没有旅行者）」

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_SeatIsPoisoned 函数体。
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
CARRIER = 2        # 效果开始时被标记的座位（现在可以已经转邪）
GOOD_SEAT = 3
EVIL_SEAT = 4
CHAOS_POISON = 138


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


class ChaosHarness:
    def __init__(self, aligns: dict[int, int]) -> None:
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        self.tokens.set(tok(CARRIER, CHAOS_POISON), True)
        self.aligns = aligns
        self.scope = {
            "g_teller": TELLER,
            "g_tokOn": self.tokens,
        }
        self.funcs = {
            "BOTC_AtheistImpairImmune": lambda q: False,
            "BOTC_SeatIsPoisonedOther": lambda q: False,
            "BOTC_SeatAlign": lambda q: self.aligns.get(q, 2),
            "BOTC_LleechPoisonOn": lambda: False,
            "BOTC_MonkSafe": lambda q: False,
            "BOTC_SeatRealRole": lambda q: 0,
        }

    def poisoned(self, body: str, seat: int) -> bool:
        return bool(run_function_body(body, self.scope, self.funcs, ["q"], [seat]))


class ChaosAlignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_SeatIsPoisoned")

    def test_good_player_is_poisoned(self) -> None:
        harness = ChaosHarness({GOOD_SEAT: 0})
        self.assertTrue(harness.poisoned(self.body, GOOD_SEAT))

    def test_evil_player_is_not_poisoned(self) -> None:
        # 阵营发生变化 → 立即解除中毒：即使他身上还带着效果开始时打的 138。
        harness = ChaosHarness({CARRIER: 1, EVIL_SEAT: 1})
        self.assertFalse(harness.poisoned(self.body, CARRIER))
        self.assertFalse(harness.poisoned(self.body, EVIL_SEAT))

    def test_player_who_becomes_good_is_poisoned(self) -> None:
        # 效果仍在（场上还有人带 138），后来转为善良的玩家立即中毒。
        harness = ChaosHarness({GOOD_SEAT: 0})
        self.assertTrue(harness.poisoned(self.body, GOOD_SEAT))

    def test_effect_over_after_all_tokens_removed(self) -> None:
        harness = ChaosHarness({GOOD_SEAT: 0})
        harness.tokens.set(tok(CARRIER, CHAOS_POISON), False)
        self.assertFalse(harness.poisoned(self.body, GOOD_SEAT))

    def test_teller_row_is_never_poisoned_by_chaos(self) -> None:
        harness = ChaosHarness({})
        self.assertFalse(harness.poisoned(self.body, TELLER))


class ChaosAlignStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = code_body(cls.source, "BOTC_SeatIsPoisoned")
        cls.other = code_body(cls.source, "BOTC_SeatIsPoisonedOther")

    def test_chaos_branch_checks_alignment(self) -> None:
        self.assertIn("BOTC_SeatAlign(q) == 0", self.body)

    def test_chaos_token_not_in_unconditional_branch(self) -> None:
        # 138 不再和 80 / 81 一起无条件返回，否则邪恶玩家无法解除中毒。
        self.assertNotIn("+ 81] || g_tokOn[(((g_teller * 14) + q) * 256) + 138]", self.other)


if __name__ == "__main__":
    unittest.main()
