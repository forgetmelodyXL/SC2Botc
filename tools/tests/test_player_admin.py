"""玩家管理改造（观察者名单 / 立即踢出 / 说书人禁言 / 踢出默认票）单测。

2026-12-21 用户口径：
    · 新增观察者名单：存储与通报沿用黑名单（句柄子串、进图检查），只通报不踢出，
      通报必须排在黑名单通报之后；
    · 观察者被任何玩家 / 说书人点【踢出玩家】时跳过投票：先弹二次确认，
      确认后立即踢出，取消则什么都不做；
    · 身份标记面板底部那枚按钮对说书人改成【禁言】：下拉选 1..5 分钟（默认 1 分钟），
      禁言期内该玩家公聊发不出去，公聊播「说书人禁言了某玩家」；
    · 说书人的禁言按钮只在游戏正式开始（10 秒倒计时走完）之后可用；
    · 发起踢出投票的玩家默认投赞成票，不用再点一次【是】。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（BOTC_MuteTicks / BOTC_MuteAllow /
BOTC_ObsSeat / BOTC_ObsCheck / BOTC_KickSeedYes / BOTC_ObsKickAskAnswer / BOTC_MuteOpen /
BOTC_MuteApply），接线与顺序用源码结构断言锁定。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2

_RAW: str | None = None
_CLEAN: str | None = None


def raw_source() -> str:
    global _RAW
    if _RAW is None:
        _RAW = SCRIPT.read_text(encoding="utf-8-sig")
    return _RAW


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(raw_source())
    return _CLEAN


def function_body(name: str, raw: bool = False) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        if raw:
            # 用清洗后的偏移去原始源码里取同一段，保留中文文案
            return raw_source()[opening + 1 : closing]
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释，字符串里的内容原样保留（galaxy_lite 不认识注释）。"""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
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
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def exec_body(name: str) -> str:
    """可执行函数体：去掉注释、保留字符串（带中文文案的函数也能跑）。"""
    return strip_comments(function_body(name, raw=True))


class MuteTicksTests(unittest.TestCase):
    """禁言时长 → 0.5 秒一拍，越界按 1 / 5 分钟。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_MuteTicks")

    def ticks(self, minutes: int) -> int:
        return int(
            run_function_body(
                self.body, {}, {}, ["minutes"], [minutes], lenient=False
            )
        )

    def test_one_minute_is_120_ticks(self) -> None:
        self.assertEqual(self.ticks(1), 120)

    def test_five_minutes_is_600_ticks(self) -> None:
        self.assertEqual(self.ticks(5), 600)

    def test_out_of_range_clamped(self) -> None:
        self.assertEqual(self.ticks(0), 120)
        self.assertEqual(self.ticks(-3), 120)
        self.assertEqual(self.ticks(6), 600)
        self.assertEqual(self.ticks(4), 480)


class MuteAllowTests(unittest.TestCase):
    """公聊禁言闸门：只有被禁言的非说书人发不出公聊。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = exec_body("BOTC_MuteAllow")

    def scope(self) -> dict:
        return {"g_teller": TELLER, "g_muteP": Array(14, "g_muteP")}

    def test_unmuted_player_allowed(self) -> None:
        notices: list[tuple[int, str]] = []
        funcs = {"BOTC_NoticeSub": lambda p, s: notices.append((p, s))}
        self.assertTrue(run_function_body(self.body, self.scope(), funcs, ["p"], [5]))
        self.assertEqual(notices, [])

    def test_muted_player_blocked_with_remaining_seconds(self) -> None:
        scope = self.scope()
        scope["g_muteP"].set(5, 121)
        notices: list[tuple[int, str]] = []
        funcs = {
            "BOTC_NoticeSub": lambda p, s: notices.append((p, s)),
            "IntToString": lambda n: str(n),
        }
        self.assertFalse(run_function_body(self.body, scope, funcs, ["p"], [5]))
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][0], 5)
        self.assertIn("61", notices[0][1])

    def test_teller_never_muted(self) -> None:
        scope = self.scope()
        scope["g_muteP"].set(TELLER, 240)
        funcs = {"BOTC_NoticeSub": lambda p, s: None}
        self.assertTrue(run_function_body(self.body, scope, funcs, ["p"], [TELLER]))


