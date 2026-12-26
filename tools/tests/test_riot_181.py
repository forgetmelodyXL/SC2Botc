"""181 暴乱（Riot）第三天提名链的单测。

覆盖口径（2026-12-18 规则核对）：
    · 第三天【进入提名环节】那一刻，只让存活爪牙变成暴乱（不再提前到第三夜结束 / 黎明）；
    · 第三天提名链：被提名者立即死亡，并在 3 秒内再次提名；
    · 弄臣 / 茶艺师被提名时不会死亡，但仍然必须再次提名；
    · 超时由说书人点座位代提名；自提名只在第一次提名（还没被提名过）时允许；
    · 无可提名对象 / 所有暴乱死亡 / 第三天入夜边界；
    · <=172 / <=174 的旧角色索引守卫不能把 181 误判成「非恶魔」。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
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
    """按函数定义取原始函数体（跳过原型声明），保留字符串和注释。"""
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


def role_team(r: int) -> int:
    """只覆盖测试用到的 181 / 180 / 普通恶魔。"""
    if r == 181:
        return 3
    if r == 180:
        return 2
    if 41 <= r <= 50:
        return 3
    if 31 <= r <= 40:
        return 2
    if 21 <= r <= 30:
        return 1
    return 0


class _Scope:
    """给目标校验 / 判胜 / 能力查询函数提供最小全局状态。"""

    def __init__(self, dead=(), targeted=(), on=None) -> None:
        self.dead = set(dead)
        self.scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_nomTargeted": Array(14, "g_nomTargeted"),
            "g_seatList": Array(14, "g_seatList"),
            "g_seatN": 0,
            "g_lmOn": False,
            "g_lmSeat": 0,
        }
        for q in (range(2, 14) if on is None else on):
            self.scope["g_seatOn"].set(q, True)
        for q in targeted:
            self.scope["g_nomTargeted"].set(q, True)


class RiotTargetTests(unittest.TestCase):
    """BOTC_RiotTargetOk / BOTC_RiotHasTarget 的真实函数体。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        # 执行体必须用去注释版本，否则 galaxy_lite 会把 // 注释当成语法错误。
        cls.target_body = function_body(cls.clean, cls.clean, "BOTC_RiotTargetOk")
        cls.has_body = function_body(cls.clean, cls.clean, "BOTC_RiotHasTarget")

    def harness(self, dead=(), targeted=(), on=None):
        s = _Scope(dead=dead, targeted=targeted, on=on)
        funcs = {"BOTC_SeatDead": lambda q: q in s.dead}
        return s, funcs

    def target_ok(self, harness, f: int, t: int):
        s, funcs = harness
        scope = dict(s.scope)
        scope["from"] = f
        scope["to"] = t
        return run_function_body(self.target_body, scope, funcs)

    def has_target(self, harness, f: int):
        s, funcs = harness
        scope = dict(s.scope)
        scope["from"] = f
        funcs = dict(funcs)
        funcs["BOTC_RiotTargetOk"] = lambda a, b: self.target_ok(harness, a, b)
        return run_function_body(self.has_body, scope, funcs)

    def test_living_untargeted_player_is_legal(self) -> None:
        self.assertTrue(self.target_ok(self.harness(), 2, 5))

    def test_dead_player_is_not_legal(self) -> None:
        self.assertFalse(self.target_ok(self.harness(dead=(5,)), 2, 5))

    def test_already_targeted_player_is_not_legal(self) -> None:
        self.assertFalse(self.target_ok(self.harness(targeted=(5,)), 2, 5))

    def test_off_seat_or_teller_is_not_legal(self) -> None:
        self.assertFalse(self.target_ok(self.harness(), 2, 1))
        self.assertFalse(self.target_ok(self.harness(), 2, 14))

    def test_self_nomination_allowed_only_before_being_targeted(self) -> None:
        # 第一次提名：提名者还活着且今天没被提名过 → 可以自提名。
        self.assertTrue(self.target_ok(self.harness(), 5, 5))
        # 被提名过之后（已经死亡 / 今天已被提名）→ 不能借自提名绕过。
        self.assertFalse(self.target_ok(self.harness(targeted=(5,)), 5, 5))
        self.assertFalse(self.target_ok(self.harness(dead=(5,)), 5, 5))

    def test_no_eligible_target_when_everyone_is_dead_or_targeted(self) -> None:
        h = self.harness(dead=(2, 3, 4), targeted=(5, 6, 7, 8, 9, 10, 11, 12, 13))
        self.assertFalse(self.has_target(h, 2))

    def test_has_target_finds_first_legal_player(self) -> None:
        h = self.harness(dead=(2, 3, 4), targeted=(6, 7))
        self.assertTrue(self.has_target(h, 5))


