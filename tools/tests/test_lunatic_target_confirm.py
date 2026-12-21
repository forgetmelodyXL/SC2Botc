"""洗脑师（66）/ 狐媚娘（153）× 疯子目标二次确认单测（2026-12-21）。

覆盖口径：
    · 只有这两个角色、且目标**真身**是疯子（`BOTC_SeatTrueRole() == 38`）才弹说书人二次确认；
      表面是疯子但真身是酒鬼 / 提线木偶 / 悟道者的不弹；
    · 确认 → 恢复这一次选择并重入 `BOTC_SkillConfirmCore`，按原逻辑照常结算；
    · 取消 → 这一次选择作废（不消耗能力），清掉目标后用 `BOTC_SkillOpen` 重新打开面板；
    · 确认 / 取消都幂等：重复派发只拿到 0，不二次结算；
    · 面板只发给说书人，玩家侧提示不出现「疯子」字样；
    · 换座 / 换说书人 / 切阶段 / 第二局都撤回待确认状态。

行为用例执行 `scripts/BOTC.galaxy` 的真实函数体（galaxy_lite），
真假身份判定把 `BOTC_SeatTrueRole()` 换成测试桩；流程接线用结构断言锁定。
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

TELLER = 2
ROLE_CERENOVUS = 66
ROLE_VIXEN = 153
TRUE_LUNATIC = 38
TRUE_DRUNK = 14
TRUE_MARIONETTE = 93
TRUE_DRUNK_ISH = 118


class Source:
    """按函数名取脚本里的真实函数体（注释 / 字符串遮罩与原文本两份）。"""

    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)

    @classmethod
    def body(cls, name: str, raw: bool = False) -> str:
        for match in FUNCTION_DEF.finditer(cls.clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(cls.clean, opening)
            if closing < 0:
                raise AssertionError(f"{name}() 的大括号没有闭合")
            source = cls.text if raw else cls.clean
            return source[opening + 1 : closing]
        raise AssertionError(f"脚本里找不到函数 {name}()")


class NeededPredicateTests(unittest.TestCase):
    """BOTC_LunaticAskNeeded：只看角色 + 目标真身。"""

    def needed(self, role: int, target: int, true_role: int) -> bool:
        scope = {"g_seatOn": Array(14, "g_seatOn")}
        funcs = {"BOTC_SeatTrueRole": lambda q: true_role}
        return run_function_body(
            Source.body("BOTC_LunaticAskNeeded"),
            scope,
            funcs,
            params=["role", "t"],
            args=(role, target),
        )

    def test_true_lunatic_asks_for_both_roles(self) -> None:
        for role in (ROLE_CERENOVUS, ROLE_VIXEN):
            with self.subTest(role=role):
                self.assertTrue(self.needed(role, 5, TRUE_LUNATIC))

    def test_surface_lunatic_with_other_true_role_does_not_ask(self) -> None:
        # 酒鬼 / 提线木偶 / 悟道者「以为自己是疯子」：表面像疯子，真身不是 38 → 不弹
        for role in (ROLE_CERENOVUS, ROLE_VIXEN):
            for true_role in (TRUE_DRUNK, TRUE_MARIONETTE, TRUE_DRUNK_ISH):
                with self.subTest(role=role, true_role=true_role):
                    self.assertFalse(self.needed(role, 5, true_role))

    def test_other_roles_never_ask(self) -> None:
        # 麻脸巫婆 67 / 赌徒 27 / 疯子自己 38 都不是这两个角色
        for role in (67, 27, 38, 0, -1):
            with self.subTest(role=role):
                self.assertFalse(self.needed(role, 5, TRUE_LUNATIC))

    def test_out_of_range_target_never_asks(self) -> None:
        for target in (0, 1, 14, -3):
            with self.subTest(target=target):
                self.assertFalse(self.needed(ROLE_CERENOVUS, target, TRUE_LUNATIC))

    def test_judgement_reads_true_role_live(self) -> None:
        body = Source.body("BOTC_LunaticAskNeeded")
        self.assertIn("BOTC_SeatTrueRole(t)", body)
        self.assertNotIn("g_", body)          # 不缓存任何全局状态，每次现算


class AnswerCoreTests(unittest.TestCase):
    """BOTC_LunaticAskAnswerCore：确认 / 取消 / 幂等。"""

    def scope(self, role: int = ROLE_CERENOVUS, seat: int = 5, target: int = 6,
              pick: int = 3, on: int = 1) -> dict:
        scope = {
            "g_lunAskOn": on,
            "g_lunAskSeat": seat,
            "g_lunAskRole": role,
            "g_lunAskTarget": target,
            "g_lunAskPick": pick,
            "g_lunAskPass": 0,
            "g_skillT1": Array(14, "g_skillT1"),
            "g_skillT2": Array(14, "g_skillT2"),
            "g_skillT3": Array(14, "g_skillT3"),
            "g_skillRoleSel": Array(14, "g_skillRoleSel"),
            "g_skillPicking": Array(14, "g_skillPicking"),
        }
        scope["g_skillT2"].set(seat, 9)          # 面板上可能残留的多余目标
        scope["g_skillT3"].set(seat, 10)
        scope["g_skillPicking"].set(seat, True)
        return scope

    def answer(self, scope: dict, yes: int) -> int:
        return run_function_body(
            Source.body("BOTC_LunaticAskAnswerCore"),
            scope,
            {},
            params=["yes"],
            args=(yes,),
        )

    def test_confirm_restores_selection_and_sets_pass(self) -> None:
        scope = self.scope()
        self.assertEqual(self.answer(scope, 1), 1)
        self.assertEqual(scope["g_lunAskOn"], 0)
        self.assertEqual(scope["g_lunAskPass"], 5)
        self.assertEqual(scope["g_skillT1"].get(5), 6)
        self.assertEqual(scope["g_skillRoleSel"].get(5), 4)   # 角色索引 + 1
        self.assertFalse(scope["g_skillPicking"].get(5))

    def test_confirm_vixen_does_not_touch_role_slot(self) -> None:
        scope = self.scope(role=ROLE_VIXEN, pick=0)
        self.assertEqual(self.answer(scope, 1), 1)
        self.assertEqual(scope["g_skillT1"].get(5), 6)
        self.assertEqual(scope["g_skillRoleSel"].get(5), 0)

    def test_cancel_clears_selection_and_keeps_pass_off(self) -> None:
        scope = self.scope()
        self.assertEqual(self.answer(scope, 0), 2)
        self.assertEqual(scope["g_lunAskOn"], 0)
        self.assertEqual(scope["g_lunAskPass"], 0)
        for name in ("g_skillT1", "g_skillT2", "g_skillT3", "g_skillRoleSel"):
            with self.subTest(name=name):
                self.assertEqual(scope[name].get(5), 0)
        self.assertFalse(scope["g_skillPicking"].get(5))

    def test_repeat_answer_is_idempotent(self) -> None:
        scope = self.scope()
        self.assertEqual(self.answer(scope, 1), 1)
        scope["g_skillT1"].set(5, 0)            # 模拟已经结算过：不允许第二次再补回目标
        self.assertEqual(self.answer(scope, 1), 0)
        self.assertEqual(scope["g_skillT1"].get(5), 0)
        self.assertEqual(self.answer(scope, 0), 0)

    def test_no_pending_answer_is_noop(self) -> None:
        scope = self.scope(on=0)
        self.assertEqual(self.answer(scope, 1), 0)
        self.assertEqual(scope["g_lunAskPass"], 0)
        self.assertEqual(scope["g_skillT1"].get(5), 0)

    def test_invalid_seat_is_noop(self) -> None:
        scope = self.scope(seat=0, on=1)
        self.assertEqual(self.answer(scope, 1), 0)
        self.assertEqual(scope["g_lunAskPass"], 0)


class WiringTests(unittest.TestCase):
    """接线：两个角色各自的拦截点、重开面板、说书人可见与清理点。"""

    def test_cerenovus_asks_after_ability_check_before_apply(self) -> None:
        body = Source.body("BOTC_ComboResolve")
        ask = body.index(f"BOTC_LunaticAskOpen({ROLE_CERENOVUS}, p, t, role)")
        self.assertLess(body.index("BOTC_SkillWorks(p)"), ask)
        self.assertLess(ask, body.index("BOTC_CerenApply(p, t, role)"))
        self.assertIn("g_lunAskPass == p", body)

    def test_vixen_asks_before_vixen_choose(self) -> None:
        body = Source.body("BOTC_SkillConfirmCore")
        ask = body.index(f"BOTC_LunaticAskOpen({ROLE_VIXEN}, p, t, 0)")
        self.assertLess(ask, body.index("BOTC_VixenChoose(p, t)"))
        self.assertIn("g_lunAskPass == p", body)

    def test_waiting_confirm_ignores_repeat_submit(self) -> None:
        body = Source.body("BOTC_SkillConfirmCore")
        self.assertIn("if (g_lunAskOn != 0 && g_lunAskSeat == p)", body)

    def test_open_uses_storyteller_judge_panel_and_hides_player_panel(self) -> None:
        body = Source.body("BOTC_LunaticAskOpen")
        self.assertIn("BOTC_JudgeAsk(35, BOTC_LunaticAskTitle(role, p, t, pick), p, t, pick);", body)
        self.assertIn("DialogSetVisible(g_skillDlg[p], BOTC_SeatGroup(p), false);", body)
        self.assertIn("BOTC_LunaticAskClose();", body)      # 先收上一份，绝不叠加面板
        judge = Source.body("BOTC_JudgeAsk")
        self.assertIn("DialogSetVisible(g_judgeDlg, PlayerGroupSingle(g_teller), true);", judge)

    def test_judge_kind_wired(self) -> None:
        ask = Source.body("BOTC_JudgeAsk", raw=True)
        self.assertIn("if (kind == 35)", ask)
        self.assertIn("BOTC_LunaticAskAnswer(yes);", Source.body("BOTC_JudgeAnswer"))

    def test_confirm_reenters_original_core(self) -> None:
        body = Source.body("BOTC_LunaticAskAnswer")
        self.assertIn("BOTC_SkillConfirmCore(p);", body)
        self.assertIn("g_lunAskPass = seat;", Source.body("BOTC_LunaticAskAnswerCore"))
        # 结算仍然只有原来那一条路径：不在这里另抄一份洗脑 / 魅惑
        self.assertNotIn("BOTC_CerenApply", body)
        self.assertNotIn("BOTC_VixenChoose", body)

    def test_cancel_reopens_panel(self) -> None:
        body = Source.body("BOTC_LunaticAskAnswer")
        self.assertIn("BOTC_SkillOpen(p);", body)
        raw = Source.body("BOTC_LunaticAskAnswer", raw=True)
        self.assertIn("本次不生效、不消耗能力", raw)

    def test_panel_text_mentions_lunatic_and_confirm(self) -> None:
        raw = Source.body("BOTC_LunaticAskTitle", raw=True)
        self.assertGreaterEqual(raw.count("目标是疯子，是否确认"), 2)
        self.assertIn("role == 66", Source.body("BOTC_LunaticAskTitle"))

    def test_player_notice_does_not_leak_lunatic(self) -> None:
        raw = Source.body("BOTC_LunaticAskAnswer", raw=True)
        start = raw.index("BOTC_Notice(")
        notice = raw[start : raw.index(";", start)]
        self.assertNotIn("疯子", notice)

    def test_pending_state_cleared_on_reset_and_swap(self) -> None:
        for name in (
            "BOTC_ResetGameVars",
            "BOTC_PhaseUiForceClose",
            "BOTC_SeatChangeUiCancel",
            "BOTC_TellerHandover",
        ):
            with self.subTest(name=name):
                self.assertIn("BOTC_LunaticAskClose();", Source.body(name))
        swap = Source.body("BOTC_SeatSwap")
        self.assertIn("g_lunAskTarget == x || g_lunAskTarget == y", swap)


if __name__ == "__main__":
    unittest.main()
