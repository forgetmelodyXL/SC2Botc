"""自定义 token 方案 V2：幂等分配与本局池截断（2026-12-26）。

V2 只做分配、不放置：
  1. 只有板 7 且剧本（g_boardRole[7]）里有该自定义角色时才分配到 256..447。
  2. 每角色按定义序号连续占槽，顺序与剧本显示一致（g_boardRole[7]）。
  3. 本局池 192 槽，超出按剧本顺序截断并给说书人一条提示，不静默丢。
  4. 重复调用结果一致（幂等）：分配没变就完全不动，已放置的标记不会被清掉。
  5. g_tokRole / g_tokBindRole 必须落在 301..500，槽位号不得越出 256..447。

行为用例在 galaxy_lite 里执行脚本的真实函数体。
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
from galaxy_lite import Array, Interpreter, Parser, tokenize

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BLOCK_SIZE = 196 * 256
TELLER = 1
SEAT = 3
POOL = 192

CONSTANTS = {
    "c_roleCustomMin": 301,
    "c_roleCustomMax": 500,
    "c_tokPerRole": 3,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
    "c_tokCustomMin": 256,
    "c_tokCustomMax": 447,
    "c_tokCustomSlots": POOL,
    "c_tokIdCap": 512,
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
    "BOTC_CustomTokRelease",
    "BOTC_CustomTokAlloc",
    "BOTC_CustomTokSync",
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


def _locate(name: str) -> tuple[int, int]:
    clean = load_clean()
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
    """只去掉注释、保留字符串字面量。"""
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
    opening, closing = _locate(name)
    return strip_comments(load_script()[opening + 1 : closing])


def raw_body(name: str) -> str:
    opening, closing = _locate(name)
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
    arr = Array(size, label)
    arr.data = [""] * size
    return arr


def gal_string_length(value: str) -> int:
    return len(value.encode("utf-8"))


def gal_string_sub(value: str, begin: int, end: int) -> str:
    raw = value.encode("utf-8")
    return raw[max(begin - 1, 0) : max(end, 0)].decode("utf-8", "ignore")


class AllocHarness:
    """执行脚本里真实的定义访问器 + BOTC_CustomTokSync / Release / Alloc。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_board"] = 0
        self.scope["g_teller"] = TELLER
        self.scope["g_boardRoleN"] = Array(151, "g_boardRoleN")
        self.scope["g_boardRole"] = Array(38656, "g_boardRole")
        self.scope["g_cTokAlloc"] = Array(POOL, "g_cTokAlloc")
        self.scope["g_cTokN"] = 0
        self.scope["g_cTokTruncNotified"] = False
        self.scope["g_tokName"] = str_array(512, "g_tokName")
        self.scope["g_tokShort"] = str_array(512, "g_tokShort")
        self.scope["g_tokIcon"] = str_array(512, "g_tokIcon")
        self.scope["g_tokKind"] = Array(512, "g_tokKind")
        self.scope["g_tokBindRole"] = Array(512, "g_tokBindRole")
        self.scope["g_tokRole"] = Array(512, "g_tokRole")
        self.scope["g_cTokOn"] = Array(BLOCK_SIZE, "g_cTokOn")
        self.scope["g_cTokDefName"] = str_array(1503, "g_cTokDefName")
        self.scope["g_cTokDefShort"] = str_array(1503, "g_cTokDefShort")
        self.scope["g_cTokDefKind"] = Array(1503, "g_cTokDefKind")
        self.scope["g_cTokDefN"] = Array(1001, "g_cTokDefN")
        # 【V4】释放分配时按「局中才清死亡状态」分流，这里补上它需要的两个全局。
        self.scope["g_started"] = False
        self.scope["g_deadByCTok"] = Array(14, "g_deadByCTok")
        self.scope["g_mayorAskCTok"] = 0          # 【V4 派生】释放时清掉挂起中的自定义死亡
        self.notices: list[tuple[int, str]] = []
        self.compiled = {name: Parser(tokenize(code_body(name))).parse_program() for name in FUNCS}
        self.funcs: dict[str, object] = {
            "IntToString": lambda value: str(value),
            "StringLength": gal_string_length,
            "StringSub": gal_string_sub,
            "BOTC_IconName": lambda role: f"botc_role{role}.dds",
            "BOTC_Notice": self.notice,
            "BOTC_ClearDeath": lambda q: None,
        }
        for name in FUNCS:
            self.funcs[name] = self._make(name)

    def notice(self, player: int, message: str) -> None:
        self.notices.append((player, message))

    def _make(self, name: str):
        def call(*args):
            interp = Interpreter(self.scope, self.funcs, lenient=False)
            for param, value in zip(_param_names(name), args):
                interp.frame.vars[param] = value
            return interp.run(self.compiled[name])

        return call

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    # ── 剧本 / 定义 ───────────────────────────────────────────────
    def set_board(self, board: int, roles=()) -> None:
        self.scope["g_board"] = board
        self.scope["g_boardRoleN"].set(7, len(roles))
        for index, role in enumerate(roles):
            self.scope["g_boardRole"].set((7 * 256) + index, role)

    def define(self, role: int, rows) -> None:
        self.call("BOTC_CustomTokDefClear", role)
        for index, (name, kind) in enumerate(rows):
            self.call("BOTC_CustomTokDefSet", role, index, name, "", kind)
        self.call("BOTC_CustomTokDefCompress", role)

    # ── 分配 ─────────────────────────────────────────────────────
    def sync(self) -> None:
        self.call("BOTC_CustomTokSync")

    def count(self) -> int:
        return int(self.scope["g_cTokN"])

    def alloc(self, index: int) -> int:
        return int(self.scope["g_cTokAlloc"].get(index))

    def tok_name(self, token: int) -> str:
        return str(self.scope["g_tokName"].get(token))

    def tok_short(self, token: int) -> str:
        return str(self.scope["g_tokShort"].get(token))

    def tok_icon(self, token: int) -> str:
        return str(self.scope["g_tokIcon"].get(token))

    def tok_kind(self, token: int) -> int:
        return int(self.scope["g_tokKind"].get(token))

    def tok_bind(self, token: int) -> int:
        return int(self.scope["g_tokBindRole"].get(token))

    def tok_role(self, token: int) -> int:
        return int(self.scope["g_tokRole"].get(token))

    def slot_on(self, ob: int, seat: int, token: int) -> bool:
        return bool(self.scope["g_cTokOn"].get((((ob * 14) + seat) * 256) + token - 256))

    def set_slot(self, ob: int, seat: int, token: int, value: bool) -> None:
        self.scope["g_cTokOn"].set((((ob * 14) + seat) * 256) + token - 256, value)

    def snapshot(self) -> tuple:
        tokens = tuple(
            (
                self.tok_name(256 + i),
                self.tok_short(256 + i),
                self.tok_kind(256 + i),
                self.tok_icon(256 + i),
                self.tok_bind(256 + i),
                self.tok_role(256 + i),
                self.alloc(i),
            )
            for i in range(self.count())
        )
        return (self.count(), tokens)


