"""自定义剧本文本分享码（2026-12-20）单测。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite），
不另抄一份算法：

* ``BOTC_ShareDecode``：字符集、B7 前缀、版本、长度、数量、校验和、角色 ID 列表；
* ``BOTC_ShareCheck``：角色存在、传奇 / 奇遇 / 隐藏占位拒绝、去重、分类上限、恶魔；
* ``BOTC_ShareBuild``：导出编码（与解析共用 31 进制 + 校验和）；
* ``BOTC_ShareExportCheck``：导出侧的整份拒绝（自定义 / 传奇奇遇 / 数量 / 恶魔）。

覆盖要求：合法码、坏校验和、非法字符、超长、未知角色、含排除角色。
剧本名不进码；导入失败不留下半份数据（``g_shareParsedN`` 必须回到 0）。
"""

from __future__ import annotations

import re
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
from galaxy_lite import Array, Interpreter, Parser, tokenize  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
SOURCE = SCRIPT.read_text(encoding="utf-8-sig")
MASKED = mask_galaxy_comments_and_strings(SOURCE)

# 角色表桩：只覆盖用例需要的角色，模拟 g_roleTeam / g_roleName / BOTC_CustomRoleVisible。
#   0..13 镇民（凑满 14 个上限）、14..19 外来者、20..25 爪牙、26..31 恶魔，
#   173 / 175 奇遇（team 5），176..178 传奇（team 4），143..146 全员追忆占位（隐藏）。
TOWNSFOLK = list(range(0, 14))
OUTSIDERS = list(range(14, 20))
MINIONS = list(range(20, 26))
DEMONS = list(range(26, 30))
ROLE_TEAM = {}
for _r in TOWNSFOLK:
    ROLE_TEAM[_r] = 0
for _r in OUTSIDERS:
    ROLE_TEAM[_r] = 1
for _r in MINIONS:
    ROLE_TEAM[_r] = 2
for _r in DEMONS:
    ROLE_TEAM[_r] = 3
ROLE_TEAM[25] = 2                       # 第 6 个爪牙
ROLE_TEAM[30] = 3                       # 第 6 个恶魔
for _r in range(31, 40):                # 只用于凑满 40 个角色的长度用例
    ROLE_TEAM[_r] = 0
ROLE_TEAM[143] = 0                      # 失忆的镇民（占位，隐藏）
ROLE_TEAM[144] = 1
ROLE_TEAM[145] = 2
ROLE_TEAM[146] = 3
ROLE_TEAM[173] = 5                      # 邪恶茶会（奇遇）
ROLE_TEAM[175] = 5                      # 疯子助手（奇遇）
ROLE_TEAM[176] = 4                      # 灯神（传奇）
ROLE_TEAM[177] = 4
ROLE_TEAM[178] = 4
ROLE_TEAM[301] = 2                      # 玩家自定义角色
ROLE_TEAM[400] = 0
HIDDEN = {143, 144, 145, 146}
UNKNOWN = 200                           # 未分配 ID：g_roleName 为空

# 用户 2026-12-22 提供的实机导出码：28 个内置角色，角色 ID 与阵营按脚本角色表核对，
# 校验和是 2026-12-20 首版（StringFind 1 基下标未减 1）算出来的旧格式。
REAL_CODE = "B7A2X22232425262728292A2F2G2J2K2M2N2P2Q2R2S2T3E3G6F6H7E7N7T7V8W"
REAL_CODE_ROLES = [
    0, 1, 2, 3, 4, 5, 6, 7, 8,
    13, 14, 16, 17, 18, 19, 20, 21,
    22, 23, 24, 43, 45,
    137, 139, 167, 174, 179, 181,
]
REAL_CODE_TEAMS = {
    0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0,
    13: 1, 14: 1, 16: 1, 22: 0, 23: 0, 24: 0,
    17: 2, 18: 2, 19: 2, 20: 2,
    21: 3, 43: 3, 45: 3,
    137: 1, 139: 2, 167: 3, 174: 1, 179: 0, 181: 3,
}


