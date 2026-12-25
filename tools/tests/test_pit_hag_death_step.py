"""麻脸巫婆（67）「生死无常」插入夜序回归（2026-12-25）。

用户口径：
  - 说书人决定死亡的那次弹窗（原第②步「生死无常 · 造成死亡」）改为在她创造恶魔、
    结束本次唤醒之后、唤醒下一个玩家之前插入一个夜序再弹出；
  - 「阻止恶魔死亡」（第①步）的时机保持不变，仍在所有恶魔行动结束之后。

覆盖：
  1. BOTC_HagDemonCheck 记下造出恶魔的麻脸巫婆座位（g_hagEarlySeat），并保留本夜幂等守卫；
  2. BOTC_HagDeathStepOpen 只开「造成死亡」多选，藏掉第①步的【全部阻止】按钮；
  3. BOTC_HagDeathStepResolve 只落地额外死亡（token 93），不动 g_hagNoDemonKill / g_hagCand；
  4. 插入夜序已做过「造成死亡」时，第①步候选为 0 不会再弹第②步；
  5. BOTC_AutoWakeNext 里插入步骤排在「阻止恶魔死亡」之前，插入键跟随她的唤醒位次，
     插入队列座位（bestOrd 清 0）与手动唤醒不被越过；
  6. 圆桌提交 / 点座位 / 跨夜与换局重置都认这套新状态。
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
HAG = 67
HAG_SEAT = 6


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
    start, end = function_span(name)
    return strip_comments(raw_source()[start:end])


class _FuncTable:
    """未登记的函数一律返回 0（= 假），避免每个用例都写满无关桩。"""

    def __init__(self, table: dict) -> None:
        self.table = table

    def __contains__(self, name: str) -> bool:
        return True

    def __getitem__(self, name: str):
        return self.table.get(name, lambda *args: 0)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


def hag_scope(night: int = 3) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_nightNum": night,
        "g_seatOn": seat_on,
        "g_roleName": Array(1001, "g_roleName"),
        "g_hagActor": HAG_SEAT,
        "g_hagEarlyNight": 0,
        "g_hagEarlySeat": 0,
        "g_hagEarlyOpen": False,
        "g_hagPhase": False,
        "g_hagNoDemonKill": False,
        "g_hagJudgeNight": 0,
        "g_hagExtraN": 0,
        "g_hagExtraList": Array(12, "g_hagExtraList"),
        "g_hagCand": Array(14, "g_hagCand"),
        "g_hagCandSrc": Array(14, "g_hagCandSrc"),
        "g_hagCandRole": Array(14, "g_hagCandRole"),
        "g_hagBlocked": Array(14, "g_hagBlocked"),
        "g_hagCandN": 0,
        "g_hagAllBlock": False,
        "g_taotieTitle": 0,
        "g_taotieHagAll": 0,
        "g_taotieDlg": 0,
        "g_taotieOpen": Array(14, "g_taotieOpen"),
        "g_skillPicking": Array(14, "g_skillPicking"),
    }


class HagDemonCheckTests(unittest.TestCase):
    def run_check(self, role: int, actor: int, night: int = 3, armed: bool = False, phase: bool = False):
        pm = _Recorder()
        scope = hag_scope(night)
        scope["role"] = role
        scope["g_hagActor"] = actor
        scope["g_hagNoDemonKill"] = armed
        scope["g_hagPhase"] = phase
        funcs = _FuncTable(
            {
                "BOTC_RoleTeam": lambda r: 3 if r in (43, 44, 45, 46, 69, 70, 71) else 0,
                "BOTC_SeatOfRole": lambda r: HAG_SEAT if r == HAG else 0,
                "BOTC_PmStore": pm,
            }
        )
        run_function_body(function_body("BOTC_HagDemonCheck"), scope, funcs)
        return scope, pm

    def test_records_the_hag_seat_for_the_inserted_step(self) -> None:
        scope, pm = self.run_check(44, HAG_SEAT)
        self.assertTrue(scope["g_hagNoDemonKill"])
        self.assertEqual(scope["g_hagEarlySeat"], HAG_SEAT)
        self.assertTrue(any("生死无常 · 造成死亡" in str(msg) for _, msg in pm.calls))

    def test_falls_back_to_the_pit_hag_role_seat(self) -> None:
        scope, _ = self.run_check(44, 0)
        self.assertEqual(scope["g_hagEarlySeat"], HAG_SEAT)

    def test_non_demon_role_does_not_arm(self) -> None:
        scope, pm = self.run_check(0, HAG_SEAT)
        self.assertFalse(scope["g_hagNoDemonKill"])
        self.assertEqual(pm.calls, [])

    def test_same_night_judged_flag_still_wins(self) -> None:
        scope = hag_scope(3)
        scope["role"] = 44
        scope["g_hagActor"] = HAG_SEAT
        scope["g_hagJudgeNight"] = 3
        pm = _Recorder()
        funcs = _FuncTable(
            {
                "BOTC_RoleTeam": lambda r: 3,
                "BOTC_SeatOfRole": lambda r: HAG_SEAT,
                "BOTC_PmStore": pm,
            }
        )
        run_function_body(function_body("BOTC_HagDemonCheck"), scope, funcs)
        self.assertFalse(scope["g_hagNoDemonKill"])
        self.assertEqual(scope["g_hagEarlySeat"], 0)


class HagDeathStepOpenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HagDeathStepOpen")

    def test_opens_the_taotie_panel_and_hides_block_all(self) -> None:
        scope = hag_scope(4)
        seen: dict[str, list] = {"taotie": [], "visible": [], "notice": [], "pm": [], "title": []}
        funcs = _FuncTable(
            {
                "BOTC_TaotieOpen": lambda p: seen["taotie"].append(p),
                "libNtve_gf_SetDialogItemText": lambda item, text, group: seen["title"].append(text),
                "StringToText": lambda s: s,
                "PlayerGroupSingle": lambda p: p,
                "DialogControlSetVisible": lambda item, group, flag: seen["visible"].append(flag),
                "BOTC_Notice": lambda p, msg: seen["notice"].append(msg),
                "BOTC_PmStore": lambda p, msg: seen["pm"].append(msg),
            }
        )
        run_function_body(self.body, scope, funcs)
        self.assertEqual(seen["taotie"], [1])
        self.assertEqual(seen["visible"], [False])          # 【全部阻止】只在第①步显示
        self.assertEqual(scope["g_hagEarlyNight"], 4)
        self.assertTrue(scope["g_hagEarlyOpen"])
        self.assertTrue(scope["g_hagPhase"])
        self.assertIn("造成死亡", str(seen["notice"][0]))
        self.assertIn("阻止恶魔死亡", str(seen["notice"][0]))

    def test_resets_leftover_extra_list(self) -> None:
        scope = hag_scope(4)
        scope["g_hagExtraN"] = 2
        scope["g_hagExtraList"].set(0, 5)
        funcs = _FuncTable({"StringToText": lambda s: s, "PlayerGroupSingle": lambda p: p})
        run_function_body(self.body, scope, funcs)
        self.assertEqual(scope["g_hagExtraN"], 0)
        self.assertEqual(scope["g_hagExtraList"].get(0), 0)


class HagDeathStepResolveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HagDeathStepResolve")

    def run_resolve(self, picks: list[int], dead: set[int] | None = None):
        scope = hag_scope(3)
        scope["g_hagPhase"] = True
        scope["g_hagEarlyOpen"] = True
        scope["g_hagEarlyNight"] = 3
        scope["g_hagNoDemonKill"] = True
        scope["g_hagCand"].set(9, True)
        scope["g_hagCandN"] = 1
        scope["g_hagExtraN"] = len(picks)
        for index, seat in enumerate(picks):
            scope["g_hagExtraList"].set(index, seat)
        killed: list[int] = []
        pm = _Recorder()
        funcs = _FuncTable(
            {
                "BOTC_SeatDead": lambda q: q in (dead or set()),
                "BOTC_MarkDeathByTok": lambda q, t: killed.append((q, t)),
                "BOTC_NameStr": lambda q: f"座位{q}",
                "BOTC_PmStore": pm,
                "BOTC_CheckWin": lambda: None,
            }
        )
        run_function_body(self.body, scope, funcs)
        return scope, killed, pm

    def test_kills_only_the_chosen_alive_seats(self) -> None:
        scope, killed, pm = self.run_resolve([4, 7, 7], dead={7})
        self.assertEqual(killed, [(4, 93)])
        self.assertTrue(any("死于她的能力" in str(msg) for _, msg in pm.calls))

    def test_keeps_the_demon_knife_state_for_phase_one(self) -> None:
        scope, _, _ = self.run_resolve([4])
        self.assertTrue(scope["g_hagNoDemonKill"])          # 恶魔刀仍然延后
        self.assertTrue(scope["g_hagCand"].get(9))          # 候选目标不清
        self.assertEqual(scope["g_hagCandN"], 1)
        self.assertFalse(scope["g_hagEarlyOpen"])
        self.assertFalse(scope["g_hagPhase"])
        self.assertEqual(scope["g_hagExtraN"], 0)

    def test_empty_selection_still_closes_the_step(self) -> None:
        scope, killed, pm = self.run_resolve([])
        self.assertEqual(killed, [])
        self.assertFalse(scope["g_hagEarlyOpen"])
        self.assertFalse(scope["g_hagPhase"])
        self.assertTrue(any("没有额外造成任何死亡" in str(msg) for _, msg in pm.calls))


class HagDeathStepSkipTests(unittest.TestCase):
    """面板没选完就点【唤醒下一个】＝ 跳过这一步（不拦阻）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HagDeathStepSkip")

    def run_skip(self, picks: list[int] | None = None, night: int = 3):
        scope = hag_scope(night)
        scope["g_hagPhase"] = True
        scope["g_hagEarlyOpen"] = True
        scope["g_hagEarlyNight"] = night
        scope["g_hagNoDemonKill"] = True
        scope["g_hagCand"].set(9, True)
        scope["g_hagCandN"] = 1
        scope["g_taotieOpen"].set(TELLER, True)
        scope["g_skillPicking"].set(1, True)
        chosen = [4, 7] if picks is None else picks
        scope["g_hagExtraN"] = len(chosen)
        for index, seat in enumerate(chosen):
            scope["g_hagExtraList"].set(index, seat)
        killed: list[int] = []
        pm = _Recorder()
        funcs = _FuncTable(
            {
                "BOTC_MarkDeathByTok": lambda q, t: killed.append((q, t)),
                "BOTC_PmStore": pm,
                "PlayerGroupSingle": lambda p: p,
                "DialogSetVisible": lambda dlg, group, flag: None,
                "DialogControlSetVisible": lambda item, group, flag: None,
                "BOTC_CheckWin": lambda: None,
            }
        )
        run_function_body(self.body, scope, funcs)
        return scope, killed, pm

    def test_skips_without_killing_anyone(self) -> None:
        scope, killed, pm = self.run_skip()
        self.assertEqual(killed, [])                        # 已选中的也不落地
        self.assertEqual(scope["g_hagExtraN"], 0)
        self.assertEqual(scope["g_hagExtraList"].get(0), 0)
        self.assertTrue(any("视为跳过" in str(msg) for _, msg in pm.calls))

    def test_closes_the_panel(self) -> None:
        scope, _, _ = self.run_skip()
        self.assertFalse(scope["g_taotieOpen"].get(TELLER))
        self.assertFalse(scope["g_skillPicking"].get(1))
        self.assertFalse(scope["g_hagEarlyOpen"])
        self.assertFalse(scope["g_hagPhase"])

    def test_marks_the_step_done_for_the_night(self) -> None:
        scope, _, _ = self.run_skip(night=3)
        self.assertEqual(scope["g_hagEarlyNight"], 3)       # 同夜不再重复插入
        self.assertTrue(scope["g_hagNoDemonKill"])          # 恶魔刀仍进「阻止恶魔死亡」
        self.assertTrue(scope["g_hagCand"].get(9))
        self.assertEqual(scope["g_hagCandN"], 1)

    def test_next_night_can_insert_again(self) -> None:
        scope, _, _ = self.run_skip(night=3)
        scope["g_nightNum"] = 4
        self.assertNotEqual(scope["g_hagEarlyNight"], scope["g_nightNum"])


