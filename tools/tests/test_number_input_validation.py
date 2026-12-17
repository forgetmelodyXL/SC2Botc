"""数字输入框校验（2026-12-17）单测。

覆盖：
  · `BOTC_NumCountText`：0~12 合法值、空值、非数字、负数、越界、空格 / 符号 / 前导零；
  · `BOTC_ManInfoOk`：厨师 3 / 共情者 4 / 钟表匠 47 / 数学家 50 / 神谕者 53
    走严格校验，非法值留在面板提示；共情者 4 再补 0~2 上限；
  · `BOTC_SageSeatCheck`：两座通过、没填 / 越界、重复、自己、不在场；
    不读存活 / 死亡夜记录，前一晚已死、白天已死、本夜刚死都放行；
  · 贤者分支在 `BOTC_ManInfoOk` 里的提示接线；
  · 酿酒师预写面板的共情者信息同样只收 0~2。

行为用例直接执行 `scripts/BOTC.galaxy` 的真实函数体（galaxy_lite），不另抄算法；
其余入口用源码结构断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str) -> str:
    """取函数体（去掉注释与字符串，做代码结构断言和解释执行）。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body_raw(source: str, name: str) -> str:
    """取函数体原文（保留中文文案，做提示文案断言）。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return source[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def _string_length(s: str) -> int:
    return len(s)


def _string_to_int(s: str) -> int:
    # Galaxy 的 StringToInt 认不出内容时返回 0（历史上 "abc" 就是这样被当成 0 发出去的）。
    try:
        return int(s)
    except ValueError:
        return 0


def _int_to_string(n: int) -> str:
    return str(n)


def _string_equal(a: str, b: str, _case: int) -> bool:
    return a == b


COUNT_FUNCS = {
    "StringLength": _string_length,
    "StringToInt": _string_to_int,
    "IntToString": _int_to_string,
    "StringEqual": _string_equal,
}


class CountTextTests(unittest.TestCase):
    """计数题输入框：只接受 0~12 的纯整数。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_NumCountText")

    def parse(self, text: str) -> int:
        scope = {"s": text, "c_stringCase": 0}
        return int(run_function_body(self.body, scope, COUNT_FUNCS))

    def test_accepts_valid_range(self) -> None:
        for value in (0, 1, 5, 9, 12):
            with self.subTest(value=value):
                self.assertEqual(self.parse(str(value)), value)

    def test_rejects_empty(self) -> None:
        self.assertEqual(self.parse(""), -1)

    def test_rejects_non_numeric(self) -> None:
        for value in ("abc", "12abc", "abc12", "一"):
            with self.subTest(value=value):
                self.assertEqual(self.parse(value), -1)

    def test_rejects_out_of_range(self) -> None:
        for value in ("-1", "13", "99"):
            with self.subTest(value=value):
                self.assertEqual(self.parse(value), -1)

    def test_rejects_spaces_signs_and_leading_zero(self) -> None:
        for value in (" 3", "3 ", "+3", "03"):
            with self.subTest(value=value):
                self.assertEqual(self.parse(value), -1)


class SageSeatCheckTests(unittest.TestCase):
    """贤者：两座必须都填、不同、在场、不能是自己；活死不限。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_SageSeatCheck")

    def check(
        self,
        sage: int,
        a: int,
        b: int,
        in_play=(2, 3, 4, 5),
    ) -> int:
        seat_on = Array(14, "g_seatOn")
        for q in set(in_play):
            seat_on.set(q, True)
        scope = {"sage": sage, "a": a, "b": b, "g_seatOn": seat_on}
        return int(run_function_body(self.body, scope, {}))

    def test_accepts_dead_players_regardless_of_death_time(self) -> None:
        # 函数只读 g_seatOn：前一晚已死、白天已死、本夜刚死的座位都仍在场，均可放行。
        for label in ("前一晚已死", "白天已死", "本夜刚死"):
            with self.subTest(label=label):
                self.assertEqual(self.check(5, 2, 4), 0)

    def test_rejects_absent(self) -> None:
        self.assertEqual(self.check(5, 2, 9, in_play=(2, 3, 5)), 4)
        self.assertEqual(self.check(5, 9, 2, in_play=(2, 3, 5)), 4)

    def test_rejects_duplicate(self) -> None:
        self.assertEqual(self.check(5, 3, 3), 2)

    def test_rejects_self(self) -> None:
        self.assertEqual(self.check(2, 2, 3), 3)
        self.assertEqual(self.check(3, 2, 3), 3)

    def test_rejects_missing_or_out_of_range(self) -> None:
        for a, b in ((0, 3), (2, 0), (1, 3), (2, 14)):
            with self.subTest(a=a, b=b):
                self.assertEqual(self.check(5, a, b), 1)

    def test_death_state_is_not_read(self) -> None:
        self.assertNotIn("BOTC_SeatAliveQ", self.body)
        self.assertNotIn("g_deadNightNum", self.body)
        self.assertNotIn("g_nightNum", self.body)
        self.assertIn("g_seatOn[a]", self.body)
        self.assertIn("g_seatOn[b]", self.body)


class MainPanelWiringTests(unittest.TestCase):
    """主答题框的校验接线与提示文案。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_ManInfoOk")
        cls.raw = function_body_raw(cls.source, "BOTC_ManInfoOk")

    def test_count_roles_use_strict_parser(self) -> None:
        guard = "if (role == 3 || role == 4 || role == 47 || role == 50 || role == 53)"
        self.assertIn(guard, self.body)
        self.assertIn("BOTC_NumCountText(s)", self.body)
        # 严格校验必须在旧的「越界改 9」兜底之前。
        self.assertLess(self.body.index(guard), self.body.index("n = 9;"))
        self.assertLess(self.body.index("BOTC_NumCountText(s)"), self.body.index("n = 9;"))

    def test_count_prompt_mentions_zero_to_twelve(self) -> None:
        self.assertIn("请填写 0~12 的整数", self.raw)

    def test_empath_has_zero_to_two_limit(self) -> None:
        self.assertIn("if (role == 4 && n > 2)", self.body)
        self.assertIn("共情者得知的是身边存活邻居中的邪恶人数：只能填 0、1 或 2。", self.raw)

    def test_sage_uses_seat_check_and_prompts(self) -> None:
        self.assertIn("BOTC_SageSeatCheck(seat, g_evilA, g_evilB)", self.body)
        self.assertIn("贤者要得知两名玩家：两个框都要填 1~12 的座位号。", self.raw)
        self.assertIn("贤者得知的两名玩家不能是同一人，请重新填写。", self.raw)
        self.assertIn("贤者不能把自己算进得知的两名玩家，请重新填写。", self.raw)
        self.assertIn("贤者得知的两名玩家必须都在场，请重新填写。", self.raw)

    def test_brewer_empath_also_limited_to_two(self) -> None:
        brewer = function_body(self.source, "BOTC_BrewerSubmit")
        self.assertIn("g_brewerRole == 4 && n1 > 2", brewer)
        raw = function_body_raw(self.source, "BOTC_BrewerSubmit")
        self.assertIn("共情者的信息只能是 0 到 2。", raw)


if __name__ == "__main__":
    unittest.main()
