"""配板阶段改身份后，真身 / 阵营 / 夜序立即按新角色生效（2026-12-29）。

用户口径（说书人反馈）：
    · 8 号座位初始角色是占卜师（5），说书人在**正式开局前**把它改成疯子（38），
      并设置了认知偏差（以为自己是某个恶魔）与假爪牙；
    · 首个夜晚自动唤醒时，这一格仍按**占卜师的首夜位次 58** 醒来（疯子首夜是 15），
      但假爪牙又确实按疯子发了 —— 说明身份层已经是疯子，夜序层还挂着旧角色；
    · 要求：改完角色后立即按新角色的真身、阵营与夜序生效，认知偏差内容与新身份一致。

根因：
    `BOTC_SetSeatRole()` 里「换身份 = 原角色离场」的整段清理（认知 token 8 / 49 / 118 / 140 /
    179、隐士引用、食人族吃到的疯子、**疯子假能力**、借来的能力）被 `g_started` 挡住
    （与审计 P0-1 同一处闸门）。正式开局前改身份只改写 `g_mark`，旧身份的能力层留在座位上：
    `BOTC_LunFakeNightOrder()` 又只认 `g_lunFakeAbilTo`、不看座位还是不是疯子，
    于是同一个座位在首夜既按疯子（15）醒来、也按旧占卜师的假能力（58）额外醒一次。

修复：
    · 新增 `BOTC_IdentityLayerClear()`：把跟着身份走的层一次性收干净；
    · `BOTC_SetSeatRole()` 在正式开局前（`!g_started`）改身份时也调用它；
    · `BOTC_LunFakeNightOrder()` 增加「座位已不是疯子就不再按假能力唤醒」的守卫。

行为用例直接执行 `scripts/BOTC.galaxy` 的真实函数体（galaxy_lite），
夜序表直接按脚本里的 `g_noAllFirst` / `g_noAllOther` 赋值播种，不写死数字。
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

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 1
SEAT = 8

FORTUNE_TELLER = 5
LUNATIC = 38
DEMON = 21
DRUNK = 14
HERMIT = 174
WUDao = 118

ROLE_ID_MAX = 1000

# 用例里用到的角色 → 阵营（与脚本 g_roleTeam 同口径）
TEAM_OF = {
    0: 0, 1: 0, 4: 0, 5: 0, 56: 0, 118: 0,
    14: 1, 38: 1, 174: 1,
    17: 2, 93: 2, 112: 2,
    21: 3, 111: 3, 134: 3,
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def strip_comments(text: str) -> str:
    """去掉 // 注释但保留字符串字面量（galaxy_lite 的 tokenizer 不认注释）。"""
    lines = []
    for line in text.splitlines():
        buf = []
        i = 0
        in_str = False
        while i < len(line):
            ch = line[i]
            if in_str:
                buf.append(ch)
                if ch == '"':
                    in_str = False
                i += 1
                continue
            if ch == '"':
                in_str = True
                buf.append(ch)
                i += 1
                continue
            if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                break
            buf.append(ch)
            i += 1
        lines.append("".join(buf))
    return "\n".join(lines)


def function_span(name: str) -> tuple[int, int]:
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
    start, end = function_span(name)
    return strip_comments(load_script()[start:end])


