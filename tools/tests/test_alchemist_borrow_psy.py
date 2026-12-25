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


class CerenChipSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_role_lookup_follows_source_seat_records(self) -> None:
        body = function_body(self.script, "int BOTC_CerenMadRoleOf (int s) {")
        self.assertIn("g_cerenTgt[src] == s", body)
        self.assertIn("g_cerenOld[src] == s", body)
        self.assertIn("return g_cerenTgtRole[src];", body)

    def test_chip_falls_back_to_token_short_name(self) -> None:
        body = function_body(self.script, "string BOTC_CerenMadChip (int s) {")
        self.assertIn("BOTC_CerenMadRoleOf(s)", body)
        self.assertIn("return g_tokShort[71];", body)

    def test_grim_chip_and_seat_dump_use_role_name(self) -> None:
        grim = function_body(self.script, "void BOTC_GrimRender (int ob) {")
        self.assertIn("if (t == 71 && !fake && !snap) {", grim)
        self.assertIn("BOTC_CerenMadChip(q)", grim)
        dump = function_body(self.script, "void BOTC_SeatDump (int q) {")
        self.assertIn("BOTC_CerenMadChip(q)", dump)

    def test_token_still_placed_on_target_by_acting_seat(self) -> None:
        body = function_body(self.script, "void BOTC_CerenApply (int src, int who, int role) {")
        self.assertIn("g_cerenTgt[src] = who;", body)
        self.assertIn("+ 71] = true;", body)


class AlchemistTwinPairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_borrow_applier_pairs_twin_immediately(self) -> None:
        start = self.script.index("if (g_pickMode[ob] == 21) {")
        end = self.script.index("if (g_pickMode[ob] == 22) {", start)
        block = self.script[start:end]
        self.assertIn("if (idx == 64) {", block)
        self.assertIn("g_twinA = alcSeat;", block)
        self.assertIn("BOTC_MiFnOpen(alcSeat, 23);", block)

    def test_auto_pair_gate_no_longer_required(self) -> None:
        # 旧门槛仍留在夜首给真身镜像双子用，但炼金这条落账不再依赖它
        self.assertIn("g_nightNum <= 1 && BOTC_RoleEffInPlay(64)", self.script)
        start = self.script.index("if (g_pickMode[ob] == 21) {")
        end = self.script.index("if (g_pickMode[ob] == 22) {", start)
        code = "\n".join(
            line for line in self.script[start:end].splitlines() if not line.strip().startswith("//")
        )
        self.assertNotIn("BOTC_RoleEffInPlay(64)", code)
        self.assertNotIn("g_nightNum", code)


class PsychopathRechooseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_pick_routes_ability_holders_to_rechoose_ask(self) -> None:
        body = function_body(self.script, "void BOTC_PsyPick (int p, int q) {")
        self.assertIn("BOTC_PsyRedoAsk(p, q);", body)
        self.assertIn("g_alcBorrowBy[p] == 85 || BOTC_PsyAlchemistInScript()", body)
        # 每次声称（含重选）都要重新问一次，不能因为「保留原目标」跳过
        self.assertNotIn("redoSame", body)

    def test_repick_reuses_claim_announcement(self) -> None:
        body = function_body(self.script, "void BOTC_PsyPick (int p, int q) {")
        hits = [ln.strip() for ln in body.splitlines() if "BOTC_PubAnnounce(" in ln]
        self.assertEqual(len(hits), 1)
        self.assertIn('BOTC_NameStr(p) + " 声称自己是【精神病患者】，并公开选择 "', hits[0])

    def test_trigger_only_needs_both_roles_in_script(self) -> None:
        body = function_body(self.script, "bool BOTC_PsyAlchemistInScript () {")
        self.assertIn("BOTC_RoleInScript(84)", body)
        self.assertIn("BOTC_RoleInScript(95)", body)
        self.assertNotIn("BOTC_HasAbility", body)

    def test_must_change_blocks_original_target(self) -> None:
        body = function_body(self.script, "void BOTC_PsyPick (int p, int q) {")
        self.assertIn("if (g_psyRedoMust[p] && g_psyRedoFrom[p] > 0 && g_psyRedoFrom[p] == q) {", body)
        self.assertIn("必须换一名玩家", body)

    def test_judge_kind_37_timeout_defaults_to_no(self) -> None:
        body = function_body(self.script, "void BOTC_JudgeAsk (int kind, string title, int a, int b, int c) {")
        self.assertIn("if (kind == 37) { yl = ", body)
        start = body.index("if (kind == 37) {\n        g_judgeAskSec")
        kind = body[start : body.index("}", start) + 1]
        self.assertIn("g_judgeAskSec = 20;", kind)
        self.assertIn("g_judgeTimeoutAns = 0;", kind)
        answer = function_body(self.script, "void BOTC_JudgeAnswer (int yes) {")
        branch = answer[answer.index("if (kind == 37) {") :]
        branch = branch[: branch.index("\n    }") + 6]
        self.assertIn("BOTC_PsyRedoOpen(a, b);", branch)
        self.assertIn("BOTC_PsyAsk(a, b);", branch)

    def test_reject_announces_publicly_without_target(self) -> None:
        body = function_body(self.script, "void BOTC_PsyRedoOpen (int p, int q) {")
        self.assertIn("BOTC_PubAnnounce(", body)
        line = [ln for ln in body.splitlines() if "BOTC_PubAnnounce(" in ln][0]
        self.assertIn("说书人要求他重新选择一名玩家", line)
        self.assertNotIn("BOTC_NameStr(q)", line)
        self.assertIn("g_declarePick[g_who[p]] = true;", body)
        self.assertIn("g_psyDeclare[g_who[p]] = true;", body)

    def test_state_cleared_on_cancel_day_change_and_deal(self) -> None:
        cancel = function_body(self.script, "void BOTC_DeclareClick (int p) {")
        self.assertIn("g_psyRedoMust[BOTC_PosOf(p)] = false;", cancel)
        dawn = function_body(self.script, "void BOTC_DawnResolveCore () {")
        self.assertIn("g_psyRedoMust[q] = false;", dawn)
        deal = function_body(self.script, "void BOTC_Deal () {")
        self.assertIn("g_psyRedoMust[i] = false;", deal)
        reset = function_body(self.script, "void BOTC_ResetGameVars () {")
        self.assertIn("g_psyRedoMust[i] = false;", reset)

    def test_seat_swap_moves_rechoose_state(self) -> None:
        body = function_body(self.script, "void BOTC_SwapPerSeatRuntime (int x, int y) {")
        self.assertIn("g_psyRedoFrom[x] = g_psyRedoFrom[y]", body)
        self.assertIn("g_psyRedoMust[x] = g_psyRedoMust[y]", body)

    def test_timeout_tick_covers_kind_37(self) -> None:
        tick = function_body(self.script, "bool BOTC_Tick_Func (bool testConds, bool runActions) {")
        self.assertIn("g_judgeKind == 37", tick)

    def test_reject_loops_back_into_new_claim(self) -> None:
        # 循环：声称播报 → 驳回播报 → 新声称播报 → 再问；多轮都由重新点头像触发
        pick = function_body(self.script, "void BOTC_PsyPick (int p, int q) {")
        redo = function_body(self.script, "void BOTC_PsyRedoOpen (int p, int q) {")
        self.assertLess(pick.index("BOTC_PubAnnounce("), pick.index("BOTC_PsyRedoAsk(p, q);"))
        self.assertIn("g_psyDeclare[g_who[p]] = true;", redo)
        self.assertIn("g_declarePick[g_who[p]] = true;", redo)
        self.assertIn("说书人要求他重新选择一名玩家", redo)
        redo_hits = [ln.strip() for ln in redo.splitlines() if "BOTC_PubAnnounce(" in ln]
        self.assertEqual(len(redo_hits), 1)     # 驳回只补一条，正常声称那条在 BOTC_PsyPick

    def test_multi_round_does_not_consume_extra_uses(self) -> None:
        redo = function_body(self.script, "void BOTC_PsyRedoOpen (int p, int q) {")
        self.assertNotIn("g_psyDone", redo)
        self.assertNotIn("g_psyLockDay", redo)
        self.assertNotIn("g_psyDay", redo)
        self.assertNotIn("BOTC_DeclareCdSet", redo)


class TwinPairAlignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def test_align_guard_only_compares_effective_align(self) -> None:
        body = function_body(self.script, "bool BOTC_TwinAlignOK (int a, int b) {")
        self.assertIn("BOTC_SeatAlign(a) == BOTC_SeatAlign(b)", body)
        # 不能假设「镜像双子=善良、对立双子=邪恶」
        self.assertNotIn("== 1)", body)
        self.assertNotIn("== 2", body)

    def test_pair_validation_delegates_to_align_guard(self) -> None:
        body = function_body(self.script, "bool BOTC_TwinPair (int q, int role) {")
        self.assertIn("BOTC_TwinAlignOK(g_twinA, q)", body)
        self.assertNotIn("BOTC_RoleTeam", body)

    def test_need_name_follows_mirror_twin_align(self) -> None:
        body = function_body(self.script, "string BOTC_TwinNeedName (int a) {")
        self.assertIn("BOTC_SeatAlign(a) == 1", body)
        self.assertIn('return "善良";', body)
        self.assertIn('return "邪恶";', body)

    def test_panel_title_and_notice_use_need_name(self) -> None:
        panel = function_body(self.script, "void BOTC_MiFnOpen (int seat, int role) {")
        self.assertIn("BOTC_TwinNeedName(seat)", panel)
        start = self.script.index("if (g_pickMode[ob] == 21) {")
        end = self.script.index("if (g_pickMode[ob] == 22) {", start)
        self.assertIn("BOTC_TwinNeedName(alcSeat)", self.script[start:end])

    def test_grim_fill_filters_same_align_candidate(self) -> None:
        body = function_body(self.script, "bool BOTC_TellerSeatFormClick (int q) {")
        self.assertIn("g_miRole == 83", body)
        self.assertIn("BOTC_SeatAlign(q) == BOTC_SeatAlign(g_miSeat)", body)
        self.assertIn("BOTC_TwinNeedName(g_miSeat)", body)

    def test_evil_alchemist_pairs_good_twin_path(self) -> None:
        # 邪恶炼金术士（赏金猎人打「邪恶」token 15 → BOTC_SeatAlign = 1）借到镜像双子：
        #   提示要「善良」对立双子；候选放行善良、挡掉邪恶；配对校验仍只比有效阵营。
        need = function_body(self.script, "string BOTC_TwinNeedName (int a) {")
        self.assertIn("BOTC_SeatAlign(a) == 1", need)
        raw = function_body(self.script, "int BOTC_RawSeatAlign (int q) {")
        self.assertIn("+ 15]) {", raw)                 # 赏金猎人转邪恶的写点
        self.assertIn("return 1;", raw)
        fill = function_body(self.script, "bool BOTC_TellerSeatFormClick (int q) {")
        self.assertNotIn("BOTC_SeatAlign(q) == 0", fill)   # 不能只放行善良
        self.assertNotIn("BOTC_SeatAlign(q) == 1", fill)   # 也不能只放行邪恶
        pair = function_body(self.script, "bool BOTC_TwinPair (int q, int role) {")
        self.assertIn("BOTC_TwinAlignOK(g_twinA, q)", pair)


if __name__ == "__main__":
    unittest.main()
