"""「科学怪人 × 疯子」假能力独立夜序与重复唤醒收口的回归检查（2026-12-22）。

口径（用户原话整理）：
  · 剧本角色列表上有科学怪人（132）时，说书人才可以骗疯子「你被赋予了
    〈角色〉的能力」，与真恶魔收到的那一句逐字一致；132 这次不必真的在场。
  · 首夜在科学怪人的夜序位次（夜序表 132 = 第 4 位）之后单独插一步选角色；
    132 不在场也照插。
  · 之后每夜在假能力自己的夜序之前先问一次「今晚是否继续欺骗」：
    是 = 今晚仍按假能力唤醒（效果不生效），否 = 收回假能力，此后不再提示也不再唤醒。
  · 首夜点【跳过】= 本局不给假能力，之后不再弹继续提示。
  · 同一夜只弹一次（原来挂在科学怪人赋能力流程末尾的调用已并入本独立夜序）。
  · 首夜一次类（act == 5，如祖母 22 / 灵言师 85 / 小精灵 91）只演当夜，不跨夜重复唤醒。

行为用例直接在 galaxy_lite 里执行 `scripts/BOTC.galaxy` 的真实函数体，
文案与接线用结构断言锁定。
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
LUNATIC_SEAT = 5

BOFFIN = 132                 # 科学怪人（首夜第 4 位，其他夜晚不自动唤醒）
BOFFIN_FIRST = 4
LUNATIC = 38                 # 疯子
EMPATH = 4                   # 共情者（act == 1 每夜行动，其他夜晚 94）
GRANDMA = 22                 # 祖母（act == 5 首夜一次，其他夜晚 80）
MEZE = 85                    # 灵言师（act == 5，其他夜晚 34）
SPRITE = 91                  # 小精灵（act == 5）
POISONER = 17                # 投毒者（爪牙，不在候选）

WITCH = 65                   # 女巫（爪牙，不在候选）
EMPATH_FIRST = 57
EMPATH_OTHER = 94

FIRST_ORDER = {
    BOFFIN: BOFFIN_FIRST, EMPATH: EMPATH_FIRST, GRANDMA: 61,
    MEZE: 44, SPRITE: 51, POISONER: 30, WITCH: 40,
}
OTHER_ORDER = {
    EMPATH: EMPATH_OTHER, GRANDMA: 80, MEZE: 34, POISONER: 12, WITCH: 30,
}
ROLE_ACT = {
    EMPATH: 1, GRANDMA: 5, MEZE: 5, SPRITE: 5, POISONER: 6, WITCH: 6,
}
ROLE_TEAM = {
    EMPATH: 0, GRANDMA: 0, MEZE: 0, SPRITE: 0, 169: 0,
    POISONER: 2, WITCH: 2, LUNATIC: 3, BOFFIN: 2,
}
ROLE_ALIGN = {EMPATH: 0, GRANDMA: 0, MEZE: 0, SPRITE: 0, 169: 0}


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


class LunFakeHarness:
    """把假能力的夜序 / 独立夜序接进 galaxy_lite，叶子查询用替身。"""

    REAL_FUNCS = ("BOTC_LunFakeNightOrder", "BOTC_LunFakeAskOrder", "BOTC_LunFakeStep")

    def __init__(self) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_nightNum": 1,
            "g_lunFakeAbil": 0,
            "g_lunFakeAbilTo": 0,
            "g_lunFakeNight": 0,
            "g_lunFakeActed": 0,
            "g_lunFakeAskNight": 0,
            "g_lunFakeKeepNight": 0,
            "g_lunFakeStop": False,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_roleAct": Array(ROLE_ID_MAX + 1, "g_roleAct"),
            "g_noAllFirst": Array(ROLE_ID_MAX + 1, "g_noAllFirst"),
            "g_noAllOther": Array(ROLE_ID_MAX + 1, "g_noAllOther"),
            "g_cOrdFirstKey": Array(ROLE_ID_MAX + 1, "g_cOrdFirstKey"),
            "g_cOrdOtherKey": Array(ROLE_ID_MAX + 1, "g_cOrdOtherKey"),
        }
        for seat in range(2, 14):
            self.scope["g_seatOn"].set(seat, True)
        for role, pos in FIRST_ORDER.items():
            self.scope["g_noAllFirst"].set(role, pos)
        for role, pos in OTHER_ORDER.items():
            self.scope["g_noAllOther"].set(role, pos)
        for role, act in ROLE_ACT.items():
            self.scope["g_roleAct"].set(role, act)

        self.on_board: set[int] = {BOFFIN}
        self.lunatic: set[int] = {LUNATIC_SEAT}
        self.dead: set[int] = set()
        self.calls: list[tuple] = []

        self.funcs: dict = {}
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)
        # 【一次性假能力收口】（2026-12-22）：继续提示复用这份「还会不会再行动」判定。
        self.funcs["BOTC_LunFakeCanWakeAgain"] = self._real("BOTC_LunFakeCanWakeAgain")
        self.funcs["BOTC_NoFirstOf"] = lambda r: self.scope["g_noAllFirst"].get(r)
        self.funcs["BOTC_NoOtherOf"] = lambda r: self.scope["g_noAllOther"].get(r)
        self.funcs["BOTC_CustomOrdBase"] = lambda r, side: self._custom_base(r, side)
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        self.funcs["BOTC_RoleIsCustom"] = lambda r: 301 <= r <= 500
        self.funcs["BOTC_RoleOnBoard"] = lambda r: r in self.on_board
        self.funcs["BOTC_SeatDead"] = lambda q: q in self.dead
        self.funcs["BOTC_IsLunatic"] = lambda q: q in self.lunatic
        self.funcs["BOTC_RealLunaticSeat"] = self._real_lunatic
        self.funcs["BOTC_LunFakeAbilAsk"] = self._ask
        self.funcs["BOTC_LunFakeContinueAsk"] = self._continue_ask

    # ── 替身 ──────────────────────────────────────────────────────
    def _custom_base(self, r: int, side: int) -> int:
        key = self.scope["g_cOrdFirstKey"] if side == 0 else self.scope["g_cOrdOtherKey"]
        return int(key.get(r)) // 100

    def _real_lunatic(self) -> int:
        for seat in sorted(self.lunatic):
            if seat in self.dead:
                continue
            return seat
        return 0

    def _ask(self, seat: int) -> None:
        self.calls.append(("ask", seat))
        self.scope["g_lunFakeAskNight"] = self.scope["g_nightNum"]

    def _continue_ask(self) -> None:
        self.calls.append(("continue", self.scope["g_nightNum"]))
        self.scope["g_lunFakeAskNight"] = self.scope["g_nightNum"]

    def _real(self, name: str):
        params = function_params(name)
        # 注释遮罩、字符串保留：函数体里有 BOTC_PmStore 的中文文案，纯遮罩版会解析失败。
        body = raw_function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

        return wrapper

    # ── 便捷操作 ──────────────────────────────────────────────────
    def grant(self, role: int, night: int = 1, seat: int = LUNATIC_SEAT) -> None:
        """说书人在首夜给疯子发了假能力 role。"""
        self.scope["g_lunFakeAbil"] = role + 1
        self.scope["g_lunFakeAbilTo"] = seat
        self.scope["g_lunFakeNight"] = night
        self.scope["g_lunFakeActed"] = 0
        self.scope["g_lunFakeKeepNight"] = night
        self.scope["g_lunFakeAskNight"] = night
        self.scope["g_lunFakeStop"] = False

    def wake_order(self, night: int, seat: int = LUNATIC_SEAT) -> int:
        self.scope["g_nightNum"] = night
        return int(self.funcs["BOTC_LunFakeNightOrder"](seat))

    def ask_order(self, night: int, seat: int = LUNATIC_SEAT) -> int:
        self.scope["g_nightNum"] = night
        return int(self.funcs["BOTC_LunFakeAskOrder"](seat))

    def step(self, night: int, step_ord: int) -> bool:
        self.scope["g_nightNum"] = night
        return bool(self.funcs["BOTC_LunFakeStep"](step_ord))


class BoffinRoleFilterHarness:
    """跑真实的 BOTC_LunFakeRoleAllowed() / BOTC_BoffinRoleAllowed() / BOTC_BoffinRoleBanned()。

    最终口径（2026-12-22）：假能力的可选范围是「善良阵营角色（镇民 / 外来者）」，
    在场与不在场都可以；相克排除与科学怪人共用同一份 BOTC_BoffinRoleBanned()。
    """

    REAL_FUNCS = (
        "BOTC_LunFakeRoleAllowed",
        "BOTC_BoffinRoleAllowed",
        "BOTC_BoffinRoleBanned",
    )

    def __init__(self) -> None:
        self.scope: dict = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_seatTrueRole": Array(14, "g_seatTrueRole"),
        }
        for seat in range(2, 14):
            self.scope["g_seatOn"].set(seat, True)
        self.in_play: set[int] = set()
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, 9),
            "BOTC_RoleAlign": lambda r: ROLE_ALIGN.get(r, 0),
            "BOTC_RoleTrueInPlay": lambda r: r in self.in_play,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_SeatTrueRole": lambda q: int(self.scope["g_seatTrueRole"].get(q)) - 1,
        }
        self.params: dict = {}
        self.bodies: dict = {}
        for name in self.REAL_FUNCS:
            self.params[name] = function_params(name)
            self.bodies[name] = function_body(name)
            self.funcs[name] = self._real(name)

    def _real(self, name: str):
        params = self.params[name]
        body = self.bodies[name]

        def wrapper(*args):
            return run_function_body(body, self.scope, self.funcs, params, list(args))

        return wrapper

    def fake_allowed(self, role: int) -> bool:
        return bool(self.funcs["BOTC_LunFakeRoleAllowed"](role))

    def boffin_allowed(self, role: int) -> bool:
        return bool(self.funcs["BOTC_BoffinRoleAllowed"](role))


class LunFakeNightOrderTests(unittest.TestCase):
    """假能力夜序：继续确认、首夜一次类、取消语义。"""

    def test_first_night_insert_uses_boffin_slot(self) -> None:
        # 首夜插入位置固定取夜序表里 132 的位次，与 132 这次在不在场无关。
        h = LunFakeHarness()
        h.scope["g_nightNum"] = 1
        self.assertEqual(h.ask_order(1), BOFFIN_FIRST)
        h.scope["g_lunFakeAbil"] = EMPATH + 1      # 已经发了假能力也还是这个位置
        self.assertEqual(h.ask_order(1), BOFFIN_FIRST)

    def test_first_night_needs_boffin_on_board(self) -> None:
        h = LunFakeHarness()
        self.assertTrue(h.step(1, 0), "剧本含 132 时首夜必须插入这一步")
        h2 = LunFakeHarness()
        h2.on_board = set()                       # 剧本里没有科学怪人
        self.assertFalse(h2.step(1, 0), "剧本没有 132 时不插入")
        self.assertEqual(h2.calls, [])

    def test_first_night_insert_waits_for_boffin_slot(self) -> None:
        h = LunFakeHarness()
        self.assertFalse(h.step(1, BOFFIN_FIRST * 100), "还在 132 的位次上时不弹")
        self.assertTrue(h.step(1, (BOFFIN_FIRST * 100) + 1), "132 的位次之后才弹")
        self.assertEqual(h.calls, [("ask", LUNATIC_SEAT)])

    def test_first_night_ask_only_once(self) -> None:
        h = LunFakeHarness()
        self.assertTrue(h.step(1, 0))
        self.assertFalse(h.step(1, 0), "同一夜只弹一次")
        self.assertEqual(len(h.calls), 1)

    def test_granted_night_wakes_without_continue_prompt(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        self.assertEqual(h.wake_order(1), EMPATH_FIRST, "发放当夜按首夜表唤醒一次")
        self.assertEqual(h.wake_order(2), 0, "没确认继续之前次夜不唤醒")

    def test_continue_yes_enables_wake(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        h.scope["g_nightNum"] = 2
        h.scope["g_lunFakeKeepNight"] = 2          # 说书人点了「是」
        self.assertEqual(h.wake_order(2), EMPATH_OTHER)

    def test_continue_prompt_sits_before_fake_wake(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        h.scope["g_lunFakeKeepNight"] = 0
        self.assertFalse(h.step(2, EMPATH_OTHER * 100), "还没到假能力位次时不弹")
        self.assertTrue(h.step(2, (EMPATH_OTHER * 100) + 6), "假能力唤醒之前先弹继续提示")
        self.assertEqual(h.calls, [("continue", 2)])

    def test_continue_no_cancels_and_stops(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        # 点「否」：取消语义（与 BOTC_LunFakeCancel 一致）
        h.scope["g_lunFakeAbil"] = 0
        h.scope["g_lunFakeAbilTo"] = 0
        h.scope["g_lunFakeNight"] = 0
        h.scope["g_lunFakeKeepNight"] = 0
        h.scope["g_lunFakeStop"] = True
        self.assertEqual(h.wake_order(2), 0)
        self.assertEqual(h.wake_order(3), 0)
        h.scope["g_lunFakeAskNight"] = 0
        self.assertFalse(h.step(3, 0), "取消后不再弹继续提示")
        self.assertEqual(h.calls, [])

    def test_skip_on_first_night_blocks_later_prompts(self) -> None:
        h = LunFakeHarness()
        h.scope["g_lunFakeStop"] = True            # 首夜点【跳过】
        self.assertFalse(h.step(1, 0))
        self.assertFalse(h.step(2, 0))
        self.assertFalse(h.step(3, 0))
        self.assertEqual(h.calls, [])

    def test_act5_roles_do_not_repeat(self) -> None:
        for role in (GRANDMA, MEZE):
            with self.subTest(role=role):
                h = LunFakeHarness()
                h.grant(role, 1)
                self.assertEqual(h.wake_order(1), FIRST_ORDER[role], "当夜仍按首夜表演一次")
                h.scope["g_lunFakeKeepNight"] = 2
                self.assertEqual(h.wake_order(2), 0, "首夜一次类不得跨夜重复唤醒")
                h.scope["g_lunFakeKeepNight"] = 3
                self.assertEqual(h.wake_order(3), 0)

    def test_every_night_role_repeats_after_confirm(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        for night in (2, 3, 4, 9):
            with self.subTest(night=night):
                h.scope["g_lunFakeKeepNight"] = night
                self.assertEqual(h.wake_order(night), EMPATH_OTHER)

    def test_one_wake_per_night(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        h.scope["g_lunFakeKeepNight"] = 2
        self.assertEqual(h.wake_order(2), EMPATH_OTHER)
        h.scope["g_lunFakeActed"] = 2
        self.assertEqual(h.wake_order(2), 0, "同一夜不重复唤醒")

    def test_dead_or_absent_lunatic_never_wakes(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        h.scope["g_lunFakeKeepNight"] = 2
        h.dead.add(LUNATIC_SEAT)
        self.assertEqual(h.wake_order(2), 0)
        h2 = LunFakeHarness()
        h2.grant(EMPATH, 1)
        h2.scope["g_lunFakeKeepNight"] = 2
        h2.scope["g_seatOn"].set(LUNATIC_SEAT, False)
        self.assertEqual(h2.wake_order(2), 0)

    def test_custom_role_with_only_first_key_does_not_repeat(self) -> None:
        h = LunFakeHarness()
        h.scope["g_cOrdFirstKey"].set(320, 5007)
        h.scope["g_cOrdOtherKey"].set(320, 0)
        h.grant(320, 1)
        self.assertEqual(h.wake_order(1), 50)
        h.scope["g_lunFakeKeepNight"] = 2
        self.assertEqual(h.wake_order(2), 0)

    def test_custom_role_with_other_key_repeats_after_confirm(self) -> None:
        h = LunFakeHarness()
        h.scope["g_cOrdFirstKey"].set(320, 5007)
        h.scope["g_cOrdOtherKey"].set(320, 6003)
        h.grant(320, 1)
        self.assertEqual(h.wake_order(1), 50)
        h.scope["g_lunFakeKeepNight"] = 2
        self.assertEqual(h.wake_order(2), 60)

    def test_other_night_is_used_for_continue_prompt(self) -> None:
        h = LunFakeHarness()
        h.grant(EMPATH, 1)
        self.assertEqual(h.ask_order(2), EMPATH_OTHER)
        self.assertEqual(h.ask_order(1), BOFFIN_FIRST)


class LunFakeAmneOrderTests(unittest.TestCase):
    """D2（2026-12-22 QA）：首夜选角面板必须紧跟在 132 之后，不能被失忆者抢先。

    过去 BOTC_AutoWakeNext() 里 BOTC_AmneFirstNightStep(stepOrd) 排在 BOTC_LunFakeStep(stepOrd)
    之前，而首夜 4 位之后最早可唤醒的是哲学家（6 → 650）：失忆者（第 5 位）每次都先命中，
    科学怪人×疯子的选角面板永远弹不出来。
    """

    AMNE_SEAT = 9
    AMNE_FIRST = 5

    def harness(self) -> "LunFakeHarness":
        h = LunFakeHarness()
        h.scope["g_isNight"] = True
        h.scope["g_amneDoneNight"] = 0
        h.amne_picks: list[int] = []
        h.funcs["BOTC_SeatOfRole"] = lambda r: self.AMNE_SEAT if r == 73 else 0
        h.funcs["BOTC_NightOrderOf"] = lambda q: self.AMNE_FIRST if q == self.AMNE_SEAT else 0
        h.funcs["BOTC_AmnePickOpen"] = lambda q: h.amne_picks.append(q)
        body = function_body("BOTC_AmneFirstNightStep")
        params = function_params("BOTC_AmneFirstNightStep")

        def amne_step(step_ord: int) -> bool:
            return bool(run_function_body(body, h.scope, h.funcs, params, [step_ord]))

        h.amne_step = amne_step
        return h

    def dispatch(self, h: "LunFakeHarness", step_ord: int) -> str:
        """按 BOTC_AutoWakeNext 里的真实调用顺序跑这两个非唤醒节点，返回先命中的那个。"""
        body = function_body("BOTC_AutoWakeNext").replace("\r\n", "\n")
        order = sorted(
            ("BOTC_LunFakeStep", "BOTC_AmneFirstNightStep"),
            key=lambda name: body.index(f"{name}(stepOrd)"),
        )
        for name in order:
            if name == "BOTC_LunFakeStep":
                if h.step(1, step_ord):
                    return name
            elif h.amne_step(step_ord):
                return name
        return ""

    def test_first_night_select_pops_before_amnesiac(self) -> None:
        h = self.harness()
        # 4 位之后最早可唤醒的是哲学家（6 → 650）：过去这一步由失忆者命中。
        self.assertEqual(self.dispatch(h, 650), "BOTC_LunFakeStep")
        self.assertEqual(h.calls, [("ask", LUNATIC_SEAT)])
        self.assertEqual(h.amne_picks, [], "这一拍还没轮到失忆者")
        # 下一拍才弹失忆者选能力。
        self.assertEqual(self.dispatch(h, 650), "BOTC_AmneFirstNightStep")
        self.assertEqual(h.amne_picks, [self.AMNE_SEAT])

    def test_without_amnesiac_same_winner(self) -> None:
        h = self.harness()
        h.funcs["BOTC_SeatOfRole"] = lambda r: 0
        self.assertEqual(self.dispatch(h, 650), "BOTC_LunFakeStep")

    def test_amnesiac_alone_still_pops(self) -> None:
        # 剧本里没有科学怪人（132）时这一步不存在，失忆者照旧弹。
        h = self.harness()
        h.on_board = set()
        self.assertEqual(self.dispatch(h, 650), "BOTC_AmneFirstNightStep")
        self.assertEqual(h.amne_picks, [self.AMNE_SEAT])
        self.assertEqual(h.calls, [])

    def test_dispatch_order_matches_positions(self) -> None:
        body = function_body("BOTC_AutoWakeNext").replace("\r\n", "\n")
        lun = body.index("BOTC_LunFakeStep(stepOrd)")
        self.assertLess(lun, body.index("BOTC_AmneFirstNightStep(stepOrd)"), "132 之后（4）要早于失忆者（5）")
        self.assertLess(lun, body.index("BOTC_CultChoiceStep(stepOrd)"), "也要早于异教领袖（78）")


class LunFakeOneShotPromptTests(unittest.TestCase):
    """D3（2026-12-22 QA）：一次性假能力（act == 5）不再每夜问「是否继续欺骗」。

    现状：BOTC_LunFakeAskOrder() 只看 BOTC_NoOtherOf / BOTC_NoFirstOf，不看今晚是否真的会唤醒；
    act == 5 的 BOTC_LunFakeNightOrder() 在发放当夜之外返回 0，于是每夜都白问一次，
    点「是」也不会唤醒。修法：继续提示复用同一份「还会不会再行动」判定，连问都不问。
    """

    def harness(self) -> "LunFakeHarness":
        h = LunFakeHarness()
        h.funcs["BOTC_LunFakeCanWakeAgain"] = h._real("BOTC_LunFakeCanWakeAgain")
        h.pms: list[str] = []
        h.funcs["BOTC_PmStore"] = lambda p, s: h.pms.append(s)
        h.funcs["BOTC_RoleNameSafe"] = lambda r: f"角色{r}"
        return h

    def test_one_shot_ability_never_asks_again(self) -> None:
        for role in (GRANDMA, MEZE, SPRITE):
            with self.subTest(role=role):
                h = self.harness()
                h.grant(role, 1)
                key = max(int(h.funcs["BOTC_LunFakeAskOrder"](LUNATIC_SEAT)) * 100, 0)
                for night in (2, 3, 4):
                    self.assertFalse(h.step(night, key + 1), f"第 {night} 夜不该再弹继续提示")
                self.assertEqual([c for c in h.calls if c[0] == "continue"], [], "一次都不该问")
                self.assertEqual(h.scope["g_lunFakeStop"], True)
                self.assertEqual(len(h.pms), 1, "只在收口那一次私聊说明")
                self.assertIn("一次性能力", h.pms[0])
                self.assertIn("不再询问是否继续欺骗", h.pms[0])

    def test_one_shot_still_plays_on_the_grant_night(self) -> None:
        h = self.harness()
        h.grant(GRANDMA, 1)
        self.assertEqual(h.wake_order(1), FIRST_ORDER[GRANDMA], "发放当夜照常演一次")
        self.assertEqual(h.wake_order(2), 0)

    def test_repeatable_ability_still_asks_every_night(self) -> None:
        h = self.harness()
        h.grant(EMPATH, 1)
        for night in (2, 3, 4):
            with self.subTest(night=night):
                h.scope["g_lunFakeKeepNight"] = 0
                h.scope["g_lunFakeAskNight"] = 0
                self.assertTrue(h.step(night, (EMPATH_OTHER * 100) + 1))
        self.assertEqual(
            [c for c in h.calls if c[0] == "continue"],
            [("continue", 2), ("continue", 3), ("continue", 4)],
        )
        self.assertEqual(h.pms, [])

    def test_helper_matches_the_wake_gate(self) -> None:
        # 「还会不会再行动」与 BOTC_LunFakeNightOrder() 必须同口径：判定为不会再行动的，
        # 发放当夜之后任何一夜都返回 0（点「是」也不唤醒）。
        h = self.harness()
        for role in (GRANDMA, MEZE, SPRITE, EMPATH, POISONER, WITCH):
            with self.subTest(role=role):
                h.grant(role, 1)
                again = bool(h.funcs["BOTC_LunFakeCanWakeAgain"](role))
                for night in (2, 3):
                    h.scope["g_lunFakeKeepNight"] = night
                    ord_now = h.wake_order(night)
                    if not again:
                        self.assertEqual(ord_now, 0, "不会再有下一次时不得唤醒")
                    else:
                        self.assertGreater(ord_now, 0, "还会行动的假能力必须照常唤醒")

    def test_custom_role_without_other_key_is_not_repeatable(self) -> None:
        h = self.harness()
        h.scope["g_cOrdFirstKey"].set(320, 5007)
        h.scope["g_cOrdOtherKey"].set(320, 0)
        self.assertFalse(bool(h.funcs["BOTC_LunFakeCanWakeAgain"](320)))
        h.scope["g_cOrdOtherKey"].set(320, 6003)
        self.assertTrue(bool(h.funcs["BOTC_LunFakeCanWakeAgain"](320)))


class LunFakeSelectionTests(unittest.TestCase):
    """选择范围：善良阵营（镇民 / 外来者），在场也可以；相克排除与科学怪人一致。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.h = BoffinRoleFilterHarness()

    def test_good_roles_allowed_in_play_or_not(self) -> None:
        for role in (EMPATH, GRANDMA, MEZE):
            with self.subTest(role=role, in_play=True):
                self.h.in_play = {role}
                self.assertTrue(self.h.fake_allowed(role), "在场的善良角色也可以选")
            with self.subTest(role=role, in_play=False):
                self.h.in_play = set()
                self.assertTrue(self.h.fake_allowed(role), "不在场的善良角色也可以选")

    def test_evil_and_demon_roles_rejected(self) -> None:
        for role in (POISONER, WITCH, LUNATIC, BOFFIN):
            with self.subTest(role=role):
                self.assertFalse(self.h.fake_allowed(role))

    def test_jinx_roles_rejected(self) -> None:
        # 仓库恶魔相克清单（与科学怪人共用 BOTC_BoffinRoleBanned），含 169 戏子（改）。
        for role in (14, 38, 62, 74, 80, 91, 97, 101, 117, 118, 124, 148, 169):
            with self.subTest(role=role):
                self.assertFalse(self.h.fake_allowed(role))

    def test_role_169_rejected_on_both_sides(self) -> None:
        # 169 戏子（改）是善良阵营，只靠相克清单排除：真实科怪与疯子假能力都必须选不到。
        self.assertFalse(self.h.fake_allowed(169))
        self.assertFalse(self.h.boffin_allowed(169))

    def test_real_boffin_filter_unchanged(self) -> None:
        # 真实科学怪人仍然要求「不在场」；假能力放行在场角色，两者只共享相克清单。
        self.h.in_play = {EMPATH}
        try:
            self.assertFalse(self.h.boffin_allowed(EMPATH), "真实科怪不能赋给在场的角色")
            self.assertTrue(self.h.fake_allowed(EMPATH), "假能力可以拿在场的善良角色演戏")
        finally:
            self.h.in_play = set()
        self.assertFalse(self.h.boffin_allowed(101))
        self.assertFalse(self.h.fake_allowed(101))


