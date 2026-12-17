"""「能力失效」统一口径的回归检查（2026-12-17）。

覆盖三件事：
  1. 哲学家被中毒 / 醉酒浪费掉的假能力：状态异常期间持续按假角色夜序唤醒，
     解除后停止；不再用「解除过一次就永久失效」的记账，也永远不会补发真实能力。
  2. token 224「失去能力」：拥有能力、被动生效、技能结算、限次入口、技能面板全部拦掉。
  3. 驱魔人（25）点名只当夜有效；一次性已用标记（侍臣 47 / 教授 44 / 刺客 45 /
     女裁缝 68 / 工程师 99 / 巡山人 98 / 解谜大师 130 / 鸩 145 / 守夜人 147）不能再发动。

helper 函数体用 galaxy_lite 解释执行，直接跑脚本里的真实代码；只做源码结构断言的条目
在测试名或注释里写明。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# token 下标按 ((观察者 * 14) + 格) * 256 + token 存；测试固定说书人 = 2 号。
TELLER = 2
TOKEN_SLOTS = 14 * 14 * 256

# 一次性已用标记：角色 -> (token, bool 记账)
ONE_SHOT_TOKENS = [
    (29, 47, "g_courtUsed"),
    (30, 44, "g_profUsed"),
    (34, 46, "g_foolUsed"),
    (41, 45, "g_assiUsed"),
    (55, 68, None),
    (77, 98, None),
    (78, 99, None),
    (85, 104, None),
    (109, 130, None),
    (124, 145, None),
    (128, 147, None),
]


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    """整份脚本只屏蔽一次注释 / 字符串（7.6 MB，多次屏蔽会很慢）。"""
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    """取函数体（注释 / 字符串已屏蔽），用于结构断言与解释执行。"""
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def token_index(seat: int, token: int) -> int:
    return ((TELLER * 14) + seat) * 256 + token


def base_scope() -> dict:
    return {
        "q": 0,
        "role": 0,
        "g_teller": TELLER,
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_courtUsed": Array(14, "g_courtUsed"),
        "g_profUsed": Array(14, "g_profUsed"),
        "g_foolUsed": Array(14, "g_foolUsed"),
        "g_assiUsed": Array(14, "g_assiUsed"),
        "g_exoBlock": 0,
        "g_exoNight": 0,
        "g_nightNum": 0,
        "g_mark": Array(14 * 14, "g_mark"),
    }


def run_with(body: str, scope: dict, q: int, role: int = 0) -> bool:
    """把 q / role 当函数参数放进作用域，解释执行函数体。"""
    scope["q"] = q
    scope["role"] = role
    return bool(run_function_body(body, scope, {}))


class AbilityLostHelperTests(unittest.TestCase):
    """BOTC_AbilityLost / BOTC_ExoBlockedNow 的真实执行结果。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.lost = function_body("BOTC_AbilityLost")
        cls.exo = function_body("BOTC_ExoBlockedNow")

    def test_token_224_disables_every_role(self) -> None:
        scope = base_scope()
        scope["g_tokOn"].set(token_index(5, 224), True)
        self.assertTrue(run_with(self.lost, scope, 5, 29))
        self.assertTrue(run_with(self.lost, scope, 5, 992))
        self.assertTrue(run_with(self.lost, scope, 5, 0))

    def test_one_shot_markers_are_role_scoped(self) -> None:
        for role, token, flag in ONE_SHOT_TOKENS:
            with self.subTest(role=role, token=token):
                scope = base_scope()
                scope["g_tokOn"].set(token_index(6, token), True)
                self.assertTrue(run_with(self.lost, scope, 6, role), "该角色应当失效")
                other = 30 if role == 29 else 29
                self.assertFalse(
                    run_with(self.lost, scope, 6, other), "不能误伤别的角色"
                )
                if flag is not None:
                    scope2 = base_scope()
                    scope2[flag].set(6, True)
                    self.assertTrue(
                        run_with(self.lost, scope2, 6, role), "bool 记账同样算已用"
                    )

    def test_borrowed_ability_tokens_are_not_loss(self) -> None:
        for token, role in ((70, 56), (123, 95), (97, 74), (140, 118)):
            with self.subTest(token=token):
                scope = base_scope()
                scope["g_tokOn"].set(token_index(7, token), True)
                self.assertFalse(run_with(self.lost, scope, 7, role))

    def test_out_of_range_seat_is_safe(self) -> None:
        scope = base_scope()
        scope["g_tokOn"].set(token_index(5, 224), True)
        self.assertFalse(run_with(self.lost, scope, 1, 29))

    def test_exorcist_block_is_current_night_only(self) -> None:
        scope = base_scope()
        scope["g_exoBlock"] = 5
        scope["g_exoNight"] = 3
        scope["g_nightNum"] = 3
        self.assertTrue(run_with(self.exo, scope, 5))
        self.assertFalse(run_with(self.exo, scope, 6), "别的座位不受影响")
        scope["g_nightNum"] = 4
        self.assertFalse(run_with(self.exo, scope, 5), "换夜后自动解除，不能变永久")
        scope["g_exoBlock"] = 0
        scope["g_nightNum"] = 3
        self.assertFalse(run_with(self.exo, scope, 5), "驱魔人离场 / 归零后解除")