class HagPhase1AfterEarlyStepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_HagPhase1Open")

    def run_phase1(self, cand_n: int, early_night: int, night: int = 3):
        scope = hag_scope(night)
        scope["g_hagCandN"] = cand_n
        scope["g_hagEarlyNight"] = early_night
        phase2 = _Recorder()
        cleared = _Recorder()
        win = _Recorder()
        pm = _Recorder()
        funcs = _FuncTable(
            {
                "BOTC_PmStore": pm,
                "BOTC_HagPhase2Open": phase2,
                "BOTC_HagPhaseClear": cleared,
                "BOTC_CheckWin": win,
                "BOTC_TaotieOpen": lambda p: None,
                "BOTC_Notice": lambda p, msg: None,
                "BOTC_NameStr": lambda q: f"座位{q}",
                "StringToText": lambda s: s,
                "PlayerGroupSingle": lambda p: p,
                "DialogControlSetVisible": lambda a, b, c: None,
                "StringLength": lambda s: len(s),
            }
        )
        run_function_body(self.body, scope, funcs)
        return scope, phase2, cleared, win, pm

    def test_no_candidate_after_the_early_step_skips_phase_two(self) -> None:
        scope, phase2, cleared, win, pm = self.run_phase1(0, 3)
        self.assertEqual(phase2.calls, [])                  # 不再重复弹「造成死亡」
        self.assertEqual(len(cleared.calls), 1)
        self.assertEqual(len(win.calls), 1)
        self.assertFalse(scope["g_hagNoDemonKill"])
        self.assertTrue(any("已在插入的夜序里结算过" in str(msg) for _, msg in pm.calls))

    def test_no_candidate_without_the_early_step_still_opens_phase_two(self) -> None:
        scope, phase2, cleared, _, _ = self.run_phase1(0, 0)
        self.assertEqual(len(phase2.calls), 1)              # 召唤师那一路保持原样
        self.assertEqual(cleared.calls, [])

    def test_phase_one_still_marks_the_night_for_idempotency(self) -> None:
        scope, _, _, _, _ = self.run_phase1(1, 3)
        self.assertEqual(scope["g_hagJudgeNight"], 3)


