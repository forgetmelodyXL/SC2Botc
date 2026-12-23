"""固定板 19「环首奇景」：25 个内置角色、民间剧本页槽位、封面与难度。"""

from __future__ import annotations

import json
import re
import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_guard import read_asset  # noqa: E402 - 需要先补 sys.path

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
ROLES_DIR = PROJECT_ROOT / "roles"
PLAN_DOC = PROJECT_ROOT / "docs" / "agents" / "hanshou-qijing-plan.md"
COVER = PROJECT_ROOT / "assets" / "game" / "botc_board_hsqj.dds"
COVER_SOURCE = PROJECT_ROOT / "assets" / "source" / "board_19_hanshou.png"

BOARD = 19
BOARD_NAME = "环首奇景"
COVER_MEMBER = "botc_board_hsqj.dds"

# 方案映射表（镇民 13 / 外来者 4 / 爪牙 4 / 恶魔 4），顺序照用户给定的角色池。
EXPECTED_ROLES = (
    3, 7, 23, 24, 34, 51, 53, 54, 55, 59, 136, 74, 106,      # 镇民 13
    14, 35, 38, 63,                                            # 外来者 4
    39, 40, 85, 138,                                           # 爪牙 4
    43, 69, 100, 71,                                           # 恶魔 4
)
EXPECTED_TEAMS = {
    "townsfolk": 13,
    "outsider": 4,
    "minion": 4,
    "demon": 4,
}
TRAVELER_NAMES = ("怪咖", "枪手", "法官", "流莺", "官员")


def _function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\n", pos)
        if text[line_end - 1] == "\r":
            line_end -= 1
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start : text.find("\n}", line_end)]
        pos = line_end


def _board_block(text: str) -> str:
    """板 19 的登记段：从 g_boardRoleN[19] 到 g_boardLegacyN[19]。"""
    start = text.index("g_boardRoleN[19] = 25;")
    start = text.rindex("\n", 0, text.rindex("\n", 0, start)) + 1
    end = text.index("g_boardLegacyN[19] = 0;", start)
    return text[start : end + len("g_boardLegacyN[19] = 0;")]


class HanshouQijingBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.block = _board_block(cls.text)
        cls.pairs = [
            (int(slot), int(role))
            for slot, role in re.findall(
                r"g_boardRole\[\(19 \* 256\) \+ (\d+)\] = (\d+);", cls.block
            )
        ]
        cls.roles = [role for _slot, role in cls.pairs]
        cls.specs = {}
        for path in ROLES_DIR.glob("*.json"):
            spec = json.loads(path.read_text(encoding="utf-8"))
            cls.specs[int(spec["index"])] = spec

    # ── 板子合法性 ─────────────────────────────────────────────────────────
    def test_board_19_is_valid_and_named(self) -> None:
        self.assertIn("if (b == 19) {", _function_body(self.text, "BOTC_BoardName"))
        self.assertIn(
            f'return "{BOARD_NAME}";', _function_body(self.text, "BOTC_BoardName")
        )
        valid = _function_body(self.text, "BOTC_BoardValid")
        # 合并后 18 已解除废弃（板 18 毕业考试），合法判定只卡 1..150 区间
        self.assertIn("b >= 1 && b <= BOTC_BoardMax()", valid)
        self.assertNotIn("b != 18", valid)
        self.assertGreaterEqual(BOARD, 1)
        self.assertLessEqual(BOARD, 50)          # 官方区间，零门禁改动
        self.assertNotEqual(BOARD, 18)           # 18 已被毕业考试占用

    def test_board_19_slot_on_folk_page(self) -> None:
        body = _function_body(self.text, "BOTC_BoardAtSlot")
        folk = body[body.index("g_boardPage == 2") : body.index("g_boardPage == 3")]
        self.assertIn("return 19;", folk)
        self.assertEqual(folk.count("return 19;"), 1)
        slot = re.search(r"if \(slot == (\d+)\) \{\s*return 19;", folk)
        self.assertIsNotNone(slot)
        self.assertEqual(int(slot.group(1)), 10)  # 民间剧本页第 11 格（槽位 9 是 18 毕业考试）
        # 其余格子仍按原映射，空槽返回 0
        for old_slot, board in ((0, -1), (1, 4), (2, 5), (3, 6), (4, 8), (5, 9),
                                (6, 11), (7, 12), (8, 13)):
            self.assertRegex(
                folk, rf"if \(slot == {old_slot}\) \{{\s*return {board};"
            )

    # ── 角色集合与分类数量 ─────────────────────────────────────────────────
    def test_board_19_role_set_and_counts(self) -> None:
        self.assertIn("g_boardRoleN[19] = 25;", self.text)
        self.assertEqual(len(self.roles), 25)
        self.assertEqual([slot for slot, _role in self.pairs], list(range(25)))
        self.assertEqual(self.roles, list(EXPECTED_ROLES))
        self.assertEqual(len(set(self.roles)), 25)

        counts = {}
        for role in self.roles:
            spec = self.specs.get(role)
            self.assertIsNotNone(spec, f"角色 {role} 缺少 roles/ 规格")
            counts[spec["team"]] = counts.get(spec["team"], 0) + 1
        self.assertEqual(counts, EXPECTED_TEAMS)

    def test_board_19_role_names(self) -> None:
        names = {index: name for index, name in re.findall(
            r'g_roleName\[(\d+)\]\s*=\s*"([^"]*)"', self.text
        )}
        labels = [names.get(str(role)) for role in self.roles]
        self.assertEqual(
            labels,
            ["厨师", "僧侣", "水手", "侍女", "弄臣", "卖花女孩", "神谕者", "博学者",
             "女裁缝", "贤者", "魔术师", "食人族", "异教领袖", "酒鬼", "修补匠",
             "疯子", "呆瓜", "教父", "魔鬼代言人", "灵言师", "炸弹人", "僵怖",
             "亡骨魔", "痢蛭", "涡流"],
        )

    def test_board_19_specs_declare_script(self) -> None:
        for role in EXPECTED_ROLES:
            self.assertIn(
                BOARD_NAME, self.specs[role].get("script") or [], f"角色 {role}"
            )

    # ── 难度与封面 ─────────────────────────────────────────────────────────
    def test_board_19_difficulty_three_stars(self) -> None:
        player = _function_body(self.text, "BOTC_BoardPlayerDiff")
        teller = _function_body(self.text, "BOTC_BoardTellerDiff")
        self.assertIn("if (b == 19) { return 3; }", player)
        self.assertIn("if (b == 19) { return 3; }", teller)

    def test_board_19_cover_asset(self) -> None:
        self.assertIn(
            f'return "{COVER_MEMBER}";', _function_body(self.text, "BOTC_BoardPic")
        )
        self.assertTrue(COVER.is_file(), "缺少 19 号剧本封面")
        self.assertTrue(COVER_SOURCE.is_file(), "缺少 19 号剧本封面原图")
        data = read_asset(COVER)                 # LFS 指针时 skip
        self.assertEqual(data[:4], b"DDS ")
        _, _, height, width = struct.unpack("<4I", data[4:20])
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(struct.unpack_from("<I", data, 84)[0], 0)    # 未压缩
        self.assertEqual(struct.unpack_from("<I", data, 88)[0], 32)   # BGRA 32 位
        self.assertEqual(len(data), 128 + 256 * 256 * 4)

    # ── 旅行者与传奇挂载 ───────────────────────────────────────────────────
    def test_board_19_has_no_travelers(self) -> None:
        self.assertNotIn("旅行者", self.block)
        for name in TRAVELER_NAMES:
            self.assertNotIn(name, self.block)
        for role in self.roles:
            self.assertNotIn(self.specs[role]["name"], TRAVELER_NAMES)
            self.assertFalse(
                str(self.specs[role].get("team", "")).startswith("traveler")
            )
        # 25 个角色全部是内置 0..300 区间，不会撞上玩家自定义 301..500
        self.assertTrue(all(role <= 300 for role in self.roles))

    def test_board_19_has_lunatic_assistant(self) -> None:
        # 私货商人·疯子助手（175）只挂含疯子（38）的内置剧本
        self.assertIn(38, self.roles)
        self.assertIn(
            "g_boardLegacy[(19 * 8) + g_boardLegacyN[19]] = 175;"
            " g_boardLegacyN[19] += 1;",
            self.text,
        )

    # ── 方案文档的说书人提示 ───────────────────────────────────────────────
    def test_plan_doc_keeps_storyteller_notes(self) -> None:
        doc = PLAN_DOC.read_text(encoding="utf-8")
        self.assertIn(BOARD_NAME, doc)
        self.assertIn("固定板", doc)
        self.assertIn("炸弹人", doc)
        self.assertIn("10 秒", doc)
        self.assertIn("说书人", doc)
        self.assertIn("三名保留者", doc)


if __name__ == "__main__":
    unittest.main()
