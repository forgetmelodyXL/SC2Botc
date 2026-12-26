from __future__ import annotations

import json
import re
import struct
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"
SPEC_PATH = REPO_ROOT / "roles" / "role_183_fiddler.json"
WIKI_INDEX_PATH = REPO_ROOT / "docs" / "wiki" / "BOTC角色页索引.md"


def load_script() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8-sig")


def function_body(script: str, signature: str) -> str:
    start = script.index(signature)
    # 找到与签名同一层的收尾大括号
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


class FiddlerMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    def test_role_metadata(self) -> None:
        self.assertIn(
            'g_roleName[183] = "小提琴手";     g_roleTeam[183] = 4; g_roleAlign[183] = 0;',
            self.script,
        )
        self.assertIn(
            "g_roleTag[183] = 0; g_roleTargets[183] = 0; g_roleAct[183] = 0; g_legacyOn[183] = false;",
            self.script,
        )

    def test_spec_matches_script(self) -> None:
        self.assertEqual(self.spec["index"], 183)
        self.assertEqual(self.spec["name"], "小提琴手")
        self.assertEqual(self.spec["name_en"], "Fiddler")
        self.assertEqual(self.spec["team"], "legend")
        self.assertEqual(self.spec["alignment"], "good")
        self.assertEqual(self.spec["script"], [])
        self.assertIsNone(self.spec["night_order"]["first"])
        self.assertIsNone(self.spec["night_order"]["other"])
        self.assertEqual(self.spec["tokens"], [])

    def test_ability_text_and_keywords(self) -> None:
        self.assertIn(
            'g_tipAbility[183] = StringToText("每局游戏限一次，恶魔可以秘密选择一名对立阵营的玩家，'
            '所有玩家要表决：这两名玩家中谁的阵营获胜。（平局邪恶阵营获胜）");',
            self.script,
        )
        self.assertIn('g_roleKey[183] = "每局限一次|特殊胜利";', self.script)
        self.assertEqual(self.spec["role_keywords"], "每局限一次|特殊胜利")

    def test_ability_categories_registered(self) -> None:
        self.assertIn("BOTC_AbilCatMark(183, 23); BOTC_AbilCatMark(183, 26);", self.script)
        self.assertEqual(
            self.spec["ability_categories"], ["特殊胜利失败条件", "限次能力"]
        )

    def test_detail_page_registered(self) -> None:
        self.assertIn("g_tipRoleAt[183] = 21383; g_tipRoleN[183] = 20;", self.script)
        self.assertIn(
            "g_tipP1At[183] = 21384; g_tipP1N[183] = 1; g_tipP2At[183] = 21386; g_tipP2N[183] = 5;",
            self.script,
        )
        missing = [
            index
            for index in range(21383, 21383 + 20)
            if f"g_tipLine[{index}] =" not in self.script
        ]
        self.assertEqual(missing, [])

    def test_no_night_order_or_token(self) -> None:
        self.assertNotIn("g_noAllFirst[183]", self.script)
        self.assertNotIn("g_noAllOther[183]", self.script)
        self.assertNotRegex(self.script, r"g_tokRole\[[^\]]+\] = 183;")
        self.assertNotRegex(self.script, r"g_tokName\[[^\]]+\] = \"[^\"]*小提琴")

    def test_wiki_index_row_updated(self) -> None:
        wiki = WIKI_INDEX_PATH.read_text(encoding="utf-8")
        self.assertIn(
            "| 小提琴手 | Fiddler | 传奇角色 | 特殊胜利失败条件、限次能力 | 183 | 有 | — |",
            wiki,
        )

    def test_artwork_uses_dedicated_role_icon(self) -> None:
        artwork = self.spec["artwork"]
        self.assertEqual(artwork["role_icon"], "botc_role183.dds")
        self.assertEqual(artwork["night_icon"], "botc_night183.dds")
        self.assertIn("assets/source/role_183_fiddler.png", artwork["source"])
        for marker in ("尚未提供", "未入库", "待补", "TODO"):
            self.assertNotIn(marker, artwork["source"])
        source = REPO_ROOT / "assets" / "source" / "role_183_fiddler.png"
        self.assertTrue(source.is_file())
        raw_source = source.read_bytes()
        if raw_source.startswith(b"version https://git-lfs.github.com/spec/"):
            self.skipTest("Git LFS 指针，未拉取真实 PNG")
        width, height = struct.unpack_from(">II", raw_source, 16)
        self.assertEqual((width, height), (200, 200))
        path = REPO_ROOT / "assets" / "game" / "botc_role183.dds"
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


class FiddlerMidGameOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_role_never_enters_board_pool(self) -> None:
        self.assertNotRegex(self.script, r"g_boardRole\[[^\]]+\] = 183;")
        self.assertNotRegex(self.script, r"g_boardLegacy\[[^\]]+\] = 183;")
        self.assertNotIn("BOTC_BoardLegacyAddAll(183)", self.script)
        start = self.script.index("void BOTC_LegacyApply (int b) {")
        body = self.script[start : self.script.index("\n}", start)]
        self.assertIn("g_legacyOn[183] = false;", body)

    def test_mid_game_whitelist_contains_angel_and_fiddler(self) -> None:
        count = function_body(self.script, "int BOTC_LegMidCount () {")
        self.assertIn("return 2;", count)
        role = function_body(self.script, "int BOTC_LegMidRole (int idx) {")
        self.assertIn("return 177;", role)
        self.assertIn("return 183;", role)
        panel = function_body(self.script, "void BOTC_LegacyPanelRender () {")
        # 2026-12-25：面板改为统一走 BOTC_LegListRole()，中途白名单由它转发到 BOTC_LegMidRole()。
        self.assertIn("r = BOTC_LegListRole(idx);", panel)
        listing = function_body(self.script, "int BOTC_LegListRole (int idx) {")
        self.assertIn("return BOTC_LegMidRole(idx);", listing)
        self.assertNotIn("r = 177 + idx;", panel)

    def test_player_side_legacy_table_scans_to_183(self) -> None:
        render = function_body(self.script, "void BOTC_LegacyRender (int p) {")
        self.assertIn("for (i = 0; i < 184; i += 1) {", render)

    def test_mid_game_toggle_routes_fiddler(self) -> None:
        toggle = function_body(self.script, "void BOTC_LegacyRowToggle (int i) {")
        self.assertIn("if (r == 183) {", toggle)
        self.assertIn("BOTC_FiddlerStart();", toggle)

    def test_fibbin_still_rejects_mid_game_join(self) -> None:
        toggle = function_body(self.script, "void BOTC_LegacyRowToggle (int i) {")
        self.assertIn("if (r == 182 && g_started) {", toggle)
        self.assertIn("不能中途加入", toggle)

    def test_no_board_candidate_in_spec(self) -> None:
        spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
        self.assertEqual(spec["script"], [])


class FiddlerAutomationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def body(self, signature: str) -> str:
        return function_body(self.script, signature)

    def test_start_is_daytime_public_chat_only(self) -> None:
        body = self.body("void BOTC_FiddlerStart () {")
        self.assertIn("if (g_isNight || g_chatMode != 2) {", body)
        self.assertIn("if (g_phase != 0 && g_phase != 1) {", body)
        self.assertIn("if (!g_started || g_gameOver) {", body)
        self.assertIn("if (g_fidUsed) {", body)

    def test_start_requires_living_demon_and_rejects_fake_zombuul(self) -> None:
        body = self.body("void BOTC_FiddlerStart () {")
        self.assertIn("BOTC_SeatDead(i) || g_zombFake[i]", body)
        self.assertIn("BOTC_IsDemonSeat(i)", body)
        self.assertIn("场上没有可参赛的存活恶魔", body)

    def test_skill_panels_blocked_while_contest_runs(self) -> None:
        body = self.body("void BOTC_SkillOpen (int p) {")
        self.assertIn("if (!blocked && g_fidStage != 0) {", body)
        self.assertIn("比赛流程进行中", body)

    def test_point_start_already_blocks_on_contest(self) -> None:
        body = self.body("void BOTC_PointStart () {")
        self.assertIn("if (g_fidStage != 0) {", body)

    def test_cancel_revokes_join_without_state(self) -> None:
        body = self.body("void BOTC_FiddlerCancel () {")
        self.assertIn("g_fidStage = 0;", body)
        self.assertIn("g_legacyOn[183] = false;", body)
        self.assertIn("g_fidDemon = 0;", body)
        self.assertIn("g_fidFoe = 0;", body)
        self.assertIn("没有留下任何状态", body)

    def test_demon_pick_opens_only_demon_panel(self) -> None:
        body = self.body("void BOTC_FiddlerDemonPick (int q) {")
        self.assertIn("if (BOTC_SeatDead(q) || g_zombFake[q]) {", body)
        self.assertIn("if (!BOTC_IsDemonSeat(q)) {", body)
        self.assertIn("DialogSetVisible(g_grimDlg, BOTC_SeatGroup(q), true);", body)
        self.assertIn("g_fidStage = 2;", body)

    def test_foe_pick_enforces_opposing_alignment(self) -> None:
        body = self.body("void BOTC_FiddlerFoePick (int p, int q) {")
        self.assertIn("seat != g_fidDemon", body)
        self.assertIn("BOTC_SeatAlign(q) == BOTC_SeatAlign(g_fidDemon)", body)
        self.assertIn("g_fidStage = 3;", body)
        self.assertIn("TimerStart(g_tFid, 120.0, false, c_timeGame);", body)
        self.assertIn("BOTC_DeclareRender();", body)
        self.assertIn("BOTC_PubAnnounce(", body)

    def test_discussion_blocks_claim_buttons(self) -> None:
        # 用户 2026-12-26：讨论期间不再隐藏入口，按钮保持可见，点击时才提示不可用原因。
        render = self.body("void BOTC_DeclareRender () {")
        self.assertNotIn("if (g_fidStage == 3) {", render)
        open_body = self.body("void BOTC_DeclareOpen (int p) {")
        self.assertIn("if (g_fidStage == 3) {", open_body)
        click = self.body("void BOTC_DeclareClick (int p) {")
        self.assertIn("if (g_fidStage == 3) {", click)

    def test_discussion_timer_auto_starts_10s_vote(self) -> None:
        timer = self.body(
            "bool BOTC_FiddlerTimer_Func (bool testConds, bool runActions) {"
        )
        self.assertIn("if (g_fidStage != 3) {", timer)
        self.assertIn("BOTC_FiddlerVoteStart();", timer)
        vote = self.body("void BOTC_FiddlerVoteStart () {")
        self.assertIn("TimerStart(g_tVote, 10.0, false, c_timeGame);", vote)
        self.assertIn("g_fidStage = 4;", vote)
        self.assertIn("BOTC_DeclareRender();", vote)

    def test_vote_includes_dead_without_consuming_dead_vote(self) -> None:
        start = self.body("void BOTC_FiddlerVoteStart () {")
        self.assertIn("for (i = 2; i <= 13; i += 1) {", start)
        pick = self.body("void BOTC_FiddlerPick (int p, int q) {")
        self.assertIn("g_fidVote[seat] = 1;", pick)
        self.assertIn("g_fidVote[seat] = 2;", pick)
        self.assertNotIn("g_deadVoteUsed", pick)
        self.assertNotIn("g_vote[", pick)

    def test_vote_timer_dispatches_before_other_consumers(self) -> None:
        timer = self.body(
            "bool BOTC_VoteTimer_Func (bool testConds, bool runActions) {"
        )
        self.assertLess(timer.index("g_fidStage == 4"), timer.index("g_pointOn"))

    def test_tie_gives_evil_and_uses_unique_win_exit(self) -> None:
        end = self.body("void BOTC_FiddlerVoteEnd () {")
        self.assertIn("if (a == b) {", end)
        self.assertIn("BOTC_ShowWin(1,", end)
        self.assertIn("BOTC_ShowWin(side,", end)
        self.assertIn("side = BOTC_SeatAlign(g_fidDemon);", end)
        self.assertIn("side = BOTC_SeatAlign(g_fidFoe);", end)
        self.assertNotIn("g_manualWin", end)
        self.assertIn("g_fidUsed = true;", end)
        self.assertIn("BOTC_VoteLogAdd(", end)
        self.assertIn("BOTC_PmStore(", end)

    def test_once_per_game_and_new_game_reset(self) -> None:
        reset = self.body("void BOTC_FiddlerReset () {")
        self.assertIn("g_fidUsed = false;", reset)
        self.assertIn("g_legacyOn[183] = false;", reset)
        game_reset = self.body("void BOTC_ResetGameVars () {")
        self.assertIn("BOTC_FiddlerReset();", game_reset)

    def test_timer_registered(self) -> None:
        self.assertIn(
            'g_tFidTrig = TriggerCreate("BOTC_FiddlerTimer_Func");', self.script
        )
        self.assertIn("TriggerAddEventTimer(g_tFidTrig, g_tFid);", self.script)

    def test_storyteller_panel_button_removed(self) -> None:
        # 2026-12-24：说书人工具面板不再单独给【小提琴手】按钮，入口统一在【添加传奇/奇遇角色】面板。
        self.assertNotIn("g_fidBtn", self.script)
        self.assertNotIn('BOTC_NewButton(g_specDlg, 255, 56, 315, 336, "小提琴手")', self.script)
        self.assertIn("BOTC_FiddlerDemonPick(q);", self.script)
        self.assertIn("BOTC_FiddlerFoePick(p, q);", self.script)
        self.assertIn("BOTC_FiddlerPick(p, q);", self.script)

    def test_legend_panel_keeps_mid_join_entry(self) -> None:
        # 中途加入流程入口仍可达：传奇/奇遇面板的 183 行 → BOTC_FiddlerStart()。
        mid = function_body(self.script, "int BOTC_LegMidRole (int idx) {")
        self.assertIn("return 183;", mid)
        render = function_body(self.script, "void BOTC_LegacyPanelRender () {")
        self.assertIn("BOTC_LegListRole(idx)", render)
        toggle = function_body(self.script, "void BOTC_LegacyRowToggle (int i) {")
        self.assertIn("if (r == 183) {", toggle)
        self.assertIn("BOTC_FiddlerStart();", toggle)

    def test_no_automation_when_unused(self) -> None:
        self.assertNotRegex(self.script, r"BOTC_(?:AutoWakeNext|WakeApply|SkillOpen)[^\n]*183")
        self.assertIn("g_roleAct[183] = 0;", self.script)


if __name__ == "__main__":
    unittest.main()
