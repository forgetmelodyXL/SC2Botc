from __future__ import annotations

import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"

CONDITIONS = ("小怪宝规则", "当前恶魔包含小怪宝", "罂粟种植者能力者", "魔术师能力者", "疯子")


def function_body(script: str, signature: str) -> str:
    start = script.index(signature)
    depth = 0
    index = start + len(signature) - 1
    while index < len(script):
        char = script[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return script[start : index + 1]
        index += 1
    raise AssertionError(f"函数没有结束：{signature}")


class EvilPartyTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def ability_text(self) -> str:
        match = re.search(r'g_tipAbility\[173\] = StringToText\("([^"]*)"\);', self.script)
        if not match:
            raise AssertionError("缺少 g_tipAbility[173]")
        return match.group(1)

    def detail_text(self) -> str:
        match = re.search(r'g_tipLine\[21159\] = "([^"]*)";', self.script)
        if not match:
            raise AssertionError("缺少 g_tipLine[21159]")
        return match.group(1)

    def test_both_texts_list_every_block_condition(self) -> None:
        for text in (self.ability_text(), self.detail_text()):
            for condition in CONDITIONS:
                with self.subTest(condition=condition):
                    self.assertIn(condition, text)

    def test_ability_table_matches_detail_page(self) -> None:
        self.assertEqual(self.ability_text(), self.detail_text())

    def test_block_reason_covers_the_same_conditions(self) -> None:
        body = function_body(self.script, "string BOTC_EvilPartyBlockReason () {")
        self.assertIn("if (g_lmOn) {", body)
        self.assertIn("BOTC_SeatTrueRole(q) == 112", body)
        self.assertIn("BOTC_RoleEffInPlay(86)", body)
        self.assertIn("BOTC_RoleEffInPlay(136)", body)
        self.assertIn("BOTC_RoleInPlay(38)", body)


if __name__ == "__main__":
    unittest.main()
