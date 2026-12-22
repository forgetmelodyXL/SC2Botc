"""说书人发起提名（功能一）回归检查（2026-12-22）。

覆盖：
  1. 入口就在玩家版同一个【发起提名】按钮上，说书人点它走「没有提名者」那条分支；
  2. 资格校验与玩家版一致：只在自由提名阶段、今日次数上限、自由倒计时、超时冷却；
  3. 说书人没有座位：g_nomFrom 恒为 0、g_nomFromOf 记 0，不占座位、不写 g_nomUsed；
  4. 没有提名者 → 跳过「提名者陈述」（阶段 3），直接进入被提名者反驳（阶段 4）；
  5. 提名一经公告不可撤销；同一座位当天不能重复提名；说书人不能提名自己；
  6. 贞洁者 / 女巫 / 公主等「提名者」钩子不因说书人提名被触发，也不新增特权；
  7. 跨天 / 收环节 / 投票结算都清回 g_nomByTeller / g_nomTellerPick。

行为用例用 galaxy_lite 直接执行脚本里的真实函数体；接线和文案做源码结构断言。
"""

from __future__ import annotations

import re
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


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    """函数体原文（保留字符串与中文文案、去掉注释），给 galaxy_lite 执行用。"""
    clean = clean_source()
    source = load_script()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return strip_fixed_literals(strip_comments(source[opening + 1 : closing]))
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_fixed_literals(text: str) -> str:
    """galaxy_lite 不认 `60.0` 这类定点字面量：只把整数值的定点数写成整数。"""
    return re.sub(r"(?<![\w.])(\d+)\.0(?![\d])", r"\1", text)


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释，保留字符串内容（galaxy_lite 不认注释）。"""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        char = text[i]
        nxt = text[i + 1] if i + 1 < n else "\0"
        if in_string:
            out.append(char)
            if char == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and nxt == "/":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def function_body_code(name: str) -> str:
    """函数体（字符串被遮成空白），给结构断言用。"""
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


class _Env:
    """说书人提名用到的全局状态 + 桩函数。"""

    def __init__(self, day_max: int = 4, phase: int = 2, taken: tuple = ()) -> None:
        self.day_max = day_max
        self.notices: list[str] = []
        self.keep: list[str] = []
        self.pub: list[str] = []
        self.reasons: list[str] = []
        self.timers_started: list[tuple] = []
        self.scope = {
            "g_teller": TELLER,
            "g_phase": phase,
            "g_nomFrom": 0,
            "g_nomTo": 0,
            "g_nomPickBy": 1,
            "g_nomByTeller": False,
            "g_nomTellerPick": True,
            "g_nomFromOf": Array(14, "g_nomFromOf"),
            "g_nomTargeted": Array(14, "g_nomTargeted"),
            "g_nomUsed": Array(14, "g_nomUsed"),
            "g_nomPickSec": Array(14, "g_nomPickSec"),
            "g_nomPickCool": Array(14, "g_nomPickCool"),
            "g_vote": Array(14, "g_vote"),
            "g_boomCount": Array(14, "g_boomCount"),
            "g_vizierClaimed": Array(14, "g_vizierClaimed"),
            "g_vizierSeat": 0,
            "g_vizierGood": 0,
            "g_nomDayCount": 0,
            "g_nomFreeOn": True,
            "g_nomFreeSec": 30,
            "g_speechLock": 0,
            "g_riotDay": False,
            "g_pointOn": False,
            "g_boomResult": False,
            "g_tSpeech": 0,
            "g_tNomFree": 0,
            "c_timeGame": 0,
            "c_messageAreaSubtitle": 0,
            "g_nomFullSaid": False,
            "g_nomDayMaxFixed": day_max,
        }
        for q in taken:
            self.scope["g_nomTargeted"].set(q, True)

    def funcs(self) -> dict:
        scope = self.scope

        def phase_set(ph):
            scope["g_phase"] = ph
            self.reasons.append(f"phase={ph}")

        def nom_day_max():
            return self.day_max

        def notice(p, s):
            self.notices.append(s)

        funcs = {
            "BOTC_Notice": notice,
            "BOTC_NoticeKeep": lambda p, s: self.keep.append(s),
            "BOTC_PubLine": lambda s: self.pub.append(s),
            "BOTC_PhaseSet": phase_set,
            "BOTC_NomFullNotice": lambda: self.reasons.append("full"),
            "BOTC_NomDayMax": nom_day_max,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_SysSubText": lambda s: s,
            "BOTC_SeatPid": lambda q: q,
            "BOTC_SeatRegDead": lambda q: False,
            "BOTC_BansheeCanNominate": lambda q: False,
            "BOTC_BansheeDeadPower": lambda q: False,
            "BOTC_ProtectTokOn": lambda q, t: False,
            "BOTC_SeatGroup": lambda q: q,
            "UIDisplayMessage": lambda *a: None,
            "PlayerGroupAll": lambda: 0,
            "PlayerGroupSingle": lambda p: p,
            "libNtve_gf_StopTimer": lambda t: self.timers_started.append(("stop", t)),
            "TimerStart": lambda t, sec, rep, kind: self.timers_started.append(("start", sec)),
        }
        return funcs

    def run(self, name: str, params=None, args=()):
        return run_function_body(
            function_body(name), self.scope, self.funcs(), params=params, args=args
        )

    def pick(self, q: int):
        self.run("BOTC_TellerNomPick", ["q"], [q])

    def want(self):
        self.run("BOTC_TellerNomWant", [], [])


class TellerNominationBehaviourTests(unittest.TestCase):
    """正常路径：没有提名者、不占座位、跳过提名者陈述。"""

    def test_normal_pick_lands_without_nominator(self) -> None:
        env = _Env()
        env.pick(5)
        self.assertEqual(env.scope["g_phase"], 4, "没有提名者要跳过陈述，直接进被提名者反驳")
        self.assertEqual(env.scope["g_nomFrom"], 0, "说书人没有座位，g_nomFrom 必须是 0")
        self.assertTrue(env.scope["g_nomByTeller"])
        self.assertEqual(env.scope["g_nomTo"], 5)
        self.assertTrue(env.scope["g_nomTargeted"].get(5))
        self.assertEqual(env.scope["g_nomFromOf"].get(5), 0, "没有提名者：恐惧之灵等钩子按无人提名处理")
        self.assertEqual(env.scope["g_nomDayCount"], 1, "说书人提名同样计入每日次数")
        self.assertFalse(env.scope["g_nomTellerPick"])
        self.assertEqual(env.scope["g_nomPickBy"], 0)
        self.assertEqual(env.scope["g_speechLock"], 10, "反驳发言前 5 秒不能跳过（10 拍）")

    def test_pick_does_not_occupy_a_seat(self) -> None:
        env = _Env()
        env.pick(5)
        for q in range(1, 14):
            self.assertFalse(
                env.scope["g_nomUsed"].get(q),
                f"说书人提名不能把任何座位记成「今天已发起提名」（实际座位 {q}）",
            )
        self.assertEqual(env.scope["g_nomPickSec"].get(1), 0)

    def test_pick_announces_teller_as_nominator(self) -> None:
        env = _Env()
        env.pick(7)
        self.assertTrue(env.pub, "提名必须公聊公告")
        self.assertIn("说书人 提名", env.pub[0])
        self.assertIn("座位7", env.pub[0])

    def test_stage_two_to_four_skips_stage_three(self) -> None:
        env = _Env()
        env.pick(5)
        self.assertNotIn("phase=3", env.reasons, "没有提名者时不允许出现「提名者陈述」阶段")
        self.assertIn("phase=4", env.reasons)

    def test_cannot_nominate_self(self) -> None:
        env = _Env()
        env.pick(1)
        self.assertEqual(env.scope["g_phase"], 2, "被拒绝时应留在选人状态，可以改选")
        self.assertEqual(env.scope["g_nomTo"], 0)
        self.assertFalse(env.scope["g_nomByTeller"])
        self.assertTrue(env.notices, "拒绝要给说书人一句提示")

    def test_same_seat_cannot_be_nominated_twice(self) -> None:
        env = _Env(taken=(5,))
        env.pick(5)
        self.assertEqual(env.scope["g_phase"], 2, "今天提名过的座位不能再提，留在选人状态")
        self.assertEqual(env.scope["g_nomDayCount"], 0)
        self.assertIn("已经被提名过", env.notices[-1])

    def test_second_pick_on_another_seat_is_allowed(self) -> None:
        env = _Env(taken=(5,))
        env.pick(6)
        self.assertEqual(env.scope["g_phase"], 4)
        self.assertEqual(env.scope["g_nomTo"], 6)

    def test_pick_rejected_outside_stage_two(self) -> None:
        env = _Env(phase=4)
        env.pick(5)
        self.assertEqual(env.scope["g_nomTo"], 0)
        self.assertFalse(env.scope["g_nomByTeller"])

    def test_daily_limit_rolls_back_to_free_nomination(self) -> None:
        env = _Env(day_max=1)
        env.scope["g_nomDayCount"] = 1
        env.pick(5)
        self.assertEqual(env.scope["g_phase"], 1)
        self.assertIn("full", env.reasons, "次数用尽要走同一条公聊提醒")

    def test_reaching_daily_limit_stops_free_countdown(self) -> None:
        env = _Env(day_max=4)
        env.scope["g_nomDayCount"] = 3
        env.pick(5)
        self.assertFalse(env.scope["g_nomFreeOn"], "次数用尽的那一刻自由提名倒计时立刻停")
        self.assertIn("full", env.reasons)
        self.assertTrue(env.keep, "要给说书人一条「次数已用完」的说明")


class TellernomWantGuardTests(unittest.TestCase):
    """资格校验与玩家版同口径。"""

    def _assert_rejected(self, env: _Env, phase: int = 1) -> None:
        self.assertEqual(env.scope["g_phase"], phase, "校验不通过不能进入选人阶段")
        self.assertFalse(env.scope["g_nomTellerPick"])
        self.assertEqual(env.scope["g_nomPickBy"], 0)

    def test_enter_pick_mode_when_allowed(self) -> None:
        env = _Env(phase=1)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.want()
        self.assertEqual(env.scope["g_phase"], 2)
        self.assertTrue(env.scope["g_nomTellerPick"])
        self.assertEqual(env.scope["g_nomPickBy"], 1, "选人期间借用说书人格（BOTC_PosOf(说书人) 恒为 1）")
        self.assertEqual(env.scope["g_nomPickSec"].get(1), 20, "10 秒倒数与玩家版一致")
        self.assertTrue(env.notices)

    def test_rejected_outside_free_nomination(self) -> None:
        env = _Env(phase=0)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.want()
        self._assert_rejected(env, 0)

    def test_rejected_when_daily_limit_reached(self) -> None:
        env = _Env(phase=1, day_max=2)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.scope["g_nomDayCount"] = 2
        env.want()
        self._assert_rejected(env)
        self.assertIn("full", env.reasons)

    def test_rejected_when_free_countdown_over(self) -> None:
        env = _Env(phase=1)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.scope["g_nomFreeOn"] = False
        env.want()
        self._assert_rejected(env)

    def test_rejected_during_riot_day(self) -> None:
        env = _Env(phase=1)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.scope["g_riotDay"] = True
        env.want()
        self._assert_rejected(env)

    def test_rejected_during_timeout_cooldown(self) -> None:
        env = _Env(phase=1)
        env.scope["g_nomPickBy"] = 0
        env.scope["g_nomTellerPick"] = False
        env.scope["g_nomPickCool"].set(1, 4)
        env.want()
        self._assert_rejected(env)


class TellerNominationScriptTests(unittest.TestCase):
    """源码守卫：入口、分发、文案、重置与「不新增特权」。"""

    def test_flags_declared(self) -> None:
        source = load_script()
        self.assertIn("bool        g_nomByTeller;", source)
        self.assertIn("bool        g_nomTellerPick;", source)

    def test_nom_head_has_teller_branch(self) -> None:
        body = function_body("BOTC_NomHeadStr")
        self.assertIn("g_nomByTeller", body)
        self.assertIn("说书人 提名 ", body)
        helper = function_body("BOTC_NomFromStr")
        self.assertIn('return "说书人";', helper)
        self.assertIn("BOTC_NameStr(g_nomFrom)", helper)

    def test_tally_uses_teller_name_helper(self) -> None:
        body = function_body_code("BOTC_NomTally")
        self.assertNotIn(
            "BOTC_NameStr(g_nomFrom)",
            body,
            "说书人发起时 g_nomFrom = 0，统计文案不能再直接渲染座位 0 的名字",
        )
        self.assertGreaterEqual(body.count("BOTC_NomFromStr()"), 3)

    def test_start_button_routes_teller(self) -> None:
        body = function_body_code("BOTC_ClickDo")
        self.assertIn("BOTC_TellerNomWant();", body)
        self.assertIn("if (p == g_teller)", body)
        self.assertIn("BOTC_NomWant(BOTC_PosOf(p));", body)

    def test_teller_pick_precedes_generic_nom_pick(self) -> None:
        body = function_body_code("BOTC_ClickDo")
        teller_at = body.index("BOTC_TellerNomPick(q);")
        generic_at = body.index("BOTC_NomPick(BOTC_PosOf(p), q, false);")
        self.assertLess(teller_at, generic_at, "说书人选人必须优先于通用「提名者点座位」分支")
        self.assertIn("g_nomTellerPick", body)

    def test_button_visible_to_teller_only_in_free_nomination(self) -> None:
        body = function_body_code("BOTC_NomUI")
        self.assertIn(
            "DialogControlSetVisible(g_nomStart, PlayerGroupSingle(g_teller), true);", body
        )
        self.assertIn("!g_riotDay", body, "暴乱链当天不能开放说书人提名")

    def test_pick_does_not_touch_role_hooks(self) -> None:
        body = function_body("BOTC_TellerNomPick")
        for hook in ("BOTC_VirginCheck", "BOTC_PrincessNomHook", "BOTC_WitchNomCheck"):
            self.assertNotIn(hook, body, f"说书人提名不新增特权：不得调用 {hook}")
        self.assertNotIn("g_nomFrom = 1;", body, "说书人没有座位，不能把提名者写成说书人格 1")
        self.assertNotIn("g_nomUsed[1]", body)

    def test_pick_counts_toward_daily_limit(self) -> None:
        body = function_body("BOTC_TellerNomPick")
        self.assertIn("g_nomDayCount = g_nomDayCount + 1;", body)
        self.assertIn("BOTC_NomFullNotice();", body)

    def test_pick_is_irrevocable(self) -> None:
        body = function_body("BOTC_TellerNomPick")
        self.assertNotIn("g_nomTargeted[q] = false;", body, "提名一经公告不可撤销")
        self.assertIn("BOTC_PhaseSet(4);", body)
        self.assertNotIn("BOTC_PhaseSet(3);", body)

    def test_resets_clear_flags(self) -> None:
        for name in ("BOTC_NomReset", "BOTC_NomOpen", "BOTC_NomCloseEx", "BOTC_VoteDone"):
            body = function_body(name)
            self.assertIn("g_nomByTeller = false;", body, f"{name} 必须清回 g_nomByTeller")
        for name in ("BOTC_NomReset", "BOTC_NomOpen", "BOTC_NomCloseEx"):
            body = function_body(name)
            self.assertIn("g_nomTellerPick = false;", body, f"{name} 必须清回 g_nomTellerPick")
        tick = function_body_code("BOTC_Tick_Func")
        self.assertIn("g_nomTellerPick = false;", tick)
        self.assertIn("g_nomTellerPick = false;", function_body_code("BOTC_SpeechAdvance"))

    def test_chat_lock_not_applied_without_nominator(self) -> None:
        body = function_body_code("BOTC_ChatDo")
        self.assertIn(
            "g_phase == 3 && g_nomFrom >= 2",
            body,
            "没有提名者时不能因为 g_nomFrom == 0 把所有人禁言",
        )


if __name__ == "__main__":
    unittest.main()
