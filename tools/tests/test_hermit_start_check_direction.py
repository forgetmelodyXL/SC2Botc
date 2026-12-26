"""隐士（174）外来者名额：开局校验必须同时接受 -0 / -1（2026-12-26 缺陷修复）。

用户报告：翻云覆雨（板 21）12 人局，实际发放「外来者 3 名、镇民 6 名、爪牙 2 名、恶魔 1 名」
（基础 7/2/2/1 + 方古 +1，隐士按 -0），点【游戏正式开始】却被判
「外来者数量不符合配比：允许开始游戏的外来者数量为 2 名，当前为 3 名」。

根因是同一口子在两条路径上相反：
  · BOTC_Deal 把 g_cpHermitPool 算在 BOTC_CompPlanReset() 之前，Reset 清零后随机一键发板
    恒按「剧本里没有别的外来者」处理（隐士恒 -0，外来者 +1，人数比校验侧多 1）；
  · BOTC_StartCompCheck 却把隐士一律按 -1 预扣，于是合法配比被拦。

口径：隐士的 -0 / -1 与教父 ±1 / 气球驾驶员 0~+1 / 哨兵 -1~+1 / 巡山人 0~+1 一样是
「设置阶段任选」，开局校验用同一套离散枚举（BOTC_OutsiderAllowMatch），只在
「隐士真身在座、名额却算出 0 名」时判错。本文件既跑真实函数体，也锁接线顺序。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。

    定位用遮罩后的文本（跳过注释 / 字符串里的假函数名），返回的一律是**原文切片**：
    字符串字面量要留着，galaxy_lite 的赋值语句依赖它们。
    """
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return source[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(body: str) -> str:
    """去掉 // 注释但保留字符串字面量（galaxy_lite 不跳过注释）。"""
    out = []
    i = 0
    size = len(body)
    while i < size:
        ch = body[i]
        if ch == '"':
            j = i + 1
            while j < size:
                if body[j] == "\\":
                    j += 2
                    continue
                if body[j] == '"':
                    break
                j += 1
            out.append(body[i : j + 1])
            i = j + 1
            continue
        if ch == "/" and i + 1 < size and body[i + 1] == "/":
            while i < size and body[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def setup_match_model(base, real, max_out, gf, bal, sent, huntsman):
    """BOTC_OutsiderSetupMatch 的口径模型（可选方向离散枚举 + 物理边界收敛）。

    只用于驱动 BOTC_OutsiderAllowMatch 的真实函数体；被调用方本身的实现由
    test_tools.py::test_start_comp_check_enumerates_discrete_outsider_directions 锁定。
    """
    gf_v = [-1, 1] if gf else [0]
    bal_v = [0, 1] if bal else [0]
    sent_v = [-1, 0, 1] if sent else [0]
    hunt_v = [0, 1] if huntsman else [0]
    for a in gf_v:
        for b in bal_v:
            for c in sent_v:
                for d in hunt_v:
                    v = base + a + b + c + d
                    if v < 0:
                        v = 0
                    if v > max_out:
                        v = max_out
                    if v == real:
                        return True
    return False


class OutsiderAllowMatchTests(unittest.TestCase):
    """BOTC_OutsiderAllowMatch：隐士 -0 / -1 两种结果都进允许集合。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = strip_comments(function_body(load_script(), "BOTC_OutsiderAllowMatch"))

    def allowed(self, oc, max_out=9, hermit=False, gf=False, bal=False, sent=False, huntsman=False):
        funcs = {"BOTC_OutsiderSetupMatch": setup_match_model}
        result = set()
        for k in range(0, max_out + 1):
            if run_function_body(
                self.body,
                {},
                funcs,
                params=["oc", "real", "maxOut", "gf", "bal", "sent", "huntsman", "hermit"],
                args=[oc, k, max_out, gf, bal, sent, huntsman, hermit],
            ):
                result.add(k)
        return result

    def test_reported_board21_case_is_legal(self) -> None:
        # 12 人基础外来者 2 名 + 方古 +1 = 3 名，隐士按 -0 → 3 名合法；按 -1 → 2 名也合法。
        self.assertEqual(self.allowed(3, hermit=True), {2, 3})

    def test_dealt_three_outsiders_with_hermit_passes(self) -> None:
        # 用户截图里的「外来者 3 名」必须落在允许集合里（修复前这里是 2 名 → 误拦）。
        self.assertIn(3, self.allowed(3, hermit=True))

    def test_without_hermit_still_strict(self) -> None:
        # 没有隐士时仍然只接受唯一值，不能顺手放宽。
        self.assertEqual(self.allowed(3), {3})
        self.assertNotIn(2, self.allowed(3))
        self.assertNotIn(4, self.allowed(3))

    def test_single_slot_never_reduces_below_one(self) -> None:
        # 名额只剩 1 格：这一格留给隐士本人，-1 不成立。
        self.assertEqual(self.allowed(1, hermit=True), {1})
        self.assertNotIn(0, self.allowed(1, hermit=True))

    def test_hermit_stacks_with_other_optional_directions(self) -> None:
        # 隐士 × 教父：主分支 {2,4}，-1 分支 {1,3} → 允许 1..4；3 名（-0 + 教父 +1）合法。
        self.assertEqual(self.allowed(3, hermit=True, gf=True), {1, 2, 3, 4})
        # 隐士 × 哨兵：主分支 {-1,0,+1} 收敛后 {2,3,4}，-1 分支 {1,2,3}。
        self.assertEqual(self.allowed(3, hermit=True, sent=True), {1, 2, 3, 4})

    def test_hermit_minus_respects_physical_cap(self) -> None:
        # 善良座位上限只影响收敛，不允许值本身不越界。
        self.assertEqual(self.allowed(3, max_out=3, hermit=True), {2, 3})


CP_INPUTS = (
    "g_cpBaseTc", "g_cpBaseOc", "g_cpBaseMc", "g_cpAth", "g_cpLegion", "g_cpTyphon",
    "g_cpXaan", "g_cpBaron", "g_cpGfOn", "g_cpGfPlus", "g_cpFanggu", "g_cpWanggu",
    "g_cpTaotie", "g_cpZhaishiren", "g_cpBalloon", "g_cpHermit", "g_cpHermitPool",
    "g_cpSentOn", "g_cpSentAdj", "g_cpKazOut", "g_cpOutPool",
)


class _PlanEnv:
    """BOTC_CompPlanReset / Build 的最小执行环境。"""

    def __init__(self, **inputs) -> None:
        self.scope = {name: 0 for name in CP_INPUTS}
        self.scope.update({
            "g_cpOc": 0, "g_cpTc": 0, "g_cpMc": 0, "g_cpGoodSeats": 0,
            "g_cpOutCapped": False, "g_cpMsg": "", "g_cpMsgHead": True,
        })
        self.scope.update(inputs)
        self.funcs = {
            "IntToString": str,
            "BOTC_PmStore": lambda who, text: None,
            "BOTC_CompPlanNote": self._note,
            "BOTC_BoardManualOnly": lambda: False,
        }

    def _note(self, text) -> None:
        if not text:
            return
        if self.scope["g_cpMsgHead"]:
            self.scope["g_cpMsg"] = text
            self.scope["g_cpMsgHead"] = False
        else:
            self.scope["g_cpMsg"] = self.scope["g_cpMsg"] + "；" + text


class DealPlanBoard21Tests(unittest.TestCase):
    """配板侧口径：板 21 的「基础 2 + 方古 +1」在隐士 -0 / -1 时分别是 3 / 2 名。"""

    @classmethod
    def setUpClass(cls) -> None:
        text = load_script()
        cls.reset = strip_comments(function_body(text, "BOTC_CompPlanReset"))
        cls.build = strip_comments(function_body(text, "BOTC_CompPlanBuild"))

    def plan(self, **inputs):
        env = _PlanEnv(**inputs)
        run_function_body(self.reset, env.scope, env.funcs)
        env.scope.update(inputs)
        run_function_body(self.build, env.scope, env.funcs, params=["n"], args=[12])
        return env.scope

    def test_hermit_minus_applies_when_pool_exists(self) -> None:
        out = self.plan(g_cpBaseOc=2, g_cpBaseTc=7, g_cpBaseMc=2,
                        g_cpFanggu=True, g_cpHermit=True, g_cpHermitPool=True)
        self.assertEqual(out["g_cpOc"], 2)
        self.assertEqual(out["g_cpTc"], 7)
        self.assertIn("外来者 -1（减少其他外来者）", out["g_cpMsg"])

    def test_hermit_zero_keeps_three_outsiders(self) -> None:
        out = self.plan(g_cpBaseOc=2, g_cpBaseTc=7, g_cpBaseMc=2,
                        g_cpFanggu=True, g_cpHermit=True, g_cpHermitPool=False)
        self.assertEqual(out["g_cpOc"], 3)
        self.assertEqual(out["g_cpTc"], 6)
        self.assertIn("外来者 -0", out["g_cpMsg"])


class WiringTests(unittest.TestCase):
    """两侧接线：配板池子在 Reset 之后、校验侧改走离散枚举。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.deal = function_body(cls.script, "BOTC_Deal", clean=False)
        cls.check = function_body(cls.script, "BOTC_StartCompCheck", clean=False)
        cls.quota = function_body(cls.script, "BOTC_RsQuotaUpdate", clean=False)

    def test_deal_sets_hermit_pool_after_reset(self) -> None:
        reset_at = self.deal.index("BOTC_CompPlanReset();")
        pool_at = self.deal.index("g_cpHermitPool = (k > 0);")
        build_at = self.deal.index("BOTC_CompPlanBuild(n);")
        self.assertLess(reset_at, pool_at, "g_cpHermitPool 必须写在 BOTC_CompPlanReset() 之后")
        self.assertLess(pool_at, build_at, "g_cpHermitPool 必须写在 BOTC_CompPlanBuild() 之前")
        self.assertEqual(self.deal.count("g_cpHermitPool = (k > 0);"), 1)

    def test_manual_quota_keeps_same_order(self) -> None:
        reset_at = self.quota.index("BOTC_CompPlanReset();")
        pool_at = self.quota.index("g_cpHermitPool = (pool > 0);")
        build_at = self.quota.index("BOTC_CompPlanBuild(n);")
        self.assertLess(reset_at, pool_at)
        self.assertLess(pool_at, build_at)

    def test_check_no_longer_forces_hermit_minus(self) -> None:
        # 旧写法：if (oc >= 2) { oc = oc - 1; } —— 把隐士强行按 -1 预扣。
        flat = " ".join(self.check.split())
        self.assertNotIn("if (oc >= 2) { oc = oc - 1; }", flat)
        self.assertNotIn("else if (oc <= 0) {", self.check)
        self.assertIn("hermitOn = (BOTC_SeatOfRole(174) >= 2);", self.check)
        self.assertIn("if (hermitOn && oc <= 0) {", self.check)
        self.assertIn("隐士在场时外来者名额至少为 1", self.check)
        self.assertIn("BOTC_OutsiderAllowMatch(oc, k, maxOc,", self.check)
        self.assertIn("BOTC_OutsiderAllowMatch(oc + 1, k, maxOc,", self.check)
        block = self.check[self.check.index("hermitOn = (BOTC_SeatOfRole(174) >= 2);"):
                           self.check.index("maxOc = n - mn - demonN;")]
        self.assertNotIn("oc = oc - 1;", block)

    def test_helper_only_reduces_when_present_and_two_slots(self) -> None:
        helper = function_body(self.script, "BOTC_OutsiderAllowMatch", clean=False)
        self.assertIn("if (!hermit || oc < 2) {", helper)
        self.assertIn(
            "return BOTC_OutsiderSetupMatch(oc - 1, real, maxOut, gf, bal, sent, huntsman);",
            helper,
        )


if __name__ == "__main__":
    unittest.main()
