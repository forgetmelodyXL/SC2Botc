"""无神论者（83）强制不中毒 / 不醉酒 回归检查（2026-12-20）。

需求口径：无神论者一旦中毒 / 醉酒，能力失效 → 场上没有存活恶魔 → BOTC_CheckWin 立即判善良胜，
说书人已经无法再用「打破规则」阻止，所以必须在所有入口直接取消。

覆盖：
  1. 中毒 / 醉酒 token 清单（BOTC_TokIsImpairTok）覆盖全部来源，且不误伤失去能力类 token；
  2. BOTC_AtheistImpairImmune：在场且存活的无神论者才免疫，死亡 / 离场 / 别的身份都不算；
     并且免疫**只在场上没有存活恶魔时生效** —— 有存活恶魔（含小怪宝照看者）时照常可中毒 / 醉酒，
     恶魔中途死亡 / 出现时判定立刻跟着变；
  3. 各个毒醉来源（通用中毒、侍臣、旅店老板、吟游诗人、解谜大师、水手、心上人、哲学家……）
     落在无神论者身上时 BOTC_SeatIsDrunk / BOTC_SeatIsPoisoned 一律返回 false，落到别人身上照旧；
  4. BOTC_SeatImpairedCore 因此返回 false → 能力不会失效（这才是「游戏不会立刻结束」的关键）；
  5. 手动放置 token（BOTC_AtheistBlockTokAdd）被拦，撤掉 / 别人 / 非毒醉 token 不受影响；
  6. 自动来源的提示同一夜只发一次（BOTC_AtheistImpairSync），下一夜可以再发一次；
  7. 中途变成无神论者时清掉身上已有的毒醉标记（BOTC_AtheistImpairPurge）；
  8. 接线：BOTC_TokToggleAt 拦在写入之前、BOTC_SetSeatRole 变 83 时清标记、tick 每拍提示、百科文本已改口。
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
from galaxy_lite import Array, param_names, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
ATHEIST = 3
OTHER = 5
TOKEN_SLOTS = 14 * 14 * 256

# g_tokName 里全部「中毒 / 醉酒」标记
POISON_TOKENS = {
    7: "中毒",
    63: "中毒（普卡）",
    80: "中毒（诺-达鲺）",
    81: "中毒（亡骨魔）",
    85: "中毒（舞蛇人）",
    96: "中毒（寡妇）",
    120: "中毒（痢蛭）",
    138: "中毒",
    169: "中毒（限）",
    178: "中毒（食人族）",
    198: "蛊毒（蛊雕）",
    230: "中毒（通用）",
}
DRUNK_TOKENS = {
    24: "醉酒",
    53: "醉酒1（侍臣）",
    54: "醉酒2（侍臣）",
    55: "醉酒3（侍臣）",
    59: "醉酒（水手）",
    60: "醉酒（旅店老板）",
    61: "醉酒（莽夫）",
    62: "醉酒（吟游诗人）",
    82: "醉酒（心上人）",
    90: "醉酒（哲学家）",
    126: "醉酒（村夫）",
    129: "醉酒（解谜大师）",
    136: "醉酒（店小二）",
    142: "醉酒（道士）",
    144: "醉酒（鸩）",
    164: "醉酒（街头风琴手）",
    196: "醉酒（酒保）",
    217: "醉酒（戏子（改））",
    231: "醉酒（通用）",
}
ALL_IMPAIR = {**POISON_TOKENS, **DRUNK_TOKENS}

# 不是中毒 / 醉酒：失去能力、状态记账、阵营、认知偏差
NOT_IMPAIR = (50, 125, 177, 224, 14, 15, 70, 179, 18)


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def tok(seat: int, token: int) -> int:
    return ((TELLER * 14) + seat) * 256 + token


def base_scope() -> dict:
    seat_on = Array(14, "g_seatOn")
    for i in range(2, 14):
        seat_on.set(i, True)
    return {
        "g_teller": TELLER,
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_seatOn": seat_on,
        "g_deadShown": Array(14, "g_deadShown"),
        "g_liveCorpse": Array(14, "g_liveCorpse"),
        "g_athImmuneEval": 0,
        "g_athImpairNight": -1,
        "g_athImpairSeat": 0,
        "g_nightNum": 1,
        "g_started": True,
        "g_philoDrunkEval": 0,
        "g_lmOn": False,
        "g_lmSeat": 0,
    }


def real(scope: dict, funcs: dict, *names: str) -> None:
    """把脚本里的真实函数体装进 funcs，便于串起来跑（形参按名字绑定，局部变量互不干扰）。"""
    clean = mask_galaxy_comments_and_strings(SCRIPT.read_text(encoding="utf-8-sig"))
    for name in names:
        body = function_body(name)
        params = param_names(clean, name)
        funcs[name] = lambda *args, _b=body, _p=params: run_function_body(_b, scope, funcs, _p, args)


DEMON = 7
IMP = 21                    # 小恶魔：恶魔阵营


def base_funcs(scope: dict, roles=None, dead=None) -> dict:
    """默认：3 号是无神论者且在场存活，5 号是普通镇民；默认场上没有恶魔。"""
    role_map = {ATHEIST: 83, OTHER: 0} if roles is None else roles
    dead_set = set() if dead is None else dead
    calls = {"notice": [], "grim": 0}

    def notice(seat, kind, t):
        calls["notice"].append((seat, kind, t))

    funcs = {
        "BOTC_SeatRealRole": lambda q: role_map.get(q, 0),
        "BOTC_SeatTrueRole": lambda q: role_map.get(q, 0),
        "BOTC_RoleTeam": lambda r: 3 if r == IMP else 0,
        "BOTC_RoleIsCustom": lambda r: 301 <= r <= 1000,
        "BOTC_SettledDead": lambda q: q in dead_set,
        "BOTC_SeatDead": lambda q: q in dead_set,
        "BOTC_SeatDead": lambda q: q in dead_set,
        "BOTC_SeatImpaired": lambda q: False,
        "BOTC_SeatImpairedRaw": lambda q: False,
        "BOTC_SeatAlign": lambda q: 0,
        "BOTC_PhiloDrunkTargetOf": lambda q: False,
        "BOTC_DxeDrunkOn": lambda q: bool(scope["g_tokOn"].get(tok(q, 136))),
        "BOTC_MonkSafe": lambda q: False,
        "BOTC_PukkaPoisonOn": lambda: True,
        "BOTC_HarmTokFromDemon": lambda q, t: False,
        "BOTC_LleechPoisonOn": lambda: True,
        "BOTC_AngelSkillBlocked": lambda q: False,
        "BOTC_HermitCogImpaired": lambda q: False,
        "BOTC_MissionaryActive": lambda: False,
        "BOTC_NameStr": lambda q: f"{q}号",
        "BOTC_GrimRender": lambda ob: calls.__setitem__("grim", calls["grim"] + 1),
        "BOTC_SysSubText": lambda s: s,
        "UIDisplayMessage": lambda group, area, text: None,
        "PlayerGroupSingle": lambda p: p,
        "BOTC_PmOff": lambda: False,
        "BOTC_PmStore": lambda p, s: None,
        "BOTC_AtheistImpairNotice": notice,
        "g_tokName": list(range(256)),
        # 【V6】自定义毒醉 token（256..511）由 test_custom_token_impair.py 覆盖；
        #   本文件只跑 0..255 内置槽，这里固定按「本局没有自定义 token」返回，既有预期不变。
        "BOTC_TokCustomImpairOn": lambda t: False,
        "BOTC_SeatHasCustomImpairTok": lambda q: False,
        # 【V6】BOTC_AtheistBlockTokAdd 的「已经亮着」判定改为走统一访问器；0..255 与旧直算等价。
        "BOTC_TokGet": lambda ob, seat, t: bool(scope["g_tokOn"].get((((ob * 14) + seat) * 256) + t)),
    }
    funcs["_calls"] = calls
    return funcs


def chain(scope: dict, funcs: dict) -> dict:
    """把中毒 / 醉酒这条判定链上的真实函数体串起来（提示函数保持 mock，便于计数）。"""
    real(
        scope,
        funcs,
        "BOTC_DemonAliveOn",
        "BOTC_AtheistImpairImmune",
        "BOTC_TokIsImpairTok",
        "BOTC_SeatHasImpairMark",
        "BOTC_AtheistBlockTokAdd",
        "BOTC_SeatIsDrunkRaw",
        "BOTC_SeatIsDrunk",
        "BOTC_SeatIsPoisonedOther",
        "BOTC_SeatIsPoisoned",
        "BOTC_SeatImpairedCore",
        "BOTC_AtheistImpairNeedNotice",
        "BOTC_AtheistImpairSync",
        "BOTC_AtheistImpairPurge",
    )
    return funcs


class TokListTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_TokIsImpairTok")

    def run_list(self, t: int) -> bool:
        scope = base_scope()
        scope["t"] = t
        return bool(run_function_body(self.body, scope, base_funcs(scope)))

    def test_every_poison_and_drunk_token_is_listed(self) -> None:
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t, name=name):
                self.assertTrue(self.run_list(t), f"{t}「{name}」应算中毒 / 醉酒")

    def test_lost_ability_and_state_tokens_are_not_listed(self) -> None:
        for t in NOT_IMPAIR:
            with self.subTest(token=t):
                self.assertFalse(self.run_list(t), f"{t} 不是中毒 / 醉酒，不能被拦")

    def test_token_name_table_matches_test_table(self) -> None:
        """防止 g_tokName 改名 / 换号后测试表悄悄失准。"""
        source = load_script()
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t):
                pattern = rf'g_tokName\[{t}\]\s*=\s*"{re.escape(name)}"'
                self.assertRegex(source, pattern)


class ImmuneSeatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistImpairImmune")

    def run_immune(self, scope, funcs) -> bool:
        scope["q"] = ATHEIST
        return bool(run_function_body(self.body, scope, funcs))

    def test_alive_atheist_on_seat_is_immune(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        self.assertTrue(self.run_immune(scope, funcs))

    def test_dead_atheist_is_not_immune(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, dead={ATHEIST}))
        self.assertFalse(self.run_immune(scope, funcs))

    def test_atheist_off_seat_is_not_immune(self) -> None:
        scope = base_scope()
        scope["g_seatOn"].set(ATHEIST, False)
        funcs = chain(scope, base_funcs(scope))
        self.assertFalse(self.run_immune(scope, funcs))

    def test_other_role_is_not_immune(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, roles={ATHEIST: 80, OTHER: 83}))
        self.assertFalse(self.run_immune(scope, funcs))

    def test_teller_grid_is_never_immune(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, roles={1: 83}))
        self.assertFalse(self.run_immune(scope, funcs))


class ImpairCancelTests(unittest.TestCase):
    """每个毒醉来源落在无神论者身上都被取消，落在别人身上照常生效。"""

    def setUp(self) -> None:
        self.scope = base_scope()
        self.funcs = chain(self.scope, base_funcs(self.scope))

    def drunk(self, seat: int) -> bool:
        self.scope["q"] = seat
        return bool(run_function_body(function_body("BOTC_SeatIsDrunk"), self.scope, self.funcs))

    def poisoned(self, seat: int) -> bool:
        self.scope["q"] = seat
        return bool(run_function_body(function_body("BOTC_SeatIsPoisoned"), self.scope, self.funcs))

    def impaired(self, seat: int) -> bool:
        self.scope["q"] = seat
        return bool(
            run_function_body(function_body("BOTC_SeatImpairedCore"), self.scope, self.funcs)
        )

    def test_every_source_is_cancelled_on_atheist(self) -> None:
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t, name=name):
                self.scope["g_tokOn"].set(tok(ATHEIST, t), True)
                try:
                    if t in POISON_TOKENS:
                        self.assertFalse(self.poisoned(ATHEIST), f"{name} 不该让无神论者中毒")
                    else:
                        self.assertFalse(self.drunk(ATHEIST), f"{name} 不该让无神论者醉酒")
                    # 关键：能力不会因此失效（否则 BOTC_AtheistOn() 变 false → 立即判善良胜）
                    self.assertFalse(self.impaired(ATHEIST), f"{name} 不该让无神论者失去能力")
                finally:
                    self.scope["g_tokOn"].set(tok(ATHEIST, t), False)

    def test_every_source_still_works_on_other_players(self) -> None:
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t, name=name):
                self.scope["g_tokOn"].set(tok(OTHER, t), True)
                try:
                    if t in POISON_TOKENS:
                        self.assertTrue(self.poisoned(OTHER), f"{name} 对普通玩家照旧生效")
                    else:
                        self.assertTrue(self.drunk(OTHER), f"{name} 对普通玩家照旧生效")
                    self.assertTrue(self.impaired(OTHER))
                finally:
                    self.scope["g_tokOn"].set(tok(OTHER, t), False)

    def test_dead_atheist_loses_protection(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, dead={ATHEIST}))
        scope["g_tokOn"].set(tok(ATHEIST, 7), True)
        scope["q"] = ATHEIST
        self.assertTrue(
            bool(run_function_body(function_body("BOTC_SeatIsPoisoned"), scope, funcs))
        )

    def test_philosopher_drunk_target_is_cancelled(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        scope["q"] = ATHEIST
        funcs["BOTC_PhiloDrunkTargetOf"] = lambda q: q == ATHEIST
        self.assertFalse(
            bool(run_function_body(function_body("BOTC_SeatIsDrunk"), scope, funcs))
        )
        scope["q"] = OTHER
        funcs["BOTC_PhiloDrunkTargetOf"] = lambda q: q == OTHER
        self.assertTrue(
            bool(run_function_body(function_body("BOTC_SeatIsDrunk"), scope, funcs))
        )


class ManualTokenBlockTests(unittest.TestCase):
    """说书人手动放置中毒 / 醉酒 token 被拦。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistBlockTokAdd")

    def blocked(self, scope, funcs, ob, seat, t) -> bool:
        scope["ob"] = ob
        scope["seat"] = seat
        scope["t"] = t
        scope["q"] = seat          # 内层 BOTC_AtheistImpairImmune 用同名参数 q
        return bool(run_function_body(self.body, scope, funcs))

    def test_teller_cannot_place_any_poison_or_drunk_on_atheist(self) -> None:
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t, name=name):
                scope = base_scope()
                funcs = chain(scope, base_funcs(scope))
                self.assertTrue(self.blocked(scope, funcs, TELLER, ATHEIST, t), f"{name} 应被拦住")
                self.assertFalse(scope["g_tokOn"].get(tok(ATHEIST, t)))

    def test_removing_an_existing_token_is_allowed(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        scope["g_tokOn"].set(tok(ATHEIST, 7), True)
        self.assertFalse(self.blocked(scope, funcs, TELLER, ATHEIST, 7))

    def test_non_impair_tokens_are_not_blocked(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        for t in NOT_IMPAIR:
            with self.subTest(token=t):
                self.assertFalse(self.blocked(scope, funcs, TELLER, ATHEIST, t))

    def test_other_seats_are_not_blocked(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        self.assertFalse(self.blocked(scope, funcs, TELLER, OTHER, 7))

    def test_dead_atheist_is_not_blocked(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, dead={ATHEIST}))
        self.assertFalse(self.blocked(scope, funcs, TELLER, ATHEIST, 7))

    def test_player_private_rows_are_not_blocked(self) -> None:
        """玩家自己那份魔典上的标记是私人备注，不参与结算，也不该拦住。"""
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        self.assertFalse(self.blocked(scope, funcs, OTHER, ATHEIST, 7))


class AutoNoticeTests(unittest.TestCase):
    """自动来源（侍臣 / 旅店老板 / 吟游诗人……）落在无神论者身上时只提示一次。"""

    def setUp(self) -> None:
        self.scope = base_scope()
        self.funcs = chain(self.scope, base_funcs(self.scope))
        self.calls = self.funcs["_calls"]

    def sync(self) -> None:
        run_function_body(function_body("BOTC_AtheistImpairSync"), self.scope, self.funcs)

    def test_one_notice_per_night(self) -> None:
        self.scope["g_tokOn"].set(tok(ATHEIST, 62), True)      # 吟游诗人醉酒
        self.sync()
        self.assertEqual(len(self.calls["notice"]), 1)
        self.assertEqual(self.calls["notice"][0][0], ATHEIST)
        self.assertEqual(self.calls["notice"][0][1], 1, "自动来源用 kind 1")
        self.sync()
        self.sync()
        self.assertEqual(len(self.calls["notice"]), 1, "同一夜重复施加只能提示一次")

    def test_next_night_notifies_again(self) -> None:
        self.scope["g_tokOn"].set(tok(ATHEIST, 59), True)      # 水手醉酒
        self.sync()
        self.scope["g_nightNum"] = 2
        self.sync()
        self.assertEqual(len(self.calls["notice"]), 2)

    def test_no_notice_without_marks(self) -> None:
        self.sync()
        self.assertEqual(self.calls["notice"], [])

    def test_no_notice_for_other_players(self) -> None:
        self.scope["g_tokOn"].set(tok(OTHER, 24), True)
        self.sync()
        self.assertEqual(self.calls["notice"], [])

    def test_no_notice_before_game_starts(self) -> None:
        self.scope["g_started"] = False
        self.scope["g_tokOn"].set(tok(ATHEIST, 24), True)
        self.sync()
        self.assertEqual(self.calls["notice"], [])

    def test_no_notice_after_death(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope, dead={ATHEIST}))
        scope["g_tokOn"].set(tok(ATHEIST, 24), True)
        run_function_body(function_body("BOTC_AtheistImpairSync"), scope, funcs)
        self.assertEqual(funcs["_calls"]["notice"], [])

    def test_notice_wording_matches_manual_block(self) -> None:
        """自动取消与手动拦截共用同一个提示函数，口径必须一致。"""
        self.scope["g_tokOn"].set(tok(ATHEIST, 24), True)
        self.sync()
        self.assertEqual(self.calls["notice"][0][1], 1)
        self.assertIn("BOTC_AtheistImpairNotice(seat, 2, t)", function_body("BOTC_TokToggleAt"))
        self.assertIn("BOTC_AtheistImpairNotice(seat, 3, 0)", function_body("BOTC_AtheistImpairPurge"))
        source = load_script()
        self.assertIn("已按「说书人打破规则」自动取消", source)


class PurgeTests(unittest.TestCase):
    """中途变成无神论者时清掉身上已有的毒醉标记。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_AtheistImpairPurge")

    def test_clears_every_impair_token_and_keeps_others(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        for t in ALL_IMPAIR:
            scope["g_tokOn"].set(tok(ATHEIST, t), True)
        for t in NOT_IMPAIR:
            scope["g_tokOn"].set(tok(ATHEIST, t), True)
        scope["seat"] = ATHEIST
        run_function_body(self.body, scope, funcs)
        for t, name in ALL_IMPAIR.items():
            with self.subTest(token=t):
                self.assertFalse(scope["g_tokOn"].get(tok(ATHEIST, t)), f"{name} 应被清掉")
        for t in NOT_IMPAIR:
            with self.subTest(token=t):
                self.assertTrue(scope["g_tokOn"].get(tok(ATHEIST, t)), f"{t} 不该被清掉")
        self.assertEqual(funcs["_calls"]["grim"], 1)
        self.assertEqual(len(funcs["_calls"]["notice"]), 1)

    def test_does_not_touch_other_seats(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        scope["g_tokOn"].set(tok(OTHER, 7), True)
        scope["seat"] = ATHEIST
        run_function_body(self.body, scope, funcs)
        self.assertTrue(scope["g_tokOn"].get(tok(OTHER, 7)))

    def test_quiet_when_nothing_to_clear(self) -> None:
        scope = base_scope()
        funcs = chain(scope, base_funcs(scope))
        scope["seat"] = ATHEIST
        run_function_body(self.body, scope, funcs)
        self.assertEqual(funcs["_calls"]["notice"], [])
        self.assertEqual(funcs["_calls"]["grim"], 0)


class DemonConditionTests(unittest.TestCase):
    """【追加口径】免疫只在场上没有存活恶魔时生效（用户 2026-12-20）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.immune_body = function_body("BOTC_AtheistImpairImmune")
        cls.demon_body = function_body("BOTC_DemonAliveOn")

    def build(self, roles=None, dead=None, lm_on=False, lm_seat=0):
        scope = base_scope()
        scope["g_lmOn"] = lm_on
        scope["g_lmSeat"] = lm_seat
        roles = {ATHEIST: 83, OTHER: 0} if roles is None else dict(roles)
        funcs = chain(scope, base_funcs(scope, roles=roles, dead=dead))
        return scope, funcs, roles

    def demon_alive(self, scope, funcs) -> bool:
        return bool(run_function_body(self.demon_body, scope, funcs))

    def immune(self, scope, funcs, seat=ATHEIST) -> bool:
        scope["q"] = seat
        return bool(run_function_body(self.immune_body, scope, funcs))

    def poisoned(self, scope, funcs, seat) -> bool:
        scope["q"] = seat
        return bool(run_function_body(function_body("BOTC_SeatIsPoisoned"), scope, funcs))

    def drunk(self, scope, funcs, seat) -> bool:
        scope["q"] = seat
        return bool(run_function_body(function_body("BOTC_SeatIsDrunk"), scope, funcs))

    def impaired(self, scope, funcs, seat) -> bool:
        scope["q"] = seat
        return bool(run_function_body(function_body("BOTC_SeatImpairedCore"), scope, funcs))

    # ── 判定本身 ────────────────────────────────────────────────
    def test_no_living_demon_detected_by_default(self) -> None:
        scope, funcs, _ = self.build()
        self.assertFalse(self.demon_alive(scope, funcs))

    def test_living_demon_detected(self) -> None:
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: IMP})
        self.assertTrue(self.demon_alive(scope, funcs))

    def test_dead_demon_is_not_living(self) -> None:
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: IMP}, dead={DEMON})
        self.assertFalse(self.demon_alive(scope, funcs))

    def test_lil_monsta_carrier_counts_as_living_demon(self) -> None:
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: 0}, lm_on=True, lm_seat=DEMON)
        self.assertTrue(self.demon_alive(scope, funcs))
        scope, funcs, _ = self.build(
            roles={ATHEIST: 83, DEMON: 0}, dead={DEMON}, lm_on=True, lm_seat=DEMON
        )
        self.assertFalse(self.demon_alive(scope, funcs))

    # ── 免疫开关 ────────────────────────────────────────────────
    def test_immune_only_without_living_demon(self) -> None:
        scope, funcs, _ = self.build()
        self.assertTrue(self.immune(scope, funcs))
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: IMP})
        self.assertFalse(self.immune(scope, funcs))

    def test_symptoms_apply_normally_while_demon_alive(self) -> None:
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: IMP})
        scope["g_tokOn"].set(tok(ATHEIST, 7), True)      # 中毒
        scope["g_tokOn"].set(tok(ATHEIST, 24), True)     # 醉酒
        self.assertTrue(self.poisoned(scope, funcs, ATHEIST))
        self.assertTrue(self.drunk(scope, funcs, ATHEIST))
        self.assertTrue(self.impaired(scope, funcs, ATHEIST))

    def test_immunity_returns_when_demon_dies(self) -> None:
        scope, funcs, _ = self.build(roles={ATHEIST: 83, DEMON: IMP}, dead={DEMON})
        scope["g_tokOn"].set(tok(ATHEIST, 7), True)
        self.assertTrue(self.immune(scope, funcs))
        self.assertFalse(self.poisoned(scope, funcs, ATHEIST))
        self.assertFalse(self.impaired(scope, funcs, ATHEIST))

    def test_immunity_drops_when_demon_appears(self) -> None:
        """同一局内恶魔中途出现 / 死亡，判定必须动态跟着变。"""
        scope, funcs, roles = self.build(roles={ATHEIST: 83})
        self.assertTrue(self.immune(scope, funcs))
        roles[DEMON] = IMP                       # 麻脸巫婆 / 召唤师造出恶魔
        self.assertFalse(self.immune(scope, funcs))
        roles[DEMON] = 0                         # 恶魔被换走 / 不再是恶魔
        self.assertTrue(self.immune(scope, funcs))

    def test_manual_block_respects_demon_condition(self) -> None:
        scope, funcs, roles = self.build(roles={ATHEIST: 83})
        scope["ob"] = TELLER
        scope["seat"] = ATHEIST
        scope["t"] = 7
        scope["q"] = ATHEIST
        add = function_body("BOTC_AtheistBlockTokAdd")
        self.assertTrue(bool(run_function_body(add, scope, funcs)))
        roles[DEMON] = IMP
        self.assertFalse(bool(run_function_body(add, scope, funcs)), "有存活恶魔时不得拦")

    def test_auto_notice_silent_while_demon_alive(self) -> None:
        scope, funcs, roles = self.build(roles={ATHEIST: 83, DEMON: IMP})
        scope["g_tokOn"].set(tok(ATHEIST, 24), True)
        run_function_body(function_body("BOTC_AtheistImpairSync"), scope, funcs)
        self.assertEqual(funcs["_calls"]["notice"], [], "有存活恶魔时不提示自动取消")
        roles[DEMON] = 0
        run_function_body(function_body("BOTC_AtheistImpairSync"), scope, funcs)
        self.assertEqual(len(funcs["_calls"]["notice"]), 1, "恶魔没了就恢复提示")


