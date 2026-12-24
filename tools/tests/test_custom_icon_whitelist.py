"""自定义传奇 / 奇遇角色图标白名单（2026-12-24）。

口径：

* 自定义传奇 / 奇遇角色只允许把私货商人（130）或灯神（176）作为图标基底；
* 图标候选按白名单生成，不靠扫描上限或逐个排除，新增传奇 / 奇遇角色默认不进候选；
* 图标选择弹窗与配板「强制入场角色」共用 ``BOTC_CIconCatalogBuild()`` 这一份候选表。

行为用例用 ``galaxy_lite`` 执行脚本里的真实函数体；接线与源码结构做源码断言。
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
from galaxy_lite import Array, param_names, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TEXT = SCRIPT.read_bytes().decode("utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(TEXT)

BODY_CACHE: dict[str, str] = {}


def function_body(name: str) -> str:
    """取函数定义的原始函数体（跳过前面的原型声明，保留字符串与注释）。"""
    if name in BODY_CACHE:
        return BODY_CACHE[name]
    needle = f" {name} ("
    pos = 0
    while True:
        pos = CLEAN.index(needle, pos)
        line_end = CLEAN.index("\r\n", pos)
        if "{" in CLEAN[pos:line_end]:
            opening = CLEAN.index("{", pos)
            closing = matching_brace(CLEAN, opening)
            BODY_CACHE[name] = TEXT[opening + 1 : closing]
            return BODY_CACHE[name]
        pos = line_end


def executable(body: str) -> str:
    """把 galaxy_lite 不支持的字符串字面量换成 0，再去掉注释。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


def bind(name: str, scope: dict, funcs: dict):
    """把脚本里的真实函数包成 galaxy_lite 可调用的实现（共享同一份 scope 与 funcs）。"""
    names = param_names(CLEAN, name)
    body = executable(function_body(name))

    def call(*args):
        local = dict(scope)
        for param, value in zip(names, args):
            local[param] = value
        return run_function_body(body, local, funcs)

    return call


WHITELIST_NAMES = (
    "BOTC_CIconLegendSourceCount",
    "BOTC_CIconLegendSourceRole",
    "BOTC_CIconLegendSourceOk",
)


def whitelist_funcs(scope: dict) -> dict:
    funcs: dict = {}
    for name in WHITELIST_NAMES:
        funcs[name] = bind(name, scope, funcs)
    return funcs


def role_team_map(teams: dict[int, int]):
    return lambda r: teams.get(r, -1) if 0 <= r <= 1000 else -1


def build_catalog(teams: dict[int, int]) -> dict:
    """用真实函数体跑一次 BOTC_CIconCatalogBuild()，返回其全局数组。"""
    g_roleTeam = Array(1001, "g_roleTeam")
    for role, team in teams.items():
        g_roleTeam.set(role, team)
    scope = {
        "g_roleTeam": g_roleTeam,
        "g_gridCatRole": Array(768, "g_gridCatRole"),
        "g_gridCatN": Array(6, "g_gridCatN"),
    }
    funcs = whitelist_funcs(scope)
    funcs["BOTC_GridCatalogClear"] = bind("BOTC_GridCatalogClear", scope, funcs)
    funcs["BOTC_RoleTeam"] = role_team_map(teams)
    run_function_body(executable(function_body("BOTC_CIconCatalogBuild")), scope, funcs)
    return scope


def catalog_roles(scope: dict, cat: int) -> list[int]:
    count = int(scope["g_gridCatN"].get(cat))
    return [int(scope["g_gridCatRole"].get((cat * 128) + i)) for i in range(count)]


class WhitelistTableTests(unittest.TestCase):
    """白名单本身只有两张图标，新角色默认不在里面。"""

    def setUp(self) -> None:
        self.funcs = whitelist_funcs({})

    def test_whitelist_has_exactly_two_sources(self) -> None:
        count = self.funcs["BOTC_CIconLegendSourceCount"]()
        self.assertEqual(count, 2)
        roles = [self.funcs["BOTC_CIconLegendSourceRole"](i) for i in range(count)]
        self.assertEqual(roles, [130, 176])
        self.assertEqual(self.funcs["BOTC_CIconLegendSourceRole"](count), -1)

    def test_only_bootlegger_and_djinn_are_allowed(self) -> None:
        ok = self.funcs["BOTC_CIconLegendSourceOk"]
        for role in (130, 176):
            with self.subTest(role=role):
                self.assertTrue(ok(role))
        # 内置其它传奇 / 奇遇，以及以后新增的传奇 / 奇遇，默认都不在白名单。
        for role in (0, 21, 73, 88, 89, 100, 113, 173, 174, 175, 177, 178, 182, 183, 184, 185, 301):
            with self.subTest(role=role):
                self.assertFalse(ok(role))


