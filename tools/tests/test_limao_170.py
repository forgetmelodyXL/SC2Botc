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


class LimaoTargetNightResetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_night_skill_reset_clears_targets(self) -> None:
        body = function_body(self.script, "void BOTC_NightSkillReset () {")
        self.assertIn("for (i = 2; i <= 13; i += 1) { g_limaoTarget[i] = 0; }", body)

    def test_death_check_still_reads_recorded_target(self) -> None:
        body = function_body(self.script, "void BOTC_LimaoDeathCheck (int q, int srcRole, int byDemon) {")
        self.assertIn("if (g_limaoTarget[i] != q ||", body)

    def test_skill_still_records_tonight_target(self) -> None:
        self.assertIn("g_limaoTarget[p] = t;", self.script)


if __name__ == "__main__":
    unittest.main()