class RiotGuardTests(unittest.TestCase):
    """<=172 / <=174 守卫修复后的真实判胜 / 能力查询行为。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        # 行为用例执行去注释版本；结构断言类另用原始正文。
        return function_body(self.clean, self.clean, name)

    def test_is_demon_seat_counts_181(self) -> None:
        body = self.body("BOTC_IsDemonSeat")
        scope = {"q": 5, "g_lmOn": False, "g_lmSeat": 0}
        funcs = {
            "BOTC_SeatTrueRole": lambda q: 181,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RoleTeam": role_team,
        }
        self.assertTrue(run_function_body(body, scope, funcs))

    def test_is_demon_seat_still_handles_normal_and_non_demons(self) -> None:
        body = self.body("BOTC_IsDemonSeat")
        for role, expected in ((41, True), (180, False), (181, True)):
            scope = {"q": 5, "g_lmOn": False, "g_lmSeat": 0}
            funcs = {
                "BOTC_SeatTrueRole": lambda q, r=role: r,
                "BOTC_RoleIsCustom": lambda r: False,
                "BOTC_RoleTeam": role_team,
            }
            self.assertEqual(run_function_body(body, scope, funcs), expected, role)

    def test_good_win_now_does_not_treat_181_as_no_demon(self) -> None:
        body = self.body("BOTC_GoodWinNow")
        scope = {
            "g_lmOn": False,
            "g_lmSeat": 0,
            "g_seatN": 2,
            "g_seatList": Array(14, "g_seatList"),
        }
        scope["g_seatList"].set(0, 5)
        scope["g_seatList"].set(1, 6)
        funcs = {
            "BOTC_SummonerWaiting": lambda: False,
            "BOTC_BuildSeatList": lambda: None,
            "BOTC_SettledDead": lambda q: q == 6,
            "BOTC_SeatTrueRole": lambda q: 181 if q == 5 else 0,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RoleTeam": role_team,
        }
        self.assertFalse(run_function_body(body, scope, funcs))

    def test_good_win_now_true_when_only_181_is_dead(self) -> None:
        body = self.body("BOTC_GoodWinNow")
        scope = {
            "g_lmOn": False,
            "g_lmSeat": 0,
            "g_seatN": 2,
            "g_seatList": Array(14, "g_seatList"),
        }
        scope["g_seatList"].set(0, 5)
        scope["g_seatList"].set(1, 6)
        funcs = {
            "BOTC_SummonerWaiting": lambda: False,
            "BOTC_BuildSeatList": lambda: None,
            "BOTC_SettledDead": lambda q: q == 5,
            "BOTC_SeatTrueRole": lambda q: 181 if q == 5 else 0,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RoleTeam": role_team,
        }
        self.assertTrue(run_function_body(body, scope, funcs))

    def test_ability_seat_accepts_181(self) -> None:
        body = self.body("BOTC_AbilitySeat")
        scope = {"role": 181, "g_seatOn": Array(14, "g_seatOn")}
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
        funcs = {"BOTC_AbilityWorks": lambda q, role: q == 5}
        self.assertEqual(run_function_body(body, scope, funcs), 5)

    def test_ability_seat_rejects_182(self) -> None:
        body = self.body("BOTC_AbilitySeat")
        scope = {"role": 182, "g_seatOn": Array(14, "g_seatOn")}
        funcs = {"BOTC_AbilityWorks": lambda q, role: True}
        self.assertEqual(run_function_body(body, scope, funcs), 0)


class RiotStructureTests(unittest.TestCase):
    """流程接线 / 时点 / 3 秒 / 代提名 / 第四天边界的结构断言。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def test_transform_runs_when_nomination_phase_opens(self) -> None:
        # 官方口径：爪牙在第三天的「提名阶段开始时」变成暴乱，不再在第三夜结束 / 黎明变身。
        nom_open = self.body("BOTC_NomOpen")
        self.assertIn("BOTC_RiotDayBegin();", nom_open)
        self.assertLess(nom_open.index("if (g_gameOver)"), nom_open.index("BOTC_RiotDayBegin();"))
        night = self.body("BOTC_NightGo")
        self.assertNotIn("BOTC_RiotDayBegin();", night)
        self.assertNotIn("BOTC_RiotDawnCheck();", night)

    def test_transform_only_on_day_three_and_living_minions(self) -> None:
        body = self.body("BOTC_RiotDayBegin")
        # 从第三天起算（g_dayNum < 3 直接返回）；顺延后的生效日可以是第四天或更晚。
        self.assertIn("g_dayNum < 3", body)
        self.assertIn("BOTC_RiotInPlay()", body)
        self.assertIn("BOTC_SeatDead(q)", body)
        self.assertIn("BOTC_RoleTeam(r) != 2", body)
        self.assertIn("BOTC_SetSeatRole(g_teller, q, 181)", body)
        self.assertIn("BOTC_ChangeRoleMsg(q, 181)", body)

    def test_nomination_chain_skips_speech_and_vote(self) -> None:
        body = self.body("BOTC_NomPick")
        gate = body.index("if (g_riotDay && !g_gameOver)")
        call = body.index("BOTC_RiotNom(p, q, force);", gate)
        self.assertLess(gate, call)
        # 普通发言 / 投票路径仍在 divert 之后，非暴乱日不受影响。
        self.assertGreater(body.index("BOTC_PhaseSet(3);", call), call)

    def test_riot_nomination_kills_then_prompts(self) -> None:
        body = self.body("BOTC_RiotNom")
        # 弄臣 / 茶艺师免死必须先于通用死亡链判定，否则免死会被红叉覆盖。
        self.assertIn('BOTC_DeathBlocker(q, 2, 0, false)', body)
        self.assertIn("BOTC_FoolSave(q)", body)
        self.assertIn("不会死亡（茶艺师）", body)
        self.assertLess(body.index("BOTC_DeathBlocker(q, 2, 0, false)"), body.index("BOTC_DeathToggle(q, 2, 0, 181)"))
        self.assertIn("BOTC_DeathToggle(q, 2, 0, 181)", body)
        self.assertIn("g_nomTargeted[q] = true", body)
        self.assertIn("BOTC_RiotLivingCount() <= 0", body)
        self.assertIn("BOTC_RiotHasTarget(q)", body)
        self.assertIn("BOTC_RiotPrompt(q)", body)

    def test_blocked_nominee_still_must_nominate(self) -> None:
        # 被弄臣 / 茶艺师挡下（或维齐尔等白天免死）时不死亡，但流程仍然打开 3 秒窗口。
        body = self.body("BOTC_RiotNom")
        self.assertIn("被提名了，但并没有死亡；他仍然必须在 3 秒内再次提名", body)
        self.assertGreater(body.index("BOTC_RiotPrompt(q)"), body.index("被提名了，但并没有死亡"))
        prompt = self.body("BOTC_RiotPromptStart")
        self.assertIn("你已被提名：请在 3 秒内点一名存活玩家再次提名", prompt)

    def test_three_second_countdown_and_timeout(self) -> None:
        prompt = self.body("BOTC_RiotPromptStart")
        self.assertIn("g_riotSec = 3", prompt)
        self.assertIn("g_riotTick = 2", prompt)
        self.assertIn('BOTC_BigNoticeC("3"', prompt)
        tick = self.body("BOTC_RiotTick")
        self.assertIn("g_riotSec = g_riotSec - 1", tick)
        self.assertIn("BOTC_RiotTimeout()", tick)
        timeout = self.body("BOTC_RiotTimeout")
        self.assertIn("g_riotStPick = true", timeout)
        self.assertIn("BOTC_RiotHasTarget(g_riotWait)", timeout)
        self.assertNotIn("RandomInt", timeout)

    def test_teller_pick_uses_seat_click_and_real_nomination(self) -> None:
        click = self.body("BOTC_ClickDo")
        self.assertIn("if (g_riotStPick && p == g_teller)", click)
        self.assertIn("BOTC_RiotStPick(q)", click)
        pick = self.body("BOTC_RiotStPick")
        self.assertIn("BOTC_RiotTargetOk(g_riotWait, seat)", pick)
        self.assertIn("BOTC_RiotNom(g_riotWait, seat, true)", pick)

    def test_chain_end_wins_and_day_four_boundary(self) -> None:
        end = self.body("BOTC_RiotChainEnd")
        self.assertIn("BOTC_RiotLivingCount() <= 0", end)
        self.assertIn("BOTC_ShowWin(0", end)
        self.assertIn("BOTC_ShowWin(1", end)
        dusk = self.body("BOTC_RiotDuskCheck")
        self.assertIn("BOTC_RiotLivingCount() > 0", dusk)
        self.assertIn("BOTC_ShowWin(1", dusk)
        night = self.body("BOTC_NightGo")
        self.assertIn("BOTC_RiotDuskCheck();", night)
        self.assertLess(night.index("BOTC_RiotDuskCheck();"), night.index("g_isNight = true;"))

    def test_no_premature_close_while_chain_is_active(self) -> None:
        body = self.body("BOTC_NomCloseEx")
        self.assertIn("if (g_riotOn && !g_gameOver)", body)

    def test_chain_state_is_reset_by_nomination_reset(self) -> None:
        body = self.body("BOTC_NomReset")
        self.assertIn("BOTC_RiotReset();", body)
        reset = self.body("BOTC_RiotReset")
        self.assertIn("g_riotDay = false", reset)
        self.assertIn("g_riotOn = false", reset)
        self.assertIn("g_riotStPick = false", reset)

    def test_no_free_timer_night_prompt_on_riot_day(self) -> None:
        body = self.body("BOTC_NomFreeFunc")
        gate = body.index("if (g_riotDay && !g_gameOver)")
        self.assertIn("强制玩家发起提名", body[gate:])
        self.assertIn("return true;", body[gate:])

    def test_manual_validation_entry_points(self) -> None:
        # 2026-12-22：所有选角入口（身份标记 / 赋予能力 / token）都只列当前剧本角色，
        # 181 不再有任何手工注入面板的入口；剧本真的含 181 时由 g_boardRole 正常带出。
        # 2026-12-26：【赋予能力】新增【全部角色】分类面板后，181 这类不进普通板池的内置角色
        #   改由 BOTC_GrantRolePickable() 统一放行（内置、非占位、非传奇 / 奇遇），不再写死 182。
        self.assertNotIn("BOTC_GridAddRiotManual", self.text)
        grant = self.body("BOTC_GrantApply")
        self.assertIn("BOTC_GrantRolePickable(g_grantRoleSel - 1)", grant)


