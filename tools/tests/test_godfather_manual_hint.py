"""【教父】手动配板提示 · 只在剧本真的有教父时出现（2026-12-26）。

用户口径（板 18「毕业考试」，纯手动配板）：
  · 板 18 角色表里没有教父，纯手动也发不出教父，但打开【手动配板】会照样弹一条
    【教父】本次随机选择先按外来者 ±1 配板 —— 触发条件根本没读任何在场数据；
  · 修复后：方向 50/50 只在「剧本真的含教父（39）」时掷一次，且不再在开面板时播报，
    与随机一键发牌同一口径 —— 教父真的落进本局勾选后由 BOTC_CompPlanFlush 播
    「教父在场 → 外来者 ±1」那一条。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
接线用原文断言锁定。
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

GF_HINT_HEAD = "【教父】本次随机选择"


def function_body(name: str) -> str:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return RAW[opening + 1:closing]
    raise AssertionError(f"找不到函数 {name}")


def executable(text: str) -> str:
    """去掉 // 注释、保留字符串字面量（galaxy_lite 不会跳过注释）。"""
    out = []
    i = 0
    size = len(text)
    while i < size:
        char = text[i]
        if char == '"':
            j = i + 1
            while j < size:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
            continue
        if char == "/" and i + 1 < size and text[i + 1] == "/":
            while i < size and text[i] != "\n":
                i += 1
            continue
        out.append(char)
        i += 1
    return "".join(out)


