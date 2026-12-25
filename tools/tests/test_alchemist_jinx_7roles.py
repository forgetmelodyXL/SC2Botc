"""相克 · 炼金术士（95）× 七个爪牙（用户 2026-12-25）。

落地口径：
    · 随机配板先抽一次「炼金术士本应获得的爪牙能力」（本剧本爪牙池，与说书人面板同一份清单）；
    · 命中 寡妇18 / 间谍75 / 亡魂180 / 提线木偶93 / 主谋42 / 街头风琴手140 / 蛊雕162 时按相克改写：
      炼金术士本局**没有借用能力**（不写 g_alcBorrowBy、不打 token 123、不改魔典标记、不留选能力入口）；
      对应的爪牙一定在场（主谋改为一定不在场）；
      首夜只告知「你本应获得XXX的能力」，其余效果（在场 / 不在场 / 醉酒）按规则内部处理；
    · 寡妇 / 间谍 / 亡魂 / 蛊雕：每次处决后存活的炼金术士可以公开猜测一名存活玩家，
      猜对则恶魔当晚必须选择那名玩家；
    · 街头风琴手：风琴手一定在场；两人都清醒时改为双方都醉酒（已醉酒的一方不再额外叠加）；
    · 7 只全部从说书人「给炼金术士选能力」的面板黑名单掉；
    · 召唤师那条相克优先，同一局只命中一条。

行为用例在 galaxy_lite 里直接执行脚本真实函数体；配板 / 夜序 / 判胜的接线用源码结构断言锁定，
避免另抄一份算法。
"""

from __future__ import annotations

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
TOKEN_SLOTS = 14 * 14 * 256
SPY = 18
MASTERMIND = 42
WIDOW = 75
MARIONETTE = 93
ALCHEMIST = 95
WIZARD = 98
ORGAN = 140
GUDIAO = 162
WRAITH = 180
JINX_ROLES = [SPY, MASTERMIND, WIDOW, MARIONETTE, ORGAN, GUDIAO, WRAITH]
TOK_ALCHEMIST = 123
TOK_DRUNK = 24
DRUNK_ROLE = 14


def raw_source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(raw_source())
    return _CLEAN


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


def strip_comments(text: str) -> str:
    """只去注释，保留字符串字面量（galaxy_lite 支持字符串拼接）。"""
    out: list[str] = []
    index = 0
    in_string = False
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < len(text):
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "/":
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and index + 1 < len(text) and text[index + 1] == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(raw_source()[start:end])


def body_of(name: str) -> str:
    """取函数（含注释）的原始正文，用于结构断言。"""
    start, end = function_span(name)
    return raw_source()[start:end]


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)

    def texts(self) -> str:
        return "".join(str(call[1]) for call in self.calls if len(call) > 1)


def _role_names() -> Array:
    names = Array(200, "g_roleName")
    names.set(SPY, "间谍")
    names.set(MASTERMIND, "主谋")
    names.set(WIDOW, "寡妇")
    names.set(MARIONETTE, "提线木偶")
    names.set(ALCHEMIST, "炼金术士")
    names.set(WIZARD, "巫师")
    names.set(ORGAN, "街头风琴手")
    names.set(GUDIAO, "蛊雕")
    names.set(WRAITH, "亡魂")
    names.set(DRUNK_ROLE, "酒鬼")
    return names


def _board(*roles: int, board: int = 7) -> Array:
    table = Array(151 * 256, "g_boardRole")
    for i, role in enumerate(roles):
        table.set((board * 256) + i, role)
    return table


def base_scope(truth: dict[int, int] | None = None, board: int = 7) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_board": board,
        "g_boardRole": _board(SPY, WIDOW, GUDIAO, WRAITH, ORGAN, MARIONETTE, MASTERMIND, ALCHEMIST, WIZARD),
        "g_boardRoleN": _board_n(board, 9),
        "g_seatOn": seat_on,
        "g_who": Array(14, "g_who"),
        "g_roleName": _role_names(),
        "g_mark": Array(14 * 14, "g_mark"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
        "g_faceShow": Array(14, "g_faceShow"),
        "g_grantRoleBy": Array(14, "g_grantRoleBy"),
        "g_scrUsed": Array(1001, "g_scrUsed"),
        "g_alcJinxPick": -1,
        "g_alcJinxRole": -1,
        "g_alcJinxFixed": False,
        "g_alcJinxSeat": 0,
        "g_alcJinxOrganOn": False,
        "g_alcSummonerDeal": False,
        "_truth": truth or {},
    }