class RiotGuardSourceTests(unittest.TestCase):
    """源码里的旧索引守卫必须改成 181（静态锁）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def test_check_win_counts_181(self) -> None:
        body = self.body("BOTC_CheckWin")
        self.assertIn("r <= 181", body)
        self.assertNotIn("r <= 172", body)
        self.assertNotIn("r <= 174", body)

    def test_good_win_now_counts_181(self) -> None:
        body = self.body("BOTC_GoodWinNow")
        self.assertIn("r <= 181", body)
        self.assertNotIn("r <= 172", body)

    def test_is_demon_seat_counts_181(self) -> None:
        body = self.body("BOTC_IsDemonSeat")
        self.assertIn("r <= 181", body)
        self.assertNotIn("r <= 172", body)

    def test_ability_seat_accepts_181(self) -> None:
        body = self.body("BOTC_AbilitySeat")
        self.assertIn("role > 181", body)
        self.assertNotIn("role > 174", body)

    def test_seat_role_str_shows_181_name(self) -> None:
        body = self.body("BOTC_SeatRoleStr")
        self.assertIn("r > 181", body)
        self.assertNotIn("r > 174", body)

    def test_demon_gone_check_counts_181_and_skips_succession(self) -> None:
        body = self.body("BOTC_DemonGoneCheck")
        self.assertIn("r <= 181", body)
        self.assertIn("if (g_riotDay)", body)
        self.assertNotIn("r <= 172", body)


class RiotJinxBehaviorTests(unittest.TestCase):
    """相克机制的真实函数体：启用条件、夜间选人、提名即处决、祖母、戏子（改）互斥。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.clean, self.clean, name)

    def test_jinx_target_on_only_when_jinx_role_in_play(self) -> None:
        body = self.body("BOTC_RiotJinxTargetOn")
        abilities = {(5, 80)}
        scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_riotJinxLost": Array(14, "g_riotJinxLost"),
        }
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
        funcs = {
            "BOTC_HasAbility": lambda q, r: (q, r) in abilities,
            "BOTC_SeatDead": lambda q: False,
        }
        self.assertTrue(run_function_body(body, dict(scope), funcs))
        # 失去能力后不再启用。
        scope["g_riotJinxLost"].set(5, True)
        self.assertFalse(run_function_body(body, dict(scope), funcs))
        # 狸猫（170）不再启用位次 14 的四人步骤；它走独立夜序步骤。
        abilities = {(6, 170)}
        self.assertFalse(run_function_body(body, dict(scope), funcs))
        # 只有普通角色 → 维持 181 不进夜序。
        abilities = {(7, 11)}
        self.assertFalse(run_function_body(body, dict(scope), funcs))

    def test_tanuki_night_on_needs_living_tanuki_and_riot(self) -> None:
        body = self.body("BOTC_RiotTanukiNightOn")
        scope = {
            "g_nightNum": 2,
            "g_seatOn": Array(14, "g_seatOn"),
        }
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
        dead = set()
        funcs = {
            "BOTC_RiotLivingSeat": lambda: 5,
            "BOTC_SeatDead": lambda q: q in dead,
            "BOTC_HasAbility": lambda q, r: q == 6 and r == 170,
        }
        self.assertTrue(run_function_body(body, dict(scope), funcs))
        scope["g_nightNum"] = 1
        self.assertFalse(run_function_body(body, dict(scope), funcs))
        scope["g_nightNum"] = 2
        dead = {6}
        self.assertFalse(run_function_body(body, dict(scope), funcs))
        dead = set()
        funcs["BOTC_RiotLivingSeat"] = lambda: 0
        self.assertFalse(run_function_body(body, dict(scope), funcs))

    def test_jinx_night_on_needs_living_true_riot(self) -> None:
        body = self.body("BOTC_RiotJinxNightOn")
        scope = {"g_seatOn": Array(14, "g_seatOn")}
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
        dead = set()
        funcs = {
            "BOTC_RiotJinxTargetOn": lambda: True,
            "BOTC_RiotLivingSeat": lambda: 0 if 5 in dead else 5,
        }
        self.assertTrue(run_function_body(body, dict(scope), funcs))
        dead = {5}
        self.assertFalse(run_function_body(body, dict(scope), funcs))
        dead = set()
        funcs["BOTC_RiotJinxTargetOn"] = lambda: False
        self.assertFalse(run_function_body(body, dict(scope), funcs))

    def test_special_sync_enables_and_disables_night_action(self) -> None:
        body = self.body("BOTC_RiotSpecialSync")
        scope = {
            "g_roleTargets": Array(1001, "g_roleTargets"),
            "g_roleAct": Array(1001, "g_roleAct"),
        }
        funcs = {
            "BOTC_RiotJinxNightOn": lambda: True,
            "BOTC_RiotTanukiNightOn": lambda: False,
        }
        run_function_body(body, scope, funcs)
        self.assertEqual(scope["g_roleTargets"].get(181), 1)
        self.assertEqual(scope["g_roleAct"].get(181), 2)
        # 只有狸猫在角色列表 → 也要启用夜间技能面板（独立步骤由自动唤醒安排）。
        funcs = {
            "BOTC_RiotJinxNightOn": lambda: False,
            "BOTC_RiotTanukiNightOn": lambda: True,
        }
        run_function_body(body, scope, funcs)
        self.assertEqual(scope["g_roleTargets"].get(181), 1)
        self.assertEqual(scope["g_roleAct"].get(181), 2)
        funcs = {
            "BOTC_RiotJinxNightOn": lambda: False,
            "BOTC_RiotTanukiNightOn": lambda: False,
        }
        run_function_body(body, scope, funcs)
        self.assertEqual(scope["g_roleTargets"].get(181), 0)
        self.assertEqual(scope["g_roleAct"].get(181), 0)

    def test_nomination_jinx_conditions_and_win_side(self) -> None:
        # 这些函数带公聊 / 私聊文本，galaxy_lite 不执行字符串参数；用结构断言锁定每条相克。
        body = self.body("BOTC_RiotNominationJinx")
        self.assertIn("BOTC_HasAbility(p, 181)", body)
        self.assertIn("heshang >= 2", body)
        self.assertIn("BOTC_HasAbility(q, 11)", body)                 # 士兵
        self.assertIn("g_monkNight == g_dayNum && g_monkA == q", body)  # 僧侣
        self.assertIn("g_innNight == g_dayNum", body)                 # 旅店老板
        self.assertIn("g_exoJinxNight == g_dayNum", body)             # 驱魔人
        self.assertEqual(body.count("BOTC_ShowWin(0"), 5)     # 和尚 / 士兵 / 僧侣 / 旅店老板 / 驱魔人
        self.assertNotIn("BOTC_ShowWin(1", body)                      # 善良胜出口只在这里
        grand = self.body("BOTC_RiotGrandchildJinx")
        self.assertIn("+ 30]", grand)
        self.assertIn("BOTC_RiotInPlay()", grand)
        self.assertIn("BOTC_ShowWin(1", grand)

    def test_grandchild_jinx_requires_token_and_riot_in_play(self) -> None:
        # 只做结构断言：函数带聊天文本，galaxy_lite 不能执行。
        grand = self.body("BOTC_RiotGrandchildJinx")
        self.assertIn("q < 2 || q > 13", grand)
        self.assertIn("BOTC_RiotInPlay()", grand)
        self.assertIn("BOTC_ShowWin(1", grand)

    def test_actor_jinx_role_includes_riot(self) -> None:
        body = self.body("BOTC_ActorJinxRole")
        self.assertTrue(run_function_body(body, {"r": 181}, {}))

    def test_no_other_of_riot_uses_conditional_position(self) -> None:
        body = self.body("BOTC_NoOtherOf")
        scope = {
            "r": 181,
            "g_noAllOther": Array(1001, "g_noAllOther"),
        }
        funcs = {
            "BOTC_RoleIdValid": lambda r: True,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RiotJinxNightOn": lambda: True,
        }
        self.assertEqual(run_function_body(body, scope, funcs), 14)
        funcs = {
            "BOTC_RoleIdValid": lambda r: True,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RiotJinxNightOn": lambda: False,
        }
        self.assertEqual(run_function_body(body, scope, funcs), 0)


