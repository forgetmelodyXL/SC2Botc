"""传奇角色 / 奇遇角色在界面上的合并入口（2026-12-20）回归。

口径：只合并界面，不动底层。

* 自定义剧本页与自定义角色编辑器把 team 4（传奇）/ team 5（奇遇）合成一个「传奇/奇遇」入口
  （UI 分类 4），角色列表、计数、右侧已选槽位、删除映射都按合并后的口径走。
* 底层 ``g_roleTeam``、``BOTC_CatCap``（每类各 4）、随机配板 ``g_legendN`` / ``g_miracleN``、
  分享码拒绝 team 4/5 的逻辑都保持原样，仍然按两个 team 分别处理。
* 选「传奇/奇遇」新建角色时默认图标统一为私货商人 130；已有角色的 176 / 130 都保留。
* 图标选择页仍按「传奇角色」「奇遇角色」两个分类展示候选，两类图标互相通用。

行为用例在 galaxy_lite 里执行脚本里的真实函数体；UI 接线（按钮个数、渲染循环、点击分支）
做源码结构断言。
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
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TEXT = SCRIPT.read_bytes().decode("utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(TEXT)

ROLE_ID_MAX = int(re.search(r"const\s+int\s+c_roleIdMax\s*=\s*(\d+)\s*;", TEXT).group(1))


def function_body(name: str) -> str:
    """取函数定义的原始函数体（跳过前面的原型声明，保留字符串与注释）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = CLEAN.index(needle, pos)
        line_end = CLEAN.index("\r\n", pos)
        if "{" in CLEAN[pos:line_end]:
            opening = CLEAN.index("{", pos)
            closing = matching_brace(CLEAN, opening)
            return TEXT[opening + 1 : closing]
        pos = line_end


