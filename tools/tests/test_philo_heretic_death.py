"""哲学家复制异端分子（101）后死亡仍保留能力的单测（用户 2026-12-22）。

规则口径（钟楼百科《异端分子》）：
    · 「如果哲学家选择异端分子，随后死亡，哲学家仍然保留这个能力，因为那是
      『死后能力保留』的能力。然而，原始异端分子也会在哲学家死亡时恢复清醒，
      这意味着游戏中有两个正常生效的异端分子能力。」
    · 异端分子本身是「即使你已死亡」的被动：死亡不消失，中毒 / 醉酒 / 失去能力才失效。

原实现的问题：`BOTC_SourceGoneCleanup()` 在哲学家死亡时无条件清掉 token 70 与
`g_philoRoleBy`，`BOTC_HereticCount()` 于是再也读不到这份能力，胜负不再对调。
现在死亡瞬间能力仍生效时打 `g_hereticKeptFromBorrow` 快照，由
`BOTC_HereticCount()` 计入份数；复活 / 换身份 / 新局清理，换座对调。

行为用例直接执行 `scripts/BOTC.galaxy` 的真实函数体（galaxy_lite），
死亡清理的接线顺序用结构断言锁定。
"""

import re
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

HERETIC = 101
PHILO_GRANT = 102          # g_philoRoleBy 存的是「角色 + 1」
TOKEN_70 = 70

_CLEAN = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(
            SCRIPT.read_bytes().decode("utf-8-sig")
        )
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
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


def token_scope(teller: int = 1, seats: int = 14) -> dict:
    """token 数组按 (说书人 × 14 + 格) × 256 + token 编号 索引。"""
    return {"g_teller": teller, "g_tokOn": Array(64 * 256)}


def set_token(scope: dict, seat: int, token: int, value: bool = True) -> None:
    scope["g_tokOn"].set(((scope["g_teller"] * 14) + seat) * 256 + token, value)


def heretic_on(count: int) -> bool:
    """按真实函数体执行 BOTC_HereticOn（BOTC_HereticCount 用份数替代）。"""
    return run_function_body(
        function_body("BOTC_HereticOn"), {}, {"BOTC_HereticCount": lambda: count}
    )


class HereticCountTests(unittest.TestCase):
    """BOTC_HereticCount：生效份数 = 能力层 + 哲学家死亡快照。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HereticCount")

    def run_count(self, works=(), kept=(), off=()) -> int:
        scope = {
            "g_seatOn": Array(14),
            "g_hereticKeptFromBorrow": Array(14),
        }
        for seat in range(2, 14):
            scope["g_seatOn"].set(seat, seat not in off)
        for seat in kept:
            scope["g_hereticKeptFromBorrow"].set(seat, True)
        works_set = set(works)
        return run_function_body(
            self.body,
            scope,
            {"BOTC_AbilityWorks": lambda q, role: role == HERETIC and q in works_set},
        )

    def test_dead_philosopher_keeps_one_effective_heretic(self) -> None:
        # 借用记录已被死亡清理收走，只剩快照 → 仍算一份生效的异端分子。
        self.assertEqual(self.run_count(kept=(4,)), 1)

    def test_alive_philosopher_still_counts_by_ability_layer(self) -> None:
        # 未死亡：BOTC_AbilityWorks 为真，走原路径，行为不变。
        self.assertEqual(self.run_count(works=(4,)), 1)

    def test_true_heretic_dead_is_unchanged(self) -> None:
        # 真身异端分子死亡后能力仍生效（BOTC_AbilityWorks 不看死亡），份数照旧。
        self.assertEqual(self.run_count(works=(5,)), 1)

    def test_philosopher_and_original_heretic_cancel(self) -> None:
        # 哲学家死亡后保留 + 原始异端分子恢复清醒 → 两份，对调两次抵消。
        self.assertEqual(self.run_count(works=(5,), kept=(4,)), 2)
        self.assertFalse(heretic_on(2))

    def test_retained_snapshot_on_seat_off_not_counted(self) -> None:
        self.assertEqual(self.run_count(kept=(4,), off=(4,)), 0)

    def test_count_never_reads_death_state(self) -> None:
        # 「死亡仍然生效」的口径：份数只看能力层 / 快照，不得再按死亡过滤。
        self.assertNotIn("BOTC_SeatDead", self.body)
        self.assertNotIn("BOTC_SettledDead", self.body)

    def test_snapshot_and_ability_are_not_double_counted(self) -> None:
        # 同一格同时命中能力层与快照时只能记一份。
        self.assertEqual(self.run_count(works=(4,), kept=(4,)), 1)


class HereticOnTests(unittest.TestCase):
    """BOTC_HereticOn：奇数份对调、偶数份抵消。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HereticOn")

    @staticmethod
    def run_on(count: int) -> bool:
        return run_function_body(
            HereticOnTests.body, {}, {"BOTC_HereticCount": lambda: count}
        )

    def test_odd_counts_swap_result(self) -> None:
        for count in (1, 3, 5):
            self.assertTrue(self.run_on(count), count)

    def test_even_counts_cancel(self) -> None:
        for count in (0, 2, 4):
            self.assertFalse(self.run_on(count), count)


