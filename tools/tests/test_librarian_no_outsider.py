"""图书管理员（1）· 首夜信息面板的「没有外来者」取消键（用户 2026-12-26）。

落地口径：
    · 唤醒图书管理员后弹出的首夜信息面板（g_miRole = 61）多一个【取消】键；
    · 说书人点【取消】（右上角 X 原本就与【取消】同义）→ 走 BOTC_MiFnNoOutsider()，
      按角色页的「0」分支私聊告知「【信息】你得知没有外来者。」；
    · 这一分支没有候选座位，所以不打「外来者（图管）2 / 错误（图管）3」token，
      并且先撤掉这名能力者此前自动放置的那两枚标记，避免重复唤醒 / 换座后的残留；
    · 其他首夜信息位（洗衣妇 0 / 调查员 2 / 祖母 22）仍然不给取消键；
    · 收回唤醒、阶段切换等自动清理走 BOTC_MiCancelApply，不会误发「没有外来者」。

行为用例在 galaxy_lite 里执行 scripts/BOTC.galaxy 的真实函数体，
接线（哪个入口调用哪个函数）用源码结构断言锁定。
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
SEAT = 5
LIBRARIAN_SLOT = 1          # 角色索引 1 = 图书管理员
MI_ROLE_LIBRARIAN = 60 + LIBRARIAN_SLOT
NO_OUTSIDER_LINE = "【信息】你得知没有外来者。"
NO_OUTSIDER_TAG = "图书管理员"

ID_CANCEL = 8
ID_OK = 13
ID_TITLE = 9
ID_NOTE = 11
ID_DLG = 100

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
    index = 0
    in_line = False
    in_block = False
    in_string = False
    escaped = False
    while index < len(text):
        char = text[index]
        following = text[index + 1] if index + 1 < len(text) else "\0"
        if in_line:
            if char in "\r\n":
                in_line = False
                out.append(char)
            index += 1
            continue
        if in_block:
            if char == "*" and following == "/":
                in_block = False
                out.append("  ")
                index += 2
                continue
            if char in "\r\n":
                out.append(char)
            index += 1
            continue
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == "/" and following == "/":
            in_line = True
            index += 2
            continue
        if char == "/" and following == "*":
            in_block = True
            out.append("  ")
            index += 2
            continue
        if char == '"':
            in_string = True
        out.append(char)
        index += 1
    return "".join(out)


def function_body(name: str) -> str:
    """返回去掉注释的函数体原文（字符串保留）。"""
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
    """只记录首夜信息面板用到的几个控件状态。"""

    def __init__(self) -> None:
        self.visible: dict[int, bool] = {ID_CANCEL: False, ID_OK: True}
        self.text: dict[int, str] = {ID_TITLE: "", ID_OK: "确定（发给他）"}
        self.dialog_visible: dict[int, bool] = {}

    def set_visible(self, control, players, value) -> None:
        self.visible[control] = bool(value)

    def set_text(self, control, text, players) -> None:
        self.text[control] = text

    def set_editor(self, control, text, players) -> None:
        return None

    def set_size(self, control, players, w, h) -> None:
        return None

    def set_position(self, control, players, anchor, x, y) -> None:
        return None

    def set_dialog(self, dialog, players, value) -> None:
        self.dialog_visible[dialog] = bool(value)

    @property
    def cancel_visible(self) -> bool:
        return self.visible.get(ID_CANCEL, False)


class MiFnOpenHarness:
    """跑真实的 BOTC_MiFnOpen，叶子调用（复位 / 重绘 / 网格）换成替身。"""

    def __init__(self) -> None:
        self.controls = FakeControls()
        self.notices: list[str] = []
        self.scope: dict = {
            "g_teller": TELLER,
            "g_miSeat": 0,
            "g_miRole": -1,
            "g_miFnRole": -1,
            "g_miExtra": "",
            "g_pixiePickRole": 0,
            "g_brewAskOpen": False,
            "c_anchorTopLeft": 0,
            "g_roleName": Array(200, "g_roleName"),
            "g_miDlg": ID_DLG,
            "g_miTitle": ID_TITLE,
            "g_miNote": ID_NOTE,
            "g_miEdit": 1,
            "g_miEdit2": 2,
            "g_miEdit3": 3,
            "g_miEdit4": 4,
            "g_miYes": 5,
            "g_miNo": 6,
            "g_miOk": ID_OK,
            "g_miCancel": ID_CANCEL,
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
            # 【角色名显示访问器】面板标题只用角色名原文，双色渐变展开由
            # tools/tests/test_custom_role_gradient.py 覆盖。
            "BOTC_RoleNameStyled": lambda r: self.scope["g_roleName"].get(r),
            "BOTC_NameSubstText": lambda t: t,
            "BOTC_NameStr": lambda seat: "玩家" + str(seat),
            "BOTC_TwinNeedName": lambda seat: "善良",
            "BOTC_TellerFocus": lambda: None,
            "BOTC_MiSeatFieldsReset": lambda: None,
            "BOTC_MiFnRefresh": lambda: None,
            "BOTC_BrewerOffer": lambda seat, dlg: None,
            "BOTC_PmStore": lambda p, s: self.notices.append(s),
        }

    def open(self, role: int, seat: int = SEAT) -> None:
        run_function_body(
            function_body("BOTC_MiFnOpen"),
            self.scope,
            self.funcs,
            params=["seat", "role"],
            args=(seat, role),
        )


class CancelBranchHarness:
    """跑真实的 BOTC_MiFnNoOutsider / BOTC_MiUserCancelApply。"""

    def __init__(self, mi_role: int, seat: int) -> None:
        self.info_calls: list[tuple] = []
        self.token_clears: list[tuple] = []
        self.grim_renders: list[int] = []
        self.cancel_applied: list[bool] = []
        self.no_outsider_calls: list[bool] = []
        self.scope: dict = {
            "g_teller": TELLER,
            "g_miSeat": seat,
            "g_miRole": mi_role,
        }
        self.funcs: dict = {
            "BOTC_FirstInfoTokensClearSource": lambda q, role: self.token_clears.append((q, role)),
            "BOTC_InfoSend": lambda seat, body, tag: self.info_calls.append((seat, body, tag)),
            "BOTC_GrimRender": lambda p: self.grim_renders.append(p),
            "BOTC_MiFnNoOutsider": lambda: self.no_outsider_calls.append(True),
            "BOTC_MiCancelApply": lambda user_cancel: self.cancel_applied.append(user_cancel),
        }

    def run(self, name: str) -> None:
        run_function_body(function_body(name), self.scope, self.funcs)


class MiFnOpenCancelButtonTests(unittest.TestCase):
    def test_librarian_panel_shows_cancel_button(self) -> None:
        harness = MiFnOpenHarness()
        harness.open(LIBRARIAN_SLOT)
        self.assertTrue(harness.controls.cancel_visible, "图书管理员面板必须给【取消】键")
        self.assertEqual(harness.scope["g_miRole"], MI_ROLE_LIBRARIAN)

    def test_librarian_panel_hints_cancel_meaning(self) -> None:
        harness = MiFnOpenHarness()
        harness.open(LIBRARIAN_SLOT)
        self.assertTrue(
            any("没有外来者" in s for s in harness.notices),
            "打开面板时应提示说书人【取消】= 没有外来者",
        )

    def test_other_first_night_info_panels_keep_cancel_hidden(self) -> None:
        for role in (0, 2, 22, 23, 24, 25):
            with self.subTest(role=role):
                harness = MiFnOpenHarness()
                harness.open(role)
                self.assertFalse(
                    harness.controls.cancel_visible,
                    f"角色 {role} 的首夜信息位不应出现取消键",
                )


class NoOutsiderSendTests(unittest.TestCase):
    def test_cancel_sends_no_outsider_line(self) -> None:
        harness = CancelBranchHarness(MI_ROLE_LIBRARIAN, SEAT)
        harness.run("BOTC_MiFnNoOutsider")
        self.assertEqual(harness.info_calls, [(SEAT, NO_OUTSIDER_LINE, NO_OUTSIDER_TAG)])

    def test_cancel_clears_only_this_ability_source_tokens(self) -> None:
        harness = CancelBranchHarness(MI_ROLE_LIBRARIAN, SEAT)
        harness.run("BOTC_MiFnNoOutsider")
        self.assertEqual(harness.token_clears, [(SEAT, LIBRARIAN_SLOT)])
        self.assertEqual(harness.grim_renders, [TELLER], "撤标记后要重绘魔典")

    def test_cancel_resets_panel_state(self) -> None:
        harness = CancelBranchHarness(MI_ROLE_LIBRARIAN, SEAT)
        harness.run("BOTC_MiFnNoOutsider")
        self.assertEqual(harness.scope["g_miSeat"], 0)
        self.assertEqual(harness.scope["g_miRole"], -1)

    def test_invalid_seat_sends_nothing(self) -> None:
        for seat in (0, 14):
            with self.subTest(seat=seat):
                harness = CancelBranchHarness(MI_ROLE_LIBRARIAN, seat)
                harness.run("BOTC_MiFnNoOutsider")
                self.assertEqual(harness.info_calls, [])
                self.assertEqual(harness.token_clears, [])
                self.assertEqual(harness.scope["g_miSeat"], 0)
                self.assertEqual(harness.scope["g_miRole"], -1)


class CancelRoutingTests(unittest.TestCase):
    def test_user_cancel_routes_librarian_to_no_outsider(self) -> None:
        harness = CancelBranchHarness(MI_ROLE_LIBRARIAN, SEAT)
        harness.run("BOTC_MiUserCancelApply")
        self.assertEqual(harness.no_outsider_calls, [True])
        self.assertEqual(harness.cancel_applied, [], "图书管理员点取消不能当成放弃发送")

    def test_auto_cleanup_does_not_send_no_outsider(self) -> None:
        # 收回唤醒 / 阶段切换走 BOTC_MiCancelApply，未确认的信息不能自动变成「没有外来者」。
        self.assertNotIn("BOTC_MiFnNoOutsider", function_body("BOTC_MiCancelApply"))

    def test_routing_sits_in_user_cancel_only(self) -> None:
        self.assertIn("BOTC_MiFnNoOutsider", function_body("BOTC_MiUserCancelApply"))


if __name__ == "__main__":
    unittest.main()
