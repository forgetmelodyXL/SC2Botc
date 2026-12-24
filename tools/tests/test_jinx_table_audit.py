"""相克表（g_jinx*）口径回归：补条目、去重、归属与面板取数。

背景（用户 2026-12-24 角色审计报告）：
    · wiki 角色页有、相克表里缺的 56 对：暴乱 15 / 戏子（改）21 / 梼杌 10 / 姑获鸟 8 / 公主 2；
      其中暴乱 × 戏子（改）两边都列了同一组互斥，表里只留一条，故实际新增 55 条。
    · 表里有、两侧角色页都没提的 5 条逐条核对后全部保留：
      异教领袖 × 理发师来自「相克规则」页「建议额外设立规则的组合」；
      入殓师 × 哈迪寂亚 / 小怪宝 / 痢蛭来自入殓师角色页相克小节且有代码依赖；
      酿酒师 × 涡流来自酿酒师角色页「特定角色互动」。
    · 155 / 156 是同一句「灯神 · 隐士 × 通用规则」的两版，合并成一条。

本文件锁三件事：
    1. 表结构与索引（条数 / 容量 / 逐条 A、B、owner、正文齐全 / 无重复对子 / 归属只在 153–155）；
    2. 本次补的每一对都在表里，且 155 合并后只剩一条通用规则、两句都在；
    3. 面板取数（BOTC_JinxShown / BOTC_JinxTitle / BOTC_JinxPageCount）与灯神开局播报
       不会漏、也不会重复播。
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
CAPACITY = 256
COUNT = 211


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明），保留字符串和注释。"""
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


