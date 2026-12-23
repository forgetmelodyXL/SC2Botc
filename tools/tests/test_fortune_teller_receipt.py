import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def _function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\r\n", pos)
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start:text.find("\r\n}", line_end)]
        pos = line_end


class FortuneTellerReceiptTests(unittest.TestCase):
    """占卜师夜序选目标后，说书人私聊回执必须带两名目标（2026-12-23）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = SCRIPT.read_bytes()
        cls.text = cls.raw.decode("utf-8-sig")
        cls.answer = _function_body(cls.text, "BOTC_ManInfoYesNo")

    def test_script_keeps_bom_and_crlf(self) -> None:
        self.assertEqual(self.raw[:3], b"\xef\xbb\xbf")
        self.assertEqual(self.raw.count(b"\n"), self.raw.count(b"\r\n"))

    def test_answer_receipt_carries_both_targets(self) -> None:
        # 占卜师弹窗用 BOTC_ManInfoOpen(seat, 5, "A / B")：g_miExtra 就是这两名目标。
        self.assertIn("who = g_miExtra;", self.answer)
        self.assertIn('" 验了 " + who', self.answer)
        self.assertIn('"【占卜师】" + BOTC_NameStr(seat)', self.answer)
        # 旧回执只写「已把答案发给谁」，不能退回这种看不到目标的写法。
        self.assertNotIn('"占卜师：已把「" + ans + "」发给 "', self.answer)

    def test_receipt_keeps_existing_answer_and_malf_rules(self) -> None:
        # 正误口径不变：仍然按说书人点的 是 / 否 发送，并由 BOTC_TrueYesNoAns 记数学家。
        self.assertIn('ans = "否";', self.answer)
        self.assertIn('ans = "是";', self.answer)
        self.assertIn('BOTC_InfoSeat(seat, "【信息】你得知" + ans);', self.answer)
        self.assertIn("tru = BOTC_TrueYesNoAns(5, seat);", self.answer)
        self.assertIn('BOTC_MalfNote(seat, "占卜师的答案和真身不符");', self.answer)

    def test_dialog_title_still_lists_both_targets(self) -> None:
        opener = _function_body(self.text, "BOTC_ManInfoOpen")
        self.assertIn(
            '"【占卜师】" + BOTC_NameStr(seat) + " 验的 " + extra + "：里面有恶魔吗？"',
            opener,
        )
        answer = _function_body(self.text, "BOTC_FtAnswer")
        self.assertIn(
            'BOTC_ManInfoOpen(BOTC_PosOf(ob), 5, BOTC_NameStr(a) + " / " + BOTC_NameStr(b));',
            answer,
        )

    def test_skill_confirm_receipt_announces_both_targets_at_selection(self) -> None:
        core = _function_body(self.text, "BOTC_SkillConfirmCore")
        # 选完两名目标的这一刻：占卜师走系统行（BOTC_PmStorePlain）并带【占卜师】前缀，
        # 明确写出 A / B 两名目标，不能只写「X 选择了」再靠答题后的回执补。
        self.assertIn("if (r == 5) {", core)
        self.assertIn('BOTC_PmStorePlain(g_teller, "【占卜师】"', core)
        self.assertIn('BOTC_NameStr(p) + " 选择了 " + BOTC_NameStr(g_skillT1[p]) + " / " + BOTC_NameStr(g_skillT2[p])', core)
        # 其它角色仍保持原来的一条通用播报。
        self.assertIn("BOTC_PmStore(g_teller, s);", core)
        self.assertIn('s = BOTC_NameStr(p) + " 选择了 " + BOTC_NameStr(g_skillT1[p]);', core)

    def test_grim_pick_receipt_unchanged(self) -> None:
        pick = _function_body(self.text, "BOTC_FtPick")
        self.assertIn(
            'BOTC_NameStr(p) + " 选择了 " + BOTC_NameStr(g_ftFirst[p]) + ", " + BOTC_NameStr(q)',
            pick,
        )


if __name__ == "__main__":
    unittest.main()
