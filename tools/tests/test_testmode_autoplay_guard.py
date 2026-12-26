"""测试模式假座位与「电脑座位脚本自动行动」互斥的回归（2026-12-26）。

缺陷：测试模式（说书人 + 5 名玩家以下常驻开启）补出来的假座位 ``g_who[i] = i``
在引擎里仍然是一个电脑玩家，``BOTC_SeatIsComputer()`` 于是把同一格同时交给两套逻辑：

* 说书人代理（P1）：``BOTC_SeatGroup()`` / ``BOTC_SeatPid()`` 把「是否发动能力」等询问发给说书人；
* 脚本自动行动：「电脑座位没人点面板，脚本替他选目标」那一套（``BOTC_TestAutoSkill``、
  哈迪寂亚生 / 死、街头风琴手、理发师交换、蛊雕改向、科学怪人嵌套）。

两套在同一拍都跑，结果就是「说书人这边刚收到询问，脚本已经替这一格答完并结算」：
哲学家（56）被唤醒时 ``BOTC_LimitedAskOpen()`` 把「是否发动能力（选择一个善良角色）」
发给说书人，紧接着 ``BOTC_TestAutoSkill()`` 随机选了酒鬼、打完醉酒 token、发出身份转变；
``g_limitedAsk[q]`` 没人清，``BOTC_SkillBtnRender()`` 又因为它是 true 不关面板，
询问框就一直盖在魔典上等一个已经没有意义的答案。

修复：新增 ``BOTC_SeatAutoPlay()``（电脑座位 && 不是测试模式代理座位）。
后续（用户 2026-12-26 第二轮）把已经不可达的 ``BOTC_TestAutoSkill``（以及只被它使用的
``BOTC_RandomBoardRole``）连同 ``BOTC_WakeApply`` / ``BOTC_BarberOpen`` 里的调用块一起删除：
正常局电脑座位不进魔典、不会被唤醒，测试模式假座位由说书人代点，两条路都走不到自动选目标。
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
from galaxy_lite import param_names, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TELLER = 1
FAKE_SEAT = 10

_CLEAN: str | None = None
_RAW: str | None = None


def load_raw() -> str:
    global _RAW
    if _RAW is None:
        _RAW = SCRIPT.read_text(encoding="utf-8-sig")
    return _RAW


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_raw())
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            break
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < len(text):
                cur = text[i]
                out.append(cur)
                if cur == "\\" and i + 1 < len(text):
                    out.append(text[i + 1])
                    i += 2
                    continue
                i += 1
                if cur == '"':
                    break
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            newline = text.find("\n", i)
            if newline < 0:
                break
            out.append("\n")
            i = newline + 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
            closing = text.find("*/", i + 2)
            i = len(text) if closing < 0 else closing + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(load_raw()[start:end])


class TestSeatAutoPlayPredicate(unittest.TestCase):
    """BOTC_SeatAutoPlay()：只有「真的没人点的电脑座位」才交给脚本自动行动。"""

    def auto_play(self, computer: bool, solo: bool, has_human: bool) -> bool:
        funcs = {
            "BOTC_SeatIsComputer": lambda q: computer,
            "BOTC_TestSoloOn": lambda: solo,
            "BOTC_SeatHasHuman": lambda q: has_human,
        }
        params = param_names(clean_source(), "BOTC_SeatAutoPlay")
        return run_function_body(
            function_body("BOTC_SeatAutoPlay"),
            {},
            funcs,
            params,
            (FAKE_SEAT,),
        )

    def test_test_mode_fake_seat_never_auto_plays(self) -> None:
        # 测试模式 + 这一格没有真人客户端（电脑 / 补出来的假座位）→ 由说书人代点
        self.assertFalse(self.auto_play(computer=True, solo=True, has_human=False))

    def test_test_mode_empty_seat_never_auto_plays(self) -> None:
        self.assertFalse(self.auto_play(computer=True, solo=True, has_human=False))

    def test_real_computer_seat_still_auto_plays(self) -> None:
        # 正常局（人数已够）里的电脑座位：保持旧的「脚本替他选目标」
        self.assertTrue(self.auto_play(computer=True, solo=False, has_human=False))

    def test_human_seat_never_auto_plays(self) -> None:
        self.assertFalse(self.auto_play(computer=False, solo=False, has_human=True))
        self.assertFalse(self.auto_play(computer=False, solo=True, has_human=True))

    def test_out_of_range_seat(self) -> None:
        funcs = {
            "BOTC_SeatIsComputer": lambda q: False,
            "BOTC_TestSoloOn": lambda: True,
            "BOTC_SeatHasHuman": lambda q: False,
        }
        params = param_names(clean_source(), "BOTC_SeatAutoPlay")
        self.assertFalse(
            run_function_body(function_body("BOTC_SeatAutoPlay"), {}, funcs, params, (0,))
        )


class TestAutoActionSitesUseGuard(unittest.TestCase):
    """剩下的「脚本替他行动」都必须走 BOTC_SeatAutoPlay，不能再拿 BOTC_SeatIsComputer 当闸门。

    ``BOTC_WakeApply`` 与 ``BOTC_BarberOpen`` 原来那一支调用 ``BOTC_TestAutoSkill`` 的自动选目标
    已按用户 2026-12-26 要求整段删除（见 ``TestDeadAutoSkillRemoved``），不在这个列表里。
    """

    CASES = (
        ("BOTC_OrganOpen", "BOTC_SeatAutoPlay(q)"),
        ("BOTC_HdStep", "BOTC_SeatAutoPlay(t)"),
        ("BOTC_GudiaoOpen", "BOTC_SeatAutoPlay(p)"),
        ("BOTC_BoffinNestedOpen", "BOTC_SeatAutoPlay(q)"),
    )

    def test_sites_use_new_predicate(self) -> None:
        for name, anchor in self.CASES:
            with self.subTest(function=name):
                body = function_body(name)
                self.assertIn(anchor, body)
                self.assertNotIn("BOTC_SeatIsComputer", body)

    def test_boffin_nested_grid_goes_to_proxy(self) -> None:
        # 自动行动关掉之后，科学怪人嵌套的哲学家网格必须能落到说书人手上（代理格）。
        body = function_body("BOTC_BoffinNestedOpen")
        self.assertIn("cp = BOTC_SeatPid(q);", body)
        self.assertNotIn("cp = g_who[q];", body)


class TestWakeOrder(unittest.TestCase):
    """唤醒顺序锁死：先向说书人发问，脚本不再替他答。"""

    def test_ask_still_routed_after_auto_block_removed(self) -> None:
        body = function_body("BOTC_WakeApply")
        self.assertIn("BOTC_LimitedAskOpen(q);", body)
        self.assertNotIn("BOTC_TestAutoSkill", body)
        self.assertNotIn("BOTC_SeatAutoPlay", body)

    def test_ask_is_routed_to_seat_group(self) -> None:
        # 「是否发动能力」框本身仍然按 BOTC_SeatGroup 投递（测试模式 → 说书人），
        # 唯一区别是脚本不再替他回答。
        body = function_body("BOTC_LimitedAskOpen")
        self.assertIn("BOTC_SeatGroup(p)", body)
        self.assertNotIn("BOTC_SeatAutoPlay", body)


class TestDeadAutoSkillRemoved(unittest.TestCase):
    """``BOTC_TestAutoSkill`` 与只被它使用的 ``BOTC_RandomBoardRole`` 已整段删除。"""

    def test_functions_are_gone(self) -> None:
        clean = clean_source()
        for name in ("BOTC_TestAutoSkill", "BOTC_RandomBoardRole"):
            with self.subTest(function=name):
                self.assertEqual(FUNCTION_DEF.findall(clean).count(name), 0)
                self.assertNotIn(name + " (", clean)
                self.assertNotIn(name + "();", clean)

    def test_barber_no_longer_auto_swaps(self) -> None:
        body = function_body("BOTC_BarberOpen")
        self.assertNotIn("BOTC_TestAutoSkill", body)
        self.assertNotIn("BOTC_SeatAutoPlay", body)


class TestHumanOnlyReportsKeepOldPredicate(unittest.TestCase):
    """「只报真人」这类读点不改口径：电脑 / 假座位仍然不参与统计与提醒。"""

    def test_newbie_reminder_skips_computer(self) -> None:
        body = function_body("BOTC_AngelNewbieInfo")
        self.assertIn("BOTC_SeatIsComputer(q)", body)
        self.assertNotIn("BOTC_SeatAutoPlay", body)


if __name__ == "__main__":
    unittest.main()
