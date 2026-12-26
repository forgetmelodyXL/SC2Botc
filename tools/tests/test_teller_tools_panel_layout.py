"""说书人工具面板四点调整（2026-12-26）。

覆盖：
  1. 【伪造魔典】始终可见：不再按「本板含间谍 18 / 寡妇 75」决定显隐，
     主面板打开就显示；选剧本阶段与收件人 / 发送子模式仍收起；
  2. 【锁定胜负】只拦自动结算：手动【宣布胜负】面板的三个按钮照常结算；
  3. 按钮读序 = 自定义文本 → 玩家号 + 身份 → 发送互认 → 快捷发送互认 → 赋予能力 →
     伪造魔典 → 锁定胜负 → 添加传奇角色 → 博学小助手 → 全体指认；【关闭】位置不变。

（第 4 点「全体指认前 5 秒公聊预告」的用例在 test_mass_pointing.py。）
行为用例用 galaxy_lite 直接执行脚本里的真实函数体；布局与顺序做源码结构断言。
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
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 1

RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


def span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def body(name: str) -> str:
    start, end = span(name)
    return RAW[start:end]


def body_code(name: str) -> str:
    start, end = span(name)
    return CLEAN[start:end]


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释、保留字符串内容（galaxy_lite 不认注释，但认字符串）。"""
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


def executable_body(name: str) -> str:
    return strip_comments(body(name))


class FakeGrimButtonTests(unittest.TestCase):
    """① 【伪造魔典】始终可见。"""

    def render(self, board_open: bool, spec_visible: bool, spec_mode: int):
        shown: list[bool] = []
        scope = {
            "g_teller": TELLER,
            "g_boardOpen": board_open,
            "g_specDlg": 9002,
            "g_specMode": spec_mode,
            "g_fakeOpenBtn": 1107,
        }
        funcs = {
            "DialogIsVisible": lambda dlg, p: spec_visible,
            "DialogControlSetVisible": lambda control, group, on: shown.append(bool(on)),
            "PlayerGroupAll": lambda: 0,
        }
        run_function_body(executable_body("BOTC_FakeBtnRender"), scope, funcs)
        self.assertEqual(len(shown), 1)
        return shown[0]

    def test_visible_without_spy_or_widow(self) -> None:
        # 板子里既没有 18 也没有 75 时同样显示：不再读 BOTC_BoardHasRole()
        self.assertTrue(self.render(False, True, 0), "主面板打开就要显示【伪造魔典】")

    def test_hidden_on_board_select(self) -> None:
        self.assertFalse(self.render(True, True, 0), "选剧本阶段仍旧收起")

    def test_hidden_in_recipient_submode(self) -> None:
        for mode in (3, 6, 7):
            with self.subTest(mode=mode):
                self.assertFalse(self.render(False, True, mode), "收件人 / 发送子模式随整排隐藏")

    def test_visibility_no_longer_checks_board_roles(self) -> None:
        text = body("BOTC_FakeBtnRender")
        self.assertNotIn("BOTC_BoardHasRole(18)", text)
        self.assertNotIn("BOTC_BoardHasRole(75)", text)

    def test_open_no_longer_checks_board_roles(self) -> None:
        text = body("BOTC_FakeOpen")
        self.assertNotIn("BOTC_BoardHasRole(18)", text)
        self.assertNotIn("BOTC_BoardHasRole(75)", text)
        self.assertIn("DialogSetVisible(g_fakeDlg", text, "仍然只给说书人打开伪造魔典")

    def test_open_still_closes_tool_panel_first(self) -> None:
        text = body("BOTC_FakeOpen")
        self.assertIn("BOTC_SpecClose();", text)


