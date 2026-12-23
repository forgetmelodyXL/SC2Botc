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


class FibbinCapacityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_tip_arrays_expanded_to_183(self) -> None:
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
            self.assertEqual(array_length(self.script, name), 183, name)

    def test_role_key_expanded_to_183(self) -> None:
        self.assertEqual(array_length(self.script, "g_roleKey"), 183)
        self.assertIn("for (i = 0; i < 183; i += 1) {", self.script)

    def test_ability_category_table_expanded(self) -> None:
        self.assertEqual(array_length(self.script, "g_roleAbilCat"), 183 * 31)
        self.assertIn("if ((r < 0 || r > 182)) { return; }", self.script)

    def test_index_182_fits_all_scanned_tables(self) -> None:
        self.assertGreaterEqual(array_length(self.script, "g_roleName"), 183)
        self.assertGreaterEqual(array_length(self.script, "g_tipAbility"), 183)
        self.assertGreaterEqual(array_length(self.script, "g_roleAbilCat"), 183 * 31)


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

    def test_preset_boards_1_to_17_get_candidate(self) -> None:
        self.assertIn(
            "    // 【骗人精（182）】只挂预设板 1..17（自定义剧本 7、空板 101 与未合并的 18/19 不动），默认关闭。\n"
            "    for (b = 1; b <= 17; b += 1) {\n"
            "        if (b == 7) { continue; }\n"
            "        g_boardLegacy[(b * 8) + g_boardLegacyN[b]] = 182;\n"
            "        g_boardLegacyN[b] += 1;\n"
            "    }",
            self.script,
        )

    def test_board_101_is_not_touched(self) -> None:
        self.assertNotIn("g_boardLegacy[(101 * 8)", self.script)
        self.assertNotIn("BOTC_BoardLegacyAddAll(182)", self.script)

    def test_default_off_for_builtin_boards(self) -> None:
        self.assertIn("g_legacyOn[182] = false;        // 【骗人精（182）】内置剧本默认关闭", self.script)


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
        self.assertIn(
            "    if (r == 182 && g_started) {\n"
            '        BOTC_Notice(g_teller, "【骗人精】是传奇角色，正式开局后不能中途加入。");\n'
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
