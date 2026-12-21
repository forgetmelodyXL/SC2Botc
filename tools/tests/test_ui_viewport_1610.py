"""16:10（1920×1200）界面越界回归（2026-12-21）。

游戏内 UI 空间高固定 1200，宽随画面比例变化（16:9 = 2133 / 16:10 = 1920 / 4:3 = 1600），
1 单位≈1px。本次只收 1920×1200 下的越界，不为 4:3（1600）重排列宽或分组表。

自动守住的不变量：

* 自定义剧本页三颗入口（自定义角色 / 分享码 / 夜序预览）整颗落在 1920×1200 内、互不重叠，
  点击路由仍按控件句柄分发（位置改动不会让点击区域和按钮错位）；
* 右侧「已选」标题（两行）与分组标题宽度不越 1920；
* 右侧已选列（一行 8 格）图标与名字标签右边缘不越 1920；
* 开局 15 秒倒计时改右锚点后，1920 下完整可见；
* 其余非夜序预览面板里，字面坐标控件的 x+w / y+h 不越 1920×1200。

夜序预览二级面板（``BOTC_BuildCustomPreview`` 及其 ``BOTC_CPv*`` 函数）由另一条任务改造，
本测试整体跳过它的控件，避免两边互相卡住。
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TEXT = SCRIPT.read_bytes().decode("utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(TEXT)

VIEW_W = 1920
VIEW_H = 1200

# 右侧已选列一行 8 格（镇民 16 槽 = 8 + 8），最后一格的列号。
SEL_LAST_COL = 7

PREVIEW_FUNCS = ("BOTC_BuildCustomPreview", "BOTC_CPvOpen", "BOTC_CPvClose", "BOTC_CPvClick", "BOTC_CPvRender")


def function_span(name: str) -> tuple[int, int]:
    """返回函数体（花括号内）在原文中的起止下标；取定义而非原型声明。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = CLEAN.index(needle, pos)
        line_end = CLEAN.index("\r\n", pos)
        if "{" in CLEAN[pos:line_end]:
            opening = CLEAN.index("{", pos)
            closing = matching_brace(CLEAN, opening)
            return opening + 1, closing
        pos = line_end


def function_body(name: str) -> str:
    start, end = function_span(name)
    return TEXT[start:end]


_CTRL = re.compile(
    r"(BOTC_NewButton|BOTC_NewLabelC|BOTC_NewLabel|BOTC_NewEdit|BOTC_NewImageItem)"
    r"\s*\(\s*[^,]+,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)"
)


class CustomPageEntryButtonsTest(unittest.TestCase):
    """自定义剧本页三颗入口按钮必须整颗落在 1920×1200 可视区内。"""

    def _button(self, name: str) -> tuple[int, int, int, int, str]:
        m = re.search(
            rf"{name}\s*=\s*BOTC_NewButton\(\s*g_cDlg,\s*(\d+),\s*(\d+),\s*(-?\d+),\s*(-?\d+),\s*\"([^\"]*)\"",
            function_body("BOTC_BuildCustom"),
        )
        self.assertIsNotNone(m, f"{name} 不在 BOTC_BuildCustom 里创建")
        w, h, x, y = (int(m.group(i)) for i in range(1, 5))
        return w, h, x, y, m.group(5)

    def test_three_entry_buttons_fit_viewport(self) -> None:
        for name in ("g_cMgrOpenBtn", "g_shareOpenBtn", "g_cPvOpenBtn"):
            w, h, x, y, label = self._button(name)
            self.assertGreaterEqual(x, 0, f"{name} 左边缘越界")
            self.assertGreaterEqual(y, 0, f"{name} 上边缘越界")
            self.assertLessEqual(x + w, VIEW_W, f"{name}（{label}）右边缘 {x + w} 超出 {VIEW_W}")
            self.assertLessEqual(y + h, VIEW_H, f"{name}（{label}）下边缘 {y + h} 超出 {VIEW_H}")
            self.assertTrue(label, f"{name} 文案为空")

    def test_entry_buttons_share_one_row_without_overlap(self) -> None:
        boxes = []
        for name in ("g_cMgrOpenBtn", "g_shareOpenBtn", "g_cPvOpenBtn"):
            w, h, x, y, _ = self._button(name)
            boxes.append((x, x + w, y, y + h))
        self.assertEqual(len({(b[2], b[3]) for b in boxes}), 1, "三颗入口应在同一行（y / h 一致）")
        boxes.sort()
        for left, right in zip(boxes, boxes[1:]):
            self.assertLessEqual(left[1], right[0], "三颗入口按钮出现重叠")

    def test_click_routing_uses_the_same_handles(self) -> None:
        click = function_body("BOTC_CustomClick")
        for name in ("g_cMgrOpenBtn", "g_shareOpenBtn", "g_cPvOpenBtn"):
            self.assertIn(f"c == {name}", click, f"{name} 的点击分支丢失")
        build = function_body("BOTC_BuildCustom")
        for name in ("g_cMgrOpenBtn", "g_shareOpenBtn", "g_cPvOpenBtn"):
            self.assertNotIn(
                f"DialogControlSetPosition({name}",
                build,
                f"{name} 被二次改坐标，按钮和点击区域会错位",
            )


