"""相克 · 炼金术士（95）× 召唤师（150）回归（用户 2026-12-25）。

落地口径（用户 2026-12-25 三条纠偏后的定稿）：
    · 剧本同时含 95 与 150 → 随机配板把炼金术士的能力固定为召唤师，召唤师不参与爪牙抽取；
    · 与召唤师本人同一开局：复用 BOTC_SummonerInitialSetup 的「移除初始恶魔 → 补一名镇民 → 待召唤」，
      开局 0 恶魔；前两天没有恶魔在场游戏不结束；
    · 首夜不再弹「选择借到的爪牙」面板，配板收尾直接私聊告知炼金术士他获得的是召唤师；
    · 获得该能力的炼金术士不获得伪装（BOTC_BluffSummonerMode 不把他当召唤师收件人）；
    · 能力使用只选恶魔角色、不选玩家，由说书人决定哪名玩家变成邪恶恶魔；
    · 任何恶魔角色都可选（允许与场上恶魔重复，不按「已在场」挡）：选定即生效并消耗，只有中毒 / 醉酒才不生效（但仍消耗）；
    · 第三个夜晚之后交给通用的无恶魔口径：天亮时场上没有存活恶魔 → 判善良胜；有恶魔存活则不判；
    · 炼金术士在这次选择完成之前死亡 → 邪恶阵营获胜（保留）。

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
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
TOKEN_SLOTS = 14 * 14 * 256
ALCHEMIST = 95
SUMMONER = 150
DRUNK = 14
PUKKA = 44
IMP = 21
TOK_ALCHEMIST = 123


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


def _role_names() -> Array:
    names = Array(200, "g_roleName")
    names.set(ALCHEMIST, "炼金术士")
    names.set(SUMMONER, "召唤师")
    names.set(IMP, "小恶魔")
    names.set(PUKKA, "普卡")
    return names


def jinx_scope(truth: dict[int, int]) -> dict:
    seat_on = Array(14, "g_seatOn")
    for seat in range(2, 14):
        seat_on.set(seat, True)
    return {
        "g_teller": TELLER,
        "g_seatOn": seat_on,
        "g_who": Array(14, "g_who"),
        "g_roleName": _role_names(),
        "g_mark": Array(14 * 14, "g_mark"),
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
        "g_faceShow": Array(14, "g_faceShow"),
        "g_grantRoleBy": Array(14, "g_grantRoleBy"),
        "g_alcSummonerDeal": False,
        "g_alcSummonerOn": False,
        "g_alcSummonerSeat": 0,
        "g_alcSummonerDone": False,
        "g_summonerDone": False,
        "g_summonerPending": True,
        "_truth": truth,
    }


def truth_func(scope: dict):
    def _seat_true_role(q: int) -> int:
        return int(scope["_truth"].get(q, -1))

    return _seat_true_role


def run(name: str, scope: dict, funcs: dict | None = None, params=None, args=()):
    """把 funcs 直接并进同一个 scope，让函数体里的全局写入回写到 scope。"""
    if funcs:
        scope.update(funcs)
    return run_function_body(function_body(name), scope, scope, params=params, args=args)


class DealPrepareTest(unittest.TestCase):
    """【配板准备】只有剧本同时含 95 与 150 才进入这条相克。"""

    def _prepare(self, has_95: bool, has_150: bool) -> dict:
        scope = jinx_scope({})
        scope["g_alcSummonerDeal"] = True
        scope["g_alcSummonerOn"] = True
        scope["g_alcSummonerSeat"] = 5
        scope["g_alcSummonerDone"] = True
        funcs = {"BOTC_BoardHasRole": lambda r: (r == ALCHEMIST and has_95) or (r == SUMMONER and has_150)}
        run("BOTC_AlcSummonerDealPrepare", scope, funcs)
        return scope

    def test_both_roles_enable_jinx(self) -> None:
        scope = self._prepare(True, True)
        self.assertTrue(scope["g_alcSummonerDeal"])

    def test_only_alchemist_does_not_enable(self) -> None:
        self.assertFalse(self._prepare(True, False)["g_alcSummonerDeal"])

    def test_only_summoner_does_not_enable(self) -> None:
        self.assertFalse(self._prepare(False, True)["g_alcSummonerDeal"])

    def test_prepare_clears_previous_game_state(self) -> None:
        scope = self._prepare(True, True)
        self.assertFalse(scope["g_alcSummonerOn"])
        self.assertEqual(scope["g_alcSummonerSeat"], 0)
        self.assertFalse(scope["g_alcSummonerDone"])


class ForcedSeatTest(unittest.TestCase):
    """【判断入口】只认固定座位上真身为炼金术士的那一格。"""

    def _scope(self, seat: int, truth: dict[int, int]) -> dict:
        scope = jinx_scope(truth)
        scope["g_alcSummonerOn"] = True
        scope["g_alcSummonerSeat"] = seat
        return scope

    def test_true_alchemist_is_forced(self) -> None:
        scope = self._scope(5, {5: ALCHEMIST})
        self.assertTrue(run("BOTC_AlcSummonerForced", scope, {"BOTC_AlcSummonerJinx": lambda: True, "BOTC_SeatTrueRole": truth_func(scope)}, ["q"], [5]))

    def test_other_seat_is_not_forced(self) -> None:
        scope = self._scope(5, {5: ALCHEMIST, 6: ALCHEMIST})
        self.assertFalse(run("BOTC_AlcSummonerForced", scope, {"BOTC_AlcSummonerJinx": lambda: True, "BOTC_SeatTrueRole": truth_func(scope)}, ["q"], [6]))

    def test_drunk_fake_alchemist_is_not_forced(self) -> None:
        scope = self._scope(5, {5: DRUNK})
        self.assertFalse(run("BOTC_AlcSummonerForced", scope, {"BOTC_AlcSummonerJinx": lambda: True, "BOTC_SeatTrueRole": truth_func(scope)}, ["q"], [5]))

    def test_without_jinx_nothing_is_forced(self) -> None:
        scope = self._scope(5, {5: ALCHEMIST})
        self.assertFalse(run("BOTC_AlcSummonerForced", scope, {"BOTC_AlcSummonerJinx": lambda: False, "BOTC_SeatTrueRole": truth_func(scope)}, ["q"], [5]))


class EnsureTest(unittest.TestCase):
    """【配板收尾】固定能力：借用记录写 150、打「是炼金术士」token、魔典标记改成召唤师、直接告知本人。"""

    def _run_ensure(self, truth: dict[int, int], deal: bool = True, on: bool = False,
                    seat: int = 0) -> tuple[dict, _Recorder]:
        scope = jinx_scope(truth)
        scope["g_alcSummonerDeal"] = deal
        scope["g_alcSummonerOn"] = on
        scope["g_alcSummonerSeat"] = seat
        self.info = _Recorder()
        self.pm = _Recorder()
        funcs = {
            "BOTC_SeatTrueRole": truth_func(scope),
            "BOTC_AlcSummonerJinx": lambda: bool(scope["g_alcSummonerOn"] and scope["g_alcSummonerSeat"] >= 2),
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda *a: None,
            "BOTC_InfoSeat": self.info,
            "BOTC_PmStore": self.pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        run("BOTC_AlchemistSummonerEnsure", scope, funcs)
        return scope, self.pm

    def test_fixes_ability_on_true_alchemist(self) -> None:
        scope, pm = self._run_ensure({5: ALCHEMIST, 6: IMP})
        self.assertTrue(scope["g_alcSummonerOn"])
        self.assertEqual(scope["g_alcSummonerSeat"], 5)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), SUMMONER + 1)
        self.assertTrue(scope["g_tokOn"].get(((TELLER * 14) + 5) * 256 + TOK_ALCHEMIST))
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), SUMMONER + 1)
        # 【首夜告知】（用户 2026-12-25）：配板阶段不再私聊玩家，改到首夜第 7 位由
        #   BOTC_AlchemistInfoNight 告知。这里只核对说书人提示。
        self.assertEqual(self.info.calls, [])
        pm_text = "".join(str(call[1]) for call in pm.calls if len(call) > 1)
        self.assertIn("首夜第 7 位", pm_text)

    def test_noop_when_deal_flag_off(self) -> None:
        scope, _ = self._run_ensure({5: ALCHEMIST}, deal=False)
        self.assertFalse(scope["g_alcSummonerOn"])
        self.assertEqual(scope["g_alcBorrowBy"].get(5), 0)

    def test_noop_when_already_fixed(self) -> None:
        scope, _ = self._run_ensure({5: ALCHEMIST}, on=True, seat=5)
        self.assertEqual(scope["g_alcBorrowBy"].get(5), 0)
        self.assertEqual(scope["g_mark"].get((TELLER * 14) + 5), 0)

    def test_without_true_alchemist_keeps_flags_off(self) -> None:
        scope, pm = self._run_ensure({5: DRUNK})
        self.assertFalse(scope["g_alcSummonerOn"])
        self.assertEqual(scope["g_alcBorrowBy"].get(5), 0)
        self.assertIn("没有发出真身炼金术士", pm.calls[-1][1])


class PickResolveTest(unittest.TestCase):
    """【能力结算】只选恶魔角色；合法选择一律【消耗】：中毒 / 醉酒、所选恶魔已在场都不生效但用掉能力。"""

    def _resolve(self, role: int, works: bool = True, can: bool = True,
                 night: int = 3) -> tuple[dict, _Recorder]:
        scope = jinx_scope({5: ALCHEMIST})
        scope["g_alcSummonerOn"] = True
        scope["g_alcSummonerSeat"] = 5
        scope["g_nightNum"] = night
        pm = _Recorder()
        funcs = {
            "BOTC_AlcSummonerForced": lambda q: q == 5,
            "BOTC_SummonerCanUseRole": lambda r: bool(can),
            "BOTC_AbilityWorks": lambda q, r: bool(works),
            "BOTC_Notice": lambda *a: None,
            "BOTC_SeatPid": lambda q: q,
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        run("BOTC_AlcSummonerPickResolve", scope, funcs, ["p", "role"], [5, role])
        return scope, pm

    def _assert_consumed(self, scope: dict) -> None:
        self.assertTrue(scope["g_alcSummonerDone"])
        self.assertTrue(scope["g_summonerDone"])
        self.assertFalse(scope["g_summonerPending"])

    def test_role_only_choice_hands_target_to_storyteller(self) -> None:
        scope, pm = self._resolve(IMP)
        self._assert_consumed(scope)
        joined = "".join(call[1] for call in pm.calls)
        self.assertIn("请说书人决定哪名玩家", joined)
        self.assertIn("场上无恶魔", joined)

    def test_poisoned_choice_is_consumed_without_effect(self) -> None:
        scope, pm = self._resolve(IMP, works=False)
        self._assert_consumed(scope)
        joined = "".join(call[1] for call in pm.calls)
        self.assertIn("没有创造恶魔", joined)
        self.assertNotIn("请说书人决定哪名玩家", joined)

    def test_same_demon_role_may_repeat(self) -> None:
        # 【用户 2026-12-25】任何恶魔角色都可选、允许与场上恶魔重复：不再按「已在场」挡，选定即生效并消耗。
        scope, pm = self._resolve(IMP)
        self._assert_consumed(scope)
        joined = "".join(call[1] for call in pm.calls)
        self.assertIn("请说书人决定哪名玩家", joined)
        body = body_of("BOTC_AlcSummonerPickResolve")
        self.assertNotIn("BOTC_SummonerRoleOnField", body)
        self.assertNotIn("该恶魔已在场", body)

    def test_role_not_allowed_is_rejected_without_consuming(self) -> None:
        scope, _ = self._resolve(3, can=False)
        self.assertFalse(scope["g_alcSummonerDone"])
        self.assertFalse(scope["g_summonerDone"])
        self.assertTrue(scope["g_summonerPending"])

    def test_night_two_only_pukka_hint(self) -> None:
        scope, _ = self._resolve(PUKKA, night=2)
        self._assert_consumed(scope)


class DeathJudgeTest(unittest.TestCase):
    """【选择前死亡】确定死亡后判邪恶胜；已经做出选择 / 还没确定死亡 / 未开局都不判。"""

    def _judge(self, settled: bool, done: bool = False, started: bool = True,
               game_over: bool = False) -> tuple[bool, _Recorder]:
        scope = jinx_scope({5: ALCHEMIST})
        scope["g_alcSummonerOn"] = True
        scope["g_alcSummonerSeat"] = 5
        scope["g_alcSummonerDone"] = done
        scope["g_started"] = started
        scope["g_gameOver"] = game_over
        show = _Recorder()
        funcs = {
            "BOTC_AlcSummonerJinx": lambda: bool(scope["g_alcSummonerOn"]),
            "BOTC_SettledDead": lambda q: bool(settled and q == 5),
            "BOTC_PmStore": lambda *a: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ShowWin": show,
        }
        result = run("BOTC_AlcSummonerDeathJudge", scope, funcs)
        return bool(result), show

    def test_death_before_choice_makes_evil_win(self) -> None:
        won, show = self._judge(settled=True)
        self.assertTrue(won)
        self.assertEqual(len(show.calls), 1)
        self.assertEqual(show.calls[0][0], 1)

    def test_not_settled_dead_does_not_judge(self) -> None:
        won, show = self._judge(settled=False)
        self.assertFalse(won)
        self.assertEqual(show.calls, [])

    def test_after_choice_no_evil_win(self) -> None:
        won, show = self._judge(settled=True, done=True)
        self.assertFalse(won)
        self.assertEqual(show.calls, [])

    def test_before_game_start_does_not_judge(self) -> None:
        won, _ = self._judge(settled=True, started=False)
        self.assertFalse(won)

    def test_after_game_over_does_not_judge(self) -> None:
        won, _ = self._judge(settled=True, game_over=True)
        self.assertFalse(won)


class WiringTest(unittest.TestCase):
    """配板 / 夜序 / 判胜接线：入口都必须真的被调用到。"""

    def test_deal_prepares_jinx(self) -> None:
        body = body_of("BOTC_Deal")
        self.assertIn("BOTC_AlcSummonerDealPrepare();", body)

    def test_minion_pick_skips_summoner(self) -> None:
        for name in ("BOTC_PickBoardRoleKind", "BOTC_PickBoardLastResort"):
            body = body_of(name)
            self.assertIn("if (r == 150 && g_alcSummonerDeal)", body)
        # 主路径 + 两段兜底 + 补位：一共 4 处跳过
        self.assertEqual(body_of("BOTC_PickBoardRoleKind").count("if (r == 150 && g_alcSummonerDeal)"), 3)
        self.assertEqual(body_of("BOTC_PickBoardLastResort").count("if (r == 150 && g_alcSummonerDeal)"), 1)

    def test_ensure_runs_before_summoner_initial_setup(self) -> None:
        for name in ("BOTC_SetupAdjustRun", "BOTC_ConfirmDeal"):
            body = body_of(name)
            self.assertLess(
                body.index("BOTC_AlchemistSummonerEnsure();"),
                body.index("BOTC_SummonerInitialSetup();"),
                f"{name} 必须先固定炼金术士能力，再跑召唤师初始化",
            )

    def test_summoner_initial_setup_is_reused(self) -> None:
        """【纠偏 3】不再为相克另立「保留在场恶魔」的写法：直接复用召唤师的 0 恶魔开局。"""
        body = body_of("BOTC_SummonerInitialSetup")
        self.assertNotIn("BOTC_AlcSummoner", body)      # 不得因为相克提前 return
        self.assertIn("g_summonerPending = true;", body)

    def test_first_night_borrow_prompt_is_gone(self) -> None:
        # 【首夜选能力面板整块删除】（用户 2026-12-25）：不再有拦截弹窗的写法，也就没有 Forced 判断。
        body = body_of("BOTC_WakeApply")
        self.assertEqual(body.count("BOTC_AlcBorrowOpen"), 0)
        self.assertEqual(body.count("!BOTC_AlcSummonerForced(q)"), 0)

    def test_combo_resolve_has_role_only_branch(self) -> None:
        body = body_of("BOTC_ComboResolve")
        self.assertIn("r == 150 && BOTC_AlcSummonerForced(p)", body)
        self.assertIn("BOTC_AlcSummonerPickResolve(p, role)", body)
        # 只选角色的分支必须在「先选择目标1」之前
        self.assertLess(
            body.index("BOTC_AlcSummonerPickResolve(p, role)"),
            body.index("先选择目标1"),
        )

    def test_skill_confirm_allows_missing_target(self) -> None:
        body = body_of("BOTC_SkillConfirmCore")
        self.assertIn("BOTC_ActRoleOf(p) == 150 && BOTC_AlcSummonerForced(p)", body)

    def test_skill_panel_hides_target_slot(self) -> None:
        body = body_of("BOTC_SkillRender")
        self.assertIn("选择一个恶魔角色（不选玩家）", body)
        self.assertIn("r == 150 && BOTC_AlcSummonerForced(p)", body)

    def test_start_check_allows_zero_demon(self) -> None:
        """【纠偏 2/3】开局 0 恶魔必须放行：150 不在真身表里，所以要靠相克判断补一条。"""
        body = body_of("BOTC_LmStartErr")
        self.assertIn("BOTC_AlcSummonerJinx()", body)
        self.assertIn("BOTC_RoleInPlay(150)", body)

    def test_bluff_summoner_mode_excludes_alchemist(self) -> None:
        """【纠偏 3】炼金术士不获得伪装：不能把他当成召唤师收件人。"""
        body = body_of("BOTC_BluffSummonerMode")
        self.assertIn("BOTC_AlcSummonerJinx()", body)
        send = body_of("BOTC_BluffSendToDemons")
        self.assertIn("BOTC_AlcSummonerForced(q)", send)

    def test_check_win_judges_evil_win(self) -> None:
        body = body_of("BOTC_CheckWin")
        self.assertIn("BOTC_AlcSummonerDeathJudge()", body)

    def test_reset_clears_jinx_state(self) -> None:
        body = body_of("BOTC_ResetGameVars")
        self.assertIn("g_alcSummonerDeal = false;", body)
        self.assertIn("g_alcSummonerSeat = 0;", body)


class ZeroDemonStartTest(unittest.TestCase):
    """【纠偏 3】相克局与召唤师同口径：移除初始恶魔 → 补一名镇民 → 置待召唤（开局 0 恶魔）。"""

    def test_initial_demon_replaced_and_pending(self) -> None:
        from galaxy_lite import Array as _Array
        board = 7
        board_role = _Array(151 * 256, "g_boardRole")
        for i, role in enumerate([IMP, 67, 0]):
            board_role.set((board * 256) + i, role)
        board_role_n = _Array(151, "g_boardRoleN")
        board_role_n.set(board, 3)
        set_role = _Recorder()
        pm = _Recorder()
        who = Array(14, "g_who")
        who.set(6, 7)                                  # 6 号座对应的客户端
        scope = {
            "g_teller": TELLER,
            "g_board": board,
            "g_boardRole": board_role,
            "g_boardRoleN": board_role_n,
            "g_who": who,
            "g_roleName": _role_names(),
            "g_summonerPending": False,
            "g_summonerDone": True,
        }
        funcs = {
            "BOTC_SummonerSeat": lambda: 5,          # 能力在炼金术士那一格
            "BOTC_FindDemon": lambda: 6,             # 初始恶魔
            "BOTC_RoleTeam": lambda r: {IMP: 3, 67: 2, 0: 0}.get(r, -1),
            "BOTC_RoleInPlay": lambda r: False,
            "BOTC_RoleCogSeenInPlay": lambda r: False,
            "BOTC_SetSeatRole": set_role,
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        run("BOTC_SummonerInitialSetup", scope, funcs)
        self.assertEqual(set_role.calls, [(TELLER, 6, 0), (7, 6, 0)])
        self.assertTrue(scope["g_summonerPending"])
        self.assertFalse(scope["g_summonerDone"])
        self.assertIn("移除初始恶魔", pm.calls[0][1])


class BluffExclusionTest(unittest.TestCase):
    """【纠偏 3】相克局不把炼金术士当成召唤师收件人（不获得伪装）。"""

    def test_mode_is_false_when_jinx_on(self) -> None:
        scope = jinx_scope({5: ALCHEMIST})
        scope["g_alcSummonerOn"] = True
        scope["g_alcSummonerSeat"] = 5
        funcs = {
            "BOTC_AlcSummonerJinx": lambda: True,
            "BOTC_SummonerSeat": lambda: 5,
            "BOTC_RoleTeam": lambda r: 3,
        }
        self.assertFalse(bool(run("BOTC_BluffSummonerMode", scope, funcs)))


if __name__ == "__main__":
    unittest.main()
