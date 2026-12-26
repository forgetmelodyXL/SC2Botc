"""【赋予能力】两处改动（2026-12-26）。

① 选能力面板底部新增【全部角色】：列表模式（34）↔ 全部内置角色分类面板（65）互相切换；
   65 复用全员追忆（板 13）那套分类布局，角色池由 BOTC_GridBuildGrantAll 提供，
   覆盖内置 0..300 里带自动化能力的角色（含不进普通板池的 172 / 174 / 179 / 180 / 181）。
② 自定义角色（301..500）没有自动化能力：在身份网格里点它给出明确提示并留在面板；
   BOTC_GrantApply 对自定义 / 传奇 / 奇遇 / 未分配编号一律拒绝并说明原因，不再并到「先选择一个」。

行为用例直接执行 scripts/BOTC.galaxy 里的真实函数体（galaxy_lite），
布局与接线只做源码结构断言。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)

TELLER = 1
CUSTOM_ROLE = 301
LEGEND_ROLE = 176          # 灯神（team 4）
QIJING_ROLE = 173          # 邪恶茶会（team 5）
BUILTIN_MAX = 300

# 用例里用到的角色索引 → 阵营（与脚本 g_roleTeam 一致）
TEAM_OF = {
    0: 0,      # 洗衣妇
    56: 0,     # 哲学家
    143: 0,    # 全员追忆占位（失忆的镇民）
    144: 1,    #
    145: 2,
    146: 3,
    172: 2,    # 酿酒师（爪牙，不进普通板池的赋予目标）
    173: 5,    # 邪恶茶会（奇遇）
    174: 1,    # 隐士
    175: 5,    # 疯子助手（奇遇）
    176: 4,    # 灯神（传奇）
    179: 0,    # 公主
    180: 2,    # 亡魂
    181: 3,    # 暴乱
    182: 4,    # 骗人精（传奇）
    183: 4,    # 小提琴手（传奇）
    CUSTOM_ROLE: 0,   # 自定义角色
}

NAME_OF = {
    0: "洗衣妇",
    56: "哲学家",
    143: "失忆的镇民",
    172: "酿酒师",
    173: "邪恶茶会",
    174: "隐士",
    176: "灯神",
    179: "公主",
    180: "亡魂",
    181: "暴乱",
    CUSTOM_ROLE: "测试自定义角色",
}


def span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def body(name: str) -> str:
    start, end = span(name)
    return RAW[start:end]


def body_code(name: str) -> str:
    start, end = span(name)
    return CLEAN[start:end]


def strip_comments(text: str) -> str:
    """去掉 // 与 /* */ 注释、保留字符串内容（galaxy_lite 不认注释，但认字符串）。"""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        char = text[i]
        nxt = text[i + 1] if i + 1 < n else "\0"
        if in_string:
            out.append(char)
            if char == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def executable(name: str) -> str:
    return strip_comments(body(name))


def role_tables() -> tuple[Array, Array]:
    names = Array(1001, "g_roleName")
    teams = Array(1001, "g_roleTeam")
    for role, name in NAME_OF.items():
        if role <= BUILTIN_MAX:
            names.set(role, name)
    for role, team in TEAM_OF.items():
        if role <= BUILTIN_MAX:
            teams.set(role, team)
    return names, teams


def pickable_scope() -> tuple[dict, dict]:
    names, teams = role_tables()
    scope = {"g_roleName": names, "g_roleTeam": teams}
    funcs = {"BOTC_RoleIsBuiltin": lambda r: 0 <= r <= BUILTIN_MAX}
    return scope, funcs


def pickable_callable(names: Array, teams: Array):
    scope = {"g_roleName": names, "g_roleTeam": teams}
    funcs = {"BOTC_RoleIsBuiltin": lambda r: 0 <= r <= BUILTIN_MAX}
    code = executable("BOTC_GrantRolePickable")
    return lambda r: bool(
        run_function_body(code, scope, funcs, params=["r"], args=[r])
    )


