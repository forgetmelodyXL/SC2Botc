"""自定义 token 方案 V2：角色级定义与 Bank 持久化（2026-12-26）。

V2 只做「定义 + 持久化 + 分配」，不接任何自动化：
  1. 每名自定义角色（301..500）最多 3 枚 token，下标 = 角色 ID × 3 + 序号。
  2. 创建 / 修改 / 删除（空名行视为未启用，删除后序号重排，不留空洞）。
  3. Bank 键走角色库章节：tk{ID} / tkn{ID}_{i} / tks{ID}_{i} / tkk{ID}_{i}。
  4. 旧存档无键 = 没有 token；数量 / 能力越界钳到合法范围，空名行丢弃。

行为用例在 galaxy_lite 里执行脚本的真实函数体；Bank 用内存假档模拟。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, param_names, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ROLE = 301
ROLE2 = 302
DEF_SIZE = 1503                 # 500 × 3 + 2 = 1502，多留一格

CONSTANTS = {
    "c_roleCustomMin": 301,
    "c_roleCustomMax": 500,
    "c_tokPerRole": 3,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
}

FUNCS = (
    "BOTC_RoleIsCustom",
    "BOTC_CustomTokCountOf",
    "BOTC_CustomTokDefName",
    "BOTC_CustomTokDefShort",
    "BOTC_CustomTokDefKind",
    "BOTC_CustomTokDefSet",
    "BOTC_CustomTokDefClear",
    "BOTC_CustomTokDefCompress",
    "BOTC_CustomTokShortOf",
    "BOTC_CustomTokKeySave",
    "BOTC_CustomTokKeyLoad",
    "BOTC_CustomTokKeyClear",
)

_SOURCE_CACHE: dict[str, str] = {}


def load_script() -> str:
    if "source" not in _SOURCE_CACHE:
        _SOURCE_CACHE["source"] = SCRIPT.read_bytes().decode("utf-8-sig")
    return _SOURCE_CACHE["source"]


def load_clean() -> str:
    if "clean" not in _SOURCE_CACHE:
        _SOURCE_CACHE["clean"] = mask_galaxy_comments_and_strings(load_script())
    return _SOURCE_CACHE["clean"]


def _locate(clean: str, name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
    """只去掉注释、保留字符串字面量（清空 / 建键逻辑要靠真实前缀字符串才算数）。"""
    out: list[str] = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        nxt = text[index + 1] if index + 1 < size else "\0"
        if char == '"':
            out.append(char)
            index += 1
            while index < size:
                inner = text[index]
                out.append(inner)
                if inner == "\\" and index + 1 < size:
                    out.append(text[index + 1])
                    index += 2
                    continue
                index += 1
                if inner == '"':
                    break
            continue
        if char == "/" and nxt == "/":
            while index < size and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and nxt == "*":
            index += 2
            while index + 1 < size and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def code_body(name: str) -> str:
    """可执行函数体：保留字符串、去掉注释（供 galaxy_lite 执行与字符串断言）。"""
    opening, closing = _locate(load_clean(), name)
    return strip_comments(load_script()[opening + 1 : closing])


def raw_body(name: str) -> str:
    """带注释的真实函数体，供源码结构断言用。"""
    opening, closing = _locate(load_clean(), name)
    return load_script()[opening + 1 : closing]


def declared_capacity(name: str) -> int:
    match = re.search(
        rf"^[ \t]*(?:bool|int|string)\s*\[\s*(\d+)\s*\]\s+{re.escape(name)}\s*;",
        load_clean(),
        re.MULTILINE,
    )
    if match is None:
        raise AssertionError(f"脚本里找不到数组声明 {name}")
    return int(match.group(1))


def str_array(size: int, label: str) -> Array:
    """字符串数组：未写入的槽位按 Galaxy 的空串（不是 0）处理。"""
    arr = Array(size, label)
    arr.data = [""] * size
    return arr


def gal_string_length(value: str) -> int:
    """Galaxy 的 StringLength 按 UTF-8 字节数返回。"""
    return len(value.encode("utf-8"))


def gal_string_sub(value: str, begin: int, end: int) -> str:
    """Galaxy 的 StringSub(s, begin, end)：1 基、闭区间、按字节切。"""
    raw = value.encode("utf-8")
    return raw[max(begin - 1, 0) : max(end, 0)].decode("utf-8", "ignore")


class FakeBank:
    """最小 Bank：{(section, key): value}，int / string 原样保存。"""

    def __init__(self) -> None:
        self.data: dict[tuple[str, str], object] = {}

    def keys(self, section: str) -> set[str]:
        return {key for (sec, key) in self.data if sec == section}

    def exists(self, section: str, key: str) -> bool:
        return (section, key) in self.data

    def remove(self, section: str, key: str) -> None:
        self.data.pop((section, key), None)

    def set_int(self, section: str, key: str, value: int) -> None:
        self.data[(section, key)] = int(value)

    def set_str(self, section: str, key: str, value: str) -> None:
        self.data[(section, key)] = value

    def get_int(self, section: str, key: str) -> int:
        value = self.data.get((section, key), 0)
        return int(value)

    def get_str(self, section: str, key: str) -> str:
        return str(self.data.get((section, key), ""))


class DefHarness:
    """执行脚本里真实的定义访问器与 Bank 读写函数。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_cTokDefName"] = str_array(DEF_SIZE, "g_cTokDefName")
        self.scope["g_cTokDefShort"] = str_array(DEF_SIZE, "g_cTokDefShort")
        self.scope["g_cTokDefKind"] = Array(DEF_SIZE, "g_cTokDefKind")
        self.scope["g_cTokDefN"] = Array(1001, "g_cTokDefN")
        self.bodies = {name: code_body(name) for name in FUNCS}
        self.params = {name: param_names(load_clean(), name) for name in FUNCS}
        self.funcs: dict[str, object] = {
            "IntToString": lambda value: str(value),
            "StringLength": gal_string_length,
            "StringSub": gal_string_sub,
            "BankKeyExists": lambda bk, sec, key: bk.exists(sec, key),
            "BankKeyRemove": lambda bk, sec, key: bk.remove(sec, key),
            "BankValueSetFromInt": lambda bk, sec, key, value: bk.set_int(sec, key, value),
            "BankValueSetFromString": lambda bk, sec, key, value: bk.set_str(sec, key, value),
            "BankValueGetAsInt": lambda bk, sec, key: bk.get_int(sec, key),
            "BankValueGetAsString": lambda bk, sec, key: bk.get_str(sec, key),
        }
        for name in FUNCS:
            self.funcs[name] = self._make(name)

    def _make(self, name: str):
        def call(*args):
            return run_function_body(
                self.bodies[name], self.scope, self.funcs, self.params[name], args
            )

        return call

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    # ── 定义访问器 ────────────────────────────────────────────────
    def count(self, role: int) -> int:
        return int(self.call("BOTC_CustomTokCountOf", role))

    def name(self, role: int, index: int) -> str:
        return str(self.call("BOTC_CustomTokDefName", role, index))

    def short(self, role: int, index: int) -> str:
        return str(self.call("BOTC_CustomTokDefShort", role, index))

    def kind(self, role: int, index: int) -> int:
        return int(self.call("BOTC_CustomTokDefKind", role, index))

    def set(self, role: int, index: int, name: str, short: str, kind: int) -> None:
        self.call("BOTC_CustomTokDefSet", role, index, name, short, kind)

    def clear(self, role: int) -> None:
        self.call("BOTC_CustomTokDefClear", role)

    def compress(self, role: int) -> None:
        self.call("BOTC_CustomTokDefCompress", role)

    def define(self, role: int, rows) -> None:
        """按行一次性写定义并紧凑化：rows = [(名称, 能力档), ...]。"""
        self.clear(role)
        for index, (name, kind) in enumerate(rows):
            self.set(role, index, name, "", kind)
        self.compress(role)

    # ── Bank ─────────────────────────────────────────────────────
    def save(self, bank: FakeBank, role: int, section: str = "croles") -> None:
        self.call("BOTC_CustomTokKeySave", bank, section, role)

    def load(self, bank: FakeBank, role: int, section: str = "croles") -> None:
        self.call("BOTC_CustomTokKeyLoad", bank, section, role)

    def bank_clear(self, bank: FakeBank, role: int, section: str = "croles") -> None:
        self.call("BOTC_CustomTokKeyClear", bank, section, role)

    def snapshot(self, role: int) -> list[tuple[str, str, int]]:
        return [
            (self.name(role, i), self.short(role, i), self.kind(role, i))
            for i in range(self.count(role))
        ]


