"""全体指认（功能二）回归检查（2026-12-22；2026-12-26 增加 5 秒公聊预告）。

覆盖：
  0. 点按钮先在公聊预告「5 秒后开始」，5 秒（10 拍）后才进 10 秒倒计时（2026-12-26）；
  1. 说书人工具面板入口 → 10 秒倒计时 → 存活玩家点「别的玩家」（不能点自己）；
  2. 结束后公聊按得票数从高到低公布，0 票不显示，公聊不公布谁投给谁，明细只进日志；
  3. 纯记录：不触发任何角色能力、不改胜负与状态；
  4. 复用炸弹人「全员同时点选 + 座位票数」，但结束后恢复被强制打开的魔典（原本没看的关回去）；
  5. 边界：未开始 / 夜间 / 非白天自由阶段不可用，重复点击不叠加，换座与退出按座位实时计算，
     全员 0 票时给一句提示。

行为用例用 galaxy_lite 直接执行脚本里的真实函数体；接线与顺序做源码结构断言。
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

TELLER = 1


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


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


def strip_fixed_literals(text: str) -> str:
    """galaxy_lite 不认 `10.0` 这类定点字面量：只把整数值的定点数写成整数。"""
    return re.sub(r"(?<![\w.])(\d+)\.0(?![\d])", r"\1", text)


def function_body(name: str) -> str:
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


def function_body_code(name: str) -> str:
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
    """全体指认用到的全局状态 + 桩函数。"""

    def __init__(self, seats: tuple = tuple(range(2, 9)), dead: tuple = ()) -> None:
        self.notices: list[str] = []
        self.public: list[str] = []
        self.vote_lines: list[str] = []
        self.logs: list[str] = []
        self.pm: list[str] = []
        self.timers: list[float] = []
        self.timer_stops: int = 0
        self.grim_shown: dict[int, bool] = {}
        self.seat_on = Array(14, "g_seatOn")
        self.dead = Array(14, "g_deadShown")
        self.who = Array(14, "g_who")
        self.grim_on = Array(14, "g_grimOn")
        for q in seats:
            self.seat_on.set(q, True)
            self.who.set(q, q)
            self.grim_on.set(q, False)
        for q in dead:
            self.dead.set(q, True)
        self.scope = {
            "g_teller": TELLER,
            "g_started": True,
            "g_gameOver": False,
            "g_isNight": False,
            "g_phase": 0,
            "g_chatMode": 2,
            "g_cultOn": False,
            "g_boomVoteOn": False,
            "g_pointOn": False,
            "g_pointWaitSec": 0,
            "g_fidStage": 0,
            "g_pointVote": Array(14, "g_pointVote"),
            "g_pointCount": Array(14, "g_pointCount"),
            "g_pointGrim": Array(14, "g_pointGrim"),
            "g_seatOn": self.seat_on,
            "g_deadShown": self.dead,
            "g_who": self.who,
            "g_grimOn": self.grim_on,
            "g_cdDlg": 1,
            "g_cdLbl": 2,
            "g_grimDlg": 3,
            "g_tVote": 4,
            "c_timeGame": 0,
            "g_sfxCountName": "count",
        }

    def funcs(self) -> dict:
        scope = self.scope

        def dialog_set_visible(dlg, group, on):
            # 只记录魔典显隐：group 这里就是被打开 / 关闭的那个物理玩家
            self.grim_shown[group] = bool(on)

        def notice(p, s):
            self.notices.append(s)

        return {
            "BOTC_Notice": notice,
            "BOTC_PublicDead": lambda q: bool(self.dead.get(q)),
            "BOTC_PosOf": lambda p: p,
            "BOTC_SeatPid": lambda q: q,
            "BOTC_SeatGroup": lambda q: q,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_CdImg": lambda s: "cd.dds",
            "BOTC_BigNotice": lambda s: None,
            "BOTC_PlaySfx": lambda s: None,
            "BOTC_PeriodStr": lambda: "第1天",
            "BOTC_PubAnnounce": lambda s: self.public.append(s),
            "BOTC_PubVoteLine": lambda s, k: self.vote_lines.append(s),
            "BOTC_VoteLogAdd": lambda s: self.logs.append(s),
            "BOTC_PmStore": lambda p, s: self.pm.append(s),
            "IntToString": lambda n: str(n),
            "DialogSetVisible": dialog_set_visible,
            "DialogControlSetVisible": lambda *a: None,
            "libNtve_gf_SetDialogItemImage": lambda *a: None,
            "libNtve_gf_StopTimer": self._stop_timer,
            "TimerStart": lambda t, sec, rep, kind: self.timers.append(sec),
            "PlayerGroupAll": lambda: 0,
            "PlayerGroupSingle": lambda p: p,
            # 5 秒预告数完后由 tick 调进真正的 10 秒倒计时
            "BOTC_PointBegin": lambda: self.run("BOTC_PointBegin", [], []),
        }

    def _stop_timer(self, t) -> None:
        self.timer_stops += 1

    def run(self, name: str, params=None, args=()):
        return run_function_body(
            function_body(name), self.scope, self.funcs(), params=params, args=args
        )

    def start(self):
        """点【全体指认】按钮：只发 5 秒公聊预告。"""
        self.run("BOTC_PointStart", [], [])

    def tick(self):
        """0.5 秒一拍：推进 5 秒预告。"""
        self.run("BOTC_PointWaitTick", [], [])

    def begin(self, seconds: int = 5):
        """点到预告走完、正式进入 10 秒倒计时。"""
        self.start()
        for _ in range(seconds * 2):
            self.tick()

    def pick(self, p: int, q: int):
        self.run("BOTC_PointPick", ["p", "q"], [p, q])

    def end(self):
        self.run("BOTC_PointEnd", [], [])


class MassPointingStartTests(unittest.TestCase):
    """发起、5 秒预告与边界。"""

    def test_click_announces_five_second_notice(self) -> None:
        env = _Env()
        env.start()
        self.assertEqual(len(env.public), 1, "先用公聊提醒全场")
        self.assertIn("5 秒后开始全体指认", env.public[0])
        self.assertIn("魔典上选择你指认的玩家座位", env.public[0])
        self.assertEqual(env.scope["g_pointWaitSec"], 10, "10 拍 = 5 秒")
        self.assertFalse(env.scope["g_pointOn"], "预告期间还没进入指认")
        self.assertEqual(env.timers, [], "预告期间不能起 10 秒倒计时")
        self.assertEqual(env.grim_shown, {}, "预告期间不能先打开魔典")

    def test_countdown_starts_only_after_five_seconds(self) -> None:
        env = _Env()
        env.begin()
        self.assertTrue(env.scope["g_pointOn"])
        self.assertEqual(env.timers, [10], "5 秒预告结束后才是原来的 10 秒倒计时")
        self.assertEqual(env.scope["g_pointWaitSec"], 0)
        self.assertEqual(env.scope["g_pointVote"].get(2), 0)
        self.assertIn(2, env.grim_shown, "要给在座存活玩家打开魔典才能点座位")

    def test_wait_tick_decrements_one_half_second(self) -> None:
        env = _Env()
        env.start()
        env.tick()
        self.assertEqual(env.scope["g_pointWaitSec"], 9)
        self.assertFalse(env.scope["g_pointOn"], "只过 0.5 秒，还不到指认")
        for _ in range(9):
            env.tick()
        self.assertTrue(env.scope["g_pointOn"])

    def test_pick_ignored_during_wait(self) -> None:
        env = _Env()
        env.start()
        env.pick(2, 5)
        self.assertEqual(env.scope["g_pointVote"].get(2), 0, "预告期间点座位不记账")

    def test_repeat_click_during_wait_does_not_restack(self) -> None:
        env = _Env()
        env.start()
        env.tick()
        env.start()
        self.assertEqual(env.scope["g_pointWaitSec"], 9, "重复点击不能重置 5 秒预告")
        self.assertEqual(len(env.public), 1, "不能重复播公聊预告")
        self.assertIn("5 秒预告还在进行", env.notices[-1])

    def test_cancelled_when_conditions_change_during_wait(self) -> None:
        env = _Env()
        env.start()
        env.scope["g_isNight"] = True
        for _ in range(10):
            env.tick()
        self.assertFalse(env.scope["g_pointOn"], "预告期间入夜就作废")
        self.assertEqual(env.timers, [], "不能起 10 秒倒计时")
        self.assertEqual(env.grim_shown, {}, "不能打开魔典")
        self.assertIn("条件已变化", env.notices[-1])

    def test_cancelled_when_nomination_starts_during_wait(self) -> None:
        env = _Env()
        env.start()
        env.scope["g_phase"] = 4
        for _ in range(10):
            env.tick()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(env.timers, [])

    def test_repeat_click_does_not_stack(self) -> None:
        env = _Env()
        env.begin()
        env.pick(2, 5)
        env.start()
        self.assertEqual(len(env.timers), 1, "重复点击不能重新起倒计时")
        self.assertEqual(env.scope["g_pointVote"].get(2), 5, "重复点击不能清掉已经点好的票")
        self.assertIn("正在进行中", env.notices[-1])

    def test_rejected_before_game_start(self) -> None:
        env = _Env()
        env.scope["g_started"] = False
        env.start()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(env.scope["g_pointWaitSec"], 0, "条件不满足时不发预告")
        self.assertEqual(env.public, [])
        self.assertEqual(env.timers, [])

    def test_rejected_at_night(self) -> None:
        env = _Env()
        env.scope["g_isNight"] = True
        env.start()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(env.scope["g_pointWaitSec"], 0)
        self.assertIn("只在白天", env.notices[-1])

    def test_rejected_in_private_chat_stage(self) -> None:
        env = _Env()
        env.scope["g_chatMode"] = 1
        env.start()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertIn("公聊阶段", env.notices[-1])

    def test_rejected_during_vote_stage(self) -> None:
        env = _Env()
        env.scope["g_phase"] = 4
        env.start()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(env.scope["g_pointWaitSec"], 0)

    def test_rejected_while_bomb_vote_running(self) -> None:
        env = _Env()
        env.scope["g_boomVoteOn"] = True
        env.start()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(env.scope["g_pointWaitSec"], 0)

    def test_allowed_in_free_nomination_stage(self) -> None:
        env = _Env()
        env.scope["g_phase"] = 1
        env.begin()
        self.assertTrue(env.scope["g_pointOn"])


class MassPointingPickTests(unittest.TestCase):
    """点选：跨座位、不可选自己、退出与死亡。"""

    def test_pick_records_by_logical_seat(self) -> None:
        env = _Env()
        env.begin()
        env.pick(3, 6)
        self.assertEqual(env.scope["g_pointVote"].get(3), 6)
        self.assertIn("座位6", env.notices[-1])

    def test_cannot_point_at_self(self) -> None:
        env = _Env()
        env.begin()
        env.pick(4, 4)
        self.assertEqual(env.scope["g_pointVote"].get(4), 0)
        self.assertIn("不能指认自己", env.notices[-1])

    def test_repick_overwrites(self) -> None:
        env = _Env()
        env.begin()
        env.pick(2, 5)
        env.pick(2, 7)
        self.assertEqual(env.scope["g_pointVote"].get(2), 7, "只记最后一票")

    def test_dead_player_cannot_point(self) -> None:
        env = _Env(dead=(3,))
        env.begin()
        env.pick(3, 5)
        self.assertEqual(env.scope["g_pointVote"].get(3), 0)
        self.assertIn("存活玩家", env.notices[-1])

    def test_cannot_point_at_empty_seat(self) -> None:
        env = _Env(seats=(2, 3, 4, 5))
        env.begin()
        env.pick(2, 9)
        self.assertEqual(env.scope["g_pointVote"].get(2), 0)
        self.assertIn("在座", env.notices[-1])

    def test_pick_ignored_when_not_running(self) -> None:
        env = _Env()
        env.pick(2, 5)
        self.assertEqual(env.scope["g_pointVote"].get(2), 0)


class MassPointingEndTests(unittest.TestCase):
    """结束统计与公布口径。"""

    def _run_votes(self) -> _Env:
        env = _Env()
        env.begin()
        env.pick(2, 5)
        env.pick(3, 5)
        env.pick(4, 6)
        env.end()
        return env

    def test_counts_sorted_desc(self) -> None:
        env = self._run_votes()
        self.assertFalse(env.scope["g_pointOn"])
        self.assertEqual(len(env.vote_lines), 1)
        line = env.vote_lines[0]
        self.assertIn("座位5 2 票", line)
        self.assertIn("座位6 1 票", line)
        self.assertLess(line.index("座位5"), line.index("座位6"), "得票多的排前面")

    def test_zero_votes_hidden(self) -> None:
        env = self._run_votes()
        line = env.vote_lines[0]
        for seat in (2, 3, 4, 7, 8):
            self.assertNotIn(f"座位{seat} ", line, "0 票不显示")

    def test_public_line_does_not_reveal_who_voted_for_whom(self) -> None:
        env = self._run_votes()
        line = env.vote_lines[0]
        self.assertNotIn("→", line, "公聊不能公布谁投给谁")
        self.assertEqual(len(env.logs), 1, "明细要写进日志")
        self.assertIn("座位2→座位5", env.logs[0])
        self.assertIn("座位3→座位5", env.logs[0])
        self.assertIn("座位4→座位6", env.logs[0])
        self.assertTrue(env.pm, "同时给说书人一条私聊明细")
        self.assertIn("座位2→座位5", env.pm[-1])

    def test_all_zero_votes_gives_one_hint(self) -> None:
        env = _Env()
        env.begin()
        env.end()
        self.assertEqual(env.vote_lines, [], "0 票不公布票数")
        self.assertTrue(env.public, "要给一句提示")
        self.assertIn("没有人指认", env.public[-1])

    def test_vote_to_left_player_is_dropped(self) -> None:
        env = _Env()
        env.begin()
        env.pick(2, 6)
        env.seat_on.set(6, False)      # 中途退出：按座位实时计算
        env.end()
        self.assertIn("没有人指认", env.public[-1])

    def test_end_without_start_is_noop(self) -> None:
        env = _Env()
        env.end()
        self.assertEqual(env.vote_lines, [])
        self.assertEqual(env.public, [])

    def test_does_not_touch_roles_or_win(self) -> None:
        body = function_body("BOTC_PointEnd")
        for hook in ("BOTC_ExecToggleAt", "BOTC_ShowWin", "BOTC_DeathToggle", "BOTC_NomPick"):
            self.assertNotIn(hook, body, f"全体指认是纯记录：不得调用 {hook}")


class MassPointingGrimRestoreTests(unittest.TestCase):
    """魔典显隐：结束后只把原本没看的关回去。"""

    def test_restores_only_previously_closed_grim(self) -> None:
        env = _Env()
        env.grim_on.set(2, True)       # 座位 2 本来就在看魔典
        env.grim_on.set(3, False)      # 座位 3 原本关着
        env.begin()
        self.assertTrue(env.grim_on.get(2) and env.grim_on.get(3), "指认期间两个人都要能点座位")
        env.end()
        self.assertTrue(env.grim_on.get(2), "原本开着魔典的人结束后仍然开着")
        self.assertFalse(env.grim_on.get(3), "原本关着的人结束后要关回去")

    def test_keeps_grim_open_during_nomination(self) -> None:
        env = _Env()
        env.scope["g_phase"] = 1       # 提名阶段魔典本来就是强制打开的
        env.begin()
        env.end()
        self.assertTrue(env.grim_on.get(3), "提名阶段不能替玩家把魔典关掉")

    def test_teller_seat_not_closed(self) -> None:
        env = _Env(seats=(1, 2, 3))
        env.who.set(1, TELLER)
        env.begin()
        env.end()
        self.assertNotIn(TELLER, env.grim_shown, "说书人自己那一格不由指认开关")


class MassPointingScriptTests(unittest.TestCase):
    """源码守卫：入口、顺序、复位与互斥。"""

    def test_state_declared(self) -> None:
        source = load_script()
        for line in (
            "bool        g_pointOn;",
            "int         g_pointWaitSec;",
            "int[14]     g_pointVote;",
            "int[14]     g_pointCount;",
            "bool[14]    g_pointGrim;",
            "int         g_pointBtn;",
        ):
            self.assertIn(line, source)

    def test_button_on_teller_tools_panel(self) -> None:
        body = function_body("BOTC_BuildSpec")
        self.assertIn('"全体指认"', body)
        self.assertIn("g_pointBtn = BOTC_NewButton(g_specDlg", body)

    def test_click_dispatch_only_for_teller(self) -> None:
        body = function_body_code("BOTC_ClickDo")
        at = body.index("if (c == g_pointBtn)")
        block = body[at : at + 200]
        self.assertIn("BOTC_PointStart();", block)
        self.assertIn("if (p == g_teller)", block)

    def test_seat_pick_precedes_bomb_vote_branch(self) -> None:
        body = function_body_code("BOTC_ClickDo")
        point_at = body.index("if (g_pointOn)")
        bomb_at = body.index("if (g_boomVoteOn)")
        self.assertLess(point_at, bomb_at, "全体指认必须排在炸弹人指向投票之前")
        self.assertIn("BOTC_PointPick(p, q);", body)

    def test_countdown_render_supports_pointing(self) -> None:
        body = function_body_code("BOTC_CdRender")
        self.assertIn("g_pointOn", body)

    def test_timer_branch_order(self) -> None:
        body = function_body_code("BOTC_VoteTimer_Func")
        point_at = body.index("BOTC_PointEnd();")
        bomb_at = body.index("BOTC_BoomVoteEnd();")
        self.assertLess(point_at, bomb_at, "顺序错会把指认当成炸弹人结算")

    def test_nom_reset_clears_state(self) -> None:
        body = function_body_code("BOTC_NomReset")
        self.assertIn("g_pointOn = false;", body)
        self.assertIn("g_pointWaitSec = 0;", body)
        self.assertIn("g_pointVote[i] = 0;", body)
        self.assertIn("g_pointCount[i] = 0;", body)
        self.assertIn("g_pointGrim[i] = false;", body)

    def test_bomb_vote_start_ends_pointing_first(self) -> None:
        body = function_body_code("BOTC_BoomVoteStart")
        self.assertIn("BOTC_PointEnd();", body)

    def test_nomination_start_ends_pointing_first(self) -> None:
        for name in ("BOTC_NomWant", "BOTC_TellerNomWant"):
            body = function_body_code(name)
            self.assertIn("BOTC_PointEnd();", body, f"{name} 开始新提名前要先收掉正在进行的指认")

    def test_point_begin_clears_previous_round(self) -> None:
        body = function_body_code("BOTC_PointBegin")
        self.assertIn("g_pointVote[i] = 0;", body)
        self.assertIn("g_pointCount[i] = 0;", body)
        self.assertIn("g_pointGrim[i] = false;", body)

    def test_wait_tick_wired_into_half_second_tick(self) -> None:
        tick = function_body_code("BOTC_Tick_Func")
        self.assertIn("BOTC_PointWaitTick();", tick, "5 秒预告必须挂在 0.5 秒 tick 上")

    def test_wait_tick_counts_ten_beats_then_begins(self) -> None:
        body = function_body_code("BOTC_PointWaitTick")
        self.assertIn("g_pointWaitSec = g_pointWaitSec - 1;", body)
        self.assertIn("BOTC_PointBegin();", body)

    def test_start_announces_in_public_chat(self) -> None:
        body = function_body("BOTC_PointStart")
        self.assertIn("g_pointWaitSec = 10;", body, "10 拍 = 5 秒")
        self.assertIn("BOTC_PubAnnounce(", body, "预告必须走公聊")
        self.assertIn("5 秒后开始全体指认", body)
        self.assertNotIn("TimerStart(", body, "5 秒预告期间不能起 10 秒倒计时")


if __name__ == "__main__":
    unittest.main()
