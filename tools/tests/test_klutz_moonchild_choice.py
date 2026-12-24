"""呆瓜（63）/ 月之子（36）死亡选择流程单测（用户 2026-12-18）。

覆盖口径：
    · 死亡公开后无论中毒 / 醉酒都自动弹死亡选择面板；
    · 普通死亡 60 秒（120 拍），暴乱第三天的被提名致死 3 秒（6 拍）；
    · 超时关面板 → 转说书人点座位代选；
    · 选择结束（含暴乱致死）后接回暴乱的 3 秒提名倒数；
    · 中毒 / 醉酒只在结算层判「本次选择无效」，不跳过弹窗。

行为用例执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
流程接线用结构断言锁定，避免测试自己另抄一份算法。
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


class _Source:
    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)

    @classmethod
    def body(cls, name: str, raw: bool = False) -> str:
        if raw:
            return function_body(cls.text, cls.clean, name)
        return function_body(cls.clean, cls.clean, name)


class DeathChoiceTimingTests(unittest.TestCase):
    """BOTC_DeathChoiceTicks / BOTC_DeathChoiceSecText 的真实函数体。"""

    def test_normal_death_is_sixty_seconds(self) -> None:
        body = _Source.body("BOTC_DeathChoiceTicks")
        for src in (-1, 0, 36, 63, 180):
            self.assertEqual(run_function_body(body, {"srcRole": src}, {}), 120, src)

    def test_riot_death_is_three_seconds(self) -> None:
        body = _Source.body("BOTC_DeathChoiceTicks")
        self.assertEqual(run_function_body(body, {"srcRole": 181}, {}), 6)

    def test_seconds_text_matches_window(self) -> None:
        # galaxy_lite 会把字符串字面量抹掉，这里用原函数体做结构断言。
        body = _Source.body("BOTC_DeathChoiceSecText", raw=True)
        self.assertIn('return "3 秒";', body)
        self.assertIn('return "60 秒";', body)


class DeathChoiceTargetTests(unittest.TestCase):
    """BOTC_DeathChoiceHasTarget：存活、在位、不是自己。"""

    def harness(self, on=(5, 6), living=(5, 6), public_dead=()):
        scope = {"g_seatOn": Array(14, "g_seatOn"), "q": 5}
        for q in on:
            scope["g_seatOn"].set(q, True)
        funcs = {
            "BOTC_TargetIsLiving": lambda t: t in living,
            "BOTC_PublicDead": lambda t: t in public_dead,
        }
        return scope, funcs

    def test_finds_other_living_player(self) -> None:
        scope, funcs = self.harness()
        self.assertTrue(run_function_body(_Source.body("BOTC_DeathChoiceHasTarget"), scope, funcs))

    def test_skips_self_and_dead_and_public_dead(self) -> None:
        scope, funcs = self.harness(living=(5,), public_dead=(6,))
        self.assertFalse(run_function_body(_Source.body("BOTC_DeathChoiceHasTarget"), scope, funcs))

    def test_no_target_when_nobody_else_on_seat(self) -> None:
        scope, funcs = self.harness(on=(5,), living=(5,))
        self.assertFalse(run_function_body(_Source.body("BOTC_DeathChoiceHasTarget"), scope, funcs))


class DeathChoiceTickTests(unittest.TestCase):
    """BOTC_DeathChoiceTick：60 秒与 3 秒两条倒计时路径。"""

    def harness(self, seat: int, ticks: int):
        scope = {
            "g_dcOn": Array(14, "g_dcOn"),
            "g_dcSt": Array(14, "g_dcSt"),
            "g_dcRole": Array(14, "g_dcRole"),
            "g_dcSec": Array(14, "g_dcSec"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_leftKeepP": Array(14, "g_leftKeepP"),
            "g_who": Array(14, "g_who"),
        }
        scope["g_dcOn"].set(seat, True)
        scope["g_dcRole"].set(seat, 63)
        scope["g_dcSec"].set(seat, ticks)
        scope["g_seatOn"].set(seat, True)
        timeouts = []

        def timeout(q: int) -> None:
            timeouts.append(q)
            scope["g_dcOn"].set(q, False)          # 真实函数会在这里转说书人代选

        return scope, {"BOTC_DeathChoiceTimeout": timeout}, timeouts

    def run_ticks(self, seat: int, ticks: int, count: int):
        scope, funcs, timeouts = self.harness(seat, ticks)
        body = _Source.body("BOTC_DeathChoiceTick")
        for _ in range(count):
            run_function_body(body, dict(scope), funcs)
        return timeouts

    def test_sixty_second_path_times_out_on_120th_tick(self) -> None:
        self.assertEqual(self.run_ticks(5, 120, 119), [])
        self.assertEqual(self.run_ticks(5, 120, 120), [5])

    def test_three_second_path_times_out_on_6th_tick(self) -> None:
        self.assertEqual(self.run_ticks(5, 6, 5), [])
        self.assertEqual(self.run_ticks(5, 6, 6), [5])

    def test_left_player_times_out_immediately(self) -> None:
        scope, funcs, timeouts = self.harness(5, 120)
        scope["g_leftKeepP"].set(scope["g_who"].get(5), True)
        funcs = dict(funcs)
        run_function_body(_Source.body("BOTC_DeathChoiceTick"), scope, funcs)
        self.assertEqual(timeouts, [5])


class DeathChoiceTimeoutTests(unittest.TestCase):
    """BOTC_DeathChoiceTimeout：关玩家面板 → 说书人代选 / 无目标直接收尾。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = _Source.body("BOTC_DeathChoiceTimeout", raw=True)

    def test_timeout_closes_player_panel(self) -> None:
        self.assertIn("BOTC_DeathChoiceClosePanel(q);", self.body)
        self.assertIn("BOTC_Notice(BOTC_SeatPid(q),", self.body)

    def test_timeout_opens_storyteller_pick_when_target_exists(self) -> None:
        gate = self.body.index("if (!BOTC_DeathChoiceHasTarget(q))")
        branch = self.body[gate:]
        self.assertIn("BOTC_DeathChoiceEnd(q);", branch)
        self.assertIn("return;", branch)
        after = self.body[self.body.index("g_dcSt[q] = true;"):]
        self.assertIn("BOTC_DeathChoiceStOpenNext();", after)

    def test_timeout_without_target_just_ends(self) -> None:
        gate = self.body.index("if (!BOTC_DeathChoiceHasTarget(q))")
        self.assertLess(gate, self.body.index("g_dcSt[q] = true;"))
        self.assertIn("没有可选的存活玩家", self.body[gate:])


