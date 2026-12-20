"""无神论者（83）胜负判定的单测（用户 2026-12-20 规则）。

规则口径：
    · 说书人不是邪恶阵营的队友，也不并入善良方，不参与阵营结算；
    · 判定只有一条线：**处决说书人那一刻，真无神论者在不在场**；
    · 三条路径：a) 恶魔活着、只剩两名玩家存活 → 常规邪恶胜；
                b) 处决说书人 + 真无神论者在场 → 善良胜（在场邪恶一并落败）；
                c) 处决说书人 + 真无神论者不在场 → 邪恶胜；
    · 「在场」= 能力有效（未中毒 / 未醉酒 / 未失去能力），**死亡也算在场**（角色卡「即使你已死亡」）；
      哲学家 / 食人族 / 赋予能力 / 麻脸巫婆中途创造的都算；仅剧本挂名、伪装不算。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
流程接线（判胜分支、提名条件、整队结算、政客）用结构断言锁定，避免另抄一份算法。
"""

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ATHEIST = 83


_CLEAN = None


def clean_source() -> str:
    """整份脚本只屏蔽一次注释 / 字符串（7.9 MB，多次屏蔽会很慢）。"""
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(
            SCRIPT.read_bytes().decode("utf-8-sig")
        )
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
    """返回函数体最外层大括号的位置（用于取函数体 / 子块）。"""
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening, closing
    raise AssertionError(f"找不到函数定义：{name}")


def function_body(name: str) -> str:
    opening, closing = function_span(name)
    return clean_source()[opening + 1 : closing]


def raw_function_body(name: str) -> str:
    """取未屏蔽字符串的函数体（只用来核对 UI 文案字面量）。"""
    opening, closing = function_span(name)
    return SCRIPT.read_bytes().decode("utf-8-sig")[opening + 1 : closing]


def sub_block(name: str, marker: str) -> str:
    """取函数里第一处 marker 之后的 { ... } 整块（含大括号）。"""
    clean = clean_source()
    opening, closing = function_span(name)
    body = clean[opening:closing]
    if body.find(marker) < 0:
        raise AssertionError(f"{name} 里找不到 {marker}")
    start = opening + body.index(marker)
    brace = clean.index("{", start)
    end = matching_brace(clean, brace)
    return clean[brace : end + 1]


