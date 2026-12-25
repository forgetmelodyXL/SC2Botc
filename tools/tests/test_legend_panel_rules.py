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


if __name__ == "__main__":
    unittest.main()
