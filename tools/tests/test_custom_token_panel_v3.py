"""自定义 token 方案 V3：面板分类页、放置与显示（2026-12-26）。

V3 只做「看得到 + 说书人能放 / 能撤」：
  1. token 面板新增第 8 页签「自定义」，仅板 7 且本局有已分配的自定义 token 时出现；
     底部按钮 9 → 10。
  2. 面板复用现有 256 组格子控件，靠 g_tokCellTok 记「格位 → token ID」，
     翻页 / 切分类不会串格。
  3. 放置 / 撤销只翻转第二块存储的标记：kind 0 完全不影响生死 / 毒醉 / 唤醒 / 胜负，
     kind 1..3 在 V3 同样只写标记（自动化留到 V4–V6）。
  4. 仅说书人可放置 / 撤销，玩家侧入口拒绝并提示。
  5. 魔典 4 小格与「查看座位」文本显示已放置的自定义 token，图标取绑定角色图标。

行为用例在 galaxy_lite 里执行脚本的真实函数体；接线用结构断言锁定。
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
PLAYER = 5
CUSTOM = 256

CONSTANTS = {
    "c_tokIdCap": 512,
    "c_tokCustomMin": 256,
    "c_tokCustomMax": 447,
    "c_tokCustomSlots": 192,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
}

FUNCS = (
    "BOTC_TokStored",
    "BOTC_TokGet",
    "BOTC_TokSet",
    "BOTC_TokCustomLive",
    "BOTC_TokCustomTabShown",
    "BOTC_TokCellOf",
    "BOTC_TokCellReset",
    "BOTC_TokCustomTeam",
    "BOTC_TokCustomOrderBuild",
    "BOTC_TokCustomMatch",
    "BOTC_TokCustomPageMap",
    "BOTC_TokCustomToggle",
    "BOTC_TokTabFilter",
    "BOTC_TokTabName",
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


def code_body(name: str) -> str:
    """只去掉注释、保留字符串字面量的函数体，供 galaxy_lite 执行。"""
    opening, closing = _locate(name)
    return strip_comments(load_script()[opening + 1 : closing])


def strip_comments(text: str) -> str:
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


class PanelHarness:
    """执行脚本里真实的页签 / 格位映射 / 放置函数。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_board"] = 7
        self.scope["g_teller"] = TELLER
        self.scope["g_tokFake"] = False
        self.scope["g_cTokN"] = 0
        self.scope["g_tokCOrderN"] = 0
        self.scope["g_tokCOrder"] = Array(192, "g_tokCOrder")
        self.scope["g_tokCellTok"] = Array(490, "g_tokCellTok")
        self.scope["g_tokOn"] = Array(BLOCK_SIZE, "g_tokOn")
        self.scope["g_cTokOn"] = Array(BLOCK_SIZE, "g_cTokOn")
        self.scope["g_tokName"] = str_array(512, "g_tokName")
        self.scope["g_tokShort"] = str_array(512, "g_tokShort")
        self.scope["g_tokIcon"] = str_array(512, "g_tokIcon")
        self.scope["g_tokKind"] = Array(512, "g_tokKind")
        self.scope["g_tokRole"] = Array(512, "g_tokRole")
        self.scope["g_tokBindRole"] = Array(512, "g_tokBindRole")
        self.scope["g_tokFind"] = str_array(14, "g_tokFind")
        self.scope["g_tokWho"] = Array(14, "g_tokWho")
        self.scope["g_roleName"] = str_array(1001, "g_roleName")
        self.notices: list[tuple[int, str]] = []
        self.grim_renders: list[int] = []
        self.teams: dict[int, int] = {}
        self.compiled = {name: Parser(tokenize(code_body(name))).parse_program() for name in FUNCS}
        self.funcs: dict[str, object] = {
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
            "BOTC_RoleTeam": lambda r: self.teams.get(r, 0),
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleNameSafe": lambda r: str(self.scope["g_roleName"].get(r))
            if 0 <= r <= 1000
            else "未定",
            "StringCompare": gal_string_compare,
            "StringFind": gal_string_find,
            "IntToString": lambda value: str(value),
            "BOTC_Notice": self.notice,
            "BOTC_NoticeKeep": self.notice,
            "BOTC_NameStr": lambda seat: f"座位{seat - 1}",
            "BOTC_GrimRender": lambda ob: self.grim_renders.append(ob),
            # 【V4】放置 / 撤销后的能力分派（死亡档落账）。V3 用例只看标记翻转，
            #   这里给空转替身，死亡自动化本身由 test_custom_token_death.py 覆盖。
            "BOTC_CustomTokApply": lambda q, t, on: None,
            # 【V5】放置入口按能力档分派复活档前要读 BOTC_TokKindOf；复活自动化由
            #   test_custom_token_revive.py 覆盖，这里同样只给空转替身。
            "BOTC_TokKindOf": lambda t: int(self.scope["g_tokKind"].get(t)) if 0 <= t < 512 else 0,
            "BOTC_CustomReviveApply": lambda q, t: None,
            # 【V6】放置入口在写入之前统一问一次「无神论者拦不拦」；拦截本身由
            #   test_custom_token_impair.py / test_atheist_impair_guard.py 覆盖，这里不拦。
            "BOTC_AtheistBlockTokAdd": lambda ob, seat, t: False,
            "BOTC_AtheistImpairNotice": lambda seat, kind, t: None,
        }
        for name in FUNCS:
            self.funcs[name] = self._make(name)
        self.scope["g_tokWho"].set(TELLER, SEAT)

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

    # ── 分配（直接写 V2 分配结果，V2 自身另有 test_custom_token_alloc.py）──
    def assign(self, rows) -> None:
        """rows = [(角色 ID, 阵营, 角色名, [token 名, ...]), ...]，按给定顺序连续占槽。"""
        n = 0
        for role, team, role_name, token_names in rows:
            self.teams[role] = team
            self.scope["g_roleName"].set(role, role_name)
            for index, name in enumerate(token_names):
                token = CUSTOM + n
                self.scope["g_tokName"].set(token, name)
                self.scope["g_tokShort"].set(token, name)
                self.scope["g_tokIcon"].set(token, f"botc_role{role}.dds")
                self.scope["g_tokRole"].set(token, role)
                self.scope["g_tokBindRole"].set(token, role)
                self.scope["g_tokKind"].set(token, 0)
                n = n + 1
        self.scope["g_cTokN"] = n

    def set_kind(self, token: int, kind: int) -> None:
        self.scope["g_tokKind"].set(token, kind)

    # ── 查询 ───────────────────────────────────────────────────
    def live(self, token: int) -> bool:
        return bool(self.call("BOTC_TokCustomLive", token))

    def tab_shown(self) -> bool:
        return bool(self.call("BOTC_TokCustomTabShown"))

    def cell(self, ob: int, index: int) -> int:
        return int(self.call("BOTC_TokCellOf", ob, index))

    def page_map(self, ob: int, page: int) -> int:
        return int(self.call("BOTC_TokCustomPageMap", ob, page))

    def page_cells(self, ob: int) -> list[int]:
        return [self.cell(ob, i) for i in range(35)]

    def marked(self, ob: int, seat: int, token: int) -> bool:
        return bool(self.call("BOTC_TokGet", ob, seat, token))

    def toggle(self, ob: int, token: int) -> None:
        self.call("BOTC_TokCustomToggle", ob, token)

    def raw_custom_slot(self, ob: int, seat: int, local: int) -> bool:
        return bool(self.scope["g_cTokOn"].get((((ob * 14) + seat) * 256) + local))


