"""月之子（36）：白天只记录选择、到下一个夜晚才结算的回归用例（用户 2026-12-29）。

覆盖口径：
    · 白天确认选择时只写记账与提示，绝不击杀（当场不死）；
    · 结算必须跨过「选人之后的那个夜晚」：当晚结算调用一律跳过并保留待结算记录；
    · 到了下一夜（g_nightNum 达到 g_moonPickNight）才按正常死亡流程结算，
      保护 / 免死（DeathBlocker）与弄臣一次免死照旧生效；
    · 目标在结算前已经死亡 / 离场 → 不击杀；
    · 取消选择 → 清掉待结算记录，下一夜不会造成死亡。

行为用例执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
接线用结构断言锁定，避免测试自己另抄一份算法。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


def function_span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"找不到函数 {name}")


def raw_body(name: str) -> str:
    start, end = function_span(name)
    return RAW[start:end]


def executable_body(name: str) -> str:
    """函数体去掉注释但保留字符串，交给 galaxy_lite 解析执行。"""
    text = raw_body(name)
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < len(text):
                cur = text[i]
                out.append(cur)
                if cur == "\\" and i + 1 < len(text):
                    out.append(text[i + 1])
                    i += 2
                    continue
                i += 1
                if cur == '"':
                    break
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            newline = text.find("\n", i)
            if newline < 0:
                break
            out.append("\n")
            i = newline + 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
            closing = text.find("*/", i + 2)
            i = len(text) if closing < 0 else closing + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def declare_harness(night_num: int = 1, good: bool = True):
    scope = {
        "g_teller": 1,
        "g_started": True,
        "g_isNight": False,
        "g_phase": 0,
        "g_nightNum": night_num,
        "g_who": Array(14, "g_who"),
        "g_seatOn": Array(14, "g_seatOn"),
        "g_declarePick": Array(14, "g_declarePick"),
        "g_moonDeclare": Array(14, "g_moonDeclare"),
        "g_moonDone": Array(14, "g_moonDone"),
        "g_moonClaimed": Array(14, "g_moonClaimed"),
        "g_moonPick": Array(14, "g_moonPick"),
        "g_moonPickNight": Array(14, "g_moonPickNight"),
        "g_moonPickGood": Array(14, "g_moonPickGood"),
        "g_moonBy": 0,
    }
    scope["g_who"].set(5, 5)
    scope["g_seatOn"].set(7, True)
    scope["g_declarePick"].set(5, True)
    scope["g_moonDeclare"].set(5, True)
    events = {"kill": [], "pm": [], "pub": []}
    funcs = {
        "BOTC_TargetIsLiving": lambda q: True,
        "BOTC_PublicDead": lambda q: False,
        "BOTC_HasAbility": lambda q, r: True,
        "BOTC_DeadClaimDayOK": lambda q: True,
        "BOTC_AbilityWorks": lambda q, r: True,
        "BOTC_BigHintHide": lambda p: None,
        "BOTC_DeclareRender": lambda: None,
        "BOTC_PubAnnounce": lambda text: events["pub"].append(text),
        "BOTC_DeclareCdSet": lambda p: None,
        "BOTC_SeatPid": lambda p: p,
        "BOTC_NameStr": lambda q: f"座位{q}",
        "BOTC_Notice": lambda p, text: None,
        "BOTC_ClaimManualSkip": lambda seat, what: False,
        "BOTC_RegIsGood": lambda q: good,
        "BOTC_PmStore": lambda p, text: events["pm"].append(text),
        "BOTC_DeathChoiceEnd": lambda q: None,
        "BOTC_MarkDeathQuietSrc": lambda q, kind, byDemon, src: events["kill"].append((q, kind, byDemon, src)),
        "BOTC_MarkDeath": lambda q, kind, byDemon, src: events["kill"].append((q, kind, byDemon, src)),
    }
    return scope, funcs, events


def resolve_harness(pick_night: int, night_num: int, good: bool = True,
                    living: bool = True, disguise: bool = False,
                    blocker: str = "", goon: bool = False):
    scope = {
        "g_teller": 1,
        "g_moonBy": 5,
        "g_moonPick": Array(14, "g_moonPick"),
        "g_moonPickNight": Array(14, "g_moonPickNight"),
        "g_moonPickGood": Array(14, "g_moonPickGood"),
        "g_nightNum": night_num,
    }
    scope["g_moonPick"].set(5, 7)
    scope["g_moonPickNight"].set(5, pick_night)
    scope["g_moonPickGood"].set(5, good)
    events = {"kill": [], "pm": [], "judge": [], "fool": []}
    funcs = {
        "BOTC_TargetIsLiving": lambda q: living,
        "BOTC_IsDisguiseAbility": lambda q: disguise,
        "BOTC_HasAbility": lambda q, r: goon and r == 37,
        "BOTC_RegIsGood": lambda q: good,
        "BOTC_DeathBlocker": lambda q, kind, byDemon, pierce: blocker,
        "BOTC_FoolSave": lambda q: events["fool"].append(q),
        "BOTC_MarkDeathQuietSrc": lambda q, kind, byDemon, src: events["kill"].append((q, kind, byDemon, src)),
        "BOTC_JudgeAsk": lambda kind, text, a, b, c: events["judge"].append((kind, a, b)),
        "BOTC_NameStr": lambda q: f"座位{q}",
        "BOTC_PmStore": lambda p, text: events["pm"].append(text),
    }
    return scope, funcs, events


class MoonChildDayPickTests(unittest.TestCase):
    """白天确认选择：只记账 + 提示，当场不击杀。"""

    def test_pick_records_and_never_kills(self) -> None:
        scope, funcs, events = declare_harness(night_num=1)
        run_function_body(executable_body("BOTC_MoonChildDeclare"), scope, funcs,
                          ["p", "q"], [5, 7])
        self.assertEqual(scope["g_moonBy"], 5)
        self.assertEqual(scope["g_moonPick"].get(5), 7)
        self.assertEqual(scope["g_moonPickNight"].get(5), 2, "选人后的下一个夜晚才结算")
        self.assertTrue(scope["g_moonDone"].get(5))
        self.assertEqual(events["kill"], [], "白天确认选择时绝不能击杀目标")

    def test_pick_prompt_says_next_night(self) -> None:
        scope, funcs, events = declare_harness(night_num=3)
        run_function_body(executable_body("BOTC_MoonChildDeclare"), scope, funcs,
                          ["p", "q"], [5, 7])
        self.assertEqual(scope["g_moonPickNight"].get(5), 4)
        self.assertTrue(any("下一个夜晚" in text and "不会当场死亡" in text
                            for text in events["pm"]), events["pm"])

    def test_declare_body_has_no_death_call(self) -> None:
        body = executable_body("BOTC_MoonChildDeclare")
        for call in ("BOTC_MarkDeath", "BOTC_MarkDeathQuietSrc", "BOTC_MarkDeathRowTok",
                     "BOTC_DemonStrike", "BOTC_MoonChildResolve"):
            self.assertNotIn(call, body, f"BOTC_MoonChildDeclare 不得直接结算 {call}")


class MoonChildResolveTimingTests(unittest.TestCase):
    """结算门槛：必须跨过选人之后的那个夜晚。"""

    def test_same_night_does_not_kill_and_keeps_pending(self) -> None:
        # 选人时 g_nightNum = 2 → 约定第 3 夜结算；这里还在第 2 夜，必须跳过。
        scope, funcs, events = resolve_harness(pick_night=3, night_num=2)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [], "选人当天不得结算死亡")
        self.assertEqual(scope["g_moonBy"], 5, "待结算记录必须保留到下一个夜晚")
        self.assertEqual(scope["g_moonPick"].get(5), 7)
        self.assertEqual(scope["g_moonPickNight"].get(5), 3)

    def test_next_night_kills_good_target(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [(7, 1, 0, 36)], "下一夜按正常夜间死亡流程结算")
        self.assertEqual(scope["g_moonBy"], 0)
        self.assertEqual(scope["g_moonPick"].get(5), 0)
        self.assertEqual(scope["g_moonPickNight"].get(5), 0)

    def test_evil_target_survives(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3, good=False)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [])
        self.assertTrue(any("不会死" in text for text in events["pm"]), events["pm"])

    def test_protection_blocks_kill(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3,
                                               blocker="僧侣保护")
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [], "保护 / 免死必须照常生效")
        self.assertTrue(any("僧侣保护" in text for text in events["pm"]), events["pm"])

    def test_fool_save_is_consumed(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3,
                                               blocker="首次未死（弄臣）")
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [])
        self.assertEqual(events["fool"], [7], "弄臣的一次免死要正常用掉")

    def test_disguise_target_asks_storyteller(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3, disguise=True)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [])
        self.assertEqual(events["judge"], [(12, 5, 7)])

    def test_goon_uses_alignment_at_pick_time(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3,
                                               good=False, goon=True)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [], "选人那一刻莽夫不是善良 → 之后转阵营也不改判")


class MoonChildTargetGoneTests(unittest.TestCase):
    """目标在结算前已经死亡 / 离场。"""

    def test_dead_or_left_target_is_skipped(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3, living=False)
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [])
        self.assertTrue(any("已经死了" in text for text in events["pm"]), events["pm"])
        self.assertEqual(scope["g_moonBy"], 0, "一次性记录用完即清，不跨夜残留")

    def test_invalid_seat_is_skipped(self) -> None:
        scope, funcs, events = resolve_harness(pick_night=3, night_num=3)
        scope["g_moonPick"].set(5, 0)      # 记录被清掉 / 取消
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, funcs)
        self.assertEqual(events["kill"], [])
        self.assertEqual(scope["g_moonBy"], 0)


class MoonChildCancelTests(unittest.TestCase):
    """取消选择：不记录目标、不击杀、不留下待结算。"""

    def harness(self):
        scope = {
            "g_teller": 1,
            "g_moonBy": 5,
            "g_moonPick": Array(14, "g_moonPick"),
            "g_moonPickNight": Array(14, "g_moonPickNight"),
            "g_moonPickGood": Array(14, "g_moonPickGood"),
            "g_nightNum": 3,
            "g_dcRole": Array(14, "g_dcRole"),
            "g_dcOn": Array(14, "g_dcOn"),
            "g_dcSt": Array(14, "g_dcSt"),
            "g_dcCog": Array(14, "g_dcCog"),
            "g_dcSec": Array(14, "g_dcSec"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_dcRiotSeat": 0,
            "g_klutzWaitSeat": 0,
            "g_dcStSeat": 0,
        }
        scope["g_dcRole"].set(5, 36)
        scope["g_dcOn"].set(5, True)
        scope["g_seatOn"].set(5, True)
        scope["g_moonPick"].set(5, 7)
        scope["g_moonPickNight"].set(5, 3)
        events = {"end": [], "pm": [], "notice": []}
        funcs = {
            "BOTC_DeathChoiceEnd": lambda q: events["end"].append(q),
            "BOTC_DeathChoiceTag": lambda q, role: "【月之子】",
            "BOTC_SeatPid": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_Notice": lambda p, text: events["notice"].append(text),
            "BOTC_PmStore": lambda p, text: events["pm"].append(text),
        }
        return scope, funcs, events

    def test_cancel_clears_pending_choice(self) -> None:
        scope, funcs, events = self.harness()
        run_function_body(executable_body("BOTC_DeathChoiceCancel"), scope, funcs,
                          ["q"], [5])
        self.assertEqual(scope["g_moonBy"], 0)
        self.assertEqual(scope["g_moonPick"].get(5), 0)
        self.assertEqual(scope["g_moonPickNight"].get(5), 0)
        self.assertEqual(events["end"], [5], "取消也要收起死亡选择面板")
        self.assertTrue(any("取消" in text for text in events["pm"]), events["pm"])

    def test_cancelled_choice_does_not_kill_next_night(self) -> None:
        scope, funcs, _ = self.harness()
        run_function_body(executable_body("BOTC_DeathChoiceCancel"), scope, funcs,
                          ["q"], [5])
        kills = []
        resolve_funcs = {
            "BOTC_TargetIsLiving": lambda q: True,
            "BOTC_IsDisguiseAbility": lambda q: False,
            "BOTC_HasAbility": lambda q, r: False,
            "BOTC_RegIsGood": lambda q: True,
            "BOTC_DeathBlocker": lambda q, kind, byDemon, pierce: "",
            "BOTC_FoolSave": lambda q: None,
            "BOTC_MarkDeathQuietSrc": lambda q, kind, byDemon, src: kills.append(q),
            "BOTC_JudgeAsk": lambda kind, text, a, b, c: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_PmStore": lambda p, text: None,
        }
        run_function_body(executable_body("BOTC_MoonChildResolve"), scope, resolve_funcs)
        self.assertEqual(kills, [], "取消后下一夜不得造成死亡")


class MoonChildWiringTests(unittest.TestCase):
    """接线：结算仍在天亮（夜里→白天）分支、选人只记录、取消入口存在。"""

    def test_resolve_runs_at_dawn_before_publishing_deaths(self) -> None:
        body = raw_body("BOTC_NightGo")
        gate = body.index("if (g_isNight)")
        resolve_at = body.index("BOTC_MoonChildResolve();")
        dawn_at = body.index("BOTC_DawnResolve();")
        self.assertGreater(resolve_at, gate, "结算必须在「夜里 → 白天」分支里")
        self.assertLess(resolve_at, dawn_at, "结算必须赶在天亮公布死亡之前")

    def test_resolve_has_night_gate(self) -> None:
        body = raw_body("BOTC_MoonChildResolve")
        gate = body.index("g_moonPickNight[q] > g_nightNum")
        clear = body.index("g_moonBy = 0;")
        self.assertLess(gate, clear, "门槛必须排在清空待结算记录之前")

    def test_skill_cancel_routes_death_choice(self) -> None:
        body = raw_body("BOTC_SkillCancel")
        self.assertIn("g_dcRole[p] == 36", body, "取消只接月之子，不改变呆瓜的强制口径")
        self.assertIn("BOTC_DeathChoiceCancel(p);", body)
        self.assertLess(body.index("BOTC_DeathChoiceCancel(p);"),
                        body.index("BOTC_WraithNoteCancel(p);"),
                        "死亡选择面板的取消必须先于通用收尾")

    def test_pick_night_state_is_seat_scoped_and_reset(self) -> None:
        self.assertIn("int[14]     g_moonPickNight;", RAW)
        swap = raw_body("BOTC_SwapPerSeatRuntime")
        self.assertIn("g_moonPickNight[x] = g_moonPickNight[y]", swap)
        self.assertIn("g_moonPickNight[i] = 0;", raw_body("BOTC_ResetGameVars"))


if __name__ == "__main__":
    unittest.main()
