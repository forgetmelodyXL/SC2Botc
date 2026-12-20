"""角色 ID 区间（2026-12-16 定稿）的静态回归：

- 内置角色 0..300（0 基，0 = 洗衣妇，既有编号不重排）
- 玩家自定义角色 301..500（原 1000..1199，旧 Bank / 旧自定义剧本自动迁移）
- 原创 DLC 角色 501..1000
- 角色相关数组长度 1001（单个数组 < 65536）
- 剧本角色池：官方 1..50 → 0..300；自定义剧本 7 → 0..500；DLC 51..150 → 0..300 + 501..1000
"""

import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ROLE_ARRAYS = {
    "g_roleName": 1001,
    "g_roleTeam": 1001,
    "g_roleAlign": 1001,
    "g_roleTag": 1001,
    "g_roleAct": 1001,
    "g_roleTargets": 1001,
    "g_roleInfoClass": 1001,
    "g_roleDeathTok": 1001,
    "g_legacyOn": 1001,
    "g_csel": 1001,
    "g_cRoleTip": 1001,
    "g_cRoleTip2": 1001,
    "g_cRoleTip3": 1001,
    "g_cRoleIcon": 1001,
    "g_cRoleOnce": 1001,
    # 【2026-12-20 夜序改造】旧 nm / ab 两个下拉字段已删除；新增插入表与有效键层。
    "g_cInsFirst": 1001,
    "g_cInsOther": 1001,
    "g_cOrdFirstKey": 1001,
    "g_cOrdOtherKey": 1001,
    "g_cAdjCount": 1001,
    "g_cAdjTeam": 6006,      # 1001 × 6
    "g_cAdjDelta": 6006,
    "g_cForce": 8008,        # 1001 × 8
    "g_cForceCount": 1001,
    "g_noAllFirst": 1001,
    "g_noAllOther": 1001,
    "g_rsPick": 1001,
    "g_bfA": 1001,
    "g_bfB": 1001,
    "g_scrUsed": 1001,
}


def _function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\r\n", pos)
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start:text.find("\r\n}", line_end)]
        pos = line_end


class RoleIdRangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")   # 保留 CRLF
        cls.consts = {
            name: int(value)
            for name, value in re.findall(
                r"const int\s+(c_role\w+)\s*=\s*(\d+);", cls.text
            )
        }

    # ── 常量与判定函数 ─────────────────────────────────────────────────────
    def test_constants_match_spec(self) -> None:
        self.assertEqual(self.consts["c_roleBuiltinMin"], 0)
        self.assertEqual(self.consts["c_roleBuiltinMax"], 300)
        self.assertEqual(self.consts["c_roleCustomMin"], 301)
        self.assertEqual(self.consts["c_roleCustomMax"], 500)
        self.assertEqual(self.consts["c_roleDlcMin"], 501)
        self.assertEqual(self.consts["c_roleDlcMax"], 1000)
        self.assertEqual(self.consts["c_roleIdMax"], 1000)
        self.assertEqual(self.consts["c_roleOldCustomMin"], 1000)
        self.assertEqual(self.consts["c_roleOldCustomMax"], 1199)
        # 0 基语义：既有内置编号不整体 +1
        self.assertIn('g_roleName[0]  = "洗衣妇";', self.text)
        self.assertIn('g_roleName[178] = "革命者";', self.text)

    def test_helpers_encode_ranges(self) -> None:
        for name, low, high in (
            ("BOTC_RoleIsBuiltin", "c_roleBuiltinMin", "c_roleBuiltinMax"),
            ("BOTC_RoleIsCustom", "c_roleCustomMin", "c_roleCustomMax"),
            ("BOTC_RoleIsDlc", "c_roleDlcMin", "c_roleDlcMax"),
        ):
            body = _function_body(self.text, name)
            self.assertIn(f"r >= {low}", body, name)
            self.assertIn(f"r <= {high}", body, name)

        valid = _function_body(self.text, "BOTC_RoleIdValid")
        self.assertIn("r >= c_roleBuiltinMin", valid)
        self.assertIn("r <= c_roleIdMax", valid)

    # ── 数组容量 ───────────────────────────────────────────────────────────
    def test_role_arrays_cover_zero_to_thousand(self) -> None:
        declared = {
            name: int(size)
            for size, name in re.findall(
                r"^\s*(?:bool|int|string|text|fixed)\s*\[\s*(\d+)\s*\]\s*(g_\w+)",
                self.text,
                re.MULTILINE,
            )
        }
        for name, expected in ROLE_ARRAYS.items():
            self.assertIn(name, declared, name)
            self.assertEqual(declared[name], expected, name)
            self.assertGreaterEqual(declared[name], 1001, name)
            self.assertLess(declared[name], 65536, name)
        # 二维展开表按 1001 步长
        self.assertEqual(declared["g_cAdjTeam"], 1001 * 6)
        self.assertEqual(declared["g_cForce"], 1001 * 8)
        for name, size in declared.items():
            self.assertLess(size, 65536, name)

    # ── 旧区间清理 ─────────────────────────────────────────────────────────
    def test_no_legacy_custom_range_in_code(self) -> None:
        self.assertNotIn("&& r < 1000", self.text)
        self.assertNotIn("&& role < 1000", self.text)
        self.assertNotIn("r - 1000", self.text)
        self.assertNotIn("1000 + idx", self.text)
        # 旧自定义区间只允许出现在迁移常量与说明注释里；代码判定不得再写死 1199
        for banned in ("> 1199", ">= 1199", "1199)", "<= 1199"):
            self.assertNotIn(banned, self.text)
        self.assertEqual(self.text.count("= 1199"), 1)
        self.assertIn("const int   c_roleOldCustomMax = 1199;", self.text)

    # ── 旧 Bank 迁移（1000..1199 → 301..500）──────────────────────────────
    def test_legacy_bank_migration(self) -> None:
        old_low = self.consts["c_roleOldCustomMin"]
        old_high = self.consts["c_roleOldCustomMax"]
        new_low = self.consts["c_roleCustomMin"]
        offset = old_low - new_low
        self.assertEqual((old_low - offset, old_high - offset), (new_low, 500))

        mapper = _function_body(self.text, "BOTC_RoleIdFromLegacy")
        self.assertIn("r >= c_roleOldCustomMin && r <= c_roleOldCustomMax", mapper)
        self.assertIn("return r - (c_roleOldCustomMin - c_roleCustomMin);", mapper)

        slot = _function_body(self.text, "BOTC_CRoleLegacySlot")
        self.assertIn("return r - c_roleCustomMin;", slot)

        clear = _function_body(self.text, "BOTC_CRoleBankClearLegacy")
        for marker in ('"n" + IntToString(slot)', '"tip" + IntToString(slot)',
                       '"ac" + two', '"fc" + two', '"aj" + two', '"ad" + two',
                       '"ff" + two'):
            self.assertIn(marker, clear, marker)

        save = _function_body(self.text, "BOTC_CRolesSaveBank")
        self.assertIn('k = "n" + IntToString(r);', save)
        self.assertIn('k = "aj" + idxStr + "_" + iStr;', save)
        self.assertIn('k = "ff" + idxStr + "_" + iStr;', save)
        self.assertIn("BOTC_CRoleBankClearLegacy(bk, sec, r);", save)

        load = _function_body(self.text, "BOTC_CRolesLoadBank")
        self.assertIn("lr = BOTC_CRoleLegacySlot(r);", load)
        self.assertIn('if (!BankKeyExists(bk, sec, "n" + IntToString(lr))) {', load)
        self.assertIn("keyIdx = lr;", load)
        self.assertIn("isOld = true;", load)
        self.assertIn("migrated = true;", load)
        self.assertIn("BOTC_CRoleBankClearLegacy(bk, sec, r);", load)
        self.assertIn("if (migrated) {", load)
        self.assertIn("BOTC_CRolesSaveBank();", load)
        # 旧存档里的强制入场角色 ID 也要一起迁移
        self.assertIn(
            "g_cForce[(r * 8) + ai2] = BOTC_RoleIdFromLegacy(BankValueGetAsInt(bk, sec, k));",
            load,
        )

    # ── 自定义剧本引用迁移 ─────────────────────────────────────────────────
    def test_custom_script_reference_migration(self) -> None:
        apply_body = _function_body(self.text, "BOTC_CustomBankApply")
        self.assertIn("BOTC_RoleIdFromLegacy(BankValueGetAsInt(bk, sec, k))", apply_body)
        start = _function_body(self.text, "BOTC_CustomStart")
        self.assertIn("if (!BOTC_RoleAllowedOnBoard(7, r)) {", start)

    # ── 三个板子区间：放行 / 拒绝矩阵 ──────────────────────────────────────
    def test_board_pool_rule_matrix(self) -> None:
        b_min = self.consts["c_roleBuiltinMin"]
        b_max = self.consts["c_roleBuiltinMax"]
        c_min = self.consts["c_roleCustomMin"]
        c_max = self.consts["c_roleCustomMax"]
        d_min = self.consts["c_roleDlcMin"]
        d_max = self.consts["c_roleDlcMax"]

        def official(r: int) -> bool:
            return b_min <= r <= b_max

        def custom(r: int) -> bool:
            return b_min <= r <= c_max

        def dlc(r: int) -> bool:
            return (b_min <= r <= b_max) or (d_min <= r <= d_max)

        # 官方剧本 1..50：只放行内置，自定义与 DLC 一律拒绝
        self.assertTrue(official(0))
        self.assertTrue(official(178))
        self.assertTrue(official(300))
        self.assertFalse(official(301))
        self.assertFalse(official(500))
        self.assertFalse(official(501))
        # 自定义剧本 7：放行到 500，DLC 与未分配区间拒绝
        self.assertTrue(custom(0))
        self.assertTrue(custom(301))
        self.assertTrue(custom(500))
        self.assertFalse(custom(501))
        self.assertFalse(custom(-1))
        # DLC 51..150：内置 + 原创 DLC；玩家自定义 301..500 拒绝
        self.assertTrue(dlc(0))
        self.assertTrue(dlc(300))
        self.assertFalse(dlc(301))
        self.assertFalse(dlc(500))
        self.assertTrue(dlc(501))
        self.assertTrue(dlc(1000))
        self.assertFalse(dlc(1001))
        self.assertFalse(dlc(-1))

        # 脚本实现必须与上面的矩阵一致（分支写死这四行）
        rule = _function_body(self.text, "BOTC_RoleAllowedOnBoard")
        self.assertIn("if (b == 7) {", rule)
        self.assertIn("return r <= c_roleCustomMax;", rule)
        self.assertIn("return BOTC_RoleIsBuiltin(r);", rule)
        self.assertIn("return BOTC_RoleIsBuiltin(r) || BOTC_RoleIsDlc(r);", rule)
        self.assertIn("if (!BOTC_RoleIdValid(r)) {", rule)
        # 自定义剧本 7 的上界必须就是 c_roleCustomMin..c_roleCustomMax 这段
        self.assertLess(c_min, c_max)
        self.assertLess(b_max, c_min)
        self.assertLess(c_max, d_min)

    # ── 板子角色池数据：逐条对照区间 ──────────────────────────────────────
    def test_board_pool_data_within_ranges(self) -> None:
        start = self.text.index("    g_boardRoleN[1] = 22;")
        end = self.text.index("    g_boardLegacyN[101] = 0;", start)
        region = self.text[start:end]

        def allowed(board: int, role: int) -> bool:
            if board == 7:
                return 0 <= role <= self.consts["c_roleCustomMax"]
            if 1 <= board <= 50:
                return 0 <= role <= self.consts["c_roleBuiltinMax"]
            return 0 <= role <= self.consts["c_roleBuiltinMax"] or (
                self.consts["c_roleDlcMin"] <= role <= self.consts["c_roleDlcMax"]
            )

        explicit = re.findall(
            r"g_boardRole\[\((\d+) \* 256\) \+ (\d+)\] = (\d+)\s*;", region
        )
        self.assertGreater(len(explicit), 250)
        for board, _slot, role in explicit:
            self.assertTrue(allowed(int(board), int(role)), f"板 {board} 角色 {role}")

        # 循环填充（1/2/3 号板整段、13 号板按数量追加）：上界必须落在允许区间内
        for pattern in (
            r"for \(i = (\d+); i < (\d+); i \+= 1\) \{\r?\n\s+g_boardRole\[\((\d+) \* 256\) \+ ",
            r"for \(i = (\d+); i <= (\d+); i \+= 1\) \{\r?\n\s+g_boardRole\[\((\d+) \* 256\) \+ g_boardRoleN",
        ):
            for low, high, board in re.findall(pattern, region):
                roles = list(range(int(low), int(high) + 1))
                for role in (roles[0], roles[-1]):
                    self.assertTrue(allowed(int(board), role), f"板 {board} 角色 {role}")

    # ── 越界即报错：开局前审计 ─────────────────────────────────────────────
    def test_pool_audit_wired_before_deal(self) -> None:
        audit = _function_body(self.text, "BOTC_BoardPoolAudit")
        self.assertIn("BOTC_RoleAllowedOnBoard(b, r)", audit)
        self.assertIn("【角色池越界】", audit)
        go = _function_body(self.text, "BOTC_BoardStartGo")
        self.assertIn("if (BOTC_BoardPoolAudit() > 0) {", go)
        self.assertLess(go.index("BOTC_BoardPoolAudit()"), go.index("BOTC_BoardFinish(b)"))


if __name__ == "__main__":
    unittest.main()
