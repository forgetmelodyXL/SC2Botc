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


class TaowuJinxNoAbilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_jinx_roles_are_not_counted_as_ability_holders(self) -> None:
        body = function_body(self.script, "bool BOTC_TaowuMinionNoAbility (int r) {")
        self.assertIn("r == 19", body)   # 红唇女郎
        self.assertIn("r == 42", body)   # 主谋
        self.assertIn("r == 64", body)   # 镜像双子

    def test_sacrifice_check_uses_the_jinx_exception(self) -> None:
        body = function_body(self.script, "bool BOTC_TaowuCanSacrifice (int q) {")
        self.assertIn("!BOTC_TaowuMinionNoAbility(r) && BOTC_HasAbility(i, r) && BOTC_AbilityWorks(i, r)", body)

    def test_manual_pick_rejects_the_same_jinx_roles(self) -> None:
        body = function_body(self.script, "void BOTC_TaowuExecPick (int q) {")
        self.assertIn("BOTC_TaowuMinionNoAbility(r)", body)


if __name__ == "__main__":
    unittest.main()