def gal_string_compare(left: str, right: str, ignore_case: bool = True) -> int:
    a = left.lower() if ignore_case else left
    b = right.lower() if ignore_case else right
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def gal_string_find(text: str, key: str, case_sensitive: bool = False) -> int:
    haystack = text if case_sensitive else text.lower()
    needle = key if case_sensitive else key.lower()
    position = haystack.find(needle)
    return position + 1 if position >= 0 else 0


class TabTests(unittest.TestCase):
    """① 第 8 页签：数量、文字、映射与出现条件。"""

    def setUp(self) -> None:
        self.h = PanelHarness()

    def test_bottom_row_has_ten_buttons(self) -> None:
        build = raw_body("BOTC_BuildTok")
        self.assertIn("q = 10;", build)
        self.assertIn('g_tokClear = BOTC_NewButton(g_tokDlg, bw, 36, bx, 562, "清除全部");', build)
        self.assertIn('g_tokClose = BOTC_NewButton(g_tokDlg, bw, 36, bx, 562, "关闭");', build)
        self.assertIn("if (t == 8) {", build)
        self.assertIn("if (t == 9) {", build)
        self.assertIn("BOTC_TokTabName(BOTC_TokTabFilter(t))", build)
        self.assertEqual(declared_capacity("g_tokTabBtn"), 9)

    def test_filter_mapping_covers_eight_tabs(self) -> None:
        expected = [7, 1, 2, 3, 4, 5, 6, 8]
        for index, value in enumerate(expected):
            with self.subTest(index=index):
                self.assertEqual(int(self.h.call("BOTC_TokTabFilter", index)), value)
        self.assertEqual(str(self.h.call("BOTC_TokTabName", 8)), "自定义")
        self.assertEqual(str(self.h.call("BOTC_TokTabName", 7)), "全部")

    def test_tab_requires_board7_and_allocation(self) -> None:
        self.assertFalse(self.h.tab_shown())              # g_cTokN = 0
        self.h.assign([(301, 0, "甲", ["甲一"])])
        self.assertTrue(self.h.tab_shown())
        self.h.scope["g_board"] = 1
        self.assertFalse(self.h.tab_shown())              # 非板 7
        self.h.scope["g_board"] = 7
        self.h.scope["g_tokFake"] = True
        self.assertFalse(self.h.tab_shown())              # 伪造魔典不提供这一页
        self.h.scope["g_tokFake"] = False
        self.assertTrue(self.h.tab_shown())

    def test_only_allocated_slots_are_live(self) -> None:
        self.h.assign([(301, 0, "甲", ["甲一", "甲二"])])
        self.assertTrue(self.h.live(CUSTOM))
        self.assertTrue(self.h.live(CUSTOM + 1))
        self.assertFalse(self.h.live(CUSTOM + 2))         # 未分配
        self.assertFalse(self.h.live(447))                # 自定义区间末尾但未分配
        self.assertFalse(self.h.live(448))                # DLC 预留
        self.assertFalse(self.h.live(255))                # 内置块
        self.h.scope["g_tokName"].set(CUSTOM, "")         # 名字被清空 = 空槽
        self.assertFalse(self.h.live(CUSTOM))


