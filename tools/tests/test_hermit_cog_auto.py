"""隐士（174）认知偏差自动发放 + 悟道者（118）认知候选排除 174（2026-12-20）。

用户口径：
  · 触发条件只看剧本：**剧本里存在酒鬼（14）或疯子（38）** 时，隐士自带对应认知偏差，
    并自动放上 token 179「是隐士」；不看随机配板有没有把酒鬼 / 疯子的假身份选成隐士。
  · 固定板 / 自定义剧本 / 随机配板走同一个判定：BOTC_Deal 与 BOTC_RsApply 都调用
    BOTC_HermitCogSync()，重复结算幂等，第二局与换身份不残留。
  · 悟道者的认知外来者候选：剧本含酒鬼 / 疯子时排除 174，其余角色不变；
    剧本不含时 174 照常可以当假身份（这时真身靠「是悟道者」140 读回 118）。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
调用点、顺序与清理点用原文断言锁定，避免另抄一份算法。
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

# 用例里用到的角色索引 → 阵营（与脚本 g_roleTeam 一致）
TEAM_OF = {
    0: 0,      # 洗衣妇（镇民）
    1: 0,      # 图书管理员（镇民）
    3: 0,      # 厨师（镇民）
    8: 1,      # 管家（外来者）
    14: 1,     # 酒鬼（外来者）
    38: 1,     # 疯子（外来者）
    15: 1,     # 陌客（外来者）
    16: 1,     # 圣徒（外来者）
    61: 1,     # 心上人（外来者）
    63: 1,     # 呆瓜（外来者）
    82: 1,     # 落难少女（外来者）
    101: 1,    # 异端分子（外来者）
    137: 1,    # 瘟疫医生（外来者）
    143: 1,    # 全员追忆占位（外来者，不得当能力来源）
    118: 0,    # 悟道者（镇民）
    174: 1,    # 隐士（外来者）
    111: 3,    # 堤丰之首（恶魔）
    112: 2,    # 小怪宝（爪牙）
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。"""
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return (masked if clean else source)[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def executable(body: str) -> str:
    """把 galaxy_lite 不支持的字符串字面量换成 0（文案另用原文断言）。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


_KIND_BODY: str | None = None


def kind_body() -> str:
    """BOTC_HermitCogKind() 的可执行函数体（三条入口共用，只解析一次）。"""
    global _KIND_BODY
    if _KIND_BODY is None:
        _KIND_BODY = executable(function_body(load_script(), "BOTC_HermitCogKind", clean=False))
    return _KIND_BODY


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


class _Board:
    """当前剧本（g_boardRole[board*256 + i]）与阵营查询的测试替身。"""

    def __init__(self, board: int, roles: list[int]) -> None:
        self.board = board
        self.roles = list(roles)

    def board_has_role(self, r: int) -> bool:
        return r in self.roles


def hermit_scope(
    board_roles: list[int], seat: int = 7, mark: int = 175, board: int = 7, roll: int = 1
) -> tuple[dict, dict, _Recorder]:
    board_obj = _Board(board, board_roles)
    seat_on = Array(14, "g_seatOn")
    for i in range(2, 14):
        seat_on.set(i, True)
    tokens = Array(14 * 14 * 256, "g_tokOn")
    marks = Array(14 * 14, "g_mark")
    marks.set((1 * 14) + seat, mark)
    believe = Array(14, "g_hermitBelieveRole")
    for i in range(14):
        believe.set(i, -1)
    board_role = Array(151 * 256, "g_boardRole")
    board_role_n = Array(151, "g_boardRoleN")
    for i, r in enumerate(board_obj.roles):
        board_role.set((board_obj.board * 256) + i, r)
    board_role_n.set(board_obj.board, len(board_obj.roles))
    names = Array(1001, "g_roleName")
    for r in TEAM_OF:
        names.set(r, r)
    pm = _Recorder()
    used = Array(1001, "g_scrUsed")
    scope = {
        "g_seatOn": seat_on,
        "g_tokOn": tokens,
        "g_mark": marks,
        "g_hermitSeat": 0,
        "g_hermitBelieveRole": believe,
        "g_scrUsed": used,
        "g_boardRole": board_role,
        "g_boardRoleN": board_role_n,
        "g_board": board_obj.board,
        "g_teller": 1,
        "g_roleName": names,
    }
    funcs = {
        "BOTC_BoardHasRole": board_obj.board_has_role,
        "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
        "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
        "BOTC_PmStore": pm,
        "BOTC_NameStr": lambda q: 0,
        # 认知卡抽取照旧取 lo（末位候选胜出）；类型判定的 50/50 由它自己那份 RandomInt 控制。
        "RandomInt": lambda lo, hi: lo,
        # 类型判定跑真实函数体：板 21 的 50/50 与其它剧本的酒鬼优先级都走同一份代码。
        "BOTC_HermitCogKind": lambda: run_function_body(
            kind_body(),
            {"g_board": board_obj.board},
            {
                "BOTC_BoardHasRole": board_obj.board_has_role,
                "RandomInt": lambda lo, hi: roll,
            },
        ),
    }
    return scope, funcs, pm


class HermitCogSyncTests(unittest.TestCase):
    """BOTC_HermitCogSync()：剧本含酒鬼 / 疯子 → 隐士带认知偏差并自动打 179。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable(function_body(cls.text, "BOTC_HermitCogSync", clean=False))

    def run_sync(self, board_roles: list[int], seat: int = 7, mark: int = 175):
        scope, funcs, pm = hermit_scope(board_roles, seat, mark)
        result = run_function_body(
            self.body, scope, funcs, params=["seat"], args=[seat]
        )
        return result, scope, pm

    # ── 触发口径只看剧本 ──────────────────────────────────────
    def test_board_with_drunk_gives_hermit_drunk_cognition(self) -> None:
        result, scope, pm = self.run_sync([0, 14, 174])
        self.assertTrue(result)
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 7)
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), 0)      # 以为自己是洗衣妇
        self.assertEqual(scope["g_mark"].get((1 * 14) + 7), 0 + 1)
        self.assertTrue(scope["g_scrUsed"].get(0))                     # 认知卡算本局已用
        # 只打「是隐士」：不再叠「是酒鬼」8
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 8))
        self.assertTrue(pm.calls)                                     # 说书人私聊有一条

    def test_board_with_lunatic_gives_hermit_lunatic_cognition(self) -> None:
        result, scope, _ = self.run_sync([3, 38, 111, 174])
        self.assertTrue(result)
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), 111)     # 以为自己是堤丰之首
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 49))

    def test_drunk_wins_when_board_has_both(self) -> None:
        # 非 21 号板的剧本同时含酒鬼 / 疯子时仍是「酒鬼优先」，与随机发牌一致
        result, scope, _ = self.run_sync([1, 14, 38, 174])
        self.assertTrue(result)
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), 1)


    def test_board_without_drunk_or_lunatic_places_nothing(self) -> None:
        result, scope, pm = self.run_sync([0, 3, 174])
        self.assertFalse(result)
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), -1)      # 没写认知记录
        self.assertEqual(scope["g_mark"].get((1 * 14) + 7), 175)       # 魔典仍是隐士
        self.assertEqual(pm.calls, [])

    def test_no_cognition_card_still_places_hermit_token(self) -> None:
        # 剧本只有疯子、没有任何别的恶魔 → 认知卡取不到，但「是隐士」照样要放（真身标记）
        result, scope, pm = self.run_sync([3, 38, 174])
        self.assertTrue(result)
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), -1)
        self.assertEqual(scope["g_mark"].get((1 * 14) + 7), 175)
        self.assertTrue(pm.calls)

    # ── 其他假身份不打 179 ───────────────────────────────────
    def test_other_fake_identities_are_not_touched(self) -> None:
        # 酒鬼自己的假身份（g_mark 是镇民）、疯子自己的假身份（恶魔）都不是隐士
        for mark in (1, 4, 112):
            with self.subTest(mark=mark):
                result, scope, _ = self.run_sync([0, 3, 14, 174], mark=mark)
                self.assertFalse(result)
                self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
                self.assertEqual(scope["g_mark"].get((1 * 14) + 7), mark)

    def test_unused_seat_is_ignored(self) -> None:
        scope, funcs, _ = hermit_scope([0, 14, 174])
        scope["g_seatOn"].set(7, False)
        result = run_function_body(
            self.body, scope, funcs, params=["seat"], args=[7]
        )
        self.assertFalse(result)
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))

    def test_wudao_or_marionette_believing_hermit_is_skipped(self) -> None:
        # 魔典写着 174 也可能是悟道者（140）或提线木偶（118）的假身份：不能补 179 改写真身
        for tok in (140, 118):
            with self.subTest(tok=tok):
                scope, funcs, _ = hermit_scope([0, 14, 174])
                scope["g_tokOn"].set(((1 * 14) + 7) * 256 + tok, True)
                result = run_function_body(
                    self.body, scope, funcs, params=["seat"], args=[7]
                )
                self.assertFalse(result)
                self.assertEqual(scope["g_hermitSeat"], 0)
                self.assertEqual(scope["g_mark"].get((1 * 14) + 7), 175)
                self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))

    # ── 幂等 ────────────────────────────────────────────────
    def test_repeated_settlement_is_idempotent(self) -> None:
        scope, funcs, _ = hermit_scope([0, 14, 174])
        first = run_function_body(self.body, scope, funcs, params=["seat"], args=[7])
        believed = scope["g_hermitBelieveRole"].get(7)
        second = run_function_body(self.body, scope, funcs, params=["seat"], args=[7])
        third = run_function_body(self.body, scope, funcs, params=["seat"], args=[7])
        self.assertTrue(first)
        self.assertFalse(second)
        self.assertFalse(third)
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), believed)   # 不重掷
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))


