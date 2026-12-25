"""召唤师（150）两处行为回归（2026-12-23）。

覆盖：
  1. 召唤判定：所选恶魔已经由某只存活恶魔占着 → 本次召唤无事发生（不改身份、不弹后续面板，
     只给说书人一条私聊）；死亡恶魔 / 别的恶魔角色不挡；
  2. 不在场时照常创造，且召唤成功后存活恶魔 ≥ 2 才进入「生死无常」；
  3. 生死无常不再要求麻脸巫婆在场，只看存活恶魔数；
  4. 麻脸巫婆与召唤师同夜共用一次判定、一轮面板（g_hagJudgeNight / g_hagNoDemonKill / g_hagPhase）；
  5. 首夜「发送不在场身份」面板：召唤师在场且无恶魔时接收对象改成召唤师，按钮文案按实际对象拼接；
  6. 无召唤师（或场上已有恶魔）时保持原来的「发送给所有恶魔」；
  7. 配板 / 发牌阶段不再播报召唤师「无初始恶魔」说明，胜负判断口径（`BOTC_SummonerWaiting()` /
     `BOTC_SummonerFail()` / `BOTC_CheckWin()`）保持不变。

行为用例在 galaxy_lite 里直接执行脚本真实函数体；接线用例做源码结构断言。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
TOKEN_SLOTS = 14 * 14 * 256
SUMMONER = 150
PUKKA = 44
ZOMBUUL = 43
SHABALOS = 45


def raw_source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(raw_source())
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
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    """只去注释，保留字符串字面量（galaxy_lite 支持字符串拼接）。"""
    out: list[str] = []
    index = 0
    in_string = False
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < len(text):
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "/":
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def function_body(name: str) -> str:
    """可执行函数体：保留字符串、去掉注释。"""
    start, end = function_span(name)
    return strip_comments(raw_source()[start:end])


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


def summon_scope(truth: dict[int, int], dead: set[int] | None = None, night: int = 3) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_seatOn": seat_on,
        "g_nightNum": night,
        "g_who": Array(14, "g_who"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_skillPicking": Array(14, "g_skillPicking"),
        "g_skillT1": Array(14, "g_skillT1"),
        "g_skillT2": Array(14, "g_skillT2"),
        "g_skillT3": Array(14, "g_skillT3"),
        "g_skillRoleSel": Array(14, "g_skillRoleSel"),
        "g_skillDlg": Array(14, "g_skillDlg"),
        "g_awake": Array(14, "g_awake"),
        "g_autoWoke": Array(14, "g_autoWoke"),
        "g_testWoke": Array(14, "g_testWoke"),
        "g_insertWake": Array(14, "g_insertWake"),
        "g_deathN": 0,
        "g_deathTok": Array(16, "g_deathTok"),
        "g_deadKind": Array(14, "g_deadKind"),
        "g_deadByDemon": Array(14, "g_deadByDemon"),
        "g_deadType": Array(14, "g_deadType"),
        "g_deadNightNum": Array(14, "g_deadNightNum"),
        "g_deadDay": Array(14, "g_deadDay"),
        "g_deadPending": Array(14, "g_deadPending"),
        "g_deadShown": Array(14, "g_deadShown"),
        "g_zombUsed": Array(14, "g_zombUsed"),
        "g_zombFake": Array(14, "g_zombFake"),
        "g_roleName": Array(1001, "g_roleName"),
        "g_summonerPending": True,
        "g_summonerDone": False,
        "_truth": truth,
        "_dead": set() if dead is None else dead,
    }


def summon_funcs(scope: dict, summoner_uses_real_guard: bool = True):
    truth: dict[int, int] = scope["_truth"]
    dead: set[int] = scope["_dead"]
    calls = {
        "pm": [],
        "notice": [],
        "notice_keep": [],
        "set_role": [],
        "dialogs": [],
        "judge": 0,
        "fail": 0,
    }

    def set_role(_ob, seat, role):
        truth[seat] = role
        calls["set_role"].append((seat, role))

    funcs = {
        "BOTC_SummonerCanUseRole": lambda role: role == PUKKA or role == ZOMBUUL or role == SHABALOS,
        "BOTC_AbilityWorks": lambda seat, role: role == SUMMONER,
        "BOTC_SeatDead": lambda seat: seat in dead,
        "BOTC_SeatTrueRole": lambda seat: truth.get(seat, -1),
        "BOTC_HolySoulBlocks": lambda seat: False,
        "BOTC_SetSeatRole": set_role,
        "BOTC_RoleIdValid": lambda role: 0 <= role <= 1000,
        "BOTC_RoleTeam": lambda role: 3,
        "BOTC_RoleInPlay": lambda role: False,
        "BOTC_RoleForTeamNotInPlay": lambda team: -1,
        "BOTC_NameStr": lambda seat: f"{seat}号",
        "BOTC_SeatPid": lambda seat: seat,
        "BOTC_SeatGroup": lambda seat: seat,
        "BOTC_Notice": lambda *args: calls["notice"].append(args),
        "BOTC_NoticeKeep": lambda *args: calls["notice_keep"].append(args),
        "BOTC_PmStore": lambda *args: calls["pm"].append(args),
        "BOTC_SummonerFail": lambda: calls.__setitem__("fail", calls["fail"] + 1),
        "BOTC_SummonerDeathJudge": lambda: calls.__setitem__("judge", calls["judge"] + 1),
        "BOTC_SummonerLmCheck": lambda target, role: False,
        "BOTC_LegionConvertAll": lambda: None,
        "BOTC_GrimRender": lambda *args: None,
        "BOTC_ChangeRoleMsg": lambda *args: None,
        "BOTC_SeatStateSync": lambda: None,
        "BOTC_MarionetteSeatAlign": lambda: None,
        "DialogSetVisible": lambda *args: calls["dialogs"].append(args),
    }
    if summoner_uses_real_guard:
        guard_body = function_body("BOTC_SummonerRoleOnField")

        def real_guard(role):
            return bool(run_function_body(guard_body, scope, funcs, ["role"], [role]))

        funcs["BOTC_SummonerRoleOnField"] = real_guard
    return funcs, calls


def run_summon(scope: dict, p: int = 3, target: int = 5, role: int = PUKKA):
    funcs, calls = summon_funcs(scope)
    run_function_body(
        function_body("BOTC_SummonerSummon"),
        scope,
        funcs,
        ["p", "target", "role"],
        [p, target, role],
    )
    return calls


class SummonerRoleOnFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_SummonerRoleOnField")

    def run_guard(self, role: int, truth: dict[int, int], dead: set[int] | None = None):
        scope = summon_scope(truth, dead)
        funcs = {
            "BOTC_RoleIdValid": lambda value: 0 <= value <= 1000,
            "BOTC_SeatDead": lambda seat: seat in scope["_dead"],
            "BOTC_SeatTrueRole": lambda seat: scope["_truth"].get(seat, -1),
        }
        return bool(run_function_body(self.body, scope, funcs, ["role"], [role]))

    def test_alive_same_demon_blocks(self) -> None:
        self.assertTrue(self.run_guard(PUKKA, {7: PUKKA}))

    def test_dead_same_demon_does_not_block(self) -> None:
        self.assertFalse(self.run_guard(PUKKA, {7: PUKKA}, dead={7}))

    def test_different_demon_role_does_not_block(self) -> None:
        self.assertFalse(self.run_guard(PUKKA, {7: SHABALOS}))

    def test_off_board_seat_does_not_block(self) -> None:
        scope = summon_scope({7: PUKKA})
        scope["g_seatOn"].set(7, False)
        funcs = {
            "BOTC_RoleIdValid": lambda value: 0 <= value <= 1000,
            "BOTC_SeatDead": lambda seat: False,
            "BOTC_SeatTrueRole": lambda seat: scope["_truth"].get(seat, -1),
        }
        self.assertFalse(bool(run_function_body(self.body, scope, funcs, ["role"], [PUKKA])))

    def test_invalid_role_is_never_in_play(self) -> None:
        self.assertFalse(self.run_guard(-1, {7: -1}))


class SummonerAliveDemonNTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_SummonerAliveDemonN")

    def run_count(self, truth: dict[int, int], dead: set[int] | None = None) -> int:
        scope = summon_scope(truth, dead)
        funcs = {
            "BOTC_SeatDead": lambda seat: seat in scope["_dead"],
            "BOTC_SeatTrueRole": lambda seat: scope["_truth"].get(seat, -1),
            "BOTC_RoleTeam": lambda role: 3 if role in (PUKKA, ZOMBUUL, SHABALOS) else 0,
        }
        return int(run_function_body(self.body, scope, funcs))

    def test_counts_only_living_demons(self) -> None:
        self.assertEqual(self.run_count({4: PUKKA, 7: SHABALOS, 9: 0}), 2)
        self.assertEqual(self.run_count({4: PUKKA, 7: SHABALOS}, dead={7}), 1)
        self.assertEqual(self.run_count({4: 0, 5: 1}), 0)


class SummonerSummonBehaviourTests(unittest.TestCase):
    def test_demon_already_in_play_has_no_side_effect(self) -> None:
        scope = summon_scope({7: PUKKA})
        calls = run_summon(scope, role=PUKKA)
        self.assertEqual(calls["set_role"], [])            # 身份没有写
        self.assertEqual(calls["dialogs"], [])             # 没有后续面板
        self.assertEqual(calls["judge"], 0)                # 没有进入生死无常
        self.assertEqual(len(calls["pm"]), 1)              # 只有一条说书人私聊
        self.assertIn("该恶魔已在场，本次召唤无效", calls["pm"][0][1])
        self.assertFalse(scope["g_summonerDone"])          # 召唤没有被消耗

    def test_dead_demon_with_same_role_is_replaced(self) -> None:
        scope = summon_scope({7: PUKKA}, dead={7})
        calls = run_summon(scope, role=PUKKA)
        self.assertEqual(calls["set_role"][0], (5, PUKKA))
        self.assertEqual(calls["judge"], 1)
        self.assertTrue(scope["g_summonerDone"])

    def test_new_demon_is_created_and_judged(self) -> None:
        scope = summon_scope({4: ZOMBUUL, 7: PUKKA})
        calls = run_summon(scope, target=9, role=SHABALOS)
        self.assertEqual(calls["set_role"][0], (9, SHABALOS))
        self.assertEqual(calls["judge"], 1)                # 存活恶魔 ≥ 2 → 交给生死无常判定
        self.assertTrue(scope["g_summonerDone"])
        self.assertTrue(any("变成邪恶的" in str(msg) for _, msg in calls["pm"]))

    def test_single_demon_still_routes_to_judge_helper(self) -> None:
        """存活恶魔数由 BOTC_SummonerDeathJudge 自己判，召唤这里不再重复写条件。"""
        scope = summon_scope({4: ZOMBUUL})
        calls = run_summon(scope, target=9, role=PUKKA)
        self.assertEqual(calls["judge"], 1)


class SummonerDeathJudgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_SummonerDeathJudge")

    def run_judge(self, alive: int, night: int = 3, armed: bool = False, phase: bool = False,
                  judged_night: int = 0):
        pm = _Recorder()
        scope = {
            "g_teller": TELLER,
            "g_nightNum": night,
            "g_hagNoDemonKill": armed,
            "g_hagPhase": phase,
            "g_hagJudgeNight": judged_night,
        }
        funcs = {
            "BOTC_SummonerAliveDemonN": lambda: alive,
            "BOTC_PmStore": pm,
        }
        run_function_body(self.body, scope, funcs)
        return scope, pm

    def test_single_demon_does_nothing(self) -> None:
        scope, pm = self.run_judge(1)
        self.assertFalse(scope["g_hagNoDemonKill"])
        self.assertEqual(pm.calls, [])

    def test_two_demons_arm_the_shared_flow_without_hag(self) -> None:
        scope, pm = self.run_judge(2)
        self.assertTrue(scope["g_hagNoDemonKill"])
        self.assertEqual(len(pm.calls), 1)
        self.assertIn("生死无常", pm.calls[0][1])

    def test_hag_already_armed_merges_into_one_round(self) -> None:
        scope, pm = self.run_judge(2, armed=True)
        self.assertTrue(scope["g_hagNoDemonKill"])
        self.assertEqual(len(pm.calls), 1)
        self.assertIn("只判定一次", pm.calls[0][1])

    def test_phase_running_is_not_reopened(self) -> None:
        scope, pm = self.run_judge(2, phase=True)
        self.assertEqual(len(pm.calls), 1)
        self.assertIn("不再重复弹窗", pm.calls[0][1])

    def test_same_night_already_judged_does_not_rearm(self) -> None:
        scope, pm = self.run_judge(2, night=3, judged_night=3)
        self.assertFalse(scope["g_hagNoDemonKill"])
        self.assertEqual(len(pm.calls), 1)
        self.assertIn("已经判定过一轮", pm.calls[0][1])

    def test_previous_night_judgement_does_not_block(self) -> None:
        scope, pm = self.run_judge(2, night=4, judged_night=3)
        self.assertTrue(scope["g_hagNoDemonKill"])
        self.assertEqual(len(pm.calls), 1)

    def test_hag_check_shares_the_same_guard(self) -> None:
        body = function_body("BOTC_HagDemonCheck")
        self.assertIn("g_hagJudgeNight == g_nightNum", body)
        self.assertLess(
            body.index("g_hagJudgeNight == g_nightNum"),
            body.index("g_hagNoDemonKill = true;"),
            "幂等守卫必须早于「重新武装生死无常」",
        )

    def test_phase1_marks_the_night_and_reset_clears_it(self) -> None:
        self.assertIn("g_hagJudgeNight = g_nightNum;", function_body("BOTC_HagPhase1Open"))
        self.assertIn("g_hagJudgeNight = 0;", function_body("BOTC_NightSkillReset"))


class SummonerSummonWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_SummonerSummon")

    def test_in_play_guard_runs_before_identity_write(self) -> None:
        self.assertIn("BOTC_SummonerRoleOnField(role)", self.body)
        self.assertLess(
            self.body.index("BOTC_SummonerRoleOnField(role)"),
            self.body.index("BOTC_SetSeatRole(g_teller, target, role);"),
            "「该恶魔已在场」必须早于身份写入",
        )
        self.assertIn("该恶魔已在场，本次召唤无效", self.body)

    def test_death_judge_replaces_hag_only_jinx_condition(self) -> None:
        self.assertIn("BOTC_SummonerDeathJudge();", self.body)
        self.assertNotIn("BOTC_RoleInPlay(120)", self.body)
        self.assertNotIn("BOTC_RoleInPlay(135)", self.body)
        self.assertNotIn("BOTC_RoleInPlay(67)", self.body)

    def test_judge_helper_never_requires_hag(self) -> None:
        body = function_body("BOTC_SummonerDeathJudge")
        self.assertNotIn("BOTC_RoleInPlay", body)
        self.assertIn("BOTC_SummonerAliveDemonN() < 2", body)


def bluff_scope(truth: dict[int, int]) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_seatOn": seat_on,
        "g_nightNum": 1,
        "g_bluffPick": Array(4, "g_bluffPick"),
        "g_mark": Array(200, "g_mark"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "_truth": truth,
    }


def bluff_send_funcs(scope: dict, summoner_mode: bool):
    truth: dict[int, int] = scope["_truth"]
    calls = {"give": [], "pm": [], "notice": [], "box": []}
    funcs = {
        "BOTC_BluffSummonerMode": lambda: summoner_mode,
        # 【相克 · 炼金术士 × 召唤师】（2026-12-25）：本用例不是相克局 → 不跳过炼金术士
        "BOTC_AlcSummonerForced": lambda q: False,
        "BOTC_AtheistOn": lambda: False,
        "BOTC_RoleCogSeenInPlay": lambda role: False,
        "BOTC_RoleInPlay": lambda role: False,
        "BOTC_BluffPickReady": lambda: True,
        "BOTC_BluffGiveTo": lambda *args: calls["give"].append(args),
        "BOTC_HasAbility": lambda seat, role: role == SUMMONER and seat == 3,
        "BOTC_RoleIdValid": lambda role: 0 <= role <= 1000,
        "BOTC_RoleTeam": lambda role: 3 if role in (PUKKA, ZOMBUUL, SHABALOS) else (1 if role == SUMMONER else 0),
        "BOTC_SeatTrueRole": lambda seat: truth.get(seat, -1),
        "BOTC_IsMarionette": lambda seat: False,
        "BOTC_IsLunatic": lambda seat: False,
        "BOTC_Notice": lambda *args: calls["notice"].append(args),
        "BOTC_NoticeBox": lambda *args: calls["box"].append(args),
        "BOTC_PmStore": lambda *args: calls["pm"].append(args),
        "IntToString": lambda value: str(value),
    }
    return funcs, calls


class BluffSummonerModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_BluffSummonerMode")

    def run_mode(self, summoner_seat: int, truth: dict[int, int]):
        scope = bluff_scope(truth)
        funcs = {
            "BOTC_SummonerSeat": lambda: summoner_seat,
            # 【相克 · 炼金术士 × 召唤师】（2026-12-25）：本用例不是相克局
            "BOTC_AlcSummonerJinx": lambda: False,
            "BOTC_SeatTrueRole": lambda seat: scope["_truth"].get(seat, -1),
            "BOTC_RoleTeam": lambda role: 3 if role in (PUKKA, ZOMBUUL, SHABALOS) else 0,
        }
        return bool(run_function_body(self.body, scope, funcs))

    def test_summoner_without_demon_switches_recipient(self) -> None:
        self.assertTrue(self.run_mode(3, {3: SUMMONER, 5: 0}))

    def test_summoner_with_demon_keeps_demons(self) -> None:
        self.assertFalse(self.run_mode(3, {3: SUMMONER, 7: PUKKA}))

    def test_no_summoner_keeps_demons(self) -> None:
        self.assertFalse(self.run_mode(0, {5: 0}))


class BluffSendButtonTextTests(unittest.TestCase):
    """面板右上按钮文案（2026-12-24）：多接收对象固定文案，单个对象才写角色名。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_BluffSendBtnText")

    def run_text(self, summoner: bool, minion: bool, lunatic: bool, hermit: bool = False) -> str:
        scope = {"g_teller": TELLER}
        funcs = {
            "BOTC_BluffSummonerMode": lambda: summoner,
            # 与真实 BOTC_BluffTgtNeed() 同口径：爪牙 / 疯子 / 隐士任一项出现就要先打开目标弹窗。
            "BOTC_BluffTgtNeed": lambda: minion or lunatic or hermit,
        }
        return str(run_function_body(self.body, scope, funcs))

    def test_default_stays_all_demons(self) -> None:
        self.assertEqual(self.run_text(False, False, False), "发送给所有恶魔")

    def test_summoner_only(self) -> None:
        self.assertEqual(self.run_text(True, False, False), "发送给召唤师")

    def test_summoner_with_lunatic_uses_the_fixed_title(self) -> None:
        self.assertEqual(self.run_text(True, False, True), "打开发送不在场角色面板")

    def test_summoner_with_minion_and_lunatic_uses_the_fixed_title(self) -> None:
        self.assertEqual(self.run_text(True, True, True), "打开发送不在场角色面板")

    def test_demons_with_lunatic_uses_the_fixed_title(self) -> None:
        self.assertEqual(self.run_text(False, False, True), "打开发送不在场角色面板")

    def test_hermit_target_also_uses_the_fixed_title(self) -> None:
        # 【发放给所有隐士】（用户 2026-12-23）：隐士这一项同样算「多个接收对象」。
        self.assertEqual(self.run_text(False, False, False, True), "打开发送不在场角色面板")
        self.assertEqual(self.run_text(False, True, True, True), "打开发送不在场角色面板")


class BluffSendRecipientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_BluffSendToDemons")

    def run_send(self, summoner_mode: bool, truth: dict[int, int]):
        scope = bluff_scope(truth)
        for slot in range(3):
            scope["g_bluffPick"].set(slot, 10 + slot)
        for seat, role in truth.items():
            scope["g_mark"].set((TELLER * 14) + seat, role + 1)
        funcs, calls = bluff_send_funcs(scope, summoner_mode)
        run_function_body(self.body, scope, funcs)
        return calls

    def test_summoner_receives_instead_of_demons(self) -> None:
        calls = self.run_send(True, {3: SUMMONER, 7: PUKKA, 8: SHABALOS})
        self.assertEqual([call[0] for call in calls["give"]], [3])
        self.assertEqual(len(calls["pm"]), 1)
        self.assertIn("召唤师", calls["pm"][0][1])

    def test_no_summoner_keeps_sending_to_demons(self) -> None:
        calls = self.run_send(False, {3: SUMMONER, 7: PUKKA, 8: SHABALOS})
        self.assertEqual([call[0] for call in calls["give"]], [7, 8])

    def test_wiring_uses_ability_and_label_helpers(self) -> None:
        self.assertIn("BOTC_BluffSummonerMode()", self.body)
        self.assertIn("BOTC_HasAbility(q, 150)", self.body)
        render = function_body("BOTC_BluffRender")
        self.assertIn("BOTC_BluffSendBtnText()", render)
        tgt = function_body("BOTC_BluffTgtOpen")
        self.assertIn('"召唤师"', tgt)
        self.assertIn('"所有恶魔"', tgt)
        reminder = raw_source()[function_span("BOTC_BluffFirstNightReminder")[0]:function_span("BOTC_BluffFirstNightReminder")[1]]
        self.assertIn("给召唤师玩家发放 3 个不在场善良身份", reminder)