def _board_n(board: int, count: int) -> Array:
    table = Array(151, "g_boardRoleN")
    table.set(board, count)
    return table


def truth_func(scope: dict):
    def _seat_true_role(q: int) -> int:
        return int(scope["_truth"].get(q, -1))

    return _seat_true_role


def role_in_play_func(scope: dict, in_play):
    def _role_in_play(r: int) -> bool:
        return r in in_play

    return _role_in_play


def run(name: str, scope: dict, funcs: dict | None = None, params=None, args=()):
    """把 funcs 直接并进同一个 scope，让函数体里的全局写入回写到 scope。"""
    if funcs:
        scope.update(funcs)
    return run_function_body(function_body(name), scope, scope, params=params, args=args)


def real_funcs(scope: dict, *names: str) -> dict:
    """把脚本里的真实函数体包成可调用对象，供被测函数内部调用（不另抄一份实现）。"""
    clean = clean_source()
    out: dict = {}
    for name in names:
        signature = param_names(clean, name)
        body = function_body(name)

        def _make(target_body: str, target_params: list[str]):
            def _call(*args):
                return run_function_body(target_body, scope, scope, params=target_params, args=args)

            return _call

        out[name] = _make(body, signature)
    return out


class JinxRoleTableTest(unittest.TestCase):
    """【相克角色表】黑名单固定是这 7 只。"""

    def _is_role(self, role: int) -> bool:
        scope = base_scope()
        return bool(run("BOTC_AlcJinxIsRole", scope, real_funcs(scope, "BOTC_AlcJinxIsRole"), ["r"], [role]))

    def test_seven_jinx_roles(self) -> None:
        for role in JINX_ROLES:
            self.assertTrue(self._is_role(role), f"{role} 应在相克表内")

    def test_other_minions_are_not_banned(self) -> None:
        for role in (17, 20, 67, 98, 99, 150):
            self.assertFalse(self._is_role(role), f"{role} 不应在相克表内")

    def test_borrow_ban_matches_same_seven(self) -> None:
        scope = base_scope()
        funcs = real_funcs(scope, "BOTC_AlcJinxIsRole")
        for role in range(0, 200):
            got = bool(run("BOTC_AlcJinxBorrowBanned", scope, funcs, ["r"], [role]))
            self.assertEqual(got, role in JINX_ROLES, f"{role} 黑名单口径不一致")


