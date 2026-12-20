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


class Harness:
    """把脚本里的真实函数接进 galaxy_lite：叶子函数用 Python 替身，其余跑真实函数体。"""

    REAL_FUNCS = (
        "BOTC_CInsGet",
        "BOTC_CInsSet",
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
        self.funcs["BOTC_NoFirstOf"] = self._no_first
        self.funcs["BOTC_NoOtherOf"] = self._no_other
        self.funcs["BOTC_NightOrderOf"] = self._night_order_of
        self.funcs["BOTC_IsLunatic"] = lambda q: False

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
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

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
        save = function_raw("BOTC_CustomSaveBank")
        self.assertIn('"nv"', save)
        self.assertIn('"nf" + IntToString(r), g_cInsFirst[r]', save)
        self.assertIn('"no" + IntToString(r), g_cInsOther[r]', save)
        load = function_raw("BOTC_CustomBankApply")
        self.assertIn('"nf" + IntToString(r)', load)
        self.assertIn('"no" + IntToString(r)', load)
        # 读档 / 存档都按「已勾选且可见」过滤
        apply_body = function_body("BOTC_CustomBankApply")
        self.assertIn("BOTC_CInsClear();", apply_body)
        self.assertIn("BOTC_CustomOrdBuild();", apply_body)
        self.assertIn("!g_csel[r] || !BOTC_CustomRoleVisible(r)", apply_body)
        self.assertIn("!g_csel[r] || !BOTC_CustomRoleVisible(r)", function_body("BOTC_CustomSaveBank"))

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
        self.assertIn("g_ordShow", body)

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


if __name__ == "__main__":
    unittest.main()
