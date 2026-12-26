"""自定义角色夜序改造回归检查（2026-12-20）。

覆盖用户拍板的 8 条结论：
  1. 同一数字位次的内置角色整组前 / 后插入，不能插进组内两人之间；
  2. 旧自定义角色没有任何设置时不自动唤醒（旧 nm / ab 已整体删除）；
  3. 备份机制已取消，不再为插入位置设计 nfp / nop 之类的备份键；
  4. 插入数据只覆盖当前剧本已勾选且可见的自定义角色（读档 / 存档 / 清理同口径）；
  5. 预览「恢复默认」= 各侧回到底部并保持插入；
  6. 剧本页只做预览，进游戏后按实际顺序出现在夜间顺序表；
  7. 分享码不涉及自定义角色与夜序；
  8. 编码 base × 100 + sub、默认底部、首夜 / 其他夜各自独立。

核心编码 / 键层 / 排序函数用 galaxy_lite 直接跑脚本里的真实函数体；
bank 读写与旧字段删除这类接线做源码结构断言。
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

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

CUSTOM_MIN = 301
CUSTOM_MAX = 500
ROLE_ID_MAX = 1000
TELLER = 2

# 测试用的内置位次表（只挑几个稳定位次，避免依赖整张官方表）
BUILTIN_FIRST = {0: 53, 1: 25, 2: 53, 3: 6, 4: 53, 5: 46, 6: 70, 38: 15, 56: 6}
BUILTIN_OTHER = {0: 94, 1: 25, 2: 94, 3: 3, 4: 94, 5: 46, 6: 70, 21: 46, 65: 30, 66: 31}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def _function_span(name: str) -> tuple[int, int]:
    """在遮罩后的源码里定位函数体区间；遮罩保持长度不变，区间可直接套回原文。"""
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body(name: str) -> str:
    """函数体（注释和字符串已遮罩），用于结构断言。"""
    start, end = _function_span(name)
    return clean_source()[start:end]


def function_params(name: str) -> list[str]:
    """函数形参名（Galaxy 只有按值传递的基本类型，测试里直接当局部变量用）。"""
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start():match.end()]
        inner = signature[signature.index("(") + 1:signature.rindex(")")]
        names = []
        for part in inner.split(","):
            part = part.strip()
            if not part:
                continue
            names.append(part.split()[-1])
        return names
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_raw(name: str) -> str:
    """函数体原文（保留字符串字面量），用于 bank 键名之类断言。"""
    start, end = _function_span(name)
    return load_script()[start:end]


_CONSTS: dict[str, int] = {}


_STRING_RE = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def strip_comments_keep_strings(text: str) -> str:
    """遮罩注释、保留字符串字面量：galaxy_lite 跑 bank 键拼接和提示语时需要字符串。"""
    saved: list[str] = []

    def _keep(match: re.Match[str]) -> str:
        saved.append(match.group())
        return f"\x00{len(saved) - 1}\x00"

    masked = mask_galaxy_comments_and_strings(_STRING_RE.sub(_keep, text))
    return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], masked)


def function_code(name: str) -> str:
    """函数体原文（注释遮罩、字符串保留），可直接交给 galaxy_lite 执行。"""
    start, end = _function_span(name)
    return strip_comments_keep_strings(load_script()[start:end])


def const_int(name: str) -> int:
    """脚本里的 const int（分页 / 面板尺寸常量），测试与解释器共用同一份取值。"""
    if name not in _CONSTS:
        match = re.search(rf"const int\s+{name}\s*=\s*(-?\d+);", load_script())
        if match is None:
            raise AssertionError(f"脚本里找不到常量 {name}")
        _CONSTS[name] = int(match.group(1))
    return _CONSTS[name]


class Harness:
    """把脚本里的真实函数接进 galaxy_lite：叶子函数用 Python 替身，其余跑真实函数体。"""

    REAL_FUNCS = (
        "BOTC_CInsGet",
        "BOTC_CInsSet",
        "BOTC_CInsClear",
        "BOTC_CInsKeyOk",
        "BOTC_OrdBuiltinMax",
        "BOTC_CInsFreeSub",
        "BOTC_CInsDefaultKey",
        "BOTC_CInsRestoreDefault",
        "BOTC_CInsMove",
        "BOTC_CustomOrdBuild",
        "BOTC_CustomOrdBase",
        "BOTC_OrdKeyOf",
        "BOTC_OrdSeqBuild",
        "BOTC_WakeKeyOfSeat",
        # 【夜序预览面板 · 分页】（2026-12-20 / 2026-12-22）
        "BOTC_CPvPages",
        "BOTC_CPvPageStart",
        "BOTC_CPvPage",
    )

    def __init__(self, night: int = 2) -> None:
        self.night = night
        self.selected: set[int] = set()
        self.hidden: set[int] = set()
        self.scope: dict = {
            "c_roleBuiltinMin": 0,
            "c_roleCustomMin": CUSTOM_MIN,
            "c_roleCustomMax": CUSTOM_MAX,
            "c_roleIdMax": ROLE_ID_MAX,
            "g_nightNum": night,
            "g_teller": TELLER,
            "g_cInsFirst": Array(ROLE_ID_MAX + 1, "g_cInsFirst"),
            "g_cInsOther": Array(ROLE_ID_MAX + 1, "g_cInsOther"),
            "g_cOrdFirstKey": Array(ROLE_ID_MAX + 1, "g_cOrdFirstKey"),
            "g_cOrdOtherKey": Array(ROLE_ID_MAX + 1, "g_cOrdOtherKey"),
            "g_csel": Array(ROLE_ID_MAX + 1, "g_csel"),
            "g_ordShow": Array(ROLE_ID_MAX + 1, "g_ordShow"),
            "g_ordSeqRole": Array(512, "g_ordSeqRole"),
            "g_ordSeqKey": Array(512, "g_ordSeqKey"),
            "g_ordSeqN": 0,
            "g_ordMoveRole": Array(512, "g_ordMoveRole"),
            "g_ordMoveBase": Array(512, "g_ordMoveBase"),
            "g_noAllFirst": Array(ROLE_ID_MAX + 1, "g_noAllFirst"),
            "g_noAllOther": Array(ROLE_ID_MAX + 1, "g_noAllOther"),
            "g_mark": Array(14 * 14, "g_mark"),
            # 【夜序预览面板】（2026-12-20 / 2026-12-22）：翻页与关闭保存用到的状态
            "g_cPvShift": Array(2, "g_cPvShift"),
            "g_cPvRows": Array(2, "g_cPvRows"),
            "g_cPvSel": Array(2, "g_cPvSel"),
            "g_cPvOpen": False,
            "g_cPvDirty": False,
            "g_customSlot": 0,
            # 面板常量：直接从脚本里取，改尺寸时测试自动跟上
            "c_pvVisRows": const_int("c_pvVisRows"),
            "c_pvRowsTop": const_int("c_pvRowsTop"),
        }
        # 测试里的内置角色 = 当前剧本里已勾选的内置角色（真实脚本按 g_csel 过滤）
        for role in set(BUILTIN_FIRST) | set(BUILTIN_OTHER):
            self.scope["g_csel"].set(role, True)
        for role, pos in BUILTIN_FIRST.items():
            self.scope["g_noAllFirst"].set(role, pos)
        for role, pos in BUILTIN_OTHER.items():
            self.scope["g_noAllOther"].set(role, pos)
        self.funcs: dict = {}
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self.funcs["BOTC_RoleIsCustom"] = lambda r: CUSTOM_MIN <= r <= CUSTOM_MAX
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        self.funcs["BOTC_CustomRoleVisible"] = lambda r: r not in self.hidden
        # 传奇 / 奇遇不进夜序预览（2026-12-23）；自定义角色默认按镇民处理。
        self.funcs["BOTC_RoleTeam"] = lambda r: 1
        self.funcs["BOTC_NightOrderRoleShown"] = self._real("BOTC_NightOrderRoleShown")
        self.funcs["BOTC_NoFirstOf"] = self._no_first
        self.funcs["BOTC_NoOtherOf"] = self._no_other
        self.funcs["BOTC_NightOrderOf"] = self._night_order_of
        self.funcs["BOTC_IsLunatic"] = lambda q: False
        # 自定义 token 分配（2026-12-26 V2）：BOTC_CustomOrdBuild 末尾会调一次幂等重算，
        #   与本文件的夜序用例无关，这里只需要能解析到同名函数。
        self.funcs["BOTC_CustomTokSync"] = lambda: None

    # ── 叶子替身：与脚本实现同口径 ────────────────────────────────
    def _no_first(self, role: int) -> int:
        if CUSTOM_MIN <= role <= CUSTOM_MAX:
            return self.call("BOTC_CustomOrdBase", role, 0)
        return self.scope["g_noAllFirst"].get(role)

    def _no_other(self, role: int) -> int:
        if CUSTOM_MIN <= role <= CUSTOM_MAX:
            return self.call("BOTC_CustomOrdBase", role, 1)
        return self.scope["g_noAllOther"].get(role)

    def _night_order_of(self, seat: int) -> int:
        role = self.scope["g_mark"].get((TELLER * 14) + seat) - 1
        if role < 0:
            return 0
        if self.night <= 1:
            return self._no_first(role)
        return self._no_other(role)

    def _real(self, name: str):
        params = function_params(name)
        body = function_code(name)

        def wrapper(*args):
            # 形参按调用绑定到本层 frame：Galaxy 里参数是局部量，
            # 不能写进共享 scope，否则被调函数会覆盖调用者的同名参数。
            return run_function_body(body, self.scope, self.funcs, params=params, args=args)

        return wrapper

    def call(self, name: str, *args):
        if name not in self.funcs:
            # 每次调用都重新取参数绑定的真实函数体
            self.funcs[name] = self._real(name)
        return self.funcs[name](*args)

    # ── 便捷操作 ──────────────────────────────────────────────────
    def pick(self, *roles: int) -> None:
        for role in roles:
            self.selected.add(role)
            self.scope["g_csel"].set(role, True)

    def insert(self, role: int, side: int, key: int) -> None:
        arr = "g_cInsFirst" if side == 0 else "g_cInsOther"
        self.scope[arr].set(role, key)

    def key(self, role: int, side: int) -> int:
        return self.scope["g_cInsFirst" if side == 0 else "g_cInsOther"].get(role)

    def seq(self, side: int) -> list[tuple[int, int]]:
        for role in range(0, ROLE_ID_MAX + 1):
            if not self.scope["g_csel"].get(role):
                continue
            self.scope["g_ordShow"].set(role, True)
        self.call("BOTC_OrdSeqBuild", side)
        n = self.scope["g_ordSeqN"]
        return [
            (self.scope["g_ordSeqRole"].get(i), self.scope["g_ordSeqKey"].get(i))
            for i in range(n)
        ]

    # ── 假 bank：键 = (section, key)，值 = int ──────────────────────
    def install_bank(self) -> None:
        self.bank: dict[tuple[str, str], int] = {}
        self.funcs["BankValueSetFromInt"] = lambda bk, sec, k, v: self.bank.__setitem__((sec, k), int(v))
        self.funcs["BankValueGetAsInt"] = lambda bk, sec, k: self.bank.get((sec, k), 0)
        self.funcs["BankKeyExists"] = lambda bk, sec, k: (sec, k) in self.bank
        self.funcs["BankKeyRemove"] = lambda bk, sec, k: self.bank.pop((sec, k), None)
        self.funcs["IntToString"] = lambda v: str(v)

    def save_ins(self, sec: str = "custom3") -> None:
        self.call("BOTC_CustomInsSave", "ME", sec)

    def load_ins(self, sec: str = "custom3") -> None:
        self.call("BOTC_CustomInsLoad", "ME", sec)


class EncodingTests(unittest.TestCase):
    """base × 100 + sub 的编码 / 解码。"""

    def test_key_validation(self) -> None:
        h = Harness()
        self.assertTrue(h.call("BOTC_CInsKeyOk", 5350))
        self.assertTrue(h.call("BOTC_CInsKeyOk", 5310))
        self.assertTrue(h.call("BOTC_CInsKeyOk", 5390))
        self.assertFalse(h.call("BOTC_CInsKeyOk", 0))
        self.assertFalse(h.call("BOTC_CInsKeyOk", 53))
        self.assertFalse(h.call("BOTC_CInsKeyOk", 5300))
        self.assertFalse(h.call("BOTC_CInsKeyOk", -5350))

    def test_decode_base(self) -> None:
        h = Harness()
        h.pick(301)
        h.insert(301, 0, 5349)
        h.insert(301, 1, 5151)
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.call("BOTC_CustomOrdBase", 301, 0), 53)
        self.assertEqual(h.call("BOTC_CustomOrdBase", 301, 1), 51)

    def test_builtin_key_is_position_times_100_plus_50(self) -> None:
        h = Harness()
        self.assertEqual(h.call("BOTC_OrdKeyOf", 0, 0), 5350)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 0, 1), 9450)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 21, 1), 4650)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 6, 0), 7050)

    def test_no_insert_means_no_key(self) -> None:
        """拍板 2：没有任何设置的自定义角色不自动唤醒。"""
        h = Harness()
        h.pick(301)
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 0), 0)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 1), 0)


class LegendaryMiraclePreviewTests(unittest.TestCase):
    """传奇（team 4）/ 奇遇（team 5）不进夜序预览，内置与自定义同口径（2026-12-23）。"""

    def test_panel_filters_every_custom_source(self) -> None:
        block = function_body("BOTC_CPvRenderSide")
        # 已插入那一栏 / 未加入（extraN）计数 / 「＋ 未加入」行三处都要过滤。
        self.assertGreaterEqual(block.count("BOTC_NightOrderRoleShown("), 3)

    def test_story_panel_filters_every_role_source(self) -> None:
        block = function_body("BOTC_NightOrderShowSet")
        self.assertGreaterEqual(block.count("BOTC_NightOrderRoleShown("), 3)


class DefaultBottomTests(unittest.TestCase):
    def test_default_bottom_is_last_builtin_base(self) -> None:
        h = Harness()
        # 其他夜内置最大位次 = 94（洗衣妇）；首夜 = 70
        self.assertEqual(h.call("BOTC_CInsDefaultKey", 1), 9451)
        self.assertEqual(h.call("BOTC_CInsDefaultKey", 0), 7051)

    def test_default_bottom_stacks(self) -> None:
        h = Harness()
        h.pick(301, 302)
        h.insert(301, 1, h.call("BOTC_CInsDefaultKey", 1))
        h.insert(302, 1, h.call("BOTC_CInsDefaultKey", 1))
        self.assertEqual(h.key(301, 1), 9451)
        self.assertEqual(h.key(302, 1), 9452)

    def test_sentinel_base_when_side_has_no_builtin(self) -> None:
        h = Harness()
        for role in list(BUILTIN_FIRST):
            h.scope["g_noAllFirst"].set(role, 0)
        h.scope["g_noAllFirst"] = Array(ROLE_ID_MAX + 1, "g_noAllFirst")
        self.assertEqual(h.call("BOTC_CInsDefaultKey", 0), 151)


class GroupOrderTests(unittest.TestCase):
    """拍板 1：同位次内置角色整组在前 / 在后，不能插进组内。"""

    def _setup(self) -> Harness:
        h = Harness()
        # 位次 53 有四个人（0/2/4），位次 94 有四个人（0/2/4）
        h.pick(301, 302, 303)
        h.insert(301, 1, 9410)   # 插在 94 这一组之前
        h.insert(302, 1, 9451)   # 插在 94 这一组之后
        h.insert(303, 1, 9551)   # 插在 95 之后（95 没有内置角色）
        h.call("BOTC_CustomOrdBuild")
        return h

    def test_before_group(self) -> None:
        h = self._setup()
        seq = [role for role, _ in h.seq(1)]
        self.assertLess(seq.index(301), seq.index(0))

    def test_after_group(self) -> None:
        h = self._setup()
        seq = [role for role, _ in h.seq(1)]
        self.assertGreater(seq.index(302), seq.index(4))
        self.assertLess(seq.index(301), seq.index(0))

    def test_group_stays_contiguous(self) -> None:
        h = self._setup()
        seq = [role for role, _ in h.seq(1)]
        group = [r for r in seq if r in (0, 2, 4)]
        self.assertEqual(group, [0, 2, 4])

    def test_move_crosses_whole_group(self) -> None:
        """上移一次跨过整组，不会落到组内两人之间。"""
        h = Harness()
        h.pick(301)
        h.insert(301, 1, 9451)   # 94 这一组之后
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsMove", 1, 301, -1)
        seq = [role for role, _ in h.seq(1)]
        group = [r for r in seq if r in (0, 2, 4)]
        self.assertEqual(group, [0, 2, 4])
        self.assertLess(seq.index(301), seq.index(group[0]))

    def test_move_down_goes_after_group(self) -> None:
        h = Harness()
        h.pick(301)
        h.insert(301, 1, 9410)   # 94 这一组之前
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsMove", 1, 301, 1)
        seq = [role for role, _ in h.seq(1)]
        self.assertGreater(seq.index(301), max(seq.index(r) for r in (0, 2, 4)))

    def test_move_keeps_relative_order_of_other_custom(self) -> None:
        h = Harness()
        h.pick(301, 302)
        h.insert(301, 1, 9451)
        h.insert(302, 1, 9452)
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsMove", 1, 302, -1)
        seq = [role for role, _ in h.seq(1)]
        self.assertLess(seq.index(302), seq.index(301))
        # 两个自定义角色的键仍然合法且不重叠
        self.assertNotEqual(h.key(301, 1), h.key(302, 1))


class SideIndependenceTests(unittest.TestCase):
    def test_first_and_other_are_independent(self) -> None:
        h = Harness()
        h.pick(301)
        h.insert(301, 0, 2510)
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 0), 2510)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 1), 0)

    def test_night_switch_reads_its_own_side(self) -> None:
        h = Harness(night=1)
        h.pick(301)
        h.insert(301, 0, 2510)
        h.insert(301, 1, 9451)
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h._no_first(301), 25)
        self.assertEqual(h._no_other(301), 94)


class RestoreDefaultTests(unittest.TestCase):
    """拍板 6：恢复默认 = 各侧回到底部并保持插入，不是清空。"""

    def test_restore_moves_to_bottom_but_keeps_inserted(self) -> None:
        h = Harness()
        h.pick(301, 302, 303)
        h.insert(301, 1, 9410)
        h.insert(302, 1, 5151)
        h.insert(303, 0, 7051)
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsRestoreDefault")
        self.assertEqual(h.key(301, 1), 9451)
        self.assertEqual(h.key(302, 1), 9452)
        self.assertEqual(h.key(303, 1), 0)          # 另一侧仍未插入
        self.assertGreater(h.key(303, 0), 7000)     # 首夜仍保持插入
        assert h.key(301, 1) > 0

    def test_restore_does_not_touch_uninserted(self) -> None:
        h = Harness()
        h.pick(301, 302)
        h.insert(301, 0, 7051)
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsRestoreDefault")
        self.assertEqual(h.key(302, 0), 0)
        self.assertEqual(h.key(302, 1), 0)


class FilterTests(unittest.TestCase):
    """拍板 4：只认当前剧本已勾选且可见的自定义角色。"""

    def test_unselected_role_is_ignored(self) -> None:
        h = Harness()
        h.insert(301, 0, 5350)          # 未勾选
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 0), 0)

    def test_hidden_role_is_ignored(self) -> None:
        h = Harness()
        h.pick(301)
        h.hidden.add(301)
        h.insert(301, 0, 5350)
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.call("BOTC_OrdKeyOf", 301, 0), 0)

    def test_restore_default_only_covers_selected(self) -> None:
        h = Harness()
        h.pick(301)
        h.insert(301, 1, 9451)
        h.insert(302, 1, 9452)          # 未勾选
        h.call("BOTC_CustomOrdBuild")
        h.call("BOTC_CInsRestoreDefault")
        self.assertEqual(h.key(302, 1), 9452)


class PreviewMatchesWakeTests(unittest.TestCase):
    """预览顺序 = 实际唤醒顺序。"""

    def test_seat_wake_key_follows_preview(self) -> None:
        h = Harness(night=2)
        h.pick(301, 302)
        h.insert(301, 1, 9410)          # 94 这一组之前
        h.insert(302, 1, 9451)          # 94 这一组之后
        h.call("BOTC_CustomOrdBuild")
        # 座位：3 = 自定义 301，4 = 内置 0（94），5 = 自定义 302
        h.scope["g_mark"].set((TELLER * 14) + 3, 301 + 1)
        h.scope["g_mark"].set((TELLER * 14) + 4, 0 + 1)
        h.scope["g_mark"].set((TELLER * 14) + 5, 302 + 1)
        wake = sorted(
            (3, 4, 5), key=lambda q: h.call("BOTC_WakeKeyOfSeat", q)
        )
        self.assertEqual(wake, [3, 4, 5])
        seq = [role for role, _ in h.seq(1)]
        order = [role for role in seq if role in (301, 0, 302)]
        self.assertEqual(order, [301, 0, 302])

    def test_builtin_seat_keeps_sub_50(self) -> None:
        h = Harness(night=2)
        h.scope["g_mark"].set((TELLER * 14) + 3, 21 + 1)
        self.assertEqual(h.call("BOTC_WakeKeyOfSeat", 3), 4650)

    def test_custom_absent_key_returns_zero(self) -> None:
        h = Harness(night=2)
        h.pick(301)
        h.call("BOTC_CustomOrdBuild")
        h.scope["g_mark"].set((TELLER * 14) + 3, 301 + 1)
        self.assertEqual(h.call("BOTC_WakeKeyOfSeat", 3), 0)


class ManualOnlyRolePreviewTests(unittest.TestCase):
    """D5（2026-12-22 QA）：堤丰之首（111）预览排首夜第 1 位，实战永不自动唤醒。

    `g_noAllFirst[111] = 1` 参与 BOTC_OrdKeyOf 排序，但 BOTC_NightOrderOf() 对 111 特判返回 0。
    选择「预览侧过滤」：排序键返回 0，预览与实战同口径；夜序表与角色规格保留官方位次，
    role audit 与文档不用跟着改，实际结算也不受影响。
    """

    def harness(self) -> Harness:
        h = Harness(night=1)
        h.pick(111, 132)
        h.scope["g_noAllFirst"].set(111, 1)
        h.scope["g_noAllOther"].set(111, 56)
        h.scope["g_noAllFirst"].set(132, 4)
        h.scope["g_noAllOther"].set(132, 0)
        return h

    def test_no_preview_key_on_either_side(self) -> None:
        h = self.harness()
        self.assertEqual(h.call("BOTC_OrdKeyOf", 111, 0), 0, "首夜不排进预览")
        self.assertEqual(h.call("BOTC_OrdKeyOf", 111, 1), 0, "其他夜晚也不排")

    def test_not_in_preview_sequence(self) -> None:
        h = self.harness()
        self.assertNotIn(111, [role for role, _ in h.seq(0)])
        self.assertNotIn(111, [role for role, _ in h.seq(1)])

    def test_other_roles_keep_their_keys(self) -> None:
        # 只过滤仅手动唤醒的角色，同表其他位次不受影响。
        h = self.harness()
        self.assertEqual(h.call("BOTC_OrdKeyOf", 132, 0), 450)
        self.assertEqual(h.call("BOTC_OrdKeyOf", 0, 0), 5350)

    def test_preview_matches_the_wake_gate(self) -> None:
        # 口径一致性：BOTC_NightOrderOf() 对 111 恒返回 0，预览排序键也必须是 0。
        gate = function_body("BOTC_NightOrderOf")
        self.assertIn("if (r == 111) {", gate)
        self.assertIn("return 0;", gate)
        key = function_body("BOTC_OrdKeyOf")
        self.assertIn("if (r == 111) {", key)
        # 注释里点明与 BOTC_NightOrderOf 同口径（注释已遮罩，改看原文）
        self.assertIn("BOTC_NightOrderOf()", function_raw("BOTC_OrdKeyOf"))


class SourceWiringTests(unittest.TestCase):
    """接线类断言：bank 键、旧字段删除、排序点迁移、UI 入口。"""

    def test_no_legacy_nm_ab_anywhere(self) -> None:
        source = load_script()
        for gone in (
            "g_cRoleNightMode",
            "g_cRoleAbility",
            "BOTC_CCustomRoleNightApply",
            "BOTC_CMgrNight",
            "BOTC_CMgrAbility",
        ):
            self.assertFalse(gone in source, gone)
        # 旧键只在「清理」里出现，不再有写入 / 读取
        self.assertFalse('BankValueSetFromInt(bk, sec, "nm"' in source)
        self.assertFalse('BankValueSetFromInt(bk, sec, "ab"' in source)
        self.assertFalse('BankValueGetAsInt(bk, sec, "nm"' in source)
        self.assertFalse('BankValueGetAsInt(bk, sec, "ab"' in source)
        self.assertFalse('k = "nm" + IntToString' in source)
        self.assertFalse('k = "ab" + IntToString' in source)

    def test_legacy_keys_are_removed_on_save(self) -> None:
        raw = function_raw("BOTC_CRolesSaveBank")
        self.assertIn('"nm" + IntToString(r)', raw)
        self.assertIn('"ab" + IntToString(r)', raw)

    def test_insert_keys_saved_and_loaded(self) -> None:
        # 2026-12-20 收口：写盘 / 读档各只有一个入口，save / load 都走它
        self.assertIn("BOTC_CustomInsSave(bk, sec);", function_raw("BOTC_CustomSaveBank"))
        self.assertIn("BOTC_CustomInsLoad(bk, sec);", function_raw("BOTC_CustomBankApply"))
        save = function_raw("BOTC_CustomInsSave")
        self.assertIn('"nv"', save)
        self.assertIn('"nf" + IntToString(r), g_cInsFirst[r]', save)
        self.assertIn('"no" + IntToString(r), g_cInsOther[r]', save)
        load = function_raw("BOTC_CustomInsLoad")
        self.assertIn('"nf" + IntToString(r)', load)
        self.assertIn('"no" + IntToString(r)', load)
        # 读档 / 存档都按「已勾选且可见」过滤
        apply_body = function_body("BOTC_CustomBankApply")
        self.assertIn("BOTC_CInsClear();", apply_body)
        self.assertIn("BOTC_CustomInsLoad(bk, sec);", apply_body)
        # 过滤口径收口到两个 helper 里：读 / 写都按「已勾选且可见」
        self.assertIn("!g_csel[r] || !BOTC_CustomRoleVisible(r)", function_body("BOTC_CustomInsLoad"))
        self.assertIn("!g_csel[r] || !BOTC_CustomRoleVisible(r)", function_body("BOTC_CustomInsSave"))

    def test_no_backup_keys_for_insert(self) -> None:
        """拍板 3：备份机制已永久取消，不新增 nfp / nop 之类的备份键。"""
        source = load_script()
        for bad in ('"nfp"', '"nop"', '"pnf"', '"pno"', '"bnf"', '"bno"'):
            self.assertFalse(bad in source, bad)

    def test_delete_clears_insert(self) -> None:
        body = function_body("BOTC_CMgrDelete")
        self.assertIn("g_cInsFirst[r] = 0;", body)
        self.assertIn("g_cInsOther[r] = 0;", body)
        self.assertIn("BOTC_CustomOrdBuild();", body)
        raw = function_raw("BOTC_CMgrDelete")
        self.assertIn('"nf" + IntToString(r)', raw)
        self.assertIn('"no" + IntToString(r)', raw)

    def test_unpick_clears_insert(self) -> None:
        for name in ("BOTC_CustomToggle", "BOTC_CustomUnpick"):
            body = function_body(name)
            self.assertIn("g_cInsFirst[r] = 0;", body, name)
            self.assertIn("g_cInsOther[r] = 0;", body, name)

    def test_night_order_scores_use_x100(self) -> None:
        """所有夜序排序分都改成 ×100；残留的 ×10 只能是分数平均 / 字符串解析这类无关代码。"""
        source = load_script()
        leftovers = [
            line.strip()
            for line in source.splitlines()
            if re.search(r"\* 10(?![0-9])", line)
        ]
        for line in leftovers:
            self.assertNotIn("BOTC_NightOrder", line, line)
            self.assertNotIn("Ord", line, line)
            self.assertNotIn("Score", line, line)
            self.assertNotIn("cursor", line.lower(), line)
        self.assertFalse(re.search(r"(bestOrd|lmScore|mezOrd|hatOrd2) / 10\b", source))
        for good in (
            "BOTC_NightOrder(152) * 100",
            "BOTC_NightOrder(180) * 100",
            "(g_nightCursorOrd * 100) + 6",
            "g_nightCursorOrd = bestOrd / 100",
            "BOTC_WakeKeyOfSeat(q)",
        ):
            self.assertIn(good, source, good)

    def test_wake_keys_go_through_seat_layer(self) -> None:
        body = function_body("BOTC_AutoWakeNext")
        self.assertIn("BOTC_WakeKeyOfSeat(q)", body)
        # 非唤醒节点（小怪宝 / 军团 / 农夫）继续用自己的位次 + 固定 offset
        self.assertIn("(ord * 100) + 6", function_body("BOTC_NonWakeOrderStep"))

    def test_night_panel_uses_shared_sequence(self) -> None:
        body = function_body("BOTC_NightOrderRender")
        self.assertIn("BOTC_OrdSeqBuild(side)", body)
        # 2026-12-22：显示集合拆成独立函数（旧 172 边界把 173..180 整段截掉），
        # 面板仍然只读同一份 g_ordShow → BOTC_OrdSeqBuild 的口径。
        self.assertIn("BOTC_NightOrderShowSet(b);", body)
        self.assertIn("g_ordShow", function_body("BOTC_NightOrderShowSet"))

    def test_preview_entry_and_click_isolation(self) -> None:
        self.assertTrue('"夜序预览"' in load_script())
        body = function_body("BOTC_CustomClick")
        self.assertIn("if (g_cPvOpen) {", body)
        self.assertIn("return BOTC_CPvClick(p, c);", body)
        preview = function_body("BOTC_CPvClick")
        self.assertIn("if (p != g_teller) {", preview)
        self.assertIn("BOTC_CInsRestoreDefault();", preview)

    def test_share_code_untouched(self) -> None:
        body = function_body("BOTC_ShareBuild")
        self.assertNotIn("g_cInsFirst", body)
        self.assertNotIn("g_cInsOther", body)
        self.assertNotIn("BOTC_CustomOrdBuild", body)


class PagingTests(unittest.TestCase):
    """翻页按钮独占翻页（用户 2026-12-22：删除两侧竖直滚动条）。"""

    def _h(self, rows0: int = 40, rows1: int = 40) -> Harness:
        h = Harness()
        h.install_bank()
        h.scope["g_cPvOpen"] = True
        h.scope["g_cPvRows"].set(0, rows0)
        h.scope["g_cPvRows"].set(1, rows1)
        h.funcs["BOTC_CPvRender"] = lambda: None
        return h

    def test_pages_cover_whole_list(self) -> None:
        h = self._h()
        cases = {0: 1, 1: 1, 13: 1, 14: 1, 15: 2, 28: 2, 29: 3, 40: 3, 400: 29}
        for total, pages in cases.items():
            self.assertEqual(h.call("BOTC_CPvPages", total), pages, f"total={total}")

    def test_every_row_appears_on_some_page(self) -> None:
        h = self._h()
        for total in (1, 14, 15, 29, 40):
            seen: set[int] = set()
            for page in range(h.call("BOTC_CPvPages", total)):
                start = h.call("BOTC_CPvPageStart", total, page)
                self.assertEqual(start % 14, 0, f"total={total} 第 {page} 页不是整页对齐")
                seen.update(range(start, min(total, start + 14)))
            self.assertEqual(seen, set(range(total)), f"total={total} 有行没被翻到")

    def test_page_start_clamps_to_first_and_last(self) -> None:
        h = self._h()
        self.assertEqual(h.call("BOTC_CPvPageStart", 40, 0), 0)
        self.assertEqual(h.call("BOTC_CPvPageStart", 40, 2), 28)
        self.assertEqual(h.call("BOTC_CPvPageStart", 40, 99), 28)    # 末页之后夹住
        self.assertEqual(h.call("BOTC_CPvPageStart", 40, -3), 0)     # 首页之前夹住
        self.assertEqual(h.call("BOTC_CPvPageStart", 0, 5), 0)       # 空列表也只有第 1 页

    def test_next_prev_move_one_page_and_stop_at_ends(self) -> None:
        h = self._h()
        h.call("BOTC_CPvPage", 0, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 14)
        h.call("BOTC_CPvPage", 0, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 28)
        h.call("BOTC_CPvPage", 0, 1)                                 # 末页再往后：不动
        self.assertEqual(h.scope["g_cPvShift"].get(0), 28)
        h.call("BOTC_CPvPage", 0, -1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 14)
        h.call("BOTC_CPvPage", 0, -1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)
        h.call("BOTC_CPvPage", 0, -1)                                # 首页再往前：不动
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)

    def test_short_list_never_pages(self) -> None:
        h = self._h(rows0=5)
        h.call("BOTC_CPvPage", 0, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)
        h.call("BOTC_CPvPage", 0, -1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)
        self.assertEqual(h.call("BOTC_CPvPages", 5), 1)

    def test_columns_page_independently(self) -> None:
        h = self._h(rows0=40, rows1=40)
        h.call("BOTC_CPvPage", 0, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 14)
        self.assertEqual(h.scope["g_cPvShift"].get(1), 0)            # 另一栏不动
        h.scope["g_cPvRows"].set(1, 5)                               # 右栏行数不足一页
        h.call("BOTC_CPvPage", 1, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(1), 0)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 14)
        h.scope["g_cPvRows"].set(1, 40)
        h.call("BOTC_CPvPage", 1, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(1), 14)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 14)

    def test_invalid_side_is_ignored(self) -> None:
        h = self._h()
        h.call("BOTC_CPvPage", -1, 1)
        h.call("BOTC_CPvPage", 2, 1)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)
        self.assertEqual(h.scope["g_cPvShift"].get(1), 0)


class SaveCloseTests(unittest.TestCase):
    """【关闭并保存】：有改动才写盘，失败要提示且不关面板（用户 2026-12-20）。"""

    def _h(self, dirty: bool, verify: bool = True, slot: int = 3) -> Harness:
        h = Harness()
        h.install_bank()
        h.scope["g_cPvDirty"] = dirty
        h.scope["g_customSlot"] = slot
        h.saves = 0
        h.closes = 0
        h.notices = []
        h.verify_ok = verify

        def _save():
            h.saves += 1

        def _close():
            h.closes += 1

        def _notice(p, s):
            h.notices.append(s)

        h.funcs["BOTC_CustomSaveBank"] = _save
        h.funcs["BOTC_CustomInsVerifySaved"] = lambda: h.verify_ok
        h.funcs["BOTC_CPvClose"] = _close
        h.funcs["BOTC_Notice"] = _notice
        return h

    def test_no_change_does_not_write(self) -> None:
        h = self._h(dirty=False)
        h.call("BOTC_CPvSaveClose")
        self.assertEqual(h.saves, 0)
        self.assertEqual(h.closes, 1)
        self.assertEqual(h.notices, [])

    def test_dirty_saves_then_closes(self) -> None:
        h = self._h(dirty=True)
        h.call("BOTC_CPvSaveClose")
        self.assertEqual(h.saves, 1)
        self.assertEqual(h.closes, 1)
        self.assertTrue(any("已保存" in s for s in h.notices), h.notices)

    def test_save_failure_keeps_panel_open(self) -> None:
        h = self._h(dirty=True, verify=False)
        h.call("BOTC_CPvSaveClose")
        self.assertEqual(h.saves, 1)
        self.assertEqual(h.closes, 0)
        self.assertTrue(any("保存失败" in s for s in h.notices), h.notices)
        self.assertTrue(h.scope["g_cPvDirty"])          # 还能直接重试

    def test_no_slot_does_not_write(self) -> None:
        h = self._h(dirty=True, slot=0)
        h.call("BOTC_CPvSaveClose")
        self.assertEqual(h.saves, 0)
        self.assertEqual(h.closes, 0)
        self.assertTrue(any("槽位" in s for s in h.notices), h.notices)


class SaveLoadRoundTripTests(unittest.TestCase):
    """关闭保存后重新读档，顺序必须完全一致（用户 2026-12-20）。"""

    def _h(self) -> Harness:
        h = Harness()
        h.install_bank()
        return h

    def test_round_trip_keeps_order(self) -> None:
        h = self._h()
        h.pick(301, 302, 303)
        h.insert(301, 1, 9410)     # 94 组之前
        h.insert(302, 1, 9451)     # 94 组之后
        h.insert(303, 0, 7051)
        h.call("BOTC_CustomOrdBuild")
        before_other = h.seq(1)
        before_first = h.seq(0)
        h.save_ins()
        # 模拟「重新打开 / 换局」：内存清空后从 bank 读回
        h.call("BOTC_CInsClear")
        h.call("BOTC_CustomOrdBuild")
        self.assertEqual(h.key(301, 1), 0)
        h.load_ins()
        self.assertEqual(h.key(301, 1), 9410)
        self.assertEqual(h.key(302, 1), 9451)
        self.assertEqual(h.key(303, 0), 7051)
        self.assertEqual(h.seq(1), before_other)
        self.assertEqual(h.seq(0), before_first)

    def test_save_drops_unselected_keys(self) -> None:
        h = self._h()
        h.pick(301)
        h.insert(301, 1, 9451)
        h.bank[("custom3", "nf304")] = 5350     # 上一次留下的旧键
        h.bank[("custom3", "no304")] = 9450
        h.call("BOTC_CustomOrdBuild")
        h.save_ins()
        self.assertNotIn(("custom3", "nf304"), h.bank)
        self.assertNotIn(("custom3", "no304"), h.bank)
        self.assertEqual(h.bank[("custom3", "no301")], 9451)

    def test_load_ignores_unselected_and_hidden(self) -> None:
        h = self._h()
        h.pick(301, 302)
        h.insert(301, 1, 9451)
        h.insert(302, 1, 9452)
        h.bank[("custom3", "nf303")] = 5350    # 303 没勾选
        h.call("BOTC_CustomOrdBuild")
        h.save_ins()
        # 302 取消勾选后重新读：它的插入不再生效
        h.scope["g_csel"].set(302, False)
        h.call("BOTC_CustomOrdBuild")
        h.load_ins()
        self.assertEqual(h.key(302, 1), 0)
        self.assertEqual(h.key(301, 1), 9451)
        self.assertEqual(h.key(303, 0), 0)

    def test_load_rejects_illegal_key(self) -> None:
        h = self._h()
        h.pick(301)
        h.bank[("custom3", "nv")] = 1
        h.bank[("custom3", "nf301")] = 53      # base 0、sub 53：非法
        h.bank[("custom3", "no301")] = 5300    # sub 0：非法
        h.call("BOTC_CustomOrdBuild")
        h.load_ins()
        self.assertEqual(h.key(301, 0), 0)
        self.assertEqual(h.key(301, 1), 0)

    def test_verify_saved_detects_missing_key(self) -> None:
        h = self._h()
        h.pick(301)
        h.insert(301, 1, 9451)
        h.scope["g_customSlot"] = 3
        h.funcs["BOTC_MyBank"] = lambda: "ME"
        h.funcs["BOTC_CustomSection"] = lambda slot: "custom" + str(slot)
        h.call("BOTC_CustomOrdBuild")
        self.assertFalse(h.call("BOTC_CustomInsVerifySaved"))    # 还没写盘
        h.save_ins()
        self.assertTrue(h.call("BOTC_CustomInsVerifySaved"))
        h.bank.pop(("custom3", "no301"))
        self.assertFalse(h.call("BOTC_CustomInsVerifySaved"))


class PreviewLayoutTests(unittest.TestCase):
    """面板压缩、分页接线与保存按钮的源码结构断言。"""

    def _const(self, source: str, name: str) -> int:
        match = re.search(rf"const int\s+{name}\s*=\s*(-?\d+);", source)
        self.assertIsNotNone(match, name)
        return int(match.group(1))

    def test_panel_fits_ui_space(self) -> None:
        """宽高比审计：内部 UI 高度固定 1200、宽度 1600/1920/2133，面板必须 ≤1560×1120 且居中。"""
        source = load_script()
        w = self._const(source, "c_pvW")
        h = self._const(source, "c_pvH")
        self.assertLessEqual(w, 1560, f"面板宽 {w} 超过 1560")
        self.assertLessEqual(h, 1120, f"面板高 {h} 超过 1120")
        self.assertIn("DialogCreate(c_pvW, c_pvH, c_anchorCenter, c_pvOffX, c_pvOffY, false);", source)
        self.assertFalse("c_anchorTopLeft, c_pvOffX" in source)
        self.assertIn("c_pvVisRows = 14", source)
        # 行区必须整体落在翻页按钮（y=804）上方：96 + 14 × 50 = 796
        row_bottom = self._const(source, "c_pvRowsTop") + (
            self._const(source, "c_pvVisRows") * self._const(source, "c_pvRowH")
        )
        self.assertLess(row_bottom, 804, f"行区下边缘 {row_bottom} 压到翻页按钮")

    def test_controls_stay_inside_panel(self) -> None:
        """底排按钮与说明行必须在面板高度以内（防止再次出现按钮落到屏外）。"""
        source = load_script()
        h = self._const(source, "c_pvH")
        tops = [int(m.group(1)) for m in re.finditer(r"BOTC_New(?:Button|Label)\(g_cPvDlg, [^;]*?, (\d+), ", source)]
        self.assertTrue(tops)
        for top in tops:
            self.assertLess(top, h, f"控件 y={top} 超出面板高 {h}")
        self.assertLessEqual(self._const(source, "c_pvRowsTop") + self._const(source, "c_pvRowH") * self._const(source, "c_pvVisRows"), 900)

    def test_row_arrays_cover_both_columns(self) -> None:
        """行按钮数组容量必须够放两栏 × 一屏行数（改 c_pvVisRows 时最容易漏）。"""
        source = load_script()
        need = 2 * self._const(source, "c_pvVisRows")
        for name in ("g_cPvRowBtn", "g_cPvRowRole"):
            match = re.search(rf"int\[(\d+)\]\s+{name};", source)
            self.assertIsNotNone(match, name)
            self.assertGreaterEqual(int(match.group(1)), need, f"{name} 放不下两栏 {need} 行")

    def test_scrollbar_removed_without_dead_code(self) -> None:
        """两侧竖直滚动条整体删除：控件、状态、拖动函数都不留（用户 2026-12-22）。"""
        source = load_script()
        for name in (
            "g_cPvTrack", "g_cPvThumb", "g_cPvThumbY", "g_cPvThumbH",
            "g_cPvThumbBtn", "g_cPvPageUp", "g_cPvPageDn",
            "g_cPvDrag", "g_cPvDragY0", "g_cPvDragShift0",
            "c_pvTrackW", "c_pvTrackH",
            "BOTC_NewClickZone", "BOTC_CPvTrackX",
            "BOTC_CPvThumbH", "BOTC_CPvThumbTop", "BOTC_CPvShiftAt",
            "BOTC_CPvScrollDrag",
            "BOTC_CPvScrollPress", "BOTC_CPvPanelLeft", "BOTC_CPvPanelTop", "g_cPvTop",
        ):
            self.assertNotIn(name, source, name)
        # 面板拖动回调里不再有滚动条的按下 / 移动 / 松手分支
        for name in ("BOTC_DlgDragDown_Func", "BOTC_DlgDragMove_Func", "BOTC_DlgDragUp_Func"):
            body = function_body(name)
            self.assertNotIn("g_cPvDrag", body, name)
            self.assertNotIn("BOTC_CPvScroll", body, name)

    def test_page_buttons_wider_after_scrollbar_removal(self) -> None:
        """翻页按钮独占翻页：腾出的横向空间给按钮，右边缘仍不越出栏宽。"""
        source = load_script()
        match = re.search(r'BOTC_NewButton\(g_cPvDlg, (\d+), 40, x \+ 384, 804, "▲ 上一页"\)', source)
        self.assertIsNotNone(match)
        width = int(match.group(1))
        self.assertGreaterEqual(width, 160, "▲ 上一页 按钮没有用上滚动条腾出的宽度")
        self.assertIn(f'BOTC_NewButton(g_cPvDlg, {width}, 40, x + 560, 804, "▼ 下一页")', source)
        self.assertLessEqual(560 + width, self._const(source, "c_pvRowW"), "▼ 下一页 越出栏宽")

    def test_page_label_sits_in_column_header(self) -> None:
        """页码放在栏标题右侧（x+540，宽 180），不压到行区。"""
        source = load_script()
        self.assertIn("BOTC_NewLabel(g_cPvDlg, 180, 24, x + 540, 68, StringToText(", source)
        self.assertIn('"第 1 / 1 页"', source)
        self.assertIn("int[2]       g_cPvPageLbl;", source)

    def test_bottom_row_keeps_only_default_and_save(self) -> None:
        """删除放入首个夜晚 / 放入其他夜晚 / 关闭；保留唯一的保存出口【关闭并保存】。"""
        source = load_script()
        self.assertNotIn('"放入首个夜晚"', source)
        self.assertNotIn('"放入其他夜晚"', source)
        self.assertNotIn("g_cPvPutFirstBtn", source)
        self.assertNotIn("g_cPvPutOtherBtn", source)
        self.assertNotIn("g_cPvCloseBtn", source)
        self.assertNotIn("BOTC_CPvPickedRole", source)
        self.assertIn('"关闭并保存"', source)
        self.assertIn('"恢复默认"', source)
        click = function_body("BOTC_CPvClick")
        self.assertIn("if (c == g_cPvSaveBtn) {", click)
        self.assertIn("BOTC_CPvSaveClose();", click)

    def test_move_buttons_report_boundary(self) -> None:
        """上移 / 下移到了边界、或角色还没放进这一栏时给出提示，不再静默（用户 2026-12-22）。"""
        click = function_body("BOTC_CPvClick")
        raw = function_raw("BOTC_CPvClick")
        self.assertIn("不能再上移", raw)
        self.assertIn("不能再下移", raw)
        self.assertIn("还没放进这一栏", raw)
        self.assertIn("BOTC_CInsMove(side, role, -1);", click)
        self.assertIn("BOTC_CInsMove(side, role, 1);", click)

    def test_page_label_and_button_state_follow_page(self) -> None:
        """页码与按钮状态由渲染统一刷新：首页 / 末页对应按钮置灰。"""
        body = function_body("BOTC_CPvPageRender")
        raw = function_raw("BOTC_CPvPageRender")
        self.assertIn("g_cPvPageLbl[side]", body)
        self.assertIn('"第 "', raw)
        self.assertIn("IntToString(pages)", body)
        self.assertIn("page <= 0", body)
        self.assertIn("page >= pages - 1", body)
        self.assertIn("Color(120, 120, 130)", body)          # 到头置灰
        self.assertIn("Color(255, 255, 255)", body)          # 可翻页恢复常态
        render = function_body("BOTC_CPvRenderSide")
        self.assertIn("BOTC_CPvPageStart(total, g_cPvShift[side] / c_pvVisRows)", render)
        self.assertIn("BOTC_CPvPageRender(side);", render)
        page = function_body("BOTC_CPvPage")
        self.assertIn("BOTC_CPvPageStart(g_cPvRows[side], page + dir)", page)
        self.assertIn("if (next == g_cPvShift[side]) {", page)

    def test_no_wheel_hookup(self) -> None:
        # 本版本没有原生滚轮事件，代码里不应出现半截滚轮绑定
        self.assertFalse("MouseWheel" in load_script())

    def test_save_button_wired(self) -> None:
        self.assertIn('"关闭并保存"', load_script())
        click = function_body("BOTC_CPvClick")
        self.assertIn("if (c == g_cPvSaveBtn) {", click)
        self.assertIn("BOTC_CPvSaveClose();", click)
        self.assertIn("g_cPvDirty = true;", click)

    def test_dirty_reset_on_open_and_close(self) -> None:
        self.assertIn("g_cPvDirty = false;", function_body("BOTC_CPvOpen"))
        self.assertIn("g_cPvDirty = false;", function_body("BOTC_CPvClose"))


class PreviewClickTests(unittest.TestCase):
    """面板点击路由（用户 2026-12-22）：上移 / 下移双向、边界提示、翻页按钮。"""

    def _h(self) -> Harness:
        h = Harness()
        h.install_bank()
        h.scope["g_cPvOpen"] = True
        h.scope["g_cPvDefaultBtn"] = 900
        h.scope["g_cPvSaveBtn"] = 901
        h.scope["g_cPvScrollBtn"] = Array(4, "g_cPvScrollBtn")
        h.scope["g_cPvMoveBtn"] = Array(6, "g_cPvMoveBtn")
        h.scope["g_cPvRowBtn"] = Array(28, "g_cPvRowBtn")
        h.scope["g_cPvRowRole"] = Array(28, "g_cPvRowRole")
        for side in (0, 1):
            for i in range(3):
                h.scope["g_cPvMoveBtn"].set((side * 3) + i, 100 + (side * 3) + i)
            for i in range(2):
                h.scope["g_cPvScrollBtn"].set((side * 2) + i, 200 + (side * 2) + i)
            h.scope["g_cPvRows"].set(side, 40)
        h.notices = []
        h.funcs["BOTC_CPvRender"] = lambda: None
        h.funcs["BOTC_Notice"] = lambda p, s: h.notices.append(s)
        h.funcs["BOTC_CPvClose"] = lambda: h.notices.append("<close>")
        h.funcs["BOTC_CPvSaveClose"] = lambda: h.notices.append("<save>")
        return h

    def _two_customs(self, h: Harness) -> None:
        h.pick(301, 302)
        h.insert(301, 1, 9451)
        h.insert(302, 1, 9452)
        h.call("BOTC_CustomOrdBuild")
        h.scope["g_cPvSel"].set(1, 301)

    def test_move_down_swaps_with_next_role(self) -> None:
        h = self._h()
        self._two_customs(h)
        h.call("BOTC_CPvClick", TELLER, 100 + 3 + 1)      # 其他夜晚：下移
        self.assertEqual(h.key(301, 1), 9452)
        self.assertEqual(h.key(302, 1), 9451)
        self.assertEqual(h.notices, [])                  # 成功时不提示

    def test_move_up_swaps_back(self) -> None:
        h = self._h()
        self._two_customs(h)
        self.assertEqual(h.key(301, 1), 9451)
        h.call("BOTC_CPvClick", TELLER, 100 + 3 + 0)      # 其他夜晚：上移
        self.assertNotEqual(h.key(301, 1), 9451)          # 越过 94 这一整组
        h.scope["g_cPvSel"].set(1, 301)
        h.call("BOTC_CPvClick", TELLER, 100 + 3 + 1)      # 再下移回来
        self.assertEqual(h.key(301, 1), 9451)             # 回到原位（上移前就是 9451）
        self.assertEqual(h.key(302, 1), 9452)
        self.assertEqual([r for r, _ in h.seq(1) if r >= 301], [301, 302])

    def test_move_down_at_bottom_reports(self) -> None:
        h = self._h()
        h.pick(301)
        h.insert(301, 1, 9451)                            # 唯一插入项，已经在最底
        h.call("BOTC_CustomOrdBuild")
        h.scope["g_cPvSel"].set(1, 301)
        h.call("BOTC_CPvClick", TELLER, 100 + 3 + 1)
        self.assertTrue(any("不能再下移" in s for s in h.notices), h.notices)

    def test_move_reports_role_not_in_column(self) -> None:
        h = self._h()
        self._two_customs(h)
        h.pick(303)
        h.insert(303, 0, 7051)                             # 只放进首个夜晚
        h.call("BOTC_CustomOrdBuild")
        h.scope["g_cPvSel"].set(1, 303)
        h.call("BOTC_CPvClick", TELLER, 100 + 3 + 1)       # 在其他夜晚按上下移
        self.assertTrue(any("还没放进这一栏" in s for s in h.notices), h.notices)

    def test_page_buttons_route_per_column(self) -> None:
        """只有 ▲ / ▼ 翻页：两栏各按自己的行数翻，互不影响，到头点不动。"""
        h = self._h()
        h.call("BOTC_CPvClick", TELLER, 203)               # 其他夜晚：下一页
        self.assertEqual(h.scope["g_cPvShift"].get(1), 14)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)  # 首个夜晚不动
        h.call("BOTC_CPvClick", TELLER, 202)               # 其他夜晚：上一页
        self.assertEqual(h.scope["g_cPvShift"].get(1), 0)
        h.call("BOTC_CPvClick", TELLER, 202)               # 首页再往前：不动
        self.assertEqual(h.scope["g_cPvShift"].get(1), 0)
        h.scope["g_cPvShift"].set(1, 28)                   # 末页（40 行 = 3 页）
        h.call("BOTC_CPvClick", TELLER, 203)               # 末页再往后：不动
        self.assertEqual(h.scope["g_cPvShift"].get(1), 28)
        h.scope["g_cPvRows"].set(0, 5)                     # 左栏不足一页
        h.call("BOTC_CPvClick", TELLER, 201)
        self.assertEqual(h.scope["g_cPvShift"].get(0), 0)

    def test_save_button_is_the_only_exit(self) -> None:
        h = self._h()
        h.call("BOTC_CPvClick", TELLER, 901)
        self.assertEqual(h.notices, ["<save>"])

    def test_other_players_cannot_operate(self) -> None:
        h = self._h()
        h.scope["g_cPvShift"].set(1, 14)
        self.assertTrue(h.call("BOTC_CPvClick", 5, 301))
        self.assertEqual(h.scope["g_cPvShift"].get(1), 14)
        self.assertEqual(h.notices, [])


if __name__ == "__main__":
    unittest.main()
