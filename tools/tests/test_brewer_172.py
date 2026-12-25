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


def block_body(source: str, marker: str) -> str:
    start = source.index(marker)
    depth = 0
    index = start + len(marker) - 1
    while index < len(source):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
        index += 1
    raise AssertionError(f"代码块没有结束：{marker}")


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


class BrewerDawnKeepsRecordTests(unittest.TestCase):
    """天亮只收回询问框，预写记录必须留到被使用或换局为止。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_dawn_reset_keeps_record_for_next_night(self) -> None:
        body = function_body(self.script, "void BOTC_NightSkillReset () {")
        self.assertIn("BOTC_BrewerRecNightReset();", body)
        self.assertNotIn("BOTC_BrewerRecResetAll();", body)

    def test_night_reset_only_clears_offered_flag_and_dialog(self) -> None:
        body = function_body(self.script, "void BOTC_BrewerRecNightReset () {")
        self.assertIn("g_brewRecOffered[b] = false;", body)
        self.assertNotIn("BOTC_BrewerRecClear(", body)
        for kept in ("g_brewRecNight", "g_brewRecRole", "g_brewRecMsg", "g_brewRecEdit1"):
            self.assertNotIn(kept, body)

    def test_next_night_can_offer_again(self) -> None:
        # 次夜能再问：天亮把「本次唤醒已询问」清掉，Offer 只按记录里有没有预写来筛。
        offer = function_body(self.script, "void BOTC_BrewerOffer (int q, int panel) {")
        self.assertIn("if (g_brewRecOffered[b]) {", offer)
        night = function_body(self.script, "void BOTC_BrewerRecNightReset () {")
        self.assertIn("g_brewRecOffered[b] = false;", night)


class BrewerAskConsumeTests(unittest.TestCase):
    """询问框只有点【使用】才消费记录。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")
        cls.body = function_body(cls.script, "bool BOTC_BrewerAskClick (int p, int c) {")
        cls.use_block = block_body(cls.body, "if (useRec) {")

    def test_use_click_consumes_record(self) -> None:
        self.assertIn("BOTC_BrewerRecClear(b);", self.use_block)

    def test_no_click_keeps_record(self) -> None:
        self.assertEqual(self.body.count("BOTC_BrewerRecClear(b);"), 1)
        self.assertNotIn("g_brewRecOffered", self.body)

    def test_same_night_does_not_ask_twice(self) -> None:
        # 【否】不消费也不清 offered：同一夜重开原面板不会再弹询问框。
        no_block = block_body(self.body, "else if (panel > 0 && g_awake[q]) {")
        self.assertNotIn("BOTC_BrewerRecClear(b);", no_block)
        self.assertNotIn("g_brewRecOffered", no_block)


class BrewerFullClearTests(unittest.TestCase):
    """整份清空只发生在新局发牌与地图初始化。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_new_game_clears_every_record(self) -> None:
        body = function_body(self.script, "void BOTC_Deal () {")
        self.assertIn("BOTC_BrewerRecResetAll();", body)

    def test_map_init_clears_every_record(self) -> None:
        body = function_body(self.script, "void BOTC_GrimInitData () {")
        self.assertIn("BOTC_BrewerRecResetAll();", body)

    def test_reset_all_clears_every_field(self) -> None:
        body = function_body(self.script, "void BOTC_BrewerRecClear (int b) {")
        for cleared in (
            "g_brewRecNight[b] = 0;",
            "g_brewRecRole[b] = -1;",
            "g_brewRecWho[b] = 0;",
            "g_brewRecOffered[b] = false;",
            'g_brewRecMsg[b] = "";',
        ):
            self.assertIn(cleared, body)


if __name__ == "__main__":
    unittest.main()
