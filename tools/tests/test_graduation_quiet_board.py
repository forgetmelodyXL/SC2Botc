"""《毕业考试》（板 18）静默三项回归（2026-12-25）。

用户口径（只对板 18 生效，其它剧本行为不变）：
    ① 「系统判出胜负但要求手动宣布」的 kind 11 逐次提醒删除；改为正式开局、10 秒倒计时结束
       进入第 1 夜那一刻整局只提醒一次「本局胜负必须由说书人手动宣布」，重开一局重置；
    ② 取消游戏自动分配 token：开局 / 首夜自动打 token 的来源在板 18 全部不执行、不播报；
    ③ 取消「首夜不在场身份」的发放提醒；弹窗与【发送】的实际发放流程保持不变。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
整体无法解释的大函数（BOTC_GameStartGo / BOTC_NightGo）用结构断言。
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


def body(name: str) -> str:
    start, end = function_span(name)
    return RAW[start:end]


def executable_body(name: str) -> str:
    """函数体去掉注释但保留字符串，交给 galaxy_lite 解析执行。"""
    text = body(name)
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


def run_body(name: str, scope: dict, funcs: dict, params=None, args=()):
    return run_function_body(executable_body(name), scope, funcs, params, args)


class WinHintOnceTests(unittest.TestCase):
    """① kind 11 删除 + 入夜一次性提醒。"""

    def test_kind_11_notice_removed_from_show_win(self) -> None:
        text = body("BOTC_ShowWin")
        self.assertNotIn("BOTC_BoardManualNotice(1, 11", text)
        # 自动结果仍然被拦下（不封盘），只是不再播提示
        gate = text.index("if (BOTC_BoardManualOnly() && !g_manualWin) {")
        self.assertLess(gate, text.index("BOTC_WinFinalize("))
        run_body(
            "BOTC_ShowWin",
            {"g_gameOver": False, "g_polSeat": 0, "g_started": True, "g_winLocked": False, "g_manualWin": False},
            {
                "BOTC_BoardManualOnly": lambda: True,
                "BOTC_BoardManualNotice": lambda seat, kind, what: self.fail("板 18 不该再播 kind 11 提醒"),
                "BOTC_PmStore": lambda p, text: self.fail("板 18 的自动胜负被拦下时不发任何提示"),
                "BOTC_WinFinalize": lambda side, a, b: self.fail("板 18 不该自动封盘"),
            },
            ["side", "why1", "why2"],
            [0, "善良胜", ""],
        )

    def test_hint_is_sent_once_per_game(self) -> None:
        sent: list = []
        scope = {"g_teller": 1, "g_manualWinHinted": False}
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_PmStore": lambda p, text: sent.append((p, text)),
        }
        run_body("BOTC_ManualWinHintOnce", scope, funcs)
        run_body("BOTC_ManualWinHintOnce", scope, funcs)
        run_body("BOTC_ManualWinHintOnce", scope, funcs)
        self.assertEqual(len(sent), 1, sent)
        self.assertEqual(sent[0][0], 1)
        self.assertIn("手动宣布", sent[0][1])
        # 重开一局：BOTC_ResetGameVars() 把标记清回假 → 下一局还能再提醒一次
        scope["g_manualWinHinted"] = False
        run_body("BOTC_ManualWinHintOnce", scope, funcs)
        self.assertEqual(len(sent), 2, sent)

    def test_hint_silent_on_other_boards(self) -> None:
        sent: list = []
        run_body(
            "BOTC_ManualWinHintOnce",
            {"g_teller": 1, "g_manualWinHinted": False},
            {
                "BOTC_BoardManualOnly": lambda: False,
                "BOTC_PmStore": lambda p, text: sent.append((p, text)),
            },
        )
        self.assertEqual(sent, [])
        # 其它剧本的胜负结算照旧走自动封盘
        text = body("BOTC_ShowWin")
        self.assertIn("if (BOTC_BoardManualOnly() && !g_manualWin) {", text)

    def test_hint_fires_at_first_night_entry_not_every_night(self) -> None:
        start = body("BOTC_GameStartGo")
        gate = start.index("g_isNight = true;")
        self.assertLess(gate, start.index("BOTC_ManualWinHintOnce();"))
        # 每夜入夜入口不带这条提醒（不能每一夜都提醒）
        self.assertNotIn("BOTC_ManualWinHintOnce", body("BOTC_NightGo"))

    def test_hint_flag_reset_on_new_game(self) -> None:
        self.assertIn("g_manualWinHinted = false;", body("BOTC_ResetGameVars"))
        self.assertIn("g_manualWinHinted = false;", body("BOTC_GrimInitData"))


class AutoTokenSuppressionTests(unittest.TestCase):
    """② 板 18 不自动分配 token、不播报；其它剧本照旧。"""

    def test_opening_mark_sync_silent_on_board_18(self) -> None:
        scope: dict = {}
        run_body(
            "BOTC_OpeningMarkSync",
            scope,
            {
                "BOTC_BoardManualOnly": lambda: True,
                "BOTC_PickRedHerring": lambda: self.fail("板 18 不该自动放占卜师干扰项"),
                "BOTC_PuzzleSetup": lambda q: self.fail("板 18 不该自动放解谜大师醉酒"),
                "BOTC_PmStore": lambda p, text: self.fail("板 18 不该播报自动 token"),
            },
        )

    def test_opening_mark_sync_unchanged_on_other_boards(self) -> None:
        calls: list = []
        scope = {
            "g_teller": 1,
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_herring": 0,
            "g_herringLock": False,
        }
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_PickRedHerring": lambda: calls.append("redherring"),
            "BOTC_PuzzleSetup": lambda q: calls.append("puzzle"),
            "BOTC_SeatOfRole": lambda r: 0,
            "BOTC_SailorSync": lambda: calls.append("sailor"),
            "BOTC_LleechSync": lambda: calls.append("lleech"),
            "BOTC_TeaLadySync": lambda: calls.append("tealady"),
            "BOTC_FoolSync": lambda: calls.append("fool"),
            "BOTC_BartenderSetup": lambda: calls.append("bartender"),
            "BOTC_StormSync": lambda: calls.append("storm"),
            "BOTC_VortoxSync": lambda: calls.append("vortox"),
            "BOTC_HermitCogSync": lambda q: calls.append(f"hermit{q}"),
            "BOTC_PmStore": lambda p, text: self.fail("没有半兽人 / 解谜大师时不该播报"),
            "RandomInt": lambda a, b: a,
        }
        run_body("BOTC_OpeningMarkSync", scope, funcs)
        self.assertIn("redherring", calls)
        for name in ("sailor", "lleech", "tealady", "fool", "bartender", "storm", "vortox", "hermit13"):
            self.assertIn(name, calls, name)

    def test_first_night_marker_setup_skips_tokens_on_board_18(self) -> None:
        calls: list = []
        run_body(
            "BOTC_FirstNightMarkerSetup",
            {},
            {
                "BOTC_BoardManualOnly": lambda: True,
                "BOTC_DamselPoisonSync": lambda: self.fail("板 18 不该自动打落难少女中毒"),
                "BOTC_HfSetupFirstNight": lambda: self.fail("板 18 不该自动打村夫 / 暴风捕手标记"),
                "BOTC_FtFakeSync": lambda: self.fail("板 18 不该自动打占卜师假干扰项"),
                # 阵营 token 的「已改变」提醒只是转述说书人自己打过的 token，保留
                "BOTC_AlignTokenFirstNightNotice": lambda: calls.append("align"),
            },
        )
        self.assertEqual(calls, ["align"])

    def test_first_night_marker_setup_unchanged_on_other_boards(self) -> None:
        calls: list = []
        run_body(
            "BOTC_FirstNightMarkerSetup",
            {},
            {
                "BOTC_BoardManualOnly": lambda: False,
                "BOTC_DamselPoisonSync": lambda: calls.append("damsel"),
                "BOTC_HfSetupFirstNight": lambda: calls.append("hf"),
                "BOTC_FtFakeSync": lambda: calls.append("ft"),
                "BOTC_AlignTokenFirstNightNotice": lambda: calls.append("align"),
            },
        )
        self.assertEqual(calls, ["damsel", "hf", "ft", "align"])

    def test_start_path_gates_auto_token_sources(self) -> None:
        text = body("BOTC_GameStartGo")
        guard = "if (!BOTC_BoardManualOnly()) {\n        BOTC_NoDashiiSync();"
        self.assertIn(guard, text)
        gate = text.index(guard)
        self.assertLess(gate, text.index("BOTC_DxeSetup(0, 0);"))
        # 正式开局的首夜标记闸门挂在函数内（BOTC_OpeningMarkSync 自己 return）
        self.assertIn("if (BOTC_BoardManualOnly()) {\n        return;\n    }", body("BOTC_OpeningMarkSync"))
        self.assertIn("if (BOTC_BoardManualOnly()) {\n        return;\n    }", body("BOTC_ActorSync"))

    def test_actor_token_not_auto_placed_on_board_18(self) -> None:
        scope = {"g_seatOn": Array(14, "g_seatOn"), "g_tokOn": Array(14 * 14 * 256, "g_tokOn")}
        scope["g_seatOn"].set(5, True)
        run_body(
            "BOTC_ActorSync",
            scope,
            {
                "BOTC_BoardManualOnly": lambda: True,
                "BOTC_TargetLeft": lambda q: False,
                "BOTC_HasAbility": lambda q, r: r == 169,
                "BOTC_SeatAlign": lambda q: 0,
                "BOTC_ActorDrunkImmune": lambda q: 0,
                "BOTC_GrimRender": lambda p: self.fail("板 18 不该因自动 token 重画魔典"),
            },
        )
        self.assertFalse(any(scope["g_tokOn"].data), "板 18 的戏子（改）醉酒 token 不能自动落")


class BluffReminderTests(unittest.TestCase):
    """③ 首夜不在场身份：只停提醒，发放流程不变。"""

    def reminder_scope(self) -> dict:
        scope = {
            "g_teller": 1,
            "g_seatOn": Array(14, "g_seatOn"),
        }
        scope["g_seatOn"].set(5, True)
        return scope

    def reminder_funcs(self, sent: list) -> dict:
        return {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_EvilSeatAt": lambda team: 5,
            "BOTC_RealLunaticSeat": lambda: 0,
            "BOTC_BluffMinBtnOn": lambda: False,
            "BOTC_BluffSummonerMode": lambda: False,
            "BOTC_RoleTeam": lambda r: 3,
            "BOTC_SeatTrueRole": lambda q: 44,
            "BOTC_IsMarionette": lambda q: False,
            "BOTC_PmStore": lambda p, text: sent.append((p, text)),
        }

    def test_reminder_not_sent_on_board_18(self) -> None:
        sent: list = []
        run_body("BOTC_BluffFirstNightReminder", self.reminder_scope(), self.reminder_funcs(sent))
        self.assertEqual(sent, [], "板 18 不发这条提醒")

    def test_reminder_still_sent_on_other_boards(self) -> None:
        sent: list = []
        funcs = self.reminder_funcs(sent)
        funcs["BOTC_BoardManualOnly"] = lambda: False
        run_body("BOTC_BluffFirstNightReminder", self.reminder_scope(), funcs)
        self.assertEqual(len(sent), 1, sent)
        self.assertIn("首夜不在场身份", sent[0][1])
        self.assertIn("给所有恶魔玩家发放 3 个不在场善良身份", sent[0][1])

    def test_real_delivery_is_not_disabled(self) -> None:
        # 只停提醒：弹窗 / 发送 / 取消整条发放通路一行都没动
        for name in (
            "BOTC_BluffRender",
            "BOTC_BuildBluffAsk",
            "BOTC_BluffSendStart",
            "BOTC_BluffSendToDemons",
            "BOTC_BluffAskSend",
            "BOTC_BluffSendToAllMinions",
            "BOTC_BluffSendToAllLunatics",
        ):
            with self.subTest(func=name):
                self.assertNotIn("BOTC_BoardManualOnly", body(name), name)
        # 正式入夜仍然调用弹窗入口（首夜的 BuildBluffAsk 不在提醒里）
        self.assertIn("BOTC_BuildBluffAsk();", RAW)


if __name__ == "__main__":
    unittest.main()
