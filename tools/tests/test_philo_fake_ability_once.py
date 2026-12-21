"""中毒 / 醉酒哲学家「首夜一次类」假能力只执行一次的回归检查（2026-12-22）。

缺陷：哲学家在中毒 / 醉酒时选到小精灵（91）这类 `g_roleAct == 5`「只有首个夜晚一次」的
信息角色，假能力会在选择当夜之后的每一夜都返回信息位锚点 94，于是每夜被唤醒一次、
每夜弹【小精灵】面板并重复发「你得知一个在场的镇民角色」。正确行为是：假能力也只在
选择当夜（这份假能力的首个夜晚）执行一次，之后不再唤醒、不再发信息。

本测试用 galaxy_lite 直接跑脚本里的 `BOTC_NightOrderOf()` / `BOTC_RestoredOrderOf()` /
`BOTC_NightOrder()` 真实函数体，只把叶子查询（座位生死 / 中毒醉酒 / 夜序表）换成替身：

  1. 首夜一次类假能力：选择当夜按锚点 94（爪牙主动类 30）唤醒一次，次夜与第三夜返回 0；
  2. 首夜（第 1 夜）选中的假能力行为不变：仍按首夜表唤醒一次，次夜起为 0；
  3. 每夜行动类（共情者 4 等 act == 1）行为不变：状态异常期间仍按自己的其他夜位次唤醒；
  4. 真复活（`g_seatFirstNight > 1`）与真正的游戏首夜行为不变；
  5. 跨夜状态：同一份假能力在第 3 夜、第 9 夜都不再唤醒。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
ROLE_ID_MAX = 1000
SEAT = 5                     # 假能力哲学家所在逻辑格
PHILO = 56                   # 哲学家
SPRITE = 91                  # 小精灵（首夜一次类信息位）
EMPATH = 4                   # 共情者（每夜行动类）
WIDOW = 75                   # 寡妇（首夜信息 + 爪牙主动锚点）
MARIONETTE = 93              # 提线木偶（首夜信息 + 爪牙主动锚点）
WASHERWOMAN = 0              # 洗衣妇（真复活回归用）

INFO_ANCHOR = 94             # g_infoPhaseAnchorOther
MINION_ANCHOR = 30           # g_minionActAnchorOther

# 角色 -> 夜序位次（只取测试用到的角色；其余为 0）
FIRST_ORDER = {
    0: 53, 4: 57, 22: 61, 47: 62, 56: 40, 75: 31, 76: 67,
    91: 51, 93: 19, 114: 74, 115: 71, 122: 66, 142: 65,
    148: 80, 164: 69, 165: 73,
}
OTHER_ORDER = {
    4: 94, 6: 45, 18: 3, 22: 80, 56: 3, 65: 30, 66: 31, 85: 34,
}
# 角色 -> g_roleAct（0 = 白板 / 3 = 白天主动不参与，这里只写夜间相关）
ROLE_ACT = {
    0: 5, 1: 5, 2: 5, 3: 5, 4: 1, 6: 2, 18: 1, 22: 5, 47: 5,
    56: 1, 75: 5, 76: 5, 85: 5, 91: 5, 93: 5, 114: 5, 115: 5,
    122: 5, 142: 5, 148: 5, 164: 5, 165: 5,
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start() : match.end()]
        inner = signature[signature.index("(") + 1 : signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class NightOrderHarness:
    """把 BOTC_NightOrderOf 及其分类依赖接进 galaxy_lite（叶子查询用替身）。"""

    REAL_FUNCS = ("BOTC_NightOrderOf", "BOTC_RestoredOrderOf", "BOTC_NightOrder")

    def __init__(self) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_nightNum": 1,
            "g_infoPhaseAnchorFirst": 50,
            "g_infoPhaseAnchorOther": INFO_ANCHOR,
            "g_minionActAnchorOther": MINION_ANCHOR,
            "g_mark": Array(14 * 14, "g_mark"),
            "g_philoLostRole": Array(14, "g_philoLostRole"),
            "g_philoLostNight": Array(14, "g_philoLostNight"),
            "g_seatFirstNight": Array(14, "g_seatFirstNight"),
            "g_nanaGainNight": Array(14, "g_nanaGainNight"),
            "g_roleAct": Array(ROLE_ID_MAX + 1, "g_roleAct"),
            "g_noAllFirst": Array(ROLE_ID_MAX + 1, "g_noAllFirst"),
            "g_noAllOther": Array(ROLE_ID_MAX + 1, "g_noAllOther"),
            "g_tcSeat": 0,
            "g_tcPending": 0,
            "g_twinA": 0,
            "g_twinRemake": False,
            "g_lmOn": False,
            "g_lmSeat": 0,
        }
        for role, pos in FIRST_ORDER.items():
            self.scope["g_noAllFirst"].set(role, pos)
        for role, pos in OTHER_ORDER.items():
            self.scope["g_noAllOther"].set(role, pos)
        for role, act in ROLE_ACT.items():
            self.scope["g_roleAct"].set(role, act)

        self.dead: set[int] = set()
        self.impaired: set[int] = set()

        self.funcs: dict = {}
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self.funcs["BOTC_NoFirstOf"] = lambda r: self.scope["g_noAllFirst"].get(r)
        self.funcs["BOTC_NoOtherOf"] = lambda r: self.scope["g_noAllOther"].get(r)
        self.funcs["BOTC_SeatDead"] = lambda q: q in self.dead
        self.funcs["BOTC_SeatImpaired"] = lambda q: q in self.impaired
        self.funcs["BOTC_IsLunatic"] = lambda q: False
        self.funcs["BOTC_BelievedRole"] = lambda q: 0
        self.funcs["BOTC_RoleTeam"] = lambda r: 0
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX

    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

        return wrapper

    # ── 便捷操作 ──────────────────────────────────────────────────
    def set_true_role(self, seat: int, role: int) -> None:
        self.scope["g_mark"].set((TELLER * 14) + seat, role + 1)

    def lost_fake_ability(self, role: int, night: int, seat: int = SEAT) -> None:
        """哲学家在 `night` 夜中毒 / 醉酒，选中 role → 记成假能力。"""
        self.set_true_role(seat, PHILO)
        self.scope["g_philoLostRole"].set(seat, role + 1)
        self.scope["g_philoLostNight"].set(seat, night)
        self.scope["g_seatFirstNight"].set(seat, night)
        self.impaired.add(seat)

    def order(self, night: int, seat: int = SEAT) -> int:
        self.scope["g_nightNum"] = night
        return int(self.funcs["BOTC_NightOrderOf"](seat))


class PhilosopherFakeAbilityOnceTests(unittest.TestCase):
    """假能力只在选择当夜执行一次。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_NightOrderOf")

    def test_fake_spirit_wakes_only_on_pick_night(self) -> None:
        h = NightOrderHarness()
        h.lost_fake_ability(SPRITE, 2)
        self.assertEqual(h.order(2), INFO_ANCHOR, "选择当夜仍要按信息位锚点唤醒一次")
        self.assertEqual(h.order(3), 0, "次夜不得再返回 94")
        self.assertEqual(h.order(4), 0)
        self.assertEqual(h.order(9), 0, "之后任何一夜都不再唤醒")

    def test_fake_spirit_picked_on_first_night_stays_single(self) -> None:
        h = NightOrderHarness()
        h.lost_fake_ability(SPRITE, 1)
        self.assertEqual(h.order(1), FIRST_ORDER[SPRITE], "第 1 夜仍按首夜表唤醒一次")
        self.assertEqual(h.order(2), 0)
        self.assertEqual(h.order(3), 0)

    def test_all_first_night_info_roles_are_single(self) -> None:
        # 与 BOTC_RestoredOrderOf 第 ② 组同口径：首夜信息 / 首夜功能位（act == 5）
        for role in (0, 1, 2, 3, 22, 47, 76, 91, 114, 115, 122, 142, 148, 164, 165):
            with self.subTest(role=role):
                h = NightOrderHarness()
                h.lost_fake_ability(role, 2)
                self.assertEqual(h.order(2), INFO_ANCHOR)
                self.assertEqual(h.order(3), 0)

    def test_fake_minion_anchor_roles_are_single(self) -> None:
        for role in (WIDOW, MARIONETTE):
            with self.subTest(role=role):
                h = NightOrderHarness()
                h.lost_fake_ability(role, 2)
                self.assertEqual(h.order(2), MINION_ANCHOR)
                self.assertEqual(h.order(3), 0)
                self.assertEqual(h.order(5), 0)

    def test_every_night_role_is_unchanged(self) -> None:
        # 共情者（act == 1）每夜行动：状态异常期间仍按自己的其他夜位次唤醒
        h = NightOrderHarness()
        h.lost_fake_ability(EMPATH, 2)
        for night in (2, 3, 4, 7):
            with self.subTest(night=night):
                self.assertEqual(h.order(night), OTHER_ORDER[EMPATH])
        # 第 1 夜选中时仍按首夜表，次夜起按其他夜表
        h1 = NightOrderHarness()
        h1.lost_fake_ability(EMPATH, 1)
        self.assertEqual(h1.order(1), FIRST_ORDER[EMPATH])
        self.assertEqual(h1.order(2), OTHER_ORDER[EMPATH])

    def test_recovered_philosopher_is_not_woken(self) -> None:
        h = NightOrderHarness()
        h.lost_fake_ability(SPRITE, 2)
        h.impaired.discard(SEAT)
        self.assertEqual(h.order(2), 0)

    def test_dead_philosopher_is_not_woken(self) -> None:
        h = NightOrderHarness()
        h.lost_fake_ability(SPRITE, 2)
        h.dead.add(SEAT)
        self.assertEqual(h.order(2), 0)
        self.assertEqual(h.order(3), 0)

    def test_true_revival_path_is_unchanged(self) -> None:
        # 真复活（g_seatFirstNight > 1）的洗衣妇：当夜按信息位锚点唤醒一次，之后不再唤醒
        h = NightOrderHarness()
        h.set_true_role(SEAT, WASHERWOMAN)
        h.scope["g_seatFirstNight"].set(SEAT, 2)
        self.assertEqual(h.order(2), INFO_ANCHOR)
        self.assertEqual(h.order(3), 0)

    def test_true_game_first_night_is_unchanged(self) -> None:
        h = NightOrderHarness()
        h.set_true_role(SEAT, SPRITE)
        h.scope["g_seatFirstNight"].set(SEAT, 1)
        self.assertEqual(h.order(1), FIRST_ORDER[SPRITE])
        self.assertEqual(h.order(2), 0)

    def test_philosopher_own_wake_is_unchanged(self) -> None:
        h = NightOrderHarness()
        h.set_true_role(SEAT, PHILO)
        h.scope["g_seatFirstNight"].set(SEAT, 1)
        self.assertEqual(h.order(2), OTHER_ORDER[PHILO])
        self.assertEqual(h.order(3), OTHER_ORDER[PHILO])