class PageMapTests(unittest.TestCase):
    """② 格位映射：一页 35 格，翻页 / 切页都不串格。"""

    def setUp(self) -> None:
        self.h = PanelHarness()

    def test_first_page_maps_first_35_tokens(self) -> None:
        names = [f"丙{i}" for i in range(40)]
        self.h.assign([(301, 0, "甲", names)])
        self.assertEqual(self.h.page_map(TELLER, 1), 1)
        cells = self.h.page_cells(TELLER)
        self.assertEqual(cells, [CUSTOM + i for i in range(35)])

    def test_second_page_has_no_residue_from_first(self) -> None:
        names = [f"丙{i}" for i in range(40)]
        self.h.assign([(301, 0, "甲", names)])
        self.h.page_map(TELLER, 1)
        self.assertEqual(self.h.page_map(TELLER, 2), 2)
        cells = self.h.page_cells(TELLER)
        self.assertEqual(cells[:5], [CUSTOM + 35 + i for i in range(5)])
        self.assertEqual(cells[5:], [-1] * 30)            # 其余 30 格必须是空格
        # 翻回第 1 页仍然正确（不会被第 2 页的格位带歪）
        self.h.page_map(TELLER, 1)
        self.assertEqual(self.h.page_cells(TELLER), [CUSTOM + i for i in range(35)])

    def test_page_over_range_is_clamped(self) -> None:
        self.h.assign([(301, 0, "甲", ["甲一", "甲二"])])
        self.assertEqual(self.h.page_map(TELLER, 9), 1)
        self.assertEqual(self.h.page_cells(TELLER)[:2], [CUSTOM, CUSTOM + 1])
        self.assertEqual(self.h.page_cells(TELLER)[2:], [-1] * 33)
        self.assertEqual(self.h.page_map(TELLER, 0), 1)

    def test_cell_reset_clears_the_table(self) -> None:
        self.h.assign([(301, 0, "甲", ["甲一"])])
        self.h.page_map(TELLER, 1)
        self.assertEqual(self.h.cell(TELLER, 0), CUSTOM)
        self.h.call("BOTC_TokCellReset", TELLER)
        self.assertEqual(self.h.page_cells(TELLER), [-1] * 35)

    def test_each_observer_has_its_own_cells(self) -> None:
        self.h.assign([(301, 0, "甲", ["甲一"])])
        self.h.page_map(TELLER, 1)
        self.h.page_map(PLAYER, 1)
        self.assertEqual(self.h.cell(TELLER, 0), CUSTOM)
        self.assertEqual(self.h.cell(PLAYER, 0), CUSTOM)
        self.h.call("BOTC_TokCellReset", PLAYER)
        self.assertEqual(self.h.cell(PLAYER, 0), -1)
        self.assertEqual(self.h.cell(TELLER, 0), CUSTOM)   # 别人清表不影响自己

    def test_search_filters_cells(self) -> None:
        self.h.assign([(301, 0, "甲", ["甲一", "乙一"]), (302, 1, "乙", ["乙二"])])
        self.h.scope["g_tokFind"].set(TELLER, "乙")
        self.h.page_map(TELLER, 1)
        cells = [value for value in self.h.page_cells(TELLER) if value >= 0]
        self.assertEqual(cells, [CUSTOM + 1, CUSTOM + 2])

    def test_order_follows_team_then_role_name(self) -> None:
        # 分配顺序是「爪牙 320 → 镇民 310 → 外来者 330」，面板顺序必须是镇民 → 外来者 → 爪牙
        self.h.assign([
            (320, 2, "丙爪", ["丙爪一"]),
            (310, 0, "甲镇", ["甲镇一"]),
            (330, 1, "乙外", ["乙外一"]),
        ])
        self.h.page_map(TELLER, 1)
        cells = [value for value in self.h.page_cells(TELLER) if value >= 0]
        self.assertEqual(cells, [CUSTOM + 1, CUSTOM + 2, CUSTOM])


