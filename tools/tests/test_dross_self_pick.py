"""鸩（124）选中自己：只中毒，不死亡。

2026-12-24 用户口径（角色页【规则细节】原文）：
    「如果鸩选择了自己，他会中毒但不会死亡。因为鸩先让自己中毒失去了能力，
      所以通常情况下鸩不会死于自己的能力。（特殊情况下，鸩可以死于自己的能力，
      比如咖啡师的效果1对鸩生效。）」

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_DrossPick 函数体。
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
DROSS = 5
SELF_ROLE = 124
OTHER_SEAT = 7
OTHER_ROLE = 0
DROSS_POISON = 144
DROSS_USED = 145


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


class DrossHarness:
    def __init__(self) -> None:
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        self.role_name = Array(1001, "g_roleName")
        self.role_name.set(SELF_ROLE, "鸩")
        self.role_name.set(OTHER_ROLE, "洗衣妇")
        self.kills: list[int] = []
        self.messages: list[str] = []
        self.scope = {
            "g_teller": TELLER,
            "g_tokOn": self.tokens,
            "g_roleName": self.role_name,
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickWho": Array(14, "g_pickWho"),
            "g_pickDlg": 1,
        }
        self.scope["g_pickWho"].set(TELLER, DROSS)
        self.funcs = {
            "DialogSetVisible": lambda *args: None,
            "PlayerGroupSingle": lambda p: p,
            "BOTC_RoleTeam": lambda r: 0,
            "BOTC_Notice": lambda p, s: None,
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_SkillWorks": lambda p: True,
            "BOTC_PmStore": lambda p, s: self.messages.append(s),
            "BOTC_SeatOfRole": lambda r: DROSS if r == SELF_ROLE else OTHER_SEAT,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_HasAbility": lambda q, r: False,
            "BOTC_NameStr": lambda q: f"{q}号",
            "BOTC_MarkDeathQuietSrc": lambda q, kind, byDemon, src: self.kills.append(q),
        }

    def run(self, body: str, role: int) -> None:
        run_function_body(body, self.scope, self.funcs, ["role"], [role])


class DrossSelfPickTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_DrossPick")

    def test_self_pick_poisons_but_does_not_kill(self) -> None:
        harness = DrossHarness()
        harness.run(self.body, SELF_ROLE)
        self.assertEqual(harness.kills, [])
        self.assertTrue(harness.tokens.get(tok(DROSS, DROSS_POISON)))
        self.assertTrue(any("不会死于自己的能力" in s for s in harness.messages))

    def test_self_pick_still_consumes_the_once_per_game_charge(self) -> None:
        harness = DrossHarness()
        harness.run(self.body, SELF_ROLE)
        self.assertTrue(harness.tokens.get(tok(DROSS, DROSS_USED)))

    def test_other_townsfolk_still_dies(self) -> None:
        harness = DrossHarness()
        harness.run(self.body, OTHER_ROLE)
        self.assertEqual(harness.kills, [OTHER_SEAT])
        self.assertTrue(harness.tokens.get(tok(OTHER_SEAT, DROSS_POISON)))


class DrossSelfPickStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_DrossPick")

    def test_self_branch_returns_before_death_call(self) -> None:
        self.assertIn("if (t == p) {", self.body)
        self.assertLess(
            self.body.index("if (t == p) {"),
            self.body.index("BOTC_MarkDeathQuietSrc(t, 1, 0, 124);"),
        )


if __name__ == "__main__":
    unittest.main()
