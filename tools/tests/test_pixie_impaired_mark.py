"""小精灵（91）：中毒 / 醉酒时仍照常记录并放置「疯狂」标记。

2026-12-24 用户口径（角色页【规则细节】原文）：
    「如果小精灵在得知信息时，因为醉酒中毒等原因导致得知了错误信息时，仍然会正常将他的
      「疯狂」标记放置在一名镇民玩家的角色标记旁。只要小精灵在那名玩家死亡时清醒健康，
      且说书人判断他足够疯狂，便能获得他所得知的那个镇民角色的能力。」

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_MiFnSend 函数体（role == 26 分支）。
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
PIXIE = 5
TARGET = 7
TOLD_ROLE = 0          # 洗衣妇
PIXIE_FN_ROLE = 60 + 26
MAD_TOKEN = 116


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


class PixieHarness:
    def __init__(self, works: bool) -> None:
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        self.role_name = Array(1001, "g_roleName")
        self.role_name.set(TOLD_ROLE, "洗衣妇")
        self.infos: list[str] = []
        self.messages: list[str] = []
        self.scope = {
            "g_teller": TELLER,
            "g_tokOn": self.tokens,
            "g_roleName": self.role_name,
            "g_miRole": PIXIE_FN_ROLE,
            "g_miSeat": PIXIE,
            "g_miEdit": 1,
            "g_miEdit2": 2,
            "g_pixiePickRole": TOLD_ROLE + 1,
            "g_pixieRoleBy": Array(14, "g_pixieRoleBy"),
            "g_pixieSeatBy": Array(14, "g_pixieSeatBy"),
            "g_pixieDone": Array(14, "g_pixieDone"),
        }
        self.funcs = {
            "libNtve_gf_DialogItemEditValue": lambda ctl, p: "",
            "BOTC_TextNum": lambda s: 0,
            "BOTC_SkillWorks": lambda p: works,
            "BOTC_PixieLiveSeatOf": lambda r: TARGET,
            "BOTC_InfoSeat": lambda p, s: self.infos.append(s),
            "BOTC_PmStore": lambda p, s: self.messages.append(s),
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_MiDialogHide": lambda group: None,
            "BOTC_NameStr": lambda q: f"{q}号",
            "PlayerGroupSingle": lambda p: p,
        }

    def run(self, body: str) -> None:
        run_function_body(body, self.scope, self.funcs)


class PixieImpairedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_MiFnSend")

    def test_impaired_still_records_role_and_places_mad_token(self) -> None:
        harness = PixieHarness(works=False)
        harness.run(self.body)
        self.assertEqual(harness.scope["g_pixieRoleBy"].get(PIXIE), TOLD_ROLE + 1)
        self.assertEqual(harness.scope["g_pixieSeatBy"].get(PIXIE), TARGET)
        self.assertTrue(harness.tokens.get(tok(TARGET, MAD_TOKEN)))
        self.assertTrue(any("照常放置" in s for s in harness.messages))

    def test_impaired_still_tells_the_pixie_the_role(self) -> None:
        harness = PixieHarness(works=False)
        harness.run(self.body)
        self.assertTrue(any("洗衣妇" in s for s in harness.infos))

    def test_healthy_still_records_and_places(self) -> None:
        harness = PixieHarness(works=True)
        harness.run(self.body)
        self.assertEqual(harness.scope["g_pixieRoleBy"].get(PIXIE), TOLD_ROLE + 1)
        self.assertEqual(harness.scope["g_pixieSeatBy"].get(PIXIE), TARGET)
        self.assertTrue(harness.tokens.get(tok(TARGET, MAD_TOKEN)))


class PixieImpairedStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_MiFnSend")

    def test_impaired_branch_does_not_abort(self) -> None:
        # 旧实现：能力失效 → 清空选择、关面板并 return；现在只提示。
        self.assertNotIn("这次能力失效，不放置", self.body)
        branch = self.body[self.body.index("if (!BOTC_SkillWorks(seat)) {"):]
        head = branch[:branch.index("}") + 1]
        self.assertNotIn("return;", head)


if __name__ == "__main__":
    unittest.main()
