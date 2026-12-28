"""圣洁之魂（89）初始邪恶基线 / 配板检测 ⑯ 单测。

2026-12-17 用户口径；2026-12-24 修正人数口径：
    · 初始邪恶数量基线 = 本局标准初始邪恶数（g_mcTab[人数] + 1，即标准爪牙数 + 1 名恶魔），
      不再写死 3 ---- 角色页【角色简介】写明「标准的邪恶玩家数量印在了旅行者列表和初始设置表上」，
      7～9 人局标准只有 1 名爪牙 + 1 名恶魔 = 2 名邪恶，写死 3 会多放行一名转邪；
    · 场上存在真实身份为赏金猎人（90，含认知偏差还原后的真身）的座位 → +1；
    · 场上的恶魔真实身份为堤丰之首（111）→ +1；
    · BOTC_HolySoulBlocks() 上限仍是「初始数量 + 1」，已经是邪恶的人不占新增名额；
    · 配板检测 ⑯ 与基线完全统一：圣洁之魂在板时上限 = 基线 + 1、当前值按
      BOTC_SeatAlign() == 1 实时统计；不在板时保持旧表 g_mcTab[n] + 1 与 demonN + mn。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（BOTC_HolySoulBaseEvil /
BOTC_HolySoulBlocks / BOTC_CompEvilCap / BOTC_CompEvilNow），不另抄一份算法；
采样点与「不重算」用结构断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import (
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BOUNTY_HUNTER = 90
TYPHON = 111

# g_mcTab：标准爪牙数（2..12 人局），与 scripts/BOTC.galaxy 的初始化表一致。
MC_TAB = {2: 0, 3: 0, 4: 0, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 2, 11: 2, 12: 2}


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def function_body(source: str, name: str) -> str:
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class BaseEvilHarness:
    """给 BOTC_HolySoulBaseEvil 提供座位 / 真身 / 人数表。"""

    def __init__(self, roles: dict[int, int], off_roles: dict[int, int] | None = None,
                 players: int = 10) -> None:
        self.roles = dict(roles)
        self.off_roles = dict(off_roles or {})
        self.scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mcTab": Array(16, "g_mcTab"),
            "g_seatN": players,
        }
        for seat, count in MC_TAB.items():
            self.scope["g_mcTab"].set(seat, count)
        for seat in self.roles:
            self.scope["g_seatOn"].set(seat, True)
        self.funcs = {"BOTC_SeatRealRole": self.real_role}

    def real_role(self, q: int) -> int:
        if q in self.off_roles:
            return self.off_roles[q]
        return self.roles.get(q, -1)

    def run(self, body: str) -> int:
        return run_function_body(body, self.scope, self.funcs)


class HolySoulBaseEvilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.base_body = function_body(cls.text, "BOTC_HolySoulBaseEvil")
        cls.block_body = function_body(cls.text, "BOTC_HolySoulBlocks")

    def base(self, roles: dict[int, int], players: int = 10) -> int:
        return BaseEvilHarness(roles, players=players).run(self.base_body)

    # ── 基线公式 ──────────────────────────────────────────────
    def test_default_is_three_at_ten_players(self) -> None:
        self.assertEqual(self.base({2: 1, 3: 4, 4: 31, 5: 41}), 3)

    def test_seven_to_nine_players_base_two(self) -> None:
        # 7～9 人局：1 名爪牙 + 1 名恶魔 = 2 名邪恶（P0 原先把这里写死成 3）。
        for players in (7, 8, 9):
            self.assertEqual(self.base({2: 1, 3: 4, 4: 31, 5: 41}, players), 2, players)

    def test_five_to_six_players_base_two(self) -> None:
        for players in (5, 6):
            self.assertEqual(self.base({2: 1, 3: 4, 4: 31}, players), 2, players)

    def test_ten_to_twelve_players_base_three(self) -> None:
        for players in (10, 11, 12):
            self.assertEqual(self.base({2: 1, 3: 4, 4: 31, 5: 41}, players), 3, players)

    def test_bounty_hunter_adds_one(self) -> None:
        self.assertEqual(self.base({2: 1, 3: 4, 4: 31, 5: BOUNTY_HUNTER, 6: 41}), 4)

    def test_seven_player_bounty_hunter_base_three(self) -> None:
        self.assertEqual(self.base({2: 1, 3: 4, 4: 31, 5: BOUNTY_HUNTER}, 7), 3)

    def test_typhon_adds_one(self) -> None:
        self.assertEqual(self.base({2: 1, 3: 31, 4: TYPHON}), 4)

    def test_both_add_two(self) -> None:
        self.assertEqual(
            self.base({2: 1, 3: BOUNTY_HUNTER, 4: 31, 5: TYPHON, 6: 32}), 5
        )

    def test_multiple_bounty_hunters_still_add_once(self) -> None:
        self.assertEqual(
            self.base({2: BOUNTY_HUNTER, 3: BOUNTY_HUNTER, 4: TYPHON}), 5
        )

    def test_off_seat_snapshot_is_ignored(self) -> None:
        harness = BaseEvilHarness({2: 1, 3: 31}, off_roles={9: BOUNTY_HUNTER, 10: TYPHON})
        self.assertEqual(harness.run(self.base_body), 3)

    def test_baseline_never_reads_real_alignment(self) -> None:
        # 公式只认 90 / 111 两张真身，不数「真实阵营为邪恶」的人数：
        # 10 人局 3 名爪牙 + 1 名恶魔全在场时基线仍是 3。
        self.assertEqual(self.base({2: 31, 3: 32, 4: 33, 5: 41}), 3)

    # ── 上限 = 基线 + 1 ───────────────────────────────────────
    def block(self, base_n: int, evil_total: int, target_align: int = 0,
              holy_soul: bool = True, target_on: bool = True,
              started: bool = True) -> bool:
        scope = {
            "g_started": started,
            "g_startEvilN": base_n,
            "g_seatOn": Array(14, "g_seatOn"),
            "q": 5,
        }
        if target_on:
            scope["g_seatOn"].set(5, True)
            scope["g_seatOn"].set(6, True)
        funcs = {
            "BOTC_HolySoulOn": lambda: holy_soul,
            "BOTC_SeatAlign": lambda q: 1 if q == 6 else target_align,
            "BOTC_EvilTotalAll": lambda: evil_total,
        }
        return bool(run_function_body(self.block_body, scope, funcs))

    def test_cap_is_baseline_plus_one(self) -> None:
        for roles, base_n in (
            ({2: 1, 3: 4}, 3),
            ({2: 1, 3: BOUNTY_HUNTER}, 4),
            ({2: 31, 3: TYPHON}, 4),
            ({2: BOUNTY_HUNTER, 3: TYPHON}, 5),
        ):
            self.assertEqual(self.base(roles), base_n, roles)
            self.assertFalse(self.block(base_n, base_n), (base_n, "基线内应放行"))
            self.assertTrue(self.block(base_n, base_n + 1), (base_n, "基线 + 1 应拦截"))
            self.assertTrue(self.block(base_n, base_n + 2), (base_n, "超额应拦截"))

    def test_already_evil_seat_does_not_take_the_new_slot(self) -> None:
        # 已经邪恶的人本身不占新增名额：无论总数多少都不拦他。
        self.assertFalse(self.block(3, 99, target_align=1))

    def test_no_block_without_holy_soul(self) -> None:
        self.assertFalse(self.block(3, 99, holy_soul=False))

    def test_no_block_before_game_start(self) -> None:
        self.assertFalse(self.block(3, 99, started=False))

    def test_no_block_for_off_seat_target(self) -> None:
        self.assertFalse(self.block(3, 99, target_on=False))


class CompCheckEvilCapTests(unittest.TestCase):
    """配板检测 ⑯：上限与当前值的完全统一口径。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.base_body = function_body(cls.text, "BOTC_HolySoulBaseEvil")
        cls.cap_body = function_body(cls.text, "BOTC_CompEvilCap")
        cls.now_body = function_body(cls.text, "BOTC_CompEvilNow")

    def cap(self, n: int, roles: dict[int, int] | None = None, holy_soul: bool = True) -> int:
        scope = {
            "g_legacyOn": Array(1001, "g_legacyOn"),
            "g_mcTab": Array(16, "g_mcTab"),
            "n": n,
        }
        for key, value in MC_TAB.items():
            scope["g_mcTab"].set(key, value)
        scope["g_legacyOn"].set(89, holy_soul)
        base_body = self.base_body
        funcs = {
            "BOTC_HolySoulBaseEvil": lambda: BaseEvilHarness(
                roles or {2: 1, 3: 4}, players=n
            ).run(base_body),
        }
        return int(run_function_body(self.cap_body, scope, funcs))

    def now(self, evil_seats: tuple[int, ...], demon_minion_n: int,
            holy_soul: bool = True) -> int:
        seat_list = Array(12, "g_seatList")
        names = (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)
        for index, seat in enumerate(names):
            seat_list.set(index, seat)
        scope = {
            "g_legacyOn": Array(1001, "g_legacyOn"),
            "g_seatList": seat_list,
            "g_seatN": len(names),
            "demonMinionN": demon_minion_n,
        }
        scope["g_legacyOn"].set(89, holy_soul)
        funcs = {"BOTC_SeatAlign": lambda q: 1 if q in evil_seats else 0}
        return int(run_function_body(self.now_body, scope, funcs))

    # 上限：圣洁之魂在板 = 基线 + 1（基线按人数表，7 人局 = 2 + 1 = 3）
    def test_cap_default_three_at_seven_players(self) -> None:
        self.assertEqual(self.cap(7, {2: 1, 3: 4}), 3)

    def test_cap_bounty_hunter_four_at_seven_players(self) -> None:
        self.assertEqual(self.cap(7, {2: 1, 3: BOUNTY_HUNTER}), 4)

    def test_cap_typhon_four_at_seven_players(self) -> None:
        self.assertEqual(self.cap(7, {2: 31, 3: TYPHON}), 4)

    def test_cap_both_five_at_seven_players(self) -> None:
        self.assertEqual(self.cap(7, {2: BOUNTY_HUNTER, 3: TYPHON}), 5)

    def test_cap_default_four_at_ten_players(self) -> None:
        self.assertEqual(self.cap(10, {2: 1, 3: 4}), 4)

    # 上限：圣洁之魂不在板走旧表 g_mcTab[n] + 1
    def test_cap_without_holy_soul_uses_old_table(self) -> None:
        self.assertEqual(self.cap(5, {}, holy_soul=False), 2)
        self.assertEqual(self.cap(7, {}, holy_soul=False), 2)
        self.assertEqual(self.cap(10, {}, holy_soul=False), 3)
        self.assertEqual(self.cap(12, {}, holy_soul=False), 3)

    # 当前值：圣洁之魂在板按真实阵营实时统计
    def test_now_counts_real_alignment(self) -> None:
        self.assertEqual(self.now((2, 3, 4), 2), 3)

    def test_now_counts_converted_townsfolk(self) -> None:
        # 赏金猎人 token 15 转邪的镇民也计入当前值：demonN + mn 只有 2，实时阵营是 3。
        self.assertEqual(self.now((2, 3, 4), 2), 3)

    def test_now_ignores_demon_minion_count_with_holy_soul(self) -> None:
        self.assertEqual(self.now((2, 3), 2), 2)
        self.assertEqual(self.now((), 2), 0)

    def test_now_without_holy_soul_keeps_old_count(self) -> None:
        self.assertEqual(self.now((2, 3, 4), 2, holy_soul=False), 2)
        self.assertEqual(self.now((), 7, holy_soul=False), 7)

    # 组合：与 ⑯ 的 totalEvil > k 判定一致
    def test_board_check_accepts_baseline_then_blocks(self) -> None:
        # 赏金猎人局：基线 4 → 上限 5；3 名邪恶身份 + 1 名转邪镇民 = 4，可开局。
        cap = self.cap(10, {2: 1, 3: BOUNTY_HUNTER})
        self.assertEqual(cap, 5)
        self.assertEqual(self.now((2, 3, 4, 5), 3), 4)
        # 到 5 名顶到上限仍可开局；6 名才拦截。
        self.assertFalse(self.now((2, 3, 4, 5), 3) > cap)
        self.assertTrue(self.now((2, 3, 4, 5, 6, 7), 3) > cap)

    def test_board_check_without_holy_soul_unchanged(self) -> None:
        # 10 人局旧表：g_mcTab[10] + 1 = 3，demonN + mn = 3 照旧放行，4 名拦截。
        cap = self.cap(10, {}, holy_soul=False)
        self.assertEqual(cap, 3)
        self.assertEqual(self.now((2, 31, 32), 3, holy_soul=False), 3)
        self.assertTrue(self.now((2, 31, 32), 4, holy_soul=False) > cap)