class _PickEnv:
    """执行 BOTC_PickBoardRoleKind / BOTC_PickBoardLastResort 的最小环境。"""

    def __init__(self, roles: list[int]) -> None:
        self.board = 7
        self.board_role = Array(151 * 256, "g_boardRole")
        for i, role in enumerate(roles):
            self.board_role.set((self.board * 256) + i, role)
        self.board_role_n = Array(151, "g_boardRoleN")
        self.board_role_n.set(self.board, len(roles))
        self.used = Array(1001, "g_scrUsed")
        self.scope = {
            "g_board": self.board,
            "g_boardRole": self.board_role,
            "g_boardRoleN": self.board_role_n,
            "g_scrUsed": self.used,
            "g_athDeal": False,
            # 【相克 · 炼金术士 × 召唤师】（2026-12-25）：本用例不是相克局 → 150 抽取照旧走 5% 判定
            "g_alcSummonerDeal": False,
            "g_lgDealGood": False,
            "g_lgNoBounty": False,
            "g_dealNoHag": False,
        }

    def funcs(self, gate_value: int) -> dict:
        def rand(lo: int, hi: int) -> int:
            if lo == 1 and hi == 100:
                return gate_value          # 召唤师 5% 判定：5 = 通过，6 = 跳过
            return lo                      # 蓄水池抽样恒取第一个 = 最后一个候选胜出

        return {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleDealKind": lambda r, kind: True,
            "BOTC_DealRoleSingleton": lambda r: False,
            "BOTC_ActorJinxUsedConflict": lambda r: False,
            "RandomInt": rand,
        }


