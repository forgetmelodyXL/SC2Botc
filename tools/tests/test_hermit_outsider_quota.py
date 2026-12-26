"""隐士（174）外来者名额结算（方案 A，2026-12-24）。

用户口径：
  · 官方加法照旧：男爵 / 教父 / 方古 / 亡骨魔 / 饕餮 / 赶尸人 / 气球驾驶员 / 哨兵 的差值
    先全部加总、夹到合法区间，再结算隐士的 -0/-1。
  · 隐士的 -1 只在名额 >= 2 时生效；名额 == 1 时按 -0 计，这一格留给隐士本人；
    名额已被扣到 0 时本局没有外来者，隐士不出场。
  · 提示必须诚实：名额为 0 的那一条只报外来者数量，不出现「隐士」字样，也不再把
    掷骰结果写成「隐士在场」；隐士没真被发出去就不许出现隐士字样。
  · 开局校验改按「隐士真身在场 + 实际名额」，能拦住「隐士在场但外来者 0 名」。
  · 同一口径下会顶掉已发隐士的路径（自定义角色 -N、巡山人换人、Rs 随机同步丢超编）
    都不得再把隐士顶掉；顶不掉时提示不能写「外来者 -N」。

函数体切片 + 原文断言：不另抄一份算法，改动位置一偏就红。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。"""
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return (masked if clean else source)[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class DealHermitQuotaTests(unittest.TestCase):
    """BOTC_Deal：官方加法之后才结算隐士，并按名额分支。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        # 断言里既有代码也有提示文案 / 注释锚点，这里用未脱敏的函数体。
        cls.body = function_body(cls.script, "BOTC_Deal", clean=False)

    def test_decision_runs_after_all_setup_adjustments(self) -> None:
        # 2026-12-24 收口：设置调整统一进 BOTC_CompPlanBuild，隐士的 -0/-1 仍排在
        #   男爵 / 亡骨魔 / 哨兵 之后、统一应用（oc = oc + ocAdj）之前结算。
        plan = function_body(self.script, "BOTC_CompPlanBuild", clean=False)
        baron_at = plan.index("ocAdj = ocAdj + 2;")                 # 男爵
        zombuul_at = plan.index("亡骨魔在场 → 外来者 -1、镇民 +1")
        sentinel_at = plan.index("ocAdj = ocAdj + g_cpSentAdj;")    # 哨兵
        hermit_at = plan.index("if (g_cpHermit) {")
        apply_at = plan.index("oc = oc + ocAdj;")
        self.assertLess(baron_at, hermit_at)
        self.assertLess(zombuul_at, hermit_at)
        self.assertLess(sentinel_at, hermit_at)
        self.assertLess(hermit_at, apply_at, "隐士必须在设置调整加总之后结算")
        # 钉位仍在 BOTC_Deal 里，按 BOTC_CompPlanBuild 算出的最终名额判定
        self.assertLess(self.body.index("BOTC_CompPlanBuild(n);"),
                        self.body.index("hermitPin = false;"))

    def test_minus_only_when_two_or_more_slots(self) -> None:
        plan = function_body(self.script, "BOTC_CompPlanBuild", clean=False)
        block = plan[plan.index("if (g_cpHermit) {") :]
        block = block[: block.index("oc = oc + ocAdj;")]
        self.assertIn("if (g_cpHermitPool && (oc + ocAdj) >= 2) {", block)
        minus = block.index("ocAdj = ocAdj - 1;")
        note = block.index("外来者 -1（减少其他外来者）、镇民 +1", minus)
        self.assertLess(minus, note)

    def test_one_slot_keeps_the_hermit(self) -> None:
        plan = function_body(self.script, "BOTC_CompPlanBuild", clean=False)
        self.assertIn("else if ((oc + ocAdj) == 1) {", plan)
        self.assertIn("外来者只剩 1 个名额，留给隐士本人 → 隐士 -0、镇民不变", plan)
        # 1 格分支只改提示，不得再改外来者数量
        start = plan.index("else if ((oc + ocAdj) == 1) {")
        branch = plan[start : plan.index("else if (g_cpHermitPool) {", start)]
        self.assertNotIn("ocAdj = ocAdj - 1;", branch)
        # 钉位：1 格留给隐士本人
        start = self.body.index("else if (oc == 1 && bounty != 2) {")
        pin = self.body[start : start + 120]
        self.assertNotIn("oc = oc - 1;", pin)
        self.assertNotIn("tc = tc + 1;", pin)
        self.assertIn("hermitPin = true;", pin)

    def test_zero_slots_message_hides_hermit(self) -> None:
        lines = [line for line in self.script.splitlines() if "外来者名额为 0，本局没有外来者" in line]
        self.assertEqual(len(lines), 1)
        self.assertNotIn("隐士", lines[0], "名额为 0 的提示不得出现隐士字样")
        self.assertNotIn("没有其他外来者可减", self.script)

    def test_pinned_hermit_is_dealt(self) -> None:
        self.assertIn("if (hermitPin && i == 0) {", self.body)
        start = self.body.index("if (hermitPin && i == 0) {")
        branch = self.body[start : start + 400]
        self.assertIn("outR[0] = 174;", branch)
        self.assertIn("g_scrUsed[174] = true;", branch)

    def test_lunatic_ten_percent_keeps_pinned_slot(self) -> None:
        self.assertIn("if (hermitPin && i == 0) {", self.body)
        start = self.body.index("if (lunForce) {")
        block = self.body[start : self.body.index("// 镇民（索引0..12）", start)]
        self.assertIn("if (hermitPin && i == 0) {", block)

    def test_huntsman_swap_skips_hermit(self) -> None:
        marker = "【隐士（174）】：随机配板已经把他的 -1 按「减少其他外来者」结算"
        self.assertIn(marker, self.script)
        start = self.script.index(marker)
        block = self.script[start : start + 400]
        self.assertIn("if (r == 174) {", block)
        self.assertIn("continue;", block)

    def test_custom_role_minus_does_not_drop_hermit(self) -> None:
        marker = "【隐士（174）】不顶：他的 -1 已经按「减少其他外来者」结算过"
        self.assertIn(marker, self.script)
        start = self.script.index(marker)
        block = self.script[start : start + 300]
        self.assertIn("if (r == 174) { continue; }", block)

    def test_custom_role_minus_reports_not_applied(self) -> None:
        # 2026-12-24 收口：自定义角色修正改按「实际差值」播报，顶不掉时写明未生效。
        self.assertIn("未生效（受善良座位上限限制）", self.body)
        self.assertNotIn("crOutBefore", self.body)


class ManualQuotaAlignmentTests(unittest.TestCase):
    """手动配板名额 / 随机同步：与随机发牌同一口径，且不得丢掉已勾选的隐士。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_quota_update_has_hermit_branch(self) -> None:
        # 2026-12-24 收口：手动配板的名额也走 BOTC_CompPlanBuild，隐士 -1 与外来者池同口径。
        body = function_body(self.script, "BOTC_RsQuotaUpdate")
        self.assertIn("g_cpHermit = (BOTC_BoardHasRole(174) && g_hermitMinus);", body)
        self.assertIn("g_cpHermitPool = (pool > 0);", body)
        self.assertIn("BOTC_CompPlanBuild(n);", body)

    def test_random_sync_keeps_hermit(self) -> None:
        body = function_body(self.script, "BOTC_RsRandomSyncOutsiders", clean=False)
        shrink = body.index("while (have > want) {")
        block = body[shrink : body.index("// 校准爪牙", shrink)]
        self.assertIn("if (r == 174) { continue; }", block)


class StartCheckHermitTests(unittest.TestCase):
    """开局校验：隐士 -0 / -1 两种结果都合法，只拦「真身在场却算出 0 名」。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.body = function_body(cls.script, "BOTC_StartCompCheck", clean=False)

    def test_both_directions_are_enumerated(self) -> None:
        # 2026-12-26 缺陷修复：扣减改由 BOTC_OutsiderAllowMatch 枚举（与教父 ±1 同一套，
        #   判据仍是「真身在场 + 实际名额」），不再在校验里把 oc 一律预扣 1。
        start = self.body.index("hermitOn = (BOTC_SeatOfRole(174) >= 2);")
        block = self.body[start : self.body.index("maxOc = n - mn - demonN;", start)]
        self.assertIn("if (hermitOn && oc <= 0) {", block)
        self.assertNotIn("oc = oc - 1;", block)
        self.assertNotIn("g_hermitMinus", block)
        self.assertNotIn("g_boardRoleN[g_board]", block)
        self.assertIn("BOTC_OutsiderAllowMatch(oc, k, maxOc,", self.body)
        self.assertIn("hermitOn)", self.body)

    def test_rejects_zero_slots_with_hermit_present(self) -> None:
        start = self.body.index("if (hermitOn && oc <= 0) {")
        block = self.body[start : start + 400]
        self.assertIn("隐士在场时外来者名额至少为 1", block)
        self.assertIn("oc = 1;", block)


class ManualPlacementPromptTests(unittest.TestCase):
    """手动配板 / 发到座位直接放入隐士：剧本含酒鬼 / 疯子时先弹认知偏差面板。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.body = function_body(cls.script, "BOTC_RsApply", clean=False)

    def test_manual_deal_opens_cognition_panel(self) -> None:
        marker = "【隐士（174）· 手动配板的认知偏差必须由说书人选】"
        self.assertIn(marker, self.body)
        start = self.body.index(marker)
        block = self.body[start : start + 1800]
        self.assertIn("g_cogManualSeat = hermitAsk;", block)
        self.assertIn("g_cogManualKind = cogKind;", block)
        self.assertIn("g_cogManualOldRole = 174;", block)
        self.assertIn("BOTC_CogPickOpen(hermitAsk, cogKind);", block)
        # 类型判定收敛到 BOTC_HermitCogKind()：板 21 两种各 50%，其它剧本酒鬼优先
        self.assertIn("cogKind = BOTC_HermitCogKind();", block)

    def test_panel_only_when_hermit_actually_seated(self) -> None:
        start = self.body.index("hermitAsk = 0;")
        block = self.body[start : start + 1400]
        self.assertIn("if (hermitAsk >= 2 && (BOTC_BoardHasRole(14) || BOTC_BoardHasRole(38))) {", block)
        self.assertIn("g_mark[(g_teller * 14) + i] - 1 == 174", block)

    def test_panel_runs_before_player_copies(self) -> None:
        ask_at = self.body.index("hermitAsk = 0;")
        reset_at = self.body.rindex("BOTC_GrimResetPerPlayer();")
        self.assertLess(ask_at, reset_at, "认知偏差面板必须排在玩家副本下发之前")

    def test_no_hermit_wording_in_manual_deal(self) -> None:
        # 隐士没发到座位上时，手动配板不写任何隐士提示（面板自己开口时才提）。
        self.assertNotIn('BOTC_PmStore(g_teller, "【隐士】', self.body)


class RuleTextTests(unittest.TestCase):
    """角色详情页与随机说明必须与新口径一致。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()

    def test_detail_text_matches_plan_a(self) -> None:
        lines = [line for line in self.script.splitlines() if "g_tipLine[21341]" in line]
        self.assertEqual(len(lines), 1)
        text = lines[0]
        self.assertIn("名额只剩 1 个", text)
        self.assertIn("减到 0 时，本局没有外来者", text)
        self.assertNotIn("没有其他外来者可减", text)

    def test_kazali_line_does_not_claim_presence(self) -> None:
        lines = [line for line in self.script.splitlines() if "g_tipLine[21342]" in line]
        self.assertEqual(len(lines), 1)
        self.assertNotIn("隐士照常在场", lines[0])


if __name__ == "__main__":
    unittest.main()