class ObsSeatTests(unittest.TestCase):
    """观察者判定：逻辑格 → 坐这格的人 → g_obsP。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_ObsSeat")

    def scope(self) -> dict:
        who = Array(14, "g_who")
        who.set(5, 7)          # 格 5 坐着物理玩家 7
        who.set(6, 0)          # 格 6 空着
        obs = Array(14, "g_obsP")
        obs.set(7, True)       # 物理玩家 7 在观察者名单
        return {"g_who": who, "g_obsP": obs}

    def test_seat_of_observer(self) -> None:
        self.assertTrue(run_function_body(self.body, self.scope(), {}, ["q"], [5]))

    def test_empty_seat_is_not_observer(self) -> None:
        self.assertFalse(run_function_body(self.body, self.scope(), {}, ["q"], [6]))

    def test_out_of_range_seat(self) -> None:
        self.assertFalse(run_function_body(self.body, self.scope(), {}, ["q"], [0]))
        self.assertFalse(run_function_body(self.body, self.scope(), {}, ["q"], [14]))

    def test_non_observer_seat(self) -> None:
        scope = self.scope()
        scope["g_who"].set(8, 9)
        self.assertFalse(run_function_body(self.body, scope, {}, ["q"], [8]))


class ObsCheckTests(unittest.TestCase):
    """进图检查：命中句柄只通报 + 打标记，被黑名单踢出的座位跳过。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = exec_body("BOTC_ObsCheck")

    def run_check(self, handles: list[str]):
        scope = {
            "g_obsHandleN": len(handles),
            "g_obsHandle": Array(32, "g_obsHandle"),
            "g_obsP": Array(14, "g_obsP"),
            "g_banKicked": Array(14, "g_banKicked"),
            "c_messageAreaSubtitle": 0,
        }
        for i, h in enumerate(handles):
            scope["g_obsHandle"].set(i, h)
        scope["g_banKicked"].set(4, True)      # 座位 4 已被黑名单踢出
        shown: list[str] = []
        funcs = {
            "PlayerType": lambda p: 1,
            "PlayerHandle": lambda p: f"5-S2-1-{p}",
            "PlayerName": lambda p: f"P{p}",
            "PlayerGroupAll": lambda: 0,
            "StringLength": lambda s: len(s),
            "StringFind": lambda h, sub, cs: h.find(sub),
            "StringToText": lambda s: s,
            "UIDisplayMessage": lambda pg, area, text: shown.append(text),
        }
        run_function_body(self.body, scope, funcs)
        return scope, shown

    def test_marks_only_matching_seat_and_announces(self) -> None:
        scope, shown = self.run_check(["5-S2-1-3"])
        self.assertTrue(scope["g_obsP"].get(3))
        self.assertFalse(scope["g_obsP"].get(2))
        self.assertFalse(scope["g_obsP"].get(5))
        self.assertEqual(len(shown), 1)
        self.assertIn("【观察者】", shown[0])
        self.assertIn("P3", shown[0])

    def test_blacklist_kicked_seat_skipped(self) -> None:
        scope, shown = self.run_check(["5-S2-1-4"])
        self.assertFalse(scope["g_obsP"].get(4))
        self.assertEqual(shown, [])

    def test_empty_list_does_nothing(self) -> None:
        scope, shown = self.run_check([])
        self.assertEqual(shown, [])
        self.assertFalse(scope["g_obsP"].get(3))

    def test_does_not_kick(self) -> None:
        body = function_body("BOTC_ObsCheck", raw=True)
        self.assertNotIn("KickFromGame", body)