_PARAM_CACHE: dict[str, tuple[str, ...]] = {}


def _param_names(name: str) -> tuple[str, ...]:
    if name not in _PARAM_CACHE:
        clean = load_clean()
        names: list[str] = []
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            header = clean[match.start() : opening]
            inner = header[header.index("(") + 1 : header.rindex(")")]
            names = [part.split()[-1] for part in inner.split(",") if part.strip()]
            break
        _PARAM_CACHE[name] = tuple(names)
    return _PARAM_CACHE[name]


class AllocationTests(unittest.TestCase):
    """① 板 7 分配、顺序、绑定与元数据。"""

    def setUp(self) -> None:
        self.h = AllocHarness()

    def test_board7_allocates_in_script_order(self) -> None:
        self.h.define(305, [("甲", 1), ("乙", 0)])
        self.h.define(301, [("丙", 3)])
        self.h.set_board(7, [305, 301])
        self.h.sync()
        self.assertEqual(self.h.count(), 3)
        self.assertEqual([self.h.alloc(i) for i in range(3)], [305, 305, 301])
        self.assertEqual(self.h.tok_name(256), "甲")
        self.assertEqual(self.h.tok_name(257), "乙")
        self.assertEqual(self.h.tok_name(258), "丙")
        self.assertEqual(self.h.tok_kind(256), 1)
        self.assertEqual(self.h.tok_kind(258), 3)
        self.assertEqual(self.h.tok_bind(256), 305)
        self.assertEqual(self.h.tok_role(258), 301)
        self.assertEqual(self.h.tok_short(256), "甲")

    def test_slots_and_bindings_stay_inside_ranges(self) -> None:
        self.h.define(301, [("甲", 0), ("乙", 2), ("丙", 3)])
        self.h.define(500, [("丁", 1)])
        self.h.set_board(7, [301, 500])
        self.h.sync()
        self.assertEqual(self.h.count(), 4)
        for index in range(self.h.count()):
            token = 256 + index
            role = self.h.alloc(index)
            with self.subTest(token=token):
                self.assertGreaterEqual(token, 256)
                self.assertLessEqual(token, 447)
                self.assertGreaterEqual(role, 301)
                self.assertLessEqual(role, 500)
                self.assertEqual(self.h.tok_bind(token), role)
                self.assertEqual(self.h.tok_role(token), role)
                self.assertEqual(self.h.tok_icon(token), f"botc_role{role}.dds")

    def test_role_not_in_script_is_not_allocated(self) -> None:
        self.h.define(301, [("甲", 1)])
        self.h.define(302, [("乙", 1)])
        self.h.set_board(7, [302])
        self.h.sync()
        self.assertEqual(self.h.count(), 1)
        self.assertEqual(self.h.alloc(0), 302)
        self.assertEqual(self.h.tok_name(256), "乙")

    def test_definition_of_role_without_token_takes_no_slot(self) -> None:
        self.h.define(301, [])
        self.h.set_board(7, [301])
        self.h.sync()
        self.assertEqual(self.h.count(), 0)
        self.assertEqual(self.h.tok_name(256), "")

    def test_builtin_role_ids_are_ignored(self) -> None:
        # 剧本里混入内置角色（0..300）时不得占自定义槽，也不得写入 token 元数据
        self.h.scope["g_cTokDefN"].set(5, 2)
        self.h.set_board(7, [5, 301])
        self.h.define(301, [("甲", 0)])
        self.h.sync()
        self.assertEqual(self.h.count(), 1)
        self.assertEqual(self.h.alloc(0), 301)