class _RsOpenEnv:
    """BOTC_RsOpen 的最小执行环境（界面函数全部打桩）。"""

    def __init__(self, board_has_godfather: bool, roll_plus: bool = True) -> None:
        self.stores: list[tuple[int, str]] = []
        self.scope = {
            "g_teller": 1,
            "c_roleIdMax": 1000,
            "g_gfPlus": False,
            "g_gfPlusSeeded": False,
            # 其余 50/50 已掷过，避免本用例把它们也算进来
            "g_balPlus": False,
            "g_balPlusSeeded": True,
            "g_hermitSeeded": True,
            "g_hermitMinus": False,
            "g_sentSeeded": True,
            "g_sentAdjust": 0,
            "g_rsApplied": False,
            "g_rsKazOut": -1,
            "g_rsBaseOutPlus": False,
            "g_rsPick": Array(1001, "g_rsPick"),
            "g_rsCatPage": Array(4, "g_rsCatPage"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_legacyOn": Array(1001, "g_legacyOn"),
            "g_rsDlg": 0,
        }
        self.funcs = {
            "BOTC_BoardHasRole": lambda r: board_has_godfather and r == 39,
            "BOTC_RsSelectableRole": lambda r: False,
            "RandomInt": lambda a, b: 1 if roll_plus else 2,
            "BOTC_PmStore": lambda p, text: self.stores.append((p, text)),
            "BOTC_GrimRelayout": lambda: None,
            "BOTC_RsLayout": lambda: None,
            "BOTC_RsRender": lambda p: None,
            "DialogSetVisible": lambda dlg, who, show: None,
            "PlayerGroupSingle": lambda p: p,
        }

    def run(self) -> dict:
        run_function_body(
            executable(function_body("BOTC_RsOpen")),
            self.scope,
            self.funcs,
            params=["p"],
            args=[1],
        )
        return self.scope


class ManualPanelGodfatherHintTests(unittest.TestCase):
    """手动配板：剧本没有教父时一个字都不提，也不掷方向。"""

    def test_board_without_godfather_is_silent(self) -> None:
        # 板 18（毕业考试）角色表里没有 39，BOTC_BoardHasRole(39) 为 false
        env = _RsOpenEnv(board_has_godfather=False)
        scope = env.run()
        texts = [text for _, text in env.stores]
        self.assertEqual([t for t in texts if "教父" in t], [], texts)
        self.assertFalse(scope["g_gfPlusSeeded"], "剧本没有教父时不该掷 50/50")
        self.assertFalse(scope["g_gfPlus"], "方向不能被上一局 / 上一轮的残留值改写")

    def test_board_with_godfather_still_rolls_direction(self) -> None:
        env = _RsOpenEnv(board_has_godfather=True, roll_plus=True)
        scope = env.run()
        self.assertTrue(scope["g_gfPlusSeeded"], "剧本含教父时每局仍要掷一次")
        self.assertTrue(scope["g_gfPlus"])
        # 开面板只掷不播：方向提示统一由 BOTC_CompPlanFlush 在教父真的进本局后发
        self.assertEqual([t for _, t in env.stores if "教父" in t], [])

    def test_second_open_does_not_reroll(self) -> None:
        env = _RsOpenEnv(board_has_godfather=True, roll_plus=False)
        scope = env.run()
        self.assertTrue(scope["g_gfPlusSeeded"])
        self.assertFalse(scope["g_gfPlus"])
        calls = []
        env.funcs["RandomInt"] = lambda a, b: calls.append((a, b)) or 1
        env.run()
        self.assertEqual(calls, [], "同一局第二次打开不能重掷方向")


class GodfatherFlushNoticeTests(unittest.TestCase):
    """教父真的在场时，配比提示照常由共用收尾播「外来者 ±1」。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.reset = executable(function_body("BOTC_CompPlanReset"))
        cls.build = executable(function_body("BOTC_CompPlanBuild"))
        cls.flush = executable(function_body("BOTC_CompPlanFlush"))

    def plan_and_flush(self, picked: bool, plus: bool) -> list[str]:
        inputs = {
            "g_cpBaseTc": 6, "g_cpBaseOc": 1, "g_cpBaseMc": 2,
            "g_cpAth": False, "g_cpLegion": 0, "g_cpTyphon": False, "g_cpXaan": False,
            "g_cpBaron": False, "g_cpGfOn": picked, "g_cpGfPlus": plus,
            "g_cpFanggu": False, "g_cpWanggu": False, "g_cpTaotie": False,
            "g_cpZhaishiren": False, "g_cpBalloon": False, "g_cpHermit": False,
            "g_cpHermitPool": False, "g_cpSentOn": False, "g_cpSentAdj": 0,
            "g_cpKazOut": -1, "g_cpOutPool": -1,
        }
        scope = dict(inputs)
        scope.update({
            "g_cpOc": 0, "g_cpTc": 0, "g_cpMc": 0, "g_cpGoodSeats": 0,
            "g_cpOutCapped": False, "g_cpMsg": "", "g_cpMsgHead": True,
        })
        stored: list[str] = []

        def note(text):
            if not text:
                return
            if scope["g_cpMsgHead"]:
                scope["g_cpMsg"] = text
                scope["g_cpMsgHead"] = False
            else:
                scope["g_cpMsg"] = scope["g_cpMsg"] + "；" + text

        funcs = {
            "IntToString": str,
            "BOTC_CompPlanNote": note,
            "BOTC_PmStore": lambda who, text: stored.append(text),
            "BOTC_BoardManualOnly": lambda: False,
        }
        run_function_body(self.reset, scope, funcs)
        scope.update(inputs)                     # Reset 会清空输入，这里重新给值
        run_function_body(self.build, scope, funcs, params=["n"], args=[11])
        run_function_body(self.flush, scope, funcs, params=["who"], args=[2])
        return stored

    def test_godfather_in_play_announces_direction(self) -> None:
        plus = self.plan_and_flush(True, True)
        self.assertEqual(len(plus), 1, plus)
        self.assertIn("教父在场 → 外来者 +1、镇民 -1", plus[0])
        minus = self.plan_and_flush(True, False)
        self.assertIn("教父在场 → 外来者 -1、镇民 +1", minus[0])

    def test_without_godfather_no_notice(self) -> None:
        self.assertEqual(self.plan_and_flush(False, True), [])


class WiringTests(unittest.TestCase):
    """两条发牌路径只有一份播报口径，且都不再无条件提教父。"""

    def test_no_unconditional_godfather_hint_left(self) -> None:
        self.assertNotIn(GF_HINT_HEAD, RAW, "旧的无条件【教父】播报必须删除")

    def test_seed_is_guarded_by_board_role(self) -> None:
        open_body = function_body("BOTC_RsOpen")
        guard = "if (g_gfPlusSeeded == false && BOTC_BoardHasRole(39)) {"
        self.assertIn(guard, open_body)
        self.assertEqual(open_body.count("g_gfPlus = (RandomInt(1, 2) == 1);"), 1)

    def test_manual_and_random_paths_share_the_presence_flag(self) -> None:
        quota = function_body("BOTC_RsQuotaUpdate")
        deal = function_body("BOTC_Deal")
        self.assertIn("g_cpGfOn = g_rsPick[39];", quota)
        self.assertIn("g_cpGfPlus = g_gfPlus;", quota)
        self.assertIn("g_cpGfOn = (godfather == 1);", deal)
        self.assertIn("g_cpGfPlus = g_gfPlus;", deal)
        self.assertIn("BOTC_CompPlanFlush(g_teller);", deal)
        self.assertIn("BOTC_CompPlanFlush(g_teller);", function_body("BOTC_RsApply"))

    def test_start_check_never_reads_the_godfather_direction(self) -> None:
        # 开局校验只看实际座位：direction 只影响配比计算，不参与校验
        check = function_body("BOTC_StartCompCheck")
        self.assertNotIn("g_gfPlus", check)
        self.assertIn("BOTC_SeatOfRole(39) >= 2", check)
        # 毕业考试（18）在本函数入口直接放行，任何一条配比 / 提示都不该拦开局
        entry = check.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(entry, check.index("g_board == 7"))

    def test_board_18_role_list_has_no_godfather(self) -> None:
        board18 = RAW[RAW.index("g_boardRoleN[18] = 25;"):RAW.index("g_boardRoleN[19]")]
        self.assertNotIn("= 39", board18)


if __name__ == "__main__":
    unittest.main()