class RiotJinxStructureTests(unittest.TestCase):
    """相克接线 / 夜序限定 / 说书人裁定入口的结构断言。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def test_night_action_only_enabled_by_jinx_roles(self) -> None:
        sync = self.body("BOTC_RiotSpecialSync")
        self.assertIn("g_roleTargets[181] = 0", sync)
        self.assertIn("g_roleAct[181] = 0", sync)
        self.assertIn("g_roleTargets[181] = 1", sync)
        self.assertIn("g_roleAct[181] = 2", sync)
        self.assertIn("BOTC_RiotJinxNightOn()", sync)
        self.assertIn("BOTC_RiotTanukiNightOn()", sync)
        target = self.body("BOTC_RiotJinxTargetOn")
        for role in ("8", "59", "80", "131"):
            self.assertIn(f"BOTC_HasAbility(i, {role})", target)
        self.assertNotIn("BOTC_HasAbility(i, 170)", target)
        tanuki = self.body("BOTC_RiotTanukiNightOn")
        self.assertIn("BOTC_HasAbility(i, 170)", tanuki)
        self.assertIn("g_nightNum < 2", tanuki)
        no_other = self.body("BOTC_NoOtherOf")
        self.assertIn("r == 181 && BOTC_RiotJinxNightOn()", no_other)
        self.assertIn("return 14;", no_other)

    def test_tanuki_has_independent_night_step_after_20(self) -> None:
        wake = self.body("BOTC_AutoWakeNext")
        self.assertIn("g_riotTanukiNight != g_nightNum", wake)
        self.assertIn("BOTC_RiotTanukiNightOn()", wake)
        self.assertIn("BOTC_NightOrder(170)", wake)
        self.assertIn("(riotTanukiOrd * 100) + 7", wake)
        self.assertIn("g_riotTanukiActing[best] = true", wake)
        self.assertIn("g_riotTanukiNight = g_nightNum", wake)
        # 既有的位次 14 步骤不能被挪走：NoOtherOf 仍返回 14。
        no_other = self.body("BOTC_NoOtherOf")
        self.assertIn("return 14;", no_other)
        confirm = self.body("BOTC_SkillConfirmCore")
        gate = confirm.index("if (r == 181)")
        self.assertIn("g_riotTanukiActing[p]", confirm[gate:])
        self.assertIn("BOTC_LimaoSwap(i, t)", confirm[gate:])
        self.assertIn("BOTC_RiotSpecialSync()", confirm[gate:])

    def test_wake_chain_allows_181(self) -> None:
        wake = self.body("BOTC_WakeApply")
        self.assertIn("|| r == 181", wake)
        render = self.body("BOTC_SkillRender")
        self.assertIn("r != 181", render)

    def test_skill_confirm_selects_good_and_excludes_history(self) -> None:
        body = self.body("BOTC_SkillConfirmCore")
        gate = body.index("if (r == 181)")
        self.assertIn("BOTC_SeatAlign(t) != 0", body[gate:])
        self.assertIn("g_riotTargetNight[t] != g_nightNum", body[gate:])
        self.assertIn("g_riotTargetNight[t] = g_nightNum", body[gate:])
        self.assertIn("BOTC_RiotJinxTrigger(t)", body[gate:])
        self.assertIn("BOTC_LimaoSwap(i, t)", body[gate:])
        self.assertIn("BOTC_RoleInPlay(170)", body[gate:])

    def test_jinx_trigger_death_and_lost_ability(self) -> None:
        body = self.body("BOTC_RiotJinxTrigger")
        self.assertIn("BOTC_HasAbility(q, 131)", body)
        self.assertIn("BOTC_MarkDeathQuiet(q, 1, 1)", body)
        self.assertIn("BOTC_HasAbility(q, 8)", body)
        self.assertIn("g_riotJinxWake[q] = true", body)
        self.assertIn("BOTC_HasAbility(q, 59)", body)
        self.assertIn("BOTC_HasAbility(q, 80)", body)
        self.assertIn("g_riotJinxLost[q] = true", body)
        self.assertIn("g_sageViaRiot = q", body)
        self.assertIn("BOTC_SageOpen(q, false)", body)
        self.assertIn("BOTC_FarmerOpen(q, true)", body)

    def test_riot_nomination_runs_jinx_after_real_death(self) -> None:
        body = self.body("BOTC_RiotNom")
        death = body.index("BOTC_DeathToggle(q, 2, 0, 181)")
        jinx = body.index("BOTC_RiotNominationJinx(p, q, heshang)")
        grand = body.index("BOTC_RiotGrandchildJinx(q)")
        prompt = body.index("BOTC_RiotPrompt(q)")
        self.assertLess(death, jinx)
        self.assertLess(jinx, grand)
        self.assertLess(grand, prompt)
        # 和尚邻座必须在死亡前算出来。
        self.assertLess(body.index("BOTC_RiotHeshangBefore(p, q)"), death)
        # 免死挡下的不算「处决」。
        self.assertIn("!saved && (BOTC_PublicDead(q) || BOTC_SeatDead(q))", body)

    def test_klutz_window_sits_between_death_and_riot_prompt(self) -> None:
        # 【合并后口径】呆瓜 / 月之子不再走暴乱链专用的 3 秒窗口，而是统一死亡选择流程：
        #   被提名致死时死亡选择仍开着（g_dcOn / g_dcSt），BOTC_RiotNom 只记 g_dcRiotSeat 并 return，
        #   选择结束（本人确认 / 超时说书人代选）后由 BOTC_DeathChoiceEnd() 接回 3 秒提名倒数。
        body = self.body("BOTC_RiotNom")
        death = body.index("BOTC_DeathToggle(q, 2, 0, 181)")
        death_choice = body.index("if (g_dcOn[q] || g_dcSt[q]) {")
        prompt = body.index("BOTC_RiotPrompt(q)")
        self.assertLess(death, death_choice)
        self.assertLess(death_choice, prompt)
        self.assertIn("g_dcRiotSeat = q", body)
        self.assertNotIn("BOTC_RiotKlutzStart", body)
        # 死亡选择窗口按 srcRole 分流：暴乱致死 3 秒（6 拍），普通死亡 60 秒（120 拍）。
        start = self.body("BOTC_DeathChoiceStart")
        self.assertIn("BOTC_DeathChoiceTicks(srcRole)", start)
        ticks = self.body("BOTC_DeathChoiceTicks")
        self.assertIn("srcRole == 181", ticks)
        self.assertIn("return 6", ticks)
        self.assertIn("return 120", ticks)
        # 收尾必须接回暴乱提名倒数。
        end = self.body("BOTC_DeathChoiceEnd")
        self.assertIn("BOTC_RiotResumeAfterChoice(q)", end)
        resume = self.body("BOTC_RiotResumeAfterChoice")
        self.assertIn("BOTC_RiotPrompt(seat)", resume)
        self.assertIn("BOTC_RiotChainEnd()", resume)
        # 死亡公开时两条死亡选择入口都拿到 srcRole，才能分辨暴乱致死。
        for name in ("BOTC_KlutzCheck", "BOTC_MoonChildCheck"):
            check = self.body(name)
            self.assertIn("srcRole", check)
        self.assertIn("BOTC_KlutzCheck(q, srcRole)", self.body("BOTC_MarkDeath"))
        self.assertIn("BOTC_MoonChildCheck(q, srcRole)", self.body("BOTC_MarkDeath"))
        # 旧的暴乱专用呆瓜窗口必须删除干净。
        self.assertNotIn("g_riotKlutz", self.body("BOTC_RiotTick"))

    def test_mayor_can_stop_any_time_from_claim_panel(self) -> None:
        # 声称面板：活着的镇长在暴乱日随时能看到「停止暴乱提名链」。
        declare = self.body("BOTC_DeclareOpen")
        self.assertIn("g_riotDay", declare)
        self.assertIn('"停止暴乱提名链"', declare)
        self.assertIn("BOTC_DeclareGuessSlot(p, 50, 181", declare)
        self.assertIn("BOTC_HasAbility(BOTC_PosOf(p), 12)", declare)
        # 点击分发：mode 3 里 idx==181 走镇长停止，不再依赖「轮到他再次提名」。
        choose = self.body("BOTC_PickChoose")
        self.assertIn("idx == 181", choose)
        self.assertIn("BOTC_RiotMayorStopByPlayer(ob)", choose)
        entry = self.body("BOTC_RiotMayorStopByPlayer")
        self.assertIn("BOTC_HasAbility(seat, 12)", entry)
        self.assertIn("BOTC_RiotMayorStop(seat)", entry)
        # 停止后的胜负规则不变。
        stop = self.body("BOTC_RiotMayorStop")
        self.assertIn("BOTC_RiotLivingCount()", stop)
        self.assertIn("BOTC_ShowWin(0", stop)
        self.assertIn("BOTC_ShowWin(1", stop)
        # 旧的说书人裁定入口仍保留（镇长被提名时的便捷入口）。
        prompt = self.body("BOTC_RiotPrompt")
        self.assertIn("BOTC_RiotMayorAsk(seat)", prompt)
        self.assertIn("BOTC_JudgeAsk(33", self.body("BOTC_RiotMayorAsk"))

    def test_atheist_uses_real_vote_panel(self) -> None:
        atheist = self.body("BOTC_RiotNom")
        self.assertIn("BOTC_AtheistOn()", atheist)
        self.assertIn("BOTC_RiotAtheistAsk(p)", atheist)
        start = self.body("BOTC_RiotAtheistAsk")
        self.assertIn("g_riotVoteOn = true", start)
        self.assertIn("g_nomTo = 1", start)
        self.assertIn("g_vote[i] = 0", start)
        self.assertIn("TimerStart(g_tVote, 10.0", start)
        self.assertIn("BOTC_PhaseSet(5)", start)
        self.assertNotIn("BOTC_JudgeAsk(34", start)
        done = self.body("BOTC_VoteDone")
        self.assertIn("if (g_riotVoteOn)", done)
        self.assertIn("BOTC_RiotAtheistVoteDone()", done)
        tally = self.body("BOTC_RiotAtheistVoteDone")
        self.assertIn("g_vote[q] != 1", tally)
        self.assertIn("BOTC_ButlerVoteCounts(q)", tally)
        self.assertIn("need = (alive + 1) / 2", tally)
        self.assertIn("BOTC_ExecToggleAt(1, -1)", tally)
        self.assertIn("g_riotStPick = true", tally)
        self.assertIn("BOTC_PhaseSet(2)", tally)
        # 34 号说书人裁定已移除，不再用裁定代替投票。
        self.assertNotIn("kind == 34", self.body("BOTC_JudgeAnswer"))

    def test_king_and_execution_paths_include_riot(self) -> None:
        king = self.body("BOTC_KingConditionOK")
        self.assertIn("BOTC_RiotInPlay()", king)
        for name in ("BOTC_ExecApplyKillCore", "BOTC_ExecApplyKill"):
            body = self.body(name)
            if "BOTC_LeviathanGrandchildJinx(q)" in body:
                self.assertIn("BOTC_RiotGrandchildJinx(q)", body, name)

    def test_raven_and_farmer_lost_checks_include_riot(self) -> None:
        wake = self.body("BOTC_CanWakeAt")
        self.assertIn("g_riotJinxWake[q]", wake)
        self.assertIn("g_riotJinxLost[q]", wake)
        # 【2026-12-26 V4】农夫那一段（g_levJinxLost）已抽到 BOTC_DeathTokTail()，跟着搬过去一起查
        for name in ("BOTC_SyncDeathFromTokCore", "BOTC_MarkDeathRowTokCore", "BOTC_DeathTokTail"):
            body = self.body(name)
            if "g_levJinxLost[q]" in body:
                self.assertIn("!g_riotJinxLost[q]", body, name)
        confirm = self.body("BOTC_SkillConfirmCore")
        self.assertIn("g_riotJinxWake[p]", confirm)
        self.assertIn("g_riotJinxLost[p] = true", confirm)

    def test_riot_reset_clears_jinx_wait_states(self) -> None:
        reset = self.body("BOTC_RiotReset")
        for name in ("g_riotMayorSeat", "g_riotAtheistBy", "g_riotVoteOn"):
            self.assertIn(name, reset)
        # 呆瓜 / 月之子改用统一死亡选择流程后，g_riotKlutz* 已删除：
        # 倒计时状态由 BOTC_DeathChoiceResetAll() 统一清空，不再散落在暴乱重置里。
        for name in ("g_riotKlutz", "g_riotKlutzArmed", "g_riotKlutzSec", "g_riotKlutzTick"):
            self.assertNotIn(name, reset)
        dc_reset = self.body("BOTC_DeathChoiceResetAll")
        for name in ("g_dcOn[q]", "g_dcSt[q]", "g_dcSec[q]", "g_dcStSeat", "g_dcRiotSeat"):
            self.assertIn(name, dc_reset)
        # 夜间选人历史 / 失去能力 / 独立夜序夜号不能在这里清（要跨天保留）。
        self.assertNotIn("g_riotTargetNight", reset)
        self.assertNotIn("g_riotJinxLost", reset)
        self.assertNotIn("g_riotTanukiNight", reset)

    def test_actor_jinx_conflict_loops_include_181(self) -> None:
        body = self.body("BOTC_ActorJinxConflict")
        self.assertIn("j <= 181", body)
        pick = self.body("BOTC_ActorJinxPickConflict")
        self.assertIn("j <= 181", pick)
        used = self.body("BOTC_ActorJinxUsedConflict")
        self.assertIn("j <= 181", used)


class RiotPoisonDeferralTests(unittest.TestCase):
    """【中毒 / 醉酒顺延】暴乱当天能力无效 → 整条暴乱日顺延到之后第一个能力有效的白天。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.works_body = function_body(cls.clean, cls.clean, "BOTC_RiotWorksSeat")

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def works(self, roles: dict[int, int], dead=(), impaired=(), granted=()):
        scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_grantRoleBy": Array(14, "g_grantRoleBy"),
        }
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
            scope["g_grantRoleBy"].set(q, 182 if q in granted else 0)
        funcs = {
            "BOTC_SeatDead": lambda q: q in dead,
            "BOTC_SeatTrueRole": lambda q: roles.get(q, -1),
            "BOTC_AbilityWorks": lambda q, r: q not in impaired and r == 181,
        }
        return int(run_function_body(self.works_body, scope, funcs))

    def test_works_seat_returns_zero_when_impaired(self) -> None:
        # 中毒 / 醉酒（AbilityWorks 为假）→ 0：今天无效，整日顺延。
        self.assertEqual(self.works({"2": 181}, impaired=(2,)), 0)

    def test_works_seat_returns_live_riot(self) -> None:
        self.assertEqual(self.works({5: 181}), 5)

    def test_works_seat_skips_dead_and_granted_riot(self) -> None:
        # 死掉的暴乱不算；【赋予能力】给到的 181 同样算有效。
        self.assertEqual(self.works({5: 181, 7: 181}, dead=(5,)), 7)
        self.assertEqual(self.works({}, granted=(9,)), 9)

    def test_day_begin_defers_before_transform(self) -> None:
        body = self.body("BOTC_RiotDayBegin")
        # 从第三天起算，但不再写死「必须正好第三天」：顺延后的生效日可以是第四天或更晚。
        self.assertIn("g_dayNum < 3", body)
        self.assertNotIn("g_dayNum != 3", body)
        self.assertIn("BOTC_RiotWorksSeat() <= 0", body)
        works = body.index("BOTC_RiotWorksSeat() <= 0")
        flag = body.index("g_riotDay = true;")
        transform = body.index("BOTC_SetSeatRole(g_teller, q, 181);")
        # 顺序：能力有效判定 → 置 g_riotDay → 变身。
        self.assertLess(works, flag)
        self.assertLess(flag, transform)
        # 顺延：只写一次说书人提醒（g_riotDeferDay 防同日重复），然后直接 return。
        defer = body[works:flag]
        self.assertIn("g_riotDeferDay = g_dayNum;", defer)
        self.assertIn("return;", defer)
        self.assertIn("顺延到之后第一个暴乱能力有效的白天", defer)

    def test_deferral_keeps_normal_day_and_no_dusk_win(self) -> None:
        # 顺延日 g_riotDay 保持假：普通提名照常、入夜不结算邪恶胜。
        dusk = self.body("BOTC_RiotDuskCheck")
        self.assertIn("if (!g_riotDay || g_gameOver) {", dusk)
        pick = self.body("BOTC_NomPick")
        self.assertIn("g_riotDay", pick)
        # 重置点清掉顺延提醒标记。
        self.assertIn("g_riotDeferDay = 0;", self.body("BOTC_RiotReset"))

    def test_deferral_is_documented_in_spec(self) -> None:
        spec = (PROJECT_ROOT / "roles" / "role_181_riot.json").read_text(encoding="utf-8")
        self.assertIn("riot_poison_drunk_deferral", spec)
        self.assertIn("BOTC_RiotWorksSeat", spec)
        self.assertIn("g_riotDeferDay", spec)