class HermitCogKindTests(unittest.TestCase):
    """BOTC_HermitCogKind()：翻云覆雨（21 号板）酒鬼 / 疯子各 50%，其它剧本酒鬼优先。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.kind_body = executable(function_body(cls.text, "BOTC_HermitCogKind", clean=False))
        cls.sync_body = executable(function_body(cls.text, "BOTC_HermitCogSync", clean=False))

    def run_kind(
        self,
        board_roles: list[int],
        board: int = 21,
        roll: int = 1,
        calls: list[tuple[int, int]] | None = None,
    ) -> int:
        board_obj = _Board(board, board_roles)

        def dice(lo: int, hi: int) -> int:
            if calls is not None:
                calls.append((lo, hi))
            return roll

        funcs = {
            "BOTC_BoardHasRole": board_obj.board_has_role,
            "RandomInt": dice,
        }
        return run_function_body(self.kind_body, {"g_board": board}, funcs)

    # ── 板 21：两者各 50%（唯一会掷骰的剧本）──────────────────
    def test_board21_rolls_lunatic_cognition(self) -> None:
        self.assertEqual(self.run_kind([0, 14, 38, 174], roll=1), 5)

    def test_board21_rolls_drunk_cognition(self) -> None:
        self.assertEqual(self.run_kind([0, 14, 38, 174], roll=2), 4)

    def test_board21_roll_covers_both_kinds(self) -> None:
        # RandomInt(1, 2) 的两端各对应一种认知，概率各一半，不存在第三种结果
        kinds = {self.run_kind([0, 14, 38, 174], roll=r) for r in (1, 2)}
        self.assertEqual(kinds, {4, 5})

    def test_board21_rolls_exactly_once(self) -> None:
        calls: list[tuple[int, int]] = []
        self.run_kind([0, 14, 38, 174], calls=calls)
        self.assertEqual(calls, [(1, 2)], "板 21 只掷一次 1..2，不再叠加其它随机数")

    def test_board21_single_cognitive_role_falls_back(self) -> None:
        # 板 21 只剩一种认知角色时也按剧本定，不掷骰
        for roles, expected in (([0, 14, 174], 4), ([0, 38, 174], 5)):
            with self.subTest(expected=expected):
                calls: list[tuple[int, int]] = []
                self.assertEqual(self.run_kind(roles, calls=calls), expected)
                self.assertEqual(calls, [])

    def test_board21_without_cognitive_role_does_not_roll(self) -> None:
        calls: list[tuple[int, int]] = []
        self.assertEqual(self.run_kind([0, 3, 174], board=21, calls=calls), -1)
        self.assertEqual(calls, [])

    # ── 其它剧本：不掷骰，按剧本里的酒鬼 / 疯子直接定 ─────────
    def test_other_boards_keep_drunk_priority(self) -> None:
        for board in (1, 7, 13, 15, 17, 18, 20, 101, 150):
            with self.subTest(board=board):
                # 掷骰两端都不影响结果：非 21 号板一次随机数都不消耗
                for roll in (1, 2):
                    calls: list[tuple[int, int]] = []
                    result = self.run_kind([0, 14, 38, 174], board=board, roll=roll, calls=calls)
                    self.assertEqual(result, 4, "两者都在时仍按酒鬼优先")
                    self.assertEqual(calls, [])

    def test_other_boards_pick_the_only_cognitive_role(self) -> None:
        for board in (1, 7, 13, 15, 17, 18, 20, 101, 150):
            with self.subTest(board=board):
                calls: list[tuple[int, int]] = []
                self.assertEqual(self.run_kind([0, 14, 174], board=board, calls=calls), 4)
                self.assertEqual(calls, [])
                self.assertEqual(self.run_kind([0, 38, 174], board=board, calls=calls), 5)
                self.assertEqual(calls, [])

    def test_no_cognitive_role_returns_minus_one(self) -> None:
        for board in (7, 21):
            with self.subTest(board=board):
                self.assertEqual(self.run_kind([0, 3, 174], board=board), -1)

    def test_roll_is_gated_on_board_21_only(self) -> None:
        # 源码层兜底：RandomInt 只能出现在 g_board == 21 的分支里
        body = self.kind_body
        gate = body.index("g_board == 21")
        self.assertLess(gate, body.index("RandomInt(1, 2)"), "掷骰必须排在板号判定之后")
        self.assertEqual(body.count("RandomInt("), 1)

    # ── 随机配板路径真跑一遍：类型 50/50 一路传到认知卡与 179 ──
    def run_sync(self, board_roles: list[int], roll: int):
        scope, funcs, pm = hermit_scope(board_roles, board=21, roll=roll)
        result = run_function_body(self.sync_body, scope, funcs, params=["seat"], args=[7])
        return result, scope, pm

    def test_board21_sync_places_drunk_cognition(self) -> None:
        result, scope, pm = self.run_sync([0, 3, 14, 38, 174], roll=2)
        self.assertTrue(result)
        believed = scope["g_hermitBelieveRole"].get(7)
        self.assertEqual(TEAM_OF[believed], 0)                          # 酒鬼认知：以为自己是镇民
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 8))
        self.assertTrue(pm.calls)

    def test_board21_sync_places_lunatic_cognition(self) -> None:
        result, scope, pm = self.run_sync([0, 3, 14, 38, 111, 174], roll=1)
        self.assertTrue(result)
        self.assertEqual(scope["g_hermitBelieveRole"].get(7), 111)      # 以为自己是堤丰之首（恶魔）
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 179))
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 7) * 256 + 49))
        self.assertTrue(pm.calls)

    # ── 四条入口共用同一判定 ────────────────────────────────
    def test_single_definition_and_shared_by_four_entries(self) -> None:
        self.assertEqual(self.text.count("int BOTC_HermitCogKind () {"), 1)
        self.assertEqual(self.text.count("cogKind = BOTC_HermitCogKind();"), 4)
        for name in (
            "BOTC_HermitCogSync",     # 随机配板 / 开局补一次
            "BOTC_RsApply",           # 手动配板
            "BOTC_PickChoose",        # 魔典手改身份
            "BOTC_HagApplyReal",      # 麻脸巫婆创造隐士
        ):
            with self.subTest(func=name):
                self.assertIn(
                    "cogKind = BOTC_HermitCogKind();",
                    function_body(self.text, name, clean=False),
                )

    def test_no_inline_priority_left(self) -> None:
        clean = mask_galaxy_comments_and_strings(self.text)
        # 旧口径的内联判定必须全部收敛到这个 helper
        self.assertNotIn("cogKind = 4;", clean)
        self.assertNotIn("cogKind = 5;", clean)

    def test_hag_creation_uses_the_shared_kind(self) -> None:
        body = function_body(self.text, "BOTC_HagApplyReal", clean=False)
        start = body.index("if (role == 174) {")
        block = body[start : start + 500]
        self.assertIn("cogKind = BOTC_HermitCogKind();", block)
        self.assertIn("BOTC_HagBelieveOpen(who, 174);", block)          # 酒鬼认知
        self.assertIn("BOTC_HagBelieveOpen(who, 175);", block)          # 疯子认知
        self.assertNotIn("if (BOTC_BoardHasRole(14)) {", block)

    def test_board21_has_both_cognitive_roles(self) -> None:
        roles = {
            int(m.group(1))
            for m in re.finditer(r"g_boardRole\[\(21 \* 256\) \+ \d+\] = (\d+);", self.text)
        }
        self.assertIn(14, roles)                                        # 酒鬼
        self.assertIn(38, roles)                                        # 疯子
        self.assertIn(174, roles)                                       # 隐士


class HermitOutsiderAbilityTests(unittest.TestCase):
    """隐士（174）获得当前剧本内全部外来者能力，带 179「是隐士」的玩家照样获得。

    能力链路：BOTC_HasAbility() 里 `tr = BOTC_SeatTrueRole(q)` 读到 174 时，
    对剧本内除 174 自身与 143..146 占位以外的每个外来者（team 1）返回真；
    死亡后只剩「死后能力保留」(21) 与「死亡触发能力」(22) 两类。
    BOTC_AbilityWorks() / BOTC_AbilitySeat() 都只是这层之上的包装。
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        body = function_body(cls.text, "BOTC_HasAbility", clean=False)
        start = body.index("tr = BOTC_SeatTrueRole(q);")
        end = body.index("// 【科学怪人（132）】")
        cls.block = executable(body[start:end])
        cls.hermit_body = executable(
            function_body(cls.text, "BOTC_HermitOutsiderAbility", clean=False)
        )
        cls.seat_body = executable(function_body(cls.text, "BOTC_SeatTrueRole", clean=False))

    def run_has(self, role: int, board_roles: list[int], true_role: int = 174,
                dead: bool = False, cat21: bool = False, cat22: bool = False) -> bool:
        cats = Array(184 * 31, "g_roleAbilCat")
        cats.set((role * 31) + 21, cat21)
        cats.set((role * 31) + 22, cat22)
        board = _Board(7, board_roles)
        scope = {"g_teller": 1, "q": 7, "g_roleAbilCat": cats, "tr": 0}
        funcs = {
            "BOTC_SeatTrueRole": lambda q: true_role,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_BoardHasRole": board.board_has_role,
            "BOTC_SeatDead": lambda q: dead,
        }
        # 「剧本内全部外来者能力」的判定本体已抽成 BOTC_HermitOutsiderAbility（真身 174 与
        # 借用记录 175 共用），这里执行真实函数体，不再另抄一份条件。
        funcs["BOTC_HermitOutsiderAbility"] = lambda q, r: run_function_body(
            self.hermit_body,
            {"g_teller": 1, "g_roleAbilCat": cats},
            {
                "BOTC_RoleTeam": lambda x: TEAM_OF.get(x, -1),
                "BOTC_BoardHasRole": board.board_has_role,
                "BOTC_SeatDead": lambda s: dead,
            },
            params=["q", "role"],
            args=[q, r],
        )
        return bool(run_function_body(self.block, scope, funcs, params=["role"], args=[role]))

    # ── 剧本内每个外来者都拿到 ───────────────────────────────
    def test_every_board_outsider_ability_is_granted(self) -> None:
        board = [0, 15, 16, 61, 63, 82, 101, 137, 14]
        for role in (15, 16, 61, 63, 82, 101, 137, 14):
            with self.subTest(role=role):
                self.assertTrue(self.run_has(role, board))

    def test_board_outsider_missing_from_script_is_not_granted(self) -> None:
        self.assertFalse(self.run_has(101, [0, 15, 174]))

    def test_self_and_recall_placeholders_are_excluded(self) -> None:
        # 174 由「tr == role」直接命中（他当然拥有自己的能力），「借别人的外来者能力」这一层排除 174
        self.assertTrue(self.run_has(174, [0, 174, 15]))
        self.assertIn("role == 174", self.hermit_body)
        for role in (143, 144, 145, 146):
            with self.subTest(role=role):
                self.assertFalse(self.run_has(role, [0, 143, 144, 145, 146, 174]))

    def test_non_outsider_roles_are_not_granted(self) -> None:
        self.assertFalse(self.run_has(0, [0, 15, 174]))                  # 镇民
        self.assertFalse(self.run_has(111, [0, 111, 15, 174]))           # 恶魔

    def test_non_hermit_seat_does_not_gain_other_outsiders(self) -> None:
        # 只有真身 174 的这一层放行：别的真身（例如镇民 0）拿不到别的外来者能力
        self.assertFalse(self.run_has(15, [0, 15, 174], true_role=0))

    # ── 死亡：只剩两类 ──────────────────────────────────────
    def test_dead_hermit_keeps_only_retained_and_death_trigger_categories(self) -> None:
        board = [0, 15, 101, 137, 174]
        self.assertFalse(self.run_has(15, board, dead=True))             # 陌客有 21，另测
        self.assertTrue(self.run_has(15, board, dead=True, cat21=True))
        self.assertTrue(self.run_has(137, board, dead=True, cat22=True))
        self.assertFalse(self.run_has(137, board, dead=True))            # 无类别时收回

    # ── 179 认知 token 一路读到 174 ──────────────────────────
    def test_cognition_token_reads_true_role_hermit(self) -> None:
        # 走真实随机配板：魔典写「以为的角色」+ 179，BOTC_SeatTrueRole 必须读回 174
        scope, funcs, _ = hermit_scope([0, 3, 14, 38, 174], board=21, roll=2)
        sync_body = executable(function_body(self.text, "BOTC_HermitCogSync", clean=False))
        self.assertTrue(run_function_body(sync_body, scope, funcs, params=["seat"], args=[7]))
        self.assertNotEqual(scope["g_mark"].get((1 * 14) + 7), 175)      # 魔典写的是认知身份
        self.assertEqual(
            run_function_body(self.seat_body, scope, {}, params=["q"], args=[7]), 174
        )

    def test_all_four_entries_place_the_hermit_token(self) -> None:
        # 四条入口都把真身钉成 174：认知 token 179 / 无认知时的 g_mark=175
        sync = function_body(self.text, "BOTC_HermitCogSync", clean=False)
        self.assertIn("g_tokOn[(((g_teller * 14) + seat) * 256) + 179] = true;", sync)
        pick = function_body(self.text, "BOTC_PickChoose", clean=False)
        confirm = pick.index("隐士只打「是隐士」token(179)")
        self.assertIn("g_tokOn[base + 179] = true;", pick[confirm : confirm + 500])
        hag = function_body(self.text, "BOTC_HagBelieve", clean=False)
        self.assertIn("g_tokOn[(((g_teller * 14) + who) * 256) + 179] = true;", hag)
        # 手动配板与随机配板共用 BOTC_CogPick / BOTC_HermitCogSync，没有第三条私有写入
        self.assertIn("BOTC_CogPickOpen(hermitAsk, cogKind);", function_body(self.text, "BOTC_RsApply", clean=False))

    def test_ability_wrappers_go_through_the_same_gate(self) -> None:
        works = function_body(self.text, "BOTC_AbilityWorksCore", clean=False)
        self.assertIn("BOTC_HasAbility(q, role)", works)
        seat = function_body(self.text, "BOTC_AbilitySeat", clean=False)
        self.assertIn("BOTC_AbilityWorks(q, role)", seat)


