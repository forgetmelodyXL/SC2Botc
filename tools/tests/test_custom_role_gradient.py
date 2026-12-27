"""自定义角色名「双色逐字渐变」的回归检查（用户 2026-12-27）。

约定：自定义角色名允许写 ``<c val="AAAAAA-BBBBBB">文字</c>``（两个 6 位十六进制色号），
只在**显示**时展开成逐字 ``<c val="RRGGBB">字</c>``，颜色从起始色线性插值到结束色。

回归口径：

* 原始串仍存 ``g_roleName`` 与 Bank，编辑器回显原文，绝不烘焙成展开后的标签；
* 1 个字用起始色，N 个字按 ``i/(N-1)`` 取色，末字正好是结束色；
* 格式不合法（不是两个 6 位 hex、缺闭合、正文为空、正文含 ``<`` / ``>`` / ``@``）原样返回；
* 展开后的宽度与去掉标签的可见文字一致（每字标签 0 宽），聊天外层队伍色在逐字标签后恢复；
* 缓存 ``g_roleNameDisp`` 只在角色名 / 阵营变化、读档、新建 / 删除 / 重排时重建。

核心函数直接跑 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite + 字符串原生函数桩），
不启动游戏。
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import FUNCTION_DEF, matching_brace  # noqa: E402
from galaxy_lite import (  # noqa: E402
    Array,
    Interpreter,
    Parser,
    param_names,
    tokenize,
)


SCRIPT_PATH = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TEAM_TOWN = 0
TEAM_MINION = 2
TEAM_DEMON = 3
TEAM_LEGEND = 4

# 本次改动新增 / 复用的函数，全部跑真实函数体。
RUNNABLE = (
    "BOTC_RoleHexNibble",
    "BOTC_RoleHexByteVal",
    "BOTC_RoleStyledTagOk",
    "BOTC_RoleStyledCharCount",
    "BOTC_RoleNameStyledBuild",
    "BOTC_RoleNameDispRebuild",
    "BOTC_RoleNameStyled",
    "BOTC_RoleHtml",
    "BOTC_IntroHex2",
    "BOTC_IntroRgbHex",
    "BOTC_TextUnitEnd",
    "BOTC_TextUnitWidth",
    "BOTC_AllDigits",
    "BOTC_IsDigitChar",
    "BOTC_IsAsciiChar",
    "BOTC_PlainWidth",
    "BOTC_HexByte",
    "BOTC_TeamHex",
    "BOTC_TeamRgb",
)

TAG_STRIP = re.compile(r'<c val="[^"]*">|</c>')


def load_script() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def blank_comments(source: str) -> str:
    """把 ``//`` / ``/* */`` 注释替换成空格（保留换行与字符串内容，长度不变）。"""
    chars = list(source)
    index = 0
    state = "code"
    escaped = False
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else "\0"
        if state == "line":
            if char in "\r\n":
                state = "code"
            else:
                chars[index] = " "
            index += 1
            continue
        if state == "block":
            if char == "*" and following == "/":
                chars[index] = chars[index + 1] = " "
                state = "code"
                index += 2
            else:
                if char not in "\r\n":
                    chars[index] = " "
                index += 1
            continue
        if state == "string":
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                state = "code"
            index += 1
            continue
        if char == "/" and following == "/":
            chars[index] = chars[index + 1] = " "
            state = "line"
            index += 2
            continue
        if char == "/" and following == "*":
            chars[index] = chars[index + 1] = " "
            state = "block"
            index += 2
            continue
        if char == '"':
            state = "string"
        index += 1
    return "".join(chars)


_SCRIPT = load_script()
_CLEAN = blank_comments(_SCRIPT)