class IdempotencyTests(unittest.TestCase):
    """② 幂等：重复调用结果一致，分配没变就不动已放置的标记。"""

    def setUp(self) -> None:
        self.h = AllocHarness()

    def test_repeated_sync_is_stable(self) -> None:
        self.h.define(301, [("甲", 1), ("乙", 0)])
        self.h.define(302, [("丙", 2)])
        self.h.set_board(7, [301, 302])
        self.h.sync()
        first = self.h.snapshot()
        self.h.sync()
        self.h.sync()
        self.assertEqual(self.h.snapshot(), first)

    def test_placed_marks_survive_unchanged_sync(self) -> None:
        self.h.define(301, [("甲", 1)])
        self.h.set_board(7, [301])
        self.h.sync()
        self.h.set_slot(TELLER, SEAT, 256, True)
        self.h.sync()
        self.assertTrue(self.h.slot_on(TELLER, SEAT, 256))
        self.assertEqual(self.h.count(), 1)

    def test_allocation_change_rebuilds_and_clears_marks(self) -> None:
        self.h.define(301, [("甲", 1)])
        self.h.set_board(7, [301])
        self.h.sync()
        self.h.set_slot(TELLER, SEAT, 256, True)
        # 定义变了 → 分配结果变化 → 旧槽位标记作废
        self.h.define(301, [("乙", 1)])
        self.h.sync()
        self.assertEqual(self.h.tok_name(256), "乙")
        self.assertFalse(self.h.slot_on(TELLER, SEAT, 256))


