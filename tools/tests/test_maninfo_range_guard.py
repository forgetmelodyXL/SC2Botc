"""数字题输入框越界口径（2026-12-28）单测。

覆盖 `BOTC_ManInfoOk()`：
  · 说书人填 13 时不再被静默改成 9：留在面板提示重填，不发送、不落账；
  · 12 正常按 12 发送；
  · 座位题（女祭司 125）0 与负数都拒绝；计数题负数同样拒绝（0 是合法计数）；
  · 女祭司 125 的 1~12 既有分支保持不变。

行为用例执行 `scripts/BOTC.galaxy` 的真实函数体（galaxy_lite），
提示文案用原文结构断言。
"""

import sys
import unittest
from functools import lru_cache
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


@lru_cache(maxsize=1)
def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


@lru_cache(maxsize=1)
def masked_source() -> str:
    return mask_galaxy_comments_and_strings(load_script())


@lru_cache(maxsize=None)
def _function_span(name: str) -> tuple[int, int]:
    clean = masked_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body(source: str, name: str) -> str:
    """取遮罩后的函数体（去注释 / 字符串，供解释执行与结构断言）。"""
    start, end = _function_span(name)
    return masked_source()[start:end]


def function_body_raw(source: str, name: str) -> str:
    """取保留中文文案的函数体原文（供提示文案断言）。"""
    start, end = _function_span(name)
    return load_script()[start:end]


@lru_cache(maxsize=None)
def _stripped_body(name: str) -> str:
    text = function_body_raw("", name)
    out = []
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"':
            out.append(char)
            index += 1
            while index < len(text):
                current = text[index]
                out.append(current)
                if current == "\\" and index + 1 < len(text):
                    out.append(text[index + 1])
                    index += 2
                    continue
                index += 1
                if current == '"':
                    break
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "/":
            newline = text.find("\n", index)
            if newline < 0:
                break
            out.append("\n")
            index = newline + 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "*":
            closing = text.find("*/", index + 2)
            index = len(text) if closing < 0 else closing + 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def executable_body(source: str, name: str) -> str:
    """函数体去掉注释但保留字符串，交给 galaxy_lite 解析执行。"""
    return _stripped_body(name)


def _string_length(s: str) -> int:
    return len(s)


def _string_to_int(s: str) -> int:
    # Galaxy 的 StringToInt 认不出内容时返回 0。
    try:
        return int(s)
    except ValueError:
        return 0


def _int_to_string(n: int) -> str:
    return str(n)


def _string_equal(a: str, b: str, _case: int) -> bool:
    return a == b


NUM_FUNCS = {
    "StringLength": _string_length,
    "StringToInt": _string_to_int,
    "IntToString": _int_to_string,
    "StringEqual": _string_equal,
}


class ManInfoOkHarness:
    """执行 `BOTC_ManInfoOk()` 的真实函数体，并记录发出的信息与提示。"""

    def __init__(self, source: str, role: int, text: str, seat: int = 5) -> None:
        self.notices: list[str] = []
        self.sent: list[tuple[int, str, str]] = []
        self.sent_nums: list[int] = []
        self.sent_seats: list[int] = []
        self.named: list[int] = []

        count_body = executable_body(source, "BOTC_NumCountText")
        textnum_body = executable_body(source, "BOTC_TextNum")

        def count_text(value: str) -> int:
            return int(
                run_function_body(
                    count_body,
                    {"s": value, "c_stringCase": 0},
                    NUM_FUNCS,
                )
            )

        def read_text_num(value: str) -> int:
            return int(run_function_body(textnum_body, {"s": value}, NUM_FUNCS))

        funcs = {
            "libNtve_gf_DialogItemEditValue": lambda edit, who: text,
            "BOTC_NumCountText": count_text,
            "BOTC_TextNum": read_text_num,
            "BOTC_NoticeSub": lambda who, msg: self.notices.append(msg),
            "BOTC_Notice": lambda who, msg: self.notices.append(msg),
            "BOTC_MiDialogHide": lambda group: None,
            "PlayerGroupSingle": lambda player: player,
            "BOTC_TrueNumAns": lambda r, s: -1,
            "BOTC_MalfNote": lambda s, reason: None,
            "BOTC_MalfAutoOn": lambda: False,
            "BOTC_InfoSend": lambda dest, line, tag: self.sent.append((dest, line, tag)),
            "BOTC_InfoNumLine": self._record_num_line,
            "BOTC_InfoSeat": lambda dest, line: None,
            "BOTC_NameStr": self._record_name,
            "BOTC_SeatRoleStr": lambda s: "角色",
            "BOTC_PmStore": lambda who, msg: None,
        }
        funcs.update(NUM_FUNCS)

        scope = {
            "g_miRole": role,
            "g_miSeat": seat,
            "g_miKind": 0,
            "g_teller": 1,
            "g_miEdit": 0,
            "g_miEdit2": 0,
            "g_juggUsed": Array(14, "g_juggUsed"),
        }
        body = executable_body(source, "BOTC_ManInfoOk")
        run_function_body(body, scope, funcs, lenient=True)
        self.mi_role = scope["g_miRole"]
        self.mi_seat = scope["g_miSeat"]

    def _record_num_line(self, n: int) -> str:
        self.sent_nums.append(int(n))
        return f"num:{n}"

    def _record_name(self, seat: int) -> str:
        self.named.append(int(seat))
        return f"seat:{seat}"


