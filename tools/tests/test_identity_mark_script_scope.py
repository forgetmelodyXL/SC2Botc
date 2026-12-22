"""身份标记面板（mode 0）只列当前剧本角色的回归检查（2026-12-22）。

背景：说书人点座位改 / 贴身份标记时，候选来自 ``BOTC_GridBuildCat()`` 读的
``g_boardRole``（当前剧本角色表），但 181 暴乱曾由 ``BOTC_GridAddRiotManual()``
在 mode 0 里手工追加，导致「剧本里没有暴乱也能给玩家贴暴乱」。

修复口径（用户 2026-12-22）：
    · mode 0 的候选边界 = 当前剧本 ``g_boardRole``（自定义剧本 301..500 照既有规则放行）；
    · 剧本里选了、但本局没发出去的角色仍算「当前剧本可用」，照旧可以标记；
    · 不进板池的验收入口（181）只保留在【赋予能力】（mode 34），不再进身份标记面板；
    · 不能只针对 181 打补丁：目录里任何剧本外的角色都要在可见性判定处被收口。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite），
面板接线与 token 侧不受影响的部分做源码结构断言。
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

ROLE_ID_MAX = 1000
BOARD_COUNT = 151
CAT_LEN = 768
RIOT = 181
CUSTOM_LO = 301
CUSTOM_HI = 500

# 只覆盖测试用到的阵营：181 / 21 恶魔；301..500 自定义（镇民口径，只验证边界不验证阵营）；
# 其余默认镇民 0。
ROLE_TEAM = {
    5: 0,
    19: 2,
    21: 3,
    50: 3,
    113: 4,
    RIOT: 3,
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def _function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body(name: str) -> str:
    """函数体（注释 / 字符串遮罩），用于结构断言。"""
    start, end = _function_span(name)
    return clean_source()[start:end]


_STRING_RE = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def strip_comments_keep_strings(text: str) -> str:
    """遮罩注释、保留字符串字面量：galaxy_lite 需要真实字符串比较。"""
    saved: list[str] = []

    def _keep(match: re.Match[str]) -> str:
        saved.append(match.group())
        return f"\x00{len(saved) - 1}\x00"

    masked = mask_galaxy_comments_and_strings(_STRING_RE.sub(_keep, text))
    return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], masked)


def function_code(name: str) -> str:
    """函数体原文（注释遮罩、字符串保留），可直接交给 galaxy_lite 执行。"""
    start, end = _function_span(name)
    return strip_comments_keep_strings(load_script()[start:end])


BODIES = {
    name: function_code(name)
    for name in (
        "BOTC_BoardHasRole",
        "BOTC_GridCatalogClear",
        "BOTC_GridBuildCat",
        "BOTC_GridAddRiotManual",
        "BOTC_PickModeRoleAllowed",
    )
}


class PanelHarness:
    """把身份标记面板的三段真实函数接起来：目录构建 → 手工追加 → 可见性判定。"""

    def __init__(self, board: int, roles: list[int]) -> None:
        self.scope: dict = {
            "g_board": board,
            "g_boardRoleN": Array(BOARD_COUNT, "g_boardRoleN"),
            "g_boardRole": Array(BOARD_COUNT * 256, "g_boardRole"),
            "g_gridCatN": Array(6, "g_gridCatN"),
            "g_gridCatRole": Array(CAT_LEN, "g_gridCatRole"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_teller": 1,
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
        }
        for p in range(1, 14):
            self.scope["g_pickMode"].set(p, 0)
        self.scope["g_roleName"].set(RIOT, "暴乱")
        for i, r in enumerate(roles):
            self.scope["g_boardRole"].set((board * 256) + i, r)
        self.scope["g_boardRoleN"].set(board, len(roles))
        self.funcs = {
            "BOTC_BoardValid": lambda b: 1 <= b <= 150 and b != 18,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, 0),
        }
        self.funcs["BOTC_BoardHasRole"] = self.board_has_role
        self.funcs["BOTC_GridCatalogClear"] = self.grid_catalog_clear

    # ── 真实函数体的包装 ─────────────────────────────────────────────
    def board_has_role(self, r: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_BoardHasRole"], self.scope, self.funcs, ["r"], [r]
            )
        )

    def grid_catalog_clear(self) -> None:
        run_function_body(BODIES["BOTC_GridCatalogClear"], self.scope, self.funcs)

    def build_catalog(self) -> None:
        run_function_body(BODIES["BOTC_GridBuildCat"], self.scope, self.funcs)

    def inject_riot(self, p: int, mode: int) -> None:
        self.scope["g_pickMode"].set(p, mode)
        run_function_body(
            BODIES["BOTC_GridAddRiotManual"], self.scope, self.funcs, ["p"], [p]
        )

    def allowed(self, p: int, mode: int, r: int) -> bool:
        self.scope["g_pickMode"].set(p, mode)
        return bool(
            run_function_body(
                BODIES["BOTC_PickModeRoleAllowed"], self.scope, self.funcs, ["p", "r"], [p, r]
            )
        )

    def catalog_roles(self) -> list[int]:
        out: list[int] = []
        for t in range(6):
            n = int(self.scope["g_gridCatN"].get(t))
            for i in range(n):
                out.append(int(self.scope["g_gridCatRole"].get((t * 128) + i)))
        return out

    def visible_roles(self, p: int = 1, mode: int = 0) -> list[int]:
        """面板实际可点的角色：目录 ∩ 可见性判定（与 BOTC_PickRoleShowNow 同口径）。"""
        return [r for r in self.catalog_roles() if self.allowed(p, mode, r)]


class RiotNotInScriptTests(unittest.TestCase):
    """剧本不含暴乱：身份标记面板不列 181。"""

    def setUp(self) -> None:
        # 1 号板子（暗流涌动）口径：0..21，没有 181。
        self.h = PanelHarness(board=1, roles=list(range(22)))

    def test_script_without_riot_has_no_riot_in_panel(self) -> None:
        self.h.build_catalog()
        self.h.inject_riot(1, 0)
        self.assertNotIn(RIOT, self.h.catalog_roles())
        self.assertNotIn(RIOT, self.h.visible_roles())

    def test_riot_never_allowed_in_identity_mode(self) -> None:
        self.assertFalse(self.h.allowed(1, 0, RIOT))

    def test_injected_role_is_filtered_by_visibility_guard(self) -> None:
        """即使目录被手工塞进剧本外的角色，可见性判定也要挡住（不针对 181 打补丁）。"""
        self.h.build_catalog()
        self.h.scope["g_gridCatRole"].set((3 * 128) + 0, RIOT)
        self.h.scope["g_gridCatN"].set(3, 1)
        self.assertIn(RIOT, self.h.catalog_roles())
        self.assertNotIn(RIOT, self.h.visible_roles())

    def test_riot_still_available_in_grant_ability_mode(self) -> None:
        """181 的手动验收入口只在【赋予能力】（mode 34），说书人仍能验收暴乱。"""
        self.h.build_catalog()
        self.h.inject_riot(1, 34)
        self.assertIn(RIOT, self.h.catalog_roles())
        self.assertIn(RIOT, self.h.visible_roles(mode=34))

    def test_non_teller_never_gets_riot_in_any_mode(self) -> None:
        self.h.build_catalog()
        self.h.inject_riot(2, 34)
        self.assertNotIn(RIOT, self.h.catalog_roles())


class RiotInScriptTests(unittest.TestCase):
    """剧本含暴乱：面板照常出现 181（规则由剧本数据驱动，不是写死隐藏）。"""

    def test_script_with_riot_lists_it(self) -> None:
        h = PanelHarness(board=7, roles=[5, 21, RIOT, CUSTOM_LO])
        h.build_catalog()
        h.inject_riot(1, 0)
        self.assertIn(RIOT, h.catalog_roles())
        self.assertIn(RIOT, h.visible_roles())

    def test_board_change_removes_it_again(self) -> None:
        h = PanelHarness(board=7, roles=[5, 21, RIOT])
        self.assertTrue(h.allowed(1, 0, RIOT))
        # 换到不含 181 的剧本后同一判定变假
        h.scope["g_board"] = 2
        h.scope["g_boardRoleN"].set(2, 2)
        h.scope["g_boardRole"].set((2 * 256) + 0, 5)
        h.scope["g_boardRole"].set((2 * 256) + 1, 21)
        self.assertFalse(h.allowed(1, 0, RIOT))


class ScriptBoundaryScopeTests(unittest.TestCase):
    """同一函数 / 同一数据源上的越界项一并收口：mode 0 只认当前剧本角色。"""

    def test_out_of_script_roles_are_not_markable(self) -> None:
        h = PanelHarness(board=1, roles=list(range(22)))
        for r in (50, 113, 173, 179, 180, RIOT):
            with self.subTest(role=r):
                self.assertFalse(h.allowed(1, 0, r))

    def test_every_role_matches_current_script(self) -> None:
        h = PanelHarness(board=1, roles=list(range(22)))
        for r in range(ROLE_ID_MAX + 1):
            with self.subTest(role=r):
                self.assertEqual(h.allowed(1, 0, r), r in range(22))

    def test_role_on_script_but_not_dealt_is_still_markable(self) -> None:
        """剧本里选了、本局没发出去的角色照旧可标记（现有产品语义）。"""
        h = PanelHarness(board=1, roles=list(range(22)))
        # 22 人板子本局最多 12 人，绝大多数剧本角色都没发出去
        self.assertTrue(h.allowed(1, 0, 5))
        self.assertTrue(h.allowed(1, 0, 19))

    def test_custom_roles_keep_existing_rule(self) -> None:
        h = PanelHarness(board=7, roles=[CUSTOM_LO, 400, CUSTOM_HI, 5])
        h.build_catalog()
        for r in (CUSTOM_LO, 400, CUSTOM_HI):
            with self.subTest(role=r):
                self.assertIn(r, h.visible_roles())
        # 自定义剧本没勾的 DLC / 自定义角色仍然不出现
        self.assertNotIn(501, h.visible_roles())
        self.assertNotIn(700, h.visible_roles())

    def test_full_recall_board_lists_builtin_roles_only(self) -> None:
        h = PanelHarness(board=13, roles=list(range(0, 140)))
        h.build_catalog()
        self.assertIn(5, h.visible_roles())
        self.assertNotIn(RIOT, h.visible_roles())
        self.assertNotIn(150, h.visible_roles())


class PanelWiringTests(unittest.TestCase):
    """面板改动的静态接线：注入只留 mode 34，判定在共用函数里收口。"""

    def test_riot_injection_is_grant_mode_only(self) -> None:
        body = function_body("BOTC_GridAddRiotManual")
        self.assertIn("g_pickMode[p] != 34", body)
        self.assertNotIn("g_pickMode[p] != 0", body)

    def test_identity_mode_guard_uses_current_script(self) -> None:
        body = function_body("BOTC_PickModeRoleAllowed")
        self.assertIn("mode == 0 && !BOTC_BoardHasRole(r)", body)

    def test_catalog_source_is_board_roles(self) -> None:
        body = function_body("BOTC_GridBuildCat")
        self.assertIn("g_boardRoleN[b]", body)
        self.assertIn("g_boardRole[(b * 256) + i]", body)

    def test_both_pick_layouts_still_inject_for_grant_mode(self) -> None:
        for name in ("BOTC_PickLayoutStacked", "BOTC_PickLayoutFor"):
            with self.subTest(layout=name):
                self.assertIn("BOTC_GridAddRiotManual(p);", function_body(name))

    def test_token_panel_has_no_riot_entry(self) -> None:
        """token 表本来就没有 181：这次问题只在身份标记面板，token 侧无需改动。"""
        text = load_script()
        self.assertIsNone(re.search(r"g_tokRole\[\d+\]\s*=\s*181\s*;", text))
        self.assertIsNone(re.search(r"g_tokName\[181\]\s*=", text))


if __name__ == "__main__":
    unittest.main()
