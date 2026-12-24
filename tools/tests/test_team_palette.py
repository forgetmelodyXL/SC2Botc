"""阵营配色单一真源与上色调用守卫（用户 2026-12-24）。

六类阵营色只在 scripts/BOTC.galaxy 的调色板常量区定义一次，下面这些位置一律从它取色：
  BOTC_RoleTeamColor（界面主色）/ BOTC_RoleHtml（聊天 <c val>）/ BOTC_KeyColor（关键词表）/
  BOTC_BoardInfoRender（板面信息行）/ 阵营分类标题。

g_tipLine 是静态 string 表，色号写死在字符串里、无法参数化，所以由本测试锁定：
  · 只允许调色板色号，或已登记的固定关键词色 / 正文强调色；
  · 角色名和阵营关键词的颜色必须与角色阵营一致。
历史遗留的 20 个邪恶角色名曾在部分详情页正文里被写成天蓝（爪牙 / 恶魔本该橙 / 红），
现已按阵营色修正，名单留在 FIXED_TIPLINE_BLUE_EVIL_ROLES 里逐条断言必须为所属阵营色；
新增的错色、新色号都会让测试失败。
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"

TEAM_TOWN = 0
TEAM_OUTSIDER = 1
TEAM_MINION = 2
TEAM_DEMON = 3
TEAM_LEGEND = 4
TEAM_MIRACLE = 5

# 调色板常量名 → 阵营下标
PALETTE_CONSTS = {
    "c_teamRgbTown": TEAM_TOWN,
    "c_teamRgbOutsider": TEAM_OUTSIDER,
    "c_teamRgbMinion": TEAM_MINION,
    "c_teamRgbDemon": TEAM_DEMON,
    "c_teamRgbLegend": TEAM_LEGEND,
    "c_teamRgbMiracle": TEAM_MIRACLE,
}

# 关键词上色表里与阵营无关的固定用色（中毒 / 善良 / 邪恶 / 处决 / 复活 / 疯狂 …）
KEYWORD_ONLY_COLORS = {
    (128, 0, 128): "中毒 / 醉酒",
    (30, 144, 255): "善良",
    (139, 0, 0): "邪恶",
    (128, 0, 0): "处决",
    (124, 252, 0): "复活 / 起死回生",
    (255, 0, 255): "疯狂",
    (0, 206, 209): "角色变化",
    (255, 140, 0): "信息错误",
    (120, 255, 120): "保存成功",
}

TEAM_WORDS = {
    "镇民": TEAM_TOWN,
    "外来者": TEAM_OUTSIDER,
    "爪牙": TEAM_MINION,
    "恶魔": TEAM_DEMON,
}

# g_tipLine 静态正文里允许出现的非阵营色号（关键词色 + 正文强调色 EB4646）
TIPLINE_EXTRA_HEX = {"800080", "1E90FF", "8B0000", "EB4646"}

# 已修正的历史错色：这 20 个邪恶角色名原来在部分详情页正文里被写成天蓝，
# 现在必须与所属阵营色一致（爪牙 #FF4500 / 恶魔 #FF0000），不再作为例外放过。
FIXED_TIPLINE_BLUE_EVIL_ROLES = {
    "主谋",
    "亡骨魔",
    "僵怖",
    "刺客",
    "女巫",
    "小怪宝",
    "投毒者",
    "教父",
    "方古",
    "普卡",
    "沙巴洛斯",
    "洗脑师",
    "涡流",
    "男爵",
    "红唇女郎",
    "诺-达鲺",
    "镜像双子",
    "间谍",
    "魔鬼代言人",
    "麻脸巫婆",
}

TEAM_COLOR_CALL = re.compile(r"BOTC_TeamColor\((\d)\)")
COLOR_CALL = re.compile(r"(?<![A-Za-z_])Color\((\d+)\s*,\s*(\d+)\s*,\s*(\d+)\)")


def load_script() -> str:
    return SCRIPT_PATH.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def function_body(script: str, signature: str) -> str:
    start = script.index(signature)
    depth = 0
    index = start + len(signature) - 1
    while index < len(script):
        char = script[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return script[start : index + 1]
        index += 1
    raise AssertionError(f"函数没有结束：{signature}")


def palette(script: str) -> dict[int, tuple[int, int, int]]:
    """const 调色板 → {阵营: (r, g, b)}。"""
    found = {
        match.group(1): int(match.group(2), 16)
        for match in re.finditer(
            r"const int (c_teamRgb\w+)\s*=\s*0x([0-9A-Fa-f]{6});", script
        )
    }
    assert set(found) == set(PALETTE_CONSTS), f"调色板常量不是六类阵营色：{found}"
    colors: dict[int, tuple[int, int, int]] = {}
    for name, team in PALETTE_CONSTS.items():
        value = found[name]
        colors[team] = ((value // 65536) % 256, ((value // 256) % 256), value % 256)
    return colors


def role_teams(script: str) -> dict[str, int]:
    """角色名 → 阵营（按 g_roleName / g_roleTeam 初始化表解析，含 for 循环批量赋值）。"""
    names = {
        int(match.group(1)): match.group(2)
        for match in re.finditer(r'g_roleName\[(\d+)\]\s*=\s*"([^"]*)"', script)
    }
    teams = {
        int(match.group(1)): int(match.group(2))
        for match in re.finditer(r"g_roleTeam\[(\d+)\]\s*=\s*(-?\d+)\s*;", script)
    }
    for match in re.finditer(
        r"for\s*\(\s*i\s*=\s*(\d+)\s*;\s*i\s*<=\s*(\d+)\s*;\s*i\s*\+=\s*1\s*\)\s*\{\n\s*"
        r"g_roleTeam\[i\]\s*=\s*(-?\d+)\s*;",
        script,
    ):
        for index in range(int(match.group(1)), int(match.group(2)) + 1):
            teams[index] = int(match.group(3))
    missing = [names[index] for index in names if index not in teams]
    assert not missing, f"角色缺少阵营：{missing}"
    return {names[index]: teams[index] for index in names}


def to_hex(rgb: tuple[int, int, int]) -> str:
    return "%02X%02X%02X" % rgb


def parse_color(expr: str, colors: dict[int, tuple[int, int, int]]):
    """解析 BOTC_TeamColor(n) / Color(r, g, b)；其它表达式返回 None。"""
    team = TEAM_COLOR_CALL.fullmatch(expr.strip())
    if team:
        return colors[int(team.group(1))]
    literal = COLOR_CALL.fullmatch(expr.strip())
    if literal:
        return (int(literal.group(1)), int(literal.group(2)), int(literal.group(3)))
    return None


class PaletteSingleSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.colors = palette(cls.script)

    def test_palette_keeps_agreed_colors(self) -> None:
        self.assertEqual(self.colors[TEAM_TOWN], (0, 191, 255))
        self.assertEqual(self.colors[TEAM_OUTSIDER], (0, 191, 255))
        self.assertEqual(self.colors[TEAM_MINION], (255, 69, 0))
        self.assertEqual(self.colors[TEAM_DEMON], (255, 0, 0))
        self.assertEqual(self.colors[TEAM_LEGEND], (255, 215, 0))
        self.assertEqual(self.colors[TEAM_MIRACLE], (255, 215, 0))
        # 外来者与镇民同色、奇遇与传奇同色是有意统一，不新增颜色
        self.assertEqual(self.colors[TEAM_OUTSIDER], self.colors[TEAM_TOWN])
        self.assertEqual(self.colors[TEAM_MIRACLE], self.colors[TEAM_LEGEND])

    def test_palette_is_the_only_definition(self) -> None:
        block = self.script[
            self.script.index("// 【阵营配色 · 单一真源】") :
            self.script.index("int BOTC_TeamRgb (int team) {")
        ]
        self.assertEqual(len(re.findall(r"const int c_teamRgb", block)), 6)
        self.assertEqual(len(re.findall(r"0x[0-9A-Fa-f]{6}", block)), 6)
        # 六个常量都要在取色函数里用到，避免留下没人读的孤儿色号
        body = function_body(self.script, "int BOTC_TeamRgb (int team) {")
        for name in PALETTE_CONSTS:
            self.assertIn(f"return {name};", body)

    def test_role_team_color_reads_palette(self) -> None:
        body = function_body(self.script, "color BOTC_RoleTeamColor (int r) {")
        self.assertIn("return BOTC_TeamColor(g_roleTeam[r]);", body)
        self.assertIsNone(COLOR_CALL.search(body))
        self.assertIsNone(re.search(r'"[0-9A-F]{6}"', body))

    def test_role_html_reads_palette_hex(self) -> None:
        body = function_body(self.script, "string BOTC_RoleHtml (int r) {")
        self.assertIn("BOTC_TeamHex(g_roleTeam[r])", body)
        self.assertIsNone(COLOR_CALL.search(body))
        for hex_value in {"00BFFF", "FF4500", "FF0000", "FFD700"}:
            self.assertNotIn(f'"{hex_value}"', body)

    def test_board_info_reads_palette(self) -> None:
        body = function_body(self.script, "void BOTC_BoardInfoRender () {")
        self.assertIsNone(COLOR_CALL.search(body))
        for team in (TEAM_TOWN, TEAM_OUTSIDER, TEAM_MINION, TEAM_DEMON):
            self.assertIn(f"BOTC_TeamColor({team})", body)
        for stale in ("70, 120, 255", "130, 205, 255", "255, 150, 40", "235, 60, 60"):
            self.assertNotIn(stale, body)

    def test_category_titles_not_take_category_as_role_index(self) -> None:
        # 分类下标当角色索引传，会把「爪牙 / 恶魔 / 传奇」标题染成天蓝
        self.assertNotIn("BOTC_RoleTeamColor(t)", self.script)
        self.assertNotIn("BOTC_RoleTeamColor(0)", self.script)
        self.assertNotIn("BOTC_RoleTeamColor(cat)", self.script)
        self.assertNotIn("BOTC_RoleTeamColor(i)", self.script)
        for heading in ("善良阵营·镇民", "善良阵营·外来者", "邪恶阵营·爪牙", "邪恶阵营·恶魔"):
            for match in re.finditer(
                r'TextWithColor\(StringToText\("' + heading + r'"\), ([^)]*\))\)',
                self.script,
            ):
                self.assertRegex(match.group(1), r"^BOTC_TeamColor\((\d|t)\)$")

    def test_custom_role_group_titles_use_palette(self) -> None:
        body = function_body(self.script, "void BOTC_CustomRender () {")
        self.assertIn(
            "TextWithColor(StringToText(BOTC_CUIRoleCatName(i)), BOTC_TeamColor(i))",
            body,
        )


class KeyColorTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.colors = palette(cls.script)
        cls.roles = role_teams(cls.script)
        cls.body = function_body(cls.script, "text BOTC_KeyColor (text t) {")
        cls.rows = [
            (match.group(1), match.group(2))
            for match in re.finditer(
                r'BOTC_PutWord\(t, "([^"]*)", '
                r"(BOTC_TeamColor\(\d\)|Color\(\d+\s*,\s*\d+\s*,\s*\d+\))\);",
                cls.body,
            )
        ]

    def test_rows_parsed(self) -> None:
        self.assertGreater(len(self.rows), 190)

    def test_no_raw_team_color_literals(self) -> None:
        palette_rgbs = set(self.colors.values())
        wrong = [
            match.group(0)
            for match in COLOR_CALL.finditer(self.body)
            if (int(match.group(1)), int(match.group(2)), int(match.group(3))) in palette_rgbs
        ]
        self.assertEqual(wrong, [])
        self.assertIsNone(re.search(r'"[0-9A-Fa-f]{6}"', self.body))

    def test_role_and_team_words_match_alignment(self) -> None:
        wrong = []
        for word, expr in self.rows:
            rgb = parse_color(expr, self.colors)
            expected_team = self.roles.get(word, TEAM_WORDS.get(word))
            if expected_team is None or rgb is None:
                continue
            if rgb != self.colors[expected_team]:
                wrong.append((word, to_hex(rgb), to_hex(self.colors[expected_team])))
        self.assertEqual(wrong, [])

    def test_non_role_keywords_use_registered_colors(self) -> None:
        palette_rgbs = set(self.colors.values())
        wrong = []
        for word, expr in self.rows:
            if word in self.roles or word in TEAM_WORDS:
                continue
            rgb = parse_color(expr, self.colors)
            if rgb is None or rgb in palette_rgbs or rgb in KEYWORD_ONLY_COLORS:
                continue
            wrong.append((word, to_hex(rgb)))
        self.assertEqual(wrong, [])

    def test_no_duplicate_word_with_different_color(self) -> None:
        seen: dict[str, set[str]] = {}
        for word, expr in self.rows:
            seen.setdefault(word, set()).add(expr)
        self.assertEqual(
            {word: values for word, values in seen.items() if len(values) > 1}, {}
        )

    def test_short_word_never_shadows_longer_role_name(self) -> None:
        # 先长后短：短词先替换会把长角色名切坏（「疯子」会吃掉「疯子助手」）
        conflicts = []
        for index, (short, short_expr) in enumerate(self.rows):
            for long, long_expr in self.rows[index + 1 :]:
                if short != long and short in long and short_expr != long_expr:
                    conflicts.append((short, long))
        self.assertEqual(conflicts, [])

    def test_newly_registered_roles_are_gold(self) -> None:
        expected = {"邪恶茶会": 173, "疯子助手": 175, "骗人精": 182, "小提琴手": 183}
        by_word = dict(self.rows)
        for word, index in expected.items():
            self.assertEqual(self.roles.get(word), 4 if index in (182, 183) else 5)
            self.assertIn(word, by_word, f"{index} {word} 未登记关键词颜色")
            self.assertEqual(
                parse_color(by_word[word], self.colors),
                self.colors[self.roles[word]],
                f"{index} {word} 应按所属阵营上色",
            )


class AbilityTipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.colors = palette(cls.script)
        cls.roles = role_teams(cls.script)
        cls.lines = [
            line
            for line in cls.script.split("\n")
            if re.match(r"\s*g_tipAbility\[\d+\]\s*=", line)
        ]

    def test_no_raw_team_color_literals(self) -> None:
        wrong = []
        for line in self.lines:
            for match in COLOR_CALL.finditer(line):
                rgb = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
                if rgb in set(self.colors.values()):
                    wrong.append(match.group(0))
        self.assertEqual(wrong, [])

    def test_colored_words_match_alignment(self) -> None:
        wrong = []
        for line in self.lines:
            for match in re.finditer(
                r'TextWithColor\(StringToText\("([^"]*)"\), '
                r"(BOTC_TeamColor\(\d\)|Color\(\d+\s*,\s*\d+\s*,\s*\d+\))\)",
                line,
            ):
                word = match.group(1)
                rgb = parse_color(match.group(2), self.colors)
                expected_team = self.roles.get(word, TEAM_WORDS.get(word))
                if expected_team is not None:
                    if rgb != self.colors[expected_team]:
                        wrong.append((word, to_hex(rgb)))
                elif rgb not in KEYWORD_ONLY_COLORS and rgb not in set(self.colors.values()):
                    wrong.append((word, to_hex(rgb)))
        self.assertEqual(wrong, [])


class StaticTipLineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = load_script()
        cls.colors = palette(cls.script)
        cls.roles = role_teams(cls.script)
        cls.hexes = {to_hex(rgb) for rgb in cls.colors.values()}
        cls.pairs = []
        for line in cls.script.split("\n"):
            if not re.match(r"\s*g_tipLine\[\d+\]\s*=", line):
                continue
            for match in re.finditer(r'<c val=\\?"([0-9A-Fa-f]{6})\\?">([^<]*)</c>', line):
                cls.pairs.append((match.group(2), match.group(1).upper()))

    def test_only_palette_or_registered_colors(self) -> None:
        allowed = self.hexes | TIPLINE_EXTRA_HEX
        unknown = sorted({(word, hex_value) for word, hex_value in self.pairs if hex_value not in allowed})
        self.assertEqual(unknown, [])

    def test_role_and_team_words_match_alignment(self) -> None:
        wrong = []
        for word, hex_value in self.pairs:
            expected_team = self.roles.get(word, TEAM_WORDS.get(word))
            if expected_team is None:
                continue
            if hex_value != to_hex(self.colors[expected_team]):
                wrong.append((word, hex_value))
        self.assertEqual(wrong, [])

    def test_formerly_blue_evil_roles_use_team_color(self) -> None:
        # 这 20 个邪恶角色名曾在详情页正文里写成天蓝，现在逐条断言取所属阵营色
        used: dict[str, set[str]] = {}
        for word, hex_value in self.pairs:
            if word in FIXED_TIPLINE_BLUE_EVIL_ROLES:
                used.setdefault(word, set()).add(hex_value)
        self.assertEqual(FIXED_TIPLINE_BLUE_EVIL_ROLES - set(used), set(), "正文缺少这些角色名")
        self.assertEqual(FIXED_TIPLINE_BLUE_EVIL_ROLES - set(self.roles), set(), "角色表缺少这些角色")
        wrong = {
            word: sorted(hexes)
            for word, hexes in used.items()
            if hexes != {to_hex(self.colors[self.roles[word]])}
        }
        self.assertEqual(wrong, {})

    def test_palette_colors_still_present(self) -> None:
        used = {hex_value for _, hex_value in self.pairs}
        self.assertTrue(self.hexes <= used, f"详情文案缺少阵营色：{self.hexes - used}")


if __name__ == "__main__":
    unittest.main()