def executable(body: str) -> str:
    """把 galaxy_lite 不支持的字符串字面量换成 0，再去掉注释（文案另用原文断言）。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


class Scripted:
    """按需解释执行脚本里的真实函数，供被测函数调用。"""

    def __init__(self) -> None:
        self._cache: dict[str, str] = {}

    def body(self, name: str) -> str:
        if name not in self._cache:
            self._cache[name] = executable(function_body(name))
        return self._cache[name]

    def bind(self, name: str, scope: dict, **extra):
        def call(*args):
            local = dict(scope)
            local.update(extra)
            return run_function_body(self.body(name), local, {})

        return call


SCRIPTED = Scripted()

SIGNATURE_RE = re.compile(
    r"^(?:void|bool|int|string|text|fixed|color)\s+(\w+)\s*\(([^)]*)\)\s*\{",
    re.MULTILINE,
)


PARAMS_CACHE: dict[str, list[str]] = {}


def parameter_names(name: str) -> list[str]:
    if name in PARAMS_CACHE:
        return PARAMS_CACHE[name]
    for match in SIGNATURE_RE.finditer(CLEAN):
        if match.group(1) == name:
            raw = match.group(2).strip()
            names = [] if not raw else [part.strip().split()[-1] for part in raw.split(",")]
            PARAMS_CACHE[name] = names
            return names
    raise AssertionError(f"脚本里找不到函数签名 {name}()")


def bind_scripted(name: str, scope: dict, funcs: dict):
    """把脚本里的真实函数包成 galaxy_lite 可调用的实现（共享同一份 scope 与 funcs）。"""
    names = parameter_names(name)
    body = SCRIPTED.body(name)

    def call(*args):
        local = dict(scope)
        for param, value in zip(names, args):
            local[param] = value
        return run_function_body(body, local, funcs)

    return call


SCRIPT_DEPENDENCIES = (
    "BOTC_CIconLegendSourceCount",
    "BOTC_CIconLegendSourceRole",
    "BOTC_CIconLegendSourceOk",
    "BOTC_CUIRoleCatHas",
    "BOTC_CRoleIsLegendTeam",
    "BOTC_CatCap",
    "BOTC_CustomSlotBase",
    "BOTC_CustomSlotMax",
)


def harness_funcs(scope: dict, extra: dict | None = None) -> dict:
    funcs: dict = {}
    for name in SCRIPT_DEPENDENCIES:
        funcs[name] = bind_scripted(name, scope, funcs)
    if extra:
        funcs.update(extra)
    return funcs


def run_helper(name: str, scope: dict, extra: dict | None = None):
    return run_function_body(SCRIPTED.body(name), scope, harness_funcs(scope, extra))


def role_team_map(teams: dict[int, int]):
    return lambda r: teams.get(r, 0)


class CategoryMappingTest(unittest.TestCase):
    """UI 分类 ↔ 底层 team 的映射。"""

    def test_cat_of_merges_team_4_and_5(self) -> None:
        for team, want in ((0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 4)):
            with self.subTest(team=team):
                self.assertEqual(run_helper("BOTC_CUIRoleCatOf", {"team": team}), want)

    def test_cat_of_rejects_out_of_range(self) -> None:
        for team in (-1, 6, 9):
            with self.subTest(team=team):
                self.assertEqual(run_helper("BOTC_CUIRoleCatOf", {"team": team}), -1)

    def test_merged_category_accepts_both_legend_teams(self) -> None:
        teams = Array(1001, "g_roleTeam")
        for role in (176, 177, 178, 301):
            teams.set(role, 4)
        for role in (113, 130, 302):
            teams.set(role, 5)
        teams.set(21, 3)
        scope = {"g_roleTeam": teams}

        def has(cat: int, role: int) -> bool:
            local = dict(scope)
            local.update({"cat": cat, "r": role})
            return bool(run_helper("BOTC_CUIRoleCatHas", local))

        self.assertTrue(has(4, 176))
        self.assertTrue(has(4, 130))
        self.assertFalse(has(4, 21))
        self.assertFalse(has(3, 130))
        self.assertTrue(has(3, 21))

    def test_cat_count_is_five(self) -> None:
        self.assertEqual(run_helper("BOTC_CUIRoleCatCount", {}), 5)

    def test_merged_cat_name_is_legend_miracle(self) -> None:
        body = function_body("BOTC_CUIRoleCatName")
        self.assertIn('"传奇/奇遇"', body)
        # 其它分类仍复用 BOTC_CustomCatName，图标页的两类名称不受影响。
        self.assertIn("BOTC_CustomCatName(cat)", body)
        self.assertIn('"传奇角色"', function_body("BOTC_CustomCatName"))
        self.assertIn('"奇遇角色"', function_body("BOTC_CustomCatName"))


class CapacityTest(unittest.TestCase):
    """上限：合并后显示 8，底层每类仍然各 4。"""

    def test_bottom_caps_stay_four_per_team(self) -> None:
        for cat, want in ((0, 14), (1, 6), (2, 6), (3, 6), (4, 4), (5, 4)):
            with self.subTest(cat=cat):
                self.assertEqual(run_helper("BOTC_CatCap", {"cat": cat}), want)

    def test_merged_display_cap_is_eight(self) -> None:
        for cat, want in ((0, 14), (1, 6), (3, 6), (4, 8)):
            with self.subTest(cat=cat):
                self.assertEqual(
                    run_helper("BOTC_CUIRoleCatCap", {"cat": cat}), want
                )

    def test_merged_slots_use_legend_row_plus_overflow_row(self) -> None:
        # 34..37 是第 1 行（原传奇行），38..41 是第 2 行（原奇遇行），合并后共 8 格。
        self.assertEqual(run_helper("BOTC_CUISlotBase", {"cat": 4}), 34)
        self.assertEqual(run_helper("BOTC_CUISlotMax", {"cat": 4}), 8)
        self.assertEqual(
            run_helper("BOTC_CUISlotBase", {"cat": 4})
            + run_helper("BOTC_CUISlotMax", {"cat": 4}),
            42,
        )
        self.assertEqual(run_helper("BOTC_CUISlotBase", {"cat": 3}), 28)
        self.assertEqual(run_helper("BOTC_CUISlotMax", {"cat": 3}), 6)


class RoleListTest(unittest.TestCase):
    """合并分类的角色列表与计数。"""

    def make_scope(self, named: set[int], picked: set[int], teams: dict[int, int]):
        team_arr = Array(ROLE_ID_MAX + 1, "g_roleTeam")
        name_arr = Array(ROLE_ID_MAX + 1, "g_roleName")
        sel_arr = Array(ROLE_ID_MAX + 1, "g_csel")
        for role, team in teams.items():
            team_arr.set(role, team)
        for role in named:
            name_arr.set(role, 1)
        for role in picked:
            sel_arr.set(role, 1)
        return {
            "g_roleTeam": team_arr,
            "g_roleName": name_arr,
            "g_csel": sel_arr,
            "c_roleIdMax": ROLE_ID_MAX,
        }

    def test_merged_list_walks_both_teams_in_role_order(self) -> None:
        scope = self.make_scope(
            named={176, 130, 301, 21},
            picked=set(),
            teams={176: 4, 130: 5, 301: 4, 21: 3},
        )
        funcs = {"BOTC_CustomRoleVisible": lambda r: True}
        self.assertEqual(
            run_helper("BOTC_CUIRoleCatN", dict(scope, cat=4), funcs), 3
        )
        listed = [
            run_helper("BOTC_CUIRoleCatAt", dict(scope, cat=4, i=i), funcs)
            for i in range(3)
        ]
        self.assertEqual(listed, [130, 176, 301])
        self.assertEqual(
            run_helper("BOTC_CUIRoleCatAt", dict(scope, cat=4, i=3), funcs), -1
        )

    def test_hidden_and_empty_slots_are_skipped(self) -> None:
        scope = self.make_scope(
            named={176, 130},
            picked=set(),
            teams={176: 4, 130: 5},
        )
        funcs = {"BOTC_CustomRoleVisible": lambda r: r != 130}
        self.assertEqual(run_helper("BOTC_CUIRoleCatN", dict(scope, cat=4), funcs), 1)
        self.assertEqual(
            run_helper("BOTC_CUIRoleCatAt", dict(scope, cat=4, i=0), funcs), 176
        )

    def test_picked_counter_sums_both_teams(self) -> None:
        scope = self.make_scope(
            named={176, 130},
            picked={176, 130},
            teams={176: 4, 130: 5},
        )
        funcs = {"BOTC_CustomRoleVisible": lambda r: True}
        self.assertEqual(run_helper("BOTC_CUIRoleCatPicked", dict(scope, cat=4), funcs), 2)
        self.assertEqual(run_helper("BOTC_CUIRoleCatPicked", dict(scope, cat=3), funcs), 0)


class IconRuleTest(unittest.TestCase):
    """默认图标 130 与两类图标互通。"""

    def test_default_icon_is_bootlegger_for_both_legend_teams(self) -> None:
        for team in (4, 5):
            with self.subTest(team=team):
                self.assertEqual(
                    run_helper("BOTC_CRoleDefaultIcon", {"team": team}), 130
                )
        for team in (0, 1, 2, 3):
            with self.subTest(team=team):
                self.assertEqual(
                    run_helper("BOTC_CRoleDefaultIcon", {"team": team}), 73
                )

    def test_legend_icons_are_interchangeable_but_not_cross_group(self) -> None:
        funcs = {"BOTC_RoleTeam": role_team_map({130: 5, 176: 4, 73: 0, 21: 3})}

        def match(team: int, icon: int) -> bool:
            return bool(
                run_helper(
                    "BOTC_CRoleIconMatchTeam", {"team": team, "icon": icon}, funcs
                )
            )

        self.assertTrue(match(4, 176))
        self.assertTrue(match(4, 130))
        self.assertTrue(match(5, 130))
        self.assertTrue(match(5, 176))
        self.assertFalse(match(4, 73))
        self.assertFalse(match(5, 21))
        self.assertFalse(match(0, 130))
        self.assertTrue(match(0, 73))
        # 白名单之外的传奇 / 奇遇图标同样不能当自定义角色基底（2026-12-24）。
        self.assertFalse(match(4, 88))
        self.assertFalse(match(4, 177))
        self.assertFalse(match(5, 175))
        # 179..181 仍不能当图标基底。
        self.assertFalse(match(4, 179))


class BoardPageWiringTest(unittest.TestCase):
    """自定义剧本页：5 个分类按钮 + 合并列表 + 合并已选行。"""

    def test_build_creates_five_category_buttons(self) -> None:
        body = function_body("BOTC_BuildCustom")
        self.assertIn("for (i = 0; i < 5; i += 1) {", body)
        self.assertIn("BOTC_CUIRoleCatName(i)", body)
        self.assertNotIn("g_cCatBtn[i] = BOTC_NewButton(g_cDlg, 190, 50, 25 + (i * 240), 70, BOTC_CustomCatName(i))", body)

    def test_render_uses_merged_names_counts_and_slots(self) -> None:
        body = function_body("BOTC_CustomRender")
        self.assertIn("BOTC_CUIRoleCatName(i)", body)
        self.assertIn("BOTC_CUIRoleCatPicked(i)", body)
        self.assertIn("BOTC_CUIRoleCatCap(i)", body)
        self.assertIn("BOTC_CUISlotBase(i)", body)
        self.assertIn("BOTC_CUISlotMax(i)", body)
        self.assertIn("BOTC_CUIRoleCatN(g_cat)", body)
        self.assertIn("BOTC_CUIRoleCatAt(g_cat, (g_cpage * 54) + i)", body)
        # 合并后不再按两个底层 team 分两行渲染。
        self.assertNotIn("g_roleTeam[r] != i", body)
        self.assertNotIn("BOTC_CustomSlotBase(i)", body)

    def test_click_and_unpick_follow_the_same_order(self) -> None:
        click = function_body("BOTC_CustomClick")
        self.assertIn("for (i = 0; i < 5; i += 1) {", click)
        self.assertIn("BOTC_CUIRoleCatAt(g_cat, (g_cpage * 54) + i)", click)
        unpick = function_body("BOTC_CustomUnpick")
        self.assertIn("for (t = 0; t < 5; t += 1) {", unpick)
        self.assertIn("BOTC_CUIRoleCatHas(t, r)", unpick)
        self.assertIn("BOTC_CUISlotBase(t) + BOTC_CUISlotMax(t)", unpick)
        # 渲染与取消选中必须用同一套顺序：两边都按 UI 分类 + 角色号升序。
        render = function_body("BOTC_CustomRender")
        self.assertIn("BOTC_CUIRoleCatHas(i, r)", render)

    def test_overflow_hint_names_underlying_team_cap(self) -> None:
        body = function_body("BOTC_CustomToggle")
        self.assertIn("【传奇/奇遇】中", body)
        self.assertIn("BOTC_CUIRoleCatOf(cat) == 4", body)
        self.assertIn("BOTC_CatCap(cat)", body)


class RoleEditorWiringTest(unittest.TestCase):
    """自定义角色编辑器：合并按钮 + 图标页保留两类候选。"""

    def test_editor_builds_five_team_buttons(self) -> None:
        body = function_body("BOTC_CMgrBuild")
        self.assertIn("for (i = 0; i < 5; i += 1) {", body)
        self.assertIn("BOTC_CUIRoleCatName(i)", body)

    def test_editor_marks_merged_category_selected(self) -> None:
        body = function_body("BOTC_CMgrRender")
        self.assertIn("BOTC_CUIRoleCatOf(team) == i", body)
        self.assertIn("BOTC_CUIRoleCatName(i)", body)

    def test_editor_keeps_underlying_team_when_clicking_merged(self) -> None:
        body = function_body("BOTC_CMgrClick")
        self.assertIn("for (i = 0; i < 5; i += 1) {", body)
        self.assertIn("BOTC_CRoleIsLegendTeam(g_roleTeam[g_cMgrSel])", body)
        self.assertIn("g_cMgrLastTeam = tm;", body)
        # 从别的阵营切进「传奇/奇遇」时落到 team 5（奇遇），默认图标随之是 130。
        self.assertIn("tm = 5;", body)

    def test_icon_picker_still_shows_two_legend_categories(self) -> None:
        render = function_body("BOTC_CIconPickRender")
        self.assertIn("(legend && i >= 4)", render)
        self.assertIn("BOTC_CRoleEditCatName(i)", render)
        click = function_body("BOTC_CMgrClick")
        self.assertIn("BOTC_CRoleIsLegendTeam(g_roleTeam[g_cMgrSel])", click)
        # 图标候选池仍按 team 4 / team 5 分两个分类（灯神 176 / 私货商人 130），
        # 但两类候选只来自白名单，不再靠扫描上限 / 逐个排除（2026-12-24）。
        catalog = function_body("BOTC_CIconCatalogBuild")
        self.assertIn("BOTC_CIconLegendSourceRole(i)", catalog)
        self.assertNotIn("r != 130 && r != 176", catalog)


class UnderlyingLogicUntouchedTest(unittest.TestCase):
    """底层 team 4 / team 5 的判定保持原样。"""

    def test_random_deal_keeps_four_legend_and_four_miracle(self) -> None:
        body = function_body("BOTC_CustomStart")
        self.assertIn("if (g_roleTeam[r] == 4 && g_legendN >= 4) { continue; }", body)
        self.assertIn("if (g_roleTeam[r] == 5 && g_miracleN >= 4) { continue; }", body)
        self.assertIn("if (g_roleTeam[r] != 4 && g_roleTeam[r] != 5) { continue; }", body)

    def test_share_code_import_still_rejects_legend_and_miracle(self) -> None:
        # 导入端不变：码里出现传奇 / 奇遇仍然拒收（用户 2026-12-22 只改了导出）。
        body = function_body("BOTC_ShareCheck")
        self.assertIn("c_shareErrLegend", body)
        self.assertIn("== 4 ||", body)
        self.assertIn("== 5", body)

    def test_share_code_export_skips_legend_and_miracle(self) -> None:
        # 用户 2026-12-22：导出改为自动忽略传奇 / 奇遇、其余角色照常生成，不再整份拒绝。
        body = function_body("BOTC_ShareExportCheck")
        self.assertNotIn("c_shareErrLegend", body)
        self.assertIn("== 4 ||", body)
        self.assertIn("== 5", body)
        self.assertIn("continue;", body)

    def test_minister_and_genie_builtin_teams_unchanged(self) -> None:
        # 内置 113 暴风捕手（奇遇 team 5）/ 130 私货商人（奇遇）/ 176 灯神（传奇）的阵营数据不动。
        self.assertIn("g_roleTeam[113] = 5;", TEXT)
        self.assertIn("g_roleTeam[130] = 5;", TEXT)
        self.assertRegex(TEXT, r"g_roleTeam\[176\] = 4;")


if __name__ == "__main__":
    unittest.main()