class DealPrepareTest(unittest.TestCase):
    """【配板抽能力】从本剧本爪牙池抽一次；召唤师相克优先、剧本没有炼金术士不抽。"""

    def _prepare(self, board_roles, board_has_95: bool = True, summoner: bool = False,
                 rnd: int = 1) -> dict:
        scope = base_scope()
        scope["g_alcSummonerDeal"] = summoner
        scope["g_boardRole"] = _board(*board_roles)
        scope["g_boardRoleN"] = _board_n(7, len(board_roles))
        scope["g_alcJinxPick"] = 9          # 上一局的残留，必须被清掉
        scope["g_alcJinxRole"] = 9

        def _board_has_role(r: int) -> bool:
            if r == ALCHEMIST:
                return board_has_95
            return r in board_roles

        funcs = {
            "BOTC_BoardHasRole": _board_has_role,
            "BOTC_RoleTeam": lambda r: 2 if r in (SPY, MASTERMIND, WIDOW, MARIONETTE, ORGAN, GUDIAO, WRAITH, WIZARD) else 0,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "RandomInt": lambda a, b: rnd,
        }
        funcs.update(real_funcs(scope, "BOTC_AlcJinxIsRole"))
        run("BOTC_AlcJinxDealPrepare", scope, funcs)
        return scope

    def test_draws_last_candidate_when_random_keeps_landing(self) -> None:
        scope = self._prepare([ALCHEMIST, WIDOW, WIZARD])
        self.assertEqual(scope["g_alcJinxPick"], WIZARD)
        self.assertEqual(scope["g_alcJinxRole"], -1)      # 巫师不是相克角色 → 正常固定能力

    def test_draw_hits_jinx_role(self) -> None:
        scope = self._prepare([ALCHEMIST, WIDOW])
        self.assertEqual(scope["g_alcJinxPick"], WIDOW)
        self.assertEqual(scope["g_alcJinxRole"], WIDOW)

    def test_duplicated_board_role_is_drawn_once(self) -> None:
        scope = self._prepare([ALCHEMIST, GUDIAO, GUDIAO])
        self.assertEqual(scope["g_alcJinxPick"], GUDIAO)
        self.assertEqual(scope["g_alcJinxRole"], GUDIAO)

    def test_no_draw_when_random_never_lands(self) -> None:
        scope = self._prepare([ALCHEMIST, WIDOW], rnd=2)
        self.assertEqual(scope["g_alcJinxPick"], -1)
        self.assertEqual(scope["g_alcJinxRole"], -1)

    def test_summoner_jinx_has_priority(self) -> None:
        scope = self._prepare([ALCHEMIST, WIDOW], summoner=True)
        self.assertEqual(scope["g_alcJinxPick"], -1)
        self.assertEqual(scope["g_alcJinxRole"], -1)

    def test_board_without_alchemist_does_not_draw(self) -> None:
        scope = self._prepare([WIDOW, WIZARD], board_has_95=False)
        self.assertEqual(scope["g_alcJinxPick"], -1)

    def test_prepare_clears_previous_state(self) -> None:
        scope = self._prepare([ALCHEMIST, WIDOW], summoner=True)
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = 5
        scope["g_alcJinxOrganOn"] = True
        scope = self._prepare([ALCHEMIST, WIDOW], summoner=True)
        self.assertFalse(scope["g_alcJinxFixed"])
        self.assertEqual(scope["g_alcJinxSeat"], 0)
        self.assertFalse(scope["g_alcJinxOrganOn"])


class ForceMinionTest(unittest.TestCase):
    """【强制在场】第一个爪牙名额直接发相克角色；主谋那条方向相反。"""

    def _force(self, role: int, used: int | None = None) -> int:
        scope = base_scope()
        scope["g_alcJinxRole"] = role
        if used is not None:
            scope["g_scrUsed"].set(used, True)
        funcs = {"BOTC_BoardHasRole": lambda r: r in JINX_ROLES}
        return int(run("BOTC_AlcJinxForceMinion", scope, funcs))

    def test_forces_widow(self) -> None:
        self.assertEqual(self._force(WIDOW), WIDOW)

    def test_mastermind_is_never_forced_in(self) -> None:
        self.assertEqual(self._force(MASTERMIND), -1)

    def test_no_force_without_jinx(self) -> None:
        self.assertEqual(self._force(-1), -1)

    def test_no_force_when_already_dealt(self) -> None:
        self.assertEqual(self._force(WIDOW, used=WIDOW), -1)

    def test_no_force_when_role_not_on_board(self) -> None:
        scope = base_scope()
        scope["g_alcJinxRole"] = WIDOW
        funcs = {"BOTC_BoardHasRole": lambda r: False}
        self.assertEqual(int(run("BOTC_AlcJinxForceMinion", scope, funcs)), -1)