class PhiloKeepsHereticOnDeathTests(unittest.TestCase):
    """BOTC_PhiloKeepsHereticOnDeath：死亡瞬间要不要保留借来的 101。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_PhiloKeepsHereticOnDeath")

    def run_keep(self, seat: int, token70: bool, borrow: int, works: bool) -> bool:
        scope = token_scope()
        scope["g_philoRoleBy"] = Array(14)
        if token70:
            set_token(scope, seat, TOKEN_70, True)
        if 0 <= seat < 14:
            scope["g_philoRoleBy"].set(seat, borrow)
        return run_function_body(
            self.body,
            scope,
            {"BOTC_AbilityWorks": lambda q, role: works and role == HERETIC and q == seat},
            params=["q"],
            args=[seat],
        )

    def test_effective_borrowed_heretic_is_kept(self) -> None:
        self.assertTrue(self.run_keep(4, True, PHILO_GRANT, True))

    def test_poisoned_or_drunk_at_death_is_not_kept(self) -> None:
        self.assertFalse(self.run_keep(4, True, PHILO_GRANT, False))

    def test_other_borrowed_abilities_are_not_kept(self) -> None:
        # 哲学家复制其它能力：死亡清理语义保持原样，不进入这份快照。
        for role in (0, 6, 15, 18, 56, 69, 83, 97, 109, 115, 132, 152, 157, 160, 174, 181):
            self.assertFalse(self.run_keep(4, True, role + 1, True), role)

    def test_only_heretic_borrow_is_kept_in_full_sweep(self) -> None:
        kept = [
            role for role in range(0, 182)
            if self.run_keep(4, True, role + 1, True)
        ]
        self.assertEqual(kept, [HERETIC])

    def test_native_heretic_does_not_use_snapshot(self) -> None:
        # 真身异端分子没有 token 70，靠 BOTC_AbilityWorks 原生路径继续生效。
        self.assertFalse(self.run_keep(4, False, PHILO_GRANT, True))

    def test_seat_bounds(self) -> None:
        for seat in (0, 1, 14):
            self.assertFalse(self.run_keep(seat, True, PHILO_GRANT, True), seat)


class DeathCleanupWiringTests(unittest.TestCase):
    """死亡清理 / 复活 / 换身份 / 新局 / 换座的接线。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cleanup = function_body("BOTC_SourceGoneCleanup")

    def test_cleanup_snapshots_before_clearing_borrow(self) -> None:
        snapshot = self.cleanup.find("if (dying && BOTC_PhiloKeepsHereticOnDeath(q))")
        set_true = self.cleanup.find("g_hereticKeptFromBorrow[q] = true;")
        clear_borrow = self.cleanup.find("g_philoRoleBy[q] = 0;")
        self.assertGreaterEqual(snapshot, 0)
        self.assertGreaterEqual(set_true, 0)
        self.assertGreaterEqual(clear_borrow, 0)
        self.assertLess(snapshot, set_true)
        self.assertLess(set_true, clear_borrow)

    def test_leaving_without_death_clears_snapshot(self) -> None:
        self.assertRegex(
            self.cleanup,
            r"if \(!dying\) \{\s*g_hereticKeptFromBorrow\[q\] = false;",
        )

    def test_revival_clears_snapshot(self) -> None:
        self.assertIn(
            "g_hereticKeptFromBorrow[q] = false;",
            function_body("BOTC_ClearDeath"),
        )

    def test_new_game_clears_snapshot(self) -> None:
        self.assertIn(
            "g_hereticKeptFromBorrow[i] = false;",
            function_body("BOTC_ResetGameVars"),
        )

    def test_seat_swap_moves_snapshot(self) -> None:
        self.assertRegex(
            function_body("BOTC_SeatSwap"),
            r"g_hereticKeptFromBorrow\[x\][^;]*g_hereticKeptFromBorrow\[y\]",
        )

    def test_teller_handover_moves_snapshot(self) -> None:
        body = function_body("BOTC_TellerHandover")
        self.assertIn("g_hereticKeptFromBorrow[posOld]", body)
        self.assertIn("g_hereticKeptFromBorrow[seat]", body)


class SourceGoneCleanupOrderTests(unittest.TestCase):
    """哲学家死亡清理的既有语义没有被顺带改写。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cleanup = function_body("BOTC_SourceGoneCleanup")

    def test_philosopher_mark_still_restored_to_56(self) -> None:
        self.assertRegex(self.cleanup, r"if \(dying\) \{\s*g_mark\[\(g_teller \* 14\) \+ q\] = 57;")

    def test_drunk_target_still_sobered(self) -> None:
        # 哲学家死亡 / 离场仍然收掉全场「醉酒（哲学家）」90。
        self.assertRegex(
            self.cleanup,
            re.escape("g_tokOn[(((g_teller * 14) + i) * 256) + 90] = false;"),
        )


if __name__ == "__main__":
    unittest.main()
