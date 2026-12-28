"""自定义角色名并入关键词上色表的回归检查（用户 2026-12-24）。

自定义角色名运行时从 Bank / 自定义剧本读取，不能写进 ``BOTC_KeyColor`` 的静态表。
本次改动增加一份「自定义角色名 → 阵营」候选缓存，并规定：

* 六类阵营（镇民 / 外来者 / 爪牙 / 恶魔 / 传奇 / 奇遇）都走 ``BOTC_TeamColor``；
* 长词优先：自定义长名字不会被内置短词（如「疯子」）切坏；
* 内置优先：同名、或自定义名被内置关键词包含时，自定义名不参与；
* 没有自定义角色时候选条数为 0，渲染零开销；重复读档不会重复追加；
* 角色库读档、切换剧本、改名 / 删除 / 改阵营后都会重建候选。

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
from galaxy_lite import Array, param_names, run_function_body  # noqa: E402


SCRIPT_PATH = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TEAM_TOWN = 0
TEAM_OUTSIDER = 1
TEAM_MINION = 2
TEAM_DEMON = 3
TEAM_LEGEND = 4
TEAM_MIRACLE = 5

PALETTE_CONSTS = {
    "c_teamRgbTown": TEAM_TOWN,
    "c_teamRgbOutsider": TEAM_OUTSIDER,
    "c_teamRgbMinion": TEAM_MINION,
    "c_teamRgbDemon": TEAM_DEMON,
    "c_teamRgbLegend": TEAM_LEGEND,
    "c_teamRgbMiracle": TEAM_MIRACLE,
}

# 本次改动新增、需要跑真实函数体的函数。
RUNNABLE = (
    "BOTC_SysTagColor",
    "BOTC_KwBuiltinAdd",
    "BOTC_KwBuiltinCapture",
    "BOTC_KwBuiltinWins",
    "BOTC_KwNameUsed",
    "BOTC_KwMarkupSafe",
    "BOTC_KwCustomRebuild",
    "BOTC_KwToken",
    "BOTC_KwCustomMark",
    "BOTC_KwCustomPaint",
    "BOTC_KeyColor",
)

# 生命周期接线：这些函数必须调用 BOTC_KwCustomRebuild()。
LIFECYCLE_CALLS = (
    "BOTC_CRolesLoadBank",       # 自定义角色库读档
    "BOTC_CustomLoadBank",       # 切换剧本 / 读回存档
    "BOTC_CMgrCaptureEdits",     # 改名 / 改能力文本
    "BOTC_CMgrNew",              # 新建角色
    "BOTC_CMgrDelete",           # 删除角色
)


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


def palette() -> dict[int, str]:
    found = {
        match.group(1): int(match.group(2), 16)
        for match in re.finditer(
            r"const int (c_teamRgb\w+)\s*=\s*0x([0-9A-Fa-f]{6});", _SCRIPT
        )
    }
    assert set(found) == set(PALETTE_CONSTS), f"调色板常量不是六类阵营色：{found}"
    colors: dict[int, str] = {}
    for name, team in PALETTE_CONSTS.items():
        value = found[name]
        colors[team] = "%02X%02X%02X" % (
            (value // 65536) % 256,
            ((value // 256) % 256),
            value % 256,
        )
    return colors


def builtin_names() -> dict[int, str]:
    return {
        int(match.group(1)): match.group(2)
        for match in re.finditer(r'g_roleName\[(\d+)\]\s*=\s*"([^"]*)"', _SCRIPT)
    }


def make_array(size: int, values: dict[int, object] | None = None, default=0) -> Array:
    array = Array(size)
    array.data = [default] * size
    for index, value in (values or {}).items():
        array.data[index] = value
    return array


class KeywordHarness:
    """用真实函数体 + 原生字符串函数桩执行关键词上色。"""

    def __init__(self) -> None:
        colors = palette()
        self.colors = colors
        self.scope = {
            "c_stringReplaceAll": 0,
            "c_roleBuiltinMax": 300,
            "c_roleCustomMin": 301,
            "c_roleCustomMax": 500,
            "c_kwCustomCap": 256,
            "g_roleName": make_array(1001, builtin_names(), ""),
            "g_roleTeam": make_array(1001),
            "g_kwName": make_array(256, default=""),
            "g_kwTeam": make_array(256),
            "g_kwN": 0,
            "g_kwBuiltinWord": make_array(340, default=""),
            "g_kwBuiltinLen": make_array(340),
            "g_kwBuiltinN": 0,
            "g_kwBuiltinOk": False,
        }
        self.funcs: dict[str, object] = {
            "StringLength": len,
            "StringSub": lambda value, start, end: value[start - 1 : end],
            "StringFind": lambda haystack, needle, case: (
                haystack.find(needle) if needle else -1
            ),
            "StringToText": lambda value: value,
            "TextToString": lambda value: value,
            "IntToString": str,
            "TextReplaceWord": self.text_replace_word,
            "TextWithColor": lambda value, color: f'<c val="{color}">{value}</c>',
            "Color": lambda r, g, b: "%02X%02X%02X" % (r, g, b),
            "BOTC_TeamColor": lambda team: colors.get(team, colors[TEAM_TOWN]),
            "BOTC_PutWord": self.put_word,
            # 【角色名显示缓存】关键词候选重建末尾会顺带重建双色渐变缓存；
            #   这里只关心关键词表，缓存内容由 tools/tests/test_custom_role_gradient.py 覆盖。
            "BOTC_RoleNameDispRebuild": lambda: None,
        }
        for name in RUNNABLE:
            self.funcs[name] = self.make_runner(name)

    @staticmethod
    def text_replace_word(text, word, replace, max_count, case_sensitive):
        if not word:
            return text
        return text.replace(word, replace)

    def put_word(self, text, word, color):
        return self.text_replace_word(
            text, word, f'<c val="{color}">{word}</c>', 0, True
        )

    def make_runner(self, name: str):
        body = function_body(name)
        params = param_names(_CLEAN, name)

        def runner(*args):
            return run_function_body(
                body,
                self.scope,
                self.funcs,
                params=params,
                args=args,
                lenient=False,
            )

        return runner

    def run(self, name: str, *args):
        runner = self.funcs.get(name)
        if runner is None:
            runner = self.make_runner(name)
            self.funcs[name] = runner
        return runner(*args)

    def set_roles(self, roles: dict[int, tuple[str, int]]) -> None:
        names = self.scope["g_roleName"]
        teams = self.scope["g_roleTeam"]
        for role_id, (name, team) in roles.items():
            names.data[role_id] = name
            teams.data[role_id] = team

    def rebuild(self) -> int:
        self.run("BOTC_KwCustomRebuild")
        return self.scope["g_kwN"]

    def candidates(self) -> list[tuple[str, int]]:
        count = self.scope["g_kwN"]
        names = self.scope["g_kwName"]
        teams = self.scope["g_kwTeam"]
        return [(names.data[i], teams.data[i]) for i in range(count)]

    def key_color(self, text: str) -> str:
        return self.run("BOTC_KeyColor", text)


def colored(name: str, team: int) -> str:
    return f'<c val="{palette()[team]}">{name}</c>'


class TeamColorTests(unittest.TestCase):
    """六类阵营各一个自定义角色名，全部走调色板色号。"""

    NAMES = {
        301: ("阿尔法", TEAM_TOWN),
        302: ("贝塔", TEAM_OUTSIDER),
        303: ("伽马", TEAM_MINION),
        304: ("德尔塔", TEAM_DEMON),
        305: ("艾普西龙", TEAM_LEGEND),
        306: ("泽塔", TEAM_MIRACLE),
    }

    def test_six_teams_use_palette_colors(self) -> None:
        harness = KeywordHarness()
        harness.set_roles(self.NAMES)
        self.assertEqual(harness.rebuild(), 6)
        for name, team in self.NAMES.values():
            output = harness.key_color(f"场上出现了{name}。")
            self.assertIn(colored(name, team), output, f"{name} 没有按阵营色上色")
        # 外来者与镇民同色、奇遇与传奇同色是调色板的既定规则
        self.assertEqual(palette()[TEAM_TOWN], palette()[TEAM_OUTSIDER])
        self.assertEqual(palette()[TEAM_LEGEND], palette()[TEAM_MIRACLE])


class PriorityTests(unittest.TestCase):
    def test_custom_long_name_wins_over_builtin_short_word(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("疯子助手二号", TEAM_MIRACLE)})
        self.assertEqual(harness.rebuild(), 1)
        output = harness.key_color("疯子助手二号 和 疯子")
        self.assertIn(colored("疯子助手二号", TEAM_MIRACLE), output)
        # 单独的「疯子」仍按内置外来者色，不被自定义长名字影响
        self.assertIn(colored("疯子", TEAM_OUTSIDER), output)
        self.assertNotIn(f'{colored("疯子", TEAM_OUTSIDER)}助手', output)

    def test_custom_name_shorter_than_builtin_is_dropped(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("小恶", TEAM_MINION)})
        self.assertEqual(harness.rebuild(), 0, "「小恶」是内置「小恶魔」的子串，必须让位")
        output = harness.key_color("小恶魔")
        # 内置表本身会给「小恶魔」「恶魔」套同色（视觉一致），这里只校验可见文字没变、
        # 也没有换成自定义的橙色。
        visible = re.sub(r"</?c( val=\"[0-9A-F]{6}\")?>", "", output)
        self.assertEqual(visible, "小恶魔")
        self.assertIn('val="FF0000"', output)
        self.assertNotIn('val="FF4500"', output)

    def test_custom_name_equal_to_builtin_keeps_builtin_color(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("疯子", TEAM_MINION)})
        self.assertEqual(harness.rebuild(), 0)
        output = harness.key_color("疯子")
        self.assertIn(colored("疯子", TEAM_OUTSIDER), output)
        self.assertNotIn(colored("疯子", TEAM_MINION), output)

    def test_longer_custom_name_comes_first(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("阿甲", TEAM_TOWN), 302: ("阿甲乙", TEAM_DEMON)})
        self.assertEqual(harness.rebuild(), 2)
        self.assertEqual([name for name, _ in harness.candidates()], ["阿甲乙", "阿甲"])
        output = harness.key_color("阿甲乙 和 阿甲")
        self.assertIn(colored("阿甲乙", TEAM_DEMON), output)
        self.assertIn(colored("阿甲", TEAM_TOWN), output)

    def test_duplicate_custom_names_keep_first_role_id(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({310: ("同名角色", TEAM_MINION), 301: ("同名角色", TEAM_DEMON)})
        self.assertEqual(harness.rebuild(), 1)
        self.assertEqual(harness.candidates(), [("同名角色", TEAM_DEMON)])

    def test_markup_like_names_are_skipped(self) -> None:
        # 完全由颜色标签字符集组成的名字（c / val / 十六进制）会在替换时命中标签本身，
        # 必须跳过；正常英文名（含标签字符集以外的字母）仍可上色。
        harness = KeywordHarness()
        harness.set_roles(
            {
                301: ("c", TEAM_MINION),
                302: ("val", TEAM_DEMON),
                303: ("Alice", TEAM_TOWN),
            }
        )
        self.assertEqual(harness.rebuild(), 1)
        self.assertEqual(harness.candidates(), [("Alice", TEAM_TOWN)])
        markup = '<c val="FF0000">X</c>'
        self.assertEqual(harness.key_color(markup), markup, "颜色标签不得被拆坏")
        self.assertIn(colored("Alice", TEAM_TOWN), harness.key_color("Alice"))


class CacheLifecycleTests(unittest.TestCase):
    def test_no_custom_roles_keeps_table_empty(self) -> None:
        harness = KeywordHarness()
        self.assertEqual(harness.rebuild(), 0)
        before = harness.key_color("镇民 和 疯子")
        self.assertEqual(harness.rebuild(), 0)
        self.assertEqual(harness.candidates(), [])
        self.assertEqual(harness.key_color("镇民 和 疯子"), before)
        self.assertEqual(harness.run("BOTC_KwCustomMark", "原样文本"), "原样文本")

    def test_repeated_load_does_not_append(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("重复甲", TEAM_TOWN), 302: ("重复乙", TEAM_MINION)})
        self.assertEqual(harness.rebuild(), 2)
        first = harness.candidates()
        self.assertEqual(harness.rebuild(), 2)
        self.assertEqual(harness.candidates(), first)
        self.assertEqual(harness.colors[TEAM_TOWN], "00BFFF")

    def test_rename_and_delete_reflect_after_rebuild(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("旧名字甲", TEAM_TOWN)})
        self.assertEqual(harness.rebuild(), 1)
        self.assertIn(colored("旧名字甲", TEAM_TOWN), harness.key_color("旧名字甲"))

        harness.set_roles({301: ("新名字乙", TEAM_TOWN)})
        self.assertEqual(harness.rebuild(), 1)
        self.assertNotIn(colored("旧名字甲", TEAM_TOWN), harness.key_color("旧名字甲"))
        self.assertIn(colored("新名字乙", TEAM_TOWN), harness.key_color("新名字乙"))

        harness.set_roles({301: ("", TEAM_TOWN)})
        self.assertEqual(harness.rebuild(), 0)
        self.assertEqual(harness.candidates(), [])

    def test_team_change_reflects_after_rebuild(self) -> None:
        harness = KeywordHarness()
        harness.set_roles({301: ("换色角色", TEAM_TOWN)})
        harness.rebuild()
        self.assertIn(colored("换色角色", TEAM_TOWN), harness.key_color("换色角色"))
        harness.set_roles({301: ("换色角色", TEAM_MINION)})
        harness.rebuild()
        self.assertIn(colored("换色角色", TEAM_MINION), harness.key_color("换色角色"))


class WiringTests(unittest.TestCase):
    """重建时机与渲染顺序的源码接线检查。"""

    def test_rebuild_is_wired_to_lifecycle_points(self) -> None:
        for name in LIFECYCLE_CALLS:
            body = function_body(name)
            self.assertIn(
                "BOTC_KwCustomRebuild();", body, f"{name}() 没有重建关键词候选"
            )

    def test_team_switch_rebuilds(self) -> None:
        # 编辑器里点类型按钮改阵营的那段分支
        marker = "g_roleTeam[g_cMgrSel] = tm;"
        start = _SCRIPT.index(marker)
        tail = _SCRIPT[start : start + 900]
        self.assertIn("BOTC_KwCustomRebuild();", tail)

    def test_key_color_marks_before_static_table_and_paints_after(self) -> None:
        body = function_body("BOTC_KeyColor")
        mark = body.index("BOTC_KwCustomMark(t)")
        sys_tag = body.index("BOTC_SysTagColor(t)")
        last_put = body.rindex("BOTC_PutWord(")
        paint = body.index("BOTC_KwCustomPaint(t)")
        self.assertLess(mark, sys_tag)
        self.assertLess(sys_tag, last_put)
        self.assertLess(last_put, paint)

    def test_fixed_builtin_words_match_static_table(self) -> None:
        role_names = set(builtin_names().values())
        static_words = {
            match.group(1)
            for match in re.finditer(
                r'BOTC_PutWord\(t, "([^"]*)", ', function_body("BOTC_KeyColor")
            )
        }
        tag_words = {
            match.group(1)
            for match in re.finditer(
                r'BOTC_PutWord\(t, "([^"]*)", ', function_body("BOTC_SysTagColor")
            )
        }
        expected = {word for word in static_words | tag_words if word not in role_names}
        fixed = {
            match.group(1)
            for match in re.finditer(
                r'BOTC_KwBuiltinAdd\(n, "([^"]*)"\)', function_body("BOTC_KwBuiltinCapture")
            )
        }
        self.assertEqual(fixed, expected)
        self.assertGreaterEqual(len(fixed), 25)


if __name__ == "__main__":
    unittest.main()
