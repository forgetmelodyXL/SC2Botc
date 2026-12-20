"""变脸师（117）选能力弹窗 · 删除【永久失去】按钮的结构断言（2026-12-20）。

用户 2026-12-20 口径：这个说书人弹窗（`BOTC_FacePickOpen()`，`g_pickMode[p] == 48`）
底部只保留【取消（今晚不给）】，原来的【永久失去】按钮整体删除 —— 按钮文案 / 显隐、
点击处理、`BOTC_FaceLoseNow()` 与 `g_faceFail` 记账及夜序跳过判断一并清掉，
底部按钮随删减居中，不留空位。

弹窗与失忆者（46）/ 食人族（47）/ 小精灵（49）共用同一个 `g_pickDlg`，
所以对按钮的改动只允许落在模式 48 上，其余模式的位置与显隐必须保持原样。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


class FaceChangerPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str, raw: bool = True) -> str:
        """按蒙版定位函数体；raw = True 返回含注释与字符串的原文。"""
        for match in FUNCTION_DEF.finditer(self.clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(self.clean, opening)
            if closing < 0:
                continue
            return (self.text if raw else self.clean)[opening + 1 : closing]
        raise AssertionError(f"脚本里找不到函数 {name}()")

    def test_permanent_cancel_fully_removed(self) -> None:
        """永久失去按钮与它依赖的状态、函数都不应再出现在脚本里。"""
        self.assertNotIn('"永久失去"', self.text)
        self.assertNotIn("BOTC_FaceLoseNow", self.text)
        self.assertNotIn("g_faceFail", self.text)

    def test_panel_keeps_tonight_cancel_only(self) -> None:
        """模式下只剩【取消（今晚不给）】，不再改写右下角按钮。"""
        pick_open = self.body("BOTC_FacePickOpen")
        self.assertIn('"取消（今晚不给）"', pick_open)
        self.assertIn("DialogControlSetVisible(g_pickClear", pick_open)
        self.assertNotIn("g_pickClose", pick_open)

    def test_shared_grid_hides_close_for_facechanger(self) -> None:
        """共用网格里模式 48 与 46 / 47 / 49 一样藏掉右下角按钮，且不再改它的文案。"""
        pick_filter = self.body("BOTC_PickFilter", raw=False)
        self.assertIn(
            "g_pickMode[p] == 46 || g_pickMode[p] == 47 || g_pickMode[p] == 48 || g_pickMode[p] == 49",
            pick_filter,
        )
        self.assertNotIn('StringToText("永久失去")', self.body("BOTC_PickFilter"))

    def test_bottom_button_centered_in_facechanger_mode(self) -> None:
        """模式 48 的底部按钮挪到 1170 宽弹窗正中，其它模式回到右侧原位。"""
        pick_filter = self.body("BOTC_PickFilter", raw=False)
        self.assertEqual(pick_filter.count("if (g_pickMode[p] == 48) {"), 1)
        centered = "DialogControlSetPosition(g_pickClear, PlayerGroupSingle(p), c_anchorTopLeft, 460, 812)"
        restored = "DialogControlSetPosition(g_pickClear, PlayerGroupSingle(p), c_anchorTopLeft, 690, 812)"
        self.assertIn(centered, pick_filter)
        self.assertIn(restored, pick_filter)
        self.assertLess(pick_filter.index(centered), pick_filter.index(restored))
        # 居中之后才按 show 决定显隐；模式 48 不在任何 show = false 分支里，按钮仍然可用。
        self.assertLess(
            pick_filter.index(centered),
            pick_filter.index("DialogControlSetVisible(g_pickClear, PlayerGroupSingle(p), show)"),
        )

    def test_click_handlers_have_no_permanent_branch(self) -> None:
        """两个右下角点击处理里都不再有模式 48 的永久失去分支。"""
        click_do = self.body("BOTC_ClickDo", raw=False)
        self.assertNotIn("g_pickMode[p] == 48", click_do)
        self.assertNotIn("BOTC_FaceLoseNow", click_do)

    def test_night_scan_only_dedupes_by_night(self) -> None:
        """夜序里变脸师仍按「今晚问过就不重复问」跳过，不再有永久失败的跳过条件。"""
        self.assertIn("g_faceDone[i] == g_nightNum", self.clean)


if __name__ == "__main__":
    unittest.main()
