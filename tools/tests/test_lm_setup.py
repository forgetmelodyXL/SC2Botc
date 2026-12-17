"""小怪宝局判定（BOTC_LmSetupOk / BOTC_LmMinionSlots）单测。

用户口径（2026-12-17）：
    只有「剧本里存在小怪宝（112）」并且「爪牙角色数量为 3」时才判定为小怪宝局并允许开始；
    否则不按小怪宝局处理，由配板检测 / 开局校验给出说书人可读的提示。

行为用例直接在 galaxy_lite 里执行 scripts/BOTC.galaxy 的真实函数体，
不放行条件（随机配板 / 自定义剧本 / 开局校验接线）用结构断言锁定。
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
    """给 BOTC_LmMinionSlots / BOTC_LmSetupOk 提供全局状态和依赖函数。"""

    def __init__(self, board_roles, roles) -> None:
        self.board = set(board_roles)
        self.roles = dict(roles)
        self.scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "c_lmMinionN": 3,
        }
        for q in range(2, 14):
            self.scope["g_seatOn"].set(q, True)
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM.get(r, -1),
            "BOTC_SeatRealRole": lambda q: self.roles.get(q, -1),
            "BOTC_BoardHasRole": lambda r: r in self.board,
        }

    def slots(self) -> int:
        return run_function_body(SLOTS_BODY, self.scope, self.funcs)

    def setup_ok(self) -> bool:
        count = self.slots()
        funcs = dict(self.funcs)
        funcs["BOTC_LmMinionSlots"] = lambda: count
        return run_function_body(SETUP_BODY, self.scope, funcs)


SLOTS_BODY = ""
SETUP_BODY = ""


def setUpModule() -> None:
    global SLOTS_BODY, SETUP_BODY
    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)
    SLOTS_BODY = function_body(clean, clean, "BOTC_LmMinionSlots")
    SETUP_BODY = function_body(clean, clean, "BOTC_LmSetupOk")


class LmSetupBehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def test_script_with_lil_monsta_and_three_minions(self) -> None:
        harness = LmHarness([9, 1, 15, 17, 65, 66, 112], {2: 1, 3: 15, 4: 17, 5: 65, 6: 66})
        self.assertEqual(harness.slots(), 3)
        self.assertTrue(harness.setup_ok())

    def test_script_with_lil_monsta_and_two_minions(self) -> None:
        harness = LmHarness([9, 1, 15, 17, 65, 112], {2: 1, 3: 15, 4: 17, 5: 65})
        self.assertEqual(harness.slots(), 2)
        self.assertFalse(harness.setup_ok())

    def test_script_with_lil_monsta_and_four_minions(self) -> None:
        harness = LmHarness(
            [9, 1, 15, 17, 65, 66, 112],
            {2: 1, 3: 15, 4: 17, 5: 65, 6: 66, 7: 17},
        )
        self.assertEqual(harness.slots(), 4)
        self.assertFalse(harness.setup_ok())

    def test_script_without_lil_monsta_is_never_a_lil_monsta_game(self) -> None:
        harness = LmHarness([1, 15, 17, 65, 66], {2: 1, 3: 15, 4: 17, 5: 65, 6: 66})
        self.assertEqual(harness.slots(), 3)
        self.assertFalse(harness.setup_ok())

    def test_lil_monsta_placeholder_seat_counts_as_a_minion_slot(self) -> None:
        # 手动把 112 摆到座位上（小怪宝本人不发给玩家）时，它占一个爪牙位：112 + 2 名爪牙 = 3。
        harness = LmHarness([9, 1, 17, 65, 112], {2: 1, 3: 17, 4: 65, 5: 112})
        self.assertEqual(harness.slots(), 3)
        self.assertTrue(harness.setup_ok())

    def test_empty_seats_are_not_counted(self) -> None:
        harness = LmHarness([9, 1, 17, 65, 66, 112], {2: 1, 3: 17, 4: 65, 5: 66, 6: 17})
        harness.scope["g_seatOn"].set(6, False)
        self.assertEqual(harness.slots(), 3)
        self.assertTrue(harness.setup_ok())

    # ── 接线与提示（结构断言） ──────────────────────────────────
    def test_start_check_uses_setup_rule(self) -> None:
        body = function_body(self.clean, self.clean, "BOTC_StartCompCheck")
        self.assertIn("lmOn = BOTC_LmSetupOk();", body)
        # 自定义剧本（板 7）与普通配板两条路径都走同一套判定 / 提示。
        self.assertEqual(body.count("s = BOTC_LmStartErr();"), 2)

    def test_start_error_messages_are_readable(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_LmStartErr")
        self.assertIn("场上没有恶魔，且当前剧本里没有小怪宝", body)
        self.assertIn("剧本里的小怪宝局要求爪牙角色正好", body)
        self.assertIn("BOTC_LmSetupOk()", body)
        self.assertIn("BOTC_RoleInPlay(83)", body)   # 无神论局
        self.assertIn("BOTC_RoleInPlay(150)", body)  # 召唤师局

    def test_detection_no_longer_defaults_to_lil_monsta(self) -> None:
        body = function_body(self.clean, self.clean, "BOTC_LmDetectNoDemon")
        self.assertNotIn("minionN > 0", body)
        self.assertIn("if (BOTC_LmSetupOk()) {", body)
        self.assertIn("g_lmOn = true;", body)

    def test_random_deal_gates_lm_state_by_minion_count(self) -> None:
        self.assertIn("g_lmOn = (mc + 1 == c_lmMinionN);", self.text)
        self.assertIn("const int   c_lmMinionN = 3;", self.text)


if __name__ == "__main__":
    unittest.main()
