from __future__ import annotations

import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from asset_guard import read_asset  # noqa: E402 - 需要先补 sys.path
from build_map import (
    collect_local_assets,
    merge_asset_payloads,
    replace_custom_script,
    split_custom_script,
    split_trigger_custom_scripts,
    verify_packed_script,
    verify_split_map_script,
    verify_split_triggers,
)
from galaxy_check import (
    check_compiler,
    find_array_capacity_errors,
    find_forward_call_errors,
    find_literal_array_index_errors,
    find_loop_index_array_errors,
    find_reversed_array_declaration_errors,
    mask_galaxy_comments_and_strings,
    matching_brace,
    scan_galaxy,
)
from role_design import validate_spec
from role_workflow import default_spec


class BuildMapTests(unittest.TestCase):
    def test_collects_local_assets_with_relative_paths(self) -> None:
        root = Path(__file__).resolve().parent / "fixtures" / "local-assets"
        assets = collect_local_assets(root)
        self.assertEqual(
            [name for name, _ in assets],
            ["example.bin", "nested/data.dat"],
        )

    def test_merge_rejects_duplicate_asset_members(self) -> None:
        with tempfile.TemporaryDirectory() as first:
            with tempfile.TemporaryDirectory() as second:
                Path(first, "same.bin").write_bytes(b"first")
                Path(second, "same.bin").write_bytes(b"second")
                with self.assertRaisesRegex(ValueError, "素材路径冲突"):
                    merge_asset_payloads(Path(first), Path(second))

    def test_replaces_only_custom_region(self) -> None:
        generated = "\r\n".join(
            [
                "// generated head",
                "// Custom Script: BOTC_Init()",
                "//--------------------------------------------------------------------------------------------------",
                "// old source",
                "//--------------------------------------------------------------------------------------------------",
                "// Custom Script Initialization",
                "//--------------------------------------------------------------------------------------------------",
                "void InitCustomScript () {",
                "}",
                "void InitMap () {",
                "}",
                "",
            ]
        )
        source = "// new source\r\nvoid BOTC_Init () {\r\n}\r\n"
        packed = replace_custom_script(generated, source)
        self.assertIn("// generated head", packed)
        self.assertIn("// new source", packed)
        self.assertNotIn("// old source", packed)
        self.assertIn("void InitCustomScript", packed)
        self.assertEqual(verify_packed_script(packed, source), [])

    def test_rejects_duplicate_markers(self) -> None:
        generated = "\n".join(
            [
                "// Custom Script: BOTC_Init()",
                "//---",
                "// custom",
                "//---",
                "// Custom Script Initialization",
                "// Custom Script Initialization",
            ]
        )
        with self.assertRaises(ValueError):
            replace_custom_script(generated, "void BOTC_Init () {}")

    def test_split_script_keeps_only_include_in_map_script(self) -> None:
        generated = "\r\n".join(
            [
                'include "TriggerLibs/NativeLib"',
                "// Custom Script: BOTC_Init()",
                "//--------------------------------------------------------------------------------------------------",
                "// old source",
                "//--------------------------------------------------------------------------------------------------",
                "// Custom Script Initialization",
                "//--------------------------------------------------------------------------------------------------",
                "void InitCustomScript () {",
                "}",
                "void InitMap () {",
                "}",
                "",
            ]
        )
        split = split_custom_script(generated)
        self.assertIn('include "BOTC_CustomLogic"', split)
        self.assertNotIn("// old source", split)
        self.assertEqual(verify_split_map_script(split), [])

    def test_split_script_replaces_trigger_custom_source(self) -> None:
        triggers = "\r\n".join(
            [
                '<?xml version="1.0" encoding="utf-8"?>',
                "<TriggerData>",
                '    <Element Type="CustomScript" Id="12345678">',
                "        <ScriptCode>",
                "            // old source",
                "            void BOTC_Init () {",
                "            }",
                "        </ScriptCode>",
                "    </Element>",
                "</TriggerData>",
                "",
            ]
        )
        split = split_trigger_custom_scripts(triggers)
        self.assertIn('include &quot;BOTC_CustomLogic&quot;', split)
        self.assertNotIn("// old source", split)
        self.assertEqual(verify_split_triggers(split), [])