class GrantRolePickableTest(unittest.TestCase):
    """BOTC_GrantRolePickable：决定「哪些角色能被赋予」。"""

    def pickable(self, role: int) -> bool:
        scope, funcs = pickable_scope()
        return bool(
            run_function_body(
                executable("BOTC_GrantRolePickable"),
                scope,
                funcs,
                params=["r"],
                args=[role],
            )
        )

    def test_builtin_roles_with_ability_are_pickable(self) -> None:
        for role in (0, 56, 172, 174, 179, 180, 181):
            self.assertTrue(self.pickable(role), f"内置角色 {role} 应当可以赋予能力")

    def test_placeholder_legend_and_qijing_rejected(self) -> None:
        for role in (143, 144, 145, 146):
            self.assertFalse(self.pickable(role), f"占位身份 {role} 不能赋予能力")
        for role in (173, 175, LEGEND_ROLE, 182, 183):
            self.assertFalse(self.pickable(role), f"传奇 / 奇遇角色 {role} 不能赋予能力")

    def test_custom_and_unassigned_rejected(self) -> None:
        self.assertFalse(self.pickable(CUSTOM_ROLE), "自定义角色没有自动化能力")
        self.assertFalse(self.pickable(400), "自定义角色没有自动化能力")
        self.assertFalse(self.pickable(900), "未分配编号不提供")
        self.assertFalse(self.pickable(-1), "越界编号不提供")


class GridBuildGrantAllTest(unittest.TestCase):
    """BOTC_GridBuildGrantAll：全部角色分类面板的角色池。"""

    def run_builder(self) -> tuple[Array, Array]:
        names, teams = role_tables()
        catalog = Array(768, "g_gridCatRole")
        counts = Array(6, "g_gridCatN")
        scope = {
            "g_roleName": names,
            "g_roleTeam": teams,
            "g_gridCatRole": catalog,
            "g_gridCatN": counts,
            "c_roleBuiltinMax": BUILTIN_MAX,
        }

        def clear() -> None:
            for i in range(768):
                catalog.set(i, -1)
            for t in range(6):
                counts.set(t, 0)

        funcs = {
            "BOTC_RoleIsBuiltin": lambda r: 0 <= r <= BUILTIN_MAX,
            "BOTC_GridCatalogClear": clear,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_GrantRolePickable": pickable_callable(names, teams),
        }
        run_function_body(executable("BOTC_GridBuildGrantAll"), scope, funcs)
        return catalog, counts

    def test_pool_contains_builtin_ability_roles(self) -> None:
        catalog, counts = self.run_builder()
        picked: list[int] = []
        for team in range(4):
            for i in range(int(counts.get(team))):
                picked.append(int(catalog.get((team * 128) + i)))
        self.assertIn(0, picked)
        self.assertIn(172, picked, "酿酒师 172 也要出现在全部角色面板")
        self.assertIn(174, picked, "隐士 174 也要出现在全部角色面板")
        self.assertIn(179, picked)
        self.assertIn(180, picked)
        self.assertIn(181, picked)
        for banned in (143, 144, 145, 146, 173, 175, LEGEND_ROLE, 182, 183):
            self.assertNotIn(banned, picked, f"角色 {banned} 不该出现在全部角色面板")

    def test_categories_cover_four_teams(self) -> None:
        _catalog, counts = self.run_builder()
        self.assertGreater(int(counts.get(0)), 0, "镇民分类不能为空")
        self.assertGreater(int(counts.get(1)), 0, "外来者分类不能为空")
        self.assertGreater(int(counts.get(2)), 0, "爪牙分类不能为空")
        self.assertGreater(int(counts.get(3)), 0, "恶魔分类不能为空")