class HermitCogWiringTests(unittest.TestCase):
    """两条发牌路径共用同一入口，且都排在玩家看到身份之前。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_single_definition(self) -> None:
        self.assertEqual(self.text.count("bool BOTC_HermitCogSync (int seat) {"), 1)

    def test_deal_calls_the_shared_helper(self) -> None:
        body = function_body(self.text, "BOTC_Deal")
        self.assertEqual(body.count("BOTC_HermitCogSync(i)"), 1)
        # 排在把身份发给玩家副本之前
        self.assertLess(body.find("BOTC_HermitCogSync(i)"), body.find("BOTC_ClaimHint();"))

    def test_rs_apply_calls_the_shared_helper(self) -> None:
        body = function_body(self.text, "BOTC_RsApply")
        self.assertEqual(body.count("BOTC_HermitCogSync(i)"), 1)
        sync = body.find("BOTC_HermitCogSync(i)")
        # 排在悟道者认知外来者抽取之后（隐士座位此时 g_mark 还是 174，不会被当成假身份）
        self.assertGreater(sync, body.find("cgTok = 140;"))
        # 排在把身份下发到玩家副本之前（玩家看到身份时标记已就位）
        self.assertLess(sync, body.find("BOTC_GrimResetPerPlayer();", sync))
        self.assertLess(sync, body.find("BOTC_GrimRender(i);", sync))

    def test_rs_apply_runs_after_marionette_sync(self) -> None:
        body = function_body(self.text, "BOTC_RsApply")
        self.assertGreater(body.find("BOTC_HermitCogSync(i)"), body.find("BOTC_MarionetteSync();"))


class HermitResidueTests(unittest.TestCase):
    """换身份 / 换说书人 / 第二局不残留。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_set_seat_role_clears_token_and_records(self) -> None:
        clean = mask_galaxy_comments_and_strings(self.text)
        body = function_body(self.text, "BOTC_SetSeatRole")
        self.assertIn("+ 179] = false;", body)
        self.assertIn("g_hermitSeat = 0;", body)
        self.assertIn("g_hermitBelieveRole[seat] = -1;", body)
        self.assertTrue(clean)

    def test_reset_game_vars_clears_hermit_state_and_all_token_rows(self) -> None:
        body = function_body(self.text, "BOTC_ResetGameVars")
        self.assertIn("g_hermitSeat = 0;", body)
        self.assertIn("g_hermitBelieveRole[2] = -1;", body)
        self.assertIn("g_hermitBelieveRole[13] = -1;", body)
        # 换局清空 14×14×256 全部 token：换过说书人也不能把上一局的 179 带进新局
        self.assertIn("g_tokOn[(((i * 14) + j) * 256) + k] = false;", body)

    def test_pregame_token_whitelist_untouched(self) -> None:
        # 手动打 / 撤 179 的局前白名单与说书人提示保持原样
        body = function_body(self.text, "BOTC_TokToggleAt", clean=False)
        self.assertIn("if (!g_started && ob == g_teller && seat >= 2 && seat <= 13", body)
        self.assertIn("t == 179", body)