class BanMastermindTest(unittest.TestCase):
    """【主谋一定不在场】只有剧本里还有别的爪牙时才真的把 42 从爪牙池拿掉。"""

    def _ban(self, role: int, board_roles) -> bool:
        scope = base_scope()
        scope["g_alcJinxRole"] = role
        scope["g_boardRole"] = _board(*board_roles)
        scope["g_boardRoleN"] = _board_n(7, len(board_roles))
        funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: 2 if r in (SPY, MASTERMIND, WIDOW, MARIONETTE, ORGAN, GUDIAO, WRAITH) else 0,
        }
        return bool(run("BOTC_AlcJinxBanMastermind", scope, funcs))

    def test_ban_when_other_minions_exist(self) -> None:
        self.assertTrue(self._ban(MASTERMIND, [ALCHEMIST, MASTERMIND, WIDOW]))

    def test_no_ban_without_mastermind_jinx(self) -> None:
        self.assertFalse(self._ban(WIDOW, [ALCHEMIST, MASTERMIND, WIDOW]))

    def test_no_ban_when_mastermind_is_the_only_minion(self) -> None:
        self.assertFalse(self._ban(MASTERMIND, [ALCHEMIST, MASTERMIND]))


class EnsureTest(unittest.TestCase):
    """【配板收尾】命中相克 → 本局没有借用能力 + 首夜告知「你本应获得XXX的能力」。"""

    def _ensure(self, jinx_role: int, pick: int | None = None, truth: dict | None = None,
                summoner: bool = False, in_play=(WIDOW,)) -> tuple[dict, _Recorder, _Recorder, _Recorder]:
        scope = base_scope(truth if truth is not None else {5: ALCHEMIST})
        scope["g_alcJinxRole"] = jinx_role
        scope["g_alcJinxPick"] = pick if pick is not None else (jinx_role if jinx_role >= 0 else WIZARD)
        scope["g_alcSummonerDeal"] = summoner
        info = _Recorder()
        pm = _Recorder()
        organ = _Recorder()
        funcs = {
            "BOTC_SeatTrueRole": truth_func(scope),
            "BOTC_RoleInPlay": role_in_play_func(scope, in_play),
            "BOTC_InfoSeat": info,
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
            "BOTC_AlcOrganJinxSync": organ,
        }
        run("BOTC_AlchemistJinxEnsure", scope, funcs)
        return scope, info, pm, organ

    def test_jinx_hit_leaves_no_borrowed_ability(self) -> None:
        scope, info, pm, _ = self._ensure(WIDOW)
        self.assertTrue(scope["g_alcJinxFixed"])
        self.assertEqual(scope["g_alcJinxSeat"], 5)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), 0)
        self.assertFalse(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_ALCHEMIST))
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), 0)

    def test_jinx_hit_first_night_text(self) -> None:
        _, info, _, _ = self._ensure(WIDOW)
        self.assertEqual(len(info.calls), 1)
        self.assertEqual(info.calls[0][1], "【信息】你本应获得寡妇的能力")

    def test_jinx_hit_does_not_leak_presence_text(self) -> None:
        _, info, _, _ = self._ensure(GUDIAO)
        text = info.calls[0][1]
        self.assertNotIn("在场", text)
        self.assertNotIn("不在场", text)
        self.assertNotIn("没有获得", text)

    def test_every_jinx_role_reports_its_own_name(self) -> None:
        names = {SPY: "间谍", MASTERMIND: "主谋", WIDOW: "寡妇", MARIONETTE: "提线木偶",
                 ORGAN: "街头风琴手", GUDIAO: "蛊雕", WRAITH: "亡魂"}
        for role, name in names.items():
            _, info, _, _ = self._ensure(role)
            self.assertEqual(info.calls[0][1], f"【信息】你本应获得{name}的能力", f"{name} 文案不对")

    def test_mastermind_jinx_reports_missing_exclusion(self) -> None:
        _, _, pm, _ = self._ensure(MASTERMIND, in_play=(MASTERMIND,))
        self.assertIn("请手工换掉", pm.texts())

    def test_forced_presence_missing_warns_storyteller(self) -> None:
        _, _, pm, _ = self._ensure(WRAITH, in_play=())
        self.assertIn("请手工在魔典上补一名亡魂", pm.texts())

    def test_forced_presence_ok_does_not_warn(self) -> None:
        _, _, pm, _ = self._ensure(WRAITH, in_play=(WRAITH,))
        self.assertNotIn("请手工在魔典上补", pm.texts())

    def test_organ_jinx_runs_drunk_sync(self) -> None:
        _, _, _, organ = self._ensure(ORGAN, in_play=(ORGAN,))
        self.assertEqual(len(organ.calls), 1)

    def test_non_jinx_draw_fixes_ability_and_tells_player(self) -> None:
        scope, info, pm, _ = self._ensure(-1, pick=WIZARD)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), WIZARD + 1)
        self.assertTrue(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_ALCHEMIST))
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), WIZARD + 1)
        self.assertEqual(info.calls[0][1], "【信息】你得知巫师")
        self.assertIn("首夜不再给他选能力", pm.texts())

    def test_no_true_alchemist_keeps_flags_off(self) -> None:
        scope, info, pm, _ = self._ensure(WIDOW, truth={5: DRUNK_ROLE})
        self.assertFalse(scope["g_alcJinxFixed"])
        self.assertEqual(info.calls, [])
        self.assertIn("没有发出真身炼金术士", pm.texts())

    def test_idempotent(self) -> None:
        scope, _, _, _ = self._ensure(WIDOW)
        self.assertTrue(scope["g_alcJinxFixed"])
        again = _Recorder()
        info = _Recorder()
        funcs = {"BOTC_SeatTrueRole": truth_func(scope), "BOTC_InfoSeat": info, "BOTC_PmStore": again}
        run("BOTC_AlchemistJinxEnsure", scope, funcs)
        self.assertEqual(info.calls, [])
        self.assertEqual(again.calls, [])

    def test_summoner_jinx_skips_this_branch(self) -> None:
        scope, info, _, _ = self._ensure(WIDOW, summoner=True)
        self.assertFalse(scope["g_alcJinxFixed"])
        self.assertEqual(info.calls, [])

    def test_no_draw_does_nothing(self) -> None:
        scope = base_scope({5: ALCHEMIST})
        scope["g_alcJinxPick"] = -1
        info = _Recorder()
        run("BOTC_AlchemistJinxEnsure", scope, {"BOTC_SeatTrueRole": truth_func(scope), "BOTC_InfoSeat": info})
        self.assertFalse(scope["g_alcJinxFixed"])
        self.assertEqual(info.calls, [])