class GalaxyCheckTests(unittest.TestCase):
    def test_compiler_rejects_array_dimension_after_name(self) -> None:
        errors, _ = check_compiler(
            "void Test () {\n    bool g_bad[14];\n}\n",
            PROJECT_ROOT / "scripts" / "BOTC.galaxy",
        )
        self.assertTrue(any("e_oldStyleDimension" in item for item in errors))

    def test_compiler_rejects_unbalanced_body(self) -> None:
        errors, _ = check_compiler(
            "void Test () {\n    if (true) {\n}\n",
            PROJECT_ROOT / "scripts" / "BOTC.galaxy",
        )
        self.assertTrue(errors)

    def test_custom_role_visible_is_declared_before_sync_call(self) -> None:
        prototype = "bool   BOTC_CustomRoleVisible (int r);"
        definition = "bool BOTC_CustomRoleVisible (int r) {"
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        sync_start = source.index("void BOTC_CustomSyncBoardRoles () {")
        sync_end = source.index("void BOTC_GrantRoleOpen () {")
        sync_body = source[sync_start:sync_end]
        self.assertIn("BOTC_CustomRoleVisible(r)", sync_body)
        self.assertLess(source.index(prototype), sync_start)
        self.assertLess(sync_start, source.index(definition))

    def test_rejects_literal_array_index_past_capacity(self) -> None:
        source = (
            "int[2] g_values;\n"
            "void Test () {\n"
            "    g_values[2] = 1;\n"
            "}\n"
        )
        errors = find_literal_array_index_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_values[2]", errors[0])
        self.assertIn("容量 2", errors[0])

    def test_ignores_array_indexes_in_comments_and_strings(self) -> None:
        source = (
            "int[2] g_values;\n"
            "// g_values[9]\n"
            'string g_text = "g_values[9]";\n'
            "void Test () {\n"
            "    g_values[1] = 1;\n"
            "}\n"
        )
        self.assertEqual(find_literal_array_index_errors(source), [])

    def test_rejects_loop_index_past_capacity(self) -> None:
        source = (
            "int[3] g_roles;\n"
            "void Test () {\n"
            "    int i;\n"
            "    for (i = 0; i <= 3; i += 1) {\n"
            "        g_roles[i] = 0;\n"
            "    }\n"
            "}\n"
        )
        errors = find_loop_index_array_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_roles", errors[0])
        self.assertIn("容量 3", errors[0])

    def test_accepts_loop_index_within_capacity(self) -> None:
        source = (
            "int[4] g_roles;\n"
            "void Test () {\n"
            "    int i;\n"
            "    for (i = 0; i < 4; i += 1) {\n"
            "        g_roles[i] = 0;\n"
            "    }\n"
            "}\n"
        )
        self.assertEqual(find_loop_index_array_errors(source), [])

    def test_rejects_array_dimension_after_name(self) -> None:
        source = (
            "bool[14] g_ok;\n"
            "void Test () {\n"
            "    int[2] g_local;\n"
            "}\n"
            "bool g_bad[14];\n"
        )
        errors = find_reversed_array_declaration_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_bad", errors[0])
        self.assertIn("bool[14] g_bad;", errors[0])

    def test_ignores_array_index_statements(self) -> None:
        source = (
            "int[2] g_values;\n"
            "int Test () {\n"
            "    // int g_bad[2];\n"
            '    string s = "int g_bad[2];";\n'
            "    g_values[1] = 1;\n"
            "    return g_values[1];\n"
            "}\n"
        )
        self.assertEqual(find_reversed_array_declaration_errors(source), [])

    def test_rejects_mismatched_paired_array_capacities(self) -> None:
        source = (
            "int[3] g_jinxA;\n"
            "int[2] g_jinxB;\n"
            "string[3] g_jinxText;\n"
            "string[3] g_jinxText2;\n"
            "string[3] g_jinxText3;\n"
        )
        errors = find_array_capacity_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_jinxA[3]", errors[0])
        self.assertIn("g_jinxB[2]", errors[0])

    def test_rejects_array_reaching_galaxy_limit(self) -> None:
        source = (
            "int g_jinxCount;\n"
            "int[65536] g_jinxA;\n"
        )
        errors = find_array_capacity_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_jinxA[65536]", errors[0])
        self.assertIn("65536", errors[0])

    def test_accepts_array_below_galaxy_limit(self) -> None:
        source = "int[65535] g_jinxA;\n"
        self.assertEqual(find_array_capacity_errors(source), [])

    def test_rejects_count_larger_than_array_capacity(self) -> None:
        source = (
            "int g_jinxCount;\n"
            "int[2] g_jinxA;\n"
            "void Test () {\n"
            "    g_jinxCount = 3;\n"
            "}\n"
        )
        errors = find_array_capacity_errors(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("g_jinxCount = 3", errors[0])
        self.assertIn("容量 2", errors[0])


class RoleSpecTests(unittest.TestCase):
    def test_default_spec_has_release_checks(self) -> None:
        spec = default_spec(148, "测试", "townsfolk", "good")
        self.assertEqual(spec["schema_version"], 2)
        self.assertEqual(spec["index"], 148)
        self.assertGreaterEqual(len(spec["tests"]), 5)
        self.assertIn("state_fields", spec["implementation"])

    def test_taotie_spec_and_runtime_entrypoints_match(self) -> None:
        spec = json.loads(
            (PROJECT_ROOT / "roles" / "role_154_taotie.json").read_text(
                encoding="utf-8"
            )
        )
        errors, _ = validate_spec(spec)
        self.assertEqual(errors, [])

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            'g_roleName[154] = "饕餮"',
            "BOTC_BuildTaotie ();",
            "BOTC_TaotieSubmit (",
            "if (seen[team])",
            "BOTC_DemonStrike(p, 154, chosen[i], false);",
            'g_tokName[175] = "死亡"',
            "g_roleDeathTok[154] = 175",
            "BOTC_GoonTouch(p, chosen[i]);",
            "BOTC_WudTryTrigger(chosen[i], p)",
            "BOTC_TaotieToggle(BOTC_SeatPid(p), q);",
            "g_cpTaotie = (demonPick == 154);",
            "g_cpTaotie = g_rsPick[154];",
            "g_noAllOther[154] = 63;",
        ):
            self.assertIn(marker, source)

    # 148..163 里这四张 token 图按设计不存在：P0 孤儿素材清理时删掉了
    # botc_tk149 / botc_tk150 / botc_tk156 / botc_tk158（脚本 g_tokIcon /
    # g_roleDeathTok 从未引用，156 / 157 槽位复用 botc_tk129、158 / 159 复用
    # botc_tk133；见 CHANGELOG 2026-12-19「P0 · 孤儿素材清理」），不要补回断言。
    NO_TOKEN_ICON_BY_DESIGN = frozenset({149, 150, 156, 158})

    def test_recent_role_dds_use_uncompressed_rgba_format(self) -> None:
        for index in range(148, 164):
            for prefix, size in (("role", 128), ("night", 85), ("tk", 48)):
                if prefix == "tk" and index in self.NO_TOKEN_ICON_BY_DESIGN:
                    continue
                path = (
                    PROJECT_ROOT
                    / "assets"
                    / "game"
                    / f"botc_{prefix}{index}.dds"
                )
                raw = read_asset(path)
                self.assertEqual(raw[:4], b"DDS ")
                self.assertEqual(struct.unpack_from("<I", raw, 84)[0], 0)
                self.assertEqual(struct.unpack_from("<I", raw, 88)[0], 32)
                self.assertEqual(len(raw), size * size * 4 + 128)

    def test_execution_variants_use_standard_uncompressed_dds_headers(self) -> None:
        for name in ("botc_exec_blue.dds", "botc_exec_black.dds"):
            with self.subTest(texture=name):
                data = read_asset(PROJECT_ROOT / "assets" / "game" / name)
                self.assertEqual(data[:4], b"DDS ")
                self.assertEqual(struct.unpack_from("<III", data, 8), (0x100F, 128, 128))
                self.assertEqual(struct.unpack_from("<I", data, 20)[0], 128 * 4)
                self.assertEqual(len(data), 128 + 128 * 128 * 4)
                pixel_format = struct.unpack_from("<8I", data, 76)
                self.assertEqual(pixel_format[:4], (32, 0x41, 0, 32))
                self.assertEqual(pixel_format[4:], (0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000))

    def test_heshang_runtime_entrypoints_match_spec(self) -> None:
        spec = json.loads(
            (PROJECT_ROOT / "roles" / "role_161_heshang.json").read_text(
                encoding="utf-8"
            )
        )
        errors, _ = validate_spec(spec)
        self.assertEqual(errors, [])

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "bool[14]    g_heshangSeatUsed;",
            "int[14]     g_heshangSeatNight;",
            "BOTC_HeshangTryBlockSelection(p, r)",
            "BOTC_HeshangTryBlockSeat(src, srcRole, q)",
            "BOTC_HeshangTryBlockSeat(d, 70, g_nodA)",
            "BOTC_HeshangDawnClear();",
            "BOTC_NoDashiiSync();",
            "BOTC_HeshangAdjacentAlive(i, q)",
            "g_heshangSeatUsed[h] = true;",
            "if (!BOTC_AbilityWorks(src, role)) {",
            "return false;                      // 刺客的刺杀明确不能被保护。",
            "g_tokRole[197] = 161;",
        ):
            self.assertIn(marker, source)

    def test_gudiao_runtime_entrypoints_match_spec(self) -> None:
        spec = json.loads(
            (PROJECT_ROOT / "roles" / "role_162_gudiao.json").read_text(
                encoding="utf-8"
            )
        )
        errors, _ = validate_spec(spec)
        self.assertEqual(errors, [])

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "int[14]     g_gdPrev;",
            "int[14]     g_gdBy;",
            "g_roleName[162]",
            "g_tokName[198]",
            "g_tokName[199]",
            "g_tokName[200]",
            "int[14]     g_gdFlightBy;",
            "g_noAllFirst[162] = 32;",
            "g_noAllOther[162] = 13;",
            "BOTC_GudiaoNextTownsfolk(p, from, dir)",
            "from = BOTC_GudiaoFlightSeat(p);",
            "g_gdFlightBy[target] = p;",
            "盘璇已移动，但蛊毒被和尚阻止",
            "if (BOTC_SeatTeam(q) != 0) {",
            "if (BOTC_SeatTrueRole(q) == 136) {",
            "BOTC_HeshangTryBlockSeat(p, 162, target)",
            "BOTC_GudiaoApply(p, change);",
            "BOTC_GudiaoDuskClear();",
            "BOTC_GudiaoSourceGone(q);",
            "if (r == 162) {",
            "if (g_miRole == 813)",
            "RandomInt(1, 100) <= g_regDisguiseChance",
        ):
            self.assertIn(marker, source)

    def test_warden_runtime_entrypoints_match_spec(self) -> None:
        spec = json.loads(
            (PROJECT_ROOT / "roles" / "role_163_warden.json").read_text(
                encoding="utf-8"
            )
        )
        errors, _ = validate_spec(spec)
        self.assertEqual(errors, [])

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "int[64]     g_wardenPick;",
            "int[14]     g_wardenBy;",
            "g_roleName[163]",
            "g_roleTargets[163] = 3;",
            "g_noAllFirst[163] = 48;",
            "g_noAllOther[163] = 69;",
            "g_tokName[201]",
            "g_tokName[202]",
            "g_tokName[204]",
            "g_deathN = 28;",
            "g_deathTok[22] = 204;",
            "g_roleDeathTok[163] = 204;",
            "if (r == 163) {",
            "BOTC_WardenResolve(p, w1, w2, w3)",
            "BOTC_WardenOpenChoice(p)",
            "BOTC_WardenKillChoice(n + 1)",
            "BOTC_WardenExecDeath(q)",
            "BOTC_WardenClear(q, true)",
            'return "选择至多三名玩家";',
        ):
            self.assertIn(marker, source)
        self.assertNotIn("典狱长至少要选择一名玩家", source)
        self.assertNotIn("if (!g_wardenAskBy", source)
        choice_start = source.index("void BOTC_WardenKillChoice (int q) {")
        choice_end = source.index("\nvoid ", choice_start + 1)
        choice = source[choice_start:choice_end]
        self.assertNotIn("g_wardenPick", choice)
        self.assertIn("BOTC_WardenKillChoice(q);", source)
        self.assertIn(
            "BOTC_MiSeatFieldsReset();\n    g_miSeat = p;\n    g_miRole = 814;",
            source,
        )

    def test_mastermind_overtime_win_is_not_overridden(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn(
            "g_lastDeadSeat = 0;       // 这次恶魔死亡已经转化为主谋加时",
            source,
        )
        self.assertIn(
            "if (!g_manualWin && !g_mmExtra && side != 0",
            source,
        )

    def test_po_decline_bypasses_demon_target_lock(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("bool BOTC_DemonTargetLocked (int p) {")
        end = source.index("\nvoid ", start)
        body = source[start:end]
        guard = body.index("if (g_poAsk[p] || g_limitedAsk[p]) {")
        role = body.index("r = BOTC_ActRoleOf(p);")
        self.assertLess(guard, role)

        cancel_start = source.index("void BOTC_SkillCancel (int p) {")
        cancel_end = source.index("\nvoid ", cancel_start)
        cancel = source[cancel_start:cancel_end]
        self.assertIn("BOTC_PoAskAnswer(p, false);", cancel)
        self.assertIn("BOTC_GudiaoAnswer(p, false);", source)

    def test_lil_monsta_and_legion_use_target_pickers(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        # 开局只做小怪宝检测；恶人频道改到小怪宝自己的夜序位再开，
        # 避免抢在夜序之前拉群（2026-11-20）。
        self.assertIn("BOTC_LmDetectNoDemon();", source)
        self.assertIn("BOTC_LmGroupChat();", source)
        self.assertNotIn(
            "BOTC_LmDetectNoDemon();\n    if (g_lmOn) {\n        BOTC_LmGroupChat();",
            source,
        )
        for marker in (
            "if (g_lmOn && q == g_lmSeat) {\n        r = 112;",
            "g_ordShow[112] = true;",   # 2026-12-20：夜序渲染改成共用 g_ordShow 集合
            # 渲染不再写表（用户 2026-12-15）：位次只在 BOTC_GrimInitData() 登记。
            "// 位次由 BOTC_GrimInitData() 唯一登记（26 / 59）；渲染不再写表（用户 2026-12-15）。",
            "g_noAllFirst[112] = 26;",
            "g_noAllOther[112] = 59;",
            "g_lmOn = true;\n        g_lmSeat = seat;",
            "void BOTC_ManualDeathOpen (int src, int role) {",
            "g_miRole = 816;",
            "BOTC_ManualDeathOpen(best, bestRole);",
            "BOTC_ManualDeathPick(q);",
            "BOTC_MarkDeathQuietSrc(q, 1, 1, g_mdRole);",
            "g_roleDeathTok[112] = 132;",
            "g_roleDeathTok[94] = 115;",
        ):
            self.assertIn(marker, source)

    def test_half_immortal_redirect_uses_dedicated_prompt(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("g_miRole = 815;", source)
        self.assertIn(
            "BOTC_HalfImmortalApply(seat, g_halfSlot, n + 1)",
            source,
        )
        half_start = source.index("bool BOTC_HalfImmortalMaybePrompt (int p) {")
        half_end = source.index("void BOTC_HalfImmortalApply (", half_start)
        half_prompt = source[half_start:half_end]
        self.assertNotIn("BOTC_SkillRender(1);", half_prompt)
        self.assertNotIn("g_skillPicking[1] = true;", half_prompt)
        self.assertNotIn("if (g_halfPick && p == 1)", source)

    def test_summoner_only_offers_demons_from_current_script(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        can_use_start = source.index("bool BOTC_SummonerCanUseRole (int role) {")
        can_use_end = source.index(
            "void BOTC_SummonerGridCatalog (int p) {", can_use_start
        )
        can_use = source[can_use_start:can_use_end]
        self.assertIn("if (!BOTC_BoardHasRole(role)) {", can_use)

        catalog_start = can_use_end
        catalog_end = source.index("int BOTC_SummonerSeat () {", catalog_start)
        catalog = source[catalog_start:catalog_end]
        self.assertIn("!BOTC_BoardHasRole(r)", catalog)

    def test_limited_ability_prompts_include_selection_type(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "string BOTC_LimitedAskText (int p, int r) {",
            'if (r == 29) { pick = "选择一个角色"; }',
            'if (r == 30) { pick = "选择一名已死亡玩家"; }',
            'if (r == 55) { pick = "选择除你以外的两名玩家"; }',
            'if (r == 56) { pick = "选择一个善良角色"; }',
            'if (r == 77) { pick = "选择一名存活玩家"; }',
            'if (r == 78) { pick = "选择恶魔或爪牙角色"; }',
            'if (r == 124) { pick = "选择一个镇民角色"; }',
            'return tag + "是否发动能力（" + pick + "）";',
            "tag = BOTC_ProxySeatTag(p);",
            "BOTC_LimitedAskText(p, r)",
            "BOTC_LimitedAskText(p, 46)",
            "BOTC_ProxySeatTag(q) + \"是否发动能力（选择自己是否醉酒）\"",
        ):
            self.assertIn(marker, source)

    def test_wudao_triggers_for_selection_and_passive_effects(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "bool BOTC_WudTryTrigger (int target, int source) {",
            "void BOTC_WudCheckSelection (int source) {",
            "BOTC_WudCheckSelection(p);",
            "BOTC_WudTryTrigger(q, src);",
            "BOTC_WudTryTrigger(t, p);",
            "BOTC_WudTryTrigger(g_nodA, d);",
            "BOTC_WudTryTrigger(g_nodB, d);",
            "BOTC_WudTryTrigger(q, d);",
            "BOTC_WudTryTrigger(who, m);",
            "BOTC_WudTryTrigger(i, demon);",
            "BOTC_WudTryTrigger(i, q);",
            "BOTC_WudTryTrigger(q, p);",
            "BOTC_WudTryTrigger(n1, k);",
            "BOTC_WudTryTrigger(pick, who);",
            "原效果仍会继续结算",
        ):
            self.assertIn(marker, source)

    def test_painted_skin_revives_visible_death_and_restores_zombuul_life(self) -> None:
        spec = json.loads(
            (PROJECT_ROOT / "roles" / "role_155_paintedskin.json").read_text(
                encoding="utf-8"
            )
        )
        errors, _ = validate_spec(spec)
        self.assertEqual(errors, [])
        self.assertEqual(spec["other_night_order"], 21)

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "wasZombuulFake = g_zombFake[q];",
            "!BOTC_PublicDead(q) && !BOTC_SeatDead(q)",
            "带有选择标记且广场显示为死亡",
            "BOTC_LivingCorpseRevive(q);",
            "wasLivingCorpse = g_liveCorpse[q];",
            "wasVisibleDead = (BOTC_PublicDead(q) || g_zombFake[q]);",
            "g_noAllOther[155] = 21;",
            "if (wasLivingCorpse || wasVisibleDead) {",
            "首次死亡能力与画皮攻击互相抵消",
        ):
            self.assertIn(marker, source)
        hook_start = source.index("int BOTC_SkinDeathHook (int q) {")
        hook_end = source.index("void BOTC_SkinChoose (int p, int q) {", hook_start)
        hook = source[hook_start:hook_end]
        self.assertIn("BOTC_LivingCorpseRevive(q);", hook)
        self.assertIn("BOTC_SkinReviveAfter(q);", hook)
        self.assertIn("g_skinNoRefresh = true;", source)
        self.assertNotIn("BOTC_RestoreOneShot(q);", hook)

    def test_recent_minion_and_demon_names_are_colored_in_chat(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        # 【2026-12-24 阵营配色收口】颜色改为从统一调色板取（BOTC_TeamColor），
        #   阵营色号不再写在关键词表里；色号与一致性由 test_team_palette.py 锁定。
        for marker in (
            'BOTC_PutWord(t, "饕餮", BOTC_TeamColor(3))',
            'BOTC_PutWord(t, "蛊雕", BOTC_TeamColor(2))',
            'BOTC_PutWord(t, "典狱长", BOTC_TeamColor(3))',
        ):
            self.assertIn(marker, source)


class BoardCategoryTests(unittest.TestCase):
    def test_cheng_shuang_cheng_dui_board_and_huadeng_category(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("if (g_boardPage == 3)", source)
        self.assertIn("g_boardPage = 1;", source)
        self.assertIn("g_boardTabOfficial = BOTC_NewButton", source)
        self.assertIn(
            'g_boardTabFolk = BOTC_NewButton(g_boardDlg, 220, 48, 280, 24, "民间剧本");',
            source,
        )
        self.assertIn(
            'g_boardTabHuadeng = BOTC_NewButton(g_boardDlg, 220, 48, 520, 24, "华灯初上");',
            source,
        )
        # 风雅集位于华灯初上第一格，成双成对紧随其后。
        self.assertIn("if (slot == 0) {\n            return 10;", source)
        self.assertIn("if (slot == 1) {\n            return 14;", source)
        self.assertIn('return "成双成对";', source)
        self.assertIn('return "botc_board_cscd.dds";', source)
        self.assertIn("g_boardRoleN[14] = 25;", source)

        roles = {
            int(slot): int(role)
            for slot, role in re.findall(
                r"g_boardRole\[\(14 \* 256\) \+ (\d+)\]\s*=\s*(\d+);",
                source,
            )
        }
        self.assertEqual(
            [roles[index] for index in range(25)],
            [
                76, 22, 115, 72, 151, 24, 73, 25, 7, 28, 54, 30, 77,
                38, 152, 61, 82,
                65, 153, 19, 93,
                154, 45, 134, 70,
            ],
        )

        cover = PROJECT_ROOT / "assets" / "game" / "botc_board_cscd.dds"
        raw = read_asset(cover)
        self.assertEqual(raw[:4], b"DDS ")
        self.assertEqual(struct.unpack_from("<I", raw, 84)[0], 0)
        self.assertEqual(struct.unpack_from("<I", raw, 88)[0], 32)
        self.assertEqual(len(raw), 256 * 256 * 4 + 128)

    def test_yihua_board_roster_and_cover(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("int BOTC_BoardMax () {", source)
        self.assertIn('return "移花接木";', source)
        self.assertIn('return "botc_board_yhjm.dds";', source)
        self.assertIn("if (slot == 2) {\n            return 15;", source)
        # 华灯初上分类：移花接木、各怀鬼胎、牵丝戏依次位于第 3、4、5 格
        self.assertIn("if (slot == 3) {\n            return 16;", source)
        self.assertIn("if (slot == 4) {\n            return 17;", source)
        self.assertIn("if (!BOTC_BoardValid(g_boardSel)) {", source)
        # 【2026-11-22】入殓师 × 痢蛭：改成天亮统一公布
        self.assertIn("BOTC_MarkDeathRowTok(q, BOTC_DeathRowOf(1, 0), -1, false);", source)
        # 【2026-11-22】悟道者「以为的外来者」只能来自本剧本
        self.assertIn("悟道者 · 认知外来者等概率", source)
        self.assertIn("g_boardRoleN[15] = 25;", source)

        roles = {
            int(slot): int(role)
            for slot, role in re.findall(
                r"g_boardRole\[\(15 \* 256\) \+ (\d+)\]\s*=\s*(\d+);",
                source,
            )
        }
        self.assertEqual(
            [roles[index] for index in range(25)],
            [
                50, 5, 116, 159, 24, 156, 161, 128, 105, 27, 28, 158, 74,
                160, 37, 38, 157,
                93, 155, 162, 39,
                44, 154, 121, 163,
            ],
        )

        for path, size in (
            (PROJECT_ROOT / "assets" / "source" / "board_15_yihua.png", (550, 248)),
            (PROJECT_ROOT / "assets" / "game" / "botc_board_yhjm.dds", (256, 256)),
        ):
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 0)
        raw = read_asset(
            PROJECT_ROOT / "assets" / "game" / "botc_board_yhjm.dds"
        )
        self.assertEqual(raw[:4], b"DDS ")
        self.assertEqual(struct.unpack_from("<I", raw, 12)[0], size[0])
        self.assertEqual(struct.unpack_from("<I", raw, 16)[0], size[1])
        self.assertEqual(struct.unpack_from("<I", raw, 84)[0], 0)
        self.assertEqual(struct.unpack_from("<I", raw, 88)[0], 32)
        self.assertEqual(len(raw), 256 * 256 * 4 + 128)


    def test_hermit_174_is_included_in_rs_only(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        def body(signature: str) -> str:
            start = source.index(signature)
            opening = source.index("{", start)
            closing = matching_brace(source, opening)
            self.assertGreater(closing, opening)
            return source[start : closing + 1]

        standard = body("bool BOTC_RsStandardRole (int r)")
        self.assertIn("r <= 172", standard)
        self.assertIn("r == 174", standard)
        self.assertNotIn("r <= 174", standard)

        selectable = body("bool BOTC_RsSelectableRole (int r)")
        self.assertIn("BOTC_RsStandardRole(r)", selectable)
        # 角色 ID 区间（2026-12-16）：自定义角色 301..500，统一走 BOTC_RoleIsCustom
        self.assertIn("BOTC_RoleIsCustom(r)", selectable)

        picked = body("int BOTC_RsPickedCount (int team)")
        sync = body("void BOTC_RsRandomSyncOutsiders ()")
        self.assertIn("BOTC_RsSelectableRole(r)", picked)
        self.assertGreaterEqual(sync.count("BOTC_RsSelectableRole(r)"), 4)

        open_body = body("void BOTC_RsOpen (int p)")
        self.assertIn("for (r = 0; r <= c_roleIdMax; r += 1)", open_body)
        self.assertIn("BOTC_RsSelectableRole(r)", open_body)

        random_body = body("void BOTC_RsRandom (int p)")
        self.assertIn("if (!BOTC_RsSelectableRole(r))", random_body)

        apply_body = body("void BOTC_RsApply (int p)")
        self.assertIn("for (r = 0; r <= c_roleIdMax; r += 1)", apply_body)
        self.assertIn("BOTC_RsSelectableRole(r) && g_rsPick[r]", apply_body)

        # 全员追忆仍由 i >= 151 的政策排除 174，不能随 Rs 一起放宽。
        self.assertIn("if (i >= 151)", source)
        self.assertIn("for (i = 0; i <= 172; i += 1)", source)

    def test_lamplighter_176_announces_jinxes_at_game_start(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        def body(signature: str) -> str:
            start = source.index(signature)
            opening = source.index("{", start)
            closing = matching_brace(source, opening)
            return source[start : closing + 1]

        announce = body("void BOTC_LegacyAnnounce ()")
        self.assertIn("if (g_legacyOn[176])", announce)
        self.assertIn("g_jinxOwner[i] != 176", announce)
        self.assertIn("BOTC_JinxShown(i)", announce)
        self.assertIn(
            'BOTC_PubAnnounceWrap("【" + BOTC_JinxTitle(i) + "】", body);',
            announce,
        )

    def test_test_mode_auto_by_headcount(self) -> None:
        # 2026-12-23：测试模式改为按人数自动常驻（<6 开启 / >=6 关闭），按钮与手动开关已删除。
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        def body(signature: str) -> str:
            start = source.index(signature)
            opening = source.index("{", start)
            closing = matching_brace(source, opening)
            return source[start : closing + 1]

        on = body("bool BOTC_TestSoloOn ()")
        self.assertIn("BOTC_HumanN() < 6", on)
        self.assertNotIn("g_specTestBtn", source)
        self.assertNotIn("BOTC_TestModeToggle", source)

    def test_wudao_bias_fallback_excludes_roles_in_play(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("        // 【悟道者 · 认知外来者等概率】")
        end = source.index("    // 【气球驾驶员（72）】", start)
        block = source[start:end]

        self.assertIn(
            "if (g_scrUsed[pick] && !(g_athDeal && !BOTC_DealRoleSingleton(pick))) { continue; }",
            block,
        )
        self.assertIn("if (wudRole < 0 && !g_athDeal) {", block)
        self.assertIn("pick = BOTC_PickBoardRole(0);", block)
        self.assertIn("while (pick == 72 || pick == 73 || pick == 83) {", block)
        self.assertIn("g_mark[(g_teller * 14) + wudSeat] = pick + 1;", block)
        self.assertIn("g_scrUsed[wudRole] = true;", block)


class LogViewerTests(unittest.TestCase):
    def test_player_picker_rebuilds_for_current_seats(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        start = source.index("void BOTC_LogPickStart (int p) {")
        end = source.index("void BOTC_LogPickRender (int p) {", start)
        picker_start = source[start:end]

        self.assertIn("BOTC_LogPickRender(p);", picker_start)
        # 【防报错】（用户 2026-11-18）：打开当拍列表还没就绪，选中行改由下一拍
        #   BOTC_LogMenuTick 执行，这里只记录目标行；行号从 1 起算，不能再减 1。
        self.assertIn("g_logPickSel[p] = row;", picker_start)
        self.assertNotIn("g_logPickSel[p] = row - 1;", picker_start)
        self.assertNotIn(
            "DialogControlSelectItem(g_logPickList, PlayerGroupSingle(p), 0);",
            picker_start,
        )
        self.assertNotIn("g_logPickFilled", source)


class SkillPanelRoutingTests(unittest.TestCase):
    def test_skill_clicks_use_control_and_current_player_mapping(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        self.assertIn("int BOTC_SkillControlOwner (int c)", source)
        self.assertIn("int BOTC_SkillPickerForPlayer (int p)", source)
        self.assertIn("if (BOTC_SkillClickControl(p, c))", source)
        self.assertIn("q = BOTC_SkillPickerForPlayer(p);", source)
        self.assertIn("!g_skillPicking[p] && !g_limitedAsk[p]", source)


class LegionRecognitionTests(unittest.TestCase):
    def test_legion_receives_all_good_seats(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("bool BOTC_LegionRecognize () {")
        end = source.index("\n}\n", start) + 3
        function = source[start:end]

        self.assertIn("BOTC_SeatAlign(q) != 0", function)
        self.assertIn("BOTC_InfoSend(q, msg, \"军团\");", function)
        self.assertIn("BOTC_SeatTrueRole(q) != 94", function)
        self.assertIn(", 19);", function)
        self.assertIn("g_lgPend = true;", function)
        self.assertIn("BOTC_LegionRecognize();", source)
        self.assertNotIn("BOTC_LegionMarkFor", function)


class HadiRevivalTests(unittest.TestCase):
    def test_hadi_revival_waits_for_dawn(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("void BOTC_HdResolve () {")
        end = source.index("void BOTC_HdKill (int t) {", start)
        resolve = source[start:end]

        self.assertNotIn("BOTC_DeathToggle(t, 0, 0)", resolve)
        self.assertIn("保留复活标记，天亮统一公布", resolve)
        self.assertIn(
            "+ 113]) {\n            continue;\n        }\n        if (!BOTC_PublicDead(q))",
            source,
        )
        self.assertIn(
            "g_tokOn[(((g_teller * 14) + q) * 256) + 113] = false;",
            source,
        )


class PendingReviveTests(unittest.TestCase):
    def test_pending_revive_is_alive_at_night_but_waits_for_dawn(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("bool BOTC_PendingRevive (int q) {")
        end = source.index("bool BOTC_SeatDead (int q) {", start)
        pending = source[start:end]

        for token in ("+ 42]", "+ 43]", "+ 113]"):
            self.assertIn(token, pending)
        self.assertIn("if (BOTC_PendingRevive(q))", source)
        self.assertIn("if (g_zombFake[q] || BOTC_SeatDead(q))", source)
        self.assertIn("if (!BOTC_PublicDead(q))", source)
        self.assertIn(
            "新的死亡覆盖这次复活",
            source,
        )


class GameStartLogTests(unittest.TestCase):
    def test_logs_clear_when_countdown_finishes_but_not_on_cancel(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        start = source.index("void BOTC_GameStartGo () {")
        end = source.index("void BOTC_ClearAllLogs () {", start)
        game_start = source[start:end]
        self.assertLess(
            game_start.index("BOTC_ClearAllLogs();"),
            game_start.index('BOTC_PeriodRecord("---- 第1夜（游戏正式开始）----");'),
        )

        cancel_start = source.index("void BOTC_GameStartCancel () {")
        cancel_end = source.index("\n}\n", cancel_start)
        cancel = source[cancel_start:cancel_end]
        # 倒计时归零进入首夜时由 GameStartGo 清空一次；取消或中止开局保留当前聊天日志。
        self.assertEqual(game_start.count("BOTC_ClearAllLogs();"), 1)
        self.assertEqual(cancel.count("BOTC_ClearAllLogs();"), 0)


class IntroNameFlowTests(unittest.TestCase):
    def test_board_selection_starts_name_phase_before_seat_assignment(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        board_finish = source[source.index("void BOTC_BoardFinish (int b) {"):]
        board_finish = board_finish[: board_finish.index("\n}\n") + 3]
        self.assertIn("BOTC_IntroBegin();", board_finish)

        enter_script = source[source.index("void BOTC_EnterScript (bool assignNames) {"):]
        enter_script = enter_script[: enter_script.index("\n}\n") + 3]
        self.assertLess(
            enter_script.index("BOTC_ShuffleSeats();"),
            enter_script.index("BOTC_AssignRandomNames();"),
        )
        self.assertLess(
            enter_script.index("BOTC_AssignRandomNames();"),
            enter_script.index("BOTC_ClearAllLogs();"),
        )

        self.assertEqual(source.count("BOTC_ShuffleSeats();"), 1)
        self.assertEqual(source.count("BOTC_AssignRandomNames();"), 1)
        board_open = source[source.index("void BOTC_BoardOpen () {"):]
        board_open = board_open[: board_open.index("\n}\n") + 3]
        # 【取消人机座位】（用户 2026-11-18）：选板页不再给玩家 1 的电脑座位自动选板 / 开局。
        self.assertNotIn("BOTC_P1IsComputer", source)
        self.assertIn("BOTC_BoardSelect(b);", source)
        self.assertIn("g_boardStartBtn = BOTC_NewButton(g_boardDlg, 280, 50, 1600, 930", source)
        # 【16:10 收边】（用户 2026-12-21）：开局倒计时改右锚点，1920 下右边缘 1900，不再右溢。
        self.assertIn("DialogSetPosition(g_tmShowDlg, c_anchorTopRight, 20, 990);", source)
        self.assertIn("DialogSetPosition(g_tmShowDlg, c_anchorCenter, 0, 110);", source)
        self.assertIn("BOTC_FixedCountdownStop();", source)
        self.assertIn("if (!g_boardOpen || g_boardFade < 4 || g_cOpen)", source)
        self.assertIn("g_seatInfoLbl = BOTC_NewLabel(g_boardDlg, 900, 36, 980, 1000", source)
        self.assertIn('StringToText("取消")', source)
        self.assertIn("BOTC_BoardStartCancel();", source)
        self.assertIn("TimerStart(g_tIntro, 30.0, false, c_timeGame);", source)
        self.assertIn("TimerStart(g_tStartCd, 1.0, true, c_timeGame);", source)
        self.assertIn("g_startCdSec = g_startCdSec - 1;", source)
        count_render = source[source.index("void BOTC_BoardStartCdRender () {"):]
        count_render = count_render[: count_render.index("\n}\n") + 3]
        self.assertNotIn("DialogSetVisible", count_render)
        self.assertIn("输入名字后点击【确认】", source)
        self.assertIn("取名阶段禁止聊天", source)
        self.assertIn("不能发言，请在屏幕中央输入框填写名字后点击【确认】。", source)
        self.assertIn('g_namePool[4]  = "泰凯斯"', source)
        self.assertIn("BOTC_NameCharCount(visible) > 7", source)
        self.assertIn("bool BOTC_ValidColorName (string s) {", source)
        self.assertIn("BOTC_ValidColorName(name)", source)
        self.assertIn("BOTC_IsHexChar(StringSub(code, j, j))", source)
        self.assertIn("bool BOTC_NameUsesOfficialName (string s)", source)
        self.assertIn("if (BOTC_NameSame(s, g_namePool[i]))", source)
        self.assertIn("return BOTC_ChatNoColor(s);", source)
        self.assertIn(
            "BOTC_NameSame(g_introName[q], visible)",
            source,
        )
        self.assertIn("positions[m] = i;", source)
        self.assertIn("g_who[positions[i]] = people[i];", source)
        self.assertIn('if (p == g_teller) {\n        BOTC_Notice(p, "说书人保持战网名', source)
        self.assertIn(
            "DialogSetVisible(g_chatDlg[p], PlayerGroupSingle(p), true);",
            source,
        )
        self.assertIn("BOTC_IntroTryMsg(p, msg);", source)
        self.assertIn("libNtve_gf_DialogItemEditValue(g_introEdit, p)", source)
        self.assertIn("void BOTC_IntroConfirm (int p) {", source)
        self.assertIn("if (!g_introHinted[p])", source)
        self.assertIn(
            'StringToText("请等待其他玩家设置名称。")',
            source,
        )
        self.assertIn(
            'StringToText("说书人 [") + TextWithColor(BOTC_SeatNameText(1),',
            source,
        )
        intro_begin = source[source.index("void BOTC_IntroBegin () {"):]
        intro_begin = intro_begin[: intro_begin.index("\n}\n") + 3]
        self.assertIn("BOTC_ClearAllLogs();", intro_begin)
        self.assertLess(
            intro_begin.index("BOTC_ClearAllLogs();"),
            intro_begin.index("TimerStart(g_tIntro, 30.0, false, c_timeGame);"),
        )
        custom_show = source[source.index("void BOTC_CustomShowEditor () {"):]
        custom_show = custom_show[: custom_show.index("\n}\n") + 3]
        self.assertIn(
            "DialogControlSetVisible(g_boardStartBtn, PlayerGroupAll(), false);",
            custom_show,
        )
        self.assertIn("g_dispName[p] = name;", source)
        self.assertIn("BOTC_ResetPlayerNames();", board_open)

        cancel_start = source[source.index("void BOTC_GameStartCancel () {"):]
        cancel_start = cancel_start[: cancel_start.index("\n}\n") + 3]
        self.assertNotIn("BOTC_ResetPlayerNames();", cancel_start)

        win_finalize = source[source.index("void BOTC_WinFinalize (int side, string why1, string why2) {"):]
        win_finalize = win_finalize[: win_finalize.index("\n}\n") + 3]
        self.assertIn("BOTC_ResetPlayerNames();", win_finalize)

    def test_blacklist_and_special_character_checks_use_visible_name(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        def function_body(signature: str) -> str:
            match = re.search(re.escape(signature) + r" \{(.*?)\n\}", source, re.S)
            self.assertIsNotNone(match, signature)
            return match.group(1)

        entries = re.findall(r'g_nameBanned\[(\d+)\]\s*=\s*"([^"]+)";', source)
        self.assertEqual(entries, [])
        self.assertIn("string[86]   g_nameBanned;", source)
        self.assertIn("g_nameBannedN = 0;", source)

        pool_init = function_body("void BOTC_NamePoolInit ()")
        self.assertLess(
            pool_init.index("BOTC_NameBlacklistInit();"),
            pool_init.index("g_namePool[0]"),
        )
        banned = function_body("bool BOTC_NameBanned (string s)")
        self.assertIn("StringFind(s, g_nameBanned[i], false) >= 0", banned)
        chars = function_body("bool BOTC_NameCharsValid (string s)")
        self.assertIn(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
            chars,
        )
        self.assertIn("if (i + 2 > n)", chars)
        self.assertIn("StringLength(ch) != 3", chars)
        self.assertIn('StringCompare(ch, "一", true) < 0', chars)
        self.assertIn('StringCompare(ch, "鿿", true) > 0', chars)

        try_name = function_body("void BOTC_IntroTryName (int p, string name)")
        self.assertIn(
            'if (StringFind(visible, " ", false) >= 0 || StringFind(visible, "　", false) >= 0)',
            try_name,
        )
        self.assertIn('BOTC_Notice(p, "名字不能包含空格，请换一个。");', try_name)
        self.assertIn("最多 7 个字，不能包含空格", source)
        ordered_contract = [
            "if (!BOTC_ValidColorName(name))",
            "visible = BOTC_NameVisibleText(name);",
            'if (StringFind(visible, " ", false) >= 0 || StringFind(visible, "　", false) >= 0)',
            "BOTC_NameUsesOfficialName(visible)",
            "BOTC_NameIsSmallNumber(visible)",
            "BOTC_NameIsOtherBattleName(p, visible)",
            "BOTC_NameSame(g_introName[q], visible)",
            "if (!BOTC_NameCharsValid(visible))",
            "if (BOTC_NameBanned(visible))",
            "g_introName[p] = name;",
        ]
        positions = [try_name.index(token) for token in ordered_contract]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("BOTC_NameCharCount(name)", try_name)
        self.assertNotIn("BOTC_NameUsesOfficialName(name)", try_name)
        self.assertNotIn("BOTC_NameIsSeatNumber(name)", try_name)
        self.assertNotIn("BOTC_NameIsTellerName(name)", try_name)
        self.assertNotIn(
            "BOTC_NameVisibleText(g_introName[q]) == BOTC_NameVisibleText(name)",
            try_name,
        )

    def test_random_color_button_is_disabled(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn('StringToText("请等待其他玩家设置名称。")', source)
        self.assertNotIn("g_introColorBtn2", source)
        self.assertNotIn("可用下方【随机彩色】", source)
        self.assertNotIn("已开启随机彩色名字", source)
        self.assertNotIn('StringToText("随机彩色（已选）")', source)


class AmnesiaViewTests(unittest.TestCase):
    def test_player_identity_masks_before_start_until_guess(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        role_view = source[source.index("int BOTC_PlayerRoleView (int seat, int roleIdx) {"):]
        role_view = role_view[: role_view.index("\n}\n") + 3]
        self.assertIn("!g_guessRoleDone[g_who[seat]]", role_view)
        self.assertIn("g_nightNum == 0", role_view)

        sync = source[source.index("void BOTC_AmnesiaSyncSeat (int seat, int roleIdx) {"):]
        sync = sync[: sync.index("\n}\n") + 3]
        self.assertIn("BOTC_PlayerRoleView(seat, roleIdx)", sync)


class LogIdentityTests(unittest.TestCase):
    def test_log_names_follow_naming_mode_and_replay_uses_battle_ids(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        # 【日志名字跟随取名模式】（用户 2026-11-18）：正文默认按当前取名模式替换，
        #   复盘（g_logRealName）与说书人自己的日志才强制使用真实战网名。
        line_text = source[source.index("text BOTC_LogLineText (int viewer, string line, int who) {"):]
        line_text = line_text[: line_text.index("\n}\n") + 3]
        self.assertIn("if (viewer == g_teller || g_logRealName[viewer])", line_text)
        self.assertIn("BOTC_RealNameSubstText(viewer, t)", line_text)
        self.assertIn("BOTC_NameSubstText(t)", line_text)

        battle = source[source.index("text BOTC_BattleNameText (int pid) {"):]
        battle = battle[: battle.index("\n}\n") + 3]
        self.assertIn("PlayerName(pid)", battle)
        self.assertIn("g_leftNameP[pid]", battle)

        display = source[source.index("text BOTC_PlayerDisplayName (int pid) {"):]
        display = display[: display.index("\n}\n") + 3]
        self.assertIn("if (g_boardOpen)", display)
        self.assertIn("if (g_gameOver)", display)
        self.assertIn("if (pid == g_teller)", display)
        self.assertIn("BOTC_BattleNameText(pid)", display)

        # 【日志统一拆行】（用户 2026-11-13）：日志列表统一走 BOTC_LogAddLine，
        #   由它内部调用 BOTC_LogLineText 做名字替换并处理超宽换行。
        # 【流式读取】（用户 2026-11-18）：普通日志只有 LogStreamStep 一个出口，
        #   复盘另有 LogTaskStep，其余来源不再各自拼列表项。
        # 【统一出口】（用户 2026-11-20）：所有 g_logList 写入必须位于 BOTC_LogAddLine
        #   函数体内，不能有来源直接往列表里塞未经名字替换 / 超宽拆行的裸文本。
        #   这里按字符位置校验，而不是数调用次数，避免新增第七、八个绕过点后测试仍然通过。
        clean = mask_galaxy_comments_and_strings(source)
        log_add_start = source.index("void BOTC_LogAddLine (int p, string s, int who) {")
        opening = source.index("{", log_add_start)
        log_add_end = matching_brace(clean, opening) + 1
        self.assertGreater(log_add_end, opening)
        writes = [
            match.start()
            for match in re.finditer(r"DialogControlAddItem\s*\(\s*g_logList\b", clean)
        ]
        self.assertTrue(writes, "没有找到任何 g_logList 写入")
        for offset in writes:
            line_no = source.count("\n", 0, offset) + 1
            self.assertGreaterEqual(
                offset,
                log_add_start,
                f"第 {line_no} 行直接写 g_logList，绕过了 BOTC_LogAddLine",
            )
            self.assertLess(
                offset,
                log_add_end,
                f"第 {line_no} 行直接写 g_logList，绕过了 BOTC_LogAddLine",
            )
            line_end = source.find("\n", offset)
            if line_end < 0:
                line_end = len(source)
            write_line = source[offset:line_end]
            self.assertIn(
                "BOTC_LogLineText(p,",
                write_line,
                f"第 {line_no} 行写 g_logList 时没有经过 BOTC_LogLineText",
            )
        self.assertIn("BOTC_LogAddLine(p, s, who);", source)
        stream = source[source.index("void BOTC_LogStreamStep (int p) {"):]
        stream = stream[: stream.index("\n}\n") + 3]
        self.assertIn("BOTC_LogAddLine(p,", stream)
        task = source[source.index("void BOTC_LogTaskStep (int p) {"):]
        task = task[: task.index("\n}\n") + 3]
        self.assertIn("BOTC_LogStreamStep(p);", task)
        # 【环形缓冲】（用户 2026-11-21）：读取按基准 + 环槽计算，不再直接用 i 当数组下标。
        self.assertIn("s = g_pubLog[slot];", source)
        self.assertIn("who = g_pubWho[slot];", source)
        self.assertIn("s = g_pmLog[idx];", source)


class BluffPanelRegressionTests(unittest.TestCase):
    def test_manual_bottom_right_bluff_panels_are_restored(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        teller_ui_start = source.index("void BOTC_BluffTellerUI () {")
        teller_ui_end = source.index("\n}\n", teller_ui_start)
        teller_ui = source[teller_ui_start:teller_ui_end]
        self.assertIn(
            "DialogSetVisible(g_bluffDlg, PlayerGroupSingle(g_teller), true);",
            teller_ui,
        )

        deal_start = source.index("void BOTC_Deal () {")
        deal_end = source.index("\nvoid ", deal_start + 1)
        deal = source[deal_start:deal_end]
        self.assertIn("BOTC_BluffClearForDeal();", deal)

        clear_start = source.index("void BOTC_BluffClearForDeal () {")
        clear_end = source.index("\n}\n", clear_start)
        clear_for_deal = source[clear_start:clear_end]
        self.assertIn(
            "DialogSetVisible(g_bluffDlg, PlayerGroupSingle(g_teller), true);",
            clear_for_deal,
        )

        self.assertGreaterEqual(
            source.count(
                "DialogControlSetVisible(g_bluffSeat[i], PlayerGroupSingle(g_teller), true);"
            ),
            2,
        )
        self.assertNotIn("g_lbluff", source)
        self.assertIn(
            "DialogControlSetVisible(g_specBtn, PlayerGroupSingle(g_teller), g_started || g_isNight);",
            source,
        )
        self.assertNotIn("g_specBluffBtn = BOTC_NewButton", source)
        self.assertNotIn("if (c == g_specBluffBtn)", source)


class MergeRegressionTests(unittest.TestCase):
    @staticmethod
    def _function_text(source: str, signature: str) -> str:
        start = source.index(signature)
        end = source.find("\nvoid ", start + len(signature))
        return source[start:] if end < 0 else source[start:end]

    def test_upstream_167_and_evil_party_173_coexist(self) -> None:
        taowu = json.loads(
            (PROJECT_ROOT / "roles" / "role_167_taowu.json").read_text(
                encoding="utf-8"
            )
        )
        party = json.loads(
            (PROJECT_ROOT / "roles" / "role_173_bootlegger_evil_party.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(taowu["index"], 167)
        self.assertEqual(party["index"], 173)
        self.assertEqual(validate_spec(taowu)[0], [])

        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "string[1001] g_roleName;",
            'g_roleName[167] = "梼杌";',
            'g_roleName[173] = "邪恶茶会";',
            "g_roleTeam[173] = 5;",
            "g_tipRoleAt[167] = 21024;",
            "g_tipRoleAt[173] = 21158;",
            'BOTC_PubAnnounceWrap("【私货商人·邪恶茶会】", "首个夜晚所有爪牙和恶魔将会加入邪恶茶会进行私聊。");',
        ):
            self.assertIn(marker, source)
        self.assertNotIn("g_legacyOn[167]", source)

        party = json.loads(
            (PROJECT_ROOT / "roles" / "role_173_bootlegger_evil_party.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(validate_spec(party)[0], [])
        self.assertEqual(party["night_order"]["anchor_role"], "书生")
        self.assertEqual(party["night_order"]["relation"], "after")

        auto_wake = self._function_text(source, "void BOTC_AutoWakeNext () {")
        self.assertIn("g_noAllFirst[152] = 20;", source)
        self.assertIn("partyOrd = (BOTC_NightOrder(152) * 100) + 7;", auto_wake)
        self.assertNotIn("1147", auto_wake)
        for function in (
            "BOTC_CultChoiceStep",
            "BOTC_AmneFirstNightStep",
            "BOTC_NonWakeOrderStep",
        ):
            self.assertIn(f"{function}(stepOrd)", auto_wake)
        non_wake = auto_wake.index("if (BOTC_NonWakeOrderStep(stepOrd)) {")
        party_create = auto_wake.index(
            "if (g_nightNum == 1 && g_legacyOn[173] && !g_evilPartyDone "
            "&& (best < 2 || bestOrd > partyOrd)) {"
        )
        self.assertGreater(party_create, non_wake)
        self.assertLess(party_create, auto_wake.index("g_wakeDone = true;", party_create))
        self.assertIn("g_wakeCurrentOrd = BOTC_NightOrder(152);", auto_wake)
        self.assertNotIn("首夜夜序已全部结束", source)
        self.assertNotIn("首个夜晚所有夜序结束后", source)
        self.assertIn("本局除提线木偶外的爪牙和恶魔都在这里私聊", source)

        wake_hint = self._function_text(source, "void BOTC_WakeListHint () {")
        self.assertIn(
            "if (o == BOTC_NightOrder(152) && g_nightNum == 1 && g_legacyOn[173]",
            wake_hint,
        )
        self.assertIn('base = "邪恶茶会";', wake_hint)

        # 【邪恶茶会 · 只拉真实恶魔 / 爪牙】成员按真值行真实角色阵营判定，
        # 不看「善良 / 邪恶」token：转邪恶的镇民 / 外来者不进群，提线木偶排除。
        party_create = self._function_text(source, "bool BOTC_EvilPartyCreate () {")
        self.assertIn("BOTC_IsMarionette(q)", party_create)
        self.assertIn("r = BOTC_SeatRealRole(q);", party_create)
        self.assertIn("BOTC_RoleTeam(r) != 2 && BOTC_RoleTeam(r) != 3", party_create)
        self.assertNotIn("BOTC_SeatAlign", party_create)
        self.assertNotIn("g_startEvil", party_create)

        # 【小怪宝恶人频道 · 只拉真实爪牙】恶魔、镇民、外来者都不进频道；
        # 照看者按魔典原本角色重判（134 只是覆盖），不看开局邪恶快照。
        channel = self._function_text(source, "void BOTC_LmCollect () {")
        self.assertIn("r = BOTC_SeatRealRole(q);", channel)
        self.assertIn("if (r == 112) {", channel)
        self.assertIn("r = g_mark[(g_teller * 14) + q] - 1;", channel)
        self.assertIn("if (BOTC_RoleTeam(r) != 2) { continue; }", channel)
        self.assertNotIn("BOTC_SeatAlign", channel)
        self.assertNotIn("g_startEvil", channel)
        reminder = self._function_text(source, "void BOTC_PartyRemindSend (int s) {")
        self.assertIn("g_member[(s * 14) + i]", reminder)

        text_unit_end = self._function_text(
            source, "int BOTC_TextUnitEnd (string s, int i, int n) {"
        )
        plain_width = self._function_text(source, "int BOTC_PlainWidth (string s) {")
        two_byte_check = (
            'StringSub(s, i, i + 1) == "·" || StringSub(s, i, i + 1) == "×"'
        )
        self.assertIn(two_byte_check, text_unit_end)
        self.assertIn(two_byte_check, plain_width)
        self.assertIn("return i + 1;", text_unit_end)
        self.assertIn("i = i + 2;", plain_width)

    def test_yaggababble_skip_notice_in_wake_hint(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        wake_hint = self._function_text(source, "void BOTC_WakeListHint () {")

        # 牙噶巴卜（133）白天没说秘密短语时，夜序跳过必须在夜序提示里写明原因，
        # 不能只留调试日志让说书人猜「没触发还是 bug」。
        self.assertIn("if (!BOTC_HasAbility(q, 133)) {", wake_hint)
        self.assertIn("今日未说出关键词「", wake_hint)
        self.assertIn("本夜不唤醒", wake_hint)
        # 首夜那一步要发秘密短语，本来就要唤醒，不得被这条跳过提示误报。
        self.assertIn("if (g_nightNum <= g_seatFirstNight[q]) {", wake_hint)
        # 提示只读今天的次数，不能提前清零，否则后面的 BOTC_YaggaNightReport 读不到次数。
        self.assertIn("if (g_yaggaDay == g_dayNum) {", wake_hint)
        self.assertNotIn("g_yaggaSay = 0;", wake_hint)
        self.assertNotIn("g_yaggaWord = ", wake_hint)

        report = self._function_text(source, "bool BOTC_YaggaNightReport (int seat) {")
        self.assertIn("g_yaggaSay = 0;", report)
        self.assertIn("if (BOTC_YaggaNightReport(best)) {", source)

    def test_half_orc_sync_requires_living_ability_and_good_target(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        sync = self._function_text(source, "void BOTC_HalfOrcSync () {")

        # 真身与借来的半兽人能力都可作为来源，但必须存活；失足只放在善良存活玩家身上。
        self.assertIn("BOTC_HasAbility(i, 107)", sync)
        self.assertIn("if (!g_started || !hasLiving)", sync)
        self.assertEqual(sync.count("if (!g_seatOn[i] || BOTC_SeatDead(i))"), 2)
        self.assertEqual(sync.count("if (BOTC_SeatAlign(i) != 0)"), 2)
        self.assertNotIn("BOTC_SeatRealRole(i) == 107", sync)
        self.assertNotIn("BOTC_SeatOfRole(107)", sync)

    def test_living_corpse_skill_keeps_impaired_target_flow(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        skill_works = self._function_text(source, "bool BOTC_SkillWorks (int q) {")
        skill_confirm = self._function_text(
            source, "void BOTC_SkillConfirmCore (int p) {"
        )

        self.assertIn("if (g_liveCorpse[q])", skill_works)
        self.assertNotIn("g_liveCorpse[p]", skill_confirm)
        self.assertIn("BOTC_TellSkillChoice(p, -1);", skill_confirm)
        self.assertIn("BOTC_PmStore(g_teller, s);", skill_confirm)
        self.assertIn("BOTC_ManInfoOpen(", skill_confirm)

    def test_handles_command_is_public_colored_and_replies_to_sender(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        handles = self._function_text(
            source, "void BOTC_HandleListToPm (int viewer) {"
        )

        # 仅说书人、且已进入剧本（选剧本页不响应，避免私聊关闭时误发公聊）。
        self.assertIn(
            'if (msg == "-handles") {\n'
            "        if (p == g_teller && !g_boardOpen) {\n"
            "            BOTC_HandleListToPm(p);",
            source,
        )
        self.assertNotIn('BOTC_DevPlayer(p) && msg == "-handles"', source)
        self.assertIn("BOTC_PmStorePlain(viewer,", handles)
        self.assertNotIn("BOTC_PmStorePlain(g_teller,", handles)
        # 编号按魔典座位口径输出（说书人 / [n]），所以用 lab 而不是物理座位号。
        self.assertIn('"【句柄】" + lab + " " + nm + "：" + tok', handles)
        self.assertIn("h = PlayerHandle(seat);", handles)
        self.assertIn("tok = BOTC_HandleToken(seat);", handles)
        self.assertIn('tok = "@@HL" + IntToString(seat) + "@@";', handles)
        self.assertNotIn("物理座位", handles)
        self.assertIn("PlayerGetColorIndex(pid, false)", source)
        stats = self._function_text(source, "void BOTC_StatsRender (int p) {")
        self.assertIn("PlayerName(pid)", stats)
        self.assertNotIn("BOTC_SeatNameText", stats)
        self.assertNotIn("BOTC_PlayerNameText", stats)

    def test_first_night_marionette_info_waits_for_its_action_turn(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        demon_info = self._function_text(
            source, "void BOTC_SendFirstNightDemonInfo () {"
        )
        marionette_info = self._function_text(
            source, "void BOTC_SendFirstNightMarionetteInfo () {"
        )
        evil_step = self._function_text(
            source, "bool BOTC_AutoWakeEvilStep () {"
        )

        demon_info_code = "\n".join(
            line
            for line in demon_info.splitlines()
            if not line.strip().startswith("//")
        )
        self.assertNotIn("是提线木偶", demon_info_code)
        self.assertIn("BOTC_SendMarionetteToDemons();", marionette_info)
        self.assertIn("BOTC_LunaticMarionetteAsk(lu)", marionette_info)
        self.assertIn("ord = 19;", evil_step)
        self.assertIn("BOTC_SendFirstNightMarionetteInfo();", evil_step)

    def test_lunatic_warden_is_fake_and_death_tokens_use_generic_name(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        night_order = self._function_text(source, "int BOTC_NightOrderOf (int q) {")

        self.assertIn("if (r != 163)", night_order)
        self.assertIn("if (r == 163 && !BOTC_IsLunatic(p)) {", source)
        self.assertIn(
            'g_tokName[175] = "死亡";                   '
            'g_tokShort[175] = "死亡";',
            source,
        )
        self.assertIn(
            'g_tokName[204] = "死亡";                   '
            'g_tokShort[204] = "死亡";',
            source,
        )

    def test_restored_night_order_skips_first_night_slot(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        restored = source[
            source.index("int BOTC_RestoredOrderOf (int r) {") :
            source.index("int BOTC_NightOrderOf (int q) {")
        ]
        night_order = self._function_text(source, "int BOTC_NightOrderOf (int q) {")
        body = restored[: restored.index("return -1;")]
        info_start = body.index("// ② 首夜信息位")
        minion_start = body.index("// ③ 爪牙主动功能")
        other_block = body[:info_start]
        info_block = body[info_start:minion_start]
        minion_block = body[minion_start:]

        # ① 每夜行动类（原点名 12 人 + A 组 28 人 + 小怪宝 / 利维坦 + C 组特殊占位）：
        #   复活后按各自其他夜晚位次唤醒，不再插回首夜位次。
        for r in (
            4, 5, 13, 48, 72, 116, 18, 24, 50, 56, 23,
            17, 29, 38, 40, 44, 49, 55, 65, 66, 77, 78, 96,
            100, 102, 103, 104, 105, 125, 128, 135, 139, 140, 151, 156,
            159, 162, 163, 172, 112, 127, 85, 133, 153,
        ):
            self.assertIn(f"r == {r}", other_block)
        self.assertIn("return BOTC_NoOtherOf(r);", other_block)

        # ② 首夜信息位 / 功能位（含 B 组信息类与食人魔 / 修行者 / 店小二）：仍视为首夜，改用信息锚点。
        for r in (0, 1, 2, 3, 22, 47, 76, 91, 122, 142, 164, 165, 148, 114, 115):
            self.assertIn(f"r == {r}", info_block)
        self.assertIn("return g_infoPhaseAnchorOther;", info_block)

        # ③ 镜像双子 / 寡妇 / 提线木偶 / 落难少女：改用自定义爪牙主动能力锚点。
        for r in (64, 75, 82, 93):
            self.assertIn(f"r == {r}", minion_block)
        self.assertIn("return g_minionActAnchorOther;", minion_block)
        self.assertNotIn("r == 82", other_block)

        # 落难少女：军团 94 不再收到通知；每晚在第 30 位检查，全部已知则不占位。
        renotify = source[
            source.index("int BOTC_DamselUntoldMinions () {") :
            source.index("void BOTC_BuildHd (int p) {")
        ]
        damsel_target = source[
            source.index("bool BOTC_DamselTellTarget (int q) {") :
            source.index("void BOTC_DamselDealInfo () {")
        ]
        self.assertIn("BOTC_SeatTrueRole(q) == 94", damsel_target)
        self.assertIn("BOTC_DamselTellTarget(i)", renotify)
        self.assertIn("if (g_damselTold[g_who[i]]) {", renotify)
        self.assertIn("BOTC_DamselDealInfo();", renotify)
        self.assertIn("BOTC_DamselRenotifyStep(stepOrd)", source)
        renotify_step = renotify[renotify.index("bool BOTC_DamselRenotifyStep"):]
        self.assertNotIn("g_seatFirstNight", renotify_step)

        # 书生：第 70 位（猜中后的死亡结算）保持原样，第 30 位只做「新恶魔得知书生在场」的独立补发。
        pedant_block = source[source.index("if (g_pedantInfoNight != g_nightNum) {"):]
        pedant_block = pedant_block[: pedant_block.index("// 【首夜邪恶情报安全收口】")]
        self.assertIn("pedantOrd = BOTC_NightOrder(152);", pedant_block)
        self.assertNotIn("pedantOrd = g_minionActAnchorOther;", pedant_block)
        self.assertIn("BOTC_PedantDealInfo();", pedant_block)
        pedant_step = source[
            source.index("bool BOTC_PedantTellStep (int beforeOrd) {") :
            source.index("void BOTC_FakePedantAsk () {")
        ]
        self.assertIn("g_minionActAnchorOther", pedant_step)
        self.assertIn("BOTC_PedantUntoldDemons()", pedant_step)
        self.assertIn("g_pedantKnown[i] = true;", pedant_step)
        self.assertIn("BOTC_PedantTellStep(stepOrd)", source)
        # 夜里中途新出现的恶魔不再即时补发：BOTC_PedantSyncState 只管状态，不发信息。
        pedant_sync = source[
            source.index("void BOTC_PedantSyncState () {") :
            source.index("void BOTC_SeatStateSync () {")
        ]
        self.assertNotIn("BOTC_PedantDealInfo", pedant_sync)

        # 落难少女：中途变成爪牙也不再即时补发（BOTC_DamselTellSeat 已删除），统一等第 30 位。
        self.assertNotIn("BOTC_DamselTellSeat", source)

        # 国王：g_kingKnown 记「恶魔被告知过的真国王座位」，与疯子假信息线完全解耦；不在场保持静默。
        self.assertIn("int[14]     g_kingKnown;", source)
        self.assertNotIn("g_kingFakeSeat", source)
        self.assertIn("t = g_kingKnown[x];", source)
        king_announce = source[
            source.index("void BOTC_KingAnnounce () {") :
            source.index("bool BOTC_KingTellStep (int beforeOrd) {")
        ]
        self.assertIn("g_kingKnown[i] = seat;", king_announce)
        king_step = source[
            source.index("bool BOTC_KingTellStep (int beforeOrd) {") :
            source.index("void BOTC_FakePedantAsk")
        ]
        self.assertIn("BOTC_AbilityWorks(ks, 104)", king_step)
        self.assertIn("if (ks < 2 || ks > 13) {", king_step)
        self.assertNotIn("want = -1", king_step)
        self.assertNotIn("场上没有国王", king_step)
        self.assertNotIn("g_kingFakeSeat", king_step)
        self.assertIn("BOTC_KingTellStep(stepOrd)", source)

        # 恶魔信息（第 17 位）与提线木偶（第 19 位）必须各占一次「唤醒下一个」，不能顺手一起发。
        evil = source[
            source.index("bool BOTC_AutoWakeEvilStep () {") :
            source.index("bool BOTC_WakeSkipNow (int q) {")
        ]
        demon_step = evil[evil.index("// 第 17 位恶魔信息") : evil.index("// g_evilStep == 4：")]
        # 2026-12-23：第 0 / 3 步的发送体抽成共用函数（自动链与【手动唤醒】补发共用），
        #   发送内容与「戏子（改）」善良互认都在 BOTC_EvilDemonInfoSend() 里。
        self.assertIn("BOTC_EvilDemonInfoSend();", demon_step)
        demon_send = source[
            source.index("void BOTC_EvilDemonInfoSend () {") :
            source.index("bool BOTC_EvilInfoManualTopUp () {")
        ]
        self.assertIn("BOTC_SendFirstNightDemonInfo();", demon_send)
        self.assertIn("BOTC_ActorRecognize();", demon_send)
        self.assertIn("return true;", demon_step)
        self.assertNotIn("continue;", demon_step)
        marion_step = evil[evil.index("// g_evilStep == 4：") :]
        self.assertIn("BOTC_SendFirstNightMarionetteInfo();", marion_step)

        # 堤丰之首不进复活归类，而是在夜序入口统一排除（首夜、其他夜晚都不唤醒）。
        self.assertNotIn("r == 111", restored)
        y111 = night_order.index("if (r == 111) {")
        self.assertLess(y111, night_order.index("if (g_nightNum <= g_seatFirstNight[q]"))

        # 只有重新进场（g_seatFirstNight > 1）才改；真正的首夜仍用首夜表。
        gate = night_order.index("if (g_seatFirstNight[q] > 1) {")
        self.assertIn("ord = BOTC_RestoredOrderOf(r);", night_order)
        self.assertLess(gate, night_order.index("return BOTC_NoFirstOf(r);"))
        # 后天获得祖母的既有分支排在复活归类之前。
        self.assertLess(
            night_order.index("g_nanaGainNight[q] == g_nightNum"), gate
        )

    def test_granted_ability_uses_restored_order(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        grant = self._function_text(source, "int BOTC_GrantNightOrder (int q) {")
        # 「每个夜晚*」：第二夜及以后获得时走其他夜位次（112 小怪宝 / 127 利维坦），
        # 没归类的 111 堤丰之首仍然不唤醒；真正的第 1 夜保持「带星号没有首夜行动」。
        act2 = grant[
            grant.index("if (act == 2 && g_nightNum == first) {") :
            grant.index("if (act == 5 && g_nightNum != first)")
        ]
        self.assertIn("if (first >= 2) {", act2)
        self.assertIn("o = BOTC_RestoredOrderOf(role);", act2)
        self.assertIn("return 0;", act2)
        # 获得当夜（第二夜及以后）统一先走复活归类，痢蛭选宿主仍保留 39 位优先级。
        first_night = grant[grant.index("if (g_nightNum == first) {") :]
        self.assertIn("if (first >= 2) {", first_night)
        self.assertIn("o = BOTC_RestoredOrderOf(role);", first_night)
        self.assertLess(
            first_night.index("if (role == 100 && first > 1 && BOTC_LleechHostMode(q)) {"),
            first_night.index("o = BOTC_RestoredOrderOf(role);"),
        )
        # 真正的第 1 夜：仍按首夜表，首夜没有位次（NoFirstOf <= 0）就不唤醒，不拿其他夜位次顶替。
        self.assertIn("if (first <= 1 && BOTC_NoFirstOf(role) <= 0) {", first_night)
        self.assertLess(
            first_night.index("if (first <= 1 && BOTC_NoFirstOf(role) <= 0) {"),
            first_night.index("if (first >= 2) {"),
        )

        # 中毒 / 醉酒的哲学家「假能力」同口径。
        night_order = self._function_text(source, "int BOTC_NightOrderOf (int q) {")
        philo = night_order[
            night_order.index("g_philoLostRole[q] > 0") :
            night_order.index("if (BOTC_IsLunatic(q))")
        ]
        self.assertIn("if (g_philoLostNight[q] >= 2) {", philo)
        self.assertIn("ord = BOTC_RestoredOrderOf(role);", philo)
        self.assertIn("if (g_nightNum == g_philoLostNight[q] && g_philoLostNight[q] <= 1) {", philo)

        # 中途获得祖母：位次改成信息锚点 94（与复活归类一致），不再回落到 80。
        nana = night_order[night_order.index("g_nanaGainNight[q] == g_nightNum") :]
        self.assertIn("ord = BOTC_RestoredOrderOf(r);", nana)

        # 说书人改身份 / 理发师 / 麻脸巫婆：首夜类身份记首夜（夜晚当前夜、白天下一夜），再走归类。
        helper = self._function_text(source, "void BOTC_SetSeatFirstNightNow (int q) {")
        self.assertIn("if (!g_isNight || n < 1) {", helper)
        self.assertIn("n = g_nightNum + 1;", helper)
        setter = self._function_text(
            source, "void BOTC_SetSeatRole (int ob, int seat, int roleIdx) {"
        )
        self.assertIn("roleIdx == 22", setter)
        self.assertGreaterEqual(setter.count("BOTC_SetSeatFirstNightNow(seat);"), 2)
        self.assertIn("!g_isNight && oldR != roleIdx", setter)

    def test_juggler_claim_draft_survives_phase_cleanup(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        phase_close = self._function_text(
            source, "void BOTC_PhaseUiForceClose (bool keepPanels) {"
        )
        juggler_open = self._function_text(source, "void BOTC_JugglerOpen (int p) {")

        self.assertIn("int[70]     g_juggRole;", source)
        self.assertIn("BOTC_JugglerHide(q);", phase_close)
        self.assertNotIn("BOTC_JugglerCancel(q);", phase_close)
        self.assertNotIn("g_juggRole[(p * 5) + i] = 0;", juggler_open)
        self.assertIn(
            "g_juggRole[(ob * 5) + g_juggRow - 1] = idx;",
            source,
        )

    def test_damsel_guess_uses_already_guessed_token_for_shared_chance(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        guess = self._function_text(source, "void BOTC_DamselGuess (int p, int q) {")
        cleanup = self._function_text(source, "void BOTC_SourceGoneCleanup (int q, bool dying) {")

        # 猜测机会改成「已被猜测」102 记账，不再使用全局布尔标记。
        self.assertNotIn("g_damselFailed", source)
        self.assertIn("g_tokRole[102] = 82", source)
        # 带着「已被猜测」的目标不算猜对：token 判定必须早于判胜。
        self.assertLess(
            guess.index("g_tokOn[(((g_teller * 14) + q) * 256) + 102]"),
            guess.index("BOTC_ShowWin("),
        )
        self.assertIn("&& !wasMarked)", guess)
        # 猜的爪牙自身中毒 / 醉酒不影响是否猜对。
        self.assertNotIn("BOTC_SeatImpaired(p)", guess)
        # 猜错时给所有「存活」的落难少女能力者挂标记（已死亡的跳过）。
        self.assertLess(
            guess.index("if (BOTC_SeatDead(i)) {"),
            guess.index("g_tokOn[(((g_teller * 14) + i) * 256) + 102] = true;"),
        )
        self.assertLess(
            guess.index("if (!BOTC_HasAbility(i, 82)) {"),
            guess.index("g_tokOn[(((g_teller * 14) + i) * 256) + 102] = true;"),
        )
        # 标记的移除时机：落难少女能力者本人死亡或离场（按能力层，兼容借来的能力）。
        self.assertIn("BOTC_HasAbility(q, 82)", cleanup)
        self.assertIn("g_tokOn[(((g_teller * 14) + q) * 256) + 102] = false;", cleanup)
        self.assertLess(
            cleanup.index("BOTC_HasAbility(q, 82)"),
            cleanup.index("g_tokOn[(((g_teller * 14) + q) * 256) + 102] = false;"),
        )

    def test_guide_and_gudiao_prompts_reset_shared_answer_panel(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("BOTC_GuideOpen(p, s, gh);", source)
        self.assertIn("void BOTC_GuideOpen (int seat, string extra, int autoHit) {", source)
        self.assertIn("g_miRole = 156;", source)

        gudiao_start = source.index("void BOTC_GudiaoOpen (int p) {")
        gudiao_end = source.index("void BOTC_GudiaoAnswer (int p, bool change) {", gudiao_start)
        gudiao_open = source[gudiao_start:gudiao_end]
        self.assertIn("g_limitedAsk[p] = true;", gudiao_open)
        self.assertIn(
            'libNtve_gf_SetDialogItemText(g_skillTitle[p], StringToText(BOTC_ProxySeatTag(p) + "是否发动技能（改变方向）"), BOTC_SeatGroup(p));',
            gudiao_open,
        )
        self.assertIn(
            "DialogSetVisible(g_skillDlg[p], BOTC_SeatGroup(p), true);",
            gudiao_open,
        )
        self.assertIn("BOTC_GudiaoAnswer(p, true);", source)
        self.assertIn("BOTC_GudiaoAnswer(p, false);", source)

    def test_private_chat_navigation_uses_buttons_without_legacy_scrollbar(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("need = (g_sessMaxSkip[p] > 0);", source)
        self.assertIn(
            "maxSkip = g_sessMaxSkip[p];\n    if (maxSkip <= 0) {",
            source,
        )
        for marker in (
            "int[14]     g_sessPrevBtn;",
            "int[14]     g_sessNextBtn;",
            "void BOTC_SessNavRender (int p) {",
            "void BOTC_SessNavStep (int p, int d) {",
            'g_sessPrevBtn[p] = BOTC_NewButton(DialogLastCreated(), 40, 22, 350, 62, "<");',
            'g_sessNextBtn[p] = BOTC_NewButton(DialogLastCreated(), 40, 22, 395, 62, ">");',
            "g_sessXOff[p] = g_sessXOff[p] + d;",
        ):
            self.assertIn(marker, source)
        for marker in (
            "g_sessBar",
            "g_sessKnob",
            "g_sessDrag",
            "g_tSessBar",
            "BOTC_SessBar",
            "ui_sess_track.dds",
            "ui_sess_knob.dds",
        ):
            self.assertNotIn(marker, source)
        self.assertNotIn("TriggerAddEventMouseWheel(", source)
        self.assertNotIn(
            "need = (g_sessXOff[p] > 0 || (g_sessMaxSkip[p] > 0 && g_sessLong[p] > 60));",
            source,
        )

    def test_role_and_night_order_dialogs_are_per_player(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "int[14]     g_abNewDlg;",
            "int[14]     g_noDlg;",
            "int[364]    g_abNewHit;",
            "int[336]    g_noIcon;",
            "DialogSetPosition(g_abNewDlg[p], c_anchorCenter, nx, ny);",
            "DialogSetPosition(g_noDlg[p], c_anchorCenter, nx, ny);",
            "for (p = 1; p <= 13; p += 1) {\n        base = p * 24;",
            "for (p = 1; p <= 13; p += 1) {\n        base = p * 26;",
        ):
            self.assertIn(marker, source)
        self.assertNotIn("DialogSetPosition(g_abNewDlg, c_anchorCenter", source)
        self.assertNotIn("DialogSetPosition(g_noDlg, c_anchorCenter", source)

    def test_role_card_ability_text_has_one_extra_line(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn(
            "DialogControlSetPosition(g_abNewName[idx], PlayerGroupSingle(p), c_anchorTopLeft, x + 92, y);",
            source,
        )
        self.assertIn(
            "DialogControlSetPosition(g_abNewAb[idx], PlayerGroupSingle(p), c_anchorTopLeft, x + 92, y + 26);",
            source,
        )
        self.assertIn(
            "DialogControlSetSize(g_abNewAb[idx], PlayerGroupSingle(p), w, 96);",
            source,
        )
        self.assertIn("50 + ((i % 7) * 124), 460);", source)
        self.assertIn("446 + ((i / 3) * 124), 250);", source)
        self.assertIn("726 + ((i / 3) * 124), 250);", source)

    def test_pukka_bad_action_keeps_last_effective_target(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("void BOTC_PukkaResolve (int p, int t) {")
        end = source.index("void BOTC_SabalosResolve (int p, int t1, int t2) {", start)
        pukka = source[start:end]
        guard = pukka.index("if (!BOTC_SkillWorks(p)) {")
        assign = pukka.index("g_pukkaSeat = t;")
        self.assertLess(guard, assign)
        self.assertIn("上一次正常生效时选择的", pukka)
        self.assertIn("保留中毒标记但暂时恢复能力", pukka)
        self.assertIn("g_pukkaFrom = p;", pukka)

        poison = source.index("bool BOTC_SeatIsPoisonedOther (int q) {")
        poison_end = source.index("bool BOTC_LleechPoisonOn () {", poison)
        poison_body = source[poison:poison_end]
        self.assertIn("+ 63] && BOTC_PukkaPoisonOn()", poison_body)
        self.assertIn("g_pukkaEval = 1;", source)
        self.assertIn("r = BOTC_AbilityWorks(p, 44);", source)

        confirm = source.index("void BOTC_SkillConfirm (int p) {")
        pukka_branch = source.index("if (r == 44) {", confirm)
        goon_touch = source.index("BOTC_GoonTouch(p, g_skillT1[p]);", confirm)
        self.assertLess(goon_touch, pukka_branch)

    def test_exorcist_triggers_pukka_pending_death(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("BOTC_PukkaExorcistResolve (int p);", source)
        # 借来的普卡能力（食人族 / 说书人赋予）也要走驱魔人 × 普卡结算，
        # 所以按能力层判断，不再只认真身角色 44（2026-11-20）。
        self.assertIn(
            "if (BOTC_HasAbility(t, 44)) {\n                    BOTC_PukkaExorcistResolve(t);",
            source,
        )
        start = source.index("void BOTC_PukkaExorcistResolve (int p) {")
        end = source.index("void BOTC_SabalosResolve (int p, int t1, int t2) {", start)
        helper = source[start:end]
        for marker in (
            "if (!BOTC_SkillWorks(p)) {",
            "BOTC_DemonStrike(p, 44, old, false);",
            "+ 63] = false;",
            "g_pukkaSeat = 0;",
            "g_pukkaFrom = 0;",
            "死亡标记：普卡",
            "撤掉中毒（普卡）",
        ):
            self.assertIn(marker, helper)

    def test_guhuo_grant_wake_ignores_exorcist_block(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        start = source.index("bool BOTC_GuhuoNightCheck (int q, int role) {")
        end = source.index("void BOTC_GuhuoExecCheck (int q) {", start)
        helper = source[start:end]
        self.assertIn("BOTC_SeatTrueRole(q) == 168", helper)
        self.assertIn("g_grantRoleBy[q] == role + 1", helper)
        self.assertIn("!BOTC_GuhuoNightCheck(q, role)", source)

    def test_recent_custom_role_jinxes_are_listed(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn("string[256] g_jinxText;", source)
        self.assertIn("g_jinxCount = 211;", source)
        pairs = {
            (int(a), int(b))
            for a, b in re.findall(
                r"g_jinxA\[\d+\]\s*=\s*(\d+);\s*g_jinxB\[\d+\]\s*=\s*(\d+);",
                source,
            )
        }
        normalized = {frozenset(pair) for pair in pairs}
        for pair in (
            (156, 24),
            (156, 50),
            (124, 86),
            (124, 158),
            (118, 105),
            (118, 50),
            (137, 126),
            (162, 95),
            (162, 136),
            (162, 148),
            (162, 137),
            (127, 161),
            (163, 150),
            (100, 158),
            (100, 157),
            (100, 159),
            (170, 30),
            (170, 131),
            (170, 132),
            (170, 127),
            (172, 71),
            (172, 54),
            (172, 79),
            (172, 105),
            (172, 128),
            (168, 84),
        ):
            self.assertIn(frozenset(pair), normalized)

    def test_recent_custom_role_jinx_runtime_hooks(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        for marker in (
            "n = BOTC_MaidWokeOne(g_skillT1[seat]) + BOTC_MaidWokeOne(g_skillT2[seat]);",
            "BOTC_HasAbility(q, 156)",
            'if (BOTC_HasAbility(t, 86)) {',
            "BOTC_WudTryTrigger(q, src);",
            "role == 163 && BOTC_BoardHasRole(163)",
            # 【炼金术士 · 首夜选能力面板删除】（用户 2026-12-25）：蛊雕 162 的相克钩子从
            #   「模式 21 面板不列」改成「配板抽能力就判成相克局」。
            "if (r == 18 || r == 42 || r == 75 || r == 93 || r == 140 || r == 162 || r == 180) {",
            "if (BOTC_ActRoleOf(p) == 100 && BOTC_LleechHostMode(p)) {",
        ):
            self.assertIn(marker, source)
        wud_change = source[
            source.index("void BOTC_WudChangePick (int role) {") :
        ]
        wud_change = wud_change[: wud_change.index("\n}")]
        self.assertNotIn("BOTC_MalfNote", wud_change)

    def test_angel_first_night_cancel_and_all_reject_remove(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        cancel = source[source.index("void BOTC_MiUserCancelApply () {") :]
        cancel = cancel[: cancel.index("\n}")]
        self.assertIn("g_miRole == 816", cancel)
        self.assertIn("g_angelPickMode == 1", cancel)
        self.assertIn("g_isNight && g_nightNum == 1", cancel)
        self.assertIn("BOTC_AngelRemove(3);", cancel)
        # 【2026-12-13】移除后不再把「添加传奇角色」面板弹回说书人，取消分支改为隐藏面板。
        self.assertIn("BOTC_LegacyPanelHide();", cancel)
        self.assertNotIn("BOTC_LegacyPanelRender();", cancel)

        ask_finish = source[source.index("void BOTC_AngelAskFinish () {") :]
        ask_finish = ask_finish[: ask_finish.index("\n}")]
        self.assertIn("BOTC_AngelRemove(2);", ask_finish)
        self.assertIn("天使已被移出游戏", source)

        phase_close = source[source.index("void BOTC_PhaseUiForceClose (") :]
        phase_close = phase_close[: phase_close.index("\n}")]
        self.assertIn("BOTC_ManualDeathCancel();", phase_close)
        self.assertNotIn("BOTC_MiUserCancelApply", phase_close)

    def test_newer_role_descriptions_use_full_card_format(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        lines = {
            int(index): value
            for index, value in re.findall(
                r'g_tipLine\[(\d+)\]\s*=\s*"((?:[^"\\]|\\.)*)";',
                source,
            )
        }
        ranges = {
            role: (at, count)
            for role, at, count in re.findall(
                r"g_tipRoleAt\[(\d+)\]\s*=\s*(\d+);\s*g_tipRoleN\[\1\]\s*=\s*(\d+);",
                source,
            )
        }
        for role in range(147, 164):
            self.assertIn(str(role), ranges)
            at, count = ranges[str(role)]
            at = int(at)
            count = int(count)
            block = [lines.get(at + offset, "") for offset in range(count)]
            # 新版详情页按章节组织：多数角色从「背景故事」开始，
            # 少数只有能力/简介/规则细节的角色直接从「角色能力」开始。
            self.assertIn(block[0], ("【背景故事】", "【角色能力】"))
            self.assertIn("【角色能力】", block)
            self.assertIn("【角色简介】", block)
        self.assertNotIn("BOTC_BluffAskStart();", source)
        self.assertIn(
            "DialogSetVisible(g_bluffDlg, PlayerGroupSingle(g_teller), true);",
            source,
        )


class SetupCompositionTests(unittest.TestCase):
    def test_cognitive_roles_do_not_change_outsider_composition(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        true_start = source.index("int BOTC_SeatTrueRole (int q) {")
        true_end = source.index("int BOTC_SeatOfRole (int r) {", true_start)
        true_role = source[true_start:true_end]
        for marker in (
            "g_tokOn[(((g_teller * 14) + q) * 256) + 8]",
            "g_tokOn[(((g_teller * 14) + q) * 256) + 140]",
            "g_tokOn[(((g_teller * 14) + q) * 256) + 49]",
            "g_tokOn[(((g_teller * 14) + q) * 256) + 118]",
        ):
            self.assertIn(marker, true_role)

        lookup_end = source.index("int BOTC_SeatOfRoleNot", true_end)
        lookup = source[true_end:lookup_end]
        self.assertIn("if (!g_seatOn[i]) { continue; }", lookup)
        self.assertIn("if (BOTC_SeatRealRole(i) == r) { return i; }", lookup)
        self.assertNotIn("g_mark[(g_teller * 14) + i] - 1 == r", lookup)

        deal_start = source.index("void BOTC_Deal () {")
        deal_end = source.index("void BOTC_Init", deal_start)
        deal = source[deal_start:deal_end]
        # 气球驾驶员×提线木偶（72）/ 巡山人→落难少女（77）已抽到两条路径共用的
        # BOTC_SetupAdjustRun（2026-12-24 收口），不再各写一份。
        setup_start = source.index("void BOTC_SetupAdjustRun (int ocTarget) {")
        setup_end = source.index("bool BOTC_BountyTargetExists (int except) {", setup_start)
        setup = source[setup_start:setup_end]
        ranger_start = source.index("void BOTC_RangerEnsure () {")
        ranger = source[ranger_start:source.index("void BOTC_ChoirboyEnsure () {", ranger_start)]
        self.assertEqual(
            set(re.findall(r"BOTC_MarionetteFakeIs\((\d+)\)", setup)),
            {"72"},
        )
        self.assertIn("BOTC_MarionetteFakeIs(77)", ranger)
        self.assertIn("BOTC_RangerEnsure();", setup)
        self.assertIn("BOTC_SetupAdjustRun(oc);", deal)

        comp_start = source.index("string BOTC_StartCompCheck () {")
        comp_end = source.index("void BOTC_GameStart () {", comp_start)
        comp_check = source[comp_start:comp_end]
        self.assertIn("BOTC_SeatOfRole(69)", comp_check)
        self.assertEqual(
            set(re.findall(r"BOTC_MarionetteFakeIs\((\d+)\)", comp_check)),
            {"72", "77"},
        )


    def test_outsider_quota_adjustments_cover_all_setup_roles(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        quota_start = source.index("void BOTC_RsQuotaUpdate () {")
        quota_end = source.index("int BOTC_KazOutsiderRoll", quota_start)
        quota = source[quota_start:quota_end]
        for role in (20, 39, 68, 69, 72, 126, 154):
            with self.subTest(role=role):
                self.assertIn(f"g_rsPick[{role}]", quota)
        self.assertIn("g_legacyOn[88]", quota)
        self.assertIn("g_sentAdjust", quota)
        self.assertIn("g_rsBaseOutPlus", quota)
        self.assertLess(
            quota.index("g_rsBaseOutPlus"), quota.index("g_rsPick[20]")
        )
        # 名额收敛统一交给两条路径共用的 BOTC_CompPlanBuild（2026-12-24 收口）
        self.assertIn("BOTC_CompPlanBuild(n);", quota)
        self.assertIn("g_cpBaseOc = g_ocTab[n] + ocAdd;", quota)
        self.assertIn("g_cpBaseMc = g_mcTab[n] + mcAdd;", quota)
        self.assertIn("g_rsQuota[0] = g_cpTc;", quota)
        self.assertIn("g_rsQuota[1] = g_cpOc;", quota)
        self.assertIn("g_rsQuota[2] = g_cpMc;", quota)

        deal = source[source.index("void BOTC_Deal () {"):]
        for marker in (
            "g_cpBaron = (baron == 1);",
            "g_cpGfOn = (godfather == 1);",
            "g_cpFanggu = (demonPick == 68);",
            "g_cpWanggu = (demonPick == 69);",
            "g_cpTaotie = (demonPick == 154);",
            "g_cpZhaishiren = (BOTC_SeatOfRole(126) >= 2);",
        ):
            self.assertIn(marker, deal)
        self.assertIn("if (g_balPlus)", deal)
        self.assertIn("sentAdj = g_sentAdjust;", deal)
        self.assertNotIn("if (oc > 4)", deal)
        self.assertNotIn("if (oc == 4)", deal)

    def test_start_comp_check_enumerates_discrete_outsider_directions(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        helper_start = source.index("bool BOTC_OutsiderSetupMatch (")
        helper_end = source.index("string BOTC_StartCompCheck", helper_start)
        helper = " ".join(source[helper_start:helper_end].split())
        self.assertIn("if (gf) { gfN = 2; gfV[0] = -1; gfV[1] = 1; }", helper)
        self.assertIn("if (bal) { balN = 2; balV[1] = 1; }", helper)
        self.assertIn(
            "if (sent) { sentN = 3; sentV[0] = -1; sentV[1] = 0; sentV[2] = 1; }", helper
        )
        self.assertIn(
            "if (huntsman) { huntsmanN = 2; huntsmanV[1] = 1; }", helper
        )
        self.assertIn("if (v < 0) { v = 0; }", helper)
        self.assertIn("if (v > maxOut) { v = maxOut; }", helper)
        self.assertIn("if (v == real) { return true; }", helper)

        check = source[helper_end:]
        self.assertIn("BOTC_SeatOfRole(39) >= 2", check)
        self.assertIn("BOTC_MarionetteFakeIs(72)", check)
        self.assertIn("BOTC_MarionetteFakeIs(77)", check)
        self.assertIn("g_legacyOn[88]", check)
        self.assertIn("maxOc = n - mn - demonN;", check)
        self.assertIn("g_ocTab[n] == 0 && BOTC_OutsiderAllowMatch(oc + 1", check)
        # 隐士 -0/-1 也进入开局校验：2026-12-26 起改走与教父 ±1 同一套离散枚举
        #   （BOTC_OutsiderAllowMatch），不再把 oc 一律预扣 1；在场但名额为 0 时仍直接判错。
        hermit_start = check.index("hermitOn = (BOTC_SeatOfRole(174) >= 2);")
        hermit_end = check.index("maxOc = n - mn - demonN;", hermit_start)
        hermit = check[hermit_start:hermit_end]
        self.assertIn("if (hermitOn && oc <= 0) {", hermit)
        self.assertIn("隐士在场时外来者名额至少为 1", hermit)
        self.assertIn("oc = 1;", hermit)
        self.assertNotIn("oc = oc - 1;", hermit)
        # 不得再退回「按掷骰 / 按剧本角色池」的旧口径
        self.assertNotIn("g_hermitMinus", hermit)
        self.assertNotIn("g_boardRoleN[g_board]", hermit)
        self.assertNotIn("k = real;", hermit)
        self.assertIn("BOTC_OutsiderAllowMatch(oc, k, maxOc,", check)
        self.assertIn("允许开始游戏的外来者数量为", check)
        self.assertNotIn("外来者数量不符合在场角色的设置调整", check)

    def test_cognitive_token_placement_checked_only_at_game_start(self) -> None:
        """四类认知偏差 token 的放置检测只在【游戏正式开始】触发，配板阶段不拦截。"""
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

        def function_body(signature: str) -> str:
            start = source.index(signature)
            brace = source.index("{", start)
            depth = 0
            for index in range(brace, len(source)):
                if source[index] == "{":
                    depth += 1
                elif source[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return source[start : index + 1]
            raise AssertionError(f"未找到函数结尾：{signature}")

        helper = function_body("string BOTC_CogTokenPlaceErr () {")
        for token in (8, 49, 118, 140):
            with self.subTest(token=token):
                self.assertIn(f") * 256) + {token}])", helper)
        for message in (
            "「是酒鬼」标记有 ",
            "「是提线木偶」标记有 ",
            "「是疯子」标记有 ",
            "「是悟道者」标记有 ",
            "「是酒鬼」的认知身份必须是镇民（",
            "「是提线木偶」的认知身份必须是镇民或外来者（",
            "「是疯子」的认知身份必须是恶魔（",
            "「是悟道者」的认知身份必须是外来者（",
        ):
            with self.subTest(message=message):
                self.assertIn(message, helper)

        comp_start = source.index("string BOTC_StartCompCheck () {")
        comp_end = source.index("void BOTC_GameStart () {", comp_start)
        comp_check = source[comp_start:comp_end]
        # 唯一触发点：配板检测里调用一次，旧的内联实现不能残留
        self.assertEqual(comp_check.count("BOTC_CogTokenPlaceErr();"), 1)
        self.assertIn("err = err + BOTC_CogTokenPlaceErr();", comp_check)
        self.assertNotIn('"「是酒鬼」标记有 "', comp_check)

        # 随机配板 / 手动配板都不能触发这一点检测；确认发放只通过 BOTC_StartCompRemind 走检测
        for signature in (
            "void BOTC_Deal () {",
            "void BOTC_RsApply (int p) {",
            "void BOTC_RsRandom (int p) {",
        ):
            with self.subTest(deal_path=signature):
                body = function_body(signature)
                self.assertNotIn("BOTC_StartCompCheck", body)
                self.assertNotIn("+ BOTC_CogTokenPlaceErr();", body)
        confirm = function_body("void BOTC_ConfirmDeal () {")
        self.assertNotIn("+ BOTC_CogTokenPlaceErr();", confirm)
        self.assertIn("BOTC_StartCompRemind();", confirm)

    def test_base_zero_roll_is_shared_by_direct_and_manual_random(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        deal_start = source.index("void BOTC_Deal () {")
        deal = source[deal_start:source.index("void BOTC_Init", deal_start)]
        # 随机一键发牌：基础人数先做 0→1 概率收敛，再进入统一配比计算
        self.assertLess(
            deal.index("if (oc < 1 && tc > 1)"),
            deal.index("BOTC_CompPlanBuild(n);"),
        )
        # 手动随机：同一份 0→1 收敛，写在统一计算的输入侧
        quota_start = source.index("void BOTC_RsQuotaUpdate () {")
        quota = source[quota_start:source.index("int BOTC_KazOutsiderRoll", quota_start)]
        self.assertIn(
            "if (g_cpBaseOc == 0 && g_tcTab[n] > 1 && g_rsBaseOutPlus) {", quota
        )
        self.assertIn("g_rsBaseOutPlus = (RandomInt(1, 100) > 25);", source)
        self.assertIn("g_rsBaseOutPlus = false;", source)

    def test_manual_random_synchronizes_final_outsider_cards(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig")
        sync_start = source.index("void BOTC_RsRandomSyncOutsiders () {")
        sync_end = source.index("void BOTC_RsRender", sync_start)
        sync = source[sync_start:sync_end]
        self.assertIn("int have;", sync)
        self.assertIn("int want;", sync)
        self.assertIn("BOTC_RsPickedCount(1)", sync)
        self.assertIn("r != 72", sync)
        self.assertIn("r != 77", sync)
        self.assertIn("g_rsPick[drop] = false;", sync)
        self.assertIn("g_rsPick[add] = true;", sync)

        random_start = source.index("void BOTC_RsRandom (int p) {")
        self.assertLess(
            source.index("BOTC_RsRandomSyncOutsiders();", random_start),
            source.index("BOTC_RsRender(p);", random_start),
        )

    def test_special_outsider_rules_keep_the_rolled_target(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn(
            "BOTC_KazaliCompositionApply (int outTarget);", source
        )
        # 两条路径都走共用收尾，卡扎力拿到的外来者目标与掷出的值一致
        self.assertIn("BOTC_SetupAdjustRun(g_rsKazOut);", source)
        self.assertIn("BOTC_SetupAdjustRun(oc);", source)
        self.assertIn("BOTC_KazaliCompositionApply(ocTarget);", source)
        self.assertIn("outNeed = outTarget - outHave;", source)
        self.assertIn("wantTeam = -1;", source)
        self.assertIn("outHave + outAdded != outTarget", source)
        self.assertIn(
            "i == 1 && g_rsKazOut < 0 && g_rsPick[147]", source
        )
        self.assertIn("BOTC_RoleInPlay(147)", source)
        self.assertIn("BOTC_KazOutsiderRoll(k, demonPick)", source)
        self.assertIn("if (g_rsPick[94]) {", source)


    def test_outsider_adjustment_combinations_and_low_count_boundaries(self) -> None:
        source = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )
        helper_start = source.index("bool BOTC_OutsiderSetupMatch (")
        helper_end = source.index("string BOTC_StartCompCheck", helper_start)
        helper = " ".join(source[helper_start:helper_end].split())
        self.assertIn(
            "v = base + gfV[a] + balV[b] + sentV[c] + huntsmanV[d];",
            helper,
        )

        # 与 Galaxy 校验使用同一顺序：先叠加角色方向，最后只做物理边界收敛。
        cases = (
            ("男爵+方古", 1, 4, 3, 0, 0, 0),
            ("方古+教父-1", 0, 0, 1, -1, 0, 0),
            ("方古+教父+1", 1, 3, 1, 1, 0, 0),
            ("气球+1", 1, 2, 0, 0, 1, 0),
            ("哨兵-1", 1, 0, 0, 0, 0, -1),
            ("哨兵不调整", 1, 1, 0, 0, 0, 0),
            ("哨兵+1", 1, 2, 0, 0, 0, 1),
            ("亡骨魔低人数不归零修正", 0, 0, -1, 0, 0, 0),
            ("赶尸人低人数不归零修正", 0, 0, -1, 0, 0, 0),
        )
        for name, base, expected, forced, godfather, balloon, sentinel in cases:
            with self.subTest(name=name):
                actual = base + forced + godfather + balloon + sentinel
                actual = max(0, min(8, actual))
                self.assertEqual(actual, expected)

        deal_start = source.index("void BOTC_Deal () {")
        deal = source[deal_start:source.index("void BOTC_Init", deal_start)]
        final_build = deal.index("BOTC_CompPlanBuild(n);")
        # 角色修正必须先变成共用计算的输入，再统一收敛（不再各自 clamp）
        self.assertLess(deal.index("g_cpFanggu = (demonPick == 68);"), final_build)
        self.assertLess(deal.index("g_cpGfOn = (godfather == 1);"), final_build)
        self.assertLess(
            deal.index("g_cpZhaishiren = (BOTC_SeatOfRole(126) >= 2);"), final_build
        )


class CultVoteTests(unittest.TestCase):
    """教派投票（异教领袖 106）读写同一张票表，并保留全员同意判胜。"""

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    def test_vote_writes_and_reads_the_same_table(self) -> None:
        source = self._source()
        start = source.index("void BOTC_CultVoteAt (int p, int v) {")
        end = source.index("bool BOTC_CultAllAgreed () {", start)
        vote_at = source[start:end]
        # 写入必须是原生那张 g_vote（座位投票标记与 BOTC_VoteSet 教派分支同一口径）
        self.assertIn("g_vote[p] = v;", vote_at)
        self.assertNotIn("g_cultVote", vote_at)
        # 单独一张教派票表已经删除，避免再次写读分叉
        self.assertNotIn("g_cultVote", source)

        agreed_start = source.index("bool BOTC_CultAllAgreed () {")
        agreed_end = source.index("void BOTC_CultEnd (bool timeout) {", agreed_start)
        self.assertIn("g_vote[i] != 1", source[agreed_start:agreed_end])

        # 【旧教派提议面板已删除】（2026-12-24）：票数显示与同意判断合并进
        #   BOTC_CultAllAgreed / BOTC_CultEnd，结算仍读同一张 g_vote；
        #   独立刷那面板文字的 BOTC_CultRender 不再存在。
        self.assertNotIn("BOTC_CultRender", source)
        self.assertIn("ok = BOTC_CultAllAgreed();", source[agreed_end:])

    def test_all_agreed_triggers_win(self) -> None:
        source = self._source()
        start = source.index("void BOTC_CultEnd (bool timeout) {")
        end = source.index("void BOTC_CultCancel (string why) {", start)
        cult_end = source[start:end]
        # 结算先读全员同意，再（能力可用时）按提议人阵营判胜
        self.assertIn("ok = BOTC_CultAllAgreed();", cult_end)
        self.assertIn("if (ok) {", cult_end)
        self.assertIn(
            'BOTC_ShowWin(side, "所有善良玩家都加入了异教领袖的教派，", "小镇从此只有一种声音。");',
            cult_end,
        )


class DeadPanelCleanupTests(unittest.TestCase):
    """旧角色能力表面板（g_abDlg / g_abListDlg）与已废逻辑壳的清理结果。"""

    # 旧面板的全部句柄、控件数组和刷新函数：面板从建出来就一直是隐藏的，
    # HideAllUI 里的显式收起是最后一个按句柄引用点，删掉后整条链路都不该再出现。
    REMOVED_SYMBOLS = (
        "g_abDlg",
        "g_abTitle",
        "g_abImg",
        "g_abPrev",
        "g_abNext",
        "g_abClose",
        "g_abListDlg",
        "g_abListIcon",
        "g_abListRole",
        "g_abListImg",
        "g_abListName",
        "g_abListAb",
        "g_abListSec",
        "g_abListPrev2",
        "g_abListNext2",
        "g_abListClose2",
        "BOTC_BuildAbility",
        "BOTC_AbilityRender",
        "BOTC_BuildRoleList",
        "BOTC_RoleListEntry",
        "BOTC_RoleListRender",
        "BOTC_BvReset",
        "BOTC_BoardTopVotes",
        # BOTC_SeatAsk* 已于 2026-12-25 随「局内换座位」恢复重新启用（见 test_seat_swap_restore.py）
        "BOTC_ClaimOpen",
    )

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    def test_removed_symbols_have_zero_references(self) -> None:
        source = self._source()
        for symbol in self.REMOVED_SYMBOLS:
            self.assertEqual(
                0,
                len(re.findall(r"\b" + symbol + r"\b", source)),
                f"{symbol} 仍有引用，旧面板 / 空壳清理不彻底",
            )

    def test_board_open_has_no_setting_vote_leftovers(self) -> None:
        source = self._source()
        # 2026-12-24 收尾：选板页时段投票整块删除，只写不读的三项设置与统计函数都不再保留
        for name in ("g_setPmMin", "g_setPubMin", "g_setNomSec",
                     "g_bvPm", "g_bvPub", "g_bvNom"):
            self.assertEqual(0, len(re.findall(r"\b" + name + r"\b", source)), name)
        for func in ("BOTC_BvCount", "BOTC_BvWinner", "BOTC_BvReset"):
            self.assertEqual(0, len(re.findall(r"\b" + func + r"\b", source)), func)

    def test_script_page_state_still_initialised(self) -> None:
        source = self._source()
        build = source.index("void BOTC_BuildAbNew () {")
        build_end = source.index("void BOTC_AbNewRender (int p) {", build)
        body = source[build:build_end]
        # 旧面板顺带的页签初始化必须搬进新面板的建表循环
        self.assertIn("g_abPage[p] = 1;", body)
        self.assertIn("g_jinxPage[p] = 1;", body)

    def test_claim_button_removed_with_dead_panel(self) -> None:
        source = self._source()
        # 合并口径（2026-12-24）：声称按钮随死面板一起删除，渲染函数与控件都不再保留。
        self.assertNotIn("BOTC_ClaimBtnRender", source)
        self.assertNotIn("g_claimBtnP", source)

    def test_cult_vote_kept_for_role_106(self) -> None:
        source = self._source()
        # 教派投票是角色 106 规格里的必需函数（role audit 也会核对），只清理不可达入口时不得误删。
        # 2026-12-24 合并后：死面板清理把入口调用一起删掉，只剩「声明 + 定义」两处。
        self.assertGreaterEqual(
            len(re.findall(r"\bBOTC_CultVoteAt\b", source)), 2
        )


class HunDunPoisonRegressionTests(unittest.TestCase):
    """混沌（121）：全体善良中毒只在「这一刀真的杀死了目标」时触发。"""

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    def test_confirm_records_pre_strike_death_before_demon_strike(self) -> None:
        source = self._source()
        start = source.index("void BOTC_SkillConfirmCore (int p) {")
        end = source.index("\nvoid ", start + 10)
        confirm = source[start:end]
        self.assertIn("hdBefore = 0;", confirm)
        self.assertIn("if (t >= 2 && t <= 13 && BOTC_SeatDead(t)) {", confirm)
        self.assertIn("BOTC_DemonStrike(p, 121, t, false);", confirm)
        self.assertIn("BOTC_HunDunCheck(p, t, hdBefore);", confirm)
        # 出刀前的死亡状态必须先读好，再交给刀与中毒结算
        self.assertLess(
            confirm.index("hdBefore = 1;"),
            confirm.index("BOTC_DemonStrike(p, 121, t, false);"),
        )

    def test_poison_check_requires_a_real_kill_this_strike(self) -> None:
        source = self._source()
        start = source.index(
            "void BOTC_HunDunCheck (int demon, int target, int wasDeadBefore) {"
        )
        end = source.index("\nvoid ", start + 10)
        check = source[start:end]
        # 出刀前就已经死了 → 这一刀没杀死任何人，不得触发
        self.assertIn("if (wasDeadBefore != 0) {", check)
        # 只看本轮真实死亡，不再把「挂着待公布死亡」当成这一刀杀死的
        self.assertIn("if (!BOTC_SeatDead(target)) {", check)
        self.assertNotIn("g_deadPending[target]", check)


class LleechLunaticRegressionTests(unittest.TestCase):
    """痢蛭（100）× 疯子（38）：醉酒 / 中毒分支与首夜信息口径（用户 2026-12-16）。"""

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    @staticmethod
    def _fn(source: str, head: str, tail: str) -> str:
        start = source.index(head)
        end = source.index(tail, start + len(head))
        return source[start:end]

    def test_host_death_while_impaired_is_settled_after_recovery(self) -> None:
        source = self._source()
        host_check = self._fn(
            source,
            "void BOTC_LleechHostCheck (int deadSeat) {",
            "// 【痢蛭 · 恢复清醒健康后宿主已死 → 立即死亡】",
        )
        # 宿主死亡时只按「痢蛭此刻清醒 / 健康」结算；中毒醉酒放过，等恢复后再算
        self.assertIn("works = BOTC_AbilityWorks(i, 100);", host_check)
        self.assertIn("if (works) {", host_check)
        self.assertIn("if (leech < 2) {", host_check)
        # 宿主死亡记录仍然留在 120 上（宿主离场 / 中毒时都不能被清掉），恢复路径据此结算
        self.assertIn("+ 120])", host_check)
        self.assertLess(
            host_check.index("if (leech < 2) {"),
            host_check.index("BOTC_MarkDeadPlain(leech);"),
        )

        recover = self._fn(
            source,
            "void BOTC_LleechRecoverCheck () {",
            "void BOTC_MarkDeathQuietSrc (int q, int kind, int byDemon, int srcRole) {",
        )
        self.assertIn("if (!BOTC_AbilityWorks(i, 100)) {", recover)
        self.assertIn("if (host < 2 || hostAlive) {", recover)
        self.assertIn("+ 120])", recover)
        self.assertLess(
            recover.index("if (!BOTC_AbilityWorks(i, 100)) {"),
            recover.index("BOTC_MarkDeadPlain(i);"),
        )
        self.assertIn("BOTC_CheckWin();", recover)
        # 0.5 秒 tick 每拍检查：恢复到健康后的下一拍就结算死亡
        tick = self._fn(
            source,
            "bool BOTC_Tick_Func (bool testConds, bool runActions) {",
            "int BOTC_AIPhiloRandomRole (int mode) {",
        )
        self.assertIn("BOTC_LleechRecoverCheck();", tick)

    def test_host_leaving_counts_as_host_death(self) -> None:
        source = self._source()
        leave = self._fn(
            source,
            "void BOTC_MarkDeadLeave (int q) {",
            "void BOTC_MarkDeath (int q, int kind, int byDemon, int srcRole) {",
        )
        # 先恢复 g_leftMark 再结算：痢蛭这一下是正常死亡（红叉），不是跟着离场
        self.assertLess(leave.index("g_leftMark = false;"), leave.index("BOTC_LleechHostCheck(q);"))
        self.assertIn("BOTC_LleechHostCheck(q);", leave)

    def test_impaired_lleech_is_not_protected_from_death(self) -> None:
        source = self._source()
        immune = self._fn(
            source,
            "bool BOTC_LleechImmune (int q) {",
            "// ■ 痢蛭（100）的「不会死亡（痢蛭）122」标记",
        )
        # 中毒 / 醉酒 / 失去能力 → 免死当场失效（能力在醉酒中毒时无法阻止死亡）
        self.assertIn("if (!BOTC_AbilityWorks(q, 100)) {", immune)
        self.assertNotIn("BOTC_SeatImpaired", immune)
        self.assertNotIn("BOTC_LleechPoisonOn", immune)

        # 炸弹人这类「按标记判免死」的路径也必须现算，不能读残留的 122
        boom = self._fn(
            source,
            "bool BOTC_BoomHasImmuneToken (int q) {",
            "void BOTC_BoomKeepOpen () {",
        )
        self.assertIn("BOTC_LleechImmune(q)", boom)
        self.assertNotIn("+ 122]", boom)

        # 122「不会死亡（痢蛭）」标记与现算状态保持同步（宿主死亡 / 中毒 / 醉酒时撤掉）
        self.assertIn("void BOTC_LleechSync () {", source)
        sync = self._fn(
            source,
            "void BOTC_LleechSync () {",
            "// ■ 水手（23）的「不会死亡（水手）」标记",
        )
        self.assertIn("if (BOTC_LleechImmune(q)) {", sync)
        self.assertIn("BOTC_HasAbility(q, 100)", sync)
        seat_state = self._fn(
            source,
            "void BOTC_SeatStateSync () {",
            "void BOTC_QueueWakeInsert (int q, int refOrd, int newOrd) {",
        )
        self.assertIn("BOTC_LleechSync();", seat_state)

    def test_host_impairment_does_not_change_lleech_state(self) -> None:
        source = self._source()
        # 宿主中毒（120）是否算数只看痢蛭自己清醒不清醒
        poisoned = self._fn(
            source,
            "bool BOTC_SeatIsPoisoned (int q) {",
            "// 【防死循环兜底】（用户 2026-12-02）",
        )
        self.assertIn(
            "+ 120] && BOTC_LleechPoisonOn() && !BOTC_MonkSafe(q)", poisoned
        )
        core = self._fn(
            source,
            "bool BOTC_LleechPoisonOnCore () {",
            "bool BOTC_SeatIsPoisoned (int q) {",
        )
        # 只查痢蛭自己的醉酒 / 中毒；宿主是否醉酒 / 中毒不在判断里
        self.assertIn("BOTC_SeatIsDrunk(i)", core)
        self.assertIn("BOTC_SeatIsPoisonedOther(i)", core)
        self.assertNotIn("+ 120]", core)
        # 痢蛭的免死不读宿主的醉酒 / 中毒状态（宿主活着就够）
        immune = self._fn(
            source,
            "bool BOTC_LleechImmune (int q) {",
            "// ■ 痢蛭（100）的「不会死亡（痢蛭）122」标记",
        )
        self.assertIn("g_seatOn[i] && !BOTC_SeatDead(i) && g_tokOn[(((g_teller * 14) + i) * 256) + 120]", immune)

    def test_lunatic_demon_info_does_not_reveal_believed_demon(self) -> None:
        source = self._source()
        confirm = self._fn(
            source,
            "void BOTC_SkillConfirmCore (int p) {",
            "bool BOTC_SeatAliveQ (int q) {",
        )
        # 疯子分支必须在痢蛭（100）分支之前处理掉：自认痢蛭也只按「疯子选了谁」这一种口径发信息
        self.assertLess(
            confirm.index("if (BOTC_IsLunatic(p)) {"),
            confirm.index("if (r == 100) {"),
        )
        send = self._fn(
            source,
            "void BOTC_LunPickSend (int q) {",
            "void BOTC_LunPickQueue (string body, int lu, bool cann) {",
        )
        # 发给恶魔的只有一处固定格式，不含角色名 / 宿主字样，无法区分疯子自认哪只恶魔
        self.assertIn('msg = "【信息】疯子选择了" + g_lunPickText + "。";', send)
        self.assertNotIn("宿主", send)
        self.assertNotIn("g_roleName", send)
        notify = self._fn(
            source,
            "void BOTC_LunaticPickNotify (int q) {",
            "void BOTC_LunPickSend (int q) {",
        )
        self.assertIn("BOTC_LunPickQueue(BOTC_NameStr(q)", notify)
        self.assertNotIn("宿主", notify)
        # 「谁 是疯子」那条也只报座位，不带自认恶魔
        demons = self._fn(
            source,
            "void BOTC_NotifyDemonsLunatic () {",
            "void BOTC_LunaticPickNotify (int q) {",
        )
        self.assertIn("是疯子", demons)
        self.assertNotIn("宿主", demons)
        self.assertNotIn("g_roleName", demons)


class LleechSelfHostConfirmTests(unittest.TestCase):
    """痢蛭（100）首个夜晚把自己选为宿主：说书人二次确认（用户 2026-12-16）。"""

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    @staticmethod
    def _fn(source: str, head: str, tail: str) -> str:
        start = source.index(head)
        end = source.index(tail, start + len(head))
        return source[start:end]

    def _host_block(self, source: str) -> str:
        return self._fn(
            source,
            "    if (r == 100) {\n        t = g_skillT1[p];",
            "    // ■ 恐惧之灵（102）",
        )

    def _gate(self, source: str) -> str:
        return self._fn(
            source,
            "    // ■ 【痢蛭 / 疯子自认痢蛭 · 把自己选为宿主】",
            "    // 莽夫（37）",
        )

    def _answer(self, source: str) -> str:
        return self._fn(
            source,
            "void BOTC_LleechSelfAskAnswer (int ans) {",
            "void BOTC_LleechSelfAskClose () {",
        )

    def test_gate_runs_before_any_side_effect_and_writes_no_host(self) -> None:
        source = self._source()
        gate = self._gate(source)
        self.assertIn("g_lleechAskPass != p", gate)
        self.assertIn("g_skillT1[p] == p", gate)
        self.assertIn("BOTC_LeechHostPickNow(p)", gate)
        self.assertIn("BOTC_LleechSelfAskOpen(p);", gate)
        self.assertIn("return;", gate)
        # 拦截点必须排在所有副作用之前（莽夫醉酒、告知选择、打标记都还没发生）
        gate_pos = source.index("    // ■ 【痢蛭 / 疯子自认痢蛭 · 把自己选为宿主】")
        self.assertLess(
            source.index("BOTC_LleechSelfAskOpen(p);", gate_pos),
            source.index("BOTC_GoonTouch(p, g_skillT1[p]);", gate_pos),
        )
        self.assertLess(
            source.index("BOTC_LleechSelfAskOpen(p);", gate_pos),
            source.index("g_tokOn[(((g_teller * 14) + t) * 256) + 48] = true;", gate_pos),
        )
        # 拦截本身不写宿主记录
        self.assertNotIn("+ 120]", gate)
        self.assertNotIn("g_lleechHost =", gate)

        ask = self._fn(
            source,
            "void BOTC_LleechSelfAskOpen (int p) {",
            "void BOTC_LleechSelfAskAnswer (int ans) {",
        )
        self.assertIn("g_lleechAskP = p;", ask)
        self.assertIn("DialogSetVisible(g_lleechAskDlg, PlayerGroupSingle(g_teller), true);", ask)
        self.assertIn("g_skillPicking[p] = false;", ask)
        self.assertIn("DialogSetVisible(g_skillDlg[p], BOTC_SeatGroup(p), false);", ask)

    def test_lunatic_believing_lleech_shares_gate(self) -> None:
        source = self._source()
        pred = self._fn(
            source,
            "bool BOTC_LeechHostPickNow (int p) {",
            "// ■ 【痢蛭（100）· 把自己选为宿主 → 说书人二次确认】",
        )
        # 认的是「魔典上写的那只恶魔」：疯子和真身走同一个判定，首夜这一选就是选宿主
        self.assertIn("BOTC_ActRoleOf(p) != 100", pred)
        self.assertIn("BOTC_IsLunatic(p)", pred)
        self.assertIn("BOTC_ActingIsFirstNight(p)", pred)
        self.assertIn("BOTC_LleechHostMode(p)", pred)
        # 同一个确认入口 / 同一个待确认状态，不另建一套
        self.assertEqual(source.count("g_lleechAskP = p;"), 1)
        self.assertEqual(source.count("DialogSetVisible(g_lleechAskDlg, PlayerGroupSingle(g_teller), true);"), 1)

    def test_confirm_reenters_existing_flow_without_leech_tokens(self) -> None:
        source = self._source()
        answer = self._answer(source)
        self.assertIn("if (ans > 0) {", answer)
        # 确认 = 置一次性标记后重入原流程：疯子那一路不会走到设置宿主，自然不写 120 / 122
        self.assertIn("g_lleechAskPass = p;", answer)
        self.assertLess(answer.index("g_lleechAskPass = p;"), answer.index("BOTC_SkillConfirmCore(p);"))
        self.assertNotIn("BOTC_LleechSetHost(", answer)
        # 真痢蛭的宿主设置仍然只有一条路径
        self.assertIn("BOTC_LleechSetHost(p, t);", self._host_block(source))

        set_host = self._fn(
            source,
            "void BOTC_LleechSetHost (int p, int t) {",
            "void BOTC_LleechSelfAskOpen (int p) {",
        )
        self.assertIn("g_tokOn[(((g_teller * 14) + t) * 256) + 120] = true;", set_host)
        self.assertIn("g_tokOn[(((g_teller * 14) + p) * 256) + 122] = true;", set_host)
        self.assertIn("g_lleechHost = t;", set_host)

    def test_reject_reopens_selection_without_leaving_host_record(self) -> None:
        source = self._source()
        answer = self._answer(source)
        # 先清待确认与一次性标记，再按答案分叉
        self.assertLess(answer.index("g_lleechAskP = 0;"), answer.index("if (ans > 0) {"))
        self.assertIn("BOTC_SkillOpen(p);", answer)
        self.assertIn("没有留下任何宿主记录", answer)
        # 拒绝分支里没有任何标记写入
        self.assertNotIn("BOTC_LleechSetHost(", answer)
        self.assertNotIn("+ 120]", answer)
        self.assertNotIn("+ 122]", answer)
        self.assertNotIn("g_lleechHost =", answer)

    def test_answer_invalidates_by_host_pick_not_by_ability(self) -> None:
        source = self._source()
        answer = self._answer(source)
        # 疯子没有 100 这份能力，用 HasAbility 判定会把「自认痢蛭」误判成失效
        self.assertIn("if (!BOTC_LeechHostPickNow(p)) {", answer)
        self.assertNotIn("BOTC_HasAbility(p, 100)", answer)

    def test_pending_state_is_cleared_on_reset_swap_and_phase_cancel(self) -> None:
        source = self._source()
        close = self._fn(
            source,
            "void BOTC_LleechSelfAskClose () {",
            "// 理发师交换：把「今晚理发」标记撤掉、恢复状态",
        )
        self.assertIn("g_lleechAskP = 0;", close)
        self.assertIn("g_lleechAskPass = 0;", close)
        self.assertIn("DialogSetVisible(g_lleechAskDlg, PlayerGroupAll(), false);", close)
        # 第二局 / 切阶段 / 换座取消 / 换座结算 / 换说书人：都要清理
        self.assertGreaterEqual(source.count("BOTC_LleechSelfAskClose();"), 5)
        # 二次确认框要对说书人建好、并在两个点击分发链上都接上
        self.assertIn("BOTC_BuildLleechSelfAsk();", source)
        self.assertEqual(source.count("BOTC_LleechSelfAskAnswer(1);"), 2)
        self.assertEqual(source.count("BOTC_LleechSelfAskAnswer(0);"), 2)


class TokenPanelBottomRowTests(unittest.TestCase):
    """【token 面板底部按钮】（用户 2026-12-12 / 2026-12-26 V3）：十项一排，宽度按弹窗宽度统一计算。"""

    def _source(self) -> str:
        return (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(
            encoding="utf-8-sig"
        )

    def test_build_token_panel_has_single_computed_bottom_row(self) -> None:
        source = self._source()
        start = source.index("void BOTC_BuildTok () {")
        end = source.index("\nint BOTC_Lerp", start)
        build = source[start:end]

        # 顶部不再有关闭按钮（原来固定在 1160, 8 的 100×34 那一枚）
        self.assertNotIn("1160, 8", build)
        # 关闭和清除全部改到底部同一行，宽度取自统一算出的 bw
        self.assertIn('g_tokClose = BOTC_NewButton(g_tokDlg, bw, 36, bx, 562, "关闭");', build)
        self.assertIn('g_tokClear = BOTC_NewButton(g_tokDlg, bw, 36, bx, 562, "清除全部");', build)
        # 10 个按钮（8 个分类页签 + 清除全部 + 关闭）、宽度和起点统一算，不再逐个硬编码坐标
        self.assertIn("q = 10;", build)
        self.assertIn("bw = ((1320 - 28) - ((q - 1) * 8)) / q;", build)
        self.assertIn("bx = 14 + (slack / 2);", build)
        self.assertIn("for (t = 0; t < q; t += 1) {", build)
        self.assertIn("BOTC_TokTabName(BOTC_TokTabFilter(t))", build)
        self.assertNotIn("224 + t * 136", build)

    def test_bottom_row_geometry_fits_and_does_not_overlap(self) -> None:
        source = self._source()
        self.assertIn("bw = ((1320 - 28) - ((q - 1) * 8)) / q;", source)
        dialog_w = 1320
        dialog_h = 640
        margin = 14
        gap = 8
        count = 10
        usable = (dialog_w - (margin * 2)) - ((count - 1) * gap)
        width = usable // count
        slack = usable - (width * count)
        x = margin + (slack // 2)
        row_y = 562
        row_h = 36
        rects = []
        for _ in range(count):
            rects.append((x, x + width))
            x = x + width + gap

        # 横向：都在弹窗内、等宽、相邻不重叠
        self.assertGreaterEqual(rects[0][0], margin)
        self.assertLessEqual(rects[-1][1], dialog_w - margin)
        for left, right in rects:
            self.assertEqual(right - left, width)
        for prev, cur in zip(rects, rects[1:]):
            self.assertGreaterEqual(cur[0] - prev[1], gap)
        # 四字按钮不截断：10 等分每格 122，仍放得下四个汉字（字号 16，约 64 像素）
        self.assertGreaterEqual(width, 120)
        # 纵向：底边在弹窗内，且不与翻页行（512..546）重叠
        self.assertLessEqual(row_y + row_h, dialog_h)
        self.assertGreaterEqual(row_y, 512 + 34 + 8)
        # 顺序：第一格「全部」贴左，最后一格「关闭」贴右
        self.assertEqual(rects[0][0], 14)
        self.assertEqual(rects[-1][1], 1306)

    def test_buttons_and_click_mapping_follow_new_order(self) -> None:
        source = self._source()
        # 「常用」按钮删除，第 0 格是「全部」
        self.assertIn("int BOTC_TokTabFilter (int i)", source)
        self.assertIn("if (i <= 0) {\n        return 7;", source)
        self.assertIn('return "外来者";', source)
        self.assertNotIn('return "常用";', source)
        self.assertNotIn('return "外来";', source)
        # 点击分发同样走筛选值映射，8 格分类按钮（含第 8 格「自定义」）
        start = source.index("bool BOTC_TokClick (int p, int c) {")
        end = source.index("\nvoid ", start)
        click = source[start:end]
        self.assertIn("for (q = 0; q < 8; q += 1) {", click)
        self.assertIn("g_tokFilter[p] = BOTC_TokTabFilter(q);", click)
        # 默认停在「全部」，不再默认「常用」（0）
        self.assertIn("g_tokFilter[i] = 7;", source)


if __name__ == "__main__":
    unittest.main()