class MarionetteBelievingHermitTests(unittest.TestCase):
    """提线木偶的假身份是隐士时：真身要读回 118，不能落成 174。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        body = function_body(cls.text, "BOTC_SeatTrueRole")
        start = body.index("if (g_tokOn[(((g_teller * 14) + q) * 256) + 118]) {")
        fallback = body.index("if (g_mark[(g_teller * 14) + q] - 1 == 174 && !g_tokOn")
        opening = body.index("{", fallback)
        cls.order_ok = start < fallback
        cls.block = executable(body[start : matching_brace(body, opening) + 1])

    def run_true_role_branch(self, mark: int = 175, tokens: tuple[int, ...] = ()):
        marks = Array(14 * 14, "g_mark")
        toks = Array(14 * 14 * 256, "g_tokOn")
        marks.set((1 * 14) + 7, mark)
        for t in tokens:
            toks.set(((1 * 14) + 7) * 256 + t, True)
        scope = {"g_mark": marks, "g_tokOn": toks, "g_teller": 1, "q": 7}
        return run_function_body(self.block, scope, {})

    def test_marionette_believing_hermit_reads_93(self) -> None:
        self.assertTrue(self.order_ok)                                  # 118 分支必须排在 174 兜底之前
        self.assertEqual(self.run_true_role_branch(175, (118,)), 93)

    def test_plain_hermit_still_reads_174(self) -> None:
        self.assertEqual(self.run_true_role_branch(175), 174)

    def test_wudao_believing_hermit_still_falls_through(self) -> None:
        self.assertIsNone(self.run_true_role_branch(175, (140,)))

    def test_real_hermit_cognition_is_not_affected(self) -> None:
        # 真隐士带 179 的那一份在更前面就返回 174，不经过这两条分支
        body = function_body(self.text, "BOTC_SeatTrueRole")
        self.assertLess(body.find("+ 179])"), body.find("+ 118])"))

    def test_marionette_fake_hermit_is_not_rerolled(self) -> None:
        body = function_body(self.text, "BOTC_MarionetteRoleSync")
        self.assertIn("((r >= 0 && r <= 172) || r == 174)", body)
        self.assertIn("BOTC_RoleTeam(r) <= 1", body)


class MarionetteFakePoolHermitTests(unittest.TestCase):
    """剧本含酒鬼 / 疯子时，提线木偶的假身份池要排除隐士（174），与悟道者同口径。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable(function_body(cls.text, "BOTC_MarionetteFakeRole", clean=False))
        cls.wudao_body = executable(function_body(cls.text, "BOTC_WudaoCogHermitOk"))

    def run_pick(self, board_roles: list[int], seat: int = 7):
        scope, funcs, _ = hermit_scope(board_roles, seat)
        board = _Board(7, board_roles)
        funcs["BOTC_BiasRolePick"] = lambda mode, self_seat: -1     # 强制走外来者兜底池
        funcs["BOTC_RoleInPlay"] = lambda r: False
        funcs["BOTC_DealAtheistKeep"] = lambda pct: True
        funcs["BOTC_WudaoCogHermitOk"] = lambda: bool(
            run_function_body(self.wudao_body, {}, {"BOTC_BoardHasRole": board.board_has_role})
        )
        scope["g_athDeal"] = False
        pick = run_function_body(self.body, scope, funcs, params=["self"], args=[seat])
        return pick, scope

    def test_hermit_excluded_when_board_has_drunk(self) -> None:
        pick, _ = self.run_pick([14, 174, 8])
        self.assertEqual(pick, 8)                                       # 隐士被排除，退到别的外来者

    def test_hermit_excluded_when_board_has_lunatic(self) -> None:
        pick, _ = self.run_pick([38, 174, 8])
        self.assertEqual(pick, 8)

    def test_hermit_alone_yields_no_fake_role(self) -> None:
        # 只剩隐士可选 → 返回 -1，由说书人手选，绝不偷偷拿 174 顶上
        pick, _ = self.run_pick([14, 38, 174])
        self.assertEqual(pick, -1)

    def test_hermit_allowed_when_board_has_no_drunk_or_lunatic(self) -> None:
        pick, _ = self.run_pick([174])
        self.assertEqual(pick, 174)                                     # 口径不变：不含酒鬼 / 疯子仍可当假身份

    def test_guard_is_shared_with_wudao(self) -> None:
        body = function_body(self.text, "BOTC_MarionetteFakeRole")
        self.assertIn("if (r == 174 && !BOTC_WudaoCogHermitOk())", body)
        tier = executable(function_body(self.text, "BOTC_BiasRoleTier"))
        scope, funcs, _ = hermit_scope([174])
        funcs["BOTC_BoardHasRole"] = lambda r: False
        self.assertEqual(
            run_function_body(tier, scope, funcs, params=["r"], args=[174]), 99
        )                                                               # 第一层镇民池本来就不含隐士