class WinLockTests(unittest.TestCase):
    """② 【锁定胜负】只拦自动结算。"""

    def click_scope(self) -> dict:
        return {
            "g_teller": TELLER,
            "g_winPanelOn": True,
            "g_winLocked": True,
            "g_manualWin": False,
            "g_titleManualWin": False,
            "g_winAdminBtn": 1201,
            "g_winAdminLockBtn": 1108,
            "g_winAdminClose": 1202,
            "g_winAdminGoodBtn": 1203,
            "g_winAdminEvilBtn": 1204,
            "g_winAdminDrawBtn": 1205,
        }

    def run_click(self, control: int):
        called: list[tuple] = []
        scope = self.click_scope()
        funcs = {
            "BOTC_ShowWin": lambda side, why1, why2: called.append((side, why1, why2, scope["g_manualWin"])),
            "BOTC_Notice": lambda p, text: called.append(("notice", text)),
            "BOTC_NoticeKeep": lambda p, text: called.append(("keep", text)),
            "BOTC_WinAdminRender": lambda: None,
            "libNtve_gf_SetDialogItemText": lambda *a: None,
            "StringToText": lambda text: text,
            "PlayerGroupSingle": lambda p: p,
        }
        ok = run_function_body(executable_body("BOTC_WinAdminClick"), scope, funcs, ["p", "c"], [TELLER, control])
        return ok, called, scope

    def test_manual_buttons_not_blocked_by_lock(self) -> None:
        for control in (1203, 1204, 1205):
            with self.subTest(control=control):
                ok, called, scope = self.run_click(control)
                self.assertTrue(ok)
                self.assertEqual(len(called), 1, f"锁定期间手动宣布仍要结算：{called}")
                side, _why1, _why2, manual_at_call = called[0]
                self.assertTrue(manual_at_call, "调 BOTC_ShowWin 时 g_manualWin 必须已置真")
                self.assertEqual(scope["g_manualWin"], False, "结算后要还原 g_manualWin")

    def test_no_unlock_hint_left_in_manual_path(self) -> None:
        text = body("BOTC_WinAdminClick")
        self.assertNotIn("先点【解锁】", text)

    def test_auto_settlement_still_blocked(self) -> None:
        notices: list[str] = []
        scope = {
            "g_gameOver": False,
            "g_polSeat": 0,
            "g_started": True,
            "g_winLocked": True,
            "g_manualWin": False,
            "g_teller": TELLER,
        }
        funcs = {
            "BOTC_PmStore": lambda p, text: notices.append(text),
            "BOTC_WinFinalize": lambda side, a, b: self.fail("锁定期间不许自动封盘"),
        }
        run_function_body(executable_body("BOTC_ShowWin"), scope, funcs, ["side", "why1", "why2"], [0, "善良胜", ""])
        self.assertEqual(len(notices), 1)
        self.assertIn("锁定", notices[0])
        self.assertIn("自动", notices[0])

    def test_manual_declaration_passes_the_lock_gate(self) -> None:
        finalized: list[int] = []
        scope = {
            "g_gameOver": False,
            "g_polSeat": 0,
            "g_started": True,
            "g_winLocked": True,
            "g_manualWin": True,
            "g_teller": TELLER,
            "g_lmOn": False,
            "g_mmExtra": False,
            "g_lastDeadSeat": 0,
        }
        funcs = {
            "BOTC_PmStore": lambda p, text: None,
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_WinFinalize": lambda side, a, b: finalized.append(side),
            "BOTC_GoodWinNow": lambda: False,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_IsDemonSeat": lambda q: False,
            "BOTC_HereticOn": lambda: False,
            "BOTC_ActorInPlay": lambda: False,
            "BOTC_AtheistOn": lambda: False,
            "BOTC_WinSideForDisplay": lambda side: side,
            "BOTC_PoliticianAsk": lambda side, a, b: False,
        }
        run_function_body(executable_body("BOTC_ShowWin"), scope, funcs, ["side", "why1", "why2"], [0, "说书人手动宣布善良阵营胜利。", ""])
        self.assertEqual(finalized, [0], "锁定期间手动宣布必须真的封盘")

    def test_lock_gate_keeps_manual_exception(self) -> None:
        text = body_code("BOTC_ShowWin")
        gate = text.index("if (g_winLocked")
        self.assertIn("!g_manualWin", text[gate : gate + 60])


class PanelOrderTests(unittest.TestCase):
    """③ 按钮读序与【关闭】位置。"""

    EXPECTED = [
        "g_specBtn1",
        "g_specBtn2",
        "g_specRecogBtn",
        "g_specQuickBtn",
        "g_specGrantBtn",
        "g_fakeOpenBtn",
        "g_winAdminLockBtn",
        "g_specLegacyBtn",
        "g_scholarBtn",
        "g_pointBtn",
        "g_specRoleBtn",
        "g_specInfoClear",
        "g_specInfoOk",
        "g_specClose",
    ]

    def button_order(self) -> list[str]:
        names = re.findall(
            r"(g_[A-Za-z0-9_]+)\s*(?:\[[^\]]*\])?\s*=\s*BOTC_NewButton\(g_specDlg",
            body("BOTC_BuildSpec"),
        )
        self.assertTrue(names, "没解析到说书人工具面板的按钮")
        return names

    def test_reading_order(self) -> None:
        self.assertEqual(self.button_order(), self.EXPECTED)

    def test_fake_button_sits_right_after_grant(self) -> None:
        text = body("BOTC_BuildSpec")
        self.assertIn('g_fakeOpenBtn = BOTC_NewButton(g_specDlg, 255, 56, 315, 196, "伪造魔典")', text)

    def test_lock_button_keeps_rightmost_position(self) -> None:
        text = body("BOTC_BuildSpec")
        self.assertIn('g_winAdminLockBtn = BOTC_NewButton(g_specDlg, 255, 56, 885, 196, "锁定胜负")', text)

    def test_close_button_position_unchanged(self) -> None:
        text = body("BOTC_BuildSpec")
        self.assertIn('g_specClose = BOTC_NewButton(g_specDlg, 200, 44, 940, 790, "关闭")', text)


if __name__ == "__main__":
    unittest.main()
