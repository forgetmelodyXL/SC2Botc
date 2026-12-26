"""角色 / token 选择入口「只列当前剧本」边界回归检查（2026-12-22）。

背景：
    · 身份标记面板（mode 0）候选来自 ``BOTC_GridBuildCat()`` 读的 ``g_boardRole``，
      但 181 暴乱曾由 ``BOTC_GridAddRiotManual()`` 手工追加，绕过了剧本边界；
    · token 面板按 256 个固定槽位（``g_tokName`` / ``g_tokRole``）渲染，
      默认也按 ``g_boardRole`` 过滤，必须确认没有任何「角色网格 / 手工注入」派生路径。

修复口径（用户 2026-12-22，两轮补充后）：
    · 默认入口（身份标记、token 标记、改身份、麻脸巫婆、说书人技能等）只列当前剧本角色，
      剧本外角色及其 token 都不显示；
    · 「赋予 / 获得某角色能力」类入口（赋予能力 34、科学怪人 32、疯子假能力 33、
      哲学家 / 炼金术士 / 食人族 / 变脸师 / 瘟疫医生 / 说书人技能 / 姑获鸟 / 酿酒师等）
      同样只列剧本内角色，原有阵营 / 相克 / 不在场约束不变；46 失忆者首夜走独立全角色池，不在这条线上；
    · token 面板额外允许「魔典上确实已经存在的角色」（系统会给它打 token），
      剧本外又不在魔典上的角色仍然不显示；通用 token（``g_tokRole = -1``）不受影响。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）。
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

# 「赋予 / 获得某角色能力」类模式（BOTC_PickModeGrantsAbility）。
# 【炼金术士模式 21 已删除】（用户 2026-12-25）：能力改成配板阶段定死，不再有说书人替他挑爪牙的面板。
GRANT_MODES = (8, 9, 32, 33, 34, 35, 36, 39, 40, 47, 48, 52, 57, 60, 61, 63)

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
        "BOTC_PickModeGrantsAbility",
        "BOTC_PickModeRoleAllowed",
        "BOTC_RoleInScript",
        "BOTC_RoleInScriptOrGrim",
        "BOTC_TokHidden",
        "BOTC_TokVisibleFor",
    )
}


def token_table() -> tuple[dict[int, str], dict[int, int]]:
    """从脚本初始化里抽出 256 个 token 槽的名字与归属角色。"""
    text = load_script()
    names: dict[int, str] = {}
    roles: dict[int, int] = {}
    for match in re.finditer(r'g_tokName\[(\d+)\]\s*=\s*"((?:[^"\\]|\\.)*)"', text):
        names[int(match.group(1))] = match.group(2)
    for match in re.finditer(r"g_tokRole\[(\d+)\]\s*=\s*(-?\d+)", text):
        roles[int(match.group(1))] = int(match.group(2))
    return names, roles


class PanelHarness:
    """身份 / 能力选角面板：目录构建 + 可见性判定。"""

    def __init__(self, board: int, roles: list[int]) -> None:
        self.scope: dict = {
            "g_board": board,
            "g_boardRoleN": Array(BOARD_COUNT, "g_boardRoleN"),
            "g_boardRole": Array(BOARD_COUNT * 256, "g_boardRole"),
            "g_gridCatN": Array(6, "g_gridCatN"),
            "g_gridCatRole": Array(CAT_LEN, "g_gridCatRole"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickAttachSeat": Array(14, "g_pickAttachSeat"),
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
            "BOTC_BoardValid": lambda b: 1 <= b <= 150,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, 0),
            "BOTC_RoleInPlay": lambda r: False,
            "BOTC_AmneCanPickRole": lambda r: True,
        }
        self.funcs["BOTC_BoardHasRole"] = self.board_has_role
        self.funcs["BOTC_GridCatalogClear"] = self.grid_catalog_clear
        self.funcs["BOTC_RoleInScript"] = self.role_in_script
        self.funcs["BOTC_RoleInScriptOrGrim"] = self.role_in_script_or_grim
        self.funcs["BOTC_PickModeGrantsAbility"] = self.grants_ability

    def grants_ability(self, mode: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_PickModeGrantsAbility"], self.scope, self.funcs, ["mode"], [mode]
            )
        )

    # ── 真实函数体的包装 ─────────────────────────────────────────────
    def board_has_role(self, r: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_BoardHasRole"], self.scope, self.funcs, ["r"], [r]
            )
        )

    def grid_catalog_clear(self) -> None:
        run_function_body(BODIES["BOTC_GridCatalogClear"], self.scope, self.funcs)

    def role_in_script(self, r: int) -> bool:
        return bool(
            run_function_body(BODIES["BOTC_RoleInScript"], self.scope, self.funcs, ["r"], [r])
        )

    def role_in_script_or_grim(self, r: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_RoleInScriptOrGrim"], self.scope, self.funcs, ["r"], [r]
            )
        )

    def build_catalog(self) -> None:
        run_function_body(BODIES["BOTC_GridBuildCat"], self.scope, self.funcs)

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


class TokenHarness:
    """token 面板：256 个固定槽 + 真实 BOTC_TokHidden / BOTC_TokVisibleFor。"""

    # 传奇角色 / 角色机制类 token：本来就不在 g_boardRole 里，由各自的开关或在场判定放行。
    DOCUMENTED_EXCEPTIONS = {107, 133, 134, 179, 206, 220, 221, 223, 228}

    def __init__(self, board: int, roles: list[int], in_play: tuple[int, ...] = ()) -> None:
        names, roles_map = token_table()
        self.scope: dict = {
            "g_board": board,
            # 【自定义 token V3】256..511 的自定义块：本套用例只查 0..255，这里固定成「一枚都没分配」
            "c_tokCustomMin": 256,
            "g_cTokN": 0,
            "g_boardRoleN": Array(BOARD_COUNT, "g_boardRoleN"),
            "g_boardRole": Array(BOARD_COUNT * 256, "g_boardRole"),
            "g_tokName": Array(256, "g_tokName"),
            "g_tokRole": Array(256, "g_tokRole"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_fakeTok": Array(14 * 256, "g_fakeTok"),
            "g_tokFake": False,
            "g_teller": 1,
            "g_testSelfOn": False,
            "g_legacyOn": Array(182, "g_legacyOn"),
            "g_mark": Array(200, "g_mark"),
            "g_lmOn": False,
        }
        for t in range(256):
            self.scope["g_tokRole"].set(t, -1)
        for t, name in names.items():
            self.scope["g_tokName"].set(t, name)
        for t, role in roles_map.items():
            self.scope["g_tokRole"].set(t, role)
        for i, r in enumerate(roles):
            self.scope["g_boardRole"].set((board * 256) + i, r)
        self.scope["g_boardRoleN"].set(board, len(roles))
        self.in_play = set(in_play)
        self.board_legacy = set()
        self.funcs = {
            "BOTC_BoardValid": lambda b: 1 <= b <= 150,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, 0),
            "BOTC_RoleInPlay": lambda r: r in self.in_play,
            "BOTC_RoleOnBoard": lambda r: r in roles,
            "BOTC_IsDeathTok": lambda t: False,
            "BOTC_CannSeat": lambda: 0,
            "BOTC_CannAbilitySeat": lambda: 0,
            "BOTC_StormInGame": lambda: False,
            "BOTC_HolySoulOn": lambda: False,
            "BOTC_HasCustomRoleOnBoard": lambda: False,
            "BOTC_TokMarkedFor": lambda ob, t: False,
            "BOTC_BoardLegacyHas": lambda r: r in self.board_legacy,
        }
        self.funcs["BOTC_BoardHasRole"] = self.board_has_role
        self.funcs["BOTC_RoleInScript"] = self.role_in_script
        self.funcs["BOTC_RoleInScriptOrGrim"] = self.role_in_script_or_grim
        self.funcs["BOTC_TokHidden"] = self.hidden
        self.funcs["BOTC_TokCustomLive"] = lambda t: False

    def board_has_role(self, r: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_BoardHasRole"], self.scope, self.funcs, ["r"], [r]
            )
        )

    def role_in_script(self, r: int) -> bool:
        return bool(
            run_function_body(BODIES["BOTC_RoleInScript"], self.scope, self.funcs, ["r"], [r])
        )

    def role_in_script_or_grim(self, r: int) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_RoleInScriptOrGrim"], self.scope, self.funcs, ["r"], [r]
            )
        )

    def hidden(self, t: int, ob: int = 1) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_TokHidden"], self.scope, self.funcs, ["t", "ob"], [t, ob]
            )
        )

    def visible(self, t: int, ob: int = 1) -> bool:
        return bool(
            run_function_body(
                BODIES["BOTC_TokVisibleFor"], self.scope, self.funcs, ["ob", "t"], [ob, t]
            )
        )


class RiotNotInScriptTests(unittest.TestCase):
    """剧本不含暴乱：身份 / 能力 / token 面板都不列 181。"""

    def setUp(self) -> None:
        self.h = PanelHarness(board=1, roles=list(range(22)))

    def test_identity_panel_has_no_riot(self) -> None:
        self.h.build_catalog()
        self.assertNotIn(RIOT, self.h.catalog_roles())
        self.assertNotIn(RIOT, self.h.visible_roles())
        self.assertFalse(self.h.allowed(1, 0, RIOT))

    def test_grant_ability_panel_has_no_riot(self) -> None:
        """【赋予能力】也不再放开剧本外角色（2026-12-22 第二轮口径）。"""
        self.h.build_catalog()
        self.assertNotIn(RIOT, self.h.catalog_roles())
        self.assertFalse(self.h.allowed(1, 34, RIOT))

    def test_token_panel_has_no_riot_slot(self) -> None:
        names, roles = token_table()
        self.assertNotIn(RIOT, roles.values())
        self.assertFalse(any("暴乱" in name for name in names.values()))

    def test_injected_riot_token_is_still_hidden(self) -> None:
        """即使有人给 181 补一个 token 槽，剧本边界也会把它挡在面板之外。"""
        h = TokenHarness(board=1, roles=list(range(22)))
        h.scope["g_tokName"].set(181, "暴乱")
        h.scope["g_tokRole"].set(181, RIOT)
        self.assertTrue(h.hidden(181))
        self.assertFalse(h.visible(181))

    def test_injected_riot_in_catalog_is_filtered(self) -> None:
        self.h.build_catalog()
        self.h.scope["g_gridCatRole"].set((3 * 128) + 0, RIOT)
        self.h.scope["g_gridCatN"].set(3, 1)
        self.assertIn(RIOT, self.h.catalog_roles())
        self.assertNotIn(RIOT, self.h.visible_roles())


class RiotInScriptTests(unittest.TestCase):
    """剧本含暴乱：面板照常出现（规则由剧本数据驱动，不是写死隐藏）。"""

    def test_script_with_riot_lists_it(self) -> None:
        h = PanelHarness(board=7, roles=[5, 21, RIOT, CUSTOM_LO])
        h.build_catalog()
        self.assertIn(RIOT, h.catalog_roles())
        self.assertIn(RIOT, h.visible_roles())
        self.assertTrue(h.allowed(1, 0, RIOT))

    def test_board_change_removes_it_again(self) -> None:
        h = PanelHarness(board=7, roles=[5, 21, RIOT])
        self.assertTrue(h.allowed(1, 0, RIOT))
        h.scope["g_board"] = 2
        h.scope["g_boardRoleN"].set(2, 2)
        h.scope["g_boardRole"].set((2 * 256) + 0, 5)
        h.scope["g_boardRole"].set((2 * 256) + 1, 21)
        self.assertFalse(h.allowed(1, 0, RIOT))


class ScriptBoundaryScopeTests(unittest.TestCase):
    """同一判定收口：mode 0 与所有「赋予 / 获得能力」入口只认当前剧本角色。"""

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

    def test_grant_modes_reject_out_of_script_roles(self) -> None:
        """赋予能力（34）/ 科学怪人（32）/ 疯子假能力（33）都只认当前剧本角色。"""
        h = PanelHarness(board=1, roles=list(range(22)))
        h.funcs["BOTC_BoffinRoleAllowed"] = lambda r: True
        h.funcs["BOTC_LunFakeRoleAllowed"] = lambda r: 1
        for mode in (32, 33, 34):
            with self.subTest(mode=mode):
                self.assertFalse(h.allowed(1, mode, RIOT))
                self.assertFalse(h.allowed(1, mode, 50))

    def test_grant_modes_keep_in_script_roles(self) -> None:
        """收紧剧本边界不能把剧本内符合原有条件的角色一起挡掉。"""
        h = PanelHarness(board=1, roles=list(range(22)))
        h.funcs["BOTC_BoffinRoleAllowed"] = lambda r: True
        h.funcs["BOTC_LunFakeRoleAllowed"] = lambda r: 1
        for mode in (32, 33, 34):
            with self.subTest(mode=mode):
                self.assertTrue(h.allowed(1, mode, 5))
                self.assertTrue(h.allowed(1, mode, 21))

    def test_grant_predicate_matches_mode_list(self) -> None:
        h = PanelHarness(board=1, roles=list(range(22)))
        for mode in range(0, 65):
            expected = mode in GRANT_MODES
            got = bool(run_function_body(
                BODIES["BOTC_PickModeGrantsAbility"], h.scope, h.funcs, ["mode"], [mode]
            ))
            self.assertEqual(got, expected, mode)

    def test_role_on_script_but_not_dealt_is_still_markable(self) -> None:
        h = PanelHarness(board=1, roles=list(range(22)))
        self.assertTrue(h.allowed(1, 0, 5))
        self.assertTrue(h.allowed(1, 0, 19))

    def test_custom_roles_keep_existing_rule(self) -> None:
        h = PanelHarness(board=7, roles=[CUSTOM_LO, 400, CUSTOM_HI, 5])
        h.build_catalog()
        for r in (CUSTOM_LO, 400, CUSTOM_HI):
            with self.subTest(role=r):
                self.assertIn(r, h.visible_roles())
        self.assertNotIn(501, h.visible_roles())
        self.assertNotIn(700, h.visible_roles())

    def test_amnesiac_keeps_its_own_full_pool(self) -> None:
        """46 失忆者首夜走独立的全角色池（BOTC_GridBuildAmne），不在这条收紧线上。"""
        h = PanelHarness(board=1, roles=list(range(22)))
        self.assertTrue(h.allowed(1, 46, RIOT))
        self.assertTrue(h.allowed(1, 46, 50))


class TokenScriptScopeTests(unittest.TestCase):
    """token 面板：默认只列当前剧本角色；魔典上已存在的角色例外。"""

    def test_no_visible_token_from_out_of_script_role(self) -> None:
        h = TokenHarness(board=1, roles=list(range(22)))
        for t in range(256):
            if h.hidden(t, 2) or t in TokenHarness.DOCUMENTED_EXCEPTIONS:
                continue
            role = int(h.scope["g_tokRole"].get(t))
            if role < 0:
                continue
            with self.subTest(token=t, role=role):
                self.assertIn(role, range(22))

    def test_role_in_play_but_not_on_script_still_gets_token(self) -> None:
        """麻脸巫婆 / 赋予能力等造成的剧本外在场角色，系统要能显示它的 token。"""
        h = TokenHarness(board=1, roles=list(range(22)), in_play=(174,))
        self.assertFalse(h.hidden(179))

    def test_generic_tokens_are_not_script_scoped(self) -> None:
        h = TokenHarness(board=1, roles=list(range(22)))
        self.assertFalse(h.hidden(24))     # 通用醉酒
        self.assertFalse(h.hidden(22))     # 通用夜间死亡
        self.assertFalse(h.hidden(224))    # 通用失去能力

    def test_generic_impair_tokens_only_visible_in_custom_script(self) -> None:
        """【通用中毒 230 / 通用醉酒 231】只在自定义剧本（板 7）出现，其它剧本不列也不画。"""
        custom = TokenHarness(board=7, roles=[5, 21])
        official = TokenHarness(board=1, roles=list(range(22)))
        for t in (230, 231):
            with self.subTest(token=t, board=7):
                self.assertFalse(custom.hidden(t))
                self.assertTrue(custom.visible(t))
            with self.subTest(token=t, board=1):
                self.assertTrue(official.hidden(t))
                self.assertFalse(official.visible(t))

    def test_generic_impair_tokens_are_text_only_universal(self) -> None:
        """两枚通用毒醉 token 不用图标、不绑角色，且登记进中毒 / 醉酒判定清单。"""
        text = load_script()
        names, roles = token_table()
        self.assertEqual(names[230], "中毒（通用）")
        self.assertEqual(names[231], "醉酒（通用）")
        self.assertEqual(roles[230], -1)
        self.assertEqual(roles[231], -1)
        for t in (230, 231):
            with self.subTest(token=t):
                self.assertRegex(text, rf'g_tokIcon\[{t}\]\s*=\s*""')
        impair = function_body("BOTC_TokIsImpairTok")
        self.assertIn("t == 230", impair)
        self.assertIn("t == 231", impair)

    def test_generic_impair_tokens_are_cleared_with_all_rows(self) -> None:
        """换板子 / 换局走 BOTC_GrimClearAllRows：256 个槽全清，新槽不会残留到下一局。"""
        body = function_body("BOTC_GrimClearAllRows")
        self.assertIn("k < 256", body)
        self.assertIn("g_tokOn[(((ob * 14) + t) * 256) + k] = false", body)

    def test_internal_and_empty_slots_stay_hidden(self) -> None:
        h = TokenHarness(board=1, roles=list(range(22)))
        for t in (18, 212, 222, 200, 219):
            with self.subTest(token=t):
                self.assertTrue(h.hidden(t))


class PanelWiringTests(unittest.TestCase):
    """静态接线：不再有暴乱手工注入，角色 / token 两侧共用同一判定。"""

    def test_riot_manual_injection_is_gone(self) -> None:
        text = load_script()
        self.assertNotIn("BOTC_GridAddRiotManual", text)

    def test_identity_and_grant_modes_share_script_boundary(self) -> None:
        body = function_body("BOTC_PickModeRoleAllowed")
        self.assertIn("mode == 0 && !BOTC_RoleInScript(r)", body)
        self.assertIn("BOTC_PickModeGrantsAbility(mode) && !BOTC_RoleInScript(r)", body)

    def test_token_hidden_uses_same_script_boundary(self) -> None:
        body = function_body("BOTC_TokHidden")
        self.assertIn("!BOTC_RoleInScriptOrGrim(g_tokRole[t])", body)
        self.assertIn("!BOTC_RoleInScriptOrGrim(174)", body)
        self.assertIn("!BOTC_RoleInScriptOrGrim(179)", body)

    def test_catalog_source_is_board_roles(self) -> None:
        body = function_body("BOTC_GridBuildCat")
        self.assertIn("g_boardRoleN[b]", body)
        self.assertIn("g_boardRole[(b * 256) + i]", body)

    def test_both_pick_layouts_no_longer_inject_riot(self) -> None:
        for name in ("BOTC_PickLayoutStacked", "BOTC_PickLayoutFor"):
            with self.subTest(layout=name):
                self.assertNotIn("BOTC_GridAddRiotManual", function_body(name))


if __name__ == "__main__":
    unittest.main()
