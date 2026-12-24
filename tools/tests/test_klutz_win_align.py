"""呆瓜（63）判胜口径单测（用户 2026-12-24）。

覆盖口径：
    · 只检测目标的真实阵营（BOTC_SeatAlign：身份自带阵营 + 善良(14) / 邪恶(15) token）；
    · 唯一例外是半兽人（107）的「失足」127 → 视为邪恶；
    · 陌客 / 间谍的伪装登记、蛊雕蛊毒 198、灵言师「转为邪恶」103 都不参与判胜；
    · 说书人侧提示在命中「失足」时写明原因，玩家侧公聊文案不泄露身份 / 阵营。

行为用例执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
接线与文案用结构断言锁定，避免测试自己另抄一份算法。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ALIGN_GOOD = 0
ALIGN_EVIL = 1
TOK_STUMBLE = 127        # 半兽人（107）「失足」


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


class _Source:
    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)

    @classmethod
    def body(cls, name: str, raw: bool = False) -> str:
        if raw:
            return function_body(cls.text, cls.clean, name)
        return function_body(cls.clean, cls.clean, name)


class KlutzTargetEvilTests(unittest.TestCase):
    """BOTC_KlutzTargetEvil：真实阵营 + 「失足」127 唯一例外。"""

    def judge(self, seat: int, align: int, tokens=()) -> bool:
        funcs = {
            "BOTC_SeatAlign": lambda q: align,
            "BOTC_ProtectTokOn": lambda q, t: t in tokens,
        }
        return run_function_body(
            _Source.body("BOTC_KlutzTargetEvil"), {}, funcs, ["q"], [seat]
        )

    def test_truly_evil_target_loses_for_good(self) -> None:
        self.assertTrue(self.judge(6, ALIGN_EVIL))

    def test_truly_good_target_is_safe(self) -> None:
        self.assertFalse(self.judge(6, ALIGN_GOOD))

    def test_good_target_with_stumble_token_counts_as_evil(self) -> None:
        self.assertTrue(self.judge(6, ALIGN_GOOD, tokens=(TOK_STUMBLE,)))

    def test_evil_target_with_stumble_token_still_evil(self) -> None:
        self.assertTrue(self.judge(6, ALIGN_EVIL, tokens=(TOK_STUMBLE,)))

    def test_other_tokens_do_not_change_the_verdict(self) -> None:
        # 103 灵言师「转为邪恶」/ 198 蛊雕蛊毒 / 14 善良 token 都是认知或登记链路，不参与判胜。
        for tok in (103, 198, 14, 15, 8, 49):
            with self.subTest(tok=tok):
                self.assertFalse(self.judge(6, ALIGN_GOOD, tokens=(tok,)))

    def test_seat_out_of_range_is_safe(self) -> None:
        for seat in (0, 14):
            with self.subTest(seat=seat):
                self.assertFalse(self.judge(seat, ALIGN_EVIL))

    def test_reads_true_alignment_and_stumble_token_only(self) -> None:
        body = _Source.body("BOTC_KlutzTargetEvil", raw=True)
        self.assertIn("BOTC_SeatAlign(q) == 1", body)
        self.assertIn("BOTC_ProtectTokOn(q, 127)", body)
        # 不能接「被视作」链路：登记层缓存与伪装判定都不在判胜口径里。
        for forbidden in ("g_pairAlign", "g_pairTeam", "g_pairSeen", "BOTC_PairAlign",
                          "BOTC_SeenAlignOf", "198"):
            self.assertNotIn(forbidden, body)


class KlutzPickWiringTests(unittest.TestCase):
    """BOTC_KlutzPick：判胜走新口径，提示文案分说书人侧与玩家侧。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = _Source.body("BOTC_KlutzPick", raw=True)

    def test_win_check_uses_klutz_target_evil(self) -> None:
        self.assertIn("if (BOTC_KlutzTargetEvil(q))", self.raw)
        # 旧的「直接读 BOTC_SeatAlign(q) 判胜」必须已被替换，否则「失足」不生效。
        self.assertNotIn("if (BOTC_SeatAlign(q) == 1)", self.raw)

    def test_storyteller_note_names_the_stumble_reason(self) -> None:
        gate = self.raw.index("BOTC_ProtectTokOn(q, 127)")
        note = self.raw[gate : self.raw.index("BOTC_PmStore(g_teller", gate)]
        self.assertIn("失足", note)
        self.assertIn("视为邪恶", note)
        self.assertIn("note", self.raw[self.raw.index("BOTC_PmStore(g_teller", gate):])

    def test_storyteller_note_says_true_alignment(self) -> None:
        self.assertIn("按真实阵营判", self.raw)

    def test_player_side_text_leaks_nothing(self) -> None:
        leaks = ("失足", "邪恶", "阵营", "半兽人")
        for marker in ("BOTC_PubAnnounce(", "BOTC_PendClaimAdd("):
            pos = self.raw.find(marker)
            self.assertGreaterEqual(pos, 0, marker)
            while pos >= 0:
                line_end = self.raw.index(";", pos)
                text = self.raw[pos:line_end]
                for word in leaks:
                    with self.subTest(marker=marker, word=word):
                        self.assertNotIn(word, text)
                pos = self.raw.find(marker, line_end)


if __name__ == "__main__":
    unittest.main()
