"""板 20「长夜险恶」：板子注册、角色池、选板槽位、封面与星级的回归用例。

角色清单与槽位顺序以 docs/agents/changye-xiane-board-plan.md 的映射总表为准，
本文件逐条锁住脚本登记，防止后续改板号或槽位时静默移位。
"""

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
ROLE_DIR = PROJECT_ROOT / "roles"
SOURCE_PNG = PROJECT_ROOT / "assets" / "source" / "board_20_changyexiane.png"
COVER_DDS = PROJECT_ROOT / "assets" / "game" / "botc_board_cyxe.dds"

# 方案文档 1.1 映射总表的槽位顺序：13 镇民 / 4 外来者 / 4 爪牙 / 4 恶魔
ROSTER = [
    22, 114, 5, 24, 49, 125, 55, 77, 25, 107, 57, 79, 12,
    14, 15, 16, 82,
    150, 39, 67, 84,
    46, 133, 100, 127,
]

TEAM_CATEGORY = {"townsfolk": 0, "outsider": 1, "minion": 2, "demon": 3}


def _function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\n", pos)
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start:text.find("\n}", line_end)]
        pos = line_end


def _role_spec(index: int) -> dict:
    matches = sorted(ROLE_DIR.glob(f"role_{index:03d}_*.json"))
    assert matches, f"缺少角色规格：角色 {index}"
    return json.loads(matches[0].read_text(encoding="utf-8"))


class Board20ChangyeXianeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_text(encoding="utf-8-sig")

    # ── 板号合法 ──────────────────────────────────────────────────────────
    def test_board_number_is_valid(self) -> None:
        body = _function_body(self.text, "BOTC_BoardValid")
        max_body = _function_body(self.text, "BOTC_BoardMax")
        self.assertEqual(int(re.search(r"return (\d+);", max_body).group(1)), 150)
        # 20 落在 1..150 内；18 已解除废弃（板 18 毕业考试），合法判定只卡区间
        self.assertIn("b >= 1 && b <= BOTC_BoardMax()", body)
        self.assertNotIn("b != 18", body)
        self.assertNotIn("b == 18", body)
        self.assertNotIn("b == 20", body)

    # ── 板名 / 封面 / 星级 ────────────────────────────────────────────────
    def test_board_name(self) -> None:
        body = _function_body(self.text, "BOTC_BoardName")
        self.assertIn('if (b == 20) {\n        return "长夜险恶";', body)
        # 兜底 return 仍是最后一句，新板子往上加
        tail = body[body.index('return "未定";') :]
        self.assertNotIn('return "', tail[1:])

    def test_board_cover_member(self) -> None:
        body = _function_body(self.text, "BOTC_BoardPic")
        self.assertIn('if (b == 20) {\n        return "botc_board_cyxe.dds";', body)

    def test_board_stars(self) -> None:
        # 星级待用户确认：2026-12-23 先按玩家 3 星 / 说书人 3 星写入
        self.assertIn(
            "if (b == 20) { return 3; }",
            _function_body(self.text, "BOTC_BoardPlayerDiff"),
        )
        self.assertIn(
            "if (b == 20) { return 3; }",
            _function_body(self.text, "BOTC_BoardTellerDiff"),
        )

    # ── 角色池与分类数量 ──────────────────────────────────────────────────
    def test_roster_slots_match_plan(self) -> None:
        self.assertIn("g_boardRoleN[20] = 25;", self.text)
        slots = {
            int(slot): int(role)
            for slot, role in re.findall(
                r"g_boardRole\[\(20 \* 256\) \+ (\d+)\]\s*=\s*(\d+)\s*;",
                self.text,
            )
        }
        self.assertEqual([slots[index] for index in range(25)], ROSTER)
        self.assertEqual(len(slots), 25)

    def test_category_counts(self) -> None:
        counts = [0, 0, 0, 0]
        for index in ROSTER:
            spec = _role_spec(index)
            team = spec["team"]
            self.assertIn(team, TEAM_CATEGORY, f"{spec['name']} 的阵营 {team} 未登记")
            counts[TEAM_CATEGORY[team]] += 1
        self.assertEqual(counts, [13, 4, 4, 4])
        # 规格的 script 声明必须带上本板，否则 role index --check 会报三方不一致
        for index in ROSTER:
            spec = _role_spec(index)
            self.assertIn("长夜险恶", spec.get("script") or [], spec["name"])

    def test_no_traveler_or_legend_leftover(self) -> None:
        for index in ROSTER:
            spec = _role_spec(index)
            self.assertNotIn(spec["team"], ("legend", "journey"), spec["name"])
            self.assertLessEqual(index, 300, spec["name"])
        # 传奇 / 奇遇不手写进板 20：仍由 BOTC_BoardLegacyAddAll() 统一挂
        self.assertIn("g_boardLegacyN[20] = 0;", self.text)
        self.assertNotIn("g_boardLegacy[(20 * 8)", self.text)
        self.assertIn("BOTC_BoardLegacyAddAll(173);", self.text)

    # ── 选板入口 ──────────────────────────────────────────────────────────
    def test_folk_page_slot_maps_to_board_20(self) -> None:
        body = _function_body(self.text, "BOTC_BoardAtSlot")
        folk = body[body.index("if (g_boardPage == 2) {") :]
        folk = folk[: folk.index("if (g_boardPage == 3) {")]
        slots = {
            int(slot): int(board)
            for slot, board in re.findall(
                r"if \(slot == (\d+)\) \{\s*return (-?\d+);", folk
            )
        }
        # 合并后槽位：9 = 18 毕业考试、10 = 19 环首奇景、11 = 20 长夜险恶、12 = 21 翻云覆雨
        self.assertEqual(slots[11], 20)
        self.assertEqual(slots[9], 18)
        self.assertEqual(slots[10], 19)
        self.assertEqual(slots[12], 21)
        self.assertEqual(slots[0], -1)
        # 每页仍只渲染 12 格（0..11），第 13 个槽位走第二页
        self.assertIn("for (i = 0; i < 12; i += 1) {", self.text)
        self.assertIn("return 12;                      // 2 行 \u00d7 6 列", self.text)

    # ── 封面素材 ──────────────────────────────────────────────────────────
    def test_cover_dds_matches_sibling_format(self) -> None:
        self.assertTrue(SOURCE_PNG.is_file(), "缺少板 20 封面源图")
        self.assertTrue(COVER_DDS.is_file(), "缺少板 20 封面 botc_board_cyxe.dds")
        data = read_asset(COVER_DDS)
        self.assertEqual(data[:4], b"DDS ")
        _, _, height, width = struct.unpack("<4I", data[4:20])
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(struct.unpack_from("<I", data, 28)[0], 0)    # 单 mip（未置 MIPMAPCOUNT）
        self.assertEqual(struct.unpack_from("<I", data, 84)[0], 0)    # 未压缩
        self.assertEqual(struct.unpack_from("<I", data, 88)[0], 32)   # BGRA 32 位
        self.assertEqual(len(data), 128 + 256 * 256 * 4)


if __name__ == "__main__":
    unittest.main()