class AbilityEntryTest(unittest.TestCase):
    """【能力入口】命中相克时整块关掉：自动唤醒不弹、手动唤醒也不弹。"""

    def _flags(self, jinx_role: int, seat: int = 5) -> tuple[bool, bool]:
        scope = base_scope({seat: ALCHEMIST})
        scope["g_alcJinxRole"] = jinx_role
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = seat
        fixed = bool(run("BOTC_AlcJinxFixedSeat", scope, {}, ["q"], [seat]))
        no_ability = bool(run("BOTC_AlcJinxNoAbility", scope, real_funcs(scope, "BOTC_AlcJinxFixedSeat"), ["q"], [seat]))
        return fixed, no_ability

    def test_jinx_hit_disables_ability_entry(self) -> None:
        fixed, no_ability = self._flags(WIDOW)
        self.assertTrue(fixed)
        self.assertTrue(no_ability)

    def test_non_jinx_draw_keeps_manual_override(self) -> None:
        fixed, no_ability = self._flags(-1)
        self.assertTrue(fixed)
        self.assertFalse(no_ability)

    def test_other_seat_is_not_touched(self) -> None:
        scope = base_scope({6: ALCHEMIST})
        scope["g_alcJinxRole"] = WIDOW
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = 5
        funcs = real_funcs(scope, "BOTC_AlcJinxFixedSeat")
        self.assertFalse(bool(run("BOTC_AlcJinxNoAbility", scope, funcs, ["q"], [6])))