TEAM_OF = {
    0: 0,      # 洗衣妇（镇民）
    14: 1,     # 酒鬼（外来者）
    38: 1,     # 疯子（外来者）
    44: 3,     # 普卡（恶魔）
    67: 2,     # 麻脸巫婆（爪牙）
    68: 3,     # 方古（恶魔）
    75: 2,     # 寡妇（爪牙）
    99: 2,     # 哥布林（爪牙）
    150: 2,    # 召唤师（爪牙）
}


class SummonerRandomDealTests(unittest.TestCase):
    """随机配板：召唤师 5% 低概率、只按爪牙抽取；配板仍保留 1 个恶魔位。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.kind = function_body("BOTC_PickBoardRoleKind")
        cls.last = function_body("BOTC_PickBoardLastResort")

    def run_kind(self, roles: list[int], team: int, gate_value: int):
        env = _PickEnv(roles)
        pick = run_function_body(
            self.kind, env.scope, env.funcs(gate_value), ["t", "kind"], [team, -1]
        )
        return pick, env

    def run_last(self, roles: list[int], team: int, gate_value: int):
        env = _PickEnv(roles)
        pick = run_function_body(
            self.last, env.scope, env.funcs(gate_value), ["t", "exclude"], [team, -1]
        )
        return pick, env

    def test_five_percent_gate_is_wired_into_all_deal_paths(self) -> None:
        # 主抽取 + 两个兜底循环各一处，最后补位一处：全部按 5% 判定，不能靠兜底绕过。
        self.assertEqual(self.kind.count("if (r == 150) {"), 3)
        self.assertEqual(self.last.count("if (r == 150) {"), 1)
        for body in (self.kind, self.last):
            self.assertIn("RandomInt(1, 100) > 5", body)

    def test_summoner_is_skipped_when_gate_fails(self) -> None:
        # 候选顺序把 150 放最后：不做 5% 拦截时它一定会被蓄水池抽样选中。
        pick, env = self.run_kind([0, 75, 99, SUMMONER], 2, 6)
        self.assertNotEqual(pick, SUMMONER)
        self.assertEqual(pick, 99)
        self.assertFalse(env.scope["g_scrUsed"].get(SUMMONER))

    def test_summoner_can_be_picked_when_gate_passes(self) -> None:
        pick, env = self.run_kind([0, 75, 99, SUMMONER], 2, 5)
        self.assertEqual(pick, SUMMONER)
        self.assertTrue(env.scope["g_scrUsed"].get(SUMMONER))

    def test_last_resort_also_respects_the_gate(self) -> None:
        pick, _ = self.run_last([75, SUMMONER], 2, 6)
        self.assertEqual(pick, 75)
        pick, _ = self.run_last([75, SUMMONER], 2, 5)
        self.assertEqual(pick, SUMMONER)

    def test_summoner_is_never_a_demon_pick(self) -> None:
        # 团队过滤先于 5% 判定：t=3 时 150 是爪牙，不可能被抽成恶魔。
        pick, env = self.run_kind([0, SUMMONER, 44, 68], 3, 5)
        self.assertIn(pick, {44, 68})
        self.assertNotEqual(pick, SUMMONER)
        self.assertFalse(env.scope["g_scrUsed"].get(SUMMONER))

    def test_deal_keeps_one_demon_and_mc_minions(self) -> None:
        # BOTC_Deal 只按 BOTC_PickBoardRole(3) 抽 1 个恶魔、按 mc 循环抽爪牙；
        # 召唤师没有任何专属配比分支，不会被当成恶魔或改变爪牙数量。
        deal = function_body("BOTC_Deal")
        self.assertEqual(deal.count("BOTC_PickBoardRole(3)"), 1)
        self.assertGreaterEqual(deal.count("BOTC_PickBoardRole(2)"), 1)
        self.assertIn("for (i = 0; i < mc; i += 1)", deal)
        self.assertNotIn("r == 150", deal)
        self.assertNotIn("pick == 150", deal)


class SummonerInitialSetupTests(unittest.TestCase):
    """BOTC_SummonerInitialSetup：召唤师局把初始恶魔换成镇民，开局无恶魔。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_SummonerInitialSetup")

    def run_setup(self, summoner_seat: int, demon_seat: int, board_roles: list[int]):
        set_role = _Recorder()
        notice = _Recorder()
        board = 18
        board_role = Array(151 * 256, "g_boardRole")
        for i, role in enumerate(board_roles):
            board_role.set((board * 256) + i, role)
        board_role_n = Array(151, "g_boardRoleN")
        board_role_n.set(board, len(board_roles))
        who = Array(14, "g_who")
        who.set(5, 7)
        role_name = Array(1001, "g_roleName")
        role_name.set(0, "洗衣妇")
        scope = {
            "g_teller": TELLER,
            "g_board": board,
            "g_boardRole": board_role,
            "g_boardRoleN": board_role_n,
            "g_who": who,
            "g_roleName": role_name,
            "g_summonerPending": False,
            "g_summonerDone": True,
        }
        funcs = {
            "BOTC_SummonerSeat": lambda: summoner_seat,
            "BOTC_FindDemon": lambda: demon_seat,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleInPlay": lambda r: False,
            "BOTC_RoleCogSeenInPlay": lambda r: False,
            "BOTC_SetSeatRole": set_role,
            "BOTC_PmStore": notice,
            "BOTC_NameStr": lambda seat: f"{seat}号",
        }
        run_function_body(self.body, scope, funcs)
        return scope, set_role, notice

    def test_initial_demon_is_replaced_with_townsfolk(self) -> None:
        scope, set_role, notice = self.run_setup(3, 5, [75, 0])
        # 只改恶魔座 5，改成镇民 0；爪牙 75 不动，爪牙数量不变。
        self.assertEqual(set_role.calls, [(TELLER, 5, 0), (7, 5, 0)])
        self.assertTrue(scope["g_summonerPending"])
        self.assertFalse(scope["g_summonerDone"])
        # 【配板阶段不再播报「无初始恶魔」说明】（用户 2026-12-24）：只留配置调整那一条。
        self.assertEqual(len(notice.calls), 1)
        self.assertIn("移除初始恶魔", notice.calls[0][1])
        self.assertIn("替换为镇民「洗衣妇」", notice.calls[0][1])

    def test_no_demon_still_marks_waiting(self) -> None:
        scope, set_role, notice = self.run_setup(3, -1, [75, 0])
        self.assertEqual(set_role.calls, [])
        self.assertTrue(scope["g_summonerPending"])
        self.assertFalse(scope["g_summonerDone"])
        # 已经没有初始恶魔时不再给说书人写任何提示（配板 / 发牌阶段保持安静）。
        self.assertEqual(notice.calls, [])

    def test_no_townsfolk_keeps_demon_and_warns(self) -> None:
        scope, set_role, notice = self.run_setup(3, 5, [75])
        self.assertEqual(set_role.calls, [], "没有镇民时不能改写恶魔位")
        self.assertTrue(scope["g_summonerPending"])
        self.assertEqual(len(notice.calls), 1)
        self.assertIn("找不到可替换的镇民", notice.calls[0][1])
        self.assertIn("手动把恶魔位改成镇民", notice.calls[0][1])

    def test_no_summoner_does_not_arm(self) -> None:
        scope, set_role, notice = self.run_setup(0, 5, [75, 0])
        self.assertFalse(scope["g_summonerPending"])
        self.assertFalse(scope["g_summonerDone"])
        self.assertEqual(set_role.calls, [])
        self.assertEqual(notice.calls, [])

    def test_start_check_blocks_demon_with_summoner(self) -> None:
        start = function_body("BOTC_StartCompCheck")
        self.assertIn("if (BOTC_SeatOfRole(150) >= 2 && demonN > 0) {", start)
        self.assertIn('"召唤师在场时开局不能有恶魔（当前 " + IntToString(demonN) + " 名）；"', start)