class AtheistTrueSeatTests(unittest.TestCase):
    """BOTC_AtheistTrueSeat：处决那一刻「真无神论者在场」的唯一口径。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistTrueSeat")

    def scan(self, on=(2, 3, 4, 5), dead=(), works=()):
        scope = {"g_seatOn": Array(14, "g_seatOn")}
        for q in on:
            scope["g_seatOn"].set(q, True)
        funcs = {
            "BOTC_SeatDead": lambda q: q in set(dead),
            "BOTC_AbilityWorks": lambda q, role: q in set(works) and role == ATHEIST,
        }
        return run_function_body(self.body, scope, funcs)

    def test_alive_and_ability_works_is_in_play(self) -> None:
        self.assertEqual(self.scan(works=(4,)), 4)

    def test_midgame_created_counts(self) -> None:
        # 哲学家借 / 食人族吃 / 说书人【赋予能力】/ 麻脸巫婆中途创造 都走 BOTC_AbilityWorks。
        self.assertEqual(self.scan(works=(5,)), 5)

    def test_dead_still_counts(self) -> None:
        # 角色卡「即使你已死亡」：死亡不 disqualify，只要能力仍然有效就在场。
        self.assertEqual(self.scan(dead=(3,), works=(3,)), 3)

    def test_dead_but_ability_removed_does_not_count(self) -> None:
        # 死亡 + token 224「失去能力」→ 能力失效，邪恶胜。
        self.assertEqual(self.scan(dead=(3,), works=()), 0)

    def test_dead_and_poisoned_or_drunk_does_not_count(self) -> None:
        # 死亡 + 中毒 / 醉酒（合并免疫分支后只有死者能被打上）→ 能力失效，邪恶胜。
        self.assertEqual(self.scan(dead=(3,), works=()), 0)

    def test_poison_or_drunk_does_not_count(self) -> None:
        # 中毒 / 醉酒 / token 224「失去能力」都由 BOTC_AbilityWorks 判 false。
        self.assertEqual(self.scan(works=()), 0)

    def test_disguise_or_drunkard_does_not_count(self) -> None:
        # 酒鬼（14）/ 提线木偶（93）以为自己是无神论者，但根本没有这项能力。
        self.assertEqual(self.scan(works=()), 0)

    def test_seat_off_does_not_count(self) -> None:
        self.assertEqual(self.scan(on=(3,), works=(2,)), 0)

    def test_only_counts_ability_not_registered_role(self) -> None:
        body = self.body
        self.assertIn("BOTC_AbilityWorks(q, 83)", body)
        self.assertNotIn("BOTC_SeatTrueRole", body)

    def test_death_not_used_as_filter(self) -> None:
        # 死亡不再是排除条件：函数体里不得出现 BOTC_SeatDead / BOTC_SettledDead。
        body = self.body
        self.assertNotIn("BOTC_SeatDead", body)
        self.assertNotIn("BOTC_SettledDead", body)


class AtheistTrueInPlayTests(unittest.TestCase):
    """BOTC_AtheistTrueInPlay：座位号 >= 2 才算在场。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistTrueInPlay")

    def run_with(self, seat: int) -> bool:
        return run_function_body(
            self.body, {}, {"BOTC_AtheistTrueSeat": lambda: seat}
        )

    def test_seat_number_means_in_play(self) -> None:
        self.assertTrue(self.run_with(3))

    def test_zero_seat_means_absent(self) -> None:
        self.assertFalse(self.run_with(0))


class TellerExecWinSideTests(unittest.TestCase):
    """路径 b / c：处决说书人的胜负线。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_TellerExecWinSide")

    def run_with(self, in_play: bool) -> int:
        return run_function_body(
            self.body, {}, {"BOTC_AtheistTrueInPlay": lambda: in_play}
        )

    def test_path_b_true_atheist_in_play_good_wins(self) -> None:
        self.assertEqual(self.run_with(True), 0)

    def test_path_c_no_true_atheist_evil_wins(self) -> None:
        self.assertEqual(self.run_with(False), 1)


class LastTwoWinSideTests(unittest.TestCase):
    """路径 a：只剩两名玩家存活。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_LastTwoWinSide")

    def run_with(self, atheist_game: bool, evil: int) -> int:
        return run_function_body(
            self.body,
            {},
            {
                "BOTC_AtheistGameOn": lambda: atheist_game,
                "BOTC_EvilTotalAll": lambda: evil,
            },
        )

    def test_path_a_regular_game_evil_wins(self) -> None:
        self.assertEqual(self.run_with(False, 0), 1)

    def test_atheist_game_with_evil_still_evil_wins(self) -> None:
        self.assertEqual(self.run_with(True, 2), 1)

    def test_pure_atheist_game_does_not_end(self) -> None:
        # 一个邪恶都没有 → 判「邪恶胜」等于没人获胜；这条不结束游戏。
        self.assertEqual(self.run_with(True, 0), 0)