class GuessRoleTest(unittest.TestCase):
    """【公开猜测】相克命中时只允许猜命中那一只；没有相克仍是间谍 / 寡妇二选一。"""

    def _guess(self, jinx_role: int, fixed: bool = True):
        scope = base_scope({5: ALCHEMIST})
        scope["g_alcJinxRole"] = jinx_role
        scope["g_alcJinxFixed"] = fixed
        scope["g_alcJinxSeat"] = 5
        only = int(run("BOTC_AlcGuessRole", scope))
        funcs = real_funcs(scope, "BOTC_AlcGuessRole")
        allowed = {r: bool(run("BOTC_AlcGuessRoleAllowed", scope, funcs, ["role"], [r])) for r in JINX_ROLES}
        return only, allowed

    def test_widow_jinx_only_allows_widow(self) -> None:
        only, allowed = self._guess(WIDOW)
        self.assertEqual(only, WIDOW)
        self.assertTrue(allowed[WIDOW])
        for role in (SPY, GUDIAO, WRAITH):
            self.assertFalse(allowed[role])

    def test_spy_gudiao_wraith_jinx_allow_that_role(self) -> None:
        for role in (SPY, GUDIAO, WRAITH):
            only, allowed = self._guess(role)
            self.assertEqual(only, role)
            self.assertTrue(allowed[role])

    def test_non_guess_jinx_allows_nothing(self) -> None:
        for role in (MASTERMIND, MARIONETTE, ORGAN):
            only, allowed = self._guess(role)
            self.assertEqual(only, -1)
            self.assertFalse(any(allowed.values()))

    def test_without_jinx_legacy_pair(self) -> None:
        only, allowed = self._guess(-1)
        self.assertEqual(only, -1)
        self.assertTrue(allowed[SPY])
        self.assertTrue(allowed[WIDOW])
        self.assertFalse(allowed[GUDIAO])
        self.assertFalse(allowed[WRAITH])

    def test_before_fixed_keeps_legacy_pair(self) -> None:
        only, allowed = self._guess(WIDOW, fixed=False)
        self.assertEqual(only, -1)
        self.assertTrue(allowed[SPY])
        self.assertTrue(allowed[WIDOW])
        self.assertFalse(allowed[GUDIAO])


class OrganJinxTest(unittest.TestCase):
    """【街头风琴手】两人都清醒 → 双方都醉酒；已醉酒的一方不再额外叠加。"""

    def _sync(self, alc_seat: int = 5, organ_seat: int = 7, impaired=(), dead=()):
        scope = base_scope({alc_seat: ALCHEMIST, organ_seat: ORGAN})
        scope["g_alcJinxRole"] = ORGAN
        scope["g_alcJinxFixed"] = True
        scope["g_alcJinxSeat"] = alc_seat
        pm = _Recorder()
        info = _Recorder()

        def _impaired(q: int) -> bool:
            return q in impaired

        funcs = {
            "BOTC_SeatOfRole": lambda r: organ_seat if r == ORGAN else 0,
            "BOTC_SeatDead": lambda q: q in dead,
            "BOTC_SeatImpaired": _impaired,
            "BOTC_PmStore": pm,
            "BOTC_InfoSeat": info,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
        }
        result = bool(run("BOTC_AlcOrganJinxSync", scope, funcs))
        return result, scope, pm, info

    def test_both_sober_become_drunk(self) -> None:
        result, scope, pm, info = self._sync()
        self.assertTrue(result)
        self.assertTrue(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_DRUNK))
        self.assertTrue(scope["g_tokOn"].get(((TELLER * 14) + 7) * 256 + TOK_DRUNK))
        self.assertIn("双方都醉酒", pm.texts())
        self.assertEqual(len(info.calls), 2)

    def test_already_drunk_side_gets_no_second_token(self) -> None:
        result, scope, _, _ = self._sync(impaired=(7,))
        self.assertFalse(result)
        self.assertFalse(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_DRUNK))
        self.assertFalse(scope["g_tokOn"].get(((TELLER * 14) + 7) * 256 + TOK_DRUNK))

    def test_dead_organ_does_nothing(self) -> None:
        result, _, _, _ = self._sync(dead=(7,))
        self.assertFalse(result)

    def test_without_organ_jinx_does_nothing(self) -> None:
        scope = base_scope({5: ALCHEMIST, 7: ORGAN})
        scope["g_alcJinxRole"] = WIDOW
        scope["g_alcJinxSeat"] = 5
        funcs = {"BOTC_SeatOfRole": lambda r: 7, "BOTC_SeatDead": lambda q: False,
                 "BOTC_SeatImpaired": lambda q: False}
        self.assertFalse(bool(run("BOTC_AlcOrganJinxSync", scope, funcs)))
        self.assertFalse(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_DRUNK))

    def test_missing_organ_seat_does_nothing(self) -> None:
        result, _, _, _ = self._sync(organ_seat=0)
        self.assertFalse(result)