def function_body(name: str) -> str:
    for match in FUNCTION_DEF.finditer(_CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(_CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"函数 {name}() 的花括号没有闭合")
        return _CLEAN[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def palette() -> dict[int, int]:
    found = {
        match.group(1): int(match.group(2), 16)
        for match in re.finditer(
            r"const int (c_teamRgb\w+)\s*=\s*0x([0-9A-Fa-f]{6});", _SCRIPT
        )
    }
    return {
        TEAM_TOWN: found["c_teamRgbTown"],
        1: found["c_teamRgbOutsider"],
        TEAM_MINION: found["c_teamRgbMinion"],
        TEAM_DEMON: found["c_teamRgbDemon"],
        TEAM_LEGEND: found["c_teamRgbLegend"],
        5: found["c_teamRgbMiracle"],
    }


def make_array(size: int, values: dict[int, object] | None = None, default=0) -> Array:
    array = Array(size)
    array.data = [default] * size
    for index, value in (values or {}).items():
        array.data[index] = value
    return array


# --------------------------------------------------------------------------------------------------
# 【字节语义】脚本里的 StringLength / StringSub / StringFind 全按 UTF-8 **字节**算（StringSub 的结束
#   下标含在内），所以桩函数必须同样按字节切片：否则 BOTC_TextUnitEnd 的中文 3 字节步长会把整串
#   当成一个字，宽度和逐字展开都会失真。
# --------------------------------------------------------------------------------------------------
def gal_len(value: str) -> int:
    return len(value.encode("utf-8"))


def gal_sub(value: str, start: int, end: int) -> str:
    data = value.encode("utf-8")
    return data[max(start - 1, 0) : end].decode("utf-8", "replace")


def gal_find(haystack: str, needle: str, case_sensitive: bool) -> int:
    if not needle:
        return -1
    data = haystack.encode("utf-8")
    target = needle.encode("utf-8")
    if case_sensitive:
        index = data.find(target)
    else:
        index = data.lower().find(target.lower())
    return -1 if index < 0 else index + 1


class GradientHarness:
    """用真实函数体 + 原生字符串函数桩执行角色名显示访问器。"""

    def __init__(self) -> None:
        colors = palette()
        self.scope = {
            "c_roleCustomMin": 301,
            "c_roleIdMax": 1000,
            "c_teamRgbTown": colors[TEAM_TOWN],
            "c_teamRgbOutsider": colors[1],
            "c_teamRgbMinion": colors[TEAM_MINION],
            "c_teamRgbDemon": colors[TEAM_DEMON],
            "c_teamRgbLegend": colors[TEAM_LEGEND],
            "c_teamRgbMiracle": colors[5],
            "g_roleName": make_array(1001, default=""),
            "g_roleTeam": make_array(1001),
            "g_roleNameDisp": make_array(1001, default=""),
            "g_roleNameDispOk": False,
        }
        self.funcs: dict[str, object] = {
            "StringLength": gal_len,
            "StringSub": gal_sub,
            "StringFind": gal_find,
            "IntToString": str,
        }
        self._statements: dict[str, tuple] = {}
        self._params: dict[str, list[str]] = {}
        for name in RUNNABLE:
            self._prepare(name)

    def _prepare(self, name: str) -> None:
        self._params[name] = param_names(_CLEAN, name)
        self._statements[name] = Parser(tokenize(function_body(name))).parse_program()
        self.funcs[name] = self.make_runner(name)

    def make_runner(self, name: str):
        statements = self._statements[name]
        params = self._params[name]

        def runner(*args):
            interp = Interpreter(self.scope, self.funcs, lenient=False)
            for pname, value in zip(params, args):
                interp.frame.vars[pname] = value
            return interp.run(statements)

        return runner

    def set_name(self, role_id: int, raw: str, team: int = TEAM_TOWN) -> None:
        self.scope["g_roleName"].data[role_id] = raw
        self.scope["g_roleTeam"].data[role_id] = team

    def rebuild(self) -> None:
        self.funcs["BOTC_RoleNameDispRebuild"]()

    def styled(self, role_id: int) -> str:
        return self.funcs["BOTC_RoleNameStyled"](role_id)

    def build(self, raw: str) -> str:
        return self.funcs["BOTC_RoleNameStyledBuild"](raw)

    def html(self, role_id: int) -> str:
        return self.funcs["BOTC_RoleHtml"](role_id)

    def plain_width(self, value: str) -> int:
        return self.funcs["BOTC_PlainWidth"](value)

    def team_hex(self, team: int) -> str:
        """外层队伍色直接跑脚本自己的 BOTC_TeamHex（与聊天里的实际取值一致）。"""
        return self.funcs["BOTC_TeamHex"](team)

    def units(self, value: str) -> list[tuple[str, int]]:
        """按 BOTC_TextUnitEnd / BOTC_TextUnitWidth 切成（片段, 渲染宽度）。"""
        out = []
        index = 1
        length = gal_len(value)
        while index <= length:
            end = self.funcs["BOTC_TextUnitEnd"](value, index, length)
            if end < index:
                end = index
            out.append(
                (
                    gal_sub(value, index, end),
                    self.funcs["BOTC_TextUnitWidth"](value, index, end),
                )
            )
            index = end + 1
        return out


def visible(value: str) -> str:
    return TAG_STRIP.sub("", value)


class FourCharExactOutputTests(unittest.TestCase):
    """4 个字：i/(N-1) 插值，第 1 个起始色、第 4 个结束色，中间两档。"""

    def test_four_char_exact_output(self) -> None:
        harness = GradientHarness()
        # 红 FF0000 → 蓝 0000FF，4 个字：k=0 / 1 / 2 / 3
        #   R: 255 → 170 → 85 → 0；B: 0 → 85 → 170 → 255
        styled = harness.build('<c val="FF0000-0000FF">红蓝渐变</c>')
        self.assertEqual(
            styled,
            '<c val="FF0000">红</c>'
            '<c val="AA0055">蓝</c>'
            '<c val="5500AA">渐</c>'
            '<c val="0000FF">变</c>',
        )
        self.assertEqual(visible(styled), "红蓝渐变")


class BoundaryTests(unittest.TestCase):
    def test_single_char_uses_start_color(self) -> None:
        harness = GradientHarness()
        self.assertEqual(
            harness.build('<c val="112233-445566">甲</c>'),
            '<c val="112233">甲</c>',
        )

    def test_two_chars_are_start_and_end(self) -> None:
        harness = GradientHarness()
        self.assertEqual(
            harness.build('<c val="102030-405060">甲乙</c>'),
            '<c val="102030">甲</c><c val="405060">乙</c>',
        )

    def test_lowercase_hex_is_accepted(self) -> None:
        harness = GradientHarness()
        self.assertEqual(
            harness.build('<c val="aabbcc-ddeeff">甲乙</c>'),
            '<c val="AABBCC">甲</c><c val="DDEEFF">乙</c>',
        )

    def test_single_ascii_char_name(self) -> None:
        harness = GradientHarness()
        self.assertEqual(
            harness.build('<c val="FF0000-00FF00">A</c>'),
            '<c val="FF0000">A</c>',
        )


class Utf8Tests(unittest.TestCase):
    def test_chinese_counts_by_char_not_byte(self) -> None:
        harness = GradientHarness()
        # 3 个中文 = 9 字节，必须按 3 个字插值（k = 0 / 1 / 2）
        styled = harness.build('<c val="000000-FFFFFF">甲乙丙</c>')
        self.assertEqual(
            styled,
            '<c val="000000">甲</c>'
            '<c val="7F7F7F">乙</c>'
            '<c val="FFFFFF">丙</c>',
        )
        self.assertEqual(harness.funcs["BOTC_RoleStyledCharCount"]("甲乙丙"), 3)

    def test_two_byte_middle_dot_advances_one_unit(self) -> None:
        harness = GradientHarness()
        styled = harness.build('<c val="000000-FFFFFF">甲·乙</c>')
        self.assertEqual(visible(styled), "甲·乙")
        self.assertEqual(styled.count("<c val="), 3, "「·」是双字节，必须还是一个字")

    def test_mixed_ascii_and_chinese(self) -> None:
        harness = GradientHarness()
        styled = harness.build('<c val="000000-FFFFFF">A甲</c>')
        self.assertEqual(styled, '<c val="000000">A</c><c val="FFFFFF">甲</c>')


class InvalidFormatTests(unittest.TestCase):
    """格式不合法一律原样返回，不静默截断、不猜半个标签。"""

    RAW_CASES = (
        "洗衣妇",                                   # 完全没有标签
        '<c val="FF0000">甲乙</c>',                 # 单色标签（玩家名那套写法）
        '<c val="FF0000-0000FF">甲乙',              # 缺闭合
        '<c val="FF000-0000FF">甲乙</c>',           # 起始色只有 5 位
        '<c val="FF0000-0000FFF">甲乙</c>',         # 结束色 7 位
        '<c val="FF0000+0000FF">甲乙</c>',          # 分隔符不是 '-'
        '<c val="FF0000-0000FF"></c>',              # 正文为空
        '<c val="FF0000-0000FF"><c val="00FF00">甲</c></c>',  # 正文里还套标签
        '<c val="FF0000-0000FF">甲@乙</c>',         # 正文含占位符
        '<c val="GGGGGG-0000FF">甲乙</c>',          # 非十六进制
        '<c val="FF0000-0000FF">甲乙</c>尾巴',      # 闭合后面还有内容
    )

    def test_invalid_formats_pass_through(self) -> None:
        harness = GradientHarness()
        for raw in self.RAW_CASES:
            with self.subTest(raw=raw):
                self.assertEqual(harness.build(raw), raw)

    def test_short_and_empty_names_pass_through(self) -> None:
        harness = GradientHarness()
        self.assertEqual(harness.build(""), "")
        self.assertEqual(harness.build("甲"), "甲")

    def test_invalid_name_is_not_truncated_in_cache(self) -> None:
        harness = GradientHarness()
        raw = '<c val="FF0000-0000FF">甲乙'
        harness.set_name(301, raw)
        harness.rebuild()
        self.assertEqual(harness.styled(301), raw)


class WidthTests(unittest.TestCase):
    """每字标签在 BOTC_TextUnitEnd / BOTC_PlainWidth 下都是 0 宽。"""

    def test_four_char_name_keeps_eight_half_widths(self) -> None:
        harness = GradientHarness()
        styled = harness.build('<c val="FF0000-0000FF">红蓝渐变</c>')
        self.assertEqual(harness.plain_width(styled), 8)
        self.assertEqual(harness.plain_width("红蓝渐变"), 8)

    def test_every_tag_unit_is_zero_width(self) -> None:
        harness = GradientHarness()
        styled = harness.build('<c val="FF0000-0000FF">红蓝渐变</c>')
        units = harness.units(styled)
        tag_widths = [width for piece, width in units if piece.startswith("<")]
        self.assertEqual(len(tag_widths), 8, "4 个字 = 4 个开标签 + 4 个闭标签")
        self.assertEqual(set(tag_widths), {0})
        total = sum(width for _, width in units)
        self.assertEqual(total, 8)

    def test_ascii_name_keeps_half_width(self) -> None:
        harness = GradientHarness()
        styled = harness.build('<c val="FF0000-0000FF">AB</c>')
        self.assertEqual(harness.plain_width(styled), 2)
        self.assertEqual(sum(width for _, width in harness.units(styled)), 2)


class ChatWrapTests(unittest.TestCase):
    """聊天 BOTC_RoleHtml：外层队伍色包住逐字标签，标签闭合后颜色能恢复。"""

    def test_role_html_wraps_balanced_tags(self) -> None:
        harness = GradientHarness()
        harness.set_name(301, '<c val="FF0000-0000FF">红蓝渐变</c>', TEAM_MINION)
        harness.rebuild()
        html = harness.html(301)
        outer = f'<c val="{harness.team_hex(TEAM_MINION)}">'
        self.assertTrue(html.startswith(outer), html)
        self.assertTrue(html.endswith("</c>"), html)
        self.assertEqual(html.count("<c val="), 5, "外层队伍色 + 4 个字")
        self.assertEqual(html.count("</c>"), 5)
        # 去掉外层包装后正好是显示访问器的结果：每字标签各自闭合，队伍色在标签后恢复
        inner = html[len(outer) : -len("</c>")]
        self.assertEqual(inner, harness.styled(301))
        self.assertEqual(visible(html), "红蓝渐变")

    def test_builtin_role_html_unchanged(self) -> None:
        harness = GradientHarness()
        harness.set_name(0, "洗衣妇", TEAM_TOWN)
        harness.rebuild()
        self.assertEqual(
            harness.html(0), f'<c val="{harness.team_hex(TEAM_TOWN)}">洗衣妇</c>'
        )


class CacheTests(unittest.TestCase):
    """缓存：重建前后、未建缓存、改名 / 删除都要即时反映。"""

    def test_accessor_falls_back_to_raw_before_first_build(self) -> None:
        harness = GradientHarness()
        raw = '<c val="FF0000-0000FF">甲乙</c>'
        harness.set_name(301, raw)
        self.assertFalse(harness.scope["g_roleNameDispOk"])
        self.assertEqual(harness.styled(301), raw, "缓存没建时必须退回原始名，不能显示空串")

    def test_rebuild_fills_cache_and_delete_clears_it(self) -> None:
        harness = GradientHarness()
        harness.set_name(301, '<c val="FF0000-0000FF">甲乙</c>')
        harness.rebuild()
        self.assertTrue(harness.scope["g_roleNameDispOk"])
        self.assertEqual(
            harness.styled(301), '<c val="FF0000">甲</c><c val="0000FF">乙</c>'
        )
        # 改名 → 重建后立刻换新名
        harness.set_name(301, "新名字")
        harness.rebuild()
        self.assertEqual(harness.styled(301), "新名字")
        # 删除 → 缓存同步清空，不留幽灵名字
        harness.set_name(301, "")
        harness.rebuild()
        self.assertEqual(harness.styled(301), "")

    def test_out_of_range_index_returns_empty(self) -> None:
        harness = GradientHarness()
        harness.rebuild()
        self.assertEqual(harness.styled(-1), "")
        self.assertEqual(harness.styled(1001), "")

    def test_rebuild_is_cheap_and_idempotent(self) -> None:
        harness = GradientHarness()
        harness.set_name(301, '<c val="FF0000-0000FF">甲乙</c>')
        harness.rebuild()
        first = harness.styled(301)
        harness.rebuild()
        self.assertEqual(harness.styled(301), first)


class WiringTests(unittest.TestCase):
    """源码接线：原始串入档、编辑器回显原文、显示点全部走访问器。"""

    def test_raw_name_goes_to_bank(self) -> None:
        body = function_body("BOTC_CRolesSaveBank")
        self.assertIn(
            'BankValueSetFromString(bk, sec, k, g_roleName[r]);',
            body,
            "Bank 必须存原始名（含双色标签），不能存展开后的标签",
        )
        self.assertNotIn("BOTC_RoleNameStyled", body)

    def test_editor_shows_raw_name(self) -> None:
        body = function_body("BOTC_CMgrEditRefresh")
        self.assertIn(
            "libNtve_gf_SetDialogItemEditorValue(g_cMgrNameEdit, g_roleName[g_cMgrSel], PlayerGroupAll());",
            body,
            "编辑器重新打开必须回显原始串",
        )
        self.assertNotIn("BOTC_RoleNameStyled", body)

    def test_capture_edits_stores_raw_text(self) -> None:
        body = function_body("BOTC_CMgrCaptureEdits")
        self.assertIn("g_roleName[g_cMgrSel] = s;", body)

    def test_cache_rebuild_follows_keyword_rebuild(self) -> None:
        body = function_body("BOTC_KwCustomRebuild")
        self.assertIn("BOTC_RoleNameDispRebuild();", body)

    def test_lifecycle_points_rebuild_keyword_candidates(self) -> None:
        # 关键词候选与显示缓存同一批时机，这几处必须都调用 BOTC_KwCustomRebuild()。
        for name in (
            "BOTC_CRolesLoadBank",
            "BOTC_CustomLoadBank",
            "BOTC_CMgrCaptureEdits",
            "BOTC_CMgrNew",
            "BOTC_CMgrDelete",
        ):
            with self.subTest(name=name):
                self.assertIn("BOTC_KwCustomRebuild();", function_body(name))

    def test_no_display_point_reads_raw_name_any_more(self) -> None:
        self.assertNotIn(
            "TextWithColor(StringToText(g_roleName",
            _SCRIPT,
            "角色名标签必须走 BOTC_RoleNameStyled()",
        )
        self.assertNotIn(
            "StringToText(g_roleName",
            _SCRIPT,
            "角色名控件文字必须走 BOTC_RoleNameStyled()",
        )

    def test_chat_and_claim_use_styled_accessor(self) -> None:
        self.assertIn("BOTC_RoleNameStyled(r)", function_body("BOTC_RoleHtml"))
        self.assertIn("BOTC_RoleNameStyled(r)", function_body("BOTC_CustomClaimLabel"))

    def test_role_team_color_sites_are_styled(self) -> None:
        raw = [
            match.group(0)
            for match in re.finditer(
                r"TextWithColor\(StringToText\([^)]*g_roleName\[[^;]*?BOTC_RoleTeamColor",
                _SCRIPT,
            )
        ]
        self.assertEqual(raw, [], "还有角色名标签直接读 g_roleName")

    def test_keyword_table_still_uses_raw_name(self) -> None:
        body = function_body("BOTC_KwCustomRebuild")
        self.assertIn("nm = g_roleName[r];", body)
        self.assertNotIn("BOTC_RoleNameStyled", body)
        dup = function_body("BOTC_CMgrNameDup")
        self.assertIn("existing = g_roleName[r];", dup)


if __name__ == "__main__":
    unittest.main()