class AtheistGameOnTests(unittest.TestCase):
    """BOTC_AtheistGameOn：剧本挂名或场上真有人拥有 83 能力。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistGameOn")

    def run_with(self, board: bool, seats=(), owners=()) -> bool:
        scope = {"g_seatOn": Array(14, "g_seatOn")}
        for q in seats:
            scope["g_seatOn"].set(q, True)
        funcs = {
            "BOTC_BoardHasRole": lambda r: board and r == ATHEIST,
            "BOTC_HasAbility": lambda q, role: q in set(owners) and role == ATHEIST,
        }
        return run_function_body(self.body, scope, funcs)

    def test_board_registered_atheist(self) -> None:
        self.assertTrue(self.run_with(True))

    def test_midgame_atheist_without_board_entry(self) -> None:
        self.assertTrue(self.run_with(False, seats=(2, 3), owners=(3,)))

    def test_no_atheist_at_all(self) -> None:
        self.assertFalse(self.run_with(False, seats=(2, 3)))

    def test_atheist_seat_must_be_on_table(self) -> None:
        self.assertFalse(self.run_with(False, seats=(3,), owners=(2,)))


class StorytellerWinDisplayTests(unittest.TestCase):
    """善良落败但场上没有任何邪恶玩家 → 说书人胜利（side 2），不按邪恶胜利展示。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_WinSideForDisplay")

    def run_with(self, side: int, evil: int) -> int:
        return run_function_body(
            self.body, {"side": side}, {"BOTC_EvilTotalAll": lambda: evil}
        )

    def test_no_evil_and_good_loses_shows_storyteller_win(self) -> None:
        # 路径 c（处决说书人但真无神论者能力无效）且整局没有邪恶玩家 → 说书人胜利。
        self.assertEqual(self.run_with(1, 0), 2)

    def test_evil_players_present_keeps_evil_win(self) -> None:
        self.assertEqual(self.run_with(1, 2), 1)

    def test_good_win_untouched(self) -> None:
        self.assertEqual(self.run_with(0, 0), 0)

    def test_draw_untouched(self) -> None:
        self.assertEqual(self.run_with(3, 0), 3)

    def test_showwin_normalizes_before_politician_ask(self) -> None:
        body = function_body("BOTC_ShowWin")
        self.assertIn("BOTC_WinSideForDisplay(side)", body)
        self.assertLess(
            body.index("BOTC_WinSideForDisplay(side)"),
            body.index("BOTC_PoliticianAsk"),
        )

    def test_winfinalize_also_normalizes(self) -> None:
        # 直接调 WinFinalize 的路径（政客回答等）同样不得按邪恶胜利结算。
        self.assertIn("BOTC_WinSideForDisplay(side)", function_body("BOTC_WinFinalize"))

    def test_storyteller_label_is_used(self) -> None:
        body = raw_function_body("BOTC_ShowWinNow")
        self.assertIn("说书人胜利", body)
        self.assertNotIn("特殊胜利", body)

    def test_storyteller_win_players_all_lose(self) -> None:
        body = function_body("BOTC_StatsRecord")
        self.assertIn("if (winSide == 2)", body)
        branch = body[body.index("if (winSide == 2)") : body.index("else if (al == winSide)")]
        self.assertIn("g_pointPendP[pid] = 50", branch)


class WinPathWiringTests(unittest.TestCase):
    """三条路径的接线：确认判胜确实走新函数，且不再有「说书人胜」。"""

    def test_checkwin_uses_last_two_gate_and_no_storyteller_win(self) -> None:
        body = function_body("BOTC_CheckWin")
        self.assertIn("BOTC_LastTwoWinSide()", body)
        self.assertNotIn("BOTC_ShowWin(2", body)

    def test_checkwin_keeps_no_demon_good_win_guard(self) -> None:
        # 「场上没有活着的恶魔 → 善良胜」在无神论者局仍然不套（无神论者局本来就没有恶魔）。
        self.assertIn(
            "demonAlive == 0 && !BOTC_AtheistOn()", function_body("BOTC_CheckWin")
        )

    def test_teller_execution_uses_true_in_play(self) -> None:
        block = sub_block("BOTC_ExecToggleAt", "if (q == 1)")
        self.assertIn("BOTC_TellerExecWinSide()", block)
        self.assertIn("BOTC_AtheistTrueSeat()", block)
        self.assertIn("BOTC_ShowWin(0", block)
        self.assertIn("BOTC_ShowWin(1", block)

    def test_teller_execution_does_not_touch_seat_state(self) -> None:
        # 处决说书人只结算胜负：不动任何玩家的存活 / 阵营，也不给说书人加阵营归属。
        block = sub_block("BOTC_ExecToggleAt", "if (q == 1)")
        for forbidden in (
            "BOTC_SetSeatRole",
            "BOTC_PoliticianSetWin",
            "BOTC_Revive",
            "g_mark[",
            "g_tokOn[",
            "BOTC_SeatAlignSet",
        ):
            self.assertNotIn(forbidden, block)

    def test_nomination_gate_unchanged(self) -> None:
        # 说书人可被提名的条件保持现状：剧本挂名 83 或自定义剧本才放开。
        self.assertIn(
            "q == 1 && !BOTC_BoardHasRole(83) && !BOTC_BoardHasCustomRole()",
            function_body("BOTC_NomPick"),
        )


