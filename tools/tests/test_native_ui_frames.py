"""原生同步帧白名单回归（2026-12-23）。

背景：
    · 2026-12-19 为隐藏底部 APM，`BOTC_LeaderPanelSuppress()` 把原生同步帧 0..39 全关，
      连带关掉了 31 ConsolePanel（指令卡，巡逻 P 的热键）和 36 ArmyButton（F2 选择全部军队），
      玩家反馈自己的初始单位按 F2 选不中、按 P 没有巡逻；
    · 修复口径：0..39 里只放开 31 / 36，其余帧（含 32 IdleWorkerButton）继续隐藏；
      31 / 36 必须显式 true，旧版全关已经下发过，重开一局也要能放回来。

本测试只做静态断言，不依赖引擎：函数体必须保持「白名单 if + else 全关」的形状，
帧号假设与官方 `natives.galaxy` 常量一致，防止以后改帧号或误把 32 一起放开。
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
LAYOUT = (
    PROJECT_ROOT
    / "assets"
    / "game"
    / "Base.SC2Data"
    / "UI"
    / "Layout"
    / "BotcChatHide.SC2Layout"
)
NATIVES = (
    PROJECT_ROOT
    / "tools"
    / "vendor"
    / "galaxy_libs"
    / "98370"
    / "TriggerLibs"
    / "natives.galaxy"
)

FUNC_NAME = "BOTC_LeaderPanelSuppress"
KEPT_FRAMES = ("c_syncFrameTypeConsolePanel", "c_syncFrameTypeArmyButton")
HIDDEN_SPOT_CHECK = ("c_syncFrameTypeIdleWorkerButton", "c_syncFrameTypeStatusUI")


def _clean_script() -> str:
    return mask_galaxy_comments_and_strings(SCRIPT.read_bytes().decode("utf-8-sig"))


def _function_body(clean: str, name: str) -> str:
    match = re.search(rf"\bvoid\s+{name}\s*\(\s*\)", clean)
    if match is None:
        raise AssertionError(f"未找到函数 {name}")
    opening = clean.index("{", match.end())
    closing = matching_brace(clean, opening)
    return clean[opening + 1 : closing]


def _normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _sync_frame_constants() -> dict[str, int]:
    source = NATIVES.read_bytes().decode("utf-8-sig")
    return {
        name: int(value)
        for name, value in re.findall(
            r"const int (c_syncFrameType[A-Za-z]+)\s*=\s*(\d+);", source
        )
    }


class NativeUiFrameTests(unittest.TestCase):
    def setUp(self) -> None:
        self.body = _normalized(_function_body(_clean_script(), FUNC_NAME))

    def test_loop_still_covers_whole_sync_frame_range(self) -> None:
        self.assertIn("f = c_syncFrameTypeFirst;", self.body)
        self.assertIn("for ( ; f <= c_syncFrameTypeLast ; f += 1 )", self.body)

    def test_whitelist_is_exactly_console_and_army_button(self) -> None:
        condition = re.search(r"if \((.*?)\) \{", self.body)
        self.assertIsNotNone(condition, "缺少白名单 if")
        guarded = set(re.findall(r"c_syncFrameType[A-Za-z]+", condition.group(1)))
        self.assertEqual(guarded, set(KEPT_FRAMES))

    def test_whitelist_frames_are_explicitly_shown(self) -> None:
        shown = re.findall(
            r"UISetFrameVisible\(PlayerGroupAll\(\), f, true\);", self.body
        )
        self.assertEqual(len(shown), 1)
        self.assertIn("} else { UISetFrameVisible(PlayerGroupAll(), f, false); }", self.body)

    def test_other_frames_stay_hidden(self) -> None:
        for frame in HIDDEN_SPOT_CHECK:
            self.assertNotIn(frame, self.body)

    def test_init_calls_suppress_once(self) -> None:
        clean = _clean_script()
        self.assertEqual(clean.count(f"{FUNC_NAME}();"), 1)


class SyncFrameNumberTests(unittest.TestCase):
    def test_frame_numbers_match_documentation(self) -> None:
        constants = _sync_frame_constants()
        self.assertEqual(constants["c_syncFrameTypeFirst"], 0)
        self.assertEqual(constants["c_syncFrameTypeLast"], 39)
        self.assertEqual(constants["c_syncFrameTypeConsolePanel"], 31)
        self.assertEqual(constants["c_syncFrameTypeIdleWorkerButton"], 32)
        self.assertEqual(constants["c_syncFrameTypeStatusUI"], 35)
        self.assertEqual(constants["c_syncFrameTypeArmyButton"], 36)


class LayoutHidesConsoleVisualTests(unittest.TestCase):
    """31 / 36 引擎可见后，界面要靠 layout 的 Alpha=0 + 挪屏藏掉（不能再用 Visible=false 关热键）。"""

    def setUp(self) -> None:
        self.layout = LAYOUT.read_bytes().decode("utf-8-sig")

    def _block(self, name: str) -> str:
        start = self.layout.index(f'name="{name}"')
        end = self.layout.index("</Frame>", start)
        return self.layout[start:end]

    def test_console_container_alpha_hidden(self) -> None:
        block = self._block("GameUI/UIContainer/ConsoleUIContainer")
        self.assertIn('<Alpha val="0"/>', block)
        self.assertIn('offset="4000"', block)
        self.assertNotIn('<Visible val="false"/>', block)

    def test_army_button_alpha_hidden(self) -> None:
        block = self._block("GameUI/UIContainer/ConsoleUIContainer/ArmyButton")
        self.assertIn('<Alpha val="0"/>', block)
        self.assertNotIn('<Visible val="false"/>', block)


if __name__ == "__main__":
    unittest.main()
