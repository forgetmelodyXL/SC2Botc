"""灵言师（85）关键词检测与结算的回归检查（2026-12-24）。

口径（用户原话整理）：
  · 发词弹窗：去首尾空格后至少 2 个字符，不得纯空白 / 纯数字；匹配前消息也去空白，
    避免「苹 果」这类拆词漏判。
  · 关键词与记录按「实际发词的那一格」隔离；不再用 BOTC_AbilitySeat(85) 反查，
    唤醒闸门、记录、结算、token 104 都跟着这一格走。
  · 重复发词 / 补唤醒不得静默抹掉已有人说出的记录，冲突要给说书人提示。
  · 公聊匹配用去色之后的文本；私聊只在含说书人的房间检测，且与公聊同一套禁言口径。
  · 未开局 / 已封盘不再发无效提示。
  · 结算前灵言师死亡不再让记录失效（说出即成立）；能力被移除 / 换身份仍作废。
  · 检测窗口：这一格拿到关键词、并且这一格夜序的唤醒收回之后开始，之后昼夜都持续检测。
  · 到灵言师夜序不自动转邪恶，改为弹窗让说书人选「是 / 否」：是 = 正常转 + 原有 token，
    否 = 无事发生；两者都消耗这一格的关键词。

文本工具（去空白 / 校验 / 匹配）跑 galaxy_lite 的真实函数体；接线用结构断言锁定。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
REGRESSION = PROJECT_ROOT / "docs" / "agents" / "regression.md"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start() : match.end()]
        inner = signature[signature.index("(") + 1 : signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    """只把 ``//`` 注释换成空格，保留字符串字面量（文本工具靠字面量比较）。"""
    out: list[str] = []
    in_str = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def raw_function_body(name: str) -> str:
    """取保留字符串原文的函数体（遮罩版与原文等长，偏移可直接复用）。"""
    clean = clean_source()
    raw = load_script()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return strip_comments(raw[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


# ── Galaxy 字符串内置的字节口径替身 ──────────────────────────────────────────
def _raw(value: str) -> bytes:
    return value.encode("utf-8", "surrogateescape")


def galaxy_string_length(value: str) -> int:
    return len(_raw(value))


def galaxy_string_sub(value: str, start: int, end: int) -> str:
    if end < start:
        return ""
    raw = _raw(value)
    start = max(start, 1)
    return raw[start - 1 : end].decode("utf-8", "surrogateescape")


def galaxy_string_find(value: str, find: str, case_sensitive: bool) -> int:
    hay = _raw(value)
    needle = _raw(find)
    if not case_sensitive:
        # Galaxy 只做 ASCII 大小写折叠，中文多字节不受影响。
        hay = hay.lower()
        needle = needle.lower()
    if not needle:
        return 1
    index = hay.find(needle)
    return -1 if index < 0 else index + 1


class MezeTextHarness:
    """跑真实的去空白 / 校验 / 匹配函数，字符串按 UTF-8 字节语义。"""

    REAL_FUNCS = (
        "BOTC_MezeSpaceLen",
        "BOTC_MezeTrim",
        "BOTC_MezeNoSpace",
        "BOTC_MezeCharCount",
        "BOTC_MezeWordOk",
        "BOTC_MezeMatch",
        "BOTC_ChatNoColor",
        "BOTC_IsAsciiChar",
        "BOTC_IsDigitChar",
        "BOTC_AllDigits",
        "BOTC_TextUnitEnd",
    )

    def __init__(self) -> None:
        self.scope: dict = {}
        self.funcs: dict = {
            "StringLength": galaxy_string_length,
            "StringSub": galaxy_string_sub,
            "StringFind": galaxy_string_find,
        }
        self.params: dict[str, list[str]] = {}
        self.bodies: dict[str, str] = {}
        for name in self.REAL_FUNCS:
            self.params[name] = function_params(name)
            # 文本工具靠字面量比较（空格 / 全角空格 / 标签字符），必须用保留字符串的函数体。
            self.bodies[name] = raw_function_body(name)
            self.funcs[name] = self._real(name)

    def _real(self, name: str):
        params = self.params[name]
        body = self.bodies[name]

        def wrapper(*args):
            result = run_function_body(body, self.scope, self.funcs, params, list(args))
            if isinstance(result, str):
                raw = result.encode("utf-8", "surrogateescape")
                try:
                    return raw.decode("utf-8")
                except UnicodeDecodeError:
                    return result
            return result

        return wrapper

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    def trim(self, text: str) -> str:
        return self.call("BOTC_MezeTrim", text)

    def nospace(self, text: str) -> str:
        return self.call("BOTC_MezeNoSpace", text)

    def word_ok(self, text: str) -> bool:
        return bool(self.call("BOTC_MezeWordOk", text))

    def match(self, msg: str, word: str) -> bool:
        return bool(self.call("BOTC_MezeMatch", msg, word))


class MezeTextTests(unittest.TestCase):
    """去空白、发词校验与匹配口径。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.h = MezeTextHarness()

    def test_trim_strips_half_and_full_width_spaces(self) -> None:
        self.assertEqual(self.h.trim(" 苹果 "), "苹果")
        self.assertEqual(self.h.trim("　苹果　"), "苹果")
        self.assertEqual(self.h.trim("   "), "")
        self.assertEqual(self.h.trim("苹 果"), "苹 果", "中间空白不在 trim 里删，由匹配前统一去掉")

    def test_nospace_removes_inner_whitespace(self) -> None:
        self.assertEqual(self.h.nospace("苹 果"), "苹果")
        self.assertEqual(self.h.nospace("a　b"), "ab")
        self.assertEqual(self.h.nospace(" 多 个 空 格 "), "多个空格")

    def test_word_needs_two_characters(self) -> None:
        self.assertTrue(self.h.word_ok("苹果"))
        self.assertTrue(self.h.word_ok(" ab "))
        self.assertFalse(self.h.word_ok("苹"), "单字关键词几乎每条消息都命中，必须拒绝")
        self.assertFalse(self.h.word_ok("   "))
        self.assertFalse(self.h.word_ok("　"))

    def test_word_rejects_pure_digits(self) -> None:
        self.assertFalse(self.h.word_ok("12"))
        self.assertFalse(self.h.word_ok(" 9 "))
        self.assertTrue(self.h.word_ok("1a"), "数字 + 字母不是纯数字，允许")

    def test_match_ignores_split_spaces(self) -> None:
        self.assertTrue(self.h.match("我觉得苹 果很好吃", "苹果"), "拆词漏判的主用例")
        self.assertTrue(self.h.match("苹　果", "苹果"), "全角空格同样算拆词")
        self.assertTrue(self.h.match("苹果", " 苹果 "), "关键词首尾空白不影响匹配")

    def test_match_uses_color_stripped_text(self) -> None:
        self.assertTrue(self.h.match('<c val="FF0000">苹果</c>', "苹果"), "颜色标签不能把词拆断")
        self.assertTrue(self.h.match("苹<c val=\"FF0000\">果</c>", "苹果"))

    def test_match_is_case_insensitive_for_ascii(self) -> None:
        self.assertTrue(self.h.match("say HELLO now", "hello"))
        self.assertFalse(self.h.match("say nothing", "hello"))

    def test_match_keeps_substring_semantics(self) -> None:
        # 现有设计是子串包含：这里锁定行为，长度校验只挡「单字 / 纯空白 / 纯数字」。
        self.assertTrue(self.h.match("苹果派", "苹果"))


class MezeStateWiringTests(unittest.TestCase):
    """按格隔离的数据结构与关键函数接线。"""

    def test_per_seat_arrays(self) -> None:
        source = load_script()
        self.assertIn("string[14]  g_mezeWord;", source)
        self.assertIn("int[14]     g_mezeSay;", source)
        self.assertIn("int[14]     g_mezeSayNight;", source)
        self.assertIn("bool[14]    g_mezeDone;", source)
        self.assertIn("bool[14]    g_mezeUsed;", source)
        self.assertNotIn("g_mezeSeat", source, "旧的单一持有者字段必须彻底移除")

    def test_no_ability_seat_lookup_in_keyword_flow(self) -> None:
        for name in (
            "BOTC_MezeListen",
            "BOTC_MezeResolve",
            "BOTC_MezeNightStep",
            "BOTC_MezeAnswer",
        ):
            with self.subTest(function=name):
                self.assertNotIn("BOTC_AbilitySeat(85)", function_body(name))

    def test_listen_gates_and_window(self) -> None:
        body = function_body("BOTC_MezeListen")
        self.assertIn("g_started", body)
        self.assertIn("g_gameOver", body)
        self.assertIn("BOTC_SeatAlign(said)", body)
        self.assertIn("BOTC_MezeListenGone(q)", body)
        self.assertIn("g_awake[q]", body, "唤醒没收回之前不检测")
        self.assertIn("BOTC_MezeMatch(msg, g_mezeWord[q])", body)
        self.assertNotIn("g_isNight", body, "昼夜都持续检测，不能加白天限定")

    def test_listen_is_per_seat_loop(self) -> None:
        body = function_body("BOTC_MezeListen")
        self.assertIn("for (q = 2; q <= 13; q += 1)", body)
        self.assertIn("g_mezeSay[q] = said;", body)

    def test_owner_gone_ignores_death(self) -> None:
        body = function_body("BOTC_MezeOwnerGone")
        self.assertNotIn("BOTC_SeatDead", body, "结算前灵言师死亡不再作废记录")
        self.assertIn("BOTC_HasAbility(q, 85)", body, "能力被移除 / 换身份仍然作废")
        listen_gone = function_body("BOTC_MezeListenGone")
        self.assertIn("BOTC_SeatDead", listen_gone, "死亡后不再记录新说出的词")

    def test_resolve_uses_word_seat_and_keeps_tokens(self) -> None:
        body = function_body("BOTC_MezeResolve")
        self.assertIn("g_tokOn[(((g_teller * 14) + seat) * 256) + 104] = true;", body)
        self.assertIn("g_tokOn[(((g_teller * 14) + sayer) * 256) + 15] = true;", body)
        self.assertIn("g_tokOn[(((g_teller * 14) + sayer) * 256) + 103] = true;", body)
        self.assertIn("g_mezeDone[seat] = true;", body, "任何分支都先消耗关键词")

    def test_night_step_asks_instead_of_auto_converting(self) -> None:
        body = function_body("BOTC_MezeNightStep")
        self.assertIn("BOTC_MezeAskOpen(q, sayer)", body)
        self.assertNotIn("BOTC_MezeResolve(", body, "夜序步骤不再自动转邪恶")
        self.assertIn("BOTC_AbilityWorks(q, 85)", body, "中毒 / 醉酒顺延")
        self.assertIn("BOTC_MezeOwnerGone(q)", body)

    def test_answer_consumes_on_both_choices(self) -> None:
        body = function_body("BOTC_MezeAnswer")
        self.assertIn("BOTC_MezeResolve(seat, sayer)", body)
        self.assertIn("g_mezeUsed[seat] = true;", body)
        consume = body.index("g_mezeUsed[seat] = true;")
        self.assertLess(consume, body.index("if (yes == 0)"), "选否也要先标成已消耗")
        no_block = body[body.index("if (yes == 0)") :]
        self.assertIn("g_mezeDone[seat] = true;", no_block)
        self.assertIn("g_mezeWord[seat] =", no_block)
        self.assertIn('g_mezeWord[seat] = "";', load_script(), "选否也要把关键词清掉")

    def test_ask_dialog_is_teller_only_yes_no(self) -> None:
        body = function_body("BOTC_BuildMezeAsk")
        self.assertIn("g_mezeAskYes", body)
        self.assertIn("g_mezeAskNo", body)
        source = clean_source()
        self.assertIn("BOTC_MezeAnswer(1)", source)
        self.assertIn("BOTC_MezeAnswer(0)", source)
        self.assertIn("BOTC_BuildMezeAsk();", source, "初始化里必须建框")

    def test_night_advance_blocks_until_answered(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("g_mezeAskSeat >= 2", body)
        self.assertIn("BOTC_MezeNightStep(best, bestOrd)", body)


class MezeWordEntryTests(unittest.TestCase):
    """发词弹窗：校验、冲突提示与按格落位（确认按钮在 BOTC_ManInfoOk 里）。"""

    def test_word_is_validated_and_trimmed(self) -> None:
        body = function_body("BOTC_ManInfoOk")
        self.assertIn("BOTC_MezeWordOk", body)
        self.assertIn("BOTC_MezeTrim", body)
        self.assertIn("g_mezeWord[seat] = s;", body)

    def test_conflict_never_overwrites_a_recording(self) -> None:
        body = function_body("BOTC_ManInfoOk")
        self.assertIn("g_mezeSay[seat] >= 2", body)
        self.assertIn("原记录保留", load_script())
        block = body[body.index("if (g_mezeSay[seat] >= 2)") :]
        self.assertIn("return;", block[:400])

    def test_same_night_reissue_warns(self) -> None:
        body = function_body("BOTC_ManInfoOk")
        self.assertIn('g_mezeWord[seat] != s', body, "换词要提示说书人，不能静默")


class MezeChatWiringTests(unittest.TestCase):
    """聊天入口：颜色清洗、私聊房间与禁言口径。"""

    def test_public_chat_matching_strips_color(self) -> None:
        self.assertIn("BOTC_ChatNoColor", function_body("BOTC_MezeMatch"))

    def test_private_chat_only_with_teller_and_same_mute_rule(self) -> None:
        for name in ("BOTC_SendPm", "BOTC_SayPmText"):
            with self.subTest(function=name):
                body = function_body(name)
                self.assertIn("BOTC_MezeListen(p, msg)", body)
                self.assertIn("g_member[(s * 14) + g_teller]", body)
                self.assertIn("g_muteP[p] <= 0", body)

    def test_public_chat_still_detects(self) -> None:
        body = function_body("BOTC_ChatDo")
        self.assertIn("BOTC_MezeListen(p, msg)", body)


class MezeResetAndDocsTests(unittest.TestCase):
    """第二局清理与回归条目。"""

    def test_new_game_clears_every_seat(self) -> None:
        source = load_script()
        self.assertIn('g_mezeWord[i] = "";', source)
        self.assertIn("g_mezeDone[i] = false;", source)
        self.assertIn("g_mezeUsed[i] = false;", source)
        self.assertIn("g_mezeAskSeat = 0;", source)

    def test_regression_entry(self) -> None:
        text = REGRESSION.read_text(encoding="utf-8")
        self.assertIn("灵言师（85）", text)
        block = text[text.index("灵言师（85）") :][:1200]
        for keyword in ("是 / 否", "按格隔离", "死亡", "禁言"):
            with self.subTest(keyword=keyword):
                self.assertIn(keyword, block)


if __name__ == "__main__":
    unittest.main()