class PhilosopherFakeAbilityWiringTests(unittest.TestCase):
    """静态接线：夜数闸门必须留在假能力分支里，且每夜行动类不在闸门内。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_NightOrderOf").replace("\r\n", "\n")

    def test_act5_night_gate_present(self) -> None:
        self.assertIn(
            "if (g_roleAct[role] == 5 && g_nightNum != g_philoLostNight[q]) {",
            self.body,
        )

    def test_gate_sits_before_restored_order_branch(self) -> None:
        gate = self.body.index("g_roleAct[role] == 5 && g_nightNum != g_philoLostNight[q]")
        restored = self.body.index("ord = BOTC_RestoredOrderOf(role);")
        self.assertLess(gate, restored, "闸门必须先于信息位锚点分支返回")

    def test_every_night_branch_still_after_gate(self) -> None:
        gate = self.body.index("g_roleAct[role] == 5 && g_nightNum != g_philoLostNight[q]")
        every = self.body.index("if (g_roleAct[role] == 1 && g_philoLostNight[q] > 1) {")
        self.assertLess(gate, every, "act == 1 每夜行动类不能被闸门拦掉")

    def test_fake_branch_still_requires_impairment(self) -> None:
        start = self.body.index("g_philoLostRole[q] > 0")
        block = self.body[start : self.body.index("ord = BOTC_RestoredOrderOf(role);")]
        self.assertIn("if (!BOTC_SeatImpaired(q)) {", block)


if __name__ == "__main__":
    unittest.main()
