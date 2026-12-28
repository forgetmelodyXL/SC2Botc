"""自定义角色（301..500）放行范围与红唇女郎继承的源码级回归。

与 2026-12-16 的角色 ID 区间重构对齐（内置 0..300 / 自定义 301..500 / 原创 DLC 501..1000）：

* 通用角色守卫统一走 ``BOTC_RoleIdValid()``（0..1000），不能再用 ``> 172`` / ``> 173`` / ``> 174``。
* ``BOTC_PromoteTo()`` 的恶魔角色判定直接求值，验证内置 / 自定义 / DLC 恶魔的继承结果；
  读不到合法恶魔记录时交给说书人选择，不再回退默认小恶魔（2026-12-28）。
* ``g_demonKind`` 的死亡记录点都接受自定义恶魔，第二局重置回默认小恶魔（21）。
* 暴风捕手保护对象读档、校验和开局同步都放行自定义角色，并把旧 ``1000..1199`` 迁移到 ``301..500``。

不启动游戏，直接读 ``scripts/BOTC.galaxy``。
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE = (PROJECT_ROOT / "scripts" / "BOTC.galaxy").read_text(encoding="utf-8-sig")


def _const(name: str) -> int:
    match = re.search(rf"const\s+int\s+{name}\s*=\s*(\d+)\s*;", SOURCE)
    if match is None:
        raise AssertionError(f"脚本里找不到常量 {name}")
    return int(match.group(1))


ROLE_ID_MAX = _const("c_roleIdMax")

# 角色索引 -> 阵营；真实脚本里由 g_roleTeam 提供，这里只覆盖测试用到的几个。
ROLE_TEAM = {
    5: 0,      # 占卜师（镇民）
    19: 2,     # 红唇女郎（爪牙）
    21: 3,     # 小恶魔（恶魔）
    43: 3,     # 僵怖（恶魔）
    70: 3,     # 诺-达鲺（恶魔）
    301: 3,    # 自定义恶魔（下界）
    400: 3,    # 自定义恶魔
    500: 3,    # 自定义恶魔（上界）
    501: 3,    # 原创 DLC 恶魔（下界）
    1000: 3,   # 原创 DLC 恶魔（上界）
    1001: 3,   # 越界，必须判非法
}


def function_body(name: str) -> str:
    match = re.search(
        rf"^(?:void|bool|int|string|text|fixed|color)\s+{name}\s*\([^)]*\)\s*\{{",
        SOURCE,
        re.MULTILINE,
    )
    if match is None:
        raise AssertionError(f"脚本里找不到函数 {name}()")
    start = match.end()
    depth = 1
    for index in range(start, len(SOURCE)):
        char = SOURCE[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return SOURCE[start:index]
    raise AssertionError(f"函数 {name}() 的花括号没有闭合")


def guard_line(body: str, marker: str) -> str:
    for line in body.splitlines():
        if marker in line:
            return line.strip()
    raise AssertionError(f"没有找到包含 {marker} 的角色范围守卫")


class PromoteGuardTest(unittest.TestCase):
    """直接对 BOTC_PromoteTo() 的守卫表达式求值。"""

    def setUp(self) -> None:
        self.body = function_body("BOTC_PromoteTo")
        match = re.search(r"if \((!BOTC_RoleIdValid\(g_demonKind\)[^\n]*?)\) \{", self.body)
        if match is None:
            self.fail("BOTC_PromoteTo() 里找不到 g_demonKind 守卫")
        self.expr = match.group(1)

    def accepts(self, role: int) -> bool:
        expression = (
            self.expr.replace("BOTC_RoleIdValid(g_demonKind)", "valid(role)")
            .replace("BOTC_RoleTeam(g_demonKind)", "team(role)")
            .replace("g_demonKind", "role")
            .replace("!valid(role)", "not valid(role)")
            .replace("&&", " and ")
            .replace("||", " or ")
        )
        invalid = eval(  # noqa: S307
            expression,
            {
                "valid": lambda r: 0 <= r <= ROLE_ID_MAX,
                "team": lambda r: ROLE_TEAM.get(r, 0),
                "role": role,
            },
        )
        return not invalid

    def test_builtin_demon_inherited_as_is(self) -> None:
        for role in (21, 43, 70):
            with self.subTest(role=role):
                self.assertTrue(self.accepts(role))

    def test_custom_and_dlc_demon_inherited_as_is(self) -> None:
        for role in (301, 400, 500, 501, 1000):
            with self.subTest(role=role):
                self.assertTrue(self.accepts(role))

    def test_non_demon_and_out_of_range_are_deferred(self) -> None:
        # 2026-12-28 起读不到合法恶魔记录不再回退 21，而是交给说书人选择。
        for role in (-1, 0, 5, 19, 1001):
            with self.subTest(role=role):
                self.assertFalse(self.accepts(role))
        self.assertNotIn("g_demonKind = 21", self.body)
        self.assertIn("BOTC_PromoteDemonAsk(q)", self.body)

    def test_guard_has_no_old_builtin_upper_bound(self) -> None:
        self.assertNotIn("172", self.expr)
        self.assertNotIn("1199", self.expr)
        self.assertIn("BOTC_RoleIdValid", self.expr)


class ScarletPromoteTest(unittest.TestCase):
    def test_promotes_holder_without_hardcoded_role(self) -> None:
        body = function_body("BOTC_ScarletPromote")
        self.assertIn("BOTC_PromoteTo(sw)", body)
        # 红唇女郎的接刀逻辑里不能出现写死的 21（小恶魔）或其它角色字面量。
        self.assertNotRegex(body, r"\b21\b")

    def test_identity_change_message_accepts_custom_role(self) -> None:
        body = function_body("BOTC_ChangeRoleMsg")
        self.assertIn("BOTC_RoleIdValid(role)", body)


class DemonKindRecordTest(unittest.TestCase):
    """死亡记录点都要能记下自定义 / DLC 恶魔。"""

    def test_death_paths_record_custom_demon(self) -> None:
        for name in (
            "BOTC_MarkDeadPlainCore",
            "BOTC_MarkDeathRowTokCore",
            "BOTC_DemonGoneCheck",
        ):
            with self.subTest(function=name):
                body = function_body(name)
                self.assertIn("g_demonKind = ", body)
                self.assertIn("BOTC_RoleIdValid(", body)
                self.assertIn("BOTC_RoleTeam(", body)

    def test_second_game_resets_to_default_imp(self) -> None:
        body = function_body("BOTC_GrimInitData")
        self.assertRegex(body, r"g_demonKind = 21\s*;")


class CustomRoleScopeTest(unittest.TestCase):
    """其它通用角色入口不能把自定义角色挡在外面。"""

    def test_general_entry_points_accept_custom_roles(self) -> None:
        for name in (
            "BOTC_RoleEffInPlay",
            "BOTC_RoleCogSeenInPlay",
            "BOTC_ChangeRoleMsg",
            "BOTC_NoFirstOf",
            "BOTC_NoOtherOf",
            "BOTC_SetSeatRole",
            "BOTC_NightOrderOf",
            "BOTC_TestHag",
            "BOTC_PromoteTo",
            "BOTC_CustomValidateReady",
            "BOTC_CustomStart",
        ):
            with self.subTest(function=name):
                self.assertIn("BOTC_RoleIdValid(", function_body(name))

    def test_test_self_role_accepts_custom_and_dlc_roles(self) -> None:
        guard = guard_line(function_body("BOTC_TestSelfRole"), "c_roleCustomMin")
        self.assertIn("c_roleCustomMin", guard)
        self.assertIn("c_roleIdMax", guard)
        self.assertNotIn("> 174 && r < 1000", guard)

    def test_role_html_no_longer_truncates_custom_roles(self) -> None:
        guard = guard_line(function_body("BOTC_RoleHtml"), "c_roleCustomMin")
        self.assertNotIn("> 173 && r < 1000", guard)
        self.assertNotIn("r > 1199", guard)
        self.assertIn("c_roleCustomMin", guard)
        self.assertIn("c_roleIdMax", guard)

    def test_custom_storm_protected_role_survives_bank_round_trip(self) -> None:
        # 暴风捕手保护对象存进 Bank 后必须能读回自定义角色（含旧 1000..1199 迁移）。
        body = function_body("BOTC_CustomBankApply")
        match = re.search(
            r'BankValueGetAsInt\(bk, sec, "storm"\);.*?if \(([^\n]*?)\) \{', body, re.S
        )
        if match is None:
            self.fail("找不到 storm 键的读取守卫")
        self.assertIn("BOTC_RoleIdValid(r)", match.group(1))
        self.assertIn("BOTC_RoleIdFromLegacy(r)", match.group(0))


if __name__ == "__main__":
    unittest.main()
