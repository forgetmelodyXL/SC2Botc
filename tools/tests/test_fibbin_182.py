from __future__ import annotations

import json
import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"
SPEC_PATH = REPO_ROOT / "roles" / "role_182_fibbin.json"
WIKI_INDEX_PATH = REPO_ROOT / "docs" / "wiki" / "BOTC角色页索引.md"


def load_script() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8-sig")


def array_length(script: str, name: str) -> int | None:
    match = re.search(r"(?:int|string|bool|text)\[(\d+)\]\s+" + name + r"\b", script)
    return int(match.group(1)) if match else None


def latest_role_index(script: str) -> int:
    """已定义的最大角色索引：容量断言按它推导，不写死 182 / 183 / 5673。"""
    indices = [
        int(index)
        for index in re.findall(r'g_roleName\s*\[\s*(\d+)\s*\]\s*=\s*"', script)
    ]
    if not indices:
        raise AssertionError("脚本里没有 g_roleName 初始化")
    return max(indices)


class FibbinCapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.latest = latest_role_index(cls.script)
        cls.capacity = array_length(cls.script, "g_tipAbility")
        if cls.capacity is None:
            raise AssertionError("没有找到 g_tipAbility 声明")

    def test_tip_arrays_share_one_capacity_covering_every_role(self) -> None:
        self.assertGreaterEqual(self.capacity, self.latest + 1)
        for name in (
            "g_tipP1At",
            "g_tipP1N",
            "g_tipP2At",
            "g_tipP2N",
            "g_tipVsAt",
            "g_tipVsN",
            "g_tipBluffAt",
            "g_tipBluffN",
            "g_tipAdvAt",
            "g_tipAdvN",
            "g_tipRoleAt",
            "g_tipRoleN",
            "g_tipAbility",
            "g_tipAbilityC",
            "g_tipAbilityCDone",
        ):
            self.assertEqual(array_length(self.script, name), self.capacity, name)

    def test_role_key_covers_every_defined_role(self) -> None:
        self.assertEqual(array_length(self.script, "g_roleKey"), self.capacity)
        self.assertIn(
            f"for (i = 0; i < {self.capacity}; i += 1) {{",
            self.script,
        )

    def test_ability_category_table_covers_every_defined_role(self) -> None:
        self.assertEqual(
            array_length(self.script, "g_roleAbilCat"),
            self.capacity * 31,
        )
        self.assertIn(
            f"if ((r < 0 || r > {self.capacity - 1})) {{ return; }}", self.script
        )

    def test_index_182_fits_all_scanned_tables(self) -> None:
        self.assertGreaterEqual(array_length(self.script, "g_roleName"), 183)
        self.assertGreater(self.capacity, 182)
        self.assertGreaterEqual(
            array_length(self.script, "g_roleAbilCat"),
            self.capacity * 31,
        )



class FibbinRoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    def test_role_metadata(self) -> None:
        self.assertIn('g_roleName[182] = "骗人精";       g_roleTeam[182] = 4; g_roleAlign[182] = 0;', self.script)
        self.assertIn(
            "g_roleTag[182] = 0; g_roleTargets[182] = 0; g_roleAct[182] = 0; g_legacyOn[182] = false;",
            self.script,
        )

    def test_spec_matches_script(self) -> None:
        self.assertEqual(self.spec["index"], 182)
        self.assertEqual(self.spec["name"], "骗人精")
        self.assertEqual(self.spec["name_en"], "Fibbin")
        self.assertEqual(self.spec["team"], "legend")
        self.assertEqual(self.spec["alignment"], "good")
        self.assertEqual(self.spec["script"], [])
        self.assertEqual(self.spec["night_order"]["first"], None)
        self.assertEqual(self.spec["night_order"]["other"], None)

    def test_ability_text_is_wiki_text(self) -> None:
        self.assertIn(
            'g_tipAbility[182] = StringToText("每局游戏限一次，一名善良玩家可能会得知“有问题”的信息。");',
            self.script,
        )
        self.assertEqual(
            self.spec["text"],
            "每局游戏限一次，一名善良玩家可能会得知“有问题”的信息。",
        )

    def test_ability_text_uses_existing_key_color_path(self) -> None:
        # 能力文本保持纯文本；角色能力表统一走既有 BOTC_KeyColor 缓存，不手写上色。
        line_match = re.search(r'g_tipAbility\[182\] = StringToText\("([^"]*)"\);', self.script)
        self.assertIsNotNone(line_match)
        self.assertNotIn("TextWithColor", line_match.group(0))
        self.assertIn("g_tipAbilityC[r] = BOTC_KeyColor(g_tipAbility[r]);", self.script)

    def test_role_key_registered_without_touching_other_roles(self) -> None:
        self.assertIn('g_roleKey[182] = "每局限一次|可能|失去能力";', self.script)
        self.assertEqual(self.spec["role_keywords"], "每局限一次|可能|失去能力")

    def test_ability_categories_registered(self) -> None:
        self.assertIn("BOTC_AbilCatMark(182, 18);", self.script)
        self.assertIn("BOTC_AbilCatMark(182, 26);", self.script)
        self.assertEqual(self.spec["ability_categories"], ["能力效果干扰", "限次能力"])

    def test_detail_page_registered(self) -> None:
        self.assertIn("g_tipRoleAt[182] = 21363; g_tipRoleN[182] = 20;", self.script)
        self.assertIn("g_tipP1At[182] = 21364; g_tipP1N[182] = 1; g_tipP2At[182] = 21366; g_tipP2N[182] = 5;", self.script)
        missing = [
            index
            for index in range(21363, 21363 + 20)
            if f"g_tipLine[{index}] =" not in self.script
        ]
        self.assertEqual(missing, [])

    def test_wiki_index_row_updated(self) -> None:
        wiki = WIKI_INDEX_PATH.read_text(encoding="utf-8")
        self.assertIn(
            "| 骗人精 | Fibbin | 传奇角色 | 能力效果干扰、限次能力 | 182 | 有 | — |",
            wiki,
        )

    def test_artwork_uses_dedicated_role_icon(self) -> None:
        import struct

        artwork = self.spec["artwork"]
        self.assertEqual(artwork["role_icon"], "botc_role182.dds")
        self.assertIsNone(artwork["night_icon"])
        self.assertIn("assets/source/role_182_fibbin.png", artwork["source"])
        for marker in ("尚未提供", "未入库", "待补", "TODO"):
            self.assertNotIn(marker, artwork["source"])
        source = REPO_ROOT / "assets" / "source" / "role_182_fibbin.png"
        self.assertTrue(source.is_file())
        path = REPO_ROOT / "assets" / "game" / "botc_role182.dds"
        self.assertTrue(path.is_file())
        raw = path.read_bytes()
        if raw.startswith(b"version https://git-lfs.github.com/spec/"):
            self.skipTest("Git LFS 指针，未拉取真实 DDS")
        self.assertEqual(len(raw), 262272)
        self.assertEqual(raw[:4], b"DDS ")
        height, width = struct.unpack_from("<II", raw, 12)
        mip = struct.unpack_from("<I", raw, 28)[0]
        pf_size, _pf_flags, four_cc, bit_count = struct.unpack_from("<IIII", raw, 76)
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(mip, 0)
        self.assertEqual((pf_size, four_cc, bit_count), (32, 0, 32))


class FibbinNoAutomationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    def test_no_night_order_slot(self) -> None:
        self.assertNotIn("g_noAllFirst[182]", self.script)
        self.assertNotIn("g_noAllOther[182]", self.script)
        self.assertIn("g_roleAct[182] = 0;", self.script)
        self.assertIn("g_roleTargets[182] = 0;", self.script)

    def test_no_wake_or_ability_panel_branch(self) -> None:
        self.assertNotRegex(self.script, r"BOTC_(?:AutoWakeNext|WakeApply|SkillOpen)[^\n]*182")
        self.assertEqual(self.spec["timing"], "passive")
        self.assertEqual(self.spec["action"], "passive")
        self.assertEqual(self.spec["target"]["kind"], "none")


class FibbinBoardCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_only_board_18_lists_fibbin_candidate(self) -> None:
        # 合并后：骗人精只登记在板 18「毕业考试」的传奇候选里，1–17 / 19–21 与 101 都不写。
        self.assertIn("g_boardLegacy[(18 * 8) + 0] = 182;", self.script)
        self.assertIn("g_boardLegacyN[18] = 1;", self.script)
        self.assertNotRegex(
            self.script, r"g_boardLegacy\[\((?!18\b)\d+ \* 8\)[^\]]*\] = 182;"
        )

    def test_board_101_is_not_touched(self) -> None:
        self.assertNotIn("g_boardLegacy[(101 * 8)", self.script)
        self.assertNotIn("BOTC_BoardLegacyAddAll(182)", self.script)

    def test_board_18_default_on(self) -> None:
        # 板 18 开局默认开启：候选清单里的 182 由 BOTC_LegacyApply 的循环置 true，
        # 只有「非 18」才强制关回 false。
        start = self.script.index("void BOTC_LegacyApply (int b) {")
        body = self.script[start : self.script.index("\n}", start)]
        self.assertIn("if (b != 18) {", body)
        self.assertIn("g_legacyOn[182] = false;", body)
        self.assertNotIn("g_boardLegacyN[18] = 0;", self.script)

    def test_default_off_for_custom_and_other_presets(self) -> None:
        # 自定义剧本（7）可以勾选，但默认关闭；其余预设板连候选都没有。
        self.assertIn("if (b != 18) {", self.script)
        self.assertIn("自定义剧本（7）由说书人自行勾选、默认关闭", self.script)

    def test_custom_board_can_pick_fibbin_but_not_deal_it(self) -> None:
        start = self.script.index("bool BOTC_CustomRoleVisible (int r) {")
        visible = self.script[start : self.script.index("\n}", start)]
        self.assertNotIn("182", visible)
        self.assertIn("if (g_roleTeam[r] == 4) { g_legendN = g_legendN + 1; }", self.script)
        # 自定义剧本同步进 g_boardRole 时跳过 team 4/5，182 不会成为座位身份。
        self.assertIn("if (g_roleTeam[r] == 4 || g_roleTeam[r] == 5) {", self.script)

    def test_custom_role_icon_catalog_excludes_fibbin(self) -> None:
        start = self.script.index("void BOTC_CIconCatalogBuild () {")
        catalog = self.script[start : self.script.index("\n}", start)]
        # 2026-12-24 起传奇/奇遇候选只来自白名单，182 不在白名单里，天然不会出现。
        self.assertIn("BOTC_CIconLegendSourceRole(i)", catalog)
        self.assertNotIn("r == 182", catalog)
        start = self.script.index("int BOTC_CIconLegendSourceRole (int idx) {")
        whitelist = self.script[start : self.script.index("\n}", start)]
        self.assertIn("return 130;", whitelist)
        self.assertIn("return 176;", whitelist)
        self.assertNotIn("182", whitelist)


class FibbinMidGameBlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_role_never_enters_board_role(self) -> None:
        board_roles = re.findall(r"g_boardRole\[[^\]]+\] = (\d+);", self.script)
        self.assertNotIn("182", board_roles)

    def test_pick_gate_blocks_out_of_script_legend(self) -> None:
        self.assertIn(
            "    if (BOTC_RoleTeam(r) == 4 && !BOTC_RoleInScript(r)) {\n"
            "        return false;\n"
            "    }",
            self.script,
        )
        self.assertIn("return BOTC_RoleInScript(r) || BOTC_RoleInPlay(r);", self.script)

    def test_legacy_panel_blocks_mid_game_add(self) -> None:
        # 2026-12-25：任何剧本都只能在开局前添加或取消，局内加 / 删都拒绝并给提示。
        self.assertIn(
            "    if (r == 182 && g_started) {\n"
            '        BOTC_Notice(g_teller, "【骗人精】只能开局前添加或取消，正式开局后不能中途加入或关闭。");\n'
            "        return;\n"
            "    }",
            self.script,
        )

    def test_hag_and_summoner_still_reject_182(self) -> None:
        # 麻脸巫婆 / 召唤师原本的守卫已能挡住 182，这里锁定边界，防止以后放宽时误放行。
        self.assertIn("if (who < 1 || who > 13 || (role < 0 || role > 174)) {", self.script)
        self.assertIn("if (!BOTC_RoleIdValid(role) || BOTC_RoleTeam(role) != 3) {", self.script)


class FibbinTokenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_token_229_registered(self) -> None:
        self.assertIn(
            'g_tokName[229] = "失去能力（骗人精）"; g_tokShort[229] = "失去能力"; g_tokIcon[229] = ""; g_tokRole[229] = 182;',
            self.script,
        )

    def test_token_visibility_uses_script_boundary(self) -> None:
        branch = (
            "    if (t == 229) {\n"
            "        return !(BOTC_BoardLegacyHas(182) || BOTC_RoleInPlay(182));\n"
            "    }"
        )
        self.assertGreaterEqual(self.script.count(branch), 2)
        self.assertIn("bool BOTC_BoardLegacyHas (int r) {", self.script)

    def test_token_has_no_automation(self) -> None:
        self.assertNotRegex(self.script, r"BOTC_\w+[^\n]*g_tokName\[229\]")
