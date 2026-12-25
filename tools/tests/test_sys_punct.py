"""系统信息收口「句读」守卫（用户 2026-12-24）。

背景：不少系统播报在句尾出现「。。」，例如
  `【不在场身份】已告诉 [2] 雷诺：半兽人，修行者，占卜师（覆盖上一次）。。`
  `【不在场身份】已告诉 1 名召唤师（明细见上）。。`
根因不在文案：`BOTC_SysPunct()` 收口时用 `StringSub(s, StringLength(s), StringLength(s))`
取「最后一个字节」跟 `。` 比较，而 Galaxy 的 `StringLength` / `StringSub` 按 UTF-8
**字节**算，中文标点占 3 字节，比较永远不相等 —— 正文自带的句读会被再补一个「。」；
重复标点去重也是逐字节比较，同样从来没生效。

覆盖：
  · 文案已带句读：不再追加，输出只有一个句读；
  · 文案不带句读：补一个句读；
  · 两段拼接都以句读结尾 / 连续句读：折叠成一个；
  · 收口幂等：重复经过公告、通知、私聊、字幕入口不会叠加句读；
  · 不出现「。。」，不用省略号截断；
  · 静态扫描：全脚本播报字面量不得以「。。」「…」「...」结尾；
  · 前缀以全角冒号引出列表时前缀不收口（`【流程】本局的传奇/奇遇角色有：甲、乙。`）。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Interpreter, Parser, tokenize  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# 播报入口：这些调用点的消息正文都会经过 BOTC_SysNormalize() / BOTC_SysPunct()
BROADCAST_CALLS = (
    "BOTC_PmStore",
    "BOTC_PmStorePlain",
    "BOTC_Notice",
    "BOTC_NoticeKeep",
    "BOTC_NoticeBox",
    "BOTC_NoticeSub",
    "BOTC_PubAnnounce",
    "BOTC_PubAnnouncePlain",
    "BOTC_PubLine",
    "BOTC_PubLinePlain",
    "BOTC_Ann",
    "BOTC_DiagStore",
    "BOTC_PmInfo",
    "BOTC_PmMirrorInfo",
)

CALL_RE = re.compile(r"(?<![\w])(" + "|".join(BROADCAST_CALLS) + r")\s*\(")
TYPE_WORDS = ("void", "string", "bool", "int")


def load() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def strip_comments(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    while i < n:
        char = text[i]
        following = text[i + 1] if i + 1 < n else ""
        if in_string:
            out.append(char)
            if char == "\\" and following:
                out.append(following)
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and following == "/":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and following == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def executable_body(source: str, name: str) -> str:
    """函数体原文只去注释（保留字符串与中文），供 galaxy_lite 执行。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing >= 0:
            return strip_comments(source[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


def to_bytes(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def as_byte_string(data: bytes) -> str:
    """Galaxy 字符串是 UTF-8 字节序列：一个字节一个「字符」，半个汉字也要能原样带着走。"""
    return data.decode("utf-8", "surrogateescape")


class SysPunctHarness:
    """直接执行脚本里的真实函数体：BOTC_SysPunct 及其依赖。

    字符串按 Galaxy 的字节语义处理（`StringLength` 数字节、`StringSub` 按字节切、切开
    半个汉字用代理字符保住原始字节），这样「逐字节比较中文标点」的写法在测试里也会失败。
    """

    PARAMS = {
        "BOTC_SysPunct": ("s",),
        "BOTC_SysUnitFix": ("s",),
        "BOTC_SysIsDigit": ("c",),
        "BOTC_SysIsUnit": ("c",),
        "BOTC_TextUnitEnd": ("s", "i", "n"),
        "BOTC_SysIsPunctUnit": ("c",),
    }

    PRIMITIVES = {
        "StringLength": lambda s: len(to_bytes(s)),
        "StringSub": lambda s, start, end: as_byte_string(
            to_bytes(s)[start - 1 : end] if start >= 1 and end >= start else b""
        ),
        "StringFind": lambda s, sub, ignore_case: (
            to_bytes(s).lower().find(to_bytes(sub).lower())
            if ignore_case
            else to_bytes(s).find(to_bytes(sub))
        )
        + 1,
        "BOTC_IsAsciiChar": lambda c: len(to_bytes(c)) == 1 and to_bytes(c)[0] < 128,
        "BOTC_IsDigitChar": lambda c: to_bytes(c) in tuple(
            bytes([code]) for code in b"0123456789"
        ),
        "BOTC_AllDigits": lambda s, a, b: a <= b
        and all(
            byte in b"0123456789"
            for byte in to_bytes(s)[a - 1 : b]
        ),
    }

    def __init__(self, source: str | None = None) -> None:
        source = load() if source is None else source
        self.ast = {}
        for name in self.PARAMS:
            body = executable_body(source, name)
            self.ast[name] = Parser(tokenize(body)).parse_program()
        self.funcs = dict(self.PRIMITIVES)
        for name in self.PARAMS:
            self.funcs[name] = self._make(name)

    def _make(self, name: str):
        def call(*args):
            return self.call(name, *args)

        return call

    def call(self, name: str, *args):
        interpreter = Interpreter({"g_started": True}, self.funcs)
        for param, value in zip(self.PARAMS[name], args):
            interpreter.frame.vars[param] = value
        return interpreter.run(self.ast[name])

    def punct(self, text: str) -> str:
        """跑真实的 BOTC_SysPunct()，输入输出都是普通 UTF-8 文本。"""
        # 解释器里的拼接是「字节视图」，最后要按 UTF-8 还原成正常文本
        return to_bytes(self.call("BOTC_SysPunct", text)).decode("utf-8")


class SysPunctTerminalTests(unittest.TestCase):
    """句尾句读：已有不补、缺了补一个、连续折叠成一个。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.harness = SysPunctHarness(load())

    def check_single(self, text: str, terminal: str = "。") -> None:
        self.assertTrue(text.endswith(terminal), text)
        self.assertNotIn("。。", text, text)
        self.assertNotIn("。。。", text, text)
        self.assertNotIn("…", text, text)
        self.assertNotIn("...", text, text)

    def test_text_without_terminal_gets_exactly_one(self) -> None:
        out = self.harness.punct("【不在场身份】已告诉 1 名召唤师（明细见上）")
        self.assertEqual(out, "【不在场身份】已告诉 1 名召唤师（明细见上）。")
        self.check_single(out)

    def test_text_with_terminal_is_not_extended(self) -> None:
        for text in (
            "【不在场身份】已告诉 1 名召唤师（明细见上）。",
            "【不在场身份】已告诉 [2] 雷诺：半兽人，修行者，占卜师（覆盖上一次）。",
            "【天黑】请闭眼。",
            "【警告】本局已无法继续！",
            "【提醒】确认要跳过吗？",
        ):
            with self.subTest(text=text):
                out = self.harness.punct(text)
                self.assertEqual(out, text)
                self.check_single(out, text[-1])

    def test_joined_segments_each_ending_with_terminal_collapse(self) -> None:
        # 两段都以句读结尾直接拼接（历史上拼接后再收口就会叠成「。。」）
        out = self.harness.punct("【相克】维齐尔也在本私聊中。。")
        self.assertEqual(out, "【相克】维齐尔也在本私聊中。")
        self.check_single(out)

        out = self.harness.punct("【提醒】第一段。第二段。。")
        self.assertEqual(out, "【提醒】第一段。第二段。")
        self.check_single(out)

        # 半角折成全角后撞在一起：`。.` → `。。` → `。`
        out = self.harness.punct("【提醒】正文。.")
        self.assertEqual(out, "【提醒】正文。")
        self.check_single(out)

    def test_duplicated_punctuation_inside_is_collapsed(self) -> None:
        out = self.harness.punct("【提醒】甲。。乙！！丙")
        self.assertEqual(out, "【提醒】甲。乙！丙。")
        self.check_single(out)

    def test_normalize_is_idempotent(self) -> None:
        """公告 → 私聊 → 字幕会重复经过收口，第二次不能再补句读。"""
        for text in (
            "【不在场身份】已告诉 1 名召唤师（明细见上）",
            "【不在场身份】已告诉 1 名召唤师（明细见上）。",
            "【不在场身份】已告诉 [2] 雷诺：半兽人，修行者，占卜师（覆盖上一次）。",
            "【配板】已随机配板。",
        ):
            with self.subTest(text=text):
                once = self.harness.punct(text)
                twice = self.harness.punct(once)
                thrice = self.harness.punct(twice)
                self.assertEqual(once, twice)
                self.assertEqual(twice, thrice)
                self.check_single(once)

    def test_half_width_punctuation_folds(self) -> None:
        out = self.harness.punct("【提醒】ok,good!")
        self.assertEqual(out, "【提醒】ok，good！")
        self.check_single(out, "！")

    def test_trailing_color_tag_is_judged_by_visible_char(self) -> None:
        text = '<c val="00BFFF">贞洁者</c>不会被处决。</c>'
        self.assertEqual(self.harness.punct(text), text)

    def test_separator_and_empty_are_untouched(self) -> None:
        for text in ("---- 本局板子：暗流涌动 ----", "---- 游戏开始 ----", ""):
            with self.subTest(text=text):
                self.assertEqual(self.harness.punct(text), text)

    def test_no_ellipsis_truncation(self) -> None:
        out = self.harness.punct("【不在场身份】已告诉 " + "甲" * 60 + "（明细见上）")
        self.assertNotIn("…", out)
        self.assertTrue(out.endswith("（明细见上）。"))


class SysPunctRootCauseTests(unittest.TestCase):
    """锁住根因：收口必须按完整字符判断句读，不能退回到逐字节比较。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load()
        cls.body = executable_body(cls.source, "BOTC_SysPunct")

    def test_no_byte_tail_comparison(self) -> None:
        self.assertNotIn(
            "last = StringSub(out, StringLength(out), StringLength(out));",
            self.body,
            "句末判断退回逐字节比较会让自带句读的播报再补一个「。」",
        )

    def test_loop_walks_whole_units(self) -> None:
        self.assertIn("BOTC_TextUnitEnd(s, i, n)", self.body)
        self.assertIn("BOTC_SysIsPunctUnit(ch)", self.body)

    def test_tail_tracks_last_visible_unit(self) -> None:
        # 行尾的颜色 / 样式标签不覆盖「最后一个可见单元」，`正文。</c>` 才算已经带句读
        self.assertIn('if (StringSub(ch, 1, 1) != "<") { last = ch; }', self.body)

    def test_multiline_and_separator_guard_present(self) -> None:
        # 多行文本与「---- 时段标记 ----」不参与收口（解释器把 "\n" 当普通字符，这里做结构断言）
        self.assertIn('StringFind(s, "\\n", false) > 0', self.body)
        self.assertIn('StringFind(s, "----", false) > 0', self.body)


def call_argument_text(source: str, start: int) -> str:
    """从 '(' 之后开始，取整段实参文本（按括号配对，跳过字符串）。"""
    depth = 1
    i = start
    in_string = False
    while i < len(source):
        char = source[i]
        if in_string:
            if char == "\\":
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return source[start:i]
        i += 1
    return source[start:]


def split_arguments(argument_text: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    in_string = False
    i = 0
    while i < len(argument_text):
        char = argument_text[i]
        if in_string:
            current.append(char)
            if char == "\\" and i + 1 < len(argument_text):
                current.append(argument_text[i + 1])
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            current.append(char)
        elif char == "(":
            depth += 1
            current.append(char)
        elif char == ")":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
        i += 1
    if current:
        parts.append("".join(current))
    return parts


def broadcast_tails(source: str) -> list[tuple[int, str, str]]:
    """所有播报调用点「以字面量结尾」的实参：(行号, 函数名, 字面量)。"""
    found: list[tuple[int, str, str]] = []
    for match in CALL_RE.finditer(source):
        line_start = source.rfind("\n", 0, match.start()) + 1
        if source[line_start : match.start()].strip().split(" ")[-1] in TYPE_WORDS:
            continue  # 函数定义处
        arguments = split_arguments(call_argument_text(source, match.end()))
        if len(arguments) < 2:
            continue
        message = arguments[-1]
        literals = re.findall(r'"((?:\\.|[^"\\])*)"', message)
        if not literals or not message.rstrip().endswith('"'):
            continue
        line = source[: match.start()].count("\n") + 1
        found.append((line, match.group(1), literals[-1]))
    return found


class BroadcastTailScanTests(unittest.TestCase):
    """全脚本静态扫描：播报字面量的句尾不允许重复句读或省略号。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load()
        cls.tails = broadcast_tails(cls.source)
        cls.harness = SysPunctHarness(cls.source)

    def test_scan_actually_finds_broadcasts(self) -> None:
        self.assertGreater(len(self.tails), 2000)

    def test_no_broadcast_literal_ends_with_double_period(self) -> None:
        bad = [
            (line, name, tail)
            for line, name, tail in self.tails
            if tail.endswith("。。") or tail.endswith("。．")
        ]
        self.assertEqual(bad, [], f"播报字面量句尾出现连续句号：{bad[:5]}")

    def test_no_broadcast_literal_ends_with_ellipsis(self) -> None:
        bad = [
            (line, name, tail)
            for line, name, tail in self.tails
            if tail.endswith("…") or tail.endswith("...")
        ]
        self.assertEqual(bad, [], f"播报字面量用省略号收尾（应交给收口补句读）：{bad[:5]}")

    def test_no_broadcast_literal_contains_repeated_period(self) -> None:
        bad = [
            (line, name, tail)
            for line, name, tail in self.tails
            if "。。" in tail or "…" in tail
        ]
        self.assertEqual(bad, [], f"播报字面量里出现连续句号 / 省略号：{bad[:5]}")

    def test_bluff_identity_family_has_single_terminal(self) -> None:
        """用户截图里的两族消息：句尾只能有一个「。」。"""
        family = [tail for _, _, tail in self.tails if "不在场身份" in tail]
        self.assertGreaterEqual(len(family), 4)
        for tail in family:
            with self.subTest(tail=tail):
                self.assertFalse(tail.endswith("。。"), tail)
                self.assertTrue(tail.endswith("。"), tail)
                self.assertEqual(self.harness.punct("【提醒】" + tail), "【提醒】" + tail)

    def test_every_closed_broadcast_literal_stays_closed(self) -> None:
        """抽样跑真实收口：已经以「。」结尾的文案不会再被补一个。"""
        closed = [tail for _, _, tail in self.tails if tail.endswith("。")]
        step = max(1, len(closed) // 120)
        for tail in closed[::step]:
            with self.subTest(tail=tail):
                once = self.harness.punct("【提醒】" + tail)
                self.assertNotIn("。。", once)
                self.assertNotIn("…", once)
                self.assertTrue(once.endswith("。"))
                self.assertFalse(once[:-1].endswith("。"), "句尾被追加了第二个句号")


class HeadColonFixHarness(SysPunctHarness):
    """在 SysPunctHarness 之上再解释执行 BOTC_SysHeadColonFix()。"""

    PARAMS = dict(SysPunctHarness.PARAMS, BOTC_SysHeadColonFix=("raw", "head"))


class HeadColonBroadcastTests(unittest.TestCase):
    """前缀用全角冒号接列表：`【流程】本局的传奇/奇遇角色有：甲、乙。`（用户 2026-12-26）。

    根因：前缀（head）单独过一次收口时，`BOTC_SysPunct()` 会给以「：」结尾的前缀补一个「。」，
    拼到正文前面就成了「角色有。甲」或「有：。甲」。修正后前缀停在冒号上，列表直接跟在冒号后面。
    """

    HEAD = "【流程】本局的传奇/奇遇角色有："

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load()
        cls.punct = SysPunctHarness(cls.source)
        cls.fix = HeadColonFixHarness(cls.source)

    def fix_head(self, raw: str, head: str) -> str:
        return to_bytes(self.fix.call("BOTC_SysHeadColonFix", raw, head)).decode("utf-8")

    def test_announcement_uses_fullwidth_colon(self) -> None:
        body = executable_body(self.source, "BOTC_LegacyAnnounce")
        self.assertIn(
            'BOTC_PubAnnounceWrap("【流程】本局的传奇/奇遇角色有：", s + "。");', body
        )
        # 枚举口径与播报时机不动：仍然只收 team 4 / 5，顿号连接，显示名沿用原函数。
        self.assertIn("BOTC_RoleTeam(r) != 4 && BOTC_RoleTeam(r) != 5", body)
        self.assertIn('s = s + "、";', body)
        self.assertIn("s = s + BOTC_LegacyDisplayName(r);", body)

    def test_wrap_helper_strips_period_after_colon_head(self) -> None:
        body = executable_body(self.source, "BOTC_PubAnnounceWrap")
        self.assertIn("rawHead = head;", body)
        self.assertIn("head = BOTC_SysHeadColonFix(rawHead, head);", body)

    def test_colon_head_keeps_colon_without_period(self) -> None:
        norm = self.punct.punct(self.HEAD)
        self.assertEqual(norm, self.HEAD + "。")  # 收口确实会给前缀补句号
        self.assertEqual(self.fix_head(self.HEAD, norm), self.HEAD)

    def test_single_and_multi_role_lines_have_no_stray_period(self) -> None:
        head = self.fix_head(self.HEAD, self.punct.punct(self.HEAD))
        for names in ("骗人精。", "灯神、私货商人、骗人精。"):
            with self.subTest(names=names):
                line = head + names
                self.assertEqual(line, "【流程】本局的传奇/奇遇角色有：" + names)
                self.assertNotIn("有。", line)
                self.assertNotIn("：。", line)

    def test_heads_without_colon_are_untouched(self) -> None:
        raw = "【流程】本局时间"
        norm = self.punct.punct(raw)
        self.assertEqual(self.fix_head(raw, norm), norm)
        self.assertEqual(self.fix_head("", "【流程】。"), "【流程】。")

    def test_other_colon_heads_are_fixed_the_same_way(self) -> None:
        # 造谣者「公开声明：」这类「前缀 + 冒号 + 引文」同样不再多出一个句号。
        raw = "【造谣者】[2] 雷诺 公开声明："
        self.assertEqual(self.fix_head(raw, self.punct.punct(raw)), raw)


if __name__ == "__main__":
    unittest.main()