def strip_comments(text: str) -> str:
    """只把 ``//`` 注释换成空格，保留字符串字面量（用于逐字比对文案）。"""
    out: list[str] = []
    in_str = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def raw_function_body(name: str) -> str:
    """取保留字符串原文的函数体（遮罩版与原文等长，偏移可直接复用）。"""
    clean = clean_source()
    raw = load_script()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return strip_comments(raw[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


class MessageParityHarness:
    """抓「接收者实际收到的私聊原文」：真实科学怪人 vs 疯子假能力，必须逐字一致。"""

    def __init__(self) -> None:
        self.inbox: dict[int, list[str]] = {}
        self.scope: dict = {
            "g_teller": TELLER,
            "g_nightNum": 1,
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
            "g_boffinTargetBy": Array(14, "g_boffinTargetBy"),
            "g_boffinRoleBy": Array(14, "g_boffinRoleBy"),
            "g_boffinAnnouncedBy": Array(14, "g_boffinAnnouncedBy"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickTeam": -1,
            "g_pickAlign": -1,
            "g_pickDlg": 0,
            "g_lunFakeEditSeat": LUNATIC_SEAT,
            "g_lunFakeAbil": 0,
            "g_lunFakeAbilTo": 0,
            "g_lunFakeNight": 0,
            "g_lunFakeActed": 0,
            "g_lunFakeStop": False,
            "g_lunFakeKeepNight": 0,
            "g_lunFakeAskNight": 0,
        }
        self.scope["g_roleName"].set(EMPATH, "共情者")
        self.boffin_seat = 3
        self.demon_seat = 4
        self.scope["g_boffinTargetBy"].set(self.boffin_seat, self.demon_seat)
        self.scope["g_boffinRoleBy"].set(self.boffin_seat, EMPATH + 1)
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, 9),
            "BOTC_RoleAlign": lambda r: ROLE_ALIGN.get(r, 0),
            "BOTC_BoffinWorksAt": lambda b: b == self.boffin_seat,
            "BOTC_SeatTrueRole": lambda q: BOFFIN if q == self.boffin_seat else LUNATIC,
            "BOTC_NameStr": lambda q: "座位" + str(q),
            "BOTC_Notice": lambda p, s: None,
            "BOTC_PmStore": lambda p, s: None,
            "BOTC_InfoSeat": self._info,
            "DialogSetVisible": lambda dlg, group, visible: None,
            "PlayerGroupSingle": lambda p: 0,
        }
        self.funcs["BOTC_BoffinRoleBanned"] = self._real("BOTC_BoffinRoleBanned")
        self.funcs["BOTC_LunFakeRoleAllowed"] = self._real("BOTC_LunFakeRoleAllowed")

    def _info(self, seat: int, text: str) -> None:
        self.inbox.setdefault(seat, []).append(text)

    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            return run_function_body(body, self.scope, self.funcs, params, list(args))

        return wrapper

    def demon_inbox(self) -> list[str]:
        if not self.inbox:
            run_function_body(raw_function_body("BOTC_BoffinSyncKnowledge"), self.scope, self.funcs)
        return self.inbox.get(self.demon_seat, [])

    def boffin_inbox(self) -> list[str]:
        if not self.inbox:
            run_function_body(raw_function_body("BOTC_BoffinSyncKnowledge"), self.scope, self.funcs)
        return self.inbox.get(self.boffin_seat, [])

    def lunatic_inbox(self) -> list[str]:
        run_function_body(
            raw_function_body("BOTC_LunFakeAbilPick"), self.scope, self.funcs, ["role"], [EMPATH]
        )
        return self.inbox.get(LUNATIC_SEAT, [])


class LunFakeWiringTests(unittest.TestCase):
    """静态接线：独立夜序入口、共享选择范围、重复弹窗收口。"""

    def test_step_is_hooked_before_non_wake_nodes(self) -> None:
        body = function_body("BOTC_AutoWakeNext").replace("\r\n", "\n")
        step = body.index("BOTC_LunFakeStep(stepOrd)")
        non_wake = body.index("BOTC_NonWakeOrderStep(stepOrd)")
        self.assertLess(step, non_wake, "假能力夜序要排在非唤醒节点之前结算")

    def test_boffin_recipient_no_longer_asks(self) -> None:
        body = function_body("BOTC_BoffinSetRecipient").replace("\r\n", "\n")
        self.assertNotIn("BOTC_LunFakeAbilAsk(", body, "同一夜不能既在科怪流程里弹、又在独立夜序里弹")
        self.assertIn("g_boffinTargetBy[src] = q;", body, "真实科学怪人的赋能力结算保持不动")

    def test_selection_uses_fake_filter(self) -> None:
        for name in ("BOTC_LunFakeAbilAsk", "BOTC_LunFakeAbilPick"):
            with self.subTest(function=name):
                self.assertIn("BOTC_LunFakeRoleAllowed", function_body(name))
        self.assertIn("BOTC_LunFakeRoleAllowed", function_body("BOTC_PickModeRoleAllowed"))

    def test_jinx_list_is_shared(self) -> None:
        # 两份候选共用同一份相克清单，避免以后只改一边。
        self.assertIn("BOTC_BoffinRoleBanned", function_body("BOTC_BoffinRoleAllowed"))
        self.assertIn("BOTC_BoffinRoleBanned", function_body("BOTC_LunFakeRoleAllowed"))
        self.assertIn("role == 169", function_body("BOTC_BoffinRoleBanned"))

    def test_superseded_judge_means_unanswered(self) -> None:
        # 判定 36 被别的判定顶掉时按「未答」处理：清回 g_lunFakeAskNight，不能走取消分支。
        body = function_body("BOTC_JudgeAsk").replace("\r\n", "\n")
        supersede = body.index("if (g_judgeKind == 36) {")
        auto_cancel = body.index("BOTC_JudgeAnswer(0);")
        self.assertLess(supersede, auto_cancel, "36 的特判必须排在通用自动收掉之前")
        block = body[supersede:auto_cancel]
        self.assertIn("g_lunFakeAskNight = 0;", block)
        self.assertNotIn("BOTC_LunFakeCancel", block, "顶掉不能静默取消假能力")

    def test_lunatic_message_is_identical_to_demon(self) -> None:
        # 玩家侧文案必须与真恶魔逐字一致，否则疯子能从措辞反推自己不是恶魔。
        h = MessageParityHarness()
        demon = h.demon_inbox()
        boffin = h.boffin_inbox()
        lunatic = h.lunatic_inbox()
        self.assertEqual(demon, ["【信息】你被赋予了「共情者」的能力"])
        self.assertEqual(boffin, ["【信息】你赋予了恶魔「共情者」的能力"])
        self.assertEqual(lunatic, demon, "疯子收到的私聊必须与真恶魔完全相同")
        self.assertEqual(len(lunatic), 1, "不能多发一条只有假能力才有的说明")

    def test_player_text_has_no_boffin_specific_wording(self) -> None:
        # 定稿口径：玩家侧只说「被赋予了〈角色〉的能力」，不得出现只有真科怪才有的来源说明，
        #   否则疯子假能力没法与真恶魔逐字一致。
        h = MessageParityHarness()
        for label, text in (
            ("恶魔", h.demon_inbox()[0]),
            ("科学怪人", h.boffin_inbox()[0]),
            ("疯子", h.lunatic_inbox()[0]),
        ):
            with self.subTest(seat=label):
                for banned in ("因为科学怪人", "因科学怪人", "恶魔能力额外拥有", "额外拥有", "你得知"):
                    self.assertNotIn(banned, text)

    def test_demon_and_boffin_messages_are_distinct(self) -> None:
        h = MessageParityHarness()
        demon = h.demon_inbox()
        boffin = h.boffin_inbox()
        self.assertNotEqual(demon, boffin, "两份文案面向各自视角，措辞必须不同")
        self.assertIn("共情者", demon[0], "恶魔文案要点名角色")
        self.assertIn("共情者", boffin[0], "科学怪人文案要点名角色")
        self.assertNotIn("你赋予了恶魔", demon[0], "恶魔文案不能说成是他赋予的")
        self.assertNotIn("你被赋予了", boffin[0], "科怪文案不能说成是他被赋予的")

    def test_no_fake_minion_hint(self) -> None:
        body = function_body("BOTC_LunFakeAbilPick").replace("\r\n", "\n")
        self.assertNotIn("说成他的科学怪人", body)

    def test_night_order_requires_confirmation(self) -> None:
        body = function_body("BOTC_LunFakeNightOrder").replace("\r\n", "\n")
        self.assertIn("g_lunFakeKeepNight != g_nightNum", body)
        self.assertIn("act == 5", body)
        self.assertIn("g_lunFakeStop", body)

    def test_skip_and_judge_no_share_cancel(self) -> None:
        judge = function_body("BOTC_JudgeAnswer").replace("\r\n", "\n")
        self.assertIn("kind == 36", judge)
        self.assertIn("BOTC_LunFakeCancel()", judge)
        ask = function_body("BOTC_JudgeAsk").replace("\r\n", "\n")
        self.assertIn("kind == 36", ask)

    def test_pick_mode_33_cancel_path(self) -> None:
        # 模式 33 点【跳过】必须走取消入口，而不是只写一行提示。
        source = clean_source().replace("\r\n", "\n")
        start = source.index("if (g_pickMode[ob] == 33) {")
        block = source[start : start + 900]
        self.assertIn("BOTC_LunFakeCancel()", block)


if __name__ == "__main__":
    unittest.main()
