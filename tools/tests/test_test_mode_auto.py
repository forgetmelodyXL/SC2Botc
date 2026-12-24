"""测试模式（2026-12-23）：入口改为按人数自动常驻。

锁定三点：
    · 本局人数不足 6 人（含说书人）时测试模式开启，6 人及以上关闭；
    · 说书人工具里的【测试模式】开关与【代理座位】按钮都已删除（2026-12-24 删除按钮），
      代理改为按人数自动生效；
    · 开局 / 重开一局 / 有人进出都按当时人数重算，不残留上一局的开关与代理格。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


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


def solo_on(humans: int, teller: int = 1) -> bool:
    """执行真实 BOTC_TestSoloOn，人数用假的 BOTC_HumanN 提供。"""
    return run_function_body(
        executable_body("BOTC_TestSoloOn"),
        {"g_teller": teller},
        {"BOTC_HumanN": lambda: humans},
    )


class TestModeAutoTests(unittest.TestCase):
    """人数判定：<6 开启，>=6 关闭（含说书人，1 人 = 说书人自己）。"""

    def test_five_humans_enable(self) -> None:
        for humans in (1, 2, 3, 4, 5):
            self.assertTrue(solo_on(humans), f"{humans} 人应开启测试模式")

    def test_six_humans_disable(self) -> None:
        for humans in (6, 7, 12):
            self.assertFalse(solo_on(humans), f"{humans} 人应关闭测试模式")

    def test_invalid_teller_keeps_off(self) -> None:
        self.assertFalse(solo_on(5, teller=0))
        self.assertFalse(solo_on(5, teller=14))

    def test_state_is_not_cached(self) -> None:
        # 判定只读当前人数：同一次会话里人数从 5 变 6 立刻关闭，不需要任何开关记账。
        calls = {"humans": 5}
        funcs = {"BOTC_HumanN": lambda: calls["humans"]}
        scope = {"g_teller": 1}
        first = run_function_body(executable_body("BOTC_TestSoloOn"), scope, funcs)
        calls["humans"] = 6
        second = run_function_body(executable_body("BOTC_TestSoloOn"), scope, funcs)
        self.assertTrue(first)
        self.assertFalse(second)


class TestModeEntryRemovedTests(unittest.TestCase):
    """说书人工具入口：手动开关与【代理座位】按钮都已删除，代理随人数自动生效。"""

    def test_manual_switch_removed(self) -> None:
        for gone in (
            "g_specTestBtn",
            "g_testSolo",
            "BOTC_TestModeToggle",
            "BOTC_TestSoloAvailable",
            "测试模式：开启",
        ):
            self.assertNotIn(gone, RAW, f"{gone} 应已删除")

    def test_proxy_button_and_its_branches_removed(self) -> None:
        for gone in (
            "g_specProxyBtn",
            "g_proxyPick",
            "BOTC_TestProxyArm",
            "BOTC_TestSoloRender",
            "代理座位：未选",
        ):
            self.assertNotIn(gone, RAW, f"{gone} 应已删除")

    def test_fake_seat_is_still_proxied_automatically(self) -> None:
        # 按钮删除后代理能力保留：唤醒假座位、打开假座位技能面板都会自动记下 g_proxySeat。
        self.assertIn("g_proxySeat = q;", body("BOTC_WakeApply"))
        self.assertIn("g_proxySeat = p;", body("BOTC_SkillOpen"))
        self.assertIn("g_proxySeat >=", body("BOTC_SkillPickerForPlayer"))


class TestModeRecomputeTests(unittest.TestCase):
    """重算时机：开局 / tick / 重开一局都在人数变化后重判一次。"""

    def run_sync(self, humans: int, proxy: int):
        """按当前人数执行一次 BOTC_TestModeSync，返回 (代理格, 调用记录)。"""
        calls: list = []
        funcs = {
            "BOTC_TestSoloOn": lambda: solo_on(humans),
            "DialogSetVisible": lambda dlg, group, visible: calls.append(("dialog", dlg, visible)),
            "PlayerGroupSingle": lambda p: ("group", p),
        }
        scope = {
            "g_teller": 1,
            "g_proxySeat": proxy,
            "g_awake": Array(14, "g_awake"),
            "g_skillDlg": Array(14, "g_skillDlg"),
        }
        scope["g_awake"].set(proxy if 2 <= proxy <= 13 else 2, True)
        run_function_body(executable_body("BOTC_TestModeSync"), scope, funcs)
        return scope["g_proxySeat"], calls

    def test_five_humans_keep_proxy(self) -> None:
        proxy, calls = self.run_sync(5, 5)
        self.assertEqual(proxy, 5)
        self.assertEqual(calls, [])

    def test_six_humans_clear_proxy(self) -> None:
        proxy, calls = self.run_sync(6, 5)
        self.assertEqual(proxy, 0)
        self.assertIn(("dialog", 0, False), calls)      # 代理面板被收起（g_skillDlg 桩为 0）

    def test_restart_recomputes_without_leftover(self) -> None:
        # 上一局 5 人、代理着座位 5；重开时来了第 6 个人 → 立刻按 6 人重算，代理格不残留。
        proxy, _ = self.run_sync(6, 5)
        self.assertEqual(proxy, 0)
        # 第二局仍然是 5 人：自动重新开启，但代理格是空的，不继承上一局。
        proxy, _ = self.run_sync(5, 0)
        self.assertEqual(proxy, 0)

    def test_reset_and_tick_and_start_call_sync(self) -> None:
        reset = executable_body("BOTC_ResetGameVars")
        self.assertIn("BOTC_TestModeSync();", reset)
        self.assertIn("g_testSendN = 0;", reset)
        self.assertIn("g_testSinkN = 0;", reset)
        tick = executable_body("BOTC_Tick_Func")
        self.assertIn("BOTC_TestModeSync();", tick)
        self.assertLess(
            tick.index("BOTC_LeftCheck();"), tick.index("BOTC_TestModeSync();")
        )
        start = executable_body("BOTC_GameStartGo")
        self.assertIn("BOTC_TestModeSync();", start)


if __name__ == "__main__":
    unittest.main()