class AbilityLostWiringTests(unittest.TestCase):
    """静态接线：面板、被动、限次、唤醒四条入口都收口到同一套 helper。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.clean = mask_galaxy_comments_and_strings(cls.text).replace("\r\n", "\n")

    def _body(self, name: str) -> str:
        return function_body(name).replace("\r\n", "\n")

    def test_has_ability_rejects_token_224(self) -> None:
        body = self._body("BOTC_HasAbility")
        self.assertIn("+ 224]) {\n        return false;", body)

    def test_ability_works_rejects_token_224(self) -> None:
        body = self._body("BOTC_AbilityWorksCore")
        self.assertIn("+ 224]) {\n        return false;", body)

    def test_skill_works_rejects_token_224(self) -> None:
        body = self._body("BOTC_SkillWorks")
        self.assertIn("+ 224]) {\n        return false;", body)

    def test_skill_panel_uses_shared_helpers(self) -> None:
        body = self._body("BOTC_SkillOpen")
        self.assertIn("blocked = BOTC_SeatAbilityLost(p);", body)
        self.assertIn("!blocked && BOTC_ExoBlockedNow(p)", body)
        start = body.index("if (blocked) {")
        block = body[start : body.index("return;", start)]
        self.assertIn("DialogSetVisible(g_skillDlg[p], BOTC_SeatGroup(p), false);", block)
        # 驱魔人只拦「因自身能力」：被理发师 / 借能力叫醒时仍要开门。
        self.assertIn("p != g_barberFrom", body)
        self.assertIn("!g_grantActing[p]", body)
        self.assertIn("!g_boffinActing[p]", body)
        self.assertIn("!g_bnestActing[p]", body)

    def test_night_limit_used_rejects_token_224(self) -> None:
        body = self._body("BOTC_NightLimitUsed")
        self.assertIn("+ 224]) {\n        return true;", body)

    def test_philosopher_fake_ability_is_state_driven(self) -> None:
        self.assertNotIn("g_philoLostSpent", self.text, "旧的「解除一次就永久失效」记账必须删除")
        order = self._body("BOTC_NightOrderOf")
        self.assertIn("if (!BOTC_SeatImpaired(q)) {", order)
        block = order[order.index("g_philoLostRole[q] > 0") :]
        self.assertIn("BOTC_SeatImpaired(q)", block)
        wake = self._body("BOTC_WakeApply")
        self.assertIn("g_philoLostRole[q] > 0 && BOTC_SeatImpaired(q)", wake)

    def test_philosopher_never_gets_real_ability(self) -> None:
        # 假能力只写 g_philoLostRole；不写「是哲学家」70、不写 g_philoRoleBy，
        # 所以 BOTC_HasAbility 永远读不到这份能力。
        pick = self._body("BOTC_PhiloPick")
        lost = pick[pick.index("g_philoLostRole[p] = role + 1;") :]
        lost = lost[: lost.index("return;")]
        self.assertNotIn("g_tokOn", lost)
        self.assertNotIn("g_philoRoleBy", lost)

    def test_dawn_tick_no_longer_spends_fake_ability(self) -> None:
        tick = self._body("BOTC_Tick_Func")
        self.assertNotIn("g_philoLostSpent", tick)

    def test_role_change_cleans_fake_ability(self) -> None:
        body = self._body("BOTC_SetSeatRole")
        block = body[body.index("g_philoLostRole[seat] = 0;") :]
        block = block[: block.index("}")]
        self.assertIn("g_philoLostNight[seat] = 0;", block)
        self.assertIn("g_philoFakeAct[seat] = false;", block)


if __name__ == "__main__":
    unittest.main()