class DefinitionTests(unittest.TestCase):
    """① 创建 / 修改 / 删除 / 3 枚上限 / 脏值钳制。"""

    def setUp(self) -> None:
        self.h = DefHarness()

    def test_create_three_tokens(self) -> None:
        self.h.define(ROLE, [("毒刃", 1), ("静默", 0), ("回魂", 2)])
        self.assertEqual(self.h.count(ROLE), 3)
        self.assertEqual(self.h.name(ROLE, 0), "毒刃")
        self.assertEqual(self.h.name(ROLE, 2), "回魂")
        self.assertEqual(self.h.kind(ROLE, 0), 1)
        self.assertEqual(self.h.kind(ROLE, 1), 0)
        self.assertEqual(self.h.kind(ROLE, 2), 2)
        # 短名默认取名称前 4 字（这里名称不足 4 字就是原名）
        self.assertEqual(self.h.short(ROLE, 0), "毒刃")

    def test_default_short_takes_first_four_chars(self) -> None:
        self.h.define(ROLE, [("百发百中的毒刃", 0)])
        self.assertEqual(self.h.short(ROLE, 0), "百发百中")

    def test_modify_keeps_other_rows(self) -> None:
        self.h.define(ROLE, [("毒刃", 1), ("静默", 0)])
        self.h.set(ROLE, 0, "剧毒之刃", "", 3)
        self.h.compress(ROLE)
        self.assertEqual(self.h.count(ROLE), 2)
        self.assertEqual(self.h.name(ROLE, 0), "剧毒之刃")
        self.assertEqual(self.h.kind(ROLE, 0), 3)
        self.assertEqual(self.h.name(ROLE, 1), "静默")

    def test_delete_middle_rows_renumber(self) -> None:
        self.h.define(ROLE, [("甲", 0), ("乙", 1), ("丙", 2)])
        # 删中间一枚：空名行在紧凑化时丢弃，后面的行整体前移
        self.h.set(ROLE, 1, "", "", 0)
        self.h.compress(ROLE)
        self.assertEqual(self.h.count(ROLE), 2)
        self.assertEqual(self.h.name(ROLE, 0), "甲")
        self.assertEqual(self.h.name(ROLE, 1), "丙")
        self.assertEqual(self.h.kind(ROLE, 1), 2)
        self.assertEqual(self.h.name(ROLE, 2), "")

    def test_at_most_three_per_role(self) -> None:
        self.h.define(ROLE, [("甲", 0), ("乙", 0), ("丙", 0)])
        # 第 4 枚越界写入必须被丢弃，也不能写坏下一名角色（302 的 0 号槽）
        self.h.set(ROLE, 3, "丁", "", 1)
        self.h.compress(ROLE)
        self.assertEqual(self.h.count(ROLE), 3)
        self.assertEqual(self.h.name(ROLE, 2), "丙")
        self.assertEqual(self.h.count(ROLE2), 0)
        self.assertEqual(self.h.name(ROLE2, 0), "")
        self.assertEqual(self.h.kind(ROLE2, 0), 0)

    def test_count_clamped_to_three(self) -> None:
        self.h.scope["g_cTokDefN"].set(ROLE, 7)
        self.assertEqual(self.h.count(ROLE), 3)
        self.h.scope["g_cTokDefN"].set(ROLE, -2)
        self.assertEqual(self.h.count(ROLE), 0)

    def test_dirty_kind_clamped_to_none(self) -> None:
        self.h.set(ROLE, 0, "毒刃", "", 9)
        self.assertEqual(self.h.kind(ROLE, 0), 0)
        # 手改 Bank / 内存脏值同样按「无」回答
        self.h.scope["g_cTokDefKind"].set((ROLE * 3), 9)
        self.assertEqual(self.h.kind(ROLE, 0), 0)
        self.h.scope["g_cTokDefKind"].set((ROLE * 3), -1)
        self.assertEqual(self.h.kind(ROLE, 0), 0)

    def test_non_custom_role_is_ignored(self) -> None:
        for role in (0, 300, 500 + 1, -1):
            with self.subTest(role=role):
                self.h.set(role, 0, "不该写入", "", 1)
                self.assertEqual(self.h.count(role), 0)
                self.assertEqual(self.h.name(role, 0), "")
                self.assertEqual(self.h.kind(role, 0), 0)


