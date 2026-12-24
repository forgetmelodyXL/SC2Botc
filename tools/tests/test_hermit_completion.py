from __future__ import annotations

import json
import re
import struct
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_guard import read_asset  # noqa: E402 - 需要先补 sys.path

SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"
SPEC_PATH = REPO_ROOT / "roles" / "role_174_hermit.json"
TOKEN_ICON_PATH = REPO_ROOT / "assets" / "game" / "botc_tk174.dds"


def load_script() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8-sig")


class HermitDetailPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8-sig"))

    def test_spec_declares_detail_page(self) -> None:
        self.assertTrue(self.spec["detail_page"])

    def test_detail_range_registered(self) -> None:
        self.assertIn("g_tipRoleAt[174] = 21335; g_tipRoleN[174] = 28;", self.script)
        self.assertIn("g_tipP1At[174] = 21336; g_tipP1N[174] = 1;", self.script)
        self.assertIn("g_tipP2At[174] = 21351; g_tipP2N[174] = 7;", self.script)

    def test_every_detail_line_exists(self) -> None:
        missing = [
            index
            for index in range(21335, 21335 + 28)
            if f"g_tipLine[{index}] =" not in self.script
        ]
        self.assertEqual(missing, [])

    def test_detail_range_next_segment_starts_after(self) -> None:
        # 隐士详情占 21335..21362；紧接的 21363 起是骗人精（182）的独立段，不能重叠。
        self.assertIn('g_tipLine[21363] = "【角色能力】"', self.script)
        self.assertIn("g_tipRoleAt[182] = 21363; g_tipRoleN[182] = 20;", self.script)

    def test_ability_section_headline(self) -> None:
        self.assertIn('g_tipLine[21336] = "你拥有所有外来者能力。[-0~1外来者]"', self.script)
        self.assertIn('g_tipLine[21351] = "【规则细节】"', self.script)


class HermitTokenIconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8-sig"))
        cls.raw = read_asset(TOKEN_ICON_PATH)

    def test_token_icon_size(self) -> None:
        self.assertEqual(len(self.raw), 128 + 48 * 48 * 4)

    def test_token_icon_header(self) -> None:
        self.assertEqual(self.raw[:4], b"DDS ")
        size, flags, height, width, pitch, depth, mips = struct.unpack("<7I", self.raw[4:32])
        self.assertEqual((size, flags), (124, 0x100F))
        self.assertEqual((height, width, pitch), (48, 48, 48 * 4))
        self.assertEqual((depth, mips), (0, 0))
        pf_size, pf_flags, fourcc, bits = struct.unpack("<4I", self.raw[76:92])
        self.assertEqual((pf_size, pf_flags, fourcc, bits), (32, 0x41, 0, 32))
        red, green, blue, alpha = struct.unpack("<4I", self.raw[92:108])
        self.assertEqual((red, green, blue, alpha), (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000))
        caps = struct.unpack("<I", self.raw[108:112])[0]
        self.assertEqual(caps, 0x1000)

    def test_token_icon_has_visible_pixels(self) -> None:
        alphas = self.raw[131::4]
        self.assertTrue(any(value > 0 for value in alphas))

    def test_token_179_points_to_icon(self) -> None:
        self.assertIn('g_tokIcon[179] = "botc_tk174.dds"', self.script)
        self.assertIn("botc_tk174.dds", self.spec["artwork"]["token_icons"])


class HermitKeywordAndCategoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8-sig"))

    def test_role_key_registered(self) -> None:
        self.assertIn('g_roleKey[174] = "获得能力|中毒|醉酒|角色变化"', self.script)

    def test_ability_category_capacity(self) -> None:
        match = re.search(r"bool\[(\d+)\]\s+g_roleAbilCat;", self.script)
        self.assertIsNotNone(match)
        indices = [
            int(index)
            for index in re.findall(r'g_roleName\s*\[\s*(\d+)\s*\]\s*=\s*"', self.script)
        ]
        self.assertTrue(indices)
        self.assertEqual(int(match.group(1)), (max(indices) + 1) * 31)

    def test_ability_category_marks(self) -> None:
        for category in (10, 19, 20):
            self.assertIn(f"BOTC_AbilCatMark(174, {category});", self.script)

    def test_spec_categories_match_marks(self) -> None:
        self.assertEqual(
            self.spec["ability_categories"],
            ["获得能力", "认知覆盖", "设置调整"],
        )

    def test_required_symbols(self) -> None:
        symbols = self.spec["implementation"]["required_symbols"]
        for symbol in ("g_tipRoleAt[174]", "g_tipRoleN[174]", "g_roleKey[174]"):
            self.assertIn(symbol, symbols)


class HermitResidualScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_xaan_initial_outsider_count(self) -> None:
        self.assertIn(
            "if (((r >= 0 && r <= 172) || r == 174) && BOTC_RoleTeam(r) == 1) {",
            self.script,
        )

    def test_limao_good_role(self) -> None:
        self.assertIn(
            "return (((r >= 0 && r <= 172) || r == 174) && "
            "(BOTC_RoleTeam(r) == 0 || BOTC_RoleTeam(r) == 1));",
            self.script,
        )

    def test_limao_evil_source_stays_closed(self) -> None:
        self.assertIn(
            "return (r >= 0 && r <= 172 && "
            "(BOTC_RoleTeam(r) == 2 || BOTC_RoleTeam(r) == 3));",
            self.script,
        )

    def test_cannibal_auto_gain(self) -> None:
        self.assertIn(
            "if (((role >= 0 && role <= 172) || role == 174 || role == 179) && "
            "role != BOTC_SeatRealRole(q)",
            self.script,
        )

    def test_mortician_takeover_guard(self) -> None:
        self.assertIn(
            "if (targetRole < 0 || (targetRole > 172 && targetRole != 174)) { return false; }",
            self.script,
        )

    def test_death_token_source(self) -> None:
        self.assertIn(
            "if ((srcRole >= 0 && srcRole <= 172) || srcRole == 174) {",
            self.script,
        )

    def test_no_broad_widening_to_174(self) -> None:
        self.assertNotIn("r <= 174 && BOTC_RoleTeam(r) == 1", self.script)
        self.assertNotIn("role <= 174 && role != BOTC_SeatRealRole(q)", self.script)
        self.assertNotIn("srcRole <= 174", self.script)


class HermitRulesAlignmentTests(unittest.TestCase):
    """钟楼百科《隐士》规则逐条对齐（2026-12-18）：死亡后能力、设置调整移除本人、相克随能力生效。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8-sig"))

    def test_dead_hermit_keeps_only_persistent_or_death_trigger(self) -> None:
        self.assertIn("if (role <= 174 && (g_roleAbilCat[(role * 31) + 21] || g_roleAbilCat[(role * 31) + 22])) {", self.script)
        # 死亡判断必须在「拥有该外来者能力」分支内部，不能把整个能力层一起关掉
        self.assertIn("if (!BOTC_SeatDead(q)) {", self.script)

    def test_ability_category_21_contains_outsider_retained(self) -> None:
        for role in (15, 83, 101):
            self.assertIn(f"BOTC_AbilCatMark({role}, 21);", self.script)
        self.assertIn("BOTC_AbilCatMark(137, 22);", self.script)

    def test_hermit_not_excluded_from_deal(self) -> None:
        # 2026-12-23 改口：隐士照常参与配板，掷到 -1 也不把他从池子里排除。
        self.assertNotIn("r == 174 && g_hermitMinus", self.script)

    def test_minus_only_reduces_other_outsiders(self) -> None:
        # 方案 A（2026-12-24）：-1 只在名额 >= 2 时生效，只剩 1 格按 -0 并把这一格留给隐士本人；
        #   名额被别的角色扣到 0 时本局没有外来者，提示里不能再出现隐士。
        self.assertIn("减少其他外来者", self.script)
        self.assertIn("外来者只剩 1 个名额，留给隐士本人", self.script)
        self.assertIn("外来者名额为 0，本局没有外来者。", self.script)
        self.assertNotIn("没有其他外来者可减", self.script)
        # 名额为 0 的那条提示不得出现隐士字样（用户 2026-12-24 收窄口径）。
        zero_line = [
            line
            for line in self.script.splitlines()
            if "外来者名额为 0，本局没有外来者。" in line
        ]
        self.assertEqual(len(zero_line), 1)
        self.assertNotIn("隐士", zero_line[0])
        self.assertNotIn("本局不带隐士", self.script)
        self.assertNotIn("隐士本场在场 → 外来者 -1 取消", self.script)

    def test_no_cap_on_outsider_count(self) -> None:
        # 「超过 4 名外来者仍全部拥有」：这份判定的本体（BOTC_HermitOutsiderAbility，真身 174
        # 与借用记录 175 共用）不得出现数量上限判断。
        start = self.script.index("bool BOTC_HermitOutsiderAbility (int q, int role) {")
        block = self.script[start:start + 900]
        self.assertNotIn("<= 4", block)
        self.assertNotIn("< 5", block)
        self.assertIn("BOTC_BoardHasRole(role)", block)

    def test_hag_cannot_create_hermit_with_heretic(self) -> None:
        self.assertEqual(self.script.count("if (role == 174 && BOTC_BoardHasRole(101)) {"), 2)
        self.assertIn("BOTC_HagApply", self.spec["implementation"]["required_functions"])
        self.assertIn("BOTC_HagApplyReal", self.script)

    def test_spec_effects_documented(self) -> None:
        ids = [effect["id"] for effect in self.spec["effects"]]
        for effect_id in (
            "grant_all_board_outsider_abilities",
            "dead_hermit_keeps_only_persistent_or_death_trigger",
            "inherited_jinx_applies_to_hermit",
            "outsider_count_minus_zero_or_one",
            "believed_role_overlay",
        ):
            self.assertIn(effect_id, ids)

    def test_spec_tests_cover_rule_points(self) -> None:
        tests = " ".join(self.spec["tests"])
        for keyword in ("超过 4 名", "死亡后", "恶魔伪装", "麻脸巫婆", "酒鬼", "1/2/3"):
            self.assertIn(keyword, tests)


if __name__ == "__main__":
    unittest.main()
