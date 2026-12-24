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


class QintianjianAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_distance_uses_current_alignment(self) -> None:
        body = function_body(self.script, "int BOTC_QinDist (int q, int dir) {")
        self.assertIn("if (BOTC_SeatAlign(c) >= 1) {", body)
        self.assertNotIn("BOTC_SeatTeam(c)", body)

    def test_adjacent_check_uses_current_alignment(self) -> None:
        body = function_body(self.script, "bool BOTC_QinAdjEvil (int q) {")
        self.assertEqual(body.count("BOTC_SeatAlign(c) >= 1"), 2)
        self.assertNotIn("BOTC_SeatTeam(c)", body)


if __name__ == "__main__":
    unittest.main()