class BankTests(unittest.TestCase):
    """② Bank 键名、存读档往返、旧档缺键、脏值钳制、空角色删键。"""

    def setUp(self) -> None:
        self.h = DefHarness()
        self.bank = FakeBank()

    def test_saved_key_names(self) -> None:
        self.h.define(ROLE, [("毒刃", 1)])
        self.h.save(self.bank, ROLE)
        self.assertEqual(
            self.bank.keys("croles"),
            {"tk301", "tkn301_0", "tks301_0", "tkk301_0"},
        )
        self.assertEqual(self.bank.get_int("croles", "tk301"), 1)
        self.assertEqual(self.bank.get_str("croles", "tkn301_0"), "毒刃")
        self.assertEqual(self.bank.get_str("croles", "tks301_0"), "毒刃")
        self.assertEqual(self.bank.get_int("croles", "tkk301_0"), 1)

    def test_prefix_does_not_collide_with_role_keys(self) -> None:
        """tk{ID} 与角色库现有 t{ID} / tip{ID} 必须按整键名区分，不能前缀匹配。"""
        self.h.define(ROLE, [("毒刃", 1)])
        self.h.save(self.bank, ROLE)
        for key in self.bank.keys("croles"):
            with self.subTest(key=key):
                self.assertNotIn(key, {"t301", "tip301", "tipb301", "tipc301"})
                self.assertTrue(key.startswith("tk"))

    def test_three_tokens_roundtrip(self) -> None:
        self.h.define(ROLE, [("毒刃", 1), ("静默", 0), ("回魂", 2)])
        before = self.h.snapshot(ROLE)
        self.h.save(self.bank, ROLE)
        self.h.clear(ROLE)
        self.assertEqual(self.h.count(ROLE), 0)
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.snapshot(ROLE), before)

    def test_delete_then_save_removes_stale_keys(self) -> None:
        self.h.define(ROLE, [("毒刃", 1), ("静默", 0), ("回魂", 2)])
        self.h.save(self.bank, ROLE)
        self.h.define(ROLE, [("毒刃", 1)])
        self.h.save(self.bank, ROLE)
        self.assertEqual(
            self.bank.keys("croles"),
            {"tk301", "tkn301_0", "tks301_0", "tkk301_0"},
        )
        self.h.clear(ROLE)
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.count(ROLE), 1)
        self.assertEqual(self.h.name(ROLE, 0), "毒刃")

    def test_save_zero_tokens_writes_no_tk_key(self) -> None:
        self.h.define(ROLE, [("毒刃", 1)])
        self.h.save(self.bank, ROLE)
        self.h.clear(ROLE)
        self.h.save(self.bank, ROLE)
        self.assertEqual(self.bank.keys("croles"), set())

    def test_clear_removes_every_token_key(self) -> None:
        self.h.define(ROLE, [("甲", 0), ("乙", 1), ("丙", 2)])
        self.h.save(self.bank, ROLE)
        self.h.bank_clear(self.bank, ROLE)
        self.assertEqual(self.bank.keys("croles"), set())

    def test_old_save_without_keys_means_no_tokens(self) -> None:
        self.h.define(ROLE, [("毒刃", 1)])
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.count(ROLE), 0)
        self.assertEqual(self.h.name(ROLE, 0), "")

    def test_dirty_count_and_kind_are_clamped(self) -> None:
        self.bank.set_int("croles", "tk301", 7)
        for index in range(7):
            self.bank.set_str("croles", f"tkn301_{index}", f"第{index}枚")
            self.bank.set_str("croles", f"tks301_{index}", "")
            self.bank.set_int("croles", "tkk301_" + str(index), 9)
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.count(ROLE), 3)
        for index in range(3):
            with self.subTest(index=index):
                self.assertEqual(self.h.kind(ROLE, index), 0)
        self.bank.set_int("croles", "tk301", -5)
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.count(ROLE), 0)

    def test_empty_name_rows_are_dropped_on_load(self) -> None:
        self.bank.set_int("croles", "tk301", 3)
        self.bank.set_str("croles", "tkn301_0", "甲")
        self.bank.set_int("croles", "tkk301_0", 1)
        self.bank.set_str("croles", "tkn301_1", "")
        self.bank.set_int("croles", "tkk301_1", 2)
        self.bank.set_str("croles", "tkn301_2", "丙")
        self.bank.set_int("croles", "tkk301_2", 3)
        self.h.load(self.bank, ROLE)
        self.assertEqual(self.h.snapshot(ROLE), [("甲", "甲", 1), ("丙", "丙", 3)])