class SummonerDealNoticeRemovedTests(unittest.TestCase):
    """配板 / 发牌阶段不再播报召唤师「无初始恶魔」说明（用户 2026-12-24）。

    锁定三件事：
      1. 这条文案在脚本里彻底消失，配板 / 发牌入口（含手动配板与一键随机两条路径）都不得再写；
      2. `BOTC_SummonerWaiting()` 仍只在「待召唤 + 有存活的召唤师能力」时拦住「无恶魔 → 善良胜」；
      3. `BOTC_SummonerFail()` / `BOTC_CheckWin()` 的召唤失败判胜口径未被顺手改掉。
    """

    NOTICE_TEXTS = (
        "当前没有初始恶魔",
        "不会因为无恶魔直接判善良胜",
    )

    # 随机一键发牌 / 手动配板 / 确认发放的入口与共用子函数
    DEAL_ENTRIES = (
        "BOTC_SummonerInitialSetup",
        "BOTC_SetupAdjustRun",
        "BOTC_Deal",
        "BOTC_RsApply",
        "BOTC_ConfirmDeal",
        "BOTC_CompFinalActual",
    )

    def test_notice_text_is_removed_from_script(self) -> None:
        raw = raw_source()
        for needle in self.NOTICE_TEXTS:
            with self.subTest(needle=needle):
                self.assertNotIn(needle, raw)

    def test_deal_entries_stay_silent(self) -> None:
        for name in self.DEAL_ENTRIES:
            body = function_body(name)
            for needle in self.NOTICE_TEXTS:
                with self.subTest(function=name, needle=needle):
                    self.assertNotIn(needle, body)

    def run_waiting(self, pending: bool, done: bool, alive: bool, dead: bool) -> bool:
        seat_on = Array(14, "g_seatOn")
        for seat in range(2, 14):
            seat_on.set(seat, True)
        scope = {
            "g_summonerPending": pending,
            "g_summonerDone": done,
            "g_seatOn": seat_on,
        }
        funcs = {
            "BOTC_SeatDead": lambda seat: dead,
            "BOTC_HasAbility": lambda seat, role: alive and seat == 3 and role == SUMMONER,
        }
        return bool(run_function_body(function_body("BOTC_SummonerWaiting"), scope, funcs))

    def test_waiting_blocks_good_win_while_summoner_alive(self) -> None:
        self.assertTrue(self.run_waiting(True, False, True, False))

    def test_waiting_stops_after_summon_done(self) -> None:
        self.assertFalse(self.run_waiting(True, True, True, False))

    def test_waiting_stops_after_summoner_death_or_ability_loss(self) -> None:
        # 召唤师成功召唤前死亡 → 有座位但已死；能力被拿走 → 没有任何存活召唤师能力。
        self.assertFalse(self.run_waiting(True, False, True, True))
        self.assertFalse(self.run_waiting(True, False, False, False))

    def test_waiting_is_off_without_pending(self) -> None:
        self.assertFalse(self.run_waiting(False, False, True, False))

    def test_check_win_keeps_summoner_paths(self) -> None:
        body = function_body("BOTC_CheckWin")
        self.assertIn("!BOTC_SummonerWaiting()", body)
        self.assertIn("if (g_summonerPending && !g_summonerDone) {", body)
        self.assertIn('BOTC_ShowWin(0, "召唤师没能创造出恶魔，", "善良阵营获胜。");', body)
        # 召唤师场景之外的「无恶魔 → 善良胜」兜底文案仍在
        self.assertIn('"镇民们找出并处决了所有恶魔！"', body)

    def test_summoner_fail_still_judges_good_win(self) -> None:
        body = function_body("BOTC_SummonerFail")
        self.assertIn("g_summonerPending = false;", body)
        self.assertIn('BOTC_ShowWin(0, "召唤师没能创造出恶魔，", "善良阵营获胜。");', body)


if __name__ == "__main__":
    unittest.main()
