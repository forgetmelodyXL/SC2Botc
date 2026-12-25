"""《毕业考试》（板 18）局内说书人工具面板禁用回归（2026-12-25）。

用户口径：
    ① 板 18 下说书人工具面板里的按钮点下去不执行原功能、不进入等待状态，
       只给说书人一句统一提示「本剧本不使用说书人工具，请手动处理。」；
    ② 面板的【关闭】、赛前的【添加传奇/奇遇角色】浮钮、选剧本 / 手动配板 / 开始游戏面板不受影响；
    ③ 其它剧本行为完全不变；
    ④ 拦截点必须是**一处统一入口**（BOTC_ClickDo 顶部），不能逐个函数改；
    ⑤ 2026-12-25 收紧：面板入口【说书人工具】改为**源头拦截**——`BOTC_SpecOpen()` 在板 18
       直接拒绝打开面板并回同一句提示，不再「先打开再逐个按钮拦」；原按钮级拦截
       `BOTC_ToolPanelBlocked()` 保留作兜底，并把入口分支撤掉，避免留下永远走不到的判断。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
「点下去不执行原功能」用源码位置锁定：拦截点必须排在该按钮的点击分发之前。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)

BOARD = 18
TELLER = 1
NOTICE = "本剧本不使用说书人工具，请手动处理。"

# 说书人工具面板（g_specDlg）上的按钮 → 测试用假控件号。
# g_specRoleBtn 是 int[6]，单独放在 ROLE_BTN_IDS。
# 【面板入口不在这张表里】（2026-12-25）：g_specBtn 由 BOTC_SpecOpen() 源头拒绝，见 ENTRY_GUARDED。
BLOCKED_BUTTONS = {
    "g_specBtn1": 1102,       # 自定义文本
    "g_specBtn2": 1103,       # 玩家号 + 身份
    "g_specRecogBtn": 1104,   # 发送互认
    "g_specQuickBtn": 1105,   # 快捷发送互认
    "g_specGrantBtn": 1106,   # 赋予能力
    "g_fakeOpenBtn": 1107,    # 伪造魔典
    "g_winAdminLockBtn": 1108,  # 锁定胜负
    "g_specLegacyBtn": 1109,  # 添加传奇角色（可中途添加）
    "g_scholarBtn": 1110,     # 博学小助手
    "g_pointBtn": 1112,       # 全体指认
    "g_specInfoClear": 1114,  # 发送特定信息 · 清空全部
    "g_specInfoOk": 1115,     # 发送特定信息 · 发送给他
}
ROLE_BTN_IDS = [1121, 1122, 1123, 1124, 1125, 1126]

# 面板上点下去只是收面板的【关闭】：板 18 也要能用，否则面板会卡死。
KEPT_USABLE = {"g_specClose": 1199}

# 面板入口：板 18 由 BOTC_SpecOpen() 源头拒绝，不再进 BOTC_ToolPanelBlocked()。
ENTRY_GUARDED = {"g_specBtn": 1101}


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


def tool_scope(board: int = BOARD, teller: int = TELLER) -> dict:
    scope: dict = {"g_board": board, "g_teller": teller}
    for name, value in BLOCKED_BUTTONS.items():
        scope[name] = value
    for name, value in KEPT_USABLE.items():
        scope[name] = value
    for name, value in ENTRY_GUARDED.items():
        scope[name] = value
    role_btn = Array(6, "g_specRoleBtn")
    for index, value in enumerate(ROLE_BTN_IDS):
        role_btn.set(index, value)
    scope["g_specRoleBtn"] = role_btn
    return scope


def trap(name: str):
    def _boom(*_args, **_kwargs):
        raise AssertionError(f"板 18 的按钮不该再执行 {name}()")

    return _boom


TOOL_ACTIONS = [
    "BOTC_SpecOpen",
    "BOTC_GrantOpen",
    "BOTC_SendRecognize",
    "BOTC_QuickRecognize",
    "BOTC_FakeOpen",
    "BOTC_PointStart",
    "BOTC_FiddlerStart",
    "BOTC_ScholarOpen",
    "BOTC_TestProxyArm",
    "BOTC_LegacyPanelRender",
    "BOTC_SpecBluffRoll",
]


def run_block(scope: dict, notices: list, c: int, p: int = TELLER):
    funcs = {"BOTC_BoardManualOnly": lambda: scope["g_board"] == BOARD}
    funcs["BOTC_NoticeKeep"] = lambda who, text: notices.append((who, text))
    for name in TOOL_ACTIONS:
        funcs[name] = trap(name)
    return run_function_body(
        executable_body("BOTC_ToolPanelBlocked"), scope, funcs, ["p", "c"], [p, c]
    )


class TellerToolBlockedTests(unittest.TestCase):
    """板 18：工具面板按钮全部拦下且有统一提示；关闭与非说书人不受影响。"""

    def test_every_panel_button_is_blocked_with_one_notice(self) -> None:
        for name, control in BLOCKED_BUTTONS.items():
            with self.subTest(button=name):
                notices: list = []
                scope = tool_scope()
                self.assertTrue(run_block(scope, notices, control), name)
                self.assertEqual(notices, [(TELLER, NOTICE)], name)

    def test_identity_cards_are_blocked(self) -> None:
        for index, control in enumerate(ROLE_BTN_IDS):
            with self.subTest(slot=index):
                notices: list = []
                self.assertTrue(run_block(tool_scope(), notices, control))
                self.assertEqual(notices, [(TELLER, NOTICE)])

    def test_close_button_stays_usable(self) -> None:
        notices: list = []
        self.assertFalse(run_block(tool_scope(), notices, KEPT_USABLE["g_specClose"]))
        self.assertEqual(notices, [], "【关闭】不该弹拦截提示")

    def test_other_controls_on_board_18_are_untouched(self) -> None:
        notices: list = []
        # 魔典座位、发起私聊、宣布胜负面板入口等都不在这次禁用范围内。
        for control in (0, 5001, 5002, 5003, 5004):
            with self.subTest(control=control):
                self.assertFalse(run_block(tool_scope(), notices, control))
        self.assertEqual(notices, [])

    def test_other_players_cannot_hit_the_blocker(self) -> None:
        notices: list = []
        for player in (2, 5, 13):
            with self.subTest(player=player):
                self.assertFalse(run_block(tool_scope(), notices, BLOCKED_BUTTONS["g_specGrantBtn"], player))
        self.assertEqual(notices, [], "只有说书人点才提示，玩家点别人的按钮不该收到私聊")

    def test_other_boards_keep_original_behaviour(self) -> None:
        for board in (0, 1, 2, 7, 11, 13, 17, 19, 20, 21, 101, 150):
            for name, control in BLOCKED_BUTTONS.items():
                with self.subTest(board=board, button=name):
                    notices: list = []
                    self.assertFalse(run_block(tool_scope(board=board), notices, control))
                    self.assertEqual(notices, [])

    def test_blocked_click_leaves_no_state_behind(self) -> None:
        scope = tool_scope()
        before = {key: (list(value.data) if isinstance(value, Array) else value)
                  for key, value in scope.items()}
        notices: list = []
        for control in list(BLOCKED_BUTTONS.values()) + ROLE_BTN_IDS:
            run_block(scope, notices, control)
        after = {key: (list(value.data) if isinstance(value, Array) else value)
                 for key, value in scope.items()}
        self.assertEqual(before, after, "拦截不应改写任何全局状态")
        self.assertEqual(len(notices), len(BLOCKED_BUTTONS) + len(ROLE_BTN_IDS))


class PanelInventoryTests(unittest.TestCase):
    """面板上新建的按钮要么被拦截，要么是【关闭】——避免以后加按钮漏掉。"""

    def spec_dialog_buttons(self) -> list[str]:
        text = body("BOTC_BuildSpec")
        names = re.findall(r"(g_[A-Za-z0-9_]+)\s*(?:\[[^\]]*\])?\s*=\s*BOTC_NewButton\(g_specDlg", text)
        self.assertTrue(names, "没解析到说书人工具面板的按钮")
        return names

    def test_every_spec_dialog_button_is_covered(self) -> None:
        blocker = body("BOTC_ToolPanelBlocked")
        for name in self.spec_dialog_buttons():
            if name in KEPT_USABLE:
                continue
            if name in ENTRY_GUARDED:
                continue          # 面板入口由 BOTC_SpecOpen() 源头拒绝，见 EntryGuardTests
            with self.subTest(button=name):
                self.assertIn(name, blocker, f"{name} 没被 BOTC_ToolPanelBlocked 拦下")

    def test_entry_button_is_not_in_blocker(self) -> None:
        # 入口改到源头拦之后，兜底拦截里不能再留 g_specBtn 判断，否则就是永远走不到的死分支。
        blocker = body("BOTC_ToolPanelBlocked")
        for name in ENTRY_GUARDED:
            with self.subTest(button=name):
                self.assertIsNone(
                    re.search(rf"\b{name}\b", blocker),
                    f"{name} 应只在 BOTC_SpecOpen() 里拒绝",
                )

    def test_close_is_not_in_blocker(self) -> None:
        blocker = body("BOTC_ToolPanelBlocked")
        for name in KEPT_USABLE:
            self.assertNotIn(name, blocker, f"{name} 必须保持可用（收面板）")

    def test_pre_game_legacy_button_is_not_blocked(self) -> None:
        # 开局前顶部的【添加传奇/奇遇角色】浮钮是赛前设置（板 18 的骗人精要在开局前关掉），
        # 与面板里的「可中途添加」不是同一个入口，不在禁用范围内。
        self.assertNotIn("g_legBtn", body("BOTC_ToolPanelBlocked"))


class EntryGuardTests(unittest.TestCase):
    """⑤ 板 18 从源头禁掉面板入口：`BOTC_SpecOpen()` 直接拒绝并回一句提示。"""

    def run_spec_open(self, board: int) -> tuple[list, list]:
        notices: list = []
        dialogs: list = []
        scope: dict = {
            "g_board": board,
            "g_teller": TELLER,
            "g_winLocked": False,
            "g_specMode": 0,
            "g_specTo": 0,
            "g_specPickSlot": 0,
            "g_specBluffOn": False,
            "g_mbOn": False,
            "g_scholarDlg": 9001,
            "g_specDlg": 9002,
            "g_mbDlg": 9003,
            "g_specTitle": 9004,
            "g_specHint": 9005,
            "g_specClose": 9006,
            "g_specRoleSel": Array(6, "g_specRoleSel"),
            "g_specSeatEdit": Array(6, "g_specSeatEdit"),
            "g_specRoleBtn": Array(6, "g_specRoleBtn"),
        }
        for name, value in BLOCKED_BUTTONS.items():
            scope[name] = value
        for name, value in ENTRY_GUARDED.items():
            scope[name] = value

        def record(_dialog, _group, show=False):
            dialogs.append((_dialog, bool(show)))

        funcs = {
            "BOTC_BoardManualOnly": lambda: board == BOARD,
            "BOTC_Notice": lambda who, text: notices.append((who, text)),
            "BOTC_NoticeKeep": lambda who, text: notices.append((who, text)),
            "DialogSetVisible": record,
            "DialogIsVisible": lambda _dialog, _group: False,
            "DialogControlSetVisible": lambda _control, _group, _show=False: None,
            "libNtve_gf_SetDialogItemText": lambda _control, _text, _group: None,
            "StringToText": lambda text: text,
            "PlayerGroupAll": lambda: 0,
            "PlayerGroupSingle": lambda _p: 0,
            "BOTC_SpecClose": lambda: None,
            "BOTC_SpecToolCancel": lambda: False,
            "BOTC_FakeBtnRender": lambda: None,
            "BOTC_TellerFocus": lambda: None,
        }
        run_function_body(executable_body("BOTC_SpecOpen"), scope, funcs)
        return notices, dialogs

    def test_board_18_refuses_to_open_the_panel(self) -> None:
        notices, dialogs = self.run_spec_open(BOARD)
        self.assertEqual(notices, [(TELLER, NOTICE)], "入口拒绝必须有明确反馈")
        self.assertEqual(dialogs, [], "板 18 不能再把工具面板（或任何子面板）摊开")

    def test_other_boards_still_open_the_panel(self) -> None:
        for board in (0, 1, 7, 17, 19, 21, 101):
            with self.subTest(board=board):
                notices, dialogs = self.run_spec_open(board)
                self.assertEqual(notices, [])
                self.assertIn((9002, True), dialogs, "其它剧本点【说书人工具】仍要照旧摊开面板")

    def test_guard_is_the_first_thing_in_spec_open(self) -> None:
        spec = body("BOTC_SpecOpen")
        gate = spec.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, spec.index("DialogSetVisible(g_scholarDlg"))
        self.assertLess(gate, spec.index("BOTC_SpecToolCancel()"))
        self.assertLess(gate, spec.index("DialogSetVisible(g_specDlg"))
        self.assertIn(NOTICE, spec[gate:])


class DispatchWiringTests(unittest.TestCase):
    """拦截点在 BOTC_ClickDo 顶部，必须排在各按钮的点击分发之前。"""

    def setUp(self) -> None:
        self.clickdo = body("BOTC_ClickDo")
        marker = "if (BOTC_ToolPanelBlocked(p, c)) {"
        self.assertEqual(self.clickdo.count(marker), 1, "拦截点应当只有一个")
        self.gate = self.clickdo.index(marker)

    def test_gate_precedes_shared_panel_dispatch(self) -> None:
        # 定稿面板（伪造魔典 / 全体指认等）在 BOTC_ClickPanelShared 里分发，拦截必须更早。
        self.assertLess(self.gate, self.clickdo.index("BOTC_ClickPanelShared(p, c)"))

    def test_gate_precedes_phase_split(self) -> None:
        self.assertLess(self.gate, self.clickdo.index("if (g_phase != 0) {"))

    def test_gate_precedes_every_tool_dispatch(self) -> None:
        markers = [
            "if (c == g_pointBtn) {",
            "BOTC_FakeClick(p, c)",
            "BOTC_WinAdminClick(p, c)",
            "if (c == g_specBtn) {",
            "if (c == g_specBtn1) {",
            "if (c == g_specBtn2) {",
            "if (c == g_specRecogBtn) {",
            "if (c == g_specQuickBtn) {",
            "if (c == g_specGrantBtn) {",
            "if (c == g_specLegacyBtn) {",
            "if (c == g_scholarBtn) {",
            "if (c == g_specInfoOk) {",
            "if (c == g_specInfoClear) {",
        ]
        for marker in markers:
            with self.subTest(marker=marker):
                self.assertIn(marker, self.clickdo, f"点击分发里找不到 {marker}")
                self.assertLess(self.gate, self.clickdo.index(marker), f"{marker} 排在拦截点之前")

    def test_tool_entry_functions_have_no_other_click_entry(self) -> None:
        """工具入口函数只允许从受拦截的点击分发里调用，避免另开入口绕过拦截。"""
        allowed = [
            function_span("BOTC_ClickDo"),
            function_span("BOTC_ClickPanelShared"),   # 定稿 / 指认等工具派生入口
            function_span("BOTC_FakeClick"),
            function_span("BOTC_WinAdminClick"),
            # 传奇面板的行开关：局内入口 g_specLegacyBtn 已被拦截，
            # 另一条是开局前的浮钮（赛前设置，按用户口径不受影响）。
            function_span("BOTC_LegacyRowToggle"),
            # 罂粟种植者的手动互认是夜间自动流程（不经过点击），单独放行。
            function_span("BOTC_RecogSend"),
            function_span("BOTC_PoppyRecognize"),
        ]
        entries = [
            "BOTC_SpecOpen",
            "BOTC_GrantOpen",
            "BOTC_SendRecognize",
            "BOTC_QuickRecognize",
            "BOTC_FakeOpen",
            "BOTC_PointStart",
            "BOTC_FiddlerStart",
            "BOTC_ScholarOpen",
        ]
        for name in entries:
            def_start, def_end = function_span(name)
            for match in re.finditer(re.escape(name) + r"\s*\(", CLEAN):
                offset = match.start()
                if def_start <= offset <= def_end:
                    continue          # 函数自身的定义行
                line_head = CLEAN[CLEAN.rfind("\n", 0, offset) + 1:offset]
                if re.fullmatch(r"\s*(?:void|bool|int|string|fixed|point|unit|text)\s*", line_head):
                    continue          # 文件顶部的前置声明
                with self.subTest(func=name, offset=offset):
                    self.assertTrue(
                        any(start <= offset <= end for start, end in allowed),
                        f"{name} 在 {offset} 处还有别的入口",
                    )

    def test_teller_skill_entry_is_already_blocked_on_board_18(self) -> None:
        """【使用技能】不在这次面板范围内，但同样不能绕过：入口已有板 18 闸门。"""
        text = body("BOTC_TellerCastOpen")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, text.index("DialogSetVisible(g_pickDlg"))
        self.assertIn("无法使用技能", text[gate:])
        text = body("BOTC_TellerCastRole")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, text.index("g_tellCastRole = r + 1;"))


if __name__ == "__main__":
    unittest.main()