class BarberCogCoverHermitTests(unittest.TestCase):
    """理发师换身份：假身份是隐士（174）时认知整包也要跟着搬。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable(function_body(cls.text, "BOTC_PutCogCover", clean=False))
        seat_body = function_body(cls.text, "BOTC_SeatTrueRole")
        start = seat_body.index("if (g_tokOn[(((g_teller * 14) + q) * 256) + 118]) {")
        fallback = seat_body.index("if (g_mark[(g_teller * 14) + q] - 1 == 174 && !g_tokOn")
        cls.true_role_block = executable(
            seat_body[start : matching_brace(seat_body, seat_body.index("{", fallback)) + 1]
        )

    def run_cover(self, card: int, tok: int, seat: int = 7):
        marks = Array(14 * 14, "g_mark")
        player_marks = Array(14 * 14, "g_mark")
        tokens = Array(14 * 14 * 256, "g_tokOn")
        believe = Array(14, "g_hermitBelieveRole")
        for i in range(14):
            believe.set(i, -1)
        why = Array(14, "g_who")
        why.set(seat, 5)
        scope = {
            "g_teller": 1,
            "g_who": why,
            "g_mark": marks,
            "g_tokOn": tokens,
            "g_hermitSeat": 0,
            "g_hermitBelieveRole": believe,
        }
        funcs = {
            "BOTC_PlayerRoleView": lambda s, card: believe.get(s) if believe.get(s) >= 0 else card,
        }
        run_function_body(self.body, scope, funcs, params=["q", "card", "tok"], args=[seat, card, tok])
        return scope, marks, tokens, believe

    def test_hermit_card_is_written_for_marionette(self) -> None:
        scope, marks, tokens, believe = self.run_cover(174, 118)
        self.assertEqual(marks.get((1 * 14) + 7), 175)                 # 魔典写「以为自己是隐士」
        self.assertEqual(marks.get((5 * 14) + 7), 175)                 # 玩家副本同样显示 174
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 118))        # 是提线木偶
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 179))       # 不是真隐士
        self.assertEqual(believe.get(7), -1)

    def test_hermit_card_keeps_true_role_93(self) -> None:
        scope, marks, tokens, believe = self.run_cover(174, 118)
        self.assertEqual(
            run_function_body(
                self.true_role_block, {"g_mark": marks, "g_tokOn": tokens, "g_teller": 1, "q": 7}, {}
            ),
            93,
        )

    def test_hermit_card_for_wudao_is_written(self) -> None:
        scope, marks, tokens, believe = self.run_cover(174, 140)
        self.assertEqual(marks.get((1 * 14) + 7), 175)
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 140))

    def test_real_hermit_cover_still_writes_records(self) -> None:
        scope, marks, tokens, believe = self.run_cover(174, 179)
        self.assertEqual(marks.get((1 * 14) + 7), 175)
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 7)
        self.assertEqual(believe.get(7), 174)

    def test_out_of_range_cards_are_still_rejected(self) -> None:
        for card in (173, 175, 179, 1000):
            with self.subTest(card=card):
                _, marks, tokens, _ = self.run_cover(card, 118)
                self.assertEqual(marks.get((1 * 14) + 7), 0)
                self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 118))

    def test_barber_swap_passes_hermit_card(self) -> None:
        body = function_body(self.text, "BOTC_BarberSwap")
        self.assertIn("BOTC_PutCogCover(a, cardB, cogB)", body)
        self.assertIn("BOTC_PutCogCover(b, cardA, cogA)", body)


class WudaoHermitCandidateTests(unittest.TestCase):
    """悟道者（118）的认知外来者候选：剧本含酒鬼 / 疯子时排除 174。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable(function_body(cls.text, "BOTC_WudaoCogHermitOk", clean=False))

    def run_ok(self, board_roles: list[int]) -> bool:
        board = _Board(7, board_roles)
        scope = {}
        funcs = {"BOTC_BoardHasRole": board.board_has_role}
        return bool(run_function_body(self.body, scope, funcs))

    def test_excludes_hermit_when_board_has_drunk(self) -> None:
        self.assertFalse(self.run_ok([0, 14, 174]))

    def test_excludes_hermit_when_board_has_lunatic(self) -> None:
        self.assertFalse(self.run_ok([0, 38, 174]))

    def test_keeps_hermit_when_board_has_neither(self) -> None:
        self.assertTrue(self.run_ok([0, 3, 118, 174]))
        self.assertTrue(self.run_ok([0, 3, 118]))

    def test_other_outsiders_are_not_affected(self) -> None:
        # 只有 174 受这条规则影响：判定只看 14 / 38，不看其它外来者
        self.assertNotIn("== 15", self.body)
        self.assertNotIn("== 101", self.body)
        self.assertTrue(self.run_ok([15, 101, 174]))

    def test_both_candidate_pools_are_guarded(self) -> None:
        deal = function_body(self.text, "BOTC_Deal")
        rs = function_body(self.text, "BOTC_RsApply")
        self.assertIn("if (pick == 174 && !BOTC_WudaoCogHermitOk()) { continue; }", deal)
        self.assertIn("if (s == 174 && !BOTC_WudaoCogHermitOk()) {", rs)
        # 认知覆盖类照旧排除，候选池没有别的放宽
        self.assertIn("if (pick == 14 || pick == 38) { continue; }", deal)
        self.assertIn("if (s == 14 || s == 38 || s == 83 || s == 118 || (s >= 143 && s <= 146)) {", rs)

    def test_wudao_believing_hermit_reads_true_role_118(self) -> None:
        clean = mask_galaxy_comments_and_strings(self.text)
        start = clean.index("if (g_mark[(g_teller * 14) + q] - 1 == 174 && !g_tokOn")
        opening = clean.index("{", start)
        closing = matching_brace(clean, opening)
        block = executable(clean[start : closing + 1])
        marks = Array(14 * 14, "g_mark")
        tokens = Array(14 * 14 * 256, "g_tokOn")
        marks.set((1 * 14) + 7, 175)
        scope = {"g_mark": marks, "g_tokOn": tokens, "g_teller": 1, "q": 7}
        self.assertEqual(run_function_body(block, scope, {}), 174)      # 普通隐士
        tokens.set(((1 * 14) + 7) * 256 + 140, True)
        self.assertIsNone(run_function_body(block, scope, {}))          # 悟道者：不按 174 读