class OutOfRangeTests(unittest.TestCase):
    """越界输入必须提示重填，不能发送，也不能被改写成 9。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_ManInfoOk")
        cls.raw = function_body_raw(cls.source, "BOTC_ManInfoOk")

    def test_thirteen_is_rejected_with_prompt_not_sent_as_nine(self) -> None:
        # 厨师（3）：13 原本会被静默改成 9 发出去。
        chef = ManInfoOkHarness(self.source, 3, "13")
        self.assertEqual(chef.sent, [])
        self.assertEqual(chef.sent_nums, [])
        self.assertTrue(chef.notices, "越界时应给说书人明确提示")
        # 女祭司（125）同样拒绝，且不能按 9 号座位发出去。
        priestess = ManInfoOkHarness(self.source, 125, "13")
        self.assertEqual(priestess.sent, [])
        self.assertEqual(priestess.named, [])
        self.assertTrue(priestess.notices, "越界时应给说书人明确提示")

    def test_twelve_is_sent_normally(self) -> None:
        chef = ManInfoOkHarness(self.source, 3, "12")
        self.assertEqual(chef.sent_nums, [12])
        self.assertEqual(chef.notices, [])
        priestess = ManInfoOkHarness(self.source, 125, "12")
        self.assertEqual(priestess.named[0], 13, "12 号座位应换成逻辑格 13")
        self.assertEqual(priestess.notices, [])

    def test_zero_and_negative_rejected_for_seat_number(self) -> None:
        for text in ("0", "-1"):
            with self.subTest(text=text):
                priestess = ManInfoOkHarness(self.source, 125, text)
                self.assertEqual(priestess.sent, [])
                self.assertEqual(priestess.named, [])
                self.assertTrue(priestess.notices)

    def test_negative_rejected_for_count_roles(self) -> None:
        for role in (3, 4, 47, 50, 53):
            with self.subTest(role=role):
                result = ManInfoOkHarness(self.source, role, "-1")
                self.assertEqual(result.sent, [])
                self.assertEqual(result.sent_nums, [])
                self.assertTrue(result.notices)

    def test_zero_stays_valid_for_count_roles(self) -> None:
        # 计数题 0 是合法答案（如厨师「没有邪恶相邻对」），不能被座位题口径误伤。
        for role in (3, 4, 47, 50, 53):
            with self.subTest(role=role):
                result = ManInfoOkHarness(self.source, role, "0")
                self.assertEqual(result.sent_nums, [0])
                self.assertEqual(result.notices, [])


class PriestessBranchTests(unittest.TestCase):
    """女祭司 125 的既有 1~12 分支保持不变。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_ManInfoOk")
        cls.raw = function_body_raw(cls.source, "BOTC_ManInfoOk")

    def test_priestess_seat_branch_is_unchanged(self) -> None:
        self.assertIn("if (role == 125 && (n < 1 || n > 12)) {", self.body)
        self.assertIn("女祭司要给一个 1~12 的玩家座位号。", self.raw)

    def test_priestess_accepts_one_to_twelve(self) -> None:
        for text, expected in (("1", 2), ("6", 7), ("12", 13)):
            with self.subTest(text=text):
                result = ManInfoOkHarness(self.source, 125, text)
                self.assertEqual(result.named[0], expected)
                self.assertEqual(result.notices, [])

    def test_priestess_guard_runs_before_generic_range_guard(self) -> None:
        self.assertLess(
            self.body.index("if (role == 125 && (n < 1 || n > 12)) {"),
            self.body.index("if (n < 0 || n > 12) {"),
        )


class NoSilentClampTests(unittest.TestCase):
    """全脚本不得再把越界数字静默改成 9。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.body = function_body(cls.source, "BOTC_ManInfoOk")
        cls.raw = function_body_raw(cls.source, "BOTC_ManInfoOk")

    def test_maninfo_has_no_nine_clamp(self) -> None:
        self.assertNotIn("n = 9;", self.body)
        self.assertNotIn("if (n > 12)", self.body)

    def test_out_of_range_guard_prompts_before_sending(self) -> None:
        guard = "if (n < 0 || n > 12) {"
        self.assertIn(guard, self.body)
        self.assertIn("只能填 0~12 的整数（座位号请填 1~12），请重新填写。", self.raw)
        # 兜底校验在本次数字题路径上必须排在收面板 / 发送之前。
        guard_at = self.body.index(guard)
        self.assertLess(guard_at, self.body.index("BOTC_MiDialogHide", guard_at))
        self.assertLess(guard_at, self.body.index("BOTC_InfoSend", guard_at))

    def test_negative_and_empty_prompt_text_present(self) -> None:
        self.assertIn("先填数字答案再点【确定】。", self.raw)
        self.assertIn(
            "请填写 0~12 的整数（座位号请填 1~12），不能带文字、空格或符号。",
            self.raw,
        )


if __name__ == "__main__":
    unittest.main()