def function_clean(name: str) -> str:
    start, end = function_span(name)
    return clean_source()[start:end]


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start():match.end()]
        inner = signature[signature.index("(") + 1:signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")

CALL_RE = re.compile(r"\b(BOTC_[A-Za-z0-9_]+)\s*\(")
GLOBAL_ARRAY_RE = re.compile(r"\b(g_[A-Za-z0-9_]+)\s*\[")
GLOBAL_ASSIGN_RE = re.compile(r"\b(g_[A-Za-z0-9_]+)\s*(?:=|\+=|-=|\*=|/=)")
TABLE_RE = re.compile(r"g_noAll(First|Other)\[(\d+)\]\s*=\s*(\d+);")

TOK_ARRAY_SIZE = 14 * 14 * 256 + 8


def seed_order_tables() -> tuple[Array, Array]:
    """按脚本源码里真实的 g_noAllFirst / g_noAllOther 赋值播种夜序表。"""
    first = Array(1001, "g_noAllFirst")
    other = Array(1001, "g_noAllOther")
    for which, index, value in TABLE_RE.findall(load_script()):
        target = first if which == "First" else other
        target.set(int(index), int(value))
    return first, other


class IdentityHarness:
    """把 BOTC_SetSeatRole / BOTC_NightOrderOf 接进 galaxy_lite。"""

    REAL_FUNCS = (
        "BOTC_SetSeatRole",
        "BOTC_IdentityLayerClear",
        "BOTC_SeatTrueRole",
        "BOTC_IsLunatic",
        "BOTC_BelievedRole",
        "BOTC_NoFirstOf",
        "BOTC_NoOtherOf",
        "BOTC_NightOrder",
        "BOTC_NightOrderOf",
        "BOTC_LunFakeNightOrder",
    )

    def __init__(self) -> None:
        first, other = seed_order_tables()
        self.scope: dict = {
            "g_teller": TELLER,
            "g_started": False,
            "g_isNight": False,
            "g_nightNum": 0,
            "g_nightCursorOrd": 0,
            "g_wakeCurrentOrd": 0,
            "g_dealConfirmed": False,
            "g_hermitSeat": 0,
            "g_cannLunDemon": Array(200, "g_cannLunDemon"),
            "g_lunFakeAbil": 0,
            "g_lunFakeAbilTo": 0,
            "g_lunFakeNight": 0,
            "g_lunFakeActed": 0,
            "g_lunFakeKeepNight": 0,
            "g_lunFakeStop": False,
            "g_noAllFirst": first,
            "g_noAllOther": other,
        }
        for index in range(200):
            self.scope["g_cannLunDemon"].set(index, -1)

        self.cleared_grants: list[int] = []
        self.messages: list[str] = []
        self.face_clears: list[int] = []

        self.funcs: dict = {}
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self._add_doubles()

    # ── 真实函数接线 ────────────────────────────────────────────
    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs, lenient=True)

        return wrapper

    def _add_doubles(self) -> None:
        scope = self.scope
        self.funcs["BOTC_RoleTeam"] = lambda r: TEAM_OF.get(r, -1)
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        self.funcs["BOTC_RoleIsCustom"] = lambda r: 301 <= r <= 500
        self.funcs["BOTC_SeatDead"] = lambda q: False
        self.funcs["BOTC_SeatImpaired"] = lambda q: False
        self.funcs["BOTC_PlayerRoleView"] = lambda seat, role: role
        self.funcs["BOTC_PerceivedAlign"] = lambda q: 0
        self.funcs["BOTC_GrantLostByRoleChange"] = self.grant_lost
        self.funcs["BOTC_FaceStateClear"] = self.face_clear
        self.funcs["BOTC_PmStore"] = lambda p, s: self.messages.append(s)
        self.funcs["BOTC_NameStr"] = lambda q: f"座位{q}"
        self.funcs["BOTC_RoleNameStyled"] = lambda r: f"角色{r}"
        self.funcs["BOTC_RoleNameSafe"] = lambda r: f"角色{r}"
        self.funcs["BOTC_ActorJinxConflict"] = lambda role, seat: False
        self.funcs["BOTC_ActorJinxSwapAllow"] = lambda seat, old, new: False
        self.funcs["BOTC_RoleInPlay"] = lambda r: False
        self.funcs["BOTC_RiotJinxNightOn"] = lambda: False
        self.funcs["BOTC_LeviathanJinxNightOn"] = lambda: False
        # 其余被调用的 BOTC_* / 引擎函数统一按 0 / false 处理
        for name in self._body_calls():
            if name in self.funcs:
                continue
            self.funcs[name] = lambda *a, **k: 0
        self.funcs["BOTC_GrantLostByRoleChange"] = self.grant_lost
        self.funcs["BOTC_FaceStateClear"] = self.face_clear
        for name in ("BOTC_PmStore",):
            self.funcs[name] = lambda p, s: self.messages.append(s)
        self.funcs["BOTC_NameStr"] = lambda q: f"座位{q}"
        self.funcs["BOTC_RoleNameStyled"] = lambda r: f"角色{r}"

    def _body_calls(self) -> set[str]:
        names: set[str] = set()
        pending = list(self.REAL_FUNCS)
        seen: set[str] = set()
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            try:
                body = function_body(name)
            except AssertionError:
                continue
            for match in CALL_RE.findall(body):
                names.add(match)
                if match in self.REAL_FUNCS and match not in seen:
                    pending.append(match)
        for body in (function_body("BOTC_SetSeatRole"),):
            names.update(CALL_RE.findall(body))
        return names

    # ── 替身 ──────────────────────────────────────────────────
    def grant_lost(self, q: int) -> None:
        self.scope["g_grantRoleBy"].set(q, 0)
        self.cleared_grants.append(q)

    def face_clear(self, q: int) -> None:
        self.scope["g_faceShow"].set(q, 0)
        self.face_clears.append(q)

    # ── 布景 ──────────────────────────────────────────────────
    def ensure_arrays(self) -> None:
        """把脚本里会下标读写的全局数组都补成 Array（越界会直接报错）。"""
        for body in (function_body("BOTC_SetSeatRole"), function_body("BOTC_NightOrderOf"),
                     function_body("BOTC_SeatTrueRole"), function_body("BOTC_IsLunatic"),
                     function_body("BOTC_BelievedRole"), function_body("BOTC_LunFakeNightOrder"),
                     function_body("BOTC_NoOtherOf"), function_body("BOTC_NoFirstOf")):
            for name in GLOBAL_ARRAY_RE.findall(body):
                if name in self.scope and isinstance(self.scope[name], Array):
                    continue
                size = TOK_ARRAY_SIZE if "Tok" in name or "tok" in name else 200
                self.scope[name] = Array(size, name)
            for name in GLOBAL_ASSIGN_RE.findall(body):
                if name in self.scope:
                    continue
                self.scope[name] = 0
        if "g_grantRoleBy" not in self.scope:
            self.scope["g_grantRoleBy"] = Array(200, "g_grantRoleBy")
        if "g_faceShow" not in self.scope:
            self.scope["g_faceShow"] = Array(200, "g_faceShow")

    def seat_on(self, seat: int) -> None:
        self.scope["g_seatOn"].set(seat, True)

    def mark(self, seat: int, role: int) -> None:
        self.scope["g_mark"].set((TELLER * 14) + seat, role + 1)

    def tok(self, seat: int, token: int, on: bool = True) -> None:
        self.scope["g_tokOn"].set((((TELLER * 14) + seat) * 256) + token, on)

    def tok_on(self, seat: int, token: int) -> bool:
        return bool(self.scope["g_tokOn"].get((((TELLER * 14) + seat) * 256) + token))

    def enter_first_night(self) -> None:
        self.scope["g_started"] = True
        self.scope["g_isNight"] = True
        self.scope["g_nightNum"] = 1

    def build(self) -> "IdentityHarness":
        self.ensure_arrays()
        for seat in range(2, 14):
            self.scope.setdefault("g_seatOn", Array(200, "g_seatOn")).set(seat, True)
        self.seat_on(SEAT)
        self.mark(SEAT, FORTUNE_TELLER)
        self.scope["g_seatFirstNight"] = Array(200, "g_seatFirstNight")
        self.scope["g_seatFirstNight"].set(SEAT, 1)
        self.scope["g_nanaGainNight"] = Array(200, "g_nanaGainNight")
        # 占卜师是「每个夜晚」行动类（act == 1），假能力夜序要靠它才算得出来
        self.scope["g_roleAct"] = Array(200, "g_roleAct")
        self.scope["g_roleAct"].set(FORTUNE_TELLER, 1)
        self.scope["g_hermitBelieveRole"] = Array(200, "g_hermitBelieveRole")
        for index in range(200):
            self.scope["g_hermitBelieveRole"].set(index, -1)
        return self

    # ── 调用 ──────────────────────────────────────────────────
    def call(self, name: str, *args):
        return self.funcs[name](*args)

    def set_role(self, role: int, seat: int = SEAT) -> None:
        self.call("BOTC_SetSeatRole", TELLER, seat, role)

    def apply_lunatic_cognition(self, believed: int, seat: int = SEAT) -> None:
        """按 BOTC_PickRole 模式 62 的口径收尾：魔典写「以为的角色」+ 打「是疯子」49。"""
        self.mark(seat, believed)
        self.tok(seat, 49, True)