class PlaceTests(unittest.TestCase):
    """③ 放置 / 撤销：仅说书人，只翻转标记。"""

    def setUp(self) -> None:
        self.h = PanelHarness()
        self.h.assign([(301, 0, "甲", ["甲一", "甲二"])])

    def test_teller_places_then_removes(self) -> None:
        self.h.toggle(TELLER, CUSTOM)
        self.assertTrue(self.h.marked(TELLER, SEAT, CUSTOM))
        self.assertTrue(self.h.raw_custom_slot(TELLER, SEAT, 0))
        self.assertEqual(self.h.grim_renders, [TELLER])
        self.assertEqual(len(self.h.notices), 1)
        self.h.toggle(TELLER, CUSTOM)
        self.assertFalse(self.h.marked(TELLER, SEAT, CUSTOM))
        self.assertEqual(self.h.grim_renders, [TELLER, TELLER])
        self.assertEqual(len(self.h.notices), 2)

    def test_two_tokens_on_one_seat_do_not_overwrite_each_other(self) -> None:
        self.h.toggle(TELLER, CUSTOM)
        self.h.toggle(TELLER, CUSTOM + 1)
        self.assertTrue(self.h.marked(TELLER, SEAT, CUSTOM))
        self.assertTrue(self.h.marked(TELLER, SEAT, CUSTOM + 1))

    def test_player_side_is_rejected_with_notice(self) -> None:
        self.h.toggle(PLAYER, CUSTOM)
        self.assertFalse(self.h.marked(PLAYER, SEAT, CUSTOM))
        self.assertFalse(self.h.raw_custom_slot(PLAYER, SEAT, 0))
        self.assertEqual(len(self.h.notices), 1)
        self.assertEqual(self.h.notices[0][0], PLAYER)
        self.assertEqual(self.h.grim_renders, [])
        self.assertIn("仅说书人可放置 / 撤销自定义 token。", raw_body("BOTC_TokCustomToggle"))

    def test_unallocated_token_is_ignored(self) -> None:
        self.h.toggle(TELLER, CUSTOM + 5)
        self.h.toggle(TELLER, 448)
        self.h.toggle(TELLER, 7)
        self.assertEqual(self.h.notices, [])
        self.assertEqual(self.h.grim_renders, [])
        for local in range(8):
            self.assertFalse(self.h.raw_custom_slot(TELLER, SEAT, local))

    def test_kind0_only_flips_the_mark(self) -> None:
        self.h.set_kind(CUSTOM, 0)
        self.h.toggle(TELLER, CUSTOM)
        # 记录里只有这一枚标记被写，其余槽位（含内置块）一律没动
        self.assertEqual(sum(1 for value in self.h.scope["g_cTokOn"].data if value), 1)
        self.assertEqual(sum(1 for value in self.h.scope["g_tokOn"].data if value), 0)
        self.assertEqual(int(self.h.scope["g_tokKind"].get(CUSTOM)), 0)

    def test_toggle_body_touches_no_gameplay_system(self) -> None:
        body = code_body("BOTC_TokCustomToggle")
        for forbidden in (
            "BOTC_ClearDeath",
            "BOTC_SyncDeathFromTok",
            "BOTC_DeathToggle",
            "BOTC_SeatImpaired",
            "BOTC_RestoreOneShot",
            "BOTC_CheckWin",
            "BOTC_SeatDead",
            "g_deadKind",
            "g_deadPending",
        ):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)


