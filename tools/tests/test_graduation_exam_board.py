"""《毕业考试》内置板（18）接入回归（2026-12-23）。

覆盖用户拍板后的验收点：
    · 18 是合法板号，旧 18 不再重映射到 101；
    · 25 个内置角色、镇民 13 / 外来者 4 / 爪牙 4 / 恶魔 4，且与 roles/ 规格阵营一致；
    · 板名 / 玩家 3 星 / 说书人 5 星 / 选板页民间剧本槽位 / 封面资源；
    · 本板禁止自动唤醒（点自动唤醒只提示并拒绝），换板 / 新局靠 g_board 复位；
    · 召唤师（150）在场时不会被误判成小怪宝局。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）。
"""

from __future__ import annotations

import json
import re
import struct
import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_guard import read_asset  # noqa: E402
from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
COVER = PROJECT_ROOT / "assets" / "game" / "botc_board_byks.dds"
COVER_SOURCE = PROJECT_ROOT / "assets" / "source" / "board_18_biyekaoshi.png"

BOARD = 18
ROLES = [
    91, 24, 49, 50, 7, 26, 107, 56, 28, 54, 73, 86, 74,   # 镇民 13
    62, 120, 137, 109,                                      # 外来者 4
    67, 75, 150, 99,                                        # 爪牙 4
    112, 44, 68, 69,                                        # 恶魔 4
]
TOWNSFOLK = set(ROLES[:13])
OUTSIDERS = set(ROLES[13:17])
MINIONS = set(ROLES[17:21])
DEMONS = set(ROLES[21:])

RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


def function_span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"找不到函数 {name}")


def body(name: str) -> str:
    start, end = function_span(name)
    return RAW[start:end]


class BoardNumberTests(unittest.TestCase):
    def test_board_18_is_valid(self) -> None:
        start, end = function_span("BOTC_BoardValid")
        value = run_function_body(
            CLEAN[start:end],
            {},
            {"BOTC_BoardMax": lambda: 150},
            ["b"],
            [BOARD],
        )
        self.assertTrue(value)
        for b, expected in ((1, True), (150, True), (0, False), (151, False)):
            got = run_function_body(
                CLEAN[start:end], {}, {"BOTC_BoardMax": lambda: 150}, ["b"], [b]
            )
            self.assertEqual(bool(got), expected, b)

    def test_old_18_is_not_remapped(self) -> None:
        start, end = function_span("BOTC_BoardRemapLegacy")
        for b, expected in ((18, 18), (7, 7), (101, 101), (200, 101)):
            got = run_function_body(CLEAN[start:end], {}, {}, ["b"], [b])
            self.assertEqual(got, expected, b)
        self.assertNotIn("b == 18", CLEAN[start:end])

    def test_legacy_add_all_still_skips_only_custom_board(self) -> None:
        text = body("BOTC_BoardLegacyAddAll")
        self.assertIn("if (b == 7)", text)
        self.assertNotIn("b == 18", text)


class BoardContentTests(unittest.TestCase):
    def test_board_roster_is_exact(self) -> None:
        self.assertIn("g_boardRoleN[18] = 25;", RAW)
        found = {
            int(slot): int(role)
            for slot, role in re.findall(
                r"g_boardRole\[\(18 \* 256\) \+ (\d+)\]\s*=\s*(\d+)\s*;", RAW
            )
        }
        self.assertEqual([found[i] for i in range(25)], ROLES)
        self.assertEqual(len(set(ROLES)), 25)

    def test_board_categories_are_13_4_4_4(self) -> None:
        self.assertEqual(len(TOWNSFOLK), 13)
        self.assertEqual(len(OUTSIDERS), 4)
        self.assertEqual(len(MINIONS), 4)
        self.assertEqual(len(DEMONS), 4)
        expected = {}
        expected.update({r: "townsfolk" for r in TOWNSFOLK})
        expected.update({r: "outsider" for r in OUTSIDERS})
        expected.update({r: "minion" for r in MINIONS})
        expected.update({r: "demon" for r in DEMONS})
        for role, team in expected.items():
            specs = list((PROJECT_ROOT / "roles").glob(f"role_{role:03d}_*.json"))
            self.assertEqual(len(specs), 1, role)
            spec = json.loads(specs[0].read_text(encoding="utf-8"))
            self.assertEqual(spec["team"], team, f"{role} {spec['name']}")

    def test_internal_name_is_used_for_puzzlemaster(self) -> None:
        self.assertIn('g_roleName[109] = "解谜大师";', RAW)
        self.assertIsNone(re.search(r'g_roleName\[[^\]]+\] = "解密大师"', RAW))
        self.assertEqual(ROLES[16], 109)

    def test_name_difficulty_and_cover(self) -> None:
        name_body = body("BOTC_BoardName")
        self.assertIn('if (b == 18) {', name_body)
        self.assertIn('return "毕业考试";', name_body)
        self.assertIn("if (b == 18) { return 3; }", body("BOTC_BoardPlayerDiff"))
        self.assertIn("if (b == 18) { return 5; }", body("BOTC_BoardTellerDiff"))
        pic_body = body("BOTC_BoardPic")
        self.assertIn('if (b == 18) {', pic_body)
        self.assertIn('return "botc_board_byks.dds";', pic_body)

    def test_board_is_in_folk_page_slot(self) -> None:
        start, end = function_span("BOTC_BoardAtSlot")
        got = run_function_body(
            CLEAN[start:end], {"g_boardPage": 2}, {}, ["slot"], [9]
        )
        self.assertEqual(got, 18)
        self.assertEqual(
            run_function_body(CLEAN[start:end], {"g_boardPage": 2}, {}, ["slot"], [2]),
            5,
        )