class PregameIdentityLayerTests(unittest.TestCase):
    """配板阶段改身份：真身 / 阵营 / 认知 / 夜序一起跟新角色走。"""

    def build(self) -> IdentityHarness:
        harness = IdentityHarness().build()
        harness.ensure_arrays()
        return harness

    def test_pregame_change_to_lunatic_moves_night_order_to_15(self) -> None:
        harness = self.build()
        harness.set_role(LUNATIC)
        harness.apply_lunatic_cognition(DEMON)
        harness.enter_first_night()
        self.assertEqual(harness.call("BOTC_NightOrderOf", SEAT), 15)

    def test_pregame_change_keeps_true_role_and_team(self) -> None:
        harness = self.build()
        harness.set_role(LUNATIC)
        harness.apply_lunatic_cognition(DEMON)
        self.assertEqual(harness.call("BOTC_SeatTrueRole", SEAT), LUNATIC)
        self.assertEqual(harness.call("BOTC_RoleTeam", LUNATIC), 1)
        self.assertEqual(harness.call("BOTC_BelievedRole", SEAT), DEMON)

    def test_cognition_matches_the_new_identity_only(self) -> None:
        harness = self.build()
        # 旧的认知层残留：是酒鬼 / 是悟道者 / 是隐士 + 隐士引用
        harness.tok(SEAT, 8, True)
        harness.tok(SEAT, 140, True)
        harness.tok(SEAT, 179, True)
        harness.scope["g_hermitSeat"] = SEAT
        harness.scope["g_hermitBelieveRole"].set(SEAT, FORTUNE_TELLER)
        harness.set_role(LUNATIC)
        harness.apply_lunatic_cognition(DEMON)
        for stale in (8, 140, 179):
            self.assertFalse(harness.tok_on(SEAT, stale), stale)
        self.assertTrue(harness.tok_on(SEAT, 49))
        self.assertEqual(harness.scope["g_hermitSeat"], 0)
        self.assertEqual(harness.scope["g_hermitBelieveRole"].get(SEAT), -1)
        self.assertEqual(
            harness.scope["g_mark"].get((TELLER * 14) + SEAT), DEMON + 1
        )
        self.assertEqual(harness.call("BOTC_SeatTrueRole", SEAT), LUNATIC)

    def test_stale_lunatic_fake_ability_no_longer_wakes_at_old_role(self) -> None:
        """报告的直接症状：旧占卜师的假能力记录还挂着 → 首夜 58 位额外醒一次。"""
        harness = self.build()
        harness.scope["g_lunFakeAbil"] = FORTUNE_TELLER + 1
        harness.scope["g_lunFakeAbilTo"] = SEAT
        harness.scope["g_lunFakeNight"] = 1
        harness.scope["g_lunFakeActed"] = 0
        harness.scope["g_lunFakeStop"] = False
        # 配板阶段改身份：这一格还没进夜，旧的假能力记录原来不会被收回
        harness.set_role(LUNATIC)
        harness.apply_lunatic_cognition(DEMON)
        self.assertEqual(harness.scope["g_lunFakeAbil"], 0)
        self.assertEqual(harness.scope["g_lunFakeAbilTo"], 0)
        harness.enter_first_night()
        self.assertEqual(harness.call("BOTC_NightOrder", FORTUNE_TELLER), 58)
        self.assertEqual(harness.call("BOTC_LunFakeNightOrder", SEAT), 0)
        self.assertEqual(harness.call("BOTC_NightOrderOf", SEAT), 15)

    def test_stale_fake_ability_never_wakes_a_non_lunatic_seat(self) -> None:
        """守卫兜底：即使记录因为别的路径留下来，非疯子座位也不能被按 58 位唤醒。"""
        harness = self.build()
        harness.scope["g_lunFakeAbil"] = FORTUNE_TELLER + 1
        harness.scope["g_lunFakeAbilTo"] = SEAT
        harness.scope["g_lunFakeNight"] = 1
        harness.scope["g_lunFakeKeepNight"] = 1
        harness.scope["g_lunFakeActed"] = 0
        harness.scope["g_lunFakeStop"] = False
        harness.enter_first_night()
        self.assertEqual(harness.call("BOTC_SeatTrueRole", SEAT), FORTUNE_TELLER)
        self.assertEqual(harness.call("BOTC_LunFakeNightOrder", SEAT), 0)

    def test_stale_ability_layer_is_recycled_in_pregame(self) -> None:
        harness = self.build()
        harness.scope["g_grantRoleBy"].set(SEAT, FORTUNE_TELLER + 1)
        harness.set_role(LUNATIC)
        self.assertEqual(harness.scope["g_grantRoleBy"].get(SEAT), 0)
        self.assertIn(SEAT, harness.cleared_grants)

    def test_change_back_follows_the_new_role_immediately(self) -> None:
        harness = self.build()
        harness.set_role(LUNATIC)
        harness.apply_lunatic_cognition(DEMON)
        harness.enter_first_night()
        self.assertEqual(harness.call("BOTC_NightOrderOf", SEAT), 15)
        harness.set_role(FORTUNE_TELLER)
        self.assertEqual(harness.call("BOTC_SeatTrueRole", SEAT), FORTUNE_TELLER)
        self.assertEqual(harness.call("BOTC_NightOrderOf", SEAT), 58)


