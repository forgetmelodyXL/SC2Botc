"""传奇角色面板规则（2026-12-25）。

用户口径（一次五条，逐条对应下面的测试类）：
    ① 局内说书人工具面板的按钮文案改为【添加传奇角色】：局内只能中途加入传奇角色，
       奇遇角色开局就定好、局内不可改；赛前浮钮仍可配奇遇，文案保持原样；
    ② 板 18（毕业考试）赛前【添加传奇/奇遇角色】面板只列骗人精（182），
       天使 177 / 革命者 178 / 邪恶茶会 173 不出现；182 仍可在赛前关掉；
    ③ 板 18 局内不能中途加入或取消传奇角色，已在场的也关不掉，点击必须有反馈；
    ④ 板 18 从源头禁掉说书人工具面板的入口（点【说书人工具】只回一句提示），
       面板内按钮级拦截 `BOTC_ToolPanelBlocked()` 保留作兜底；
    ⑤ 任何剧本里骗人精（182）都不能局中中途加入或关闭，只能开局前添加或取消；
       183 小提琴手仍允许中途加入，其它传奇的既有行为不回归。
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

BOARD_18 = 18
TELLER = 1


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


def button_text(func: str, button: str) -> str:
    """取 BOTC_NewButton 创建某个按钮时写死的文案。"""
    match = re.search(
        button + r'\s*=\s*BOTC_NewButton\([^;]*?"([^"]*)"\s*\)\s*;',
        body(func),
    )
    if match is None:
        raise AssertionError(f"{func} 里找不到 {button} 的创建语句")
    return match.group(1)


class LegendButtonTextTests(unittest.TestCase):
    """① 局内入口文案只写传奇；赛前浮钮仍写传奇 / 奇遇。"""

    def test_in_game_tools_button_drops_miracle(self) -> None:
        text = button_text("BOTC_BuildSpec", "g_specLegacyBtn")
        self.assertEqual(text, "添加传奇角色")
        self.assertNotIn("奇遇", text)

    def test_pre_game_button_keeps_miracle(self) -> None:
        # 赛前浮钮仍然可以配置奇遇角色（自定义剧本 7 与板子自带的奇遇），文案保持原样。
        text = button_text("BOTC_BuildLegacyPanel", "g_legBtn")
        self.assertEqual(text, "添加传奇/奇遇角色")

    def test_panel_titles_follow_the_same_split(self) -> None:
        render = body("BOTC_LegacyPanelRender")
        self.assertIn('"添加传奇角色（可中途添加）"', render)
        self.assertIn('"添加传奇 / 奇遇角色（本板子带的）"', render)
        # 局内标题不带奇遇：确认两种标题分别挂在 g_legMid 的真 / 假分支上。
        mid = render.index('"添加传奇角色（可中途添加）"')
        pre = render.index('"添加传奇 / 奇遇角色（本板子带的）"')
        self.assertLess(mid, pre)


class LegendListScope:
    """给 BOTC_LegListCount() / BOTC_LegListRole() 准备一份最小全局状态。"""

    def __init__(self, board: int, mid: bool, legacy: list[tuple[int, int]] | None = None) -> None:
        self.scope: dict = {
            "g_board": board,
            "g_legMid": mid,
            "g_boardLegacyN": Array(151, "g_boardLegacyN"),
            "g_boardLegacy": Array(1208, "g_boardLegacy"),
        }
        for index, role in legacy or []:
            self.scope["g_boardLegacy"].set((board * 8) + index, role)
        self.scope["g_boardLegacyN"].set(board, len(legacy or []))

    def count(self) -> int:
        return run_function_body(
            executable_body("BOTC_LegListCount"),
            self.scope,
            {"BOTC_LegMidCount": lambda: 2},
        )

    def role(self, idx: int) -> int:
        return run_function_body(
            executable_body("BOTC_LegListRole"),
            self.scope,
            {"BOTC_LegMidCount": lambda: 2, "BOTC_LegMidRole": self.mid_role},
            ["idx"],
            [idx],
        )

    @staticmethod
    def mid_role(idx: int) -> int:
        return {0: 177, 1: 183}.get(idx, -1)


class Board18PreGameListTests(unittest.TestCase):
    """② 板 18 赛前列表只留骗人精（182），其余传奇 / 奇遇不出现。"""

    def test_board_18_pre_game_lists_only_fibbin(self) -> None:
        # 数据层面板 18 仍是 182 + 173 / 177 / 178（BOTC_BoardLegacyAddAll 追加），
        # 但赛前列表这一层只放 182。
        state = LegendListScope(BOARD_18, False, [(0, 182), (1, 173), (2, 177), (3, 178)])
        self.assertEqual(state.count(), 1)
        self.assertEqual(state.role(0), 182)
        self.assertEqual(state.role(1), -1)

    def test_other_boards_keep_their_legend_list(self) -> None:
        state = LegendListScope(1, False, [(0, 173), (1, 177), (2, 178)])
        self.assertEqual(state.count(), 3)
        self.assertEqual([state.role(i) for i in range(3)], [173, 177, 178])

    def test_mid_game_list_still_uses_the_whitelist(self) -> None:
        state = LegendListScope(1, True, [(0, 173)])
        self.assertEqual(state.count(), 2)
        self.assertEqual([state.role(i) for i in range(2)], [177, 183])

    def test_board_18_data_table_untouched(self) -> None:
        # 称号侧仍按 g_boardLegacy / g_legacyOn 判定，所以数据表不删 173 / 177 / 178。
        self.assertIn("g_boardLegacyN[18] = 1;", RAW)
        self.assertIn("g_boardLegacy[(18 * 8) + 0] = 182;", RAW)
        self.assertIn("BOTC_BoardLegacyAddAll(173);", RAW)
        self.assertIn("BOTC_BoardLegacyAddAll(177);", RAW)
        self.assertIn("BOTC_BoardLegacyAddAll(178);", RAW)

    def test_panel_and_pager_share_the_same_list(self) -> None:
        render = body("BOTC_LegacyPanelRender")
        self.assertIn("total = BOTC_LegListCount();", render)
        self.assertIn("r = BOTC_LegListRole(idx);", render)
        pager = body("BOTC_LegacyPageDown")
        self.assertIn("total = BOTC_LegListCount();", pager)
        self.assertNotIn("g_boardLegacyN[g_board]", render + pager)


class LegendToggleScope:
    """给 BOTC_LegacyRowToggle() 准备一份最小全局状态与桩函数。"""

    def __init__(self, board: int, started: bool, rows: list[int], on: list[int]) -> None:
        self.scope: dict = {
            "g_board": board,
            "g_started": started,
            "g_teller": TELLER,
            "g_legRowRole": Array(6, "g_legRowRole"),
            "g_legacyOn": Array(1001, "g_legacyOn"),
        }
        for index, role in enumerate(rows):
            self.scope["g_legRowRole"].set(index, role)
        for role in on:
            self.scope["g_legacyOn"].set(role, True)
        self.notices: list[tuple[int, str]] = []
        self.calls: list[str] = []

    def funcs(self) -> dict:
        def record(name: str, result=None):
            def _call(*_args, **_kwargs):
                self.calls.append(name)
                return result

            return _call

        return {
            "BOTC_BoardManualOnly": lambda: self.scope["g_board"] == BOARD_18,
            "BOTC_Notice": lambda who, text: self.notices.append((who, text)),
            "BOTC_TitleLegacyPollute": record("BOTC_TitleLegacyPollute"),
            "BOTC_LegacyPanelRender": record("BOTC_LegacyPanelRender"),
            "BOTC_AngelMidToggle": record("BOTC_AngelMidToggle"),
            "BOTC_RevMidToggle": record("BOTC_RevMidToggle"),
            "BOTC_FiddlerStart": record("BOTC_FiddlerStart"),
            "BOTC_StormSync": record("BOTC_StormSync"),
        }

    def toggle(self, index: int) -> None:
        run_function_body(
            executable_body("BOTC_LegacyRowToggle"),
            self.scope,
            self.funcs(),
            ["i"],
            [index],
        )

    def is_on(self, role: int) -> bool:
        return bool(self.scope["g_legacyOn"].get(role))


class Board18MidGameToggleTests(unittest.TestCase):
    """③ 板 18 局内传奇角色增删全部拒绝，且点击有明确反馈。"""

    MID_GAME_NOTICE = "【毕业考试】本剧本的传奇角色只能开局前设定，局内不能中途加入或取消。"

    def test_add_and_remove_are_both_refused(self) -> None:
        for role, on in ((182, True), (177, False), (183, False), (173, False)):
            with self.subTest(role=role, on=on):
                state = LegendToggleScope(BOARD_18, True, [role], [182] if on else [])
                before = state.is_on(role)
                state.toggle(0)
                self.assertEqual(state.notices, [(TELLER, self.MID_GAME_NOTICE)])
                self.assertEqual(state.is_on(role), before, "局内不许改 g_legacyOn")
                self.assertEqual(state.calls, [], "拒绝后不能再走天使 / 革命者 / 小提琴手流程")

    def test_pre_game_toggle_still_works(self) -> None:
        # 赛前必须还能关掉 182，否则拿不到「完美毕业」。
        state = LegendToggleScope(BOARD_18, False, [182], [182])
        state.toggle(0)
        self.assertEqual(state.notices, [])
        self.assertFalse(state.is_on(182))
        self.assertIn("BOTC_LegacyPanelRender", state.calls)

    def test_other_boards_keep_generic_toggle(self) -> None:
        state = LegendToggleScope(1, True, [173], [])
        state.toggle(0)
        self.assertTrue(state.is_on(173), "其它剧本的普通传奇行开关照旧")
        self.assertIn("BOTC_TitleLegacyPollute", state.calls)

    def test_guard_sits_before_special_role_branches(self) -> None:
        toggle = body("BOTC_LegacyRowToggle")
        gate = toggle.index("if (BOTC_BoardManualOnly() && g_started) {")
        for marker in ("if (r == 177) {", "if (r == 178) {", "if (r == 183) {", "if (r == 182 && g_started) {"):
            with self.subTest(marker=marker):
                self.assertIn(marker, toggle)
                self.assertLess(gate, toggle.index(marker))


class FibbinMidGameOnlyTests(unittest.TestCase):
    """⑤ 任何剧本的骗人精（182）都只能在开局前添加或取消，其它传奇不回归。"""

    FIBBIN_NOTICE = "【骗人精】只能开局前添加或取消，正式开局后不能中途加入或关闭。"

    def test_fibbin_never_enters_the_mid_game_list(self) -> None:
        state = LegendListScope(1, True, [])
        roles = [state.role(i) for i in range(state.count())]
        self.assertEqual(roles, [177, 183])
        self.assertNotIn(182, roles)
        # 白名单本身也不返回 182（索引越界时同样不是 182）。
        self.assertNotIn(182, [LegendListScope.mid_role(i) for i in range(6)])

    def test_mid_game_toggle_refuses_fibbin_on_any_board(self) -> None:
        # 板 18 由更早的「只能开局前设定」闸门先拦（同样给提示、同样不改状态）；
        # 其它剧本走 182 自己的规则。
        board18_notice = "【毕业考试】本剧本的传奇角色只能开局前设定，局内不能中途加入或取消。"
        for board, expected in ((1, self.FIBBIN_NOTICE), (7, self.FIBBIN_NOTICE),
                                (18, board18_notice), (21, self.FIBBIN_NOTICE)):
            for was_on in (False, True):
                with self.subTest(board=board, was_on=was_on):
                    state = LegendToggleScope(board, True, [182], [182] if was_on else [])
                    state.toggle(0)
                    self.assertEqual(state.notices, [(TELLER, expected)], "拒绝必须有明确反馈")
                    self.assertEqual(state.is_on(182), was_on, "局内不许加 / 删 182")
                    self.assertEqual(state.calls, [])

    def test_pre_game_toggle_still_allows_fibbin(self) -> None:
        state = LegendToggleScope(7, False, [182], [])
        state.toggle(0)
        self.assertEqual(state.notices, [])
        self.assertTrue(state.is_on(182), "开局前仍可在自定义剧本里勾选 182")
        self.assertIn("BOTC_TitleLegacyPollute", state.calls)

    def test_fiddler_and_angel_keep_mid_game_entry(self) -> None:
        fiddler = LegendToggleScope(1, True, [183], [])
        fiddler.toggle(0)
        self.assertEqual(fiddler.notices, [])
        self.assertIn("BOTC_FiddlerStart", fiddler.calls)
        self.assertIn("BOTC_TitleLegacyPollute", fiddler.calls)
        angel = LegendToggleScope(1, True, [177], [])
        angel.toggle(0)
        self.assertEqual(angel.notices, [])
        self.assertIn("BOTC_AngelMidToggle", angel.calls)
        self.assertIn("BOTC_TitleLegacyPollute", angel.calls)

    def test_ordinary_legend_toggle_is_unchanged(self) -> None:
        # 113 暴风捕手：局内开 / 关照旧切换并同步 token，不弹 182 那条提示。
        state = LegendToggleScope(9, True, [113], [])
        state.toggle(0)
        self.assertTrue(state.is_on(113))
        self.assertIn("BOTC_StormSync", state.calls)
        self.assertEqual(state.notices, [])

    def test_fibbin_guard_keeps_its_shape(self) -> None:
        toggle = body("BOTC_LegacyRowToggle")
        self.assertIn("if (r == 182 && g_started) {", toggle)
        self.assertIn(self.FIBBIN_NOTICE, toggle)
        mid = body("BOTC_LegMidRole")
        self.assertNotIn("182", mid)


if __name__ == "__main__":
    unittest.main()