class RiotNightPanelTests(unittest.TestCase):
    """夜序面板：只有当晚确实有暴乱的夜间动作时才显示 181 这一行（用户 2026-12-18）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def panel_row(self, col: int, pos: int, night: int, jinx: bool, tanuki: bool) -> bool:
        """执行真实函数体：BOTC_RiotPanelRowAt 的显示判定。"""
        scope = {"col": col, "pos": pos, "g_nightNum": night}
        funcs = {
            "BOTC_RiotJinxNightOn": lambda: jinx,
            "BOTC_RiotTanukiNightOn": lambda: tanuki,
            "BOTC_NoOtherOf": lambda r: 14 if r == 181 else (20 if r == 170 else 0),
        }
        return run_function_body(function_body(self.clean, self.clean, "BOTC_RiotPanelRowAt"), scope, funcs)

    def test_first_night_column_never_shows_riot(self) -> None:
        # 首夜没有暴乱的夜间动作（四人相克走其他夜晚列、狸猫步骤从第二夜起）。
        for pos in (1, 14, 20):
            self.assertFalse(self.panel_row(0, pos, 2, True, True), pos)

    def test_night_one_hides_riot_even_with_jinx(self) -> None:
        self.assertFalse(self.panel_row(1, 14, 1, True, True))

    def test_other_night_shows_row_at_jinx_position(self) -> None:
        self.assertTrue(self.panel_row(1, 14, 2, True, False))
        self.assertFalse(self.panel_row(1, 13, 2, True, False))
        self.assertFalse(self.panel_row(1, 14, 2, False, False))

    def test_other_night_shows_row_at_tanuki_position(self) -> None:
        self.assertTrue(self.panel_row(1, 20, 2, False, True))
        self.assertFalse(self.panel_row(1, 14, 2, False, True))
        self.assertFalse(self.panel_row(1, 20, 2, False, False))

    def test_invalid_positions_never_show(self) -> None:
        self.assertFalse(self.panel_row(1, 0, 2, True, True))
        self.assertFalse(self.panel_row(1, -1, 2, True, True))

    def test_renderer_adds_row_only_in_other_night_column(self) -> None:
        # 【2026-12-20 夜序改造】渲染改成「一侧一条合成序列」，181 仍然只在其他夜晚补行。
        render = self.body("BOTC_NightOrderRender")
        self.assertIn("riotBase = 14", render)
        self.assertIn("if (side == 1 && !riotDone && riotBase > 0)", render)
        self.assertIn("BOTC_NightOrderRow(p, 1, row - g_noShift[p], 181)", render)
        # 补行只在 side == 1 的分支里出现，首夜那一栏不会补 181
        self.assertIn("if (side == 0) {", render)
        self.assertEqual(render.count("BOTC_NightOrderRow(p, 1, row - g_noShift[p], 181)"), 2)

    def test_riot_stays_out_of_static_night_tables(self) -> None:
        # 181 仍不写进两张夜序表：面板显示完全由当晚动作决定。
        self.assertNotIn("g_noAllFirst[181]", self.clean)
        self.assertNotIn("g_noAllOther[181]", self.clean)
        self.assertIn("bool   BOTC_RiotPanelRowAt (int col, int pos);", self.text)


if __name__ == "__main__":
    unittest.main()