class LunFakeNightOrderGuardTests(unittest.TestCase):
    """假能力记录只在「座位仍是疯子」时才生效。"""

    def build(self) -> IdentityHarness:
        harness = IdentityHarness().build()
        harness.ensure_arrays()
        harness.scope["g_lunFakeAbil"] = FORTUNE_TELLER + 1
        harness.scope["g_lunFakeAbilTo"] = SEAT
        harness.scope["g_lunFakeNight"] = 1
        harness.scope["g_lunFakeKeepNight"] = 1
        harness.scope["g_lunFakeActed"] = 0
        harness.scope["g_lunFakeStop"] = False
        harness.enter_first_night()
        return harness

    def test_non_lunatic_seat_is_not_woken(self) -> None:
        harness = self.build()
        harness.mark(SEAT, FORTUNE_TELLER)
        self.assertEqual(harness.call("BOTC_LunFakeNightOrder", SEAT), 0)

    def test_lunatic_seat_still_gets_the_fake_ability(self) -> None:
        harness = self.build()
        harness.mark(SEAT, LUNATIC)
        self.assertEqual(harness.call("BOTC_LunFakeNightOrder", SEAT), 58)

    def test_token_lunatic_also_counts(self) -> None:
        harness = self.build()
        harness.mark(SEAT, DEMON)
        harness.tok(SEAT, 49, True)
        self.assertEqual(harness.call("BOTC_LunFakeNightOrder", SEAT), 58)


