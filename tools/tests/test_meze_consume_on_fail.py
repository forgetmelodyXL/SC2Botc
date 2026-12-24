"""灵言师（85）：能力失效时当次即消耗，不再顺延到清醒的夜晚。

2026-12-24 用户口径（角色页原文）：
    · 【规则细节】「但如果一名玩家即将在夜里转为邪恶时灵言师醉酒中毒了，那么那名玩家会仍然
      保持善良阵营不变——灵言师会因此消耗他的能力的使用次数，并且无法在随后再让其他玩家
      转为邪恶阵营。」
    · 【提示标记 · 失去能力】放置条件「即使灵言师此时失去能力，只要满足他的能力本身的
      触发条件，就需要放置。」

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_MezeNightStep 函数体。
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
MEZE = 4
SAYER = 6
LOST_TOKEN = 104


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


class MezeHarness:
    def __init__(self, works: bool) -> None:
        word = Array(14, "g_mezeWord")
        word.set(MEZE, "西瓜")
        self.scope = {
            "g_teller": TELLER,
            "g_started": True,
            "g_isNight": True,
            "g_gameOver": False,
            "g_nightNum": 2,
            "g_mezeWord": word,
            "g_mezeSay": Array(14, "g_mezeSay"),
            "g_mezeSayNight": Array(14, "g_mezeSayNight"),
            "g_mezeDone": Array(14, "g_mezeDone"),
            "g_mezeUsed": Array(14, "g_mezeUsed"),
            "g_mezeAskSeat": 0,
            "g_mezeAskDlg": 1,
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
        }
        self.scope["g_mezeSay"].set(MEZE, SAYER)
        self.scope["g_mezeSayNight"].set(MEZE, 1)
        self.messages: list[str] = []
        self.opened: list[tuple[int, int]] = []
        self.funcs = {
            "StringLength": lambda s: len(s) if isinstance(s, str) else 0,
            "BOTC_NightOrder": lambda r: 34,
            "BOTC_MezeOwnerGone": lambda q: False,
            "BOTC_AbilityWorks": lambda q, r: works,
            "BOTC_MezeAskOpen": self.open_ask,
            "BOTC_PmStore": lambda p, s: self.messages.append(s),
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_NameStr": lambda q: f"{q}号",
        }

    def open_ask(self, seat: int, sayer: int) -> None:
        self.opened.append((seat, sayer))
        self.scope["g_mezeAskSeat"] = seat

    def run(self, body: str) -> bool:
        return bool(run_function_body(body, self.scope, self.funcs, ["best", "bestOrd"], [0, 0]))


class MezeConsumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_MezeNightStep")

    def test_impaired_consumes_word_and_marks_lost_ability(self) -> None:
        harness = MezeHarness(works=False)
        handled = harness.run(self.body)
        self.assertFalse(handled)
        self.assertEqual(harness.opened, [])
        self.assertEqual(harness.scope["g_mezeWord"].get(MEZE), "")
        self.assertTrue(harness.scope["g_mezeDone"].get(MEZE))
        self.assertTrue(harness.scope["g_mezeUsed"].get(MEZE))
        self.assertTrue(harness.scope["g_tokOn"].get(tok(MEZE, LOST_TOKEN)))
        self.assertTrue(any("能力已消耗" in s for s in harness.messages))

    def test_impaired_does_not_reschedule_to_next_night(self) -> None:
        harness = MezeHarness(works=False)
        harness.run(self.body)
        # 已消耗：下一夜不会再进入这个分支（done / word 都已清空）。
        second = harness.run(self.body)
        self.assertFalse(second)
        self.assertEqual(harness.opened, [])

    def test_healthy_opens_the_confirmation_dialog(self) -> None:
        harness = MezeHarness(works=True)
        handled = harness.run(self.body)
        self.assertTrue(handled)
        self.assertEqual(harness.opened, [(MEZE, SAYER)])
        self.assertFalse(harness.scope["g_mezeDone"].get(MEZE))
        self.assertFalse(harness.scope["g_tokOn"].get(tok(MEZE, LOST_TOKEN)))


class MezeConsumeStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = code_body(cls.source, "BOTC_MezeNightStep")
        cls.resolve = code_body(cls.source, "BOTC_MezeResolve")

    def test_no_deferral_message(self) -> None:
        self.assertNotIn("顺延到他清醒的夜晚再确认", self.body)

    def test_resolve_places_lost_ability_token_too(self) -> None:
        self.assertIn("+ 104] = true;", self.resolve)


if __name__ == "__main__":
    unittest.main()