class GrantApplyGuardTest(unittest.TestCase):
    """BOTC_GrantApply：选了不可赋予的角色时的提示。"""

    def apply(self, selected: int) -> list[str]:
        notices: list[str] = []
        names, teams = role_tables()
        scope = {
            "g_teller": TELLER,
            "g_grantSeatEdit": 0,
            "g_grantRoleSel": selected,
            "g_seatOn": _seat_on(),
            "g_roleName": names,
            "g_roleTeam": teams,
        }
        funcs = {
            "libNtve_gf_DialogItemEditValue": lambda ctl, p: "3",
            "BOTC_TextNum": lambda s: int(s),
            "BOTC_Notice": lambda p, s: notices.append(s),
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
            "BOTC_RoleIsBuiltin": lambda r: 0 <= r <= BUILTIN_MAX,
            "BOTC_GrantRolePickable": pickable_callable(names, teams),
        }
        run_function_body(executable("BOTC_GrantApply"), scope, funcs)
        return notices

    def test_custom_role_notice_mentions_no_automation(self) -> None:
        notices = self.apply(CUSTOM_ROLE + 1)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("自定义角色", notices[0])
        self.assertIn("没有自动化能力", notices[0])

    def test_legend_role_notice_mentions_no_ability(self) -> None:
        notices = self.apply(LEGEND_ROLE + 1)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("没有可赋予的自动化能力", notices[0])

    def test_empty_selection_keeps_old_notice(self) -> None:
        notices = self.apply(0)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("先选择一个", notices[0])

    def test_placeholder_role_rejected(self) -> None:
        notices = self.apply(144)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("没有可赋予的自动化能力", notices[0])


def _seat_on() -> Array:
    seat_on = Array(14, "g_seatOn")
    for q in range(2, 14):
        seat_on.set(q, True)
    return seat_on


class GrantAllPanelWiringTest(unittest.TestCase):
    """按钮、模式与接线（源码结构断言）。"""

    def test_button_created_in_pick_dialog(self) -> None:
        code = body_code("BOTC_BuildPick")
        self.assertIn("g_pickGrantAllBtn = BOTC_NewButton(", code)
        self.assertIn("全部角色", body("BOTC_BuildPick"))
        self.assertIn("DialogControlSetVisible(g_pickGrantAllBtn", code)

    def test_button_only_in_grant_modes(self) -> None:
        code = body_code("BOTC_PickFilter")
        self.assertIn("g_pickMode[p] == 34 || g_pickMode[p] == 65", code)
        self.assertIn("g_pickGrantAllBtn", code)

    def test_mode_65_uses_category_layout(self) -> None:
        self.assertIn("g_pickMode[p] == 65", body_code("BOTC_PickUseCategory"))
        self.assertIn("BOTC_GridBuildGrantAll()", body_code("BOTC_PickLayoutFor"))

    def test_click_switches_between_modes(self) -> None:
        code = body_code("BOTC_ClickPanelShared")
        self.assertIn("c == g_pickGrantAllBtn", code)
        self.assertIn("BOTC_GrantRoleOpenAll()", code)
        self.assertIn("BOTC_GrantRoleOpen()", code)

    def test_pick_choose_handles_both_modes(self) -> None:
        code = body_code("BOTC_PickChoose")
        self.assertIn("g_pickMode[ob] == 34 || g_pickMode[ob] == 65", code)
        self.assertIn("BOTC_RoleIsCustom(idx)", code)
        self.assertIn("没有自动化能力", body("BOTC_PickChoose"))

    def test_grant_panels_hide_unrelated_bottom_buttons(self) -> None:
        for name in ("BOTC_GrantRoleOpen", "BOTC_GrantRoleOpenAll"):
            code = body_code(name)
            self.assertIn("DialogControlSetVisible(g_blockBtnPick", code)
            self.assertIn("DialogControlSetVisible(g_kickBtnPick", code)

    def test_all_role_panel_registered(self) -> None:
        self.assertIn("void   BOTC_GrantRoleOpenAll ();", CLEAN, "模式 65 的入口必须先声明")
        self.assertIn("BOTC_GridBuildGrantAll", CLEAN)


if __name__ == "__main__":
    unittest.main()
