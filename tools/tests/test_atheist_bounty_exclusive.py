"""无神论者（83）× 赏金猎人（90）· 随机配板互斥（2026-12-23）。

用户口径：
  · 只在随机配板（BOTC_Deal → BOTC_PickBoardRoleKind / BOTC_PickBoardLastResort）路径
    保证两名角色不会同时出现：本局掷到无神论者（83）时不再发放赏金猎人（90）。
  · 不在任何剧本上加「同时包含两者就拦截」的硬限制；说书人手动配板 / 改身份 /
    挂邪恶 token 后开始游戏照旧允许，BOTC_StartCompCheck 与 Rs 配板都不新增拦截。
  · 说书人私聊提示要说清冲突的是哪两个角色。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
调用点与「没有硬拦截」用原文断言锁定，避免另抄一份算法。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ATHEIST = 83
BOUNTY = 90

# 用例里用到的角色索引 → 阵营（与脚本 g_roleTeam 一致）
TEAM_OF = {
    0: 0,      # 洗衣妇（镇民）
    3: 0,      # 厨师（镇民）
    8: 1,      # 管家（外来者）
    83: 0,     # 无神论者（镇民）
    90: 0,     # 赏金猎人（镇民）
    93: 2,     # 提线木偶（爪牙）
    101: 1,    # 异端分子（外来者）
    100: 2,    # 痢蛭（爪牙）
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。"""
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return (masked if clean else source)[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class _Board:
    """当前剧本（g_boardRole / g_boardRoleN）与剧本查询的测试替身。"""

    def __init__(self, board: int, roles: list[int]) -> None:
        self.board = board
        self.roles = list(roles)

    def has_role(self, r: int) -> bool:
        return r in self.roles


class _PickEnv:
    """执行 BOTC_PickBoardRoleKind / BOTC_PickBoardLastResort 的最小环境。"""

    def __init__(self, roles: list[int], ath_deal: bool) -> None:
        self.board = _Board(7, roles)
        self.board_role = Array(151 * 256, "g_boardRole")
        self.board_role_n = Array(151, "g_boardRoleN")
        for i, r in enumerate(self.board.roles):
            self.board_role.set((self.board.board * 256) + i, r)
        self.board_role_n.set(self.board.board, len(self.board.roles))
        self.used = Array(1001, "g_scrUsed")
        self.scope = {
            "g_board": self.board.board,
            "g_boardRole": self.board_role,
            "g_boardRoleN": self.board_role_n,
            "g_scrUsed": self.used,
            "g_athDeal": ath_deal,
            "g_lgDealGood": False,
            "g_lgNoBounty": False,
            "g_dealNoHag": False,
            "g_hermitMinus": False,
        }
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleDealKind": lambda r, kind: True,
            "BOTC_DealRoleSingleton": lambda r: False,
            "BOTC_ActorJinxUsedConflict": lambda r: False,
            "BOTC_BoardHasRole": lambda r: self.board.has_role(r),
            # 蓄水池抽样 RandomInt(1, n) 恒返回 1 = 每个候选都覆盖 → 最后一个候选胜出；
            # 因此把期望抽到的角色放在剧本清单末尾。
            "RandomInt": lambda lo, hi: lo,
        }

    def reset(self) -> None:
        for i in range(1001):
            self.used.set(i, False)