class CoexistTests(unittest.TestCase):
    """④ 与既有 0..255 token 共存，互不覆盖。"""

    def setUp(self) -> None:
        self.h = PanelHarness()
        self.h.assign([(301, 0, "甲", ["甲一"])])
        self.h.scope["g_tokWho"].set(TELLER, SEAT)

    def test_builtin_and_custom_marks_coexist(self) -> None:
        self.h.call("BOTC_TokSet", TELLER, SEAT, 7, True)
        self.h.toggle(TELLER, CUSTOM)
        self.assertTrue(self.h.marked(TELLER, SEAT, 7))
        self.assertTrue(self.h.marked(TELLER, SEAT, CUSTOM))
        self.h.toggle(TELLER, CUSTOM)
        self.assertTrue(self.h.marked(TELLER, SEAT, 7))   # 撤销自定义不动内置
        self.assertFalse(self.h.marked(TELLER, SEAT, CUSTOM))

    def test_custom_block_never_aliases_the_next_seat(self) -> None:
        self.h.call("BOTC_TokSet", TELLER, SEAT, CUSTOM, True)
        self.assertTrue(self.h.marked(TELLER, SEAT, CUSTOM))
        for offset in range(1, 4):
            with self.subTest(seat=SEAT + offset):
                self.assertFalse(self.h.marked(TELLER, SEAT + offset, CUSTOM))

    def test_kind0_isolation_source_rules(self) -> None:
        """读 g_cTokOn / g_tokKind 的函数只能来自存储、分配、清理与访问器。"""
        whitelist = {
            "BOTC_CustomTokAlloc",
            "BOTC_CustomTokRelease",
            "BOTC_GrimClearAllRows",
            "BOTC_GrimInitData",
            "BOTC_GrimResetPerPlayer",
            "BOTC_ResetGameVars",
            "BOTC_SeatSwap",
            "BOTC_TellerHandover",
            "BOTC_TokClearAll",
            "BOTC_TokGet",
            "BOTC_TokKindOf",
            "BOTC_TokSet",
        }
        clean = load_clean()
        readers = set()
        for match in FUNCTION_DEF.finditer(clean):
            name = match.group(1)
            opening = match.end() - 1
            closing = matching_brace(clean, opening)
            if closing < 0:
                continue
            body = clean[opening + 1 : closing]
            if "g_cTokOn" in body or "g_tokKind" in body:
                readers.add(name)
        self.assertEqual(readers - whitelist, set())
        # 判定函数一律按 kind 之外的既有口径走，不能无条件读自定义块
        for name in (
            "BOTC_SeatDead",
            "BOTC_PendingRevive",
            "BOTC_TokIsImpairTok",
            "BOTC_SeatHasImpairMark",
            "BOTC_SeatIsDrunkRaw",
            "BOTC_SeatIsPoisonedOther",
            "BOTC_IsDeathTok",
            "BOTC_DeathTokClearOthers",
        ):
            with self.subTest(function=name):
                body = code_body(name)
                self.assertNotIn("g_cTokOn", body)
                self.assertNotIn("g_tokKind", body)
                self.assertNotIn("BOTC_TokCustomLive", body)


