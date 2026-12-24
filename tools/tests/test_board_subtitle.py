"""选剧本页剧本介绍副标题回归（2026-12-24）。

用户口径：原「玩家难度 / 说书人难度」两行星级已删除，原位置改成一行剧本介绍副标题：
毕业考试「说书人考试，纯手动说书」、信口雌黄「科学怪人快速上手剧本」、
长夜险恶「召唤师快速上手剧本」、翻云覆雨「隐士快速上手剧本」、
夜半狂欢 / 横行霸道「娱乐剧本」，其它剧本留空并隐藏控件。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
文本映射按板名（``BOTC_BoardName``）匹配，控件位置 / 样式与「无打字机效果」
用源码位置与调用次数锁定。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)

SUBTITLES = {
    "毕业考试": "说书人考试，纯手动说书",
    "信口雌黄": "科学怪人快速上手剧本",
    "长夜险恶": "召唤师快速上手剧本",
    "翻云覆雨": "隐士快速上手剧本",
    "夜半狂欢": "娱乐剧本",
    "横行霸道": "娱乐剧本",
}
OTHER_BOARDS = ("暗流涌动", "黯月初升", "梦殒春宵", "瓦釜雷鸣", "罂粟花开", "何方教众",
                "风雅集", "心理博弈 XI", "全员追忆", "成双成对", "移花接木", "各怀鬼胎",
                "牵丝戏", "环首奇景", "西西里街", "自定义剧本", "未定", "")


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


def runnable_body(name: str) -> str:
    """可执行函数体：保留字符串字面量，去掉行注释（galaxy_lite 只认代码）。"""
    lines = []
    for line in body(name).splitlines():
        cut = line.find("//")
        lines.append(line if cut < 0 else line[:cut])
    return "\n".join(lines)


def run_subtitle(name: str) -> str:
    return run_function_body(
        runnable_body("BOTC_BoardSubtitle"),
        {},
        {},
        ["name"],
        [name],
    )


def run_board_name(b: int) -> str:
    return run_function_body(
        runnable_body("BOTC_BoardName"),
        {"g_customSlot": 0, "g_cScriptName": ""},
        {},
        ["b"],
        [b],
    )


class SubtitleTextTests(unittest.TestCase):
    """六块板的文本映射与其它板留空。"""

    def test_six_boards_have_expected_text(self) -> None:
        for name, expected in SUBTITLES.items():
            self.assertEqual(run_subtitle(name), expected, name)

    def test_other_boards_are_empty(self) -> None:
        for name in OTHER_BOARDS:
            self.assertEqual(run_subtitle(name), "", name)

    def test_names_come_from_board_table_and_are_unique(self) -> None:
        names = [run_board_name(b) for b in range(1, 151)]
        for name in SUBTITLES:
            self.assertEqual(names.count(name), 1, f"板名 {name} 应只对应一块板")
        # 反向核对：板表里带副标题的板名集合 == 需求里的六块板
        with_text = {name for name in names if run_subtitle(name) != ""}
        self.assertEqual(with_text, set(SUBTITLES))

    def test_match_by_name_not_board_number(self) -> None:
        self.assertIn("string BOTC_BoardSubtitle (string name) {", RAW)
        text = body("BOTC_BoardSubtitle")
        self.assertIsNone(re.search(r"==\s*\d", text), "副标题不得按板号硬编码")
        self.assertNotIn("g_board", text)
        for name in SUBTITLES:
            self.assertIn(f'"{name}"', text)


class SubtitleRenderTests(unittest.TestCase):
    """控件复用原难度标签的位置与样式，一行显示，空串隐藏。"""

    def test_control_declared_for_thirteen_slots(self) -> None:
        self.assertIn("int[13]     g_boardSubtitle;", RAW)

    def test_control_reuses_difficulty_line(self) -> None:
        build = body("BOTC_BuildBoard")
        self.assertIn(
            'g_boardSubtitle[i] = BOTC_NewLabelC(g_boardDlg, 320, 22, x, 630, StringToText(""));',
            build,
        )
        self.assertIn('libNtve_gf_SetDialogItemStyle(g_boardSubtitle[i], "ModLeftSize16", PlayerGroupAll());', build)
        self.assertIn("libNtve_gf_SetDialogItemAcceptMouse(g_boardSubtitle[i], false, PlayerGroupAll());", build)
        # 原「玩家难度」标签的 y 是 452 / 862，副标题沿用同一行
        render = body("BOTC_BoardRender")
        self.assertIn("40 + (i * 310), 452", render)
        self.assertIn("40 + ((i - 6) * 310), 862", render)
        self.assertNotIn("474", render.split("// 分类按钮")[0])
        self.assertNotIn("884", render.split("// 分类按钮")[0])

    def test_empty_text_hides_control(self) -> None:
        render = body("BOTC_BoardRender")
        self.assertIn("sub = BOTC_BoardSubtitle(s);", render)
        self.assertIn("DialogControlSetVisible(g_boardSubtitle[i], PlayerGroupAll(), sub != \"\");", render)
        # 空槽与自定义剧本入口都不显示副标题
        self.assertEqual(
            render.count("DialogControlSetVisible(g_boardSubtitle[i], PlayerGroupAll(), false);"),
            2,
        )
        self.assertIn(
            "DialogControlSetVisible(g_boardSubtitle[i], PlayerGroupAll(), false);",
            body("BOTC_CustomShowEditor"),
        )

    def test_no_typewriter_effect(self) -> None:
        render = body("BOTC_BoardRender")
        # 整行文本一次性渲染：每个槽位只有一处写文本
        self.assertEqual(render.count("libNtve_gf_SetDialogItemText(g_boardSubtitle[i]"), 1)
        # 逐字 / 逐帧刷新路径不得碰副标题
        self.assertNotIn("g_boardSubtitle", body("BOTC_BoardTick"))
        subtitle = body("BOTC_BoardSubtitle")
        for banned in ("Wait(", "for (", "while (", "StringSubString", "TriggerExecute"):
            self.assertNotIn(banned, subtitle)
        # 副标题文本不带颜色标签，避免被当成逐字动画的富文本入口
        for text in SUBTITLES.values():
            self.assertNotIn("<c val", text)

    def test_only_board_page_touches_subtitle(self) -> None:
        start_build, end_build = function_span("BOTC_BuildBoard")
        start_render, end_render = function_span("BOTC_BoardRender")
        start_edit, end_edit = function_span("BOTC_CustomShowEditor")
        spans = ((start_build, end_build), (start_render, end_render), (start_edit, end_edit))
        checked = 0
        offset = 0
        for line in RAW.splitlines(keepends=True):
            if "g_boardSubtitle" in line and not line.strip().startswith("int[13]"):
                checked += 1
                self.assertTrue(
                    any(start <= offset <= end for start, end in spans),
                    f"副标题控件出现在选剧本页以外：{line.strip()}",
                )
            offset += len(line)
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