class ManualWakeOnlyTests(unittest.TestCase):
    def test_only_board_18_disables_auto_wake(self) -> None:
        start, end = function_span("BOTC_BoardManualWakeOnly")
        for board, expected in ((18, True), (17, False), (7, False), (0, False)):
            got = run_function_body(CLEAN[start:end], {"g_board": board}, {})
            self.assertEqual(bool(got), expected, board)

    def test_auto_wake_button_rejects_with_notice(self) -> None:
        text = body("BOTC_WakeBtnPress")
        manual = text.index("BOTC_WakeManualAt(q);")
        gate = text.index("if (BOTC_BoardManualWakeOnly()) {")
        auto = text.index("BOTC_AutoWakeNext();")
        self.assertLess(manual, gate)
        self.assertLess(gate, auto)
        self.assertIn("本剧本需手动唤醒", text)
        self.assertIn("自动唤醒已禁用", text)
        self.assertIn("请点【手动唤醒】", text)

    def test_setting_resets_on_new_game_and_board_change(self) -> None:
        self.assertIn("g_board = 0;", body("BOTC_GrimInitData"))
        self.assertIn("g_board = b;", body("BOTC_BoardFinish"))
        helper = body("BOTC_BoardManualWakeOnly")
        self.assertIn("g_board == 18", helper)
        # 限制完全由当前板号推导，没有会残留的独立开关。
        self.assertNotIn("g_boardNoAutoWake", RAW)


class SummonerLilMonstaTests(unittest.TestCase):
    def run_lm(self, board_has_112: bool, summoner: bool, slots: int, need: int) -> bool:
        start, end = function_span("BOTC_LmSetupOk")
        return bool(
            run_function_body(
                CLEAN[start:end],
                {},
                {
                    "BOTC_BoardHasRole": lambda r: board_has_112 if r == 112 else False,
                    "BOTC_RoleInPlay": lambda r: summoner if r == 150 else False,
                    "BOTC_LmMinionSlots": lambda: slots,
                    "BOTC_LmMinionNeed": lambda: need,
                },
            )
        )

    def test_lil_monsta_requires_small_monster_and_extra_minion(self) -> None:
        self.assertTrue(self.run_lm(True, False, 4, 4))
        self.assertFalse(self.run_lm(False, False, 4, 4))
        self.assertFalse(self.run_lm(True, False, 3, 4))

    def test_summoner_never_treated_as_lil_monsta(self) -> None:
        self.assertFalse(self.run_lm(True, True, 4, 4))
        self.assertIn("BOTC_RoleInPlay(150)", body("BOTC_LmSetupOk"))


class CoverAssetTests(unittest.TestCase):
    def test_cover_and_source_exist(self) -> None:
        self.assertTrue(COVER.is_file(), COVER)
        self.assertTrue(COVER_SOURCE.is_file(), COVER_SOURCE)
        self.assertGreater(COVER.stat().st_size, 0)
        self.assertGreater(COVER_SOURCE.stat().st_size, 0)

    def test_cover_matches_board_cover_spec(self) -> None:
        raw = read_asset(COVER)
        self.assertEqual(raw[:4], b"DDS ")
        self.assertEqual(struct.unpack_from("<I", raw, 4)[0], 124)
        self.assertEqual(struct.unpack_from("<I", raw, 12)[0], 256)
        self.assertEqual(struct.unpack_from("<I", raw, 16)[0], 256)
        self.assertEqual(struct.unpack_from("<I", raw, 84)[0], 0)
        self.assertEqual(struct.unpack_from("<I", raw, 88)[0], 32)
        self.assertEqual(len(raw), 128 + 256 * 256 * 4)
        self.assertTrue(any(raw[128 + i] for i in range(3, len(raw), 4)), "封面没有不透明像素")


if __name__ == "__main__":
    unittest.main()