class WiringTests(unittest.TestCase):
    """⑤ 接线：翻页 / 点选 / 魔典小格 / 座位信息 / 换局清理。"""

    def test_click_routes_through_cell_table(self) -> None:
        click = raw_body("BOTC_TokClick")
        self.assertIn("for (q = 0; q < 8; q += 1) {", click)
        self.assertIn("g_tokFilter[p] = BOTC_TokTabFilter(q);", click)
        self.assertIn("BOTC_TokCellOf(p, q)", click)
        self.assertLess(click.index("g_tokFilter[p] == 8"), click.index("BOTC_TokCellOf(p, q)"))

    def test_panel_render_resets_cells_and_branches_to_custom_page(self) -> None:
        body = raw_body("BOTC_TokRender")
        self.assertIn("BOTC_TokCustomTabShown()", body)
        self.assertIn("BOTC_TokCustomRender(ob);", body)
        self.assertIn("BOTC_TokCellReset(ob);", body)
        self.assertLess(body.index("BOTC_TokCellReset(ob);"), body.index("BOTC_TokMatch(ob, t)"))
        self.assertIn("for (n = 0; n < 8; n += 1) {", body)

    def test_custom_render_uses_bound_role_icon_and_short_name(self) -> None:
        body = raw_body("BOTC_TokCustomRender")
        self.assertIn("BOTC_TokCellOf(ob, i)", body)
        self.assertIn("libNtve_gf_SetDialogItemImage(g_tokIconCtl[i], g_tokIcon[t], PlayerGroupSingle(ob));", body)
        self.assertIn("g_tokShort[t]", body)
        self.assertIn("BOTC_TokCustomTabShown()", body)

    def test_toggle_dispatches_custom_block_before_stride_code(self) -> None:
        toggle = raw_body("BOTC_TokToggle")
        self.assertIn("idx >= c_tokCustomMin", toggle)
        self.assertIn("BOTC_TokCustomToggle(ob, idx);", toggle)
        self.assertLess(toggle.index("idx >= c_tokCustomMin"), toggle.index("BOTC_TokMarkedFor"))
        at = raw_body("BOTC_TokToggleAt")
        self.assertIn("if (t >= c_tokCustomMin) {", at)
        self.assertLess(at.index("t >= c_tokCustomMin"), at.index("g_tokFake"))

    def test_grim_chips_scan_the_custom_block(self) -> None:
        body = raw_body("BOTC_GrimRender")
        self.assertIn("t < c_tokIdCap", body)
        self.assertIn("BOTC_TokGet(src, q, t)", body)
        self.assertIn("if (snap || fake) {", body)

    def test_seat_dump_lists_custom_tokens(self) -> None:
        body = raw_body("BOTC_SeatDump")
        self.assertIn("BOTC_TokCustomOrderBuild();", body)
        self.assertIn("BOTC_TokGet(g_teller, q, t)", body)

    def test_new_game_resets_cell_table(self) -> None:
        body = raw_body("BOTC_GrimClearAllRows")
        self.assertIn("BOTC_TokCellReset(ob);", body)
        self.assertIn("g_tokCOrderN = 0;", body)

    def test_clear_all_counts_custom_block(self) -> None:
        body = raw_body("BOTC_TokClearAll")
        self.assertIn("c_tokCustomMin + g_cTokN", body)
        self.assertIn("g_cTokOn[(((ob * 14) + g_tokWho[ob]) * 256) + t] = false;", body)

    def test_custom_token_stays_out_of_fake_grim(self) -> None:
        for name in ("BOTC_TokHidden", "BOTC_IsHiddenTok"):
            with self.subTest(function=name):
                body = raw_body(name)
                self.assertLess(body.index("t >= c_tokCustomMin"), body.index("t < 0 || t > 255"))
        self.assertIn("g_tokFake", raw_body("BOTC_TokCustomTabShown"))


if __name__ == "__main__":
    unittest.main()