class DeathChoiceEndTests(unittest.TestCase):
    """BOTC_DeathChoiceEnd：清状态；暴乱待续链的座位收尾后要接回 3 秒倒数。"""

    def harness(self, riot_seat: int):
        scope = {
            "g_dcOn": Array(14, "g_dcOn"),
            "g_dcSt": Array(14, "g_dcSt"),
            "g_dcRole": Array(14, "g_dcRole"),
            "g_dcSec": Array(14, "g_dcSec"),
            "g_dcCog": Array(14, "g_dcCog"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_dcRiotSeat": riot_seat,
            "g_klutzWaitSeat": 5,
            "g_dcStSeat": 0,
            "q": 5,
        }
        scope["g_dcOn"].set(5, True)
        scope["g_dcSt"].set(5, True)
        scope["g_dcRole"].set(5, 63)
        scope["g_dcSec"].set(5, 2)
        resumed = []
        funcs = {"BOTC_RiotResumeAfterChoice": lambda seat: resumed.append(seat)}
        return scope, funcs, resumed

    def test_clears_state(self) -> None:
        scope, funcs, resumed = self.harness(0)
        run_function_body(_Source.body("BOTC_DeathChoiceEnd"), scope, funcs)
        self.assertFalse(scope["g_dcOn"].get(5))
        self.assertFalse(scope["g_dcSt"].get(5))
        self.assertEqual(scope["g_dcRole"].get(5), 0)
        self.assertEqual(scope["g_dcSec"].get(5), 0)
        self.assertEqual(scope["g_klutzWaitSeat"], 0)
        self.assertEqual(resumed, [])

    def test_riot_death_resumes_nomination_countdown(self) -> None:
        scope, funcs, resumed = self.harness(5)
        run_function_body(_Source.body("BOTC_DeathChoiceEnd"), scope, funcs)
        self.assertEqual(scope["g_dcRiotSeat"], 0)
        self.assertEqual(resumed, [5])


class DeathChoiceWiringTests(unittest.TestCase):
    """流程接线：中毒 / 醉酒不跳过弹窗、超时转说书人、暴乱接回 3 秒、重置点齐全。"""

    def test_checks_open_panel_without_ability_works_gate(self) -> None:
        for name, role in (("BOTC_MoonChildCheck", 36), ("BOTC_KlutzCheck", 63)):
            with self.subTest(name=name):
                body = _Source.body(name, raw=True)
                self.assertIn(f"BOTC_DeathChoiceStart(q, {role}, srcRole, false);", body)
                self.assertIn(f"BOTC_HasAbility(q, {role})", body)
                self.assertNotIn(f"BOTC_AbilityWorks(q, {role})", body)

    def test_poisoned_choice_is_invalid_but_flow_ends(self) -> None:
        for name, role in (("BOTC_MoonChildDeclare", 36), ("BOTC_KlutzPick", 63)):
            with self.subTest(name=name):
                body = _Source.body(name, raw=True)
                gate = body.index(f"BOTC_AbilityWorks(p, {role})")
                self.assertIn("本次公开选择无效", body[gate:])
                self.assertIn("BOTC_DeathChoiceEnd(p);", body[gate:])

    def test_tick_is_hooked(self) -> None:
        body = _Source.body("BOTC_Tick_Func", raw=True)
        self.assertIn("BOTC_DeathChoiceTick();", body)

    def test_timeout_goes_to_storyteller(self) -> None:
        body = _Source.body("BOTC_DeathChoiceTimeout", raw=True)
        self.assertIn("BOTC_DeathChoiceClosePanel(q);", body)
        self.assertIn("g_dcSt[q] = true;", body)
        self.assertIn("BOTC_DeathChoiceStOpenNext();", body)

    def test_storyteller_confirm_is_intercepted_before_role_lookup(self) -> None:
        body = _Source.body("BOTC_SkillConfirmCore", raw=True)
        gate = body.index("if (g_dcStSeat >= 2 && p == 1)")
        self.assertIn("BOTC_DeathChoiceStConfirm(g_skillT1[1]);", body[gate:])
        self.assertLess(gate, body.index("r = BOTC_ActRoleOf(p);"))

    def test_targets_of_gives_teller_one_slot(self) -> None:
        body = _Source.body("BOTC_TargetsOf", raw=True)
        gate = body.index("if (p == 1 && g_dcStSeat >= 2)")
        self.assertIn("return 1;", body[gate:])

    def test_riot_nomination_defers_until_choice_ends(self) -> None:
        body = _Source.body("BOTC_RiotNom", raw=True)
        death = body.index("BOTC_DeathToggle(q, 2, 0, 181);")
        defer = body.index("if (g_dcOn[q] || g_dcSt[q])", death)
        prompt = body.index("BOTC_RiotPrompt(q);", defer)
        self.assertLess(defer, prompt)
        self.assertIn("g_dcRiotSeat = q;", body[defer:prompt])
        end = _Source.body("BOTC_DeathChoiceEnd", raw=True)
        self.assertIn("BOTC_RiotResumeAfterChoice(q);", end)
        resume = _Source.body("BOTC_RiotResumeAfterChoice", raw=True)
        self.assertIn("BOTC_RiotPrompt(seat);", resume)

    def test_reset_points(self) -> None:
        for name in ("BOTC_ResetGameVars", "BOTC_DawnResolveCore", "BOTC_NightGo"):
            with self.subTest(name=name):
                self.assertIn("BOTC_DeathChoiceResetAll();", _Source.body(name, raw=True))

    def test_seat_swap_moves_choice_state(self) -> None:
        body = _Source.body("BOTC_SwapPerSeatRuntime", raw=True)
        for arr in ("g_dcOn", "g_dcSt", "g_dcRole", "g_dcSec"):
            self.assertIn(f"{arr}[x] = {arr}[y]", body)
        self.assertIn("g_dcStSeat = y;", body)
        self.assertIn("g_dcRiotSeat = y;", body)


if __name__ == "__main__":
    unittest.main()