class WiringTests(unittest.TestCase):
    """接线守卫：清理入口、调用位置与夜序守卫都留在正确的地方。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_single_definition(self) -> None:
        self.assertEqual(
            self.text.count("void BOTC_IdentityLayerClear (int seat) {"), 1
        )

    def test_pregame_call_precedes_the_mark_write(self) -> None:
        body = function_body("BOTC_SetSeatRole")
        call = body.index("BOTC_IdentityLayerClear(seat);")
        self.assertIn("!g_started && oldR != roleIdx", body[:call])
        self.assertLess(call, body.index("g_mark[(ob * 14) + seat] = roleIdx + 1;"))

    def test_helper_clears_the_identity_layers(self) -> None:
        body = function_body("BOTC_IdentityLayerClear")
        for token in (8, 13, 49, 70, 97, 118, 123, 140, 179):
            self.assertIn(f"g_tokOn[base + {token}] = false;", body, token)
        for line in (
            "g_hermitSeat = 0;",
            "g_hermitBelieveRole[seat] = -1;",
            "g_cannLun[seat] = false;",
            "g_cannLunDemon[seat] = -1;",
            "g_lunFakeAbil = 0;",
            "g_lunFakeAbilTo = 0;",
            "g_lunFakeAct[seat] = false;",
            "BOTC_GrantLostByRoleChange(seat);",
        ):
            self.assertIn(line, body, line)

    def test_lun_fake_order_checks_the_lunatic_state_first(self) -> None:
        body = function_body("BOTC_LunFakeNightOrder")
        guard = body.index("if (!BOTC_IsLunatic(q)) {")
        self.assertLess(guard, body.index("if (g_lunFakeAbil <= 0 || g_lunFakeAbilTo != q)"))

    def test_night_order_tables_are_the_source_of_truth(self) -> None:
        first, _ = seed_order_tables()
        self.assertEqual(first.get(FORTUNE_TELLER), 58)
        self.assertEqual(first.get(LUNATIC), 15)


if __name__ == "__main__":
    unittest.main()
