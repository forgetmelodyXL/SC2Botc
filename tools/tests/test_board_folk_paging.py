"""民间剧本选板页分页回归（2026-12-23）。

用户口径：民间剧本合并四张新板（18 毕业考试 / 19 环首奇景 / 20 长夜险恶 / 21 翻云覆雨）后
共 13 个剧本（自定义入口 + 12 张板），一页 12 格放不下 → 第 13 个槽位进第二页；
【上一页】/【下一页】放在【换说书人】左边。槽位号（18→9、19→10、20→11、21→12）
留到合并阶段再排，本分支只锁 12 + 1 的分页边界。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
合并阶段才会出现的 13 格民间剧本用「真实 BOTC_BoardAtSlot + 4 个新槽位」临时拼装验证。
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
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)

# 民间剧本当前（合并前）的 9 格：自定义入口 + 8 张板
FOLK_SLOTS_BEFORE = [-1, 4, 5, 6, 8, 9, 11, 12, 13]
# 合并后第 9..12 格（用户：18→9、19→10、20→11、21→12）
FOLK_SLOTS_AFTER = [18, 19, 20, 21]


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


def clean_body(name: str) -> str:
    start, end = function_span(name)
    return CLEAN[start:end]


def slot_func(injected: str = ""):
    """把真实 BOTC_BoardAtSlot 包成可调用对象；injected 用于模拟合并后的新槽位。"""
    source = clean_body("BOTC_BoardAtSlot")
    if injected:
        # 注释已被遮罩成空格，行尾会留空白，所以按位置定位民间剧本分支末尾的 return 0;。
        tail = source.index("if (g_boardPage == 3) {")
        cut = source.rfind("        return 0;", 0, tail)
        if cut < 0:
            raise AssertionError("BOTC_BoardAtSlot 民间剧本分支结构已变化")
        source = source[:cut] + injected + source[cut:]
    return lambda slot, page: run_function_body(source, {"g_boardPage": page}, {}, ["slot"], [slot])


def slot_total(at_slot) -> int:
    return int(
        run_function_body(
            clean_body("BOTC_BoardPageItems"),
            {},
            {"BOTC_BoardAtSlot": lambda slot: at_slot(slot)},
        )
    )


def page_count(slot_total_func) -> int:
    return int(
        run_function_body(
            clean_body("BOTC_BoardPageCount"),
            {},
            {
                "BOTC_BoardPageItems": slot_total_func,
                "BOTC_BoardPageSize": lambda: run_function_body(
                    clean_body("BOTC_BoardPageSize"), {}, {}
                ),
            },
        )
    )


def page_slot(page_idx: int, local: int) -> int:
    return int(
        run_function_body(
            clean_body("BOTC_BoardPageSlot"),
            {},
            {
                "BOTC_BoardPageSize": lambda: run_function_body(
                    clean_body("BOTC_BoardPageSize"), {}, {}
                )
            },
            ["pageIdx", "localSlot"],
            [page_idx, local],
        )
    )


class PagingLayoutTests(unittest.TestCase):
    """布局与控件：一页 12 格、数组 13 位、按钮在【换说书人】左边。"""

    def test_page_capacity_is_twelve(self) -> None:
        self.assertEqual(run_function_body(clean_body("BOTC_BoardPageSize"), {}, {}), 12)

    def test_slot_controls_hold_thirteen_slots(self) -> None:
        # 第 13 个槽位（全局槽位 12）必须有控件位，否则第二页没有格子可画
        for name in ("g_boardBtn", "g_boardPic", "g_boardDiffP", "g_boardDiffS"):
            self.assertIn(f"int[13]     {name};", RAW)

    def test_nav_buttons_sit_left_of_teller_swap(self) -> None:
        self.assertIn('g_chgBtn = BOTC_NewButton(g_boardDlg, 260, 46, 1300, 932, "换说书人");', RAW)
        self.assertIn('g_boardPrevBtn = BOTC_NewButton(g_boardDlg, 150, 46, 980, 932, "上一页");', RAW)
        self.assertIn('g_boardNextBtn = BOTC_NewButton(g_boardDlg, 150, 46, 1140, 932, "下一页");', RAW)
        # 下一页右边缘 1140 + 150 = 1290，不超过换说书人左边缘 1300
        self.assertLess(1140 + 150, 1300)

    def test_nav_hidden_on_custom_editor(self) -> None:
        text = body("BOTC_CustomShowEditor")
        self.assertIn("DialogControlSetVisible(g_boardPrevBtn, PlayerGroupAll(), false);", text)
        self.assertIn("DialogControlSetVisible(g_boardNextBtn, PlayerGroupAll(), false);", text)

    def test_nav_render_guards(self) -> None:
        text = body("BOTC_BoardNavRender")
        for guard in ("!g_boardOpen", "g_boardStarting", "g_cOpen", "g_cMgrOpen", "g_introOn", "g_phase != 0"):
            self.assertIn(guard, text)
        self.assertIn("g_boardPageIdx > 0", text)
        self.assertIn("g_boardPageIdx + 1 < BOTC_BoardPageCount()", text)


class PagingBoundaryTests(unittest.TestCase):
    """12 + 1 边界：12 格一页，第 13 格进第二页。"""

    def test_twelve_slots_stay_on_one_page(self) -> None:
        self.assertEqual(slot_total(lambda slot: 100 + slot if slot < 12 else 0), 12)
        self.assertEqual(page_count(lambda: 12), 1)

    def test_thirteen_slots_trigger_second_page(self) -> None:
        self.assertEqual(slot_total(lambda slot: 100 + slot if slot < 13 else 0), 13)
        self.assertEqual(page_count(lambda: 13), 2)

    def test_page_slot_math_never_overlaps(self) -> None:
        first = [page_slot(0, i) for i in range(12)]
        self.assertEqual(first, list(range(12)))
        self.assertEqual(page_slot(1, 0), 12)      # 第二页第 1 格 = 第 13 个槽位
        self.assertEqual(page_slot(1, 1), 13)      # 第二页第 2 格起是空槽
        self.assertFalse(set(first) & {page_slot(1, i) for i in range(12)})

    def test_current_categories_page_counts(self) -> None:
        # 合并后：官方 3 / 华灯 5 / DLC 1 仍是单页；民间剧本 13 个剧本 → 2 页。
        real = slot_func()
        for page, expected, pages in (
            (1, 3, 1),
            (2, len(FOLK_SLOTS_BEFORE) + len(FOLK_SLOTS_AFTER), 2),
            (3, 5, 1),
            (4, 1, 1),
        ):
            self.assertEqual(slot_total(lambda slot, p=page: real(slot, p)), expected, page)
            self.assertEqual(page_count(lambda n=expected: n), pages, page)


class MergedFolkPageTests(unittest.TestCase):
    """合并阶段 13 格民间剧本：第二页能进入、翻页不串槽。"""

    @classmethod
    def setUpClass(cls) -> None:
        injected = "".join(
            f"        if (slot == {9 + index}) {{\r\n            return {board};\r\n        }}\r\n"
            for index, board in enumerate(FOLK_SLOTS_AFTER)
        )
        cls.real = slot_func(injected)
        cls.folk = staticmethod(lambda slot: cls.real(slot, 2))

    def test_folk_page_has_thirteen_scripts(self) -> None:
        expected = FOLK_SLOTS_BEFORE + FOLK_SLOTS_AFTER
        self.assertEqual([self.folk(slot) for slot in range(13)], expected)
        self.assertEqual(len(expected), 13)
        self.assertEqual(self.folk(13), 0)
        self.assertEqual(slot_total(self.folk), 13)
        self.assertEqual(page_count(lambda: 13), 2)

    def test_second_page_only_holds_slot_twelve(self) -> None:
        page_one = [self.folk(page_slot(0, i)) for i in range(12)]
        page_two = [self.folk(page_slot(1, i)) for i in range(12)]
        self.assertEqual(page_one, FOLK_SLOTS_BEFORE + FOLK_SLOTS_AFTER[:3])
        self.assertEqual(page_two[0], 21)          # 第 13 个剧本在第二页第一格
        self.assertEqual(page_two[1:], [0] * 11)   # 其余格为空，不串槽
        self.assertFalse(set(page_one) & set(page_two))

    def test_existing_slots_keep_their_numbers(self) -> None:
        # 本任务不改槽位号：0..8 仍是自定义入口 + 原 8 张板
        self.assertEqual([self.folk(slot) for slot in range(9)], FOLK_SLOTS_BEFORE)


class PagingWiringTests(unittest.TestCase):
    """渲染 / 点击 / 复位都必须走页号换算，避免第二页点到第一页的格子。"""

    def test_render_uses_page_slot(self) -> None:
        text = body("BOTC_BoardRender")
        self.assertIn("b = BOTC_BoardAtSlot(BOTC_BoardPageSlot(g_boardPageIdx, i));", text)
        self.assertIn("BOTC_BoardNavRender();", text)
        self.assertIn("if (g_boardPageIdx >= BOTC_BoardPageCount()) {", text)

    def test_click_uses_page_slot(self) -> None:
        text = body("BOTC_ClickDo")
        self.assertIn("b = BOTC_BoardAtSlot(BOTC_BoardPageSlot(g_boardPageIdx, q));", text)
        for button, step in (("g_boardPrevBtn", "-= 1"), ("g_boardNextBtn", "+= 1")):
            self.assertIn(f"c == {button}", text)
            self.assertIn(f"g_boardPageIdx {step};", text)

    def test_page_index_resets_on_open_and_tab_switch(self) -> None:
        self.assertIn("g_boardPageIdx = 0;", body("BOTC_BoardOpen"))
        # 四个一级分类切换都要回到第一页
        self.assertEqual(body("BOTC_ClickDo").count("g_boardPageIdx = 0;"), 4)


if __name__ == "__main__":
    unittest.main()
