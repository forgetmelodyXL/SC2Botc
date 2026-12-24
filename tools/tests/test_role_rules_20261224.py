"""2026-12-24 角色口径批次的回归检查。

每个条目一个 TestCase：能直跑真实函数体的用 ``galaxy_lite`` 解释执行，
只做源码结构断言的在测试名或注释里写明「结构断言」。
"""

from __future__ import annotations

import json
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
ROLES = PROJECT_ROOT / "roles"
DOCS = PROJECT_ROOT / "docs" / "agents"

_CLEAN: str | None = None


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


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
        return clean[opening + 1 : closing].replace("\r\n", "\n")
    raise AssertionError(f"脚本里找不到函数 {name}()")


def load_spec(index: int) -> dict:
    for path in sorted(ROLES.glob("role_*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        if int(spec.get("index", -1)) == index:
            return spec
    raise AssertionError(f"roles/ 下找不到索引 {index} 的规格")


class SlayerSpentTests(unittest.TestCase):
    """2 猎手：命中、未命中、超时都消耗能力，且【否】只扣一次。"""

    TELLER = 2

    @classmethod
    def setUpClass(cls) -> None:
        cls.spend = function_body("BOTC_SlaySpendAbility")
        cls.answer = function_body("BOTC_SlayAnswer")
        cls.tick = function_body("BOTC_Tick_Func")
        cls.kill = function_body("BOTC_SlayKill")

    def _scope(self, lost: list, has_ability: bool = True) -> dict:
        return {
            "p": 6,
            "g_teller": self.TELLER,
            "g_mark": Array(14 * 14, "g_mark"),
            "BOTC_LoseAbility": lambda who, slot: lost.append((who, slot)),
        }

    def _funcs(self, has_ability: bool = True) -> dict:
        return {
            "BOTC_HasAbility": lambda who, role: has_ability and (who, role) == (6, 10),
            "BOTC_LoseAbility": lambda who, slot: None,
        }

    def _run(self, scope: dict, has_ability: bool = True, funcs: dict | None = None) -> None:
        if funcs is None:
            funcs = self._funcs(has_ability)
        run_function_body(self.spend, scope, funcs)

    def test_no_answer_spends_slayer_ability(self) -> None:
        lost: list = []
        scope = self._scope(lost)
        funcs = {"BOTC_HasAbility": lambda who, role: (who, role) == (6, 10),
                 "BOTC_LoseAbility": lambda who, slot: lost.append((who, slot))}
        self._run(scope, funcs=funcs)
        self.assertEqual(lost, [(6, 12)])

    def test_marked_slayer_without_ability_also_spends(self) -> None:
        lost: list = []
        scope = self._scope(lost)
        scope["g_mark"].set((self.TELLER * 14) + 6, 11)   # g_mark 存的是 index + 1
        funcs = {"BOTC_HasAbility": lambda who, role: False,
                 "BOTC_LoseAbility": lambda who, slot: lost.append((who, slot))}
        self._run(scope, funcs=funcs)
        self.assertEqual(lost, [(6, 12)])

    def test_non_slayer_does_not_spend(self) -> None:
        lost: list = []
        scope = self._scope(lost)
        funcs = {"BOTC_HasAbility": lambda who, role: False,
                 "BOTC_LoseAbility": lambda who, slot: lost.append((who, slot))}
        self._run(scope, has_ability=False, funcs=funcs)
        self.assertEqual(lost, [])

    def test_out_of_range_seat_is_safe(self) -> None:
        lost: list = []
        scope = self._scope(lost)
        scope["p"] = 1
        funcs = {"BOTC_HasAbility": lambda who, role: True,
                 "BOTC_LoseAbility": lambda who, slot: lost.append((who, slot))}
        self._run(scope, funcs=funcs)
        self.assertEqual(lost, [])

    def test_answer_no_path_calls_spend_once(self) -> None:
        # 结构断言：【否】分支只调一次 BOTC_SlaySpendAbility，命中分支由 BOTC_SlayKill 调同一条。
        head = self.answer[: self.answer.index("BOTC_SlayKill(p, q);")]
        self.assertEqual(head.count("BOTC_SlaySpendAbility(p);"), 1)
        self.assertIn("BOTC_SlaySpendAbility(p);", self.kill)

    def test_timeout_path_no_longer_double_spends(self) -> None:
        # 结构断言：自动判定 / 超时分支只调 BOTC_SlayAnswer(0)，扣能力收敛到函数内部。
        self.assertNotIn("BOTC_LoseAbility(g_slayAskP, 12)", self.tick)
        self.assertNotIn("BOTC_LoseAbility(p, 12)", self.answer)


class SummonerFailTests(unittest.TestCase):
    """3 召唤师：召唤失败（含成功召唤前死亡）即判善良胜。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.waiting = function_body("BOTC_SummonerWaiting")
        cls.fail_body = function_body("BOTC_SummonerFail")
        cls.check = function_body("BOTC_CheckWin")
        cls.raw = load_script()

    def _scope(self, pending: bool, done: bool, dead: bool) -> dict:
        seat_on = Array(14, "g_seatOn")
        seat_on.set(5, True)
        return {
            "g_summonerPending": pending,
            "g_summonerDone": done,
            "g_seatOn": seat_on,
            "g_teller": 2,
            "seat_dead": dead,
        }

    def _funcs(self) -> dict:
        return {
            "BOTC_SeatDead": lambda q: self.scope["seat_dead"],
            "BOTC_HasAbility": lambda q, role: role == 150 and self.scope["has"] ,
        }

    def _run_waiting(self, pending: bool, done: bool, dead: bool, has: bool) -> bool:
        self.scope = self._scope(pending, done, dead)
        self.scope["has"] = has
        return bool(run_function_body(self.waiting, self.scope, self._funcs()))

    def test_waiting_while_living_summoner_pending(self) -> None:
        self.assertTrue(self._run_waiting(True, False, False, True))

    def test_not_waiting_after_success(self) -> None:
        self.assertFalse(self._run_waiting(True, True, False, True))

    def test_not_waiting_after_summoner_death(self) -> None:
        # 成功召唤前死亡 → 不再阻止「场上没有恶魔」的善良胜判定。
        self.assertFalse(self._run_waiting(True, False, True, True))

    def test_fail_goes_through_show_win(self) -> None:
        # 结构断言：BOTC_SummonerFail 清掉待召唤状态后走统一胜负出口，并播报原因。
        self.assertIn("g_summonerPending = false;", self.fail_body)
        self.assertIn("BOTC_ShowWin(0,", self.fail_body)
        self.assertIn('BOTC_ShowWin(0, "召唤师没能创造出恶魔，", "善良阵营获胜。")', self.raw)
        self.assertLess(
            self.fail_body.index("g_summonerPending = false;"),
            self.fail_body.index("BOTC_ShowWin(0,"),
        )

    def test_checkwin_reports_summoner_reason(self) -> None:
        # 结构断言：CheckWin 的「无恶魔」分支对未完成的召唤师使用专属文案。
        self.assertIn("g_summonerPending && !g_summonerDone", self.check)
        self.assertIn('BOTC_ShowWin(0, "召唤师没能创造出恶魔，", "善良阵营获胜。")', self.raw)


class VizierInstantExecTests(unittest.TestCase):
    """4 维齐尔：二次确认后真处决，并占用当天处决次数。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.can = function_body("BOTC_VizierCanExecNow")
        cls.answer = function_body("BOTC_VizierAskAnswer")
        cls.after_vote = function_body("BOTC_VizierAfterVote")
        cls.init = function_body("BOTC_Init")

    def _run(self, *, started: bool = True, game_over: bool = False, night: bool = False,
             used: bool = False, alive_vizier: bool = True) -> bool:
        seat_on = Array(14, "g_seatOn")
        seat_on.set(5, True)
        scope = {
            "g_started": started,
            "g_gameOver": game_over,
            "g_isNight": night,
            "g_execUsedToday": used,
            "g_seatOn": seat_on,
            "alive": alive_vizier,
        }
        funcs = {
            "BOTC_SeatDead": lambda q: not scope["alive"],
            "BOTC_AbilityWorks": lambda q, role: role == 141 and scope["alive"],
        }
        return bool(run_function_body(self.can, scope, funcs))

    def test_allows_when_day_and_not_used(self) -> None:
        self.assertTrue(self._run())

    def test_rejects_after_execution(self) -> None:
        self.assertFalse(self._run(used=True))

    def test_rejects_at_night(self) -> None:
        self.assertFalse(self._run(night=True))

    def test_rejects_without_working_vizier(self) -> None:
        self.assertFalse(self._run(alive_vizier=False))

    def test_confirm_spends_execution_before_kill(self) -> None:
        # 结构断言：确认后先占当天处决次数，再走常规处决结算；不加角色独特公聊播报。
        self.assertIn("g_execUsedToday = true;", self.answer)
        self.assertLess(
            self.answer.index("g_execUsedToday = true;"),
            self.answer.index("BOTC_ExecApplyKill(q);"),
        )
        self.assertNotIn("BOTC_PubAnnounce", self.answer)

    def test_after_vote_opens_confirmation(self) -> None:
        # 结构断言：有善良票时弹说书人二次确认，而不是只写一句提示。
        self.assertIn("BOTC_VizierAskOpen(nominee);", self.after_vote)

    def test_dialog_is_built(self) -> None:
        self.assertIn("BOTC_BuildVizierAsk();", self.init)


class MutantExecutionTests(unittest.TestCase):
    """5 畸形秀演员：核对只有常规处决路径，没有第二次处决入口。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.names = [match.group(1) for match in FUNCTION_DEF.finditer(clean_source())]
        cls.spec = load_spec(60)

    def test_no_dedicated_mutant_entry(self) -> None:
        # 结构断言：脚本没有为畸形秀演员单独提供处决入口函数。
        dedicated = [n for n in self.names if "Mutant" in n or "Madman" in n]
        self.assertEqual(dedicated, [])

    def test_spec_uses_generic_exec_panel(self) -> None:
        notes = " ".join(
            item.get("notes", "") for item in self.spec.get("effects", [])
            if item.get("id") == "madness_exec"
        )
        self.assertIn("BOTC_ExecMode", notes)
        self.assertIn("没有第二次处决", notes)

    def test_game_flow_documents_rule(self) -> None:
        text = (DOCS / "game-flow.md").read_text(encoding="utf-8")
        self.assertIn("畸形秀演员（60）没有第二次处决入口", text)


class BartenderManualTargetTests(unittest.TestCase):
    """6 酒保：保留随机抽取，说书人可手动改 196 目标并同步展示。"""

    TELLER = 2
    BARTENDER = 5

    @classmethod
    def setUpClass(cls) -> None:
        cls.sync = function_body("BOTC_BartenderSync")
        cls.manual = function_body("BOTC_BartenderManualSeat")
        cls.setup = function_body("BOTC_BartenderSetup")

    def _index(self, seat: int) -> int:
        return (((self.TELLER * 14) + seat) * 256) + 196

    def _scope(self, drunk: int, manual_seats: list) -> dict:
        tokens = Array(14 * 14 * 256, "g_tokOn")
        for seat in manual_seats:
            tokens.set(self._index(seat), True)
        seat_on = Array(14, "g_seatOn")
        seat_on.set(self.BARTENDER, True)
        scope = {
            "g_teller": self.TELLER,
            "g_bartenderAsk": False,
            "g_bartenderSeat": self.BARTENDER,
            "g_bartenderDrunk": drunk,
            "g_tokOn": tokens,
            "g_seatOn": seat_on,
            "g_deadKind": Array(14, "g_deadKind"),
            "applied": [],
            "cleared": [],
            "notes": [],
        }
        return scope

    def _funcs(self, scope: dict) -> dict:
        neighbor = {self.BARTENDER: (4, 6)}
        return {
            "BOTC_BartenderNeighbor": lambda q, d: neighbor[q][0 if d < 0 else 1],
            "BOTC_BartenderGoodNeighbor": lambda q: q in (4, 6),
        }

    def _run(self, manual_seats: list) -> dict:
        scope = self._scope(4, manual_seats)
        scope["manual"] = run_function_body(self.manual, scope, self._funcs(scope))
        return scope

    def test_manual_token_on_other_neighbor_becomes_target(self) -> None:
        scope = self._run([6])
        self.assertEqual(scope["manual"], 6)
        self.assertTrue(scope["g_tokOn"].get(self._index(6)))

    def test_removing_token_cancels_drunk_without_reroll(self) -> None:
        # 结构断言：没有手动 196 时只清醉酒目标（g_bartenderDrunk = 0），不调 BOTC_BartenderClear 重抽。
        scope = self._run([])
        self.assertEqual(scope["manual"], 0)
        self.assertIn("g_bartenderDrunk = 0;", self.sync)
        no_manual = self.sync[self.sync.index("if (manual >= 2)"):]
        self.assertNotIn("BOTC_BartenderClear", no_manual)

    def test_token_on_illegal_seat_is_removed(self) -> None:
        scope = self._run([4, 9])
        self.assertEqual(scope["manual"], 4)
        self.assertFalse(scope["g_tokOn"].get(self._index(9)))
        self.assertTrue(scope["g_tokOn"].get(self._index(4)))

    def test_extra_legal_token_is_removed(self) -> None:
        scope = self._run([4, 6])
        self.assertEqual(scope["manual"], 4)
        self.assertFalse(scope["g_tokOn"].get(self._index(6)))

    def test_sync_applies_manual_target(self) -> None:
        self.assertIn("manual = BOTC_BartenderManualSeat();", self.sync)
        self.assertIn("BOTC_BartenderApply(g_bartenderSeat, manual);", self.sync)

    def test_random_int_kept_in_setup(self) -> None:
        # 结构断言：随机抽取保留，不改 BOTC_BartenderSetup 的 RandomInt。
        self.assertIn("RandomInt(1, 2)", self.setup)


class BarberDemonSwapTests(unittest.TestCase):
    """7 理发师：不能与另一名恶魔互换，多恶魔由说书人手动选择。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.allowed = function_body("BOTC_BarberSwapAllowed")
        cls.open = function_body("BOTC_BarberOpen")
        cls.swap = function_body("BOTC_BarberSwap")

    def _run(self, p: int, a: int, b: int, ra: int, rb: int) -> bool:
        team = {11: 3, 12: 3, 5: 0, 7: 1}
        scope = {"p": p, "a": a, "b": b, "ra": ra, "rb": rb}
        funcs = {"BOTC_RoleTeam": lambda r: team[r]}
        return bool(run_function_body(self.allowed, scope, funcs))

    def test_swap_demon_with_commoner_allowed(self) -> None:
        self.assertTrue(self._run(p=11, a=11, b=5, ra=11, rb=5))

    def test_swap_with_another_demon_rejected(self) -> None:
        self.assertFalse(self._run(p=11, a=11, b=12, ra=11, rb=12))
        self.assertFalse(self._run(p=11, a=12, b=5, ra=12, rb=5))

    def test_swap_two_non_demons_allowed(self) -> None:
        self.assertTrue(self._run(p=11, a=5, b=7, ra=5, rb=7))

    def test_swap_calls_hard_check(self) -> None:
        self.assertIn("BOTC_BarberSwapAllowed(p, a, b, ra, rb)", self.swap)

    def test_multi_demon_does_not_auto_pick(self) -> None:
        # 结构断言：BOTC_BarberOpen 在存活恶魔 > 1 时提示说书人手动唤醒，不自动开第一只。
        self.assertIn("cnt > 1", self.open)
        self.assertIn("BOTC_PmStore", self.open)
        self.assertLess(self.open.index("cnt > 1"), self.open.index("g_barberFrom = dm;"))


class DayConsultManualTests(unittest.TestCase):
    """8 博学者 / 渔夫 / 艺术家：白天私聊说书人手动裁断，清理自动化与死代码。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = load_script()
        cls.names = [match.group(1) for match in FUNCTION_DEF.finditer(clean_source())]

    def test_dead_day_role_helper_removed(self) -> None:
        # 允许注释里说明「原 BOTC_RpDayRole 已移除」，但不得再有定义或调用。
        self.assertNotRegex(self.raw, r"BOTC_RpDayRole\s*\(")
        self.assertNotIn("BOTC_RpDayRole", self.names)

    def test_specs_do_not_require_automation(self) -> None:
        for index in (54, 57, 79):
            spec = load_spec(index)
            self.assertEqual(spec["implementation"]["required_functions"], [], f"{index} 仍有自动化函数依赖")
            notes = " ".join(item.get("notes", "") for item in spec.get("effects", []))
            self.assertIn("说书人手动裁断", notes, f"{index} 未写明手动裁断")
            self.assertIn("不发 token", notes, f"{index} 未写明不发 token")

    def test_fisherman_and_artist_tokens_are_bookkeeping_only(self) -> None:
        # token 69 / 100 仍被借能力清理名单引用，只能保留为记账槽，不能再写「请求后放置」。
        for index in (57, 79):
            spec = load_spec(index)
            self.assertTrue(spec["tokens"])
            for token in spec["tokens"]:
                self.assertIn("白天咨询不发 token", token["place"])

    def test_game_flow_documents_manual_mode(self) -> None:
        text = (DOCS / "game-flow.md").read_text(encoding="utf-8")
        self.assertIn("白天咨询已不做自动化", text)


class DjinnBoard21Tests(unittest.TestCase):
    """9 灯神：保留板 21 默认传奇候选，补规格与板子文档。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = load_script()
        cls.spec = load_spec(176)

    def test_board21_legacy_kept(self) -> None:
        # 结构断言：BOTC_GrimInitData 仍把 176 登记为板 21 的传奇角色。
        self.assertIn("g_boardLegacyN[21] = 1;", self.raw)
        self.assertIn("g_boardLegacy[(21 * 8) + 0] = 176;", self.raw)

    def test_spec_declares_board21_exception(self) -> None:
        ids = {item.get("id") for item in self.spec.get("effects", [])}
        self.assertIn("board21_default_legend", ids)

    def test_board_doc_declares_rule(self) -> None:
        text = (DOCS / "game-flow.md").read_text(encoding="utf-8")
        self.assertIn("灯神在板 21 默认可作为传奇角色", text)


class OgreAllyAlignmentTextTests(unittest.TestCase):
    """10 食人魔：详情页与能力表补「你始终与挚友同阵营」，三处一致。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = load_script()
        cls.spec = load_spec(148)

    def test_ogre_text_contains_rule(self) -> None:
        keys = ("g_tipAbility[148]", "g_tipLine[3671]", "g_tipLine[4193]", "g_tipLine[17461]")
        for key in keys:
            lines = [line for line in self.raw.splitlines() if key in line]
            self.assertTrue(lines, f"缺少 {key}")
            for line in lines:
                self.assertIn("你始终与挚友同阵营", line, key)

    def test_spec_text_matches(self) -> None:
        self.assertIn("你始终与挚友同阵营", self.spec["text"])


class RevolutionaryTimeoutTests(unittest.TestCase):
    """11 革命者：核对超时默认同意已实现，并据实同步能力表文案。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tick = function_body("BOTC_RevTick")
        cls.raw = load_script()
        cls.spec = load_spec(178)

    def test_timeout_defaults_to_agree(self) -> None:
        # 结构断言：倒计时到 0 时把该方状态置为 2（同意），并私聊说书人「已默认同意」。
        self.assertIn("g_revAskTicks[q] -= 1;", self.tick)
        self.assertIn("g_revAskTicks[q] <= 0", self.tick)
        self.assertIn("g_revAskState[q] = 2;", self.tick)
        self.assertIn("已默认同意", self.raw)

    def test_tip_mentions_timeout(self) -> None:
        lines = [line for line in self.raw.splitlines() if "g_tipAbility[178]" in line]
        self.assertTrue(lines)
        self.assertIn("15 秒内未选择默认同意", lines[0])

    def test_spec_states_timeout(self) -> None:
        self.assertIn("超时默认同意", self.spec["text"])


class WraithSpecTextTests(unittest.TestCase):
    """12 亡魂：规格按脚本口径回写，清掉「睁眼」表述，脚本不改。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.spec = load_spec(180)
        cls.raw = load_script()

    def test_spec_has_no_open_eyes_wording(self) -> None:
        text = json.dumps(self.spec, ensure_ascii=False)
        for word in ("睁眼", "闭眼", "开关眼"):
            self.assertNotIn(word, text)

    def test_spec_text_matches_code_semantics(self) -> None:
        self.assertIn("你能看到并分享夜晚发生的事情", self.spec["text"])
        self.assertIn("今晚能否参与", self.spec["text"])

    def test_script_untouched_by_this_item(self) -> None:
        # 本轮明确「脚本不改」：这里只确认脚本仍是原有的 180 能力文案入口。
        self.assertIn("g_tipAbility[180]", self.raw)
        self.assertIn("BOTC_WraithSeesTonight", self.raw)


class MayorRedirectRuleTests(unittest.TestCase):
    """1 镇长：替死目标必须今晚必死（既定规则，只补规格与文档，不改逻辑）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_MayorVictimAt")
        cls.spec = load_spec(12)

    def test_victim_is_prechecked_with_night_death_sure(self) -> None:
        # 结构断言：BOTC_MayorVictimAt 用 BOTC_NightDeathSure(v, true) 预检替死目标。
        self.assertIn("BOTC_NightDeathSure(v, true)", self.body)

    def test_precheck_runs_before_moving_death(self) -> None:
        # 结构断言：预检不通过时先 return，不能把死亡 token 转移过去。
        check = self.body.index("BOTC_NightDeathSure(v, true)")
        move = self.body.index("BOTC_MarkDeathRowTok(v,")
        self.assertLess(check, move)
        gap = self.body[check:move]
        self.assertIn("return;", gap)

    def test_spec_declares_rule(self) -> None:
        ids = {item.get("id") for item in self.spec.get("effects", [])}
        self.assertIn("redirect_target_must_die", ids)

    def test_regression_doc_declares_rule(self) -> None:
        text = (DOCS / "regression.md").read_text(encoding="utf-8")
        self.assertIn("BOTC_NightDeathSure(v, true)", text)
        self.assertIn("今晚必死", text)


if __name__ == "__main__":
    unittest.main()