def strip_comments_keep_strings(body: str) -> str:
    """去掉 // 与 /* */ 注释但保留字符串字面量（执行相克函数要用真实文案）。"""
    out = []
    i = 0
    in_string = False
    escaped = False
    while i < len(body):
        char = body[i]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and i + 1 < len(body) and body[i + 1] == "/":
            while i < len(body) and body[i] not in "\r\n":
                i += 1
            continue
        if char == "/" and i + 1 < len(body) and body[i + 1] == "*":
            i += 2
            while i + 1 < len(body) and not (body[i] == "*" and body[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(char)
        i += 1
    return "".join(out)


def load_table(text: str):
    """从源脚本读出相克表（A / B / owner / 三行正文）。"""
    count = int(re.search(r"g_jinxCount\s*=\s*(\d+);", text).group(1))
    a, b, owner, body = {}, {}, {}, {}
    for m in re.finditer(
        r"g_jinxA\[(\d+)\]\s*=\s*(-?\d+);\s*g_jinxB\[(\d+)\]\s*=\s*(-?\d+);"
        r"(?:\s*g_jinxOwner\[(\d+)\]\s*=\s*(-?\d+);)?",
        text,
    ):
        idx = int(m.group(1))
        a[idx] = int(m.group(2))
        b[idx] = int(m.group(4))
        if m.group(5) is not None:
            owner[idx] = int(m.group(6))
    for idx in range(count):
        parts = []
        for field in ("g_jinxText", "g_jinxText2", "g_jinxText3"):
            hit = re.search(r'%s\[%d\]\s*=\s*"([^"]*)"' % (field, idx), text)
            parts.append(hit.group(1) if hit else "")
        body[idx] = "".join(parts)
    return count, a, b, owner, body


class JinxTableStructureTests(unittest.TestCase):
    """表本身的完整性：条数、容量、逐条字段、重复与归属。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.count, cls.a, cls.b, cls.owner_raw, cls.body = load_table(cls.text)

    def test_count_matches_capacity_comment(self) -> None:
        self.assertEqual(COUNT, self.count)
        # 三个 int 表与三个 string 表必须同长，否则运行时越界。
        for name in ("g_jinxA", "g_jinxB", "g_jinxOwner", "g_jinxText", "g_jinxText2", "g_jinxText3"):
            self.assertRegex(self.text, rf"\[{CAPACITY}\]\s+{name};|string\[{CAPACITY}\] {name};")

    def test_every_row_has_fields(self) -> None:
        for idx in range(self.count):
            self.assertIn(idx, self.a, f"第 {idx} 条缺 g_jinxA")
            self.assertIn(idx, self.b, f"第 {idx} 条缺 g_jinxB")
            self.assertGreaterEqual(self.a[idx], 0, f"第 {idx} 条 A 非法")
            self.assertGreaterEqual(self.b[idx], -1, f"第 {idx} 条 B 非法")
            self.assertTrue(self.body[idx].strip(), f"第 {idx} 条正文为空")

    def test_owner_only_on_djinn_entries(self) -> None:
        for idx in range(self.count):
            owner = self.owner_raw.get(idx, -1)
            if 153 <= idx <= 155:
                self.assertEqual(176, owner, f"第 {idx} 条应归属灯神")
            else:
                self.assertEqual(-1, owner, f"第 {idx} 条不应有归属")

    def test_no_duplicate_pairs(self) -> None:
        seen = {}
        for idx in range(self.count):
            key = tuple(sorted((self.a[idx], self.b[idx]))) if self.b[idx] >= 0 else (self.a[idx], -1)
            self.assertNotIn(key, seen, f"第 {idx} 条与第 {seen.get(key)} 条重复：{key}")
            seen[key] = idx

    def test_hermit_general_rule_merged(self) -> None:
        general = [i for i in range(self.count) if self.a[i] == 174 and self.b[i] == -1]
        self.assertEqual([155], general, "灯神 · 隐士 × 通用规则 只应保留一条")
        body = self.body[155]
        self.assertIn("从镇民转变为恶魔，或者反过来", body)
        self.assertIn("阵营发生了变化", body)


class JinxCoverageTests(unittest.TestCase):
    """本次补齐的每一对都必须在表里（wiki 有、表里缺 29 对口径的硬回归）。"""

    REQUIRED = {
        181: [25, 80, 22, 26, 12, 7, 8, 59, 11, 104, 131, 83, 161, 170, 169],
        169: [18, 64, 75, 180, 150, 181, 94, 127, 44, 43, 133, 67, 99, 102, 83, 38, 104, 92, 82, 152, 162],
        167: [19, 64, 42, 140, 93, 120, 67, 78, 49, 62],
        168: [25, 42, 64, 99, 93, 141, 150, 180, 84],
        179: [74, 87],
    }

    @classmethod
    def setUpClass(cls) -> None:
        text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.count, cls.a, cls.b, cls.owner_raw, cls.body = load_table(text)
        cls.pairs = {
            tuple(sorted((cls.a[i], cls.b[i]))) if cls.b[i] >= 0 else (cls.a[i], -1)
            for i in range(cls.count)
        }

    def test_all_audited_pairs_present(self) -> None:
        missing = []
        for role, partners in self.REQUIRED.items():
            for other in partners:
                if tuple(sorted((role, other))) not in self.pairs:
                    missing.append((role, other))
        self.assertEqual([], missing, f"相克表仍缺：{missing}")

    def test_unimplemented_roles_left_out(self) -> None:
        # 原版戏子 / 打更人 / 巡察 还没进 g_roleName，不建条目也不留空壳。
        name_block = self.text_names()
        for name in ("原版戏子", "打更人", "巡察"):
            self.assertNotIn(name, name_block, f"{name} 仍未接入，不该出现在角色名表里")
        rows = [i for i in range(self.count) if "未实现" in self.body[i]]
        self.assertEqual([], rows, "相克正文不应再保留「角色未实现」占位条目")

    @classmethod
    def text_names(cls) -> str:
        text = SCRIPT.read_bytes().decode("utf-8-sig")
        return "\n".join(re.findall(r'g_roleName\[\d+\]\s*=\s*"([^"]*)"', text))


class _JinxScope:
    """给面板取数函数提供最小全局状态。"""

    def __init__(self, in_play=(), on_board=(), legacy=(), teams=None) -> None:
        count, a, b, owner_raw, body_raw = load_table(SCRIPT.read_bytes().decode("utf-8-sig"))
        self.count = count
        self.a = a
        self.b = b
        self.owner = {i: owner_raw.get(i, -1) for i in range(count)}
        self.body = body_raw
        self.in_play = set(in_play)
        self.on_board = set(on_board)
        self.legacy = set(legacy)
        self.teams = dict(teams or {})
        self.names = {}
        for m in re.finditer(r'g_roleName\[(\d+)\]\s*=\s*"([^"]*)"', SCRIPT.read_bytes().decode("utf-8-sig")):
            self.names[int(m.group(1))] = m.group(2)

    def scope(self):
        return {
            "g_jinxCount": self.count,
            "g_jinxA": Array(CAPACITY, "g_jinxA"),
            "g_jinxB": Array(CAPACITY, "g_jinxB"),
            "g_jinxOwner": Array(CAPACITY, "g_jinxOwner"),
            "g_roleName": Array(1001, "g_roleName"),
            "g_legacyOn": Array(1001, "g_legacyOn"),
        }

    def table_scope(self):
        scope = self.scope()
        for i in range(self.count):
            scope["g_jinxA"].set(i, self.a[i])
            scope["g_jinxB"].set(i, self.b[i])
            scope["g_jinxOwner"].set(i, self.owner[i])
        for r, name in self.names.items():
            scope["g_roleName"].set(r, name)
        for r in self.legacy:
            scope["g_legacyOn"].set(r, True)
        return scope

    def funcs(self):
        return {
            "BOTC_RoleInPlay": lambda r: r in self.in_play,
            "BOTC_RoleOnBoard": lambda r: r in self.on_board,
            "BOTC_RoleTeam": lambda r: self.teams.get(r, 0),
        }


class JinxPanelTests(unittest.TestCase):
    """面板取数层：BOTC_JinxShown / BOTC_JinxTitle / BOTC_JinxPageCount。"""

    @classmethod
    def setUpClass(cls) -> None:
        text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(text)

        def body(name: str) -> str:
            return strip_comments_keep_strings(function_body(text, cls.clean, name))

        cls.shown_body = body("BOTC_JinxShown")
        cls.role_shown_body = body("BOTC_JinxRoleShown")
        cls.title_body = body("BOTC_JinxTitle")
        cls.page_body = body("BOTC_JinxPageCount")

    def harness(self, in_play=(), on_board=(), legacy=(), teams=None):
        s = _JinxScope(in_play=in_play, on_board=on_board, legacy=legacy, teams=teams)
        funcs = s.funcs()
        funcs["BOTC_JinxRoleShown"] = lambda r: run_function_body(
            self.role_shown_body, s.table_scope(), funcs, params=["r"], args=[r]
        )
        funcs["BOTC_JinxShown"] = lambda i: run_function_body(
            self.shown_body, s.table_scope(), funcs, params=["i"], args=[i]
        )
        return s, funcs

    def shown(self, s, funcs, i: int) -> bool:
        return bool(run_function_body(self.shown_body, s.table_scope(), funcs, params=["i"], args=[i]))

    def title(self, s, funcs, i: int) -> str:
        return run_function_body(self.title_body, s.table_scope(), funcs, params=["i"], args=[i])

    def pages(self, s, funcs) -> int:
        return run_function_body(self.page_body, s.table_scope(), funcs, params=["p"], args=[2])

    def test_new_rows_visible_when_both_roles_in_play(self) -> None:
        s, funcs = self.harness(in_play=(181, 25))
        row = self.table_index(s, 181, 25)
        self.assertEqual(156, row)                       # 暴乱 × 驱魔人
        self.assertTrue(self.shown(s, funcs, row))

    def test_new_rows_hidden_when_partner_absent(self) -> None:
        s, funcs = self.harness(in_play=(181,))
        self.assertFalse(self.shown(s, funcs, self.table_index(s, 181, 25)))

    def test_owner_entry_needs_djinn_and_hermit(self) -> None:
        # 灯神是传奇（team 4）：显隐只看 g_legacyOn[176]。
        s, funcs = self.harness(in_play=(174,), legacy=(176,), teams={176: 4})
        self.assertTrue(self.shown(s, funcs, 155))
        s2, funcs2 = self.harness(in_play=(174,), teams={176: 4})
        self.assertFalse(self.shown(s2, funcs2, 155))
        s3, funcs3 = self.harness(in_play=(), legacy=(176,), teams={176: 4})
        self.assertFalse(self.shown(s3, funcs3, 155))

    def test_titles_use_pair_and_djinn_prefix(self) -> None:
        s, funcs = self.harness(in_play=(181, 25, 174), legacy=(176,), teams={176: 4})
        self.assertEqual("暴乱 × 驱魔人", self.title(s, funcs, self.table_index(s, 181, 25)))
        self.assertEqual("灯神 · 隐士 × 通用规则", self.title(s, funcs, 155))

    def test_page_count_groups_six_rows(self) -> None:
        s, funcs = self.harness(in_play=(181, 25, 80, 22, 26, 12, 7, 8))
        shown = sum(1 for i in range(s.count) if self.shown(s, funcs, i))
        self.assertEqual(7, shown)
        self.assertEqual(2, self.pages(s, funcs))
        s2, funcs2 = self.harness(in_play=())
        self.assertEqual(1, self.pages(s2, funcs2))

    def test_djinn_broadcast_has_no_duplicate(self) -> None:
        """开局播报：灯神名下只播 3 条，标题与正文都不重复（合并 155/156 的回归点）。"""
        s, funcs = self.harness(in_play=(174, 14, 38), legacy=(176,), teams={176: 4})
        played = []
        for i in range(s.count):
            if s.owner[i] != 176:
                continue
            if not self.shown(s, funcs, i):
                continue
            played.append((self.title(s, funcs, i), s.body[i]))
        self.assertEqual(3, len(played), played)
        self.assertEqual(len(played), len(set(played)), "灯神开局播报出现重复条目")
        self.assertEqual(
            ["灯神 · 隐士 × 酒鬼", "灯神 · 隐士 × 疯子", "灯神 · 隐士 × 通用规则"],
            [title for title, _ in played],
        )

    @staticmethod
    def table_index(s, a: int, b: int) -> int:
        key = tuple(sorted((a, b)))
        for i in range(s.count):
            if s.b[i] >= 0 and tuple(sorted((s.a[i], s.b[i]))) == key:
                return i
        raise AssertionError(f"表里没有 {a} × {b}")


class JinxRenderWiringTests(unittest.TestCase):
    """渲染与播报都按 g_jinxCount + BOTC_JinxShown 取数，不再写死旧条数。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")

    def test_render_and_broadcast_loop_bounds(self) -> None:
        join = self.text.replace("\r\n", "\n")
        render = join[join.index("void BOTC_JinxRender (int p) {"):]
        render = render[: render.index("\nvoid BOTC_LegacyRender")]
        self.assertIn("for (i = 0; i < g_jinxCount; i += 1)", render)
        self.assertIn("if (!BOTC_JinxShown(i))", render)
        self.assertNotIn("i < 157", join)
        self.assertNotIn("i < 160", join[join.index("g_jinxCount ="): join.index("g_jinxCount =") + 200])

    def test_broadcast_requires_owner_and_shown(self) -> None:
        join = self.text.replace("\r\n", "\n")
        start = join.index("if (g_legacyOn[176]) {")
        block = join[start: start + 900]
        self.assertIn("g_jinxOwner[i] != 176", block)
        self.assertIn("!BOTC_JinxShown(i)", block)
        self.assertIn("body == \"\"", block)


if __name__ == "__main__":
    unittest.main()