class WiringTest(unittest.TestCase):
    """配板 / 夜序 / 面板黑名单接线：入口都必须真的被调用到。"""

    def test_deal_prepares_and_forces(self) -> None:
        body = body_of("BOTC_Deal")
        self.assertIn("BOTC_AlcJinxDealPrepare();", body)
        self.assertIn("BOTC_AlcJinxForceMinion();", body)
        self.assertIn("g_scrUsed[pick] = true;", body)

    def test_mastermind_is_skipped_in_four_pick_sites(self) -> None:
        self.assertEqual(body_of("BOTC_PickBoardRoleKind").count("r == 42 && BOTC_AlcJinxBanMastermind()"), 3)
        self.assertEqual(body_of("BOTC_PickBoardLastResort").count("r == 42 && BOTC_AlcJinxBanMastermind()"), 1)

    def test_ensure_runs_before_summoner_initial_setup(self) -> None:
        for name in ("BOTC_SetupAdjustRun", "BOTC_ConfirmDeal"):
            body = body_of(name)
            self.assertIn("BOTC_AlchemistJinxEnsure();", body)
            self.assertLess(
                body.index("BOTC_AlchemistJinxEnsure();"),
                body.index("BOTC_SummonerInitialSetup();"),
                f"{name} 必须先落地炼金术士相克，再跑召唤师初始化",
            )

    def test_first_night_panel_is_skipped(self) -> None:
        body = body_of("BOTC_WakeApply")
        self.assertEqual(body.count("!BOTC_AlcJinxNoAbility(q)"), 2)
        self.assertEqual(body.count("manual || !BOTC_AlcJinxFixedSeat(q)"), 2)

    def test_alchemist_panel_hides_banned_roles(self) -> None:
        body = body_of("BOTC_AlcBorrowOpen")
        self.assertIn("BOTC_AlcJinxBorrowBanned(g_gridSlot[q])", body)

    def test_panel_pick_cannot_bypass_blacklist(self) -> None:
        self.assertIn("BOTC_AlcJinxBorrowBanned(idx)", body_of("BOTC_PickChoose"))
        self.assertIn("if (mode == 21 && BOTC_AlcJinxBorrowBanned(r))", body_of("BOTC_PickModeRoleAllowed"))

    def test_guess_flow_uses_jinx_role(self) -> None:
        self.assertIn("only = BOTC_AlcGuessRole();", body_of("BOTC_AlchemistAsk"))
        self.assertIn("BOTC_AlcGuessRoleAllowed(role)", body_of("BOTC_AlchemistPickRole"))
        self.assertIn("BOTC_AlcGuessRoleAllowed(role)", body_of("BOTC_AlchemistGuess"))

    def test_organ_open_runs_drunk_sync(self) -> None:
        self.assertIn("BOTC_AlcOrganJinxSync();", body_of("BOTC_OrganOpen"))

    def test_marionette_ensure_keeps_forced_role(self) -> None:
        self.assertIn("if (r == g_alcJinxRole)", body_of("BOTC_AlchemistMarionetteEnsure"))

    def test_reset_clears_jinx_state(self) -> None:
        body = body_of("BOTC_ResetGameVars")
        for line in ("g_alcJinxPick = -1;", "g_alcJinxRole = -1;", "g_alcJinxFixed = false;",
                     "g_alcJinxSeat = 0;", "g_alcJinxOrganOn = false;"):
            self.assertIn(line, body)


if __name__ == "__main__":
    unittest.main()