class HermitCogImpairedTests(unittest.TestCase):
    """「是隐士」179 自带酒鬼 / 疯子功能：信息可错、能力不生效（2026-12-23）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_HermitCogImpaired")

    def run_check(self, board_roles: list[int], seat: int = 7, token: bool = True) -> bool:
        scope, funcs, _ = hermit_scope(board_roles, seat=seat, mark=174)
        if token:
            scope["g_tokOn"].set(((1 * 14) + seat) * 256 + 179, True)
        return bool(
            run_function_body(self.body, scope, funcs, params=["q"], args=[seat])
        )

    def test_board_with_drunk_marks_hermit_impaired(self) -> None:
        self.assertTrue(self.run_check([174, 14, 0]))

    def test_board_with_lunatic_marks_hermit_impaired(self) -> None:
        self.assertTrue(self.run_check([174, 38, 0]))

    def test_without_the_token_is_not_impaired(self) -> None:
        self.assertFalse(self.run_check([174, 14, 0], token=False))

    def test_board_without_cognitive_role_is_not_impaired(self) -> None:
        self.assertFalse(self.run_check([174, 0]))

    def test_teller_seat_is_not_impaired(self) -> None:
        self.assertFalse(self.run_check([174, 14, 0], seat=1))

    def test_impairment_is_wired_into_the_shared_check(self) -> None:
        core = function_body(self.text, "BOTC_SeatImpairedCore")
        self.assertIn("BOTC_HermitCogImpaired(q)", core)
        self.assertIn("BOTC_SeatImpaired", self.text)

    def test_game_start_backfills_manual_assignments(self) -> None:
        open_marks = function_body(self.text, "BOTC_OpeningMarkSync")
        self.assertIn("BOTC_HermitCogSync(i)", open_marks)
        self.assertIn("i <= 13", open_marks)


if __name__ == "__main__":
    unittest.main()
