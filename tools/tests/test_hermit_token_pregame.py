"""隐士（174）「是隐士」179：随机配板页面 / 局前配板阶段允许说书人打上、撤掉。

用户口径（2026-12-19）：
  · 只放行隐士这一枚：随机配板页面（选板页 g_boardOpen）与正式开局前的配板阶段可以打上 / 撤掉，
    其余 token 仍按原有局前白名单拦截，开局后行为不变。
  · 这枚只让 BOTC_SeatTrueRole() 把真身读回 174，不改 g_mark / 阵营配比 / 开局校验。
  · 局前私聊频道关闭（BOTC_PmOff：选板页 / 取名页）时不能走 BOTC_PmStore（会降级成公聊泄漏），
    只给说书人本人一条提示条。

行为用例在 galaxy_lite 里执行脚本的真实代码块（字符串字面量替换成 0），
编号与真身影响用原文断言锁定。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# 局前白名单（说书人 + 正式开局前 + 该座位还没这枚 token）
WHITELIST_COND = "if (!g_started && ob == g_teller && seat >= 2 && seat <= 13"
# 打上 179 之后的说书人提示（局前专用，不碰玩家通道）
NOTICE_COND = "if (ob == g_teller && t == 179 && !g_started"
# 小怪宝 134 的局前拦截：用来确认其他 token 的现有拦截没被改动
LIL_MONSTA_REJECT = (
    "if (ob == g_teller && t == 134 && !g_tokOn[(((ob * 14) + seat) * 256) + 134]"
)

WHITELIST_MSG = "游戏正式开始前只能标记认知偏差、天使的「庇护」、阵营（善良 / 邪恶）和「是隐士」。"
NOTICE_MSG = "【隐士】已给 "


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


def statement_after(source: str, condition: str) -> str:
    """取完整的 `condition { ... }` 语句（含条件）。"""
    start = source.find(condition)
    if start < 0:
        raise AssertionError(f"找不到代码块 {condition}")
    opening = source.find("{", start + len(condition))
    closing = matching_brace(source, opening)
    if closing < 0:
        raise AssertionError(f"代码块 {condition} 没有闭合")
    return source[start : closing + 1]


def executable(body: str) -> str:
    """把 galaxy_lite 不支持的字符串字面量换成 0，再去掉注释（文案另用原文断言）。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


class HermitTokenPregameBehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.toggle = function_body(cls.text, cls.clean, "BOTC_TokToggleAt")
        cls.whitelist = executable(statement_after(cls.toggle, WHITELIST_COND))
        cls.notice = executable(statement_after(cls.toggle, NOTICE_COND))

    # ── 局前白名单 ────────────────────────────────────────────
    def run_whitelist(
        self,
        t: int,
        started: bool = False,
        board_open: bool = False,
        seat: int = 7,
        ob: int = 1,
        marked: bool = False,
    ):
        tokens = Array(14 * 14 * 256, "g_tokOn")
        if marked:
            tokens.set(((1 * 14) + seat) * 256 + t, True)
        notice = _Recorder()
        scope = {
            "g_started": started,
            "g_boardOpen": board_open,
            "ob": ob,
            "g_teller": 1,
            "seat": seat,
            "t": t,
            "g_tokOn": tokens,
        }
        funcs = {"BOTC_Notice": notice}
        run_function_body(self.whitelist, scope, funcs)
        return tokens, notice

    def test_hermit_token_is_allowed_on_random_board_page(self) -> None:
        _, notice = self.run_whitelist(179, started=False, board_open=True)
        self.assertEqual(notice.calls, [])

    def test_hermit_token_is_allowed_before_start_without_board_page(self) -> None:
        _, notice = self.run_whitelist(179, started=False, board_open=False)
        self.assertEqual(notice.calls, [])

    def test_hermit_token_removal_is_not_blocked(self) -> None:
        tokens, notice = self.run_whitelist(179, started=False, marked=True)
        self.assertEqual(notice.calls, [])
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 179))

    def test_other_tokens_are_still_blocked_before_start(self) -> None:
        _, notice = self.run_whitelist(80, started=False)      # 中毒（诺-达鲺）：常驻标记
        self.assertEqual(notice.calls, [(1, 0)])
        _, notice = self.run_whitelist(107, started=False)     # 禁止邪恶（圣洁之魂）
        self.assertEqual(notice.calls, [(1, 0)])

    def test_existing_pregame_whitelist_is_unchanged(self) -> None:
        for t in (8, 49, 118, 140, 220, 14, 15):
            with self.subTest(t=t):
                _, notice = self.run_whitelist(t, started=False)
                self.assertEqual(notice.calls, [])

    def test_after_start_the_whitelist_does_not_apply(self) -> None:
        for t in (179, 80, 107):
            with self.subTest(t=t):
                _, notice = self.run_whitelist(t, started=True)
                self.assertEqual(notice.calls, [])

    def test_players_are_not_touched_by_the_whitelist(self) -> None:
        _, notice = self.run_whitelist(179, started=False, ob=5)
        self.assertEqual(notice.calls, [])

    def test_whitelist_message_mentions_hermit(self) -> None:
        self.assertIn(WHITELIST_MSG, self.toggle)

    def test_token_134_pregame_rejection_is_untouched(self) -> None:
        self.assertIn(LIL_MONSTA_REJECT, self.toggle)

    # ── 打上 179 之后的说书人提示 ─────────────────────────────
    def run_notice(
        self,
        t: int = 179,
        started: bool = False,
        pm_off: bool = False,
        marked: bool = True,
        seat: int = 7,
        ob: int = 1,
    ):
        tokens = Array(14 * 14 * 256, "g_tokOn")
        if marked:
            tokens.set(((1 * 14) + seat) * 256 + t, True)
        pm = _Recorder()
        ui = _Recorder()
        scope = {
            "ob": ob,
            "g_teller": 1,
            "seat": seat,
            "t": t,
            "g_started": started,
            "g_tokOn": tokens,
            "s": 0,
            "c_messageAreaSubtitle": 0,
        }
        funcs = {
            "BOTC_PmOff": lambda: pm_off,
            "BOTC_PmStore": pm,
            "UIDisplayMessage": ui,
            "PlayerGroupSingle": lambda who: who,
            "BOTC_SysSubText": lambda body: body,
            "BOTC_NameStr": lambda q: 0,
        }
        run_function_body(self.notice, scope, funcs)
        return pm, ui

    def test_pregame_notice_stays_on_storyteller_subtitle_when_pm_is_off(self) -> None:
        pm, ui = self.run_notice(started=False, pm_off=True)
        self.assertEqual(pm.calls, [])                  # 不落到会降级成公聊的私聊通道
        self.assertEqual(ui.calls, [(1, 0, 0)])         # 只弹给说书人本人

    def test_pregame_notice_uses_private_chat_when_available(self) -> None:
        pm, ui = self.run_notice(started=False, pm_off=False)
        self.assertEqual(ui.calls, [])
        self.assertEqual(pm.calls, [(1, 0)])

    def test_no_notice_after_start(self) -> None:
        pm, ui = self.run_notice(started=True, pm_off=False)
        self.assertEqual(pm.calls, [])
        self.assertEqual(ui.calls, [])

    def test_no_notice_when_token_is_removed(self) -> None:
        pm, ui = self.run_notice(started=False, marked=False)
        self.assertEqual(pm.calls, [])
        self.assertEqual(ui.calls, [])

    def test_no_notice_for_other_tokens(self) -> None:
        pm, ui = self.run_notice(t=134, started=False)
        self.assertEqual(pm.calls, [])
        self.assertEqual(ui.calls, [])

    def test_notice_wording_points_at_cognition_panel(self) -> None:
        self.assertIn(NOTICE_MSG, self.toggle)
        self.assertIn("【认知偏差】", self.toggle)


class HermitTokenImpactTests(unittest.TestCase):
    """放行这枚 token 对真身 / 阵营 / 开局的影响：只读 179，不写 g_mark 与设置调整。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.toggle = function_body(cls.text, cls.clean, "BOTC_TokToggleAt")

    def test_token_179_is_registered_to_hermit(self) -> None:
        self.assertIn('g_tokName[179] = "是隐士";', self.text)
        self.assertIn('g_tokShort[179] = "隐士";', self.text)
        self.assertIn("g_tokRole[179] = 174;", self.text)

    def test_true_role_reads_hermit_from_token(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_SeatTrueRole")
        self.assertIn("+ 179]", body)
        self.assertIn("return 174;", body)

    def test_pregame_path_does_not_touch_board_or_setup_state(self) -> None:
        whitelist = statement_after(self.toggle, WHITELIST_COND)
        notice = statement_after(self.toggle, NOTICE_COND)
        for block in (whitelist, notice):
            for symbol in (
                "g_mark",
                "g_hermitMinus",
                "g_hermitSeeded",
                "g_hermitSeat",
                "g_hermitBelieveRole",
                "g_boardRole",
            ):
                self.assertNotIn(symbol, block)

    def test_hermit_stays_out_of_fixed_board_pools(self) -> None:
        # 隐士只作为「翻云覆雨（21 号板）」的固定角色登记；其余固定板子不得登记 174。
        boards = set(re.findall(r"g_boardRole\[\((\d+) \* 256\) \+ \d+\] = 174;", self.text))
        self.assertEqual(boards, {"21"})


if __name__ == "__main__":
    unittest.main()