def _const(name: str) -> int:
    match = re.search(rf"const\s+int\s+{name}\s*=\s*(-?\d+)\s*;", SOURCE)
    if match is None:
        raise AssertionError(f"脚本里找不到常量 {name}")
    return int(match.group(1))


ALPHABET = re.search(r'const\s+string\s+c_shareChars\s*=\s*"([^"]+)"', SOURCE).group(1)
CONSTANTS = {
    "c_shareChars": ALPHABET,
    "c_shareVer": _const("c_shareVer"),
    "c_shareMarkB": _const("c_shareMarkB"),
    "c_shareMark7": _const("c_shareMark7"),
    "c_shareMin": _const("c_shareMin"),
    "c_shareMax": _const("c_shareMax"),
    "c_shareMaxLen": _const("c_shareMaxLen"),
    "c_shareOk": _const("c_shareOk"),
    "c_shareErrEmpty": _const("c_shareErrEmpty"),
    "c_shareErrLong": _const("c_shareErrLong"),
    "c_shareErrShort": _const("c_shareErrShort"),
    "c_shareErrPrefix": _const("c_shareErrPrefix"),
    "c_shareErrVer": _const("c_shareErrVer"),
    "c_shareErrChar": _const("c_shareErrChar"),
    "c_shareErrSum": _const("c_shareErrSum"),
    "c_shareErrCount": _const("c_shareErrCount"),
    "c_shareErrLen": _const("c_shareErrLen"),
    "c_shareErrCustom": _const("c_shareErrCustom"),
    "c_shareErrLegend": _const("c_shareErrLegend"),
    "c_shareErrNaN": _const("c_shareErrNaN"),
    "c_shareErrDup": _const("c_shareErrDup"),
    "c_shareErrCap": _const("c_shareErrCap"),
    "c_shareErrDemon": _const("c_shareErrDemon"),
    "c_shareErrFew": _const("c_shareErrFew"),
    "c_shareErrHidden": _const("c_shareErrHidden"),
    "c_roleIdMax": _const("c_roleIdMax"),
    "c_roleBuiltinMax": _const("c_roleBuiltinMax"),
    "c_roleCustomMin": _const("c_roleCustomMin"),
}


def function_body(name: str) -> str:
    """取函数体（已去掉注释和字符串，供片段解释器执行）。"""
    clean = MASKED
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def compile_body(name: str) -> list[tuple]:
    """解析一次，后续每个用例复用同一份 AST（避免反复 tokenize）。"""
    return Parser(tokenize(function_body(name))).parse_program()


def run_ast(ast: list[tuple], scope: dict, funcs: dict):
    return Interpreter(scope, funcs).run(ast)


def _string_length(s: str) -> int:
    return len(s)


def _string_sub(s: str, start: int, end: int) -> str:
    return s[start - 1 : end]


def _string_find(s: str, needle: str, _case: int) -> int:
    """按本图运行时语义：首字符下标为 1，找不到返回 -1（用户 2026-12-22 实机确认）。"""
    index = s.find(needle)
    return -1 if index < 0 else index + 1


def _string_compare(a: str, b: str, _case: int) -> int:
    return 0 if a == b else (1 if a > b else -1)


STRING_FUNCS = {
    "StringLength": _string_length,
    "StringSub": _string_sub,
    "StringFind": _string_find,
    "StringCompare": _string_compare,
}


class ShareCodeBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.decode_ast = compile_body("BOTC_ShareDecode")
        cls.check_ast = compile_body("BOTC_ShareCheck")
        cls.build_ast = compile_body("BOTC_ShareBuild")
        cls.export_ast = compile_body("BOTC_ShareExportCheck")
        cls.legend_ast = compile_body("BOTC_ShareLegendCount")
        cls.char_ast = compile_body("BOTC_ShareCharIndex")

    # ── 作用域 / 桩 ────────────────────────────────────────────────
    def scope(self, selected=(), visible=None, named=None, teams=None) -> dict:
        scope = dict(CONSTANTS)
        scope["g_shareParsed"] = Array(int(CONSTANTS["c_shareMax"]), "g_shareParsed")
        scope["g_shareParsedN"] = 0
        scope["g_csel"] = Array(int(CONSTANTS["c_roleIdMax"]) + 1, "g_csel")
        for role in selected:
            scope["g_csel"].set(role, True)
        hidden = HIDDEN if visible is None else visible
        table = ROLE_TEAM if teams is None else teams
        names = set(table) if named is None else named
        scope["_visible"] = hidden
        scope["_names"] = names
        scope["_teams"] = table
        return scope

    def funcs(self, scope: dict) -> dict:
        funcs = dict(STRING_FUNCS)
        char_ast = self.char_ast

        def char_index(ch):
            local = dict(scope)
            local["ch"] = ch
            return run_ast(char_ast, local, funcs)

        def team(role):
            return scope["_teams"].get(role, -1)

        def visible(role):
            return role not in scope["_visible"]

        def name_ok(role):
            return role in scope["_names"]

        def cap(cat):
            return 14 if cat == 0 else 6

        funcs["BOTC_ShareCharIndex"] = char_index
        funcs["BOTC_RoleTeam"] = team
        funcs["BOTC_CustomRoleVisible"] = visible
        funcs["BOTC_ShareRoleNameOk"] = name_ok
        funcs["BOTC_CatCap"] = cap
        return funcs

    # ── 执行真实函数体 ────────────────────────────────────────────
    def decode(self, scope: dict, code: str) -> int:
        scope["s"] = code
        return int(run_ast(self.decode_ast, scope, self.funcs(scope)) or 0)

    def check(self, scope: dict) -> int:
        return int(run_ast(self.check_ast, scope, self.funcs(scope)) or 0)

    def build(self, scope: dict) -> str:
        return run_ast(self.build_ast, scope, self.funcs(scope))

    def export_check(self, scope: dict) -> int:
        return int(run_ast(self.export_ast, scope, self.funcs(scope)) or 0)

    def legend_count(self, scope: dict) -> int:
        return int(run_ast(self.legend_ast, scope, self.funcs(scope)) or 0)

    def make_code(self, selected) -> str:
        scope = self.scope(selected)
        return self.build(scope)

    # ── 参考编码（只用于构造非法码 / 交叉核对校验和）────────────────
    def encode_reference(self, ids) -> str:
        body = ALPHABET[CONSTANTS["c_shareMarkB"]] + ALPHABET[CONSTANTS["c_shareMark7"]]
        body += ALPHABET[CONSTANTS["c_shareVer"]]
        body += ALPHABET[len(ids) // 31] + ALPHABET[len(ids) % 31]
        for role in ids:
            body += ALPHABET[role // 31] + ALPHABET[role % 31]
        value = 17
        for ch in body[2:]:
            value = (value * 31 + ALPHABET.index(ch)) % 961
        return body + ALPHABET[value // 31] + ALPHABET[value % 31]


class AlphabetTest(ShareCodeBase):
    def test_charset_is_chat_safe(self) -> None:
        self.assertEqual(len(ALPHABET), 31)
        self.assertEqual(len(set(ALPHABET)), 31)
        for ch in "01OIL":
            self.assertNotIn(ch, ALPHABET)

    def test_forty_roles_fit_in_ninety_chars(self) -> None:
        selected = TOWNSFOLK + OUTSIDERS + MINIONS + DEMONS + [30] + list(range(31, 40))
        code = self.make_code(selected)
        self.assertEqual(len(selected), 40)
        self.assertEqual(len(code), 87)
        self.assertLessEqual(len(code), 90)


class ValidCodeTest(ShareCodeBase):
    def test_round_trip(self) -> None:
        selected = [0, 1, 5, 14, 20, 22, 26, 28]
        code = self.make_code(selected)
        scope = self.scope(selected)
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(scope["g_shareParsedN"], len(selected))
        parsed = [scope["g_shareParsed"].get(i) for i in range(len(selected))]
        self.assertEqual(parsed, sorted(selected))
        self.assertEqual(self.check(scope), CONSTANTS["c_shareOk"])

    def test_reference_encoder_matches_galaxy(self) -> None:
        selected = [0, 13, 19, 25, 30]
        code = self.make_code(selected)
        self.assertEqual(code, self.encode_reference(sorted(selected)))

    def test_export_check_accepts_builtin_script(self) -> None:
        scope = self.scope([0, 1, 26])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareOk"])

    def test_char_index_is_zero_based(self) -> None:
        funcs = self.funcs(self.scope())
        self.assertEqual(funcs["BOTC_ShareCharIndex"]("B"), 9)
        self.assertEqual(funcs["BOTC_ShareCharIndex"]("2"), 0)
        self.assertEqual(funcs["BOTC_ShareCharIndex"]("Z"), 30)
        self.assertEqual(funcs["BOTC_ShareCharIndex"]("0"), -1)
        self.assertEqual(funcs["BOTC_ShareCharIndex"]("AB"), -1)

    def test_first_release_code_imports(self) -> None:
        """实机导出的旧码：首版校验和 + 本图 1 基 StringFind 下标的修复回归。"""
        scope = self.scope(teams=REAL_CODE_TEAMS)
        self.assertEqual(self.decode(scope, REAL_CODE), CONSTANTS["c_shareOk"])
        self.assertEqual(scope["g_shareParsedN"], len(REAL_CODE_ROLES))
        parsed = [scope["g_shareParsed"].get(i) for i in range(len(REAL_CODE_ROLES))]
        self.assertEqual(parsed, REAL_CODE_ROLES)
        self.assertEqual(self.check(scope), CONSTANTS["c_shareOk"])


class InvalidCodeTest(ShareCodeBase):
    def test_bad_checksum(self) -> None:
        code = self.make_code([0, 1, 26])
        last = code[-1]
        wrong = ALPHABET[(ALPHABET.index(last) + 1) % 31]
        scope = self.scope()
        self.assertEqual(
            self.decode(scope, code[:-1] + wrong), CONSTANTS["c_shareErrSum"]
        )
        self.assertEqual(scope["g_shareParsedN"], 0)

    def test_illegal_character(self) -> None:
        code = self.make_code([0, 1, 26])
        for bad in ("0", "O", "1", "I", "L", "a"):
            scope = self.scope()
            self.assertEqual(
                self.decode(scope, code[:-3] + bad + code[-2:]),
                CONSTANTS["c_shareErrChar"],
            )

    def test_too_long(self) -> None:
        full = self.make_code(TOWNSFOLK + OUTSIDERS + MINIONS + DEMONS + [30] + list(range(31, 40)))
        self.assertEqual(len(full), 87)
        scope = self.scope()
        self.assertEqual(self.decode(scope, full + "A"), CONSTANTS["c_shareErrLong"])

    def test_too_short(self) -> None:
        scope = self.scope()
        self.assertEqual(self.decode(scope, ""), CONSTANTS["c_shareErrEmpty"])
        self.assertEqual(self.decode(scope, "B7A"), CONSTANTS["c_shareErrShort"])

    def test_wrong_prefix(self) -> None:
        code = self.make_code([0, 1, 26])
        scope = self.scope()
        self.assertEqual(
            self.decode(scope, "C" + code[1:]), CONSTANTS["c_shareErrPrefix"]
        )

    def test_wrong_version(self) -> None:
        code = self.make_code([0, 1, 26])
        scope = self.scope()
        self.assertEqual(
            self.decode(scope, code[:2] + "B" + code[3:]),
            CONSTANTS["c_shareErrVer"],
        )

    def test_length_vs_count_mismatch(self) -> None:
        code = self.make_code([0, 1, 20, 21, 26])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code[:-3]), CONSTANTS["c_shareErrLen"])

    def test_unknown_role(self) -> None:
        code = self.encode_reference([0, UNKNOWN, 26])
        scope = self.scope(named=set(ROLE_TEAM))
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrNaN"])

    def test_custom_role_in_code(self) -> None:
        code = self.encode_reference([0, 301, 26])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareErrCustom"])
        self.assertEqual(scope["g_shareParsedN"], 0)

    def test_legend_and_fable_roles(self) -> None:
        for role in (173, 175, 176, 177, 178):
            with self.subTest(role=role):
                code = self.encode_reference([0, role, 26])
                scope = self.scope()
                self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
                self.assertEqual(self.check(scope), CONSTANTS["c_shareErrLegend"])

    def test_hidden_placeholder_roles(self) -> None:
        code = self.encode_reference([0, 143, 26])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrHidden"])

    def test_duplicate_role(self) -> None:
        code = self.encode_reference([0, 26, 26])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrDup"])

    def test_no_demon(self) -> None:
        code = self.encode_reference([0, 1, 20])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrDemon"])

    def test_too_few_roles(self) -> None:
        scope = self.scope()
        scope["g_shareParsed"].set(0, 0)
        scope["g_shareParsed"].set(1, 26)
        scope["g_shareParsedN"] = 2
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrFew"])

    def test_category_cap(self) -> None:
        code = self.encode_reference(TOWNSFOLK + [31, 26])
        scope = self.scope()
        self.assertEqual(self.decode(scope, code), CONSTANTS["c_shareOk"])
        self.assertEqual(self.check(scope), CONSTANTS["c_shareErrCap"])


class ExportRuleTest(ShareCodeBase):
    def test_export_rejects_custom_role(self) -> None:
        scope = self.scope([0, 1, 26, 301])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareErrCustom"])

    def test_export_ignores_legend_and_fable(self) -> None:
        """传奇 / 奇遇不再阻断导出：只生成其余角色的码。"""
        scope = self.scope([0, 1, 26, 173, 175, 176])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareOk"])
        self.assertEqual(self.legend_count(scope), 3)
        code = self.build(scope)
        target = self.scope()
        self.assertEqual(self.decode(target, code), CONSTANTS["c_shareOk"])
        self.assertEqual(target["g_shareParsedN"], 3)
        parsed = [target["g_shareParsed"].get(i) for i in range(3)]
        self.assertEqual(parsed, [0, 1, 26])

    def test_export_legend_only_is_too_few(self) -> None:
        scope = self.scope([173, 175, 176])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareErrFew"])

    def test_export_rejects_missing_demon(self) -> None:
        scope = self.scope([0, 1, 20])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareErrDemon"])

    def test_export_rejects_too_few(self) -> None:
        scope = self.scope([0, 26])
        self.assertEqual(self.export_check(scope), CONSTANTS["c_shareErrFew"])


class WiringTest(unittest.TestCase):
    """源码结构断言：入口、二次确认与「不写半份」顺序。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = SOURCE

    def test_share_button_registered(self) -> None:
        self.assertIn("g_shareOpenBtn = BOTC_NewButton", self.raw)
        self.assertIn("BOTC_BuildShare();", self.raw)

    def test_import_requires_second_click_before_overwrite(self) -> None:
        body_start = self.raw.index("void BOTC_ShareImport ()")
        body = self.raw[body_start : self.raw.index("void BOTC_ShareOpen ()", body_start)]
        self.assertIn("BOTC_ShareDecode(code)", body)
        self.assertIn("BOTC_ShareCheck()", body)
        self.assertLess(body.index("BOTC_ShareDecode(code)"), body.index("BOTC_ShareApply()"))
        self.assertIn("g_shareConfirm", body)
        self.assertIn("StringCompare(code, g_sharePending, true)", body)

    def test_apply_runs_only_after_both_checks(self) -> None:
        body_start = self.raw.index("void BOTC_ShareImport ()")
        body = self.raw[body_start : self.raw.index("void BOTC_ShareOpen ()", body_start)]
        apply_index = body.index("BOTC_ShareApply();")
        self.assertGreater(apply_index, body.index("BOTC_ShareCheck()"))

    def test_panel_is_single_line_edit_boxes(self) -> None:
        body_start = self.raw.index("void BOTC_BuildShare ()")
        body = self.raw[body_start : self.raw.index("// 【选用此剧本】", body_start)]
        self.assertIn("g_shareCodeEdit = BOTC_NewEdit", body)
        self.assertIn("g_sharePasteEdit = BOTC_NewEdit", body)


if __name__ == "__main__":
    unittest.main()