class KickSeedYesTests(unittest.TestCase):
    """发起踢出投票的人默认投赞成票。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_KickSeedYes")

    def scope(self) -> dict:
        who = Array(14, "g_who")
        who.set(5, 7)          # 格 5 坐着物理玩家 7
        return {"g_who": who, "g_kickVote": Array(14, "g_kickVote")}

    def test_initiator_votes_yes(self) -> None:
        scope = self.scope()
        ok = run_function_body(self.body, scope, {}, ["by", "q"], [3, 5])
        self.assertTrue(ok)
        self.assertEqual(scope["g_kickVote"].get(3), 1)

    def test_target_is_self_not_seeded(self) -> None:
        scope = self.scope()
        ok = run_function_body(self.body, scope, {}, ["by", "q"], [7, 5])
        self.assertFalse(ok)
        self.assertEqual(scope["g_kickVote"].get(7), 0)

    def test_out_of_range(self) -> None:
        scope = self.scope()
        self.assertFalse(run_function_body(self.body, scope, {}, ["by", "q"], [0, 5]))
        self.assertFalse(run_function_body(self.body, scope, {}, ["by", "q"], [3, 14]))


class ObsKickAskAnswerTests(unittest.TestCase):
    """观察者踢出确认框：取消 / 目标已离开都不踢，确认才立即踢出。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = exec_body("BOTC_ObsKickAskAnswer")

    def scope(self, here: bool = True) -> dict:
        who = Array(14, "g_who")
        who.set(5, 7)
        ask = Array(14, "g_obsKickSeat")
        ask.set(3, 5)
        return {
            "g_who": who,
            "g_obsKickSeat": ask,
            "g_obsKickDlg": 1,
            "_here": here,
        }

    def run_answer(self, yes: bool, here: bool = True):
        scope = self.scope(here)
        kicks: list[int] = []
        notices: list[tuple[int, str]] = []
        funcs = {
            "DialogSetVisible": lambda d, pg, v: None,
            "PlayerGroupSingle": lambda x: x,
            "PlayerGroupAll": lambda: 0,
            "BOTC_Notice": lambda p, s: notices.append((p, s)),
            "BOTC_PlayerHere": lambda p: here,
            "BOTC_KickNow": lambda q: kicks.append(q),
        }
        run_function_body(self.body, scope, funcs, ["p", "yes"], [3, yes])
        return scope, kicks, notices

    def test_cancel_does_nothing(self) -> None:
        scope, kicks, notices = self.run_answer(False)
        self.assertEqual(kicks, [])
        self.assertEqual(scope["g_obsKickSeat"].get(3), 0)
        self.assertEqual(len(notices), 1)

    def test_confirm_kicks_immediately(self) -> None:
        scope, kicks, _ = self.run_answer(True)
        self.assertEqual(kicks, [5])
        self.assertEqual(scope["g_obsKickSeat"].get(3), 0)

    def test_confirm_after_target_left_does_not_kick(self) -> None:
        _, kicks, notices = self.run_answer(True, here=False)
        self.assertEqual(kicks, [])
        self.assertEqual(len(notices), 1)

    def test_no_pending_target_ignored(self) -> None:
        scope = self.scope()
        scope["g_obsKickSeat"].set(3, 0)
        kicks: list[int] = []
        funcs = {
            "DialogSetVisible": lambda d, pg, v: None,
            "PlayerGroupSingle": lambda x: x,
            "PlayerGroupAll": lambda: 0,
            "BOTC_Notice": lambda p, s: None,
            "BOTC_PlayerHere": lambda p: True,
            "BOTC_KickNow": lambda q: kicks.append(q),
        }
        run_function_body(self.body, scope, funcs, ["p", "yes"], [3, True])
        self.assertEqual(kicks, [])


