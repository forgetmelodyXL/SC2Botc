"""说书人侧行动提示简化（docs/agents/storyteller-notice-plan.md）的静态守卫。

覆盖 P1/P2 的合并结果与 P3 的保留项：
  · 同一行动只留一条说书人回执（不再 Notice* + PmStore 双写）；
  · 玩家情报回执仍由 BOTC_InfoSend 的 srcTag 写入审计；
  · 非法目标、恶魔目标锁定、唤醒冷却、未完成弹窗、不可逆操作、
    数学家记账、玩家情报审计、P0 镜像都仍然存在。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def body(source: str, name: str) -> str:
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing >= 0:
            return source[opening + 1 : closing]
    raise AssertionError(f"找不到函数 {name}()")


class NoticeMergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_wake_receipt_is_single_channel(self) -> None:
        wake = body(self.text, "BOTC_WakeApply")
        # 常规唤醒回执只走 NoticeKeep；自动流程不再写第二条 PmStore。
        self.assertIn("BOTC_NoticeKeep(g_teller", wake)
        self.assertNotIn('BOTC_PmStore(g_teller, "【夜间】唤醒 "', wake)
        # 收回唤醒同样只有一条，且不再出现「取消唤醒」旧文案。
        self.assertNotIn("取消唤醒 ", wake)
        self.assertIn("【夜间】收回 ", wake)

    def test_retrieval_still_notifies_player(self) -> None:
        wake = body(self.text, "BOTC_WakeApply")
        self.assertIn('BOTC_InfoSeat(q, "【夜晚】说书人收回了你的技能。");', wake)
        self.assertIn('BOTC_InfoSeat(q, "【夜晚】你被唤醒了。");', wake)

    def test_non_wake_order_step_has_one_receipt(self) -> None:
        step = body(self.text, "BOTC_NonWakeOrderStep")
        self.assertNotIn("请手动打上死亡token", step)
        self.assertIn("BOTC_NoticeKeep(g_teller", step)

    def test_undertaker_open_uses_one_receipt(self) -> None:
        pick = body(self.text, "BOTC_UtPickOpen")
        self.assertEqual(pick.count("BOTC_NoticeKeep(g_teller"), 1)
        self.assertNotIn("BOTC_PmStore(g_teller", pick)
        self.assertIn("；可给错误信息。", pick)
        self.assertIn("；必须给错误信息。", pick)

    def test_skill_cancel_has_one_receipt(self) -> None:
        cancel = body(self.text, "BOTC_SkillCancel")
        self.assertEqual(cancel.count("今晚不发动技能"), 1)
        # 限次角色取消只留一条；不能又是 Notice 又是 PmStore。
        self.assertNotIn(
            'BOTC_Notice(g_teller, "【" + BOTC_SeatRoleStr(p) + "】',
            cancel,
        )

    def test_tool_cancel_uses_unified_sentence(self) -> None:
        cancel = body(self.text, "BOTC_SpecToolCancel")
        self.assertGreaterEqual(cancel.count("【工具】已取消："), 5)
        self.assertNotIn("已取消，没有发给任何人", cancel)


class ReceiptAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_info_send_keeps_receipt(self) -> None:
        send = body(self.text, "BOTC_InfoSend")
        self.assertIn('"【" + srcTag + "】已告诉 "', send)
        self.assertIn("BOTC_PmStore(g_teller", send)

    def test_many_calls_use_src_tag(self) -> None:
        # P1 把大量手写回执迁到 srcTag；至少保留 50 个调用点。
        self.assertGreaterEqual(self.text.count("BOTC_InfoSend("), 50)
        self.assertGreaterEqual(self.text.count('"事务官");'), 1)
        self.assertGreaterEqual(self.text.count('"骑士");'), 1)
        self.assertGreaterEqual(self.text.count('"店小二");'), 2)

    def test_align_change_writes_own_receipt(self) -> None:
        align = body(self.text, "BOTC_TellAlignChange")
        self.assertIn('BOTC_InfoSend(seat, BOTC_InfoAlignLine(align), "阵营转变");', align)
        self.assertNotIn("【阵营转变】已告诉", self.text)


class P3KeepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_demon_must_choose(self) -> None:
        helper = body(self.text, "BOTC_DemonMustChooseText")
        self.assertIn("恶魔必须选择目标，不能取消。", helper)
        self.assertEqual(self.text.count("BOTC_DemonMustChooseText()"), 8)

    def test_wake_cooldown(self) -> None:
        wake = body(self.text, "BOTC_AutoWakeNext")
        self.assertIn("【唤醒】冷却中，还需 ", wake)
        self.assertIn("g_wakeCd = 2;", wake)

    def test_unfinished_popup_guards(self) -> None:
        wake = body(self.text, "BOTC_AutoWakeNext")
        for literal in (
            "先在技能目标面板里确认或取消",
            "先完成天使的庇护选择",
            "先在弹窗里点选今晚携带小怪宝的玩家",
        ):
            self.assertIn(literal, wake)

    def test_illegal_target_guards(self) -> None:
        pick = body(self.text, "BOTC_SkillPickSeat")
        for literal in (
            "这个座位上的玩家已经退出游戏，不能选为目标。",
            "只能选择已经死亡的玩家",
            "这个角色的技能表写了「除你以外」，不能选自己。",
        ):
            self.assertIn(literal, pick)

    def test_irreversible_warning(self) -> None:
        cancel = body(self.text, "BOTC_SkillCancel")
        self.assertIn("炸弹人必须选满三名保留玩家。", cancel)

    def test_mathematician_note(self) -> None:
        note = body(self.text, "BOTC_MalfNote")
        self.assertIn("BOTC_MalfMark(seat);", note)
        self.assertIn("→ 记一格。", note)

    def test_p0_mirror_intact(self) -> None:
        sink = body(self.text, "BOTC_TestSeatSink")
        self.assertIn('"【测试·座位"', sink)
        self.assertIn("g_testSendN = g_testSendN + 1;", sink)
        self.assertIn("g_testSinkN = g_testSinkN + 1;", sink)

    def test_mirror_suppressed_when_receipt_exists(self) -> None:
        mirror = body(self.text, "BOTC_PmMirrorInfo")
        self.assertIn("g_pmMirrorMute", mirror)
        send = body(self.text, "BOTC_InfoSend")
        self.assertIn("g_pmMirrorMute = true;", send)
        self.assertIn("g_pmMirrorMute = mirrorBak;", send)


class ProcessNoiseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load()

    def test_token_expiry_noise_removed(self) -> None:
        self.assertNotIn("的道士醉酒到期。", self.text)
        self.assertNotIn("的杂技演员提示 token 到期。", self.text)

    def test_manual_wake_end_noise_removed(self) -> None:
        self.assertNotIn("已结束手动唤醒。", self.text)

    def test_guide_open_keeps_panel_title(self) -> None:
        guide = body(self.text, "BOTC_GuideOpen")
        self.assertNotIn("BOTC_Notice(g_teller", guide)
        self.assertIn("BOTC_NoticeBox(g_teller", guide)
        self.assertIn("选择的目标：", guide)   # 面板标题仍带目标与问题


if __name__ == "__main__":
    unittest.main()