class PickBoardRoleKindTests(unittest.TestCase):
    """随机配板主抽取：掷到无神论者后不再抽赏金猎人。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_PickBoardRoleKind")

    def run_pick(self, roles: list[int], ath_deal: bool):
        env = _PickEnv(roles, ath_deal)
        pick = run_function_body(self.body, env.scope, env.funcs, params=["t", "kind"], args=[0, -1])
        return pick, env

    def test_bounty_is_never_picked_when_atheist_dealt(self) -> None:
        # 赏金猎人排在候选末尾：不做互斥时最后一个候选必然被抽中
        pick, env = self.run_pick([0, 3, ATHEIST, BOUNTY], True)
        self.assertNotEqual(pick, BOUNTY)
        self.assertFalse(env.scope["g_scrUsed"].get(BOUNTY))

    def test_bounty_still_picked_when_no_atheist(self) -> None:
        # 没掷到无神论者：原有行为不变，赏金猎人照常可以抽出
        pick, _ = self.run_pick([0, 3, ATHEIST, BOUNTY], False)
        self.assertEqual(pick, BOUNTY)

    def test_repeated_deals_never_return_bounty_with_atheist(self) -> None:
        # 不同候选顺序都不能把 90 发出来（含只剩 83 / 90 的极端剧本）
        for roles in (
            [0, BOUNTY, ATHEIST],
            [ATHEIST, BOUNTY, 3],
            [3, BOUNTY, ATHEIST],
            [BOUNTY, ATHEIST],
        ):
            with self.subTest(roles=roles):
                pick, _ = self.run_pick(roles, True)
                self.assertNotEqual(pick, BOUNTY)

    def test_other_alignment_changers_keep_five_percent_path(self) -> None:
        # 只把赏金猎人从「5% 概率」改成硬跳过，其余会改变阵营的角色保持原样
        body = self.body
        self.assertIn("if (g_athDeal && (r == 37 || r == 97 || r == 106 || r == 148))", body)
        self.assertNotIn("r == 90 || r == 97", body)

    def test_atheist_fallback_also_skips_bounty(self) -> None:
        # 剧本只剩无神论者 + 赏金猎人：退还抽法也不能退回赏金猎人
        env = _PickEnv([ATHEIST, BOUNTY], True)
        pick = run_function_body(self.body, env.scope, env.funcs, params=["t", "kind"], args=[0, -1])
        self.assertEqual(pick, ATHEIST)
        self.assertFalse(env.scope["g_scrUsed"].get(BOUNTY))

    def test_atheist_still_pinned_by_deal_after_skip(self) -> None:
        # 跳过 90 不影响无神论者本人在后续专属流程里钉入镇民位
        body = function_body(self.text, "BOTC_Deal")
        self.assertIn("if (g_athDeal && tc > 0 && !g_scrUsed[83]) {", body)


class PickBoardLastResortTests(unittest.TestCase):
    """兜底补位同样不抽赏金猎人。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_PickBoardLastResort")

    def run_last(self, roles: list[int], ath_deal: bool):
        env = _PickEnv(roles, ath_deal)
        return run_function_body(self.body, env.scope, env.funcs, params=["t", "exclude"], args=[0, -1])

    def test_last_resort_skips_bounty_with_atheist(self) -> None:
        self.assertEqual(self.run_last([0, 3, ATHEIST, BOUNTY], True), 3)

    def test_last_resort_keeps_bounty_without_atheist(self) -> None:
        self.assertEqual(self.run_last([0, 3, ATHEIST, BOUNTY], False), BOUNTY)


class WiringAndNoHardBlockTests(unittest.TestCase):
    """调用点、提示文案与「不新增硬拦截」的边界。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_guard_is_shared_by_all_random_pick_paths(self) -> None:
        kind = function_body(self.text, "BOTC_PickBoardRoleKind")
        last = function_body(self.text, "BOTC_PickBoardLastResort")
        self.assertEqual(kind.count("if (g_athDeal && r == 90) {"), 3)      # 主抽取 + 两个兜底
        self.assertEqual(last.count("if (g_athDeal && t == 0 && r == 90) {"), 1)

    def test_notice_names_both_roles_and_runs_after_deal_clear(self) -> None:
        body = function_body(self.text, "BOTC_Deal", clean=False)
        notice = 'BOTC_PmStore(g_teller, "【配板】本局掷到无神论者（83），随机配板不再发放赏金猎人（90）'
        self.assertEqual(body.count(notice), 1)
        # 必须排在 BOTC_PmDealClear 之后，否则提示会被本次发牌的开头清掉
        self.assertLess(body.find("BOTC_PmDealClear(g_teller);"), body.find(notice))
        self.assertLess(body.find(notice), body.find("BOTC_BountySetupEvil();"))

    def test_notice_is_gated_by_atheist_and_board_role(self) -> None:
        body = function_body(self.text, "BOTC_Deal")
        self.assertIn("if (g_athDeal && BOTC_BoardHasRole(90)) {", body)

    def test_start_check_has_no_new_mutual_exclusion(self) -> None:
        # 开局配板检测不因「无神论者 + 赏金猎人」新增拦截（手动配置照旧走原有规则）
        body = function_body(self.text, "BOTC_StartCompCheck")
        self.assertNotIn("g_athDeal", body)
        self.assertNotIn("赏金猎人", body)
        self.assertNotIn("ath && BOTC_RoleInPlay(90)", body)

    def test_manual_rs_paths_are_untouched(self) -> None:
        # 手动配板（RsApply）与 Rs 随机面板都不受这条随机发牌互斥影响
        for name in ("BOTC_RsApply", "BOTC_RsRandom"):
            with self.subTest(func=name):
                self.assertNotIn("g_athDeal && r == 90", function_body(self.text, name))
                self.assertNotIn("赏金猎人（90）", function_body(self.text, name, clean=False))

    def test_single_definition_of_guard_points(self) -> None:
        self.assertEqual(self.text.count("int BOTC_PickBoardRoleKind (int t, int kind) {"), 1)
        self.assertEqual(self.text.count("int BOTC_PickBoardLastResort (int t, int exclude) {"), 1)


if __name__ == "__main__":
    unittest.main()