class CatalogBuildTests(unittest.TestCase):
    """用真实候选表函数验证：两类候选各只有一个，新角色不会自动漏进来。"""

    TEAMS = {
        0: 0,
        21: 3,
        27: 0,
        88: 4,
        89: 4,
        113: 5,
        130: 5,
        143: 0,
        144: 0,
        145: 0,
        146: 0,
        147: 0,
        173: 5,
        174: 1,
        175: 5,
        176: 4,
        177: 4,
        178: 4,
        182: 4,
        183: 4,
        184: 4,   # 假设以后新增的传奇角色
        185: 5,   # 假设以后新增的奇遇角色
        301: 4,
        302: 5,
    }

    @classmethod
    def setUpClass(cls) -> None:
        cls.scope = build_catalog(cls.TEAMS)

    def test_legend_category_contains_only_djinn(self) -> None:
        self.assertEqual(catalog_roles(self.scope, 4), [176])

    def test_miracle_category_contains_only_bootlegger(self) -> None:
        self.assertEqual(catalog_roles(self.scope, 5), [130])

    def test_no_other_legend_or_new_role_leaks_into_candidates(self) -> None:
        listed = {
            role
            for cat in range(6)
            for role in catalog_roles(self.scope, cat)
        }
        for role in (88, 89, 113, 173, 175, 177, 178, 182, 183, 184, 185, 301, 302):
            with self.subTest(role=role):
                self.assertNotIn(role, listed)
        # 基础四类不受白名单影响。
        self.assertIn(0, catalog_roles(self.scope, 0))
        self.assertIn(21, catalog_roles(self.scope, 3))
        self.assertIn(174, catalog_roles(self.scope, 1))
        # 失忆占位 143..147 仍然不出现。
        for role in range(143, 148):
            with self.subTest(role=role):
                self.assertNotIn(role, listed)


class CatalogSourceTests(unittest.TestCase):
    """候选表由白名单驱动，且玩家侧编辑器与说书人侧入口共用这一份。"""

    def test_catalog_uses_whitelist_not_scan_exclusions(self) -> None:
        catalog = function_body("BOTC_CIconCatalogBuild")
        self.assertIn("BOTC_CIconLegendSourceCount(); i += 1", catalog)
        self.assertIn("r = BOTC_CIconLegendSourceRole(i);", catalog)
        self.assertNotIn("r != 130 && r != 176", catalog)
        self.assertNotIn("r == 182", catalog)
        # 基础四类扫描不再接收传奇 / 奇遇。
        self.assertIn("if (t < 0 || t > 3) {", catalog)

    def test_both_edit_entries_share_one_catalog(self) -> None:
        self.assertEqual(TEXT.count("void BOTC_CIconCatalogBuild () {"), 1)
        # 自定义角色编辑器（玩家自定义角色侧）与配板「强制入场角色」（说书人侧）都重建同一份候选表。
        for name in ("BOTC_CIconPickRender", "BOTC_CIconPickOpen", "BOTC_CForcePickRender"):
            with self.subTest(function=name):
                self.assertIn("BOTC_CIconCatalogBuild();", function_body(name))


class MatchTeamWhitelistTests(unittest.TestCase):
    """图标与角色类型的匹配闸门也走白名单，旧存档里的其它传奇图标会回落到默认。"""

    def test_legend_icon_gate_accepts_only_whitelist(self) -> None:
        teams = {130: 5, 176: 4, 73: 0, 21: 3, 88: 4, 175: 5, 177: 4, 178: 4, 182: 4, 183: 4}
        scope = {"g_roleTeam": Array(1001, "g_roleTeam")}
        for role, team in teams.items():
            scope["g_roleTeam"].set(role, team)
        funcs = whitelist_funcs(scope)
        funcs["BOTC_CRoleIsLegendTeam"] = bind("BOTC_CRoleIsLegendTeam", scope, funcs)
        funcs["BOTC_RoleTeam"] = role_team_map(teams)
        match = bind("BOTC_CRoleIconMatchTeam", scope, funcs)

        for team in (4, 5):
            for icon in (130, 176):
                with self.subTest(team=team, icon=icon):
                    self.assertTrue(match(team, icon))
        for icon in (88, 175, 177, 178, 182, 183):
            with self.subTest(icon=icon):
                self.assertFalse(match(4, icon))
        self.assertFalse(match(5, 175))
        self.assertFalse(match(0, 130))
        self.assertTrue(match(0, 73))
        self.assertTrue(match(3, 21))


if __name__ == "__main__":
    unittest.main()