class WiringTests(unittest.TestCase):
    """接线顺序与文档文本。"""

    @staticmethod
    def flat(name: str) -> str:
        return " ".join(function_body(name).split())

    def test_token_toggle_blocks_before_write(self) -> None:
        body = self.flat("BOTC_TokToggleAt")
        guard = body.find("BOTC_AtheistBlockTokAdd(ob, seat, t)")
        write = body.find("g_tokOn[(((ob * 14) + seat) * 256) + t] = !g_tokOn[(((ob * 14) + seat) * 256) + t];")
        self.assertGreater(guard, 0, "BOTC_TokToggleAt 必须调用统一拦截条件")
        self.assertGreater(write, 0)
        self.assertLess(guard, write, "拦截必须在真正写入 token 之前")
        self.assertIn("BOTC_AtheistImpairNotice(seat, ", body)

    def test_four_predicates_share_the_guard(self) -> None:
        for name in (
            "BOTC_SeatIsDrunkRaw",
            "BOTC_SeatIsDrunk",
            "BOTC_SeatIsPoisonedOther",
            "BOTC_SeatIsPoisoned",
        ):
            with self.subTest(function=name):
                self.assertIn("BOTC_AtheistImpairImmune(q)", self.flat(name))

    def test_role_change_to_atheist_purges_marks(self) -> None:
        body = self.flat("BOTC_SetSeatRole")
        self.assertIn("roleIdx == 83", body)
        self.assertIn("BOTC_AtheistImpairPurge(seat)", body)

    def test_immunity_requires_no_living_demon(self) -> None:
        self.assertIn("BOTC_DemonAliveOn()", self.flat("BOTC_AtheistImpairImmune"))
        # 与 BOTC_CheckWin 的「无存活恶魔 → 善良胜」同口径：只看确定死亡 + 阵营 3
        demon = self.flat("BOTC_DemonAliveOn")
        self.assertIn("BOTC_SettledDead(i)", demon)
        self.assertIn("BOTC_RoleTeam(r) == 3", demon)
        self.assertIn("g_lmOn", demon)

    def test_tick_runs_auto_notice(self) -> None:
        self.assertIn("BOTC_AtheistImpairSync();", self.flat("BOTC_Tick_Func"))

    def test_new_state_reset_per_game(self) -> None:
        source = load_script()
        self.assertIn("g_athImpairNight = -1;", source)
        self.assertIn("g_athImmuneEval = 0;", source)

    def test_tips_no_longer_claim_game_ends(self) -> None:
        source = load_script()
        self.assertNotIn("成功中毒或醉酒将立即结束游戏", source)
        self.assertNotIn("无神论者成功中毒或醉酒将立即结束游戏", source)
        self.assertIn("任何来源的中毒 / 醉酒都会按「说书人打破规则」自动取消", source)


if __name__ == "__main__":
    unittest.main()