class BoardScopeTests(unittest.TestCase):
    """③ 板 7 之外一律不分配。"""

    def setUp(self) -> None:
        self.h = AllocHarness()

    def test_non_board7_has_no_allocation(self) -> None:
        self.h.define(301, [("甲", 1), ("乙", 2)])
        self.h.set_board(7, [301])
        self.h.sync()
        self.assertEqual(self.h.count(), 2)
        for board in (1, 6, 8, 18, 101):
            with self.subTest(board=board):
                self.h.set_board(board, [301])
                self.h.sync()
                self.assertEqual(self.h.count(), 0)
                self.assertEqual(self.h.tok_name(256), "")
                self.assertEqual(self.h.tok_bind(256), -1)
                self.assertEqual(self.h.tok_role(256), -1)
                self.assertEqual([self.h.alloc(i) for i in range(POOL)], [-1] * POOL)

    def test_board7_without_custom_roles_has_no_allocation(self) -> None:
        self.h.set_board(7, [])
        self.h.sync()
        self.assertEqual(self.h.count(), 0)

    def test_switching_from_board7_to_script_back_reallocates(self) -> None:
        self.h.define(301, [("甲", 1)])
        self.h.set_board(7, [301])
        self.h.sync()
        self.h.set_board(1, [])
        self.h.sync()
        self.assertEqual(self.h.count(), 0)
        self.h.set_board(7, [301])
        self.h.sync()
        self.assertEqual(self.h.count(), 1)
        self.assertEqual(self.h.tok_name(256), "甲")


class TruncationTests(unittest.TestCase):
    """④ 本局池 192 槽：按剧本顺序截断并提示。"""

    def setUp(self) -> None:
        self.h = AllocHarness()

    def _script(self, roles: int) -> list[int]:
        out = []
        for index in range(roles):
            role = 301 + index
            self.h.define(role, [("甲", 0), ("乙", 1), ("丙", 2)])
            out.append(role)
        return out

    def test_over_pool_is_truncated_at_192(self) -> None:
        roles = self._script(65)          # 65 × 3 = 195 枚 > 192
        self.h.set_board(7, roles)
        self.h.sync()
        self.assertEqual(self.h.count(), POOL)
        self.assertEqual(self.h.alloc(0), 301)
        self.assertEqual(self.h.alloc(191), roles[63])
        self.assertEqual(self.h.tok_bind(447), roles[63])
        # 第 65 名角色的 3 枚全部没有分到槽位
        self.assertNotIn(roles[64], [self.h.alloc(i) for i in range(POOL)])

    def test_truncation_notice_is_sent_once(self) -> None:
        roles = self._script(65)
        self.h.set_board(7, roles)
        self.h.sync()
        self.assertEqual(len(self.h.notices), 1)
        player, message = self.h.notices[0]
        self.assertEqual(player, TELLER)
        self.assertIn(str(POOL), message)
        self.h.sync()
        self.assertEqual(len(self.h.notices), 1)

    def test_exactly_pool_size_has_no_notice(self) -> None:
        roles = self._script(64)          # 64 × 3 = 192，刚好占满
        self.h.set_board(7, roles)
        self.h.sync()
        self.assertEqual(self.h.count(), POOL)
        self.assertEqual(self.h.notices, [])
        self.assertEqual(self.h.alloc(191), roles[63])


class WiringTests(unittest.TestCase):
    """⑤ 分配逻辑与调用点接线（源码级结构断言）。"""

    def test_sync_is_wired_into_the_expected_entry_points(self) -> None:
        for function in ("BOTC_CustomSyncBoardRoles", "BOTC_CustomOrdBuild", "BOTC_CRolesLoadBank"):
            with self.subTest(function=function):
                self.assertIn("BOTC_CustomTokSync();", raw_body(function))
        self.assertIn("BOTC_CustomTokRelease();", raw_body("BOTC_GrimClearAllRows"))

    def test_sync_only_allocates_on_board7(self) -> None:
        body = code_body("BOTC_CustomTokSync")
        self.assertIn("g_board != 7", body)
        self.assertLess(body.index("g_board != 7"), body.index("BOTC_CustomTokAlloc(false)"))

    def test_alloc_walks_board_role_order(self) -> None:
        body = code_body("BOTC_CustomTokAlloc")
        self.assertIn("g_boardRole[(b * 256) + i]", body)
        self.assertIn("c_tokCustomSlots", body)
        self.assertIn("BOTC_RoleIsCustom(r)", body)
        self.assertIn("BOTC_IconName(r)", body)

    def test_pool_and_binding_arrays(self) -> None:
        self.assertEqual(declared_capacity("g_cTokAlloc"), POOL)
        self.assertEqual(declared_capacity("g_cTokOn"), 50176)
        match = re.search(r"const\s+int\s+c_tokCustomSlots\s*=\s*(\d+)\s*;", load_clean())
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), POOL)


if __name__ == "__main__":
    unittest.main()
