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


class BrokerRoleRangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_select_uses_shared_role_id_range(self) -> None:
        body = function_body(self.script, "void BOTC_BrokerSelect (int p, int a, int b) {")
        self.assertIn("if (!BOTC_RoleIdValid(ra) || !BOTC_RoleIdValid(rb)) {", body)
        self.assertNotIn("ra > 172", body)
        self.assertNotIn("rb > 172", body)

    def test_same_alignment_still_forms_regular_guest(self) -> None:
        body = function_body(self.script, "void BOTC_BrokerSelect (int p, int a, int b) {")
        self.assertIn("if (BOTC_SeatAlign(a) == BOTC_SeatAlign(b)) {", body)


if __name__ == "__main__":
    unittest.main()
