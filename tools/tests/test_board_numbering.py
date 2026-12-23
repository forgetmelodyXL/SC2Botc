import re
import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_guard import read_asset  # noqa: E402 - 需要先补 sys.path

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
DDS = PROJECT_ROOT / "assets" / "game" / "botc_board_xili.dds"

# 读当前板子 g_boardRole 角色池的 12 条路径
ROLE_POOL_FUNCS = (
    "BOTC_NightOrderRender",
    "BOTC_KeyInPlay",
    "BOTC_FakeRandomMarks",
    "BOTC_GridPlan",
    "BOTC_GridBuildCat",
    "BOTC_RsRandomSyncOutsiders",
    "BOTC_ManInfoDreamer",
    "BOTC_TestHag",
    "BOTC_HasCustomRoleOnBoard",
    "BOTC_BoardHasRole",
    "BOTC_BluffRoll",
    "BOTC_BoardHasCustomRole",
)


def _function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\r\n", pos)
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start:text.find("\r\n}", line_end)]
        pos = line_end


class BoardNumberingTests(unittest.TestCase):
    """板号规则（2026-12-16 终版）：1–50 官方 / 51–100 半原创 DLC / 101–150 完全原创 DLC。

    三个区间连续、单表按板号索引；18 为「毕业考试」，旧 200 映射到 101（18 不再映射）。
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = SCRIPT.read_bytes()
        cls.text = cls.raw.decode("utf-8-sig")
        cls.max = int(
            re.search(
                r"BOTC_BoardMax \(\) \{\s*return (\d+);",
                _function_body(cls.text, "BOTC_BoardMax"),
            ).group(1)
        )
        cls.official = cls._ranges("BOTC_BoardIsOfficial")
        cls.half = cls._ranges("BOTC_BoardIsHalfDlc")
        cls.full = cls._ranges("BOTC_BoardIsFullDlc")

    @classmethod
    def _ranges(cls, name: str):
        body = _function_body(cls.text, name)
        return [(int(a), int(b)) for a, b in re.findall(r"b >= (\d+) && b <= (\d+)", body)]

    def valid(self, b: int) -> bool:
        return 1 <= b <= self.max

    # ── 编号区间 ───────────────────────────────────────────────────────────
    def test_ranges_match_spec(self) -> None:
        self.assertEqual(self.official, [(1, 50)])
        self.assertEqual(self.half, [(51, 100)])
        self.assertEqual(self.full, [(101, 150)])
        self.assertEqual(self.max, 150)
        dlc = _function_body(self.text, "BOTC_BoardIsDlc")
        self.assertIn("BOTC_BoardIsHalfDlc(b)", dlc)
        self.assertIn("BOTC_BoardIsFullDlc(b)", dlc)

    def test_valid_board_numbers(self) -> None:
        for b in (1, 2, 13, 17, 18, 50, 51, 100, 101, 150):
            self.assertTrue(self.valid(b), b)

    def test_invalid_board_numbers(self) -> None:
        for b in (-1, 0, 151, 200, 300):
            self.assertFalse(self.valid(b), b)

    def test_board_valid_function_accepts_18(self) -> None:
        body = _function_body(self.text, "BOTC_BoardValid")
        self.assertIn("b >= 1 && b <= BOTC_BoardMax()", body)
        self.assertNotIn("b != 18", body)
        self.assertFalse("BOTC_BoardCount" in self.text)
        self.assertIsNone(re.search(r"b > 17(?!\d)", self.text))

    # ── 容量与数据迁移 ─────────────────────────────────────────────────────
    def test_single_table_capacity(self) -> None:
        self.assertIn("int[38656]  g_boardRole;", self.text)
        self.assertIn("int[151]    g_boardRoleN;", self.text)
        self.assertIn("int[1208]   g_boardLegacy;", self.text)
        self.assertIn("int[151]    g_boardLegacyN;", self.text)
        self.assertIn("for (i = 0; i < 151; i += 1) {", self.text)
        self.assertIn("g_boardRole[(b * 256) + i]", self.text)
        # 拆表 / 槽位映射都应已删除
        self.assertNotIn("g_boardRoleOff", self.text)
        self.assertNotIn("g_boardRoleDlc", self.text)
        self.assertNotIn("BOTC_BoardSlot", self.text)
        self.assertNotIn("BOTC_BoardRoleGet", self.text)

    def test_no_declared_array_reaches_galaxy_limit(self) -> None:
        # 历史事故（CHANGELOG 2026-11-26）：单数组 >= 65536 会在运行时被截断
        for capacity, name in re.findall(
            r"^\s*(?:bool|int|string|text|fixed|byte)\s*\[\s*(\d+)\s*\]\s*(g_\w+)",
            self.text,
            re.MULTILINE,
        ):
            self.assertLess(int(capacity), 65536, f"{name}[{capacity}]")

    def test_board_101_is_placeholder_and_200_cleared(self) -> None:
        self.assertIn("g_boardRoleN[101] = 0;", self.text)
        self.assertIn("g_boardLegacyN[101] = 0;", self.text)
        for gone in ("g_boardRoleN[200]", "g_boardLegacyN[200]",
                     "g_boardRole[(200 * 256)"):
            self.assertNotIn(gone, self.text)
        # 18 = 毕业考试，角色池已接入
        self.assertIn("g_boardRoleN[18] = 25;", self.text)
        self.assertIn("g_boardRole[(18 * 256)", self.text)
        # 1..17 的既有角色池不受影响
        self.assertIn("g_boardRoleN[17] = 25;", self.text)
        self.assertIn("g_boardRole[(17 * 256)", self.text)
        # 13 号板按数量追加（嵌套写法）
        self.assertIn("g_boardRole[(13 * 256) + g_boardRoleN[13]] = i;", self.text)

    def test_legacy_boards_remap_to_101(self) -> None:
        body = _function_body(self.text, "BOTC_BoardRemapLegacy")
        self.assertIn("b == 200", body)
        self.assertNotIn("b == 18", body)
        self.assertIn("return 101;", body)
        for name in ("BOTC_BoardSelect", "BOTC_BoardStartGo", "BOTC_BoardPick"):
            self.assertIn("BOTC_BoardRemapLegacy(", _function_body(self.text, name), name)

    # ── 板名 / 封面 / 选板槽位 ─────────────────────────────────────────────
    def test_board_name_and_cover_use_101(self) -> None:
        name_body = _function_body(self.text, "BOTC_BoardName")
        self.assertIn("if (b == 101) {", name_body)
        self.assertIn('return "西西里街";', name_body)
        self.assertNotIn("西西里村", self.text)
        self.assertNotIn("if (b == 200) {", name_body)
        cover_body = _function_body(self.text, "BOTC_BoardPic")
        self.assertIn("if (b == 101) {", cover_body)
        self.assertIn('return "botc_board_xili.dds";', cover_body)
        self.assertIn("if (b == 101) { return 3; }", _function_body(self.text, "BOTC_BoardPlayerDiff"))
        self.assertIn("if (b == 101) { return 4; }", _function_body(self.text, "BOTC_BoardTellerDiff"))

    def test_board_page_maps_dlc_slot_to_101(self) -> None:
        body = _function_body(self.text, "BOTC_BoardAtSlot")
        self.assertIn("return 101;", body)
        # 18 只出现在「民间剧本」页的毕业考试槽位，不再作为旧 DLC 槽位
        self.assertIn("if (slot == 9) {\r\n            return 18;", body)
        self.assertNotIn("return 200;", body)

    def test_board_icon_asset_matches_sibling_format(self) -> None:
        # 选板页封面控件是 256×256 且 tiled = true，贴图按原始像素平铺、不缩放：
        # 只有 256×256 的封面才能 1:1 铺满整格；尺寸大于控件会被裁掉一部分。
        self.assertTrue(DDS.is_file(), "缺少 101 号剧本封面")
        data = read_asset(DDS)
        self.assertEqual(data[:4], b"DDS ")
        _, _, height, width = struct.unpack("<4I", data[4:20])
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(struct.unpack_from("<I", data, 84)[0], 0)    # 未压缩
        self.assertEqual(struct.unpack_from("<I", data, 88)[0], 32)   # BGRA 32 位
        self.assertEqual(len(data), 128 + 256 * 256 * 4)

    # ── 闸门与提示 ─────────────────────────────────────────────────────────
    def test_dlc_boards_blocked_in_board_click(self) -> None:
        body = _function_body(self.text, "BOTC_ClickDo")
        self.assertIn("if (BOTC_BoardIsDlc(b)) {", body)
        self.assertIn("的角色正在设计中", body)

    def test_dlc_boards_blocked_in_board_select(self) -> None:
        for name in ("BOTC_BoardSelect", "BOTC_BoardPick"):
            self.assertIn("BOTC_BoardIsDlc(b)", _function_body(self.text, name), name)

    def test_board_command_accepts_valid_and_rejects_dlc(self) -> None:
        body = _function_body(self.text, "BOTC_TestBoardAt")
        self.assertIn("BOTC_BoardValid(v)", body)
        self.assertIn("BOTC_BoardIsDlc(n)", body)
        self.assertIn("101 = 西西里街", self.text)
        self.assertIn("51..100 / 101..150", self.text)

    def test_role_pool_paths_use_board_valid(self) -> None:
        # 12 条角色池路径 + BOTC_LegacyApply 的传奇 / 奇遇初始化 + 角色池越界审计
        # + BOTC_BoardLegacyHas 的传奇候选剧本边界
        self.assertEqual(self.text.count("if (!BOTC_BoardValid(b)) {"), len(ROLE_POOL_FUNCS) + 3)
        self.assertIn("if (!BOTC_BoardValid(b)) {", _function_body(self.text, "BOTC_BoardPoolAudit"))
        self.assertIn("if (!BOTC_BoardValid(b)) {", _function_body(self.text, "BOTC_LegacyApply"))
        for name in ROLE_POOL_FUNCS:
            self.assertIn("if (!BOTC_BoardValid(b)) {", _function_body(self.text, name), name)


if __name__ == "__main__":
    unittest.main()
