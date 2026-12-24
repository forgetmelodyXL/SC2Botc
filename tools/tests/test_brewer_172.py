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


class BrewerRecordPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_record_is_usable_without_same_night_requirement(self) -> None:
        body = function_body(self.script, "bool BOTC_BrewerRecUsable (int b, int q, int role) {")
        self.assertIn("if (g_brewRecNight[b] <= 0) {", body)
        self.assertNotIn("g_nightNum", body)

    def test_offer_keeps_cross_night_record(self) -> None:
        body = function_body(self.script, "void BOTC_BrewerOffer (int q, int panel) {")
        self.assertIn("if (g_brewRecNight[b] <= 0 || g_brewRecRole[b] != role) {", body)
        self.assertNotIn("g_brewRecNight[b] != g_nightNum", body)

    def test_submit_still_stamps_the_source_night(self) -> None:
        body = function_body(self.script, "void BOTC_BrewerSubmit (int p) {")
        self.assertIn("g_brewRecNight[seat] = g_nightNum;", body)


if __name__ == "__main__":
    unittest.main()