class TeamSettlementTests(unittest.TestCase):
    """胜负是整队判定：同阵营无论死活一起赢，没有中立玩家。"""

    def test_congrats_lists_by_alignment_not_death(self) -> None:
        body = function_body("BOTC_CongratsText")
        self.assertIn("BOTC_WinAlignOf(q) != g_winSide", body)
        self.assertNotIn("BOTC_SeatDead", body)
        self.assertNotIn("BOTC_SettledDead", body)

    def test_stats_reward_every_aligned_player(self) -> None:
        body = function_body("BOTC_StatsRecord")
        self.assertIn("al == winSide", body)
        self.assertIn("g_pointPendP[pid] = 100", body)
        self.assertIn("g_pointPendP[pid] = 50", body)

    def test_storyteller_seat_not_in_seat_list(self) -> None:
        # 说书人（格子 1）不进座位表，因此不会被并进善良方的获胜名单。
        self.assertIn("for (i = 2; i <= 13; i += 1)", function_body("BOTC_BuildSeatList"))


class PoliticianTests(unittest.TestCase):
    """政客：落败且能力有效 → 说书人可让他转阵营并获胜。

    函数体里带中文字面量，galaxy_lite 的 tokenizer 不支持字符串，
    所以这一组只做源码结构断言（分支与 token 号逐条对照）。
    """

    def test_good_politician_joins_evil_and_wins(self) -> None:
        body = function_body("BOTC_PoliticianSetWin")
        evil_branch = body[body.index("if (winAlign == 1)") : body.index("else")]
        self.assertIn(") + 15] = true", evil_branch)
        self.assertIn(") + 14] = false", evil_branch)

    def test_politician_turned_good_side(self) -> None:
        body = function_body("BOTC_PoliticianSetWin")
        good_branch = body[body.index("else") :]
        self.assertIn(") + 14] = true", good_branch)
        self.assertIn(") + 15] = false", good_branch)

    def test_showwin_asks_politician_before_finalize(self) -> None:
        body = function_body("BOTC_ShowWin")
        self.assertIn("BOTC_PoliticianAsk(side, why1, why2)", body)
        self.assertLess(
            body.index("BOTC_PoliticianAsk(side, why1, why2)"),
            body.index("BOTC_WinFinalize(side, why1, why2)"),
        )

    def test_politician_ask_covers_both_sides(self) -> None:
        body = function_body("BOTC_PoliticianAsk")
        self.assertIn("if (side != 0 && side != 1)", body)
        self.assertIn("BOTC_AbilityWorks(i, 97)", body)
        self.assertIn("BOTC_SeatAlign(i) == winAlign", body)


class SourceInvariantTests(unittest.TestCase):
    """源码层不变式：case 相关函数仍然只有一处口径。"""

    def test_single_teller_exec_win_entry(self) -> None:
        # 处决说书人的胜负只能走 BOTC_TellerExecWinSide，不能再散落 BOTC_AtheistOn。
        clean = clean_source()
        self.assertEqual(clean.count("BOTC_AtheistTrueSeat()"), 2)

    def test_no_storyteller_side_emitter_left(self) -> None:
        clean = clean_source()
        self.assertNotIn("BOTC_ShowWin(2,", clean)


if __name__ == "__main__":
    unittest.main()