class CustomPageRightColumnTest(unittest.TestCase):
    """右侧已选标题 / 分组标题 / 已选列都不得越过 1920。"""

    def test_selected_titles_fit(self) -> None:
        build = function_body("BOTC_BuildCustom")
        for name in ("g_cSelTitle", "g_cSelTitle2"):
            m = re.search(rf"{name}\s*=\s*BOTC_NewLabelC\(\s*g_cDlg,\s*(\d+),\s*(\d+),\s*(-?\d+),\s*(-?\d+)", build)
            self.assertIsNotNone(m, f"{name} 未创建")
            w, x = int(m.group(1)), int(m.group(3))
            self.assertLessEqual(x + w, VIEW_W, f"{name} 右边缘 {x + w} 超出 {VIEW_W}")
            self.assertGreaterEqual(x, 0)

    def test_group_titles_fit(self) -> None:
        m = re.search(
            r"g_cGrpLbl\[i\]\s*=\s*BOTC_NewLabel\(\s*g_cDlg,\s*(\d+),\s*(\d+),\s*(-?\d+),",
            function_body("BOTC_BuildCustom"),
        )
        self.assertIsNotNone(m, "g_cGrpLbl 未创建")
        w, x = int(m.group(1)), int(m.group(3))
        self.assertLessEqual(x + w, VIEW_W, f"分组标题右边缘 {x + w} 超出 {VIEW_W}")

    def test_selected_slot_columns_fit(self) -> None:
        build = function_body("BOTC_BuildCustom")
        base = int(re.search(r"x\s*=\s*(\d+)\s*\+\s*\(BOTC_CustomSlotCol\(i\)", build).group(1))
        spacing = int(re.search(r"BOTC_CustomSlotCol\(i\)\s*\*\s*(\d+)\)", build).group(1))
        icon = re.search(r"g_cSelIcon\[i\]\s*=\s*BOTC_NewButton\(\s*g_cDlg,\s*(\d+),\s*(\d+),\s*x\s*\+\s*(\d+)", build)
        name = re.search(
            r"g_cSelName\[i\]\s*=\s*BOTC_NewLabelC\(\s*g_cDlg,\s*(\d+),\s*(\d+),\s*x\s*\+\s*(\d+)", build
        )
        self.assertIsNotNone(icon, "g_cSelIcon 未创建")
        self.assertIsNotNone(name, "g_cSelName 未创建")
        icon_w, icon_dx = int(icon.group(1)), int(icon.group(3))
        name_w, name_dx = int(name.group(1)), int(name.group(3))
        last = base + (SEL_LAST_COL * spacing)
        self.assertLessEqual(
            last + icon_dx + icon_w, VIEW_W, f"已选列第 {SEL_LAST_COL + 1} 格图标右边缘越界"
        )
        self.assertLessEqual(
            last + name_dx + name_w, VIEW_W, f"已选列第 {SEL_LAST_COL + 1} 格名字标签右边缘越界"
        )
        # 名字标签仍居中在图标正下方，收列距不能把名字带偏。
        self.assertEqual(
            name_dx + (name_w // 2), icon_dx + (icon_w // 2), "名字标签中心与图标中心不再对齐"
        )

    def test_render_fills_both_title_lines(self) -> None:
        render = function_body("BOTC_CustomRender")
        self.assertIn("SetDialogItemText(g_cSelTitle,", render)
        self.assertIn("SetDialogItemText(g_cSelTitle2,", render)


class BoardStartCountdownTest(unittest.TestCase):
    """开局 15 秒倒计时在 1920 下必须完整显示。"""

    def test_countdown_uses_right_anchor_inside_viewport(self) -> None:
        body = function_body("BOTC_BoardStart")
        m = re.search(r"DialogSetPosition\(g_tmShowDlg,\s*(c_anchor\w+),\s*(-?\d+),\s*(-?\d+)\)", body)
        self.assertIsNotNone(m, "BOTC_BoardStart 没有摆放倒计时")
        anchor, dx, dy = m.group(1), int(m.group(2)), int(m.group(3))
        width = int(
            re.search(r"DialogCreate\((\d+),\s*\d+,\s*c_anchorTop,\s*\d+,\s*\d+", function_body("BOTC_BuildTimer")).group(1)
        )
        self.assertEqual(anchor, "c_anchorTopRight", "倒计时未改右锚点")
        right = VIEW_W - dx
        self.assertEqual(right, 1900, "右锚点偏移变了，确认 16:10 仍完整可见")
        self.assertLessEqual(right, VIEW_W)
        self.assertGreaterEqual(right - width, 0, "倒计时左边缘越界")
        self.assertLessEqual(dy + 36, VIEW_H, "倒计时下边缘越界")


class NoLiteralOverflowTest(unittest.TestCase):
    """其他非夜序预览面板里，字面坐标控件的绝对范围不得越过 1920×1200。"""

    def _preview_spans(self) -> list[tuple[int, int]]:
        spans = []
        for name in PREVIEW_FUNCS:
            try:
                spans.append(function_span(name))
            except ValueError:
                continue
        return spans

    def test_literal_controls_fit_viewport(self) -> None:
        spans = self._preview_spans()
        bad = []
        for m in _CTRL.finditer(TEXT):
            if any(start <= m.start() < end for start, end in spans):
                continue
            w, h, x, y = (int(m.group(i)) for i in range(2, 6))
            if x < 0 or y < 0 or x + w > VIEW_W or y + h > VIEW_H:
                line = TEXT.count("\n", 0, m.start()) + 1
                bad.append(f"L{line}: {m.group(1)} {w}x{h} @({x},{y}) → 右 {x + w} / 下 {y + h}")
        self.assertEqual([], bad, "存在越过 1920×1200 的字面坐标控件：\n" + "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
