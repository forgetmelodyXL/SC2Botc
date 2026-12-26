"""自定义 token 方案 V1：存储与槽位区间（2026-12-26）。

V1 只做内部改造、零行为变化：
  1. 新增第二块存储 g_cTokOn（196 × 256），承载 token 256..511；
     g_tokOn 原样保留 0..255，单数组都不超过 Galaxy 65536 上限。
  2. token 元数据表扩到 512，新增 g_tokKind / g_tokBindRole 与分配台账。
  3. 区间常量 + 校验函数：0..231 / 232..255 / 256..447 / 448..511 / 512..767。
  4. 访问器 BOTC_TokGet / BOTC_TokSet 统一读写两块存储。
  5. 清理 / 重置 / 换座挂接新块；旧代码对 g_tokOn 的直接读写一行不改。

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
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BLOCK_SIZE = 196 * 256          # 14 观察者 × 14 座位 × 256 槽
TELLER = 1
SEAT = 3

CONSTANTS = {
    "c_tokIdCap": 512,
    "c_tokBuiltinUsedMax": 231,
    "c_tokReserveMin": 232,
    "c_tokReserveMax": 255,
    "c_tokCustomMin": 256,
    "c_tokCustomMax": 447,
    "c_tokDlcMin": 448,
    "c_tokDlcMax": 511,
    "c_tokFutureMin": 512,
    "c_tokFutureMax": 767,
    "c_tokCustomSlots": 192,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
}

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


def code_body(name: str) -> str:
    """只剩代码的函数体（注释 / 字符串被抹掉），供 galaxy_lite 执行。"""
    clean = load_clean()
    opening, closing = _locate(clean, name)
    return clean[opening + 1 : closing]


def raw_body(name: str) -> str:
    """带注释的真实函数体，供源码断言用。"""
    source = load_script()
    clean = load_clean()
    opening, closing = _locate(clean, name)
    return source[opening + 1 : closing]


def declared_capacity(name: str) -> int:
    match = re.search(
        rf"^[ \t]*(?:bool|int|string)\s*\[\s*(\d+)\s*\]\s+{re.escape(name)}\s*;",
        load_clean(),
        re.MULTILINE,
    )
    if match is None:
        raise AssertionError(f"脚本里找不到数组声明 {name}")
    return int(match.group(1))


def slot(ob: int, q: int, token: int) -> int:
    """两块存储共用的线性下标（第二块用 token - 256）。"""
    return (((ob * 14) + q) * 256) + token


class TokStoreHarness:
    """执行脚本里真实的 BOTC_TokStored / BOTC_TokGet / BOTC_TokSet。"""

    NAMES = ("BOTC_TokStored", "BOTC_TokGet", "BOTC_TokSet")

    def __init__(self) -> None:
        self.tokens = Array(BLOCK_SIZE, "g_tokOn")
        self.custom = Array(BLOCK_SIZE, "g_cTokOn")
        self.scope = dict(CONSTANTS)
        self.scope["g_tokOn"] = self.tokens
        self.scope["g_cTokOn"] = self.custom
        self.bodies = {name: code_body(name) for name in self.NAMES}
        self.funcs = {
            "BOTC_TokStored": self.stored,
            "BOTC_TokGet": self.get,
            "BOTC_TokSet": self.set,
        }

    def _run(self, name: str, params: tuple[str, ...], args: tuple):
        return run_function_body(self.bodies[name], self.scope, self.funcs, params, args)

    def stored(self, token: int) -> bool:
        return bool(self._run("BOTC_TokStored", ("t",), (token,)))

    def get(self, ob: int, q: int, token: int) -> bool:
        return bool(self._run("BOTC_TokGet", ("ob", "q", "t"), (ob, q, token)))

    def set(self, ob: int, q: int, token: int, on: bool) -> None:
        self._run("BOTC_TokSet", ("ob", "q", "t", "on"), (ob, q, token, on))


class DeclarationTests(unittest.TestCase):
    """① 两块存储与 512 长度的元数据表。"""

    def test_two_storage_blocks_stay_under_galaxy_limit(self) -> None:
        self.assertEqual(declared_capacity("g_tokOn"), 50176)
        self.assertEqual(declared_capacity("g_cTokOn"), 50176)
        # 196 × 512 会超过 65536，两块各自必须 < 65536
        self.assertLess(declared_capacity("g_tokOn"), 65536)
        self.assertLess(declared_capacity("g_cTokOn"), 65536)

    def test_metadata_arrays_are_512_wide(self) -> None:
        for name in ("g_tokName", "g_tokShort", "g_tokIcon", "g_tokRole",
                     "g_tokKind", "g_tokBindRole"):
            with self.subTest(array=name):
                self.assertEqual(declared_capacity(name), 512)

    def test_panel_order_table_stays_256(self) -> None:
        """本版不新增 UI，token 面板仍只画 256 格。"""
        self.assertEqual(declared_capacity("g_tokOrder"), 256)
        body = code_body("BOTC_TokOrderBuild")
        self.assertIn("i < 256", body)

    def test_swap_snapshot_block_exists(self) -> None:
        self.assertEqual(declared_capacity("g_swapTruthCTok"), 3584)

    def test_allocation_ledger_exists(self) -> None:
        self.assertEqual(declared_capacity("g_cTokAlloc"), 192)


class RangeConstantTests(unittest.TestCase):
    """② 区间常量与边界。"""

    def test_constant_values(self) -> None:
        source = load_clean()
        for name, expected in CONSTANTS.items():
            with self.subTest(constant=name):
                match = re.search(rf"const\s+int\s+{re.escape(name)}\s*=\s*(\d+)\s*;", source)
                self.assertIsNotNone(match, f"缺少常量 {name}")
                self.assertEqual(int(match.group(1)), expected)

    def test_ranges_are_contiguous_and_disjoint(self) -> None:
        ranges = [
            (-1, CONSTANTS["c_tokBuiltinUsedMax"]),
            (CONSTANTS["c_tokReserveMin"], CONSTANTS["c_tokReserveMax"]),
            (CONSTANTS["c_tokCustomMin"], CONSTANTS["c_tokCustomMax"]),
            (CONSTANTS["c_tokDlcMin"], CONSTANTS["c_tokDlcMax"]),
            (CONSTANTS["c_tokFutureMin"], CONSTANTS["c_tokFutureMax"]),
        ]
        for (_, prev_high), (next_low, _) in zip(ranges, ranges[1:]):
            self.assertEqual(prev_high + 1, next_low, "区间之间不能有空洞或重叠")
        self.assertEqual(CONSTANTS["c_tokCustomSlots"],
                         CONSTANTS["c_tokCustomMax"] - CONSTANTS["c_tokCustomMin"] + 1)
        self.assertEqual(CONSTANTS["c_tokIdCap"], CONSTANTS["c_tokDlcMax"] + 1)

    def test_predicate_boundaries(self) -> None:
        funcs = {name: self._predicate(name) for name in (
            "BOTC_TokIsBuiltinUsed", "BOTC_TokIsBuiltinReserve", "BOTC_TokIsCustomSlot",
            "BOTC_TokIsDlcSlot", "BOTC_TokIsFutureSlot", "BOTC_TokIdValid",
        )}
        self.assertTrue(funcs["BOTC_TokIsBuiltinUsed"](0))
        self.assertTrue(funcs["BOTC_TokIsBuiltinUsed"](231))
        self.assertFalse(funcs["BOTC_TokIsBuiltinUsed"](232))
        self.assertTrue(funcs["BOTC_TokIsBuiltinReserve"](232))
        self.assertTrue(funcs["BOTC_TokIsBuiltinReserve"](255))
        self.assertFalse(funcs["BOTC_TokIsBuiltinReserve"](256))
        self.assertTrue(funcs["BOTC_TokIsCustomSlot"](256))
        self.assertTrue(funcs["BOTC_TokIsCustomSlot"](447))
        self.assertFalse(funcs["BOTC_TokIsCustomSlot"](255))
        self.assertFalse(funcs["BOTC_TokIsCustomSlot"](448))
        self.assertTrue(funcs["BOTC_TokIsDlcSlot"](448))
        self.assertTrue(funcs["BOTC_TokIsDlcSlot"](511))
        self.assertFalse(funcs["BOTC_TokIsDlcSlot"](512))
        self.assertTrue(funcs["BOTC_TokIsFutureSlot"](512))
        self.assertTrue(funcs["BOTC_TokIsFutureSlot"](767))
        self.assertFalse(funcs["BOTC_TokIsFutureSlot"](768))
        self.assertTrue(funcs["BOTC_TokIdValid"](0))
        self.assertTrue(funcs["BOTC_TokIdValid"](767))
        self.assertFalse(funcs["BOTC_TokIdValid"](-1))
        self.assertFalse(funcs["BOTC_TokIdValid"](768))

    def _predicate(self, name: str):
        body = code_body(name)
        scope = dict(CONSTANTS)

        def call(token: int) -> bool:
            return bool(run_function_body(body, scope, {}, ("t",), (token,)))

        return call


class AccessorTests(unittest.TestCase):
    """③ 双块访问一致性：0..255 走 g_tokOn，256..511 走 g_cTokOn。"""

    def setUp(self) -> None:
        self.harness = TokStoreHarness()

    def test_tokens_0_to_255_live_in_first_block(self) -> None:
        self.harness.set(TELLER, SEAT, 255, True)
        self.assertTrue(self.harness.get(TELLER, SEAT, 255))
        self.assertTrue(self.harness.tokens.get(slot(TELLER, SEAT, 255)))
        self.assertFalse(self.harness.custom.get(slot(TELLER, SEAT, 0)))

    def test_tokens_256_to_511_live_in_second_block(self) -> None:
        self.harness.set(TELLER, SEAT, 256, True)
        self.harness.set(TELLER, SEAT, 511, True)
        self.assertTrue(self.harness.get(TELLER, SEAT, 256))
        self.assertTrue(self.harness.get(TELLER, SEAT, 511))
        self.assertTrue(self.harness.custom.get(slot(TELLER, SEAT, 0)))
        self.assertTrue(self.harness.custom.get(slot(TELLER, SEAT, 255)))

    def test_blocks_do_not_interfere(self) -> None:
        self.harness.set(TELLER, SEAT, 7, True)
        self.harness.set(TELLER, SEAT, 263, True)
        # token 263 = 第二块槽位 7，不能被 token 7 的写入带出来
        self.harness.set(TELLER, SEAT, 7, False)
        self.assertFalse(self.harness.get(TELLER, SEAT, 7))
        self.assertTrue(self.harness.get(TELLER, SEAT, 263))
        self.assertFalse(self.harness.get(TELLER, SEAT + 1, 263))

    def test_future_range_has_no_storage(self) -> None:
        self.assertTrue(self.harness.stored(511))
        self.assertFalse(self.harness.stored(512))
        self.assertFalse(self.harness.stored(767))
        self.harness.set(TELLER, SEAT, 512, True)
        self.assertFalse(self.harness.get(TELLER, SEAT, 512))
        self.assertEqual(sum(1 for value in self.harness.custom.data if value), 0)

    def test_out_of_range_seat_is_ignored(self) -> None:
        self.harness.set(14, SEAT, 300, True)
        self.harness.set(TELLER, 14, 300, True)
        self.assertEqual(sum(1 for value in self.harness.custom.data if value), 0)
        self.assertFalse(self.harness.get(14, SEAT, 300))

    def test_metadata_defaults(self) -> None:
        source = load_clean()
        self.assertIn("g_tokKind[i] = c_tokKindNone;", source)
        self.assertIn("g_tokBindRole[i] = -1;", source)
        self.assertIn("i < 512", source)


class ResetTests(unittest.TestCase):
    """④ 清理 / 重置挂接第二块（同一循环里紧跟 g_tokOn 之后清同布局的 g_cTokOn）。"""

    def test_grim_clear_all_rows_clears_both_blocks(self) -> None:
        self._assert_row_clear_wired("BOTC_GrimClearAllRows")

    def test_grim_reset_per_player_clears_both_blocks(self) -> None:
        self._assert_row_clear_wired("BOTC_GrimResetPerPlayer")

    def _assert_row_clear_wired(self, function: str) -> None:
        body = raw_body(function)
        pattern = (
            r"for \(k = 0; k < 256; k \+= 1\) \{\s*"
            r"g_tokOn\[\(\(\(ob \* 14\) \+ t\) \* 256\) \+ k\] = false;\s*"
            r"g_cTokOn\[\(\(\(ob \* 14\) \+ t\) \* 256\) \+ k\] = false;"
        )
        self.assertRegex(body, pattern)

    def test_clear_all_button_clears_second_block(self) -> None:
        body = raw_body("BOTC_TokClearAll")
        self.assertIn("g_cTokOn[(((ob * 14) + g_tokWho[ob]) * 256) + t] = false;", body)

    def test_deal_reset_clears_second_block(self) -> None:
        body = raw_body("BOTC_ResetGameVars")
        self.assertIn("g_cTokOn[(((i * 14) + j) * 256) + k] = false;", body)
        self.assertIn("g_tokOn[(((i * 14) + j) * 256) + k] = false;", body)


class SeatSwapTests(unittest.TestCase):
    """⑤ 换座 / 换说书人两套行列置换都带上第二块。"""

    def test_seat_swap_swaps_both_blocks(self) -> None:
        body = raw_body("BOTC_SeatSwap")
        self.assertIn("bb = g_cTokOn[(((ob * 14) + x) * 256) + t];", body)
        self.assertIn("bb = g_cTokOn[(((a * 14) + q) * 256) + t];", body)
        self.assertIn("g_swapTruthCTok[(q * 256) + t] = g_cTokOn[", body)

    def test_teller_handover_swaps_both_blocks(self) -> None:
        body = raw_body("BOTC_TellerHandover")
        self.assertIn("g_swapTruthCTok[(q * 256) + t] = g_cTokOn[(((old * 14) + q) * 256) + t];", body)
        self.assertIn("b = g_cTokOn[(((old * 14) + q) * 256) + t];", body)
        self.assertIn("b = g_cTokOn[(((ob * 14) + posOld) * 256) + t];", body)
        self.assertIn("g_cTokOn[(((g_teller * 14) + q) * 256) + t] = g_swapTruthCTok[(ib * 256) + t];", body)


class BackwardCompatibilityTests(unittest.TestCase):
    """⑥ 旧代码对 g_tokOn 的直接读写与 256 步长保持不动。"""

    def test_existing_token_stride_lines_untouched(self) -> None:
        source = load_script()
        for line in (
            "g_tokOn[(((g_teller * 14) + q) * 256) + 104] = true;",
            "g_tokOn[((row * 256) + t)] = false;",
            "rown = (((ob * 14) + q) * 256);",
            "g_tokOn[(((i * 14) + j) * 256) + k] = false;",
        ):
            with self.subTest(line=line):
                self.assertIn(line, source)

    def test_no_token_block_uses_512_stride(self) -> None:
        clean = load_clean()
        for match in re.finditer(r"g_(?:c)?[Tt]okOn\[([^\]]*)\]", clean):
            with self.subTest(expression=match.group(0)):
                self.assertNotIn("* 512", match.group(1))

    def test_panel_visibility_still_rejects_ids_above_255(self) -> None:
        """V1 不新增 UI：现有 token 面板 / 魔典判定继续只认 0..255。"""
        body = code_body("BOTC_TokHidden")
        self.assertIn("t > 255", body)


if __name__ == "__main__":
    unittest.main()