class MuteOpenTests(unittest.TestCase):
    """【禁言】入口：说书人 + 正式开始后 + 身份标记面板上有目标才弹下拉框。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = exec_body("BOTC_MuteOpen")

    def scope(self, started: bool, mode: int = 0) -> dict:
        who = Array(14, "g_who")
        who.set(5, 7)
        pick_mode = Array(14, "g_pickMode")
        pick_mode.set(TELLER, mode)
        pick_who = Array(14, "g_pickWho")
        pick_who.set(TELLER, 5)
        return {
            "g_teller": TELLER,
            "g_started": started,
            "g_muteSeat": 0,
            "g_who": who,
            "g_pickMode": pick_mode,
            "g_pickWho": pick_who,
            "g_muteDlg": 2,
            "g_muteTitle": 3,
            "g_mutePull": 4,
        }

    def run_open(self, started: bool, mode: int = 0, p: int = TELLER):
        scope = self.scope(started, mode)
        shown: list[tuple[int, bool]] = []
        selected: list[int] = []
        notices: list[tuple[int, str]] = []
        funcs = {
            "BOTC_NoticeSub": lambda x, s: notices.append((x, s)),
            "BOTC_NameStr": lambda q: f"{q}号",
            "DialogSetVisible": lambda d, pg, v: shown.append((d, v)),
            "DialogControlSelectItem": lambda c, pg, row: selected.append(row),
            "libNtve_gf_SetDialogItemText": lambda c, t, pg: None,
            "StringToText": lambda s: s,
            "PlayerGroupSingle": lambda x: x,
        }
        run_function_body(self.body, scope, funcs, ["p"], [p])
        return scope, shown, selected, notices

    def test_before_start_blocked(self) -> None:
        scope, shown, selected, notices = self.run_open(False)
        self.assertEqual(scope["g_muteSeat"], 0)
        self.assertEqual(shown, [])
        self.assertEqual(selected, [])
        self.assertEqual(len(notices), 1)

    def test_after_start_opens_pulldown_with_default_one_minute(self) -> None:
        scope, shown, selected, _ = self.run_open(True)
        self.assertEqual(scope["g_muteSeat"], 5)
        self.assertEqual(selected, [1])          # 下拉默认选中 1 分钟
        self.assertEqual(shown[-1][1], True)

    def test_other_panel_only_hints(self) -> None:
        scope, shown, _, notices = self.run_open(True, mode=3)
        self.assertEqual(scope["g_muteSeat"], 0)
        self.assertEqual(shown, [])
        self.assertEqual(len(notices), 1)

    def test_players_cannot_open_mute(self) -> None:
        scope, shown, _, _ = self.run_open(True, p=5)
        self.assertEqual(scope["g_muteSeat"], 0)
        self.assertEqual(shown, [])


class MuteApplyTests(unittest.TestCase):
    """确认禁言：按下拉选中时长落地并公聊通报。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = exec_body("BOTC_MuteApply")

    def run_apply(self, minutes: int, p: int = TELLER, here: bool = True):
        who = Array(14, "g_who")
        who.set(5, 7)
        scope = {
            "g_teller": TELLER,
            "g_muteSeat": 5,
            "g_who": who,
            "g_muteP": Array(14, "g_muteP"),
            "g_muteDlg": 2,
            "g_mutePull": 4,
        }
        announce: list[str] = []
        funcs = {
            "DialogSetVisible": lambda d, pg, v: None,
            "PlayerGroupSingle": lambda x: x,
            "PlayerGroupAll": lambda: 0,
            "BOTC_NoticeSub": lambda x, s: None,
            "BOTC_PlayerHere": lambda x: here,
            "DialogControlGetSelectedItem": lambda c, x: minutes,
            "BOTC_MuteTicks": lambda m: max(1, min(5, m)) * 120,
            "BOTC_NameStr": lambda q: f"{q}号",
            "BOTC_PubAnnounce": lambda s: announce.append(s),
            "BOTC_PmStore": lambda x, s: None,
            "IntToString": lambda n: str(n),
        }
        run_function_body(self.body, scope, funcs, ["p"], [p])
        return scope, announce

    def test_three_minutes(self) -> None:
        scope, announce = self.run_apply(3)
        self.assertEqual(scope["g_muteP"].get(7), 360)
        self.assertEqual(scope["g_muteSeat"], 0)
        self.assertEqual(len(announce), 1)
        self.assertIn("3", announce[0])

    def test_invalid_selection_falls_back_to_one_minute(self) -> None:
        scope, _ = self.run_apply(0)
        self.assertEqual(scope["g_muteP"].get(7), 120)

    def test_target_already_left(self) -> None:
        scope, announce = self.run_apply(2, here=False)
        self.assertEqual(scope["g_muteP"].get(7), 0)
        self.assertEqual(announce, [])

    def test_only_teller_applies(self) -> None:
        scope, announce = self.run_apply(2, p=5)
        self.assertEqual(scope["g_muteP"].get(7), 0)
        self.assertEqual(announce, [])