class WiringTests(unittest.TestCase):
    """③ 声明、常量与角色库 Save / Load 的接线。"""

    def test_definition_arrays_and_per_role_cap(self) -> None:
        self.assertEqual(declared_capacity("g_cTokDefName"), DEF_SIZE)
        self.assertEqual(declared_capacity("g_cTokDefShort"), DEF_SIZE)
        self.assertEqual(declared_capacity("g_cTokDefKind"), DEF_SIZE)
        self.assertEqual(declared_capacity("g_cTokDefN"), 1001)
        match = re.search(r"const\s+int\s+c_tokPerRole\s*=\s*(\d+)\s*;", load_clean())
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), 3)

    def test_save_bank_writes_and_clears_token_keys(self) -> None:
        body = raw_body("BOTC_CRolesSaveBank")
        self.assertIn("BOTC_CustomTokKeySave(bk, sec, r);", body)
        self.assertIn("BOTC_CustomTokKeyClear(bk, sec, r);", body)
        # 空角色（角色名被清空）分支必须先删 tk* 键，再收口旧槽位键
        empty = body.index('if (g_roleName[r] == "")')
        clear = body.index("BOTC_CustomTokKeyClear(bk, sec, r);")
        legacy = body.index("BOTC_CRoleBankClearLegacy(bk, sec, r);", empty)
        self.assertLess(empty, clear)
        self.assertLess(clear, legacy)

    def test_load_bank_reads_tokens_after_clearing(self) -> None:
        body = raw_body("BOTC_CRolesLoadBank")
        self.assertIn("BOTC_CustomTokDefClear(r);", body)
        self.assertIn("BOTC_CustomTokKeyLoad(bk, sec, r);", body)
        self.assertLess(body.index("BOTC_CustomTokDefClear(r);"),
                        body.index("BOTC_CustomTokKeyLoad(bk, sec, r);"))

    def test_bank_key_prefixes_match_between_save_and_load(self) -> None:
        save = code_body("BOTC_CustomTokKeySave")
        load = code_body("BOTC_CustomTokKeyLoad")
        clear = code_body("BOTC_CustomTokKeyClear")
        for prefix in ('"tk"', '"tkn"', '"tks"', '"tkk"'):
            with self.subTest(prefix=prefix):
                self.assertIn(prefix, save)
                self.assertIn(prefix, load)
                self.assertIn(prefix, clear)
        # 键 = 前缀 + 角色 ID（+ 下划线 + 序号），不得与旧槽位号键混用
        self.assertIn('"tkn" + base + "_" + IntToString(i)', save)
        self.assertIn('"tkn" + base + "_" + IntToString(i)', load)


if __name__ == "__main__":
    unittest.main()