class HolySoulBaseEvilStructureTests(unittest.TestCase):
    """采样点与「不重算」的接线守卫。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, name)

    def raw_body(self, name: str) -> str:
        """保留字符串 / 注释的原始函数体（掩码不改变长度，下标与 body() 一致）。"""
        clean = mask_galaxy_comments_and_strings(self.text)
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(clean, opening)
            if closing < 0:
                continue
            return self.text[opening + 1 : closing]
        raise AssertionError(f"脚本里找不到函数 {name}()")

    def test_prototype_exists(self) -> None:
        self.assertRegex(self.clean, r"int\s+BOTC_HolySoulBaseEvil\s*\(\);")
        self.assertRegex(self.clean, r"int\s+BOTC_CompEvilCap\s*\(int n\);")
        self.assertRegex(self.clean, r"int\s+BOTC_CompEvilNow\s*\(int demonMinionN\);")

    def test_game_start_samples_the_baseline(self) -> None:
        body = self.body("BOTC_GameStartGo")
        self.assertIn("g_startEvilN = BOTC_HolySoulBaseEvil();", body)
        # 不再按真实阵营累加计数，但名单快照本身保留。
        self.assertNotIn("g_startEvilN = g_startEvilN + 1", body)
        self.assertIn("g_startEvil[i] = g_seatOn[i] && BOTC_SeatAlign(i) == 1;", body)

    def test_baseline_is_sampled_exactly_once(self) -> None:
        # 复活 / 改身份 / 换座都不重算：全脚本只有首夜采样这一处调用。
        self.assertEqual(self.clean.count("BOTC_HolySoulBaseEvil()"), 2)  # 采样 + ⑯ 上限
        self.assertIn("g_startEvilN = BOTC_HolySoulBaseEvil();", self.clean)

    def test_baseline_reset_on_new_game(self) -> None:
        self.assertIn("g_startEvilN = 0;", self.clean)

    def test_block_reuses_baseline_plus_one(self) -> None:
        body = self.body("BOTC_HolySoulBlocks")
        self.assertIn("BOTC_EvilTotalAll() >= g_startEvilN + 1", body)
        self.assertIn("BOTC_SeatAlign(q) == 1", body)

    def test_board_check_uses_unified_helpers(self) -> None:
        body = self.body("BOTC_StartCompCheck")
        start = body.index("if (!skipEvil) {", body.index("BOTC_RoleInPlay(111)"))
        clause = body[start : start + 400]
        self.assertIn("k = BOTC_CompEvilCap(n);", clause)
        self.assertIn("totalEvil = BOTC_CompEvilNow(demonN + mn);", clause)
        # 旧表与 demonN + mn 不再直接出现在 ⑯ 里，只在两个 helper 内部。
        self.assertNotIn("g_mcTab[n] + 1", clause)
        # 报错文案保持原样。
        self.assertIn("邪恶角色人数超出配比（最多 ", self.raw_body("BOTC_StartCompCheck")[start : start + 400])

    def test_board_check_cap_keeps_old_table_without_holy_soul(self) -> None:
        body = self.body("BOTC_CompEvilCap")
        self.assertIn("if (g_legacyOn[89])", body)
        self.assertIn("BOTC_HolySoulBaseEvil() + 1", body)
        self.assertIn("g_mcTab[n] + 1", body)

    def test_board_check_now_uses_alignment(self) -> None:
        body = self.body("BOTC_CompEvilNow")
        self.assertIn("if (!g_legacyOn[89])", body)
        self.assertIn("return demonMinionN;", body)
        self.assertIn("BOTC_SeatAlign(q) == 1", body)
        self.assertIn("g_seatList[i]", body)


class ManualStorytellerEditTests(unittest.TestCase):
    """说书人手动改阵营不再受名额限制（用户 2026-12-28）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def body(self, name: str) -> str:
        return function_body(self.text, name)

    def test_identity_panel_toggle_has_no_guard(self) -> None:
        body = self.body("BOTC_PickAlignToggle")
        self.assertNotIn("BOTC_HolySoulBlocks", body)
        self.assertIn("g_pickForceAlign = 1;", body)

    def test_identity_panel_apply_has_no_guard(self) -> None:
        body = self.body("BOTC_PickApplyAlign")
        self.assertNotIn("BOTC_HolySoulBlocks", body)
        self.assertIn("g_tokOn[base + 15] = true;", body)

    def test_manual_evil_token_has_no_guard(self) -> None:
        # 手动打「邪恶(15)」不再判定名额，认知偏差 / 无神论者等其它校验仍在。
        body = self.body("BOTC_TokToggleAt")
        self.assertNotIn("BOTC_HolySoulBlocks", body)
        self.assertIn("BOTC_PickCogKindOfTok(t)", body)

    def test_ability_paths_keep_the_guard(self) -> None:
        # 圣洁之魂的「阻止邪恶」只保留在角色能力的自动转邪上。
        for name in (
            "BOTC_MezeResolve",
            "BOTC_VixenNightStep",
            "BOTC_GoonTouch",
            "BOTC_SummonerSummon",
            "BOTC_OgreResolve",
            "BOTC_OgreFriendSync",
            "BOTC_MdAskConfirm",
            "BOTC_ManualDeathConfirm",
            "BOTC_CultChoiceAnswer",
            "BOTC_TurncoatApply",
            "BOTC_FangGuResolve",
        ):
            self.assertIn("BOTC_HolySoulBlocks", self.body(name), name)


if __name__ == "__main__":
    unittest.main()
