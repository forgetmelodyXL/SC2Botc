"""小怪宝局判定（BOTC_LmMinionNeed / BOTC_LmSetupOk / BOTC_LmMinionSlots）单测。

用户口径（2026-12-17 定稿）：
    只有「剧本里存在小怪宝（112）」并且「爪牙角色数量 = 当前人数表基础爪牙 +1」时才判定为
    小怪宝局并允许开始（5–9 人 2 名、10–12 人 3 名）；否则不按小怪宝局处理，
    由配板检测 / 开局校验给出说书人可读的提示。

行为用例直接在 galaxy_lite 里执行 scripts/BOTC.galaxy 的真实函数体，
放行条件（随机配板 / 自定义剧本 / 开局校验接线）用结构断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# 人数配比表 g_mcTab 的基础爪牙数（同步 scripts/BOTC.galaxy 的 g_mcTab[5..12]）。
BASE_MINIONS = {5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 2, 11: 2, 12: 2}

# 测试用真实角色 ID：1 洗衣妇（镇民）/ 15 陌客（外来者）/ 17 投毒者、65 女巫、66 洗脑师（爪牙）/ 112 小怪宝（恶魔）
TEAM = {1: 0, 15: 1, 17: 2, 65: 2, 66: 2, 112: 3}


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


class LmHarness:
    """给三个小怪宝局判定函数提供全局状态和依赖函数。"""

    def __init__(self, board_roles, roles, seat_n: int = 12) -> None:
        self.board = set(board_roles)
        self.roles = dict(roles)
        self.scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_seatN": seat_n,
            "g_mcTab": Array(16, "g_mcTab"),
        }
        for seats, value in BASE_MINIONS.items():
            self.scope["g_mcTab"].set(seats, value)
        for q in range(2, 14):
            self.scope["g_seatOn"].set(q, True)
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM.get(r, -1),
            "BOTC_SeatRealRole": lambda q: self.roles.get(q, -1),
            "BOTC_BoardHasRole": lambda r: r in self.board,
            "BOTC_RoleInPlay": lambda r: r in self.roles.values(),
        }

    def need(self) -> int:
        return run_function_body(NEED_BODY, self.scope, self.funcs)

    def slots(self) -> int:
        return run_function_body(SLOTS_BODY, self.scope, self.funcs)

    def setup_ok(self) -> bool:
        funcs = dict(self.funcs)
        funcs["BOTC_LmMinionNeed"] = self.need
        funcs["BOTC_LmMinionSlots"] = self.slots
        return run_function_body(SETUP_BODY, self.scope, funcs)


NEED_BODY = ""
SLOTS_BODY = ""
SETUP_BODY = ""


def setUpModule() -> None:
    global NEED_BODY, SLOTS_BODY, SETUP_BODY
    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)
    NEED_BODY = function_body(clean, clean, "BOTC_LmMinionNeed")
    SLOTS_BODY = function_body(clean, clean, "BOTC_LmMinionSlots")
    SETUP_BODY = function_body(clean, clean, "BOTC_LmSetupOk")


class LmSetupBehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def test_minion_need_follows_player_count_table(self) -> None:
        for seats, base in BASE_MINIONS.items():
            with self.subTest(seat_n=seats):
                harness = LmHarness([9, 112], {}, seat_n=seats)
                self.assertEqual(harness.need(), base + 1)

    def test_small_game_with_two_minions_is_allowed(self) -> None:
        # 5–9 人：基础爪牙 1 名 +1 = 2 名。
        for seats in (5, 7, 9):
            with self.subTest(seat_n=seats):
                harness = LmHarness(
                    [9, 1, 15, 17, 65, 112],
                    {2: 1, 3: 15, 4: 17, 5: 65},
                    seat_n=seats,
                )
                self.assertEqual(harness.need(), 2)
                self.assertEqual(harness.slots(), 2)
                self.assertTrue(harness.setup_ok())

    def test_small_game_with_three_minions_is_blocked(self) -> None:
        harness = LmHarness(
            [9, 1, 15, 17, 65, 66, 112],
            {2: 1, 3: 15, 4: 17, 5: 65, 6: 66},
            seat_n=7,
        )
        self.assertEqual(harness.need(), 2)
        self.assertEqual(harness.slots(), 3)
        self.assertFalse(harness.setup_ok())

    def test_big_game_with_three_minions_is_allowed(self) -> None:
        # 10–12 人：基础爪牙 2 名 +1 = 3 名。
        for seats in (10, 11, 12):
            with self.subTest(seat_n=seats):
                harness = LmHarness(
                    [9, 1, 15, 17, 65, 66, 112],
                    {2: 1, 3: 15, 4: 17, 5: 65, 6: 66},
                    seat_n=seats,
                )
                self.assertEqual(harness.need(), 3)
                self.assertEqual(harness.slots(), 3)
                self.assertTrue(harness.setup_ok())

    def test_big_game_with_two_minions_is_blocked(self) -> None:
        harness = LmHarness(
            [9, 1, 15, 17, 65, 112],
            {2: 1, 3: 15, 4: 17, 5: 65},
            seat_n=12,
        )
        self.assertEqual(harness.need(), 3)
        self.assertEqual(harness.slots(), 2)
        self.assertFalse(harness.setup_ok())

    def test_script_without_lil_monsta_is_never_a_lil_monsta_game(self) -> None:
        harness = LmHarness([1, 15, 17, 65, 66], {2: 1, 3: 15, 4: 17, 5: 65, 6: 66}, seat_n=12)
        self.assertEqual(harness.slots(), 3)
        self.assertFalse(harness.setup_ok())

    def test_lil_monsta_placeholder_seat_counts_as_a_minion_slot(self) -> None:
        # 手动把 112 摆到座位上（小怪宝本人不发给玩家）时，它占一个爪牙位：112 + 1 名爪牙 = 2。
        harness = LmHarness([9, 1, 15, 17, 112], {2: 1, 3: 15, 4: 17, 5: 112}, seat_n=9)
        self.assertEqual(harness.need(), 2)
        self.assertEqual(harness.slots(), 2)
        self.assertTrue(harness.setup_ok())

    def test_empty_seats_are_not_counted(self) -> None:
        harness = LmHarness(
            [9, 1, 15, 17, 65, 66, 112],
            {2: 1, 3: 15, 4: 17, 5: 65, 6: 66},
            seat_n=7,
        )
        self.assertEqual(harness.slots(), 3)
        self.assertFalse(harness.setup_ok())
        harness.scope["g_seatOn"].set(5, False)
        self.assertEqual(harness.slots(), 2)
        self.assertTrue(harness.setup_ok())

    # ── 接线与提示（结构断言） ──────────────────────────────────
    def test_start_check_uses_setup_rule(self) -> None:
        body = function_body(self.clean, self.clean, "BOTC_StartCompCheck")
        self.assertIn("lmOn = BOTC_LmSetupOk();", body)
        # 自定义剧本（板 7）与普通配板两条路径都走同一套判定 / 提示：
        #   板 7 直接返回 BOTC_LmStartErr()，普通配板并入 err。
        self.assertEqual(body.count("s = BOTC_LmStartErr();"), 1)
        self.assertIn("return BOTC_LmStartErr();", body)

    def test_start_error_messages_are_readable(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_LmStartErr")
        self.assertIn("场上没有恶魔，且当前剧本里没有小怪宝", body)
        self.assertIn("剧本里的小怪宝局要求爪牙角色为 基础爪牙 +1 = ", body)
        self.assertIn("BOTC_LmMinionNeed()", body)
        self.assertIn("BOTC_LmSetupOk()", body)
        self.assertIn("BOTC_RoleInPlay(83)", body)   # 无神论局
        self.assertIn("BOTC_RoleInPlay(150)", body)  # 召唤师局

    def test_detection_no_longer_defaults_to_lil_monsta(self) -> None:
        body = function_body(self.clean, self.clean, "BOTC_LmDetectNoDemon")
        self.assertNotIn("minionN > 0", body)
        self.assertIn("if (BOTC_LmSetupOk()) {", body)
        self.assertIn("g_lmOn = true;", body)

    def test_random_deal_gates_lm_state_by_minion_need(self) -> None:
        self.assertIn("g_lmOn = (mc + 1 == BOTC_LmMinionNeed());", self.text)
        # 固定 3 名的旧常量必须已经删掉，口径统一走人数表。
        self.assertNotIn("c_lmMinionN", self.text)


if __name__ == "__main__":
    unittest.main()
