from __future__ import annotations

import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"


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


class MagicianAbilityLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_role_lookup_requires_working_ability(self) -> None:
        body = function_body(self.script, "int BOTC_MagicianSeatNow () {")
        self.assertIn("m = BOTC_AbilitySeat(136);", body)
        self.assertIn("if (!BOTC_AbilityWorks(m, 136)) {", body)
        self.assertLess(
            body.index("m = BOTC_AbilitySeat(136);"),
            body.index("if (!BOTC_AbilityWorks(m, 136)) {"),
        )

    def test_poisoned_magician_never_returns_seat(self) -> None:
        body = function_body(self.script, "int BOTC_MagicianSeatNow () {")
        works_at = body.index("if (!BOTC_AbilityWorks(m, 136)) {")
        last_return = body.rindex("return m;")
        self.assertLess(works_at, last_return)


if __name__ == "__main__":
    unittest.main()
