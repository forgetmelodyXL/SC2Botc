"""共用答题框（g_miDlg）提示行 / 多选列表 / 确认键复位（2026-12-23）。

口径：
  · 天使·庇护会在提示行写「选择接受庇护的候选玩家…」，军团 / 牙噶巴卜会打开
    多选列表，死亡面板会把确认键改成「确认死亡」；这些控件和疯子假能力共用
    同一个弹窗。关闭时只收弹窗、不收控件，疯子面板就会带着上一手的文案和列表。
  · 根治方式：BOTC_MiSeatFieldsReset() 统一隐藏提示行、隐藏多选列表、把确认键
    文案复位成默认「确定（发给他）」；需要这些控件的面板在复位之后自己再打开。
  · 所有关闭路径统一走 BOTC_MiDialogHide()，同时收起提示行与多选列表；
    g_mdOpen / g_mdRole 的跨面板残留不在本次范围。

行为用例直接在 galaxy_lite 里执行 scripts/BOTC.galaxy 的真实函数体，
把 DialogControlSetVisible / libNtve_gf_SetDialogItemText 换成可观测的假控件。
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

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
DEFAULT_OK_TEXT = "确定（发给他）"
ANGEL_NOTE = "选择接受庇护的候选玩家；确认后逐人询问，15 秒未回答视为接受。"

ID_NOTE = 11
ID_LIST = 12
ID_OK = 13

HIDE_CALL = re.compile(r"DialogSetVisible\(g_miDlg, [^;\n]*?false\);")


_CACHE: dict[str, str] = {}


def load_source() -> str:
    if "source" not in _CACHE:
        _CACHE["source"] = SCRIPT.read_bytes().decode("utf-8-sig")
    return _CACHE["source"]


def load_clean() -> str:
    if "clean" not in _CACHE:
        _CACHE["clean"] = mask_galaxy_comments_and_strings(load_source())
    return _CACHE["clean"]


def strip_comments(text: str) -> str:
    """去掉注释但保留字符串字面量（galaxy_lite 需要真实字符串）。"""
    out: list[str] = []
    i = 0
    in_line = False
    in_block = False
    in_string = False
    escaped = False
    while i < len(text):
        char = text[i]
        following = text[i + 1] if i + 1 < len(text) else "\0"
        if in_line:
            if char in "\r\n":
                in_line = False
                out.append(char)
            i += 1
            continue
        if in_block:
            if char == "*" and following == "/":
                in_block = False
                out.append("  ")
                i += 2
                continue
            if char in "\r\n":
                out.append(char)
            i += 1
            continue
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == "/" and following == "/":
            in_line = True
            i += 2
            continue
        if char == "/" and following == "*":
            in_block = True
            out.append("  ")
            i += 2
            continue
        if char == '"':
            in_string = True
        out.append(char)
        i += 1
    return "".join(out)


def function_body(name: str) -> str:
    """返回去掉注释的函数体原文（字符串保留，位置来自去注释副本）。"""
    source = load_source()
    clean = load_clean()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return strip_comments(source[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


class FakeControls:
    """记录共用弹窗里三个控件（提示行 / 多选列表 / 确认键）的最终状态。"""

    def __init__(self) -> None:
        self.visible: dict[int, bool] = {ID_NOTE: False, ID_LIST: False, ID_OK: True}
        self.text: dict[int, str] = {ID_NOTE: "", ID_OK: DEFAULT_OK_TEXT}
        self.dialog_visible: dict[int, bool] = {}
        self.list_items: list[str] = []

    # ── DialogControlSetVisible(control, players, value) ──────────────
    def set_visible(self, control, players, value) -> None:
        if control in self.visible:
            self.visible[control] = bool(value)

    def set_text(self, control, text, players) -> None:
        if control in self.text:
            self.text[control] = text

    def set_editor(self, control, text, players) -> None:
        return None

    def set_size(self, control, players, w, h) -> None:
        return None

    def set_position(self, control, players, anchor, x, y) -> None:
        return None

    def set_dialog(self, dialog, players, value) -> None:
        self.dialog_visible[dialog] = bool(value)

    # ── 断言用读数 ───────────────────────────────────────────────────
    @property
    def note_visible(self) -> bool:
        return self.visible[ID_NOTE]

    @property
    def note_text(self) -> str:
        return self.text[ID_NOTE]

    @property
    def list_visible(self) -> bool:
        return self.visible[ID_LIST]

    @property
    def ok_text(self) -> str:
        return self.text[ID_OK]


class MiSeatHarness:
    """执行真实函数体，叶子调用用替身；复位函数本身跑真实代码。"""

    def __init__(self) -> None:
        self.controls = FakeControls()
        self.scope: dict = {
            "g_teller": TELLER,
            # 复位函数自己的全局
            "g_miTarget": 0,
            "g_miTargetAlign": -1,
            "g_guideAutoHit": 0,
            # 控件句柄
            "g_miEdit": 1,
            "g_miEdit2": 2,
            "g_miEdit3": 3,
            "g_miEdit4": 4,
            "g_miYes": 5,
            "g_miNo": 6,
            "g_miYes3": 7,
            "g_miCancel": 8,
            "g_miTitle": 9,
            "g_miNote": ID_NOTE,
            "g_mdList": ID_LIST,
            "g_miOk": ID_OK,
            "g_miDlg": 100,
            # 面板状态
            "g_miSeat": 0,
            "g_miRole": -1,
            "g_miKind": 0,
            "g_miExtra": "",
            "g_miText": "",
            "g_mdOpen": False,
            "g_mdRole": 0,
            "g_mdSrc": 0,
            "g_mdAsk": False,
            "g_mdPick": Array(14, "g_mdPick"),
            "g_angelPickMode": 0,
            "g_angelDeathQ": 0,
            "g_revAskSession": False,
            "g_revChoiceMode": 0,
            "g_revPickMode": 0,
            "g_revSelA": 0,
            "g_revSelB": 0,
            "c_anchorTopLeft": 0,
        }
        self.funcs: dict = {
            "DialogControlSetVisible": self.controls.set_visible,
            "DialogControlSetSize": self.controls.set_size,
            "DialogControlSetPosition": self.controls.set_position,
            "DialogSetVisible": self.controls.set_dialog,
            "libNtve_gf_SetDialogItemText": self.controls.set_text,
            "libNtve_gf_SetDialogItemEditorValue": self.controls.set_editor,
            "PlayerGroupSingle": lambda p: p,
            "PlayerGroupAll": lambda: 0,
            "StringToText": lambda s: s,
            "BOTC_NameSubstText": lambda t: t,
            "BOTC_TellerFocus": lambda: None,
            "BOTC_LunaticMinionMax": lambda: 3,
            "BOTC_BrewerOffer": lambda seat, dlg: None,
            "BOTC_ManualDeathRender": lambda: None,
            "BOTC_MdAskCancel": lambda: None,
            "BOTC_RevTargetCancel": lambda: None,
            "BOTC_AngelTargetCancel": lambda: None,
            "BOTC_PmStore": lambda p, s: None,
            "BOTC_RevBuildDialogs": lambda: None,
            "BOTC_LegacyPanelHide": lambda: None,
            "BOTC_GrimRender": lambda p: None,
        }
        self.funcs["BOTC_MiSeatFieldsReset"] = lambda: self.run("BOTC_MiSeatFieldsReset")
        self.funcs["BOTC_MiDialogHide"] = self.hide_dialog

    def hide_dialog(self, pg) -> None:
        """真实脚本里所有关闭点都走这里，测试用替身记录最终状态。"""
        self.controls.set_dialog(100, pg, False)
        self.controls.set_visible(ID_NOTE, pg, False)
        self.controls.set_visible(ID_LIST, pg, False)
        self.controls.set_text(ID_NOTE, "", pg)

    def run(self, name: str, params=None, args=()) -> None:
        run_function_body(
            function_body(name),
            self.scope,
            self.funcs,
            params=params,
            args=args,
        )

    def seed_angel_residue(self) -> None:
        """模拟天使·庇护关闭后留下的上一手控件状态。"""
        self.controls.visible[ID_NOTE] = True
        self.controls.text[ID_NOTE] = ANGEL_NOTE
        self.controls.visible[ID_LIST] = True
        self.controls.list_items = ["1. 玩家甲"]
        self.controls.text[ID_OK] = "确认死亡"


class MiSeatResetResidueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.reset_body = function_body("BOTC_MiSeatFieldsReset")

    def test_reset_hides_note_and_list_and_restores_default_ok_text(self) -> None:
        self.assertIn("DialogControlSetVisible(g_miNote, PlayerGroupAll(), false);", self.reset_body)
        self.assertIn("DialogControlSetVisible(g_mdList, PlayerGroupAll(), false);", self.reset_body)
        self.assertIn(
            'libNtve_gf_SetDialogItemText(g_miOk, StringToText("确定（发给他）"), PlayerGroupSingle(g_teller));',
            self.reset_body,
        )

    def test_reset_leaves_cross_panel_open_role_alone(self) -> None:
        # 用户明确要求：g_mdOpen / g_mdRole 的跨面板残留另案处理，复位函数不许动。
        self.assertNotIn("g_mdOpen", self.reset_body)
        self.assertNotIn("g_mdRole", self.reset_body)

    def test_all_mi_dialog_closes_use_shared_hide(self) -> None:
        clean = load_clean()
        # 关闭 g_miDlg 只应剩两处：建弹窗时（控件还没建好）与 BOTC_MiDialogHide 自身；
        # 其余面板一律走收口函数，同时收掉提示行与多选列表。
        self.assertEqual(len(HIDE_CALL.findall(clean)), 2)
        helper = function_body("BOTC_MiDialogHide")
        self.assertIn("DialogSetVisible(g_miDlg, pg, false);", helper)
        self.assertIn("DialogControlSetVisible(g_miNote, pg, false);", helper)
        self.assertIn("DialogControlSetVisible(g_mdList, pg, false);", helper)
        self.assertIn('libNtve_gf_SetDialogItemText(g_miNote, StringToText(""), pg);', helper)

    def test_every_panel_open_resets_before_showing_mi_dialog(self) -> None:
        # 14 个复用 g_miDlg 的打开点，必须先复位再显示；网格关闭后的重新显示走
        # BOTC_ManInfoReShow / BOTC_MiFnRefresh / BOTC_MiDreamerRefresh 三个续显示函数。
        for name in (
            "BOTC_ManInfoOpen",
            "BOTC_GuideOpen",
            "BOTC_MiFnOpen",
            "BOTC_ManInfoOpenDreamer",
            "BOTC_MezeOpen",
            "BOTC_BoffinOpenStatus",
            "BOTC_ManInfoOpenSeats",
            "BOTC_ManualDeathOpen",
            "BOTC_AngelTargetOpen",
            "BOTC_RevOpenSeatPick",
            "BOTC_HatRoleAsk",
            "BOTC_WardenOpenChoice",
            "BOTC_VigPickOpen",
            "BOTC_DrunkPickOpen",
        ):
            with self.subTest(function=name):
                body = function_body(name)
                self.assertIn("BOTC_MiSeatFieldsReset();", body)
                self.assertLess(
                    body.index("BOTC_MiSeatFieldsReset();"),
                    body.index("DialogSetVisible(g_miDlg"),
                )

    def test_lunatic_panel_has_no_angel_note_or_list_residue(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run(
            "BOTC_ManInfoOpenSeats",
            params=["seat", "title", "kind"],
            args=(5, "【疯子】填爪牙1~3；点【取消】= 不发送（可用于罂粟局）", 0),
        )
        self.assertFalse(harness.controls.note_visible, "疯子面板不该继承天使的提示行")
        self.assertEqual(harness.controls.note_text, "")
        self.assertFalse(harness.controls.list_visible, "疯子面板不该继承多选列表")
        self.assertEqual(harness.controls.ok_text, DEFAULT_OK_TEXT)

    def test_angel_panel_still_sets_its_own_note_list_and_ok(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run("BOTC_AngelTargetOpen", params=["mode", "deathQ"], args=(1, 0))
        self.assertTrue(harness.controls.note_visible)
        self.assertTrue(harness.controls.list_visible)
        self.assertEqual(harness.controls.ok_text, "确认")

    def test_angel_close_clears_note_row(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run("BOTC_AngelCloseTarget")
        self.assertFalse(harness.controls.note_visible)
        self.assertEqual(harness.controls.note_text, "")
        self.assertFalse(harness.controls.list_visible)

    def test_angel_warrant_panel_still_opens_its_own_controls(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run("BOTC_AngelTargetOpen", params=["mode", "deathQ"], args=(2, 6))
        self.assertTrue(harness.controls.note_visible)
        self.assertTrue(harness.controls.list_visible)
        self.assertEqual(harness.controls.ok_text, "确认")

    def test_rev_panel_does_not_reuse_angel_note(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run("BOTC_RevOpenSeatPick", params=["mode"], args=(2,))
        self.assertTrue(harness.controls.note_visible)
        # 天使那段文案在复位时就清掉了；革命者自己的正文由 BOTC_ManualDeathRender 重写。
        self.assertEqual(harness.controls.note_text, "")
        self.assertFalse(harness.controls.list_visible)
        self.assertEqual(harness.controls.ok_text, "选择此人")

        harness.run("BOTC_RevCloseSeatPick")
        self.assertFalse(harness.controls.note_visible)
        self.assertFalse(harness.controls.list_visible)

    def test_lunatic_manual_kinds_never_inherit_previous_ok_or_note(self) -> None:
        for kind in (0, 15, 21, 23, 24):
            with self.subTest(kind=kind):
                harness = MiSeatHarness()
                harness.seed_angel_residue()
                harness.run(
                    "BOTC_ManInfoOpenSeats",
                    params=["seat", "title", "kind"],
                    args=(5, "t", kind),
                )
                self.assertFalse(harness.controls.note_visible)
                self.assertEqual(harness.controls.note_text, "")
                self.assertFalse(harness.controls.list_visible)
                self.assertEqual(harness.controls.ok_text, DEFAULT_OK_TEXT)

    def test_manual_death_panel_still_overrides_ok_and_shows_list(self) -> None:
        harness = MiSeatHarness()
        harness.seed_angel_residue()
        harness.run("BOTC_ManualDeathOpen", params=["src", "role"], args=(5, 94))
        self.assertFalse(harness.controls.note_visible, "军团多选面板不显示单行提示")
        self.assertTrue(harness.controls.list_visible)
        self.assertEqual(harness.controls.ok_text, "确认死亡")

        harness.run("BOTC_ManualDeathCancel")
        self.assertFalse(harness.controls.note_visible)
        self.assertFalse(harness.controls.list_visible)


if __name__ == "__main__":
    unittest.main()
