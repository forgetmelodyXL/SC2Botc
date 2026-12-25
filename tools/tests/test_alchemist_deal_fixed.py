"""炼金术士（95）· 普通借用改成配板定死（用户 2026-12-25）。

落地口径：
    · 随机配板抽到的爪牙能力在配板阶段写入借用记录 + 说书人真值行，说书人魔典显示借来的爪牙并挂
      「是炼金术士」token 123；
    · 玩家自己那份魔典只显示炼金术士（BOTC_ConfirmDeal 按真身回读 95）；
    · 首夜第 7 位（95 自己的首夜位次）由 BOTC_NonWakeOrderStep 的 BOTC_AlchemistInfoNight 节点
      私聊告知本人，不唤醒、不占唤醒位；手动唤醒时 BOTC_WakeApply 补一次（g_alcInfoDone 幂等）；
    · 之后按借来爪牙的夜序唤醒（BOTC_NightOrderOf 读说书人真值行），能力按真实持有生效；
    · 说书人「替他挑一只爪牙」的面板（旧 BOTC_AlcBorrowOpen / 模式 21）已整块删除，也没有首夜改选；
    · 炼金术士仍然是镇民：不进互认 / 爪牙计数 / 传位 / 梼杌献祭，换座与清理都要跟着走。

行为用例在 galaxy_lite 里执行脚本真实函数体；接线用源码结构断言锁定。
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
ALCHEMIST = 95
SUMMONER = 150
WIDOW = 75
WIZARD = 98
BARON = 20
DRUNK_ROLE = 14
TOK_ALCHEMIST = 123
TOKEN_SLOTS = 14 * 14 * 256
SEAT = 5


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


def body_of(name: str) -> str:
    start, end = function_span(name)
    return raw_source()[start:end]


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


def run(name: str, scope: dict, funcs: dict | None = None, params=None, args=()):
    scope.update(funcs or {})
    return run_function_body(function_body(name), scope, scope, params=params, args=args)


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)

    def texts(self) -> str:
        return "".join(str(call[1]) for call in self.calls if len(call) > 1)


def _role_names() -> Array:
    names = Array(200, "g_roleName")
    names.set(WIDOW, "寡妇")
    names.set(WIZARD, "巫师")
    names.set(BARON, "男爵")
    names.set(ALCHEMIST, "炼金术士")
    names.set(SUMMONER, "召唤师")
    return names


def base_scope(truth: dict[int, int] | None = None) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    scope = {
        "g_teller": TELLER,
        "g_seatOn": seat_on,
        "g_roleName": _role_names(),
        "g_mark": Array(14 * 14, "g_mark"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
        "g_alcJinxFixed": False,
        "g_alcJinxRole": -1,
        "g_alcJinxSeat": 0,
        "g_alcSummonerSeat": 0,
        "g_alcStageSeat": 0,
        "g_alcStageBy": 0,
        "_truth": truth or {},
    }
    return scope


def info_night(scope: dict, *, summoner: bool = False, dead=(), truth: dict | None = None):
    """跑真实的 BOTC_AlchemistInfoNight，返回 (结果, 玩家私聊, 说书人私聊)。"""
    if truth is not None:
        scope["_truth"] = truth
    info = _Recorder()
    pm = _Recorder()
    funcs = {
        "BOTC_AlcSummonerJinx": lambda: summoner,
        "BOTC_SeatDead": lambda q: q in dead,
        "BOTC_SeatTrueRole": lambda q: int(scope["_truth"].get(q, -1)),
        "BOTC_InfoSeat": info,
        "BOTC_PmStore": pm,
        "BOTC_NameStr": lambda q: f"座位{q}",
    }
    result = bool(run("BOTC_AlchemistInfoNight", scope, funcs))
    return result, info, pm


class InfoNightTest(unittest.TestCase):
    """【首夜第 7 位告知】四种固定路径的文案与幂等。"""

    def test_borrowed_minion_is_reported(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = SEAT
        scope["g_alcBorrowBy"].set(SEAT, WIZARD + 1)
        scope["g_tokOn"].set(((TELLER * 14) + SEAT) * 256 + TOK_ALCHEMIST, True)
        ok, info, pm = info_night(scope)
        self.assertTrue(ok)
        self.assertEqual(info.calls[0][1], "【信息】你得知巫师")
        self.assertIn("巫师", pm.texts())

    def test_jinx_text_has_no_presence_leak(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = SEAT
        scope["g_alcJinxRole"] = WIDOW
        ok, info, _ = info_night(scope)
        self.assertTrue(ok)
        text = info.calls[0][1]
        self.assertEqual(text, "【信息】你本应获得寡妇的能力")
        for banned in ("在场", "不在场", "没有获得"):
            self.assertNotIn(banned, text)

    def test_summoner_jinx_is_reported(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcSummonerSeat"] = SEAT
        ok, info, _ = info_night(scope, summoner=True)
        self.assertTrue(ok)
        self.assertEqual(info.calls[0][1], "【信息】你得知召唤师")

    def test_stage_ability_is_reported(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcStageSeat"] = SEAT
        scope["g_alcStageBy"] = BARON + 1
        scope["g_alcBorrowBy"].set(SEAT, BARON + 1)
        ok, info, _ = info_night(scope)
        self.assertTrue(ok)
        self.assertEqual(info.calls[0][1], "【信息】你得知男爵")

    def test_fallback_scans_borrowed_record(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcBorrowBy"].set(SEAT, WIDOW + 1)
        ok, info, _ = info_night(scope)
        self.assertTrue(ok)
        self.assertEqual(info.calls[0][1], "【信息】你得知寡妇")

    def test_drunk_pretending_alchemist_is_silent(self) -> None:
        scope = base_scope({SEAT: DRUNK_ROLE})
        scope["g_alcBorrowBy"].set(SEAT, WIZARD + 1)
        ok, info, _ = info_night(scope)
        self.assertFalse(ok)
        self.assertEqual(info.calls, [])

    def test_dead_alchemist_is_silent(self) -> None:
        scope = base_scope({SEAT: ALCHEMIST})
        scope["g_alcBorrowBy"].set(SEAT, WIZARD + 1)
        ok, info, _ = info_night(scope, dead=(SEAT,))
        self.assertFalse(ok)
        self.assertEqual(info.calls, [])

    def test_no_alchemist_returns_false(self) -> None:
        scope = base_scope({})
        ok, info, _ = info_night(scope)
        self.assertFalse(ok)
        self.assertEqual(info.calls, [])


class MinionBottomLineTest(unittest.TestCase):
    """【炼金术士仍是镇民】BOTC_SeatIsMinion 不能把借到爪牙的他算成爪牙。"""

    def _is_minion(self, mark_role: int, true_role: int) -> bool:
        scope = base_scope({SEAT: true_role})
        scope["g_mark"].set((TELLER * 14) + SEAT, mark_role + 1)
        funcs = {
            "BOTC_SeatTrueRole": lambda q: true_role,
            "BOTC_RoleTeam": lambda r: 2 if r in (WIDOW, 42, 75, 93) else 0,
        }
        return bool(run("BOTC_SeatIsMinion", scope, funcs, ["q"], [SEAT]))

    def test_alchemist_with_borrowed_minion_mark_is_not_minion(self) -> None:
        self.assertFalse(self._is_minion(WIDOW, ALCHEMIST))

    def test_real_minion_is_still_minion(self) -> None:
        self.assertTrue(self._is_minion(WIDOW, WIDOW))

    def test_caretaker_small_baby_keeps_minion_view(self) -> None:
        # 小怪宝的照看者真身被登记成 112，但魔典行仍是爪牙 → 仍按爪牙算（保持原口径）
        self.assertTrue(self._is_minion(WIDOW, 112))


class WiringTest(unittest.TestCase):
    """首夜节点、手动兜底、自己那份魔典、换座迁移、重置。"""

    def test_first_night_node_uses_own_slot(self) -> None:
        body = body_of("BOTC_NonWakeOrderStep")
        self.assertIn("BOTC_AlchemistInfoNight()", body)
        self.assertIn("BOTC_NoFirstOf(95)", body)
        self.assertIn("g_alcInfoDone = true;", body)

    def test_wake_apply_has_manual_fallback(self) -> None:
        body = body_of("BOTC_WakeApply")
        self.assertIn("BOTC_AlchemistInfoNight()", body)
        self.assertIn("BOTC_SeatTrueRole(q) == 95", body)

    def test_own_grimoire_masks_back_to_alchemist(self) -> None:
        body = body_of("BOTC_ConfirmDeal")
        self.assertIn("BOTC_SeatTrueRole(t) == 95", body)
        self.assertIn("vself = 95;", body)

    def test_seat_swap_moves_fixed_records(self) -> None:
        self.assertIn("g_alcSummonerSeat == x", raw_source())
        self.assertIn("g_alcJinxSeat == x", raw_source())
        self.assertIn("g_alcStageSeat == x", raw_source())
        self.assertIn("g_alcBorrowBy[x] = g_alcBorrowBy[y];", raw_source())

    def test_reset_clears_info_flag(self) -> None:
        self.assertIn("g_alcInfoDone = false;", body_of("BOTC_ResetGameVars"))

    def test_first_night_panel_is_gone(self) -> None:
        source = clean_source()
        self.assertNotIn("BOTC_AlcBorrowOpen", source)
        self.assertNotIn("g_pickMode[g_teller] = 21;", source)
        self.assertNotIn("g_pickMode[p] == 21", source)
        self.assertNotIn("BOTC_AlcJinxBorrowBanned", source)

    def test_no_deal_time_player_message(self) -> None:
        for name in ("BOTC_AlchemistJinxEnsure", "BOTC_AlchemistStageGrant", "BOTC_AlchemistSummonerEnsure"):
            self.assertNotIn("BOTC_InfoSeat(", body_of(name), f"{name} 不应在配板阶段私聊玩家")


if __name__ == "__main__":
    unittest.main()