class WiringTests(unittest.TestCase):
    def test_inserted_step_runs_before_the_block_demon_step(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("BOTC_HagDeathStepOpen();", body)
        self.assertLess(
            body.index("BOTC_HagDeathStepOpen();"),
            body.index("BOTC_HagPhase1Open();"),
            "「造成死亡」的插入夜序必须排在「阻止恶魔死亡」那一步之前",
        )

    def test_inserted_step_uses_the_hag_wake_key(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("BOTC_WakeKeyOfSeat(g_hagEarlySeat)", body)
        self.assertIn("g_hagEarlyNight != g_nightNum", body)
        self.assertIn("bestOrd > 0 && bestOrd >= hagOrd2", body)

    def test_block_demon_step_timing_is_untouched(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("bestOrd >= 7000 || best < 2", body)

    def test_wake_button_skips_instead_of_blocking(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("BOTC_HagDeathStepSkip();", body)
        self.assertNotIn("先在【生死无常 · 造成死亡】面板里", body)
        self.assertLess(
            body.index("BOTC_HagDeathStepSkip();"),
            body.index("g_wakeCd = 2;"),
            "跳过必须在冷却与唤醒之前处理，才能继续唤醒下一位",
        )

    def test_submit_routes_the_inserted_step_first(self) -> None:
        body = function_body("BOTC_TaotieSubmit")
        self.assertLess(
            body.index("g_hagEarlyOpen && cp == g_teller"),
            body.index("g_hagPhase && cp == g_teller"),
            "插入夜序的提交必须先于第①步 / 第②步的旧分支",
        )
        self.assertIn("BOTC_HagDeathStepResolve();", body)

    def test_seat_click_restriction_covers_the_inserted_step(self) -> None:
        body = function_body("BOTC_TaotieToggle")
        self.assertIn("g_hagEarlyOpen || (g_hagPhase && g_hagCandN <= 0)", body)

    def test_phase_one_submit_does_not_reopen_phase_two(self) -> None:
        body = function_body("BOTC_TaotieSubmit")
        self.assertIn("g_hagEarlyNight == g_nightNum", body)

    def test_block_all_does_not_reopen_phase_two(self) -> None:
        body = function_body("BOTC_HagAllClick")
        self.assertIn("g_hagEarlyNight == g_nightNum", body)
        self.assertLess(
            body.index("g_hagEarlyNight == g_nightNum"),
            body.index("BOTC_HagPhase2Open();"),
            "【全部阻止】之后也要跳过已做过的「造成死亡」",
        )

    def test_night_and_game_reset_clear_the_inserted_step(self) -> None:
        for name in ("BOTC_NightSkillReset", "BOTC_ResetGameVars"):
            body = function_body(name)
            self.assertIn("g_hagEarlyNight = 0;", body, name)
            self.assertIn("g_hagEarlyOpen = false;", body, name)


if __name__ == "__main__":
    unittest.main()