class WiringTests(unittest.TestCase):
    """接线与顺序：不改真实代码也能挡住「调到别的分支 / 顺序反了」。"""

    def test_init_announces_observer_after_blacklist(self) -> None:
        body = function_body("BOTC_Init", raw=True)
        self.assertIn("BOTC_BanCheck();", body)
        self.assertIn("BOTC_ObsCheck();", body)
        self.assertLess(body.index("BOTC_BanCheck();"), body.index("BOTC_ObsCheck();"))

    def test_observer_list_is_filled_in_init(self) -> None:
        body = function_body("BOTC_Init", raw=True)
        self.assertIn("g_obsHandleN", body)
        self.assertIn("g_obsHandle[0]", body)

    def test_observer_bypasses_vote_before_cooldown(self) -> None:
        body = function_body("BOTC_KickStart", raw=True)
        self.assertIn("BOTC_ObsSeat(q)", body)
        self.assertIn("BOTC_ObsKickAskOpen(by, q);", body)
        self.assertLess(body.index("BOTC_ObsSeat(q)"), body.index("g_kickTarCd[q] > 0"))

    def test_initiator_vote_seeded(self) -> None:
        body = function_body("BOTC_KickStart", raw=True)
        self.assertIn("BOTC_KickSeedYes(by, q);", body)
        self.assertLess(body.index("BOTC_KickSeedYes(by, q);"), body.index("BOTC_KickRender();"))

    def test_both_kick_paths_share_remove(self) -> None:
        self.assertIn("BOTC_KickRemove(q);", function_body("BOTC_KickPass", raw=True))
        self.assertIn("BOTC_KickRemove(q);", function_body("BOTC_KickNow", raw=True))

    def test_mute_gate_in_public_chat(self) -> None:
        body = function_body("BOTC_ChatDo", raw=True)
        self.assertIn("BOTC_MuteAllow(p)", body)
        self.assertLess(body.index("BOTC_MuteAllow(p)"), body.index("BOTC_SpamAllow(p)"))

    def test_mute_countdown_in_tick(self) -> None:
        body = function_body("BOTC_GateCdTick", raw=True)
        self.assertIn("g_muteP[p] = g_muteP[p] - 1;", body)

    def test_storyteller_button_says_mute(self) -> None:
        body = function_body("BOTC_PickOpen", raw=True)
        self.assertIn('StringToText("禁言")', body)
        self.assertLess(body.index('StringToText("禁言")'), body.index('StringToText("解除屏蔽")'))

    def test_new_dialogs_built(self) -> None:
        body = function_body("BOTC_Init", raw=True)
        self.assertIn("BOTC_BuildObsKickAsk();", body)
        self.assertIn("BOTC_BuildMute();", body)

    def test_click_dispatch_before_phase_lock(self) -> None:
        body = function_body("BOTC_ClickDo", raw=True)
        self.assertIn("BOTC_PlayerAdminClick(p, c)", body)
        self.assertLess(body.index("BOTC_PlayerAdminClick(p, c)"), body.index("if (g_phase != 0) {"))

    def test_mute_dialog_uses_pulldown_with_five_options(self) -> None:
        body = function_body("BOTC_BuildMute", raw=True)
        self.assertIn("c_triggerControlTypePulldown", body)
        self.assertEqual(body.count("DialogControlAddItem"), 5)
        self.assertIn('"1 分钟（默认）"', body)
        self.assertIn('"5 分钟"', body)


if __name__ == "__main__":
    unittest.main()
