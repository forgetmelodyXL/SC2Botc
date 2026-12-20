"""公主（179）「没有死亡」回归检查（2026-12-18，规则复核同日更新）。

覆盖：
  1. 首个白天「公主本人提名 + 该玩家被处决」才记账，条件只认提名者、不看死因；
  2. 非首个白天 / 非本人提名 / 已触发 / 公主死亡 / 重复处决都不触发；
  3. 白天不判中毒 / 醉酒：处决当场照样记账并放 228，夜晚由 BOTC_PrincessNoKillNow 判定；
  4. token 228 只放在恶魔角色标记旁，黎明 / 公主死亡时移除；
  5. 恶魔击杀统一通道与 BOTC_DeathBlocker 的兜底接线；
  6. 食人族吃到 179 与「中途获得重算首个白天」的接线。

helper 函数体用 galaxy_lite 解释执行，直接跑脚本里的真实代码；接线类条目做源码结构断言。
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
from asset_guard import read_asset  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
TOKEN_SLOTS = 14 * 14 * 256
PRINCESS_TOK = 228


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


def tok(seat: int, token: int = PRINCESS_TOK) -> int:
    return ((TELLER * 14) + seat) * 256 + token


def base_scope() -> dict:
    seat_on = Array(14, "g_seatOn")
    for i in range(2, 14):
        seat_on.set(i, True)
    return {
        "g_teller": TELLER,
        "g_tokOn": Array(TOKEN_SLOTS, "g_tokOn"),
        "g_seatOn": seat_on,
        "g_seatFirstDay": Array(14, "g_seatFirstDay"),
        "g_princessDone": Array(14, "g_princessDone"),
        "g_princessNight": Array(14, "g_princessNight"),
        "g_princessNom": Array(14, "g_princessNom"),
        "g_princessNoKill": 0,
        "g_princessSettled": 0,
        "g_dayNum": 1,
        "g_execUsedToday": False,
        "g_nightNum": 2,
        "g_isNight": False,
    }


def base_funcs(**overrides):
    """默认公主能力生效、座位 3 是公主、座位 5 是今天的被处决者。"""
    demon_seats = set(overrides.pop("demon_seats", {4}))
    working = overrides.pop("working", {3})
    abilities = overrides.pop("abilities", {3})
    dead = overrides.pop("dead", set())
    calls = {
        "pm": [],
        "period": [],
        "mark": 0,
        "clear": 0,
        "trig": [],
        "poison": 0,
        "note": 0,
    }

    def has_ability(q, role):
        return q in abilities and role == 179

    def ability_works(q, role):
        return q in working and role == 179

    def seat_dead(q):
        return q in dead

    funcs = {
        "BOTC_HasAbility": has_ability,
        "BOTC_AbilityWorks": ability_works,
        "BOTC_SeatDead": seat_dead,
        "BOTC_IsDemonSeat": lambda q: q in demon_seats,
        "BOTC_NameStr": lambda q: f"{q}号",
        "BOTC_PmStore": lambda p, s: calls["pm"].append((p, s)),
        "BOTC_PeriodRecord": lambda s: calls["period"].append(s),
        "BOTC_PeriodStr": lambda: "第 1 天",
        "BOTC_GrimRender": lambda ob: None,
        "BOTC_PrincessMarkDemons": lambda: calls.__setitem__("mark", calls["mark"] + 1),
        "BOTC_PrincessClearTok": lambda: calls.__setitem__("clear", calls["clear"] + 1),
        "BOTC_PrincessTrig": lambda p: calls["trig"].append(p),
        "BOTC_PrincessPoisonNote": lambda p: calls.__setitem__("poison", calls["poison"] + 1),
        "BOTC_PrincessNote": lambda p, s: calls.__setitem__("note", calls["note"] + 1),
        "BOTC_PrincessGoneNote": lambda q: None,
    }
    funcs.update(overrides)
    return funcs, calls


class PrincessExecCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_PrincessExecCheck")

    def run_check(self, scope, funcs, seat=5, real_trig=False):
        scope["execSeat"] = seat
        if real_trig:
            def trig(p):
                run_function_body(function_body("BOTC_PrincessTrig"), scope, funcs, ["p"], [p])

            funcs["BOTC_PrincessTrig"] = trig
        return bool(run_function_body(self.body, scope, funcs))

    def test_first_day_princess_nomination_and_execution_triggers(self) -> None:
        scope = base_scope()
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, calls = base_funcs()
        self.assertTrue(self.run_check(scope, funcs, real_trig=True))
        self.assertTrue(scope["g_princessDone"].get(3))
        self.assertEqual(scope["g_princessNight"].get(3), 2)
        self.assertEqual(scope["g_princessNoKill"], 2)
        self.assertEqual(calls["mark"], 1)
        self.assertEqual(calls["note"], 1)
        self.assertEqual(calls["poison"], 0)

    def test_execution_nominated_by_someone_else_does_not_trigger(self) -> None:
        scope = base_scope()
        scope["g_seatFirstDay"].set(3, 1)
        funcs, calls = base_funcs()
        self.assertFalse(self.run_check(scope, funcs, real_trig=True))
        self.assertFalse(scope["g_princessDone"].get(3))
        self.assertEqual(scope["g_princessNoKill"], 0)
        self.assertEqual(calls["mark"], 0)

    def test_second_day_does_not_trigger(self) -> None:
        scope = base_scope()
        scope["g_dayNum"] = 2
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs()
        self.assertFalse(self.run_check(scope, funcs))
        self.assertFalse(scope["g_princessDone"].get(3))

    def test_once_per_game_guard(self) -> None:
        scope = base_scope()
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        scope["g_princessDone"].set(3, True)
        funcs, calls = base_funcs()
        self.assertFalse(self.run_check(scope, funcs))
        self.assertEqual(calls["mark"], 0)

    def test_dead_princess_does_not_trigger(self) -> None:
        scope = base_scope()
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs(dead={3})
        self.assertFalse(self.run_check(scope, funcs))
        self.assertEqual(scope["g_princessNoKill"], 0)

    def test_duplicate_execution_click_does_not_trigger(self) -> None:
        scope = base_scope()
        scope["g_execUsedToday"] = True
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs()
        self.assertFalse(self.run_check(scope, funcs))
        self.assertEqual(scope["g_princessNoKill"], 0)

    def test_day_impairment_does_not_block_trigger(self) -> None:
        """白天中毒 / 醉酒不在这里判：照样记账放 228，留到当晚结算。"""
        scope = base_scope()
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, calls = base_funcs(working=set())
        self.assertTrue(self.run_check(scope, funcs, real_trig=True))
        self.assertTrue(scope["g_princessDone"].get(3))
        self.assertEqual(scope["g_princessNoKill"], 2)
        self.assertEqual(calls["mark"], 1)
        self.assertEqual(calls["poison"], 0)
        self.assertEqual(calls["note"], 1)

    def test_immune_or_corpse_execution_still_triggers(self) -> None:
        """被处决者被免死挡下 / 已经是尸体同样算「被处决」。"""
        scope = base_scope()
        scope["g_princessNom"].set(3, 5)
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs(dead={5})
        self.assertTrue(self.run_check(scope, funcs, real_trig=True))
        self.assertEqual(scope["g_princessNoKill"], 2)


class PrincessNoKillNowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_PrincessNoKillNow")

    def run_now(self, scope, funcs):
        return bool(run_function_body(self.body, scope, funcs))

    def night_scope(self):
        scope = base_scope()
        scope["g_princessNoKill"] = 2
        scope["g_princessNight"].set(3, 2)
        scope["g_nightNum"] = 2
        scope["g_isNight"] = True
        return scope

    def test_sober_at_night_blocks(self) -> None:
        scope = self.night_scope()
        funcs, calls = base_funcs()
        self.assertTrue(self.run_now(scope, funcs))
        self.assertEqual(calls["poison"], 0)
        self.assertEqual(calls["clear"], 0)

    def test_drunk_at_night_does_not_block(self) -> None:
        scope = self.night_scope()
        funcs, calls = base_funcs(working=set())
        self.assertFalse(self.run_now(scope, funcs))
        self.assertEqual(calls["poison"], 1)
        self.assertEqual(calls["clear"], 1)
        self.assertEqual(scope["g_princessSettled"], 2)

    def test_other_night_does_not_block(self) -> None:
        scope = self.night_scope()
        scope["g_nightNum"] = 3
        funcs, _ = base_funcs()
        self.assertFalse(self.run_now(scope, funcs))

    def test_dead_princess_does_not_block(self) -> None:
        scope = self.night_scope()
        funcs, calls = base_funcs(dead={3})
        self.assertFalse(self.run_now(scope, funcs))
        self.assertEqual(calls["clear"], 1)


class PrincessNomHookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_PrincessNomHook")

    def run_hook(self, scope, funcs, p=3, q=5):
        scope["p"] = p
        scope["q"] = q
        run_function_body(self.body, scope, funcs)

    def test_records_nomination_on_first_day(self) -> None:
        scope = base_scope()
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs()
        self.run_hook(scope, funcs)
        self.assertEqual(scope["g_princessNom"].get(3), 5)

    def test_ignores_other_days(self) -> None:
        scope = base_scope()
        scope["g_dayNum"] = 2
        scope["g_seatFirstDay"].set(3, 1)
        funcs, _ = base_funcs()
        self.run_hook(scope, funcs)
        self.assertEqual(scope["g_princessNom"].get(3), 0)

    def test_ignores_non_princess_nominator(self) -> None:
        scope = base_scope()
        funcs, _ = base_funcs(abilities=set())
        self.run_hook(scope, funcs)
        self.assertEqual(scope["g_princessNom"].get(3), 0)


class PrincessCannibalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.clean = clean_source().replace("\r\n", "\n")

    def test_night_now_follows_day_and_night(self) -> None:
        body = function_body("BOTC_PrincessNightNow")
        scope = base_scope()
        funcs, _ = base_funcs()
        self.assertEqual(run_function_body(body, scope, funcs), 2)   # 白天 1 → 第 2 夜
        scope["g_isNight"] = True
        scope["g_nightNum"] = 3
        self.assertEqual(run_function_body(body, scope, funcs), 3)   # 夜里取当前夜

    def test_cannibal_gains_princess_blocks_same_night(self) -> None:
        """函数体带中文私聊，galaxy_lite 不能执行；这里按结构锁定关键语句。"""
        body = function_body("BOTC_PrincessCannTrig").replace("\r\n", "\n")
        self.assertIn("n = BOTC_PrincessNightNow();", body)
        self.assertIn("g_princessDone[q] = true;", body)
        self.assertIn("g_princessNight[q] = n;", body)
        self.assertIn("g_princessNoKill = n;", body)
        self.assertIn("BOTC_PrincessMarkDemons();", body)
        self.assertNotIn("BOTC_InfoSeat", body)


class PrincessTokenTests(unittest.TestCase):
    def test_mark_only_on_demon_seats(self) -> None:
        scope = base_scope()
        funcs, _ = base_funcs(demon_seats={4, 9})
        run_function_body(function_body("BOTC_PrincessMarkDemons"), scope, funcs)
        self.assertTrue(scope["g_tokOn"].get(tok(4)))
        self.assertTrue(scope["g_tokOn"].get(tok(9)))
        self.assertFalse(scope["g_tokOn"].get(tok(3)))
        self.assertFalse(scope["g_tokOn"].get(tok(5)))

    def test_dawn_clear_removes_token_and_night(self) -> None:
        scope = base_scope()
        scope["g_princessNoKill"] = 2
        scope["g_princessNight"].set(3, 2)
        scope["g_tokOn"].set(tok(4), True)
        funcs, _ = base_funcs()
        run_function_body(function_body("BOTC_PrincessDawnClear"), scope, funcs)
        self.assertEqual(scope["g_princessNoKill"], 0)
        self.assertEqual(scope["g_princessNight"].get(3), 0)
        self.assertFalse(scope["g_tokOn"].get(tok(4)))

    def test_last_princess_gone_clears_token(self) -> None:
        scope = base_scope()
        scope["g_princessNoKill"] = 2
        scope["g_princessNight"].set(3, 2)
        scope["g_tokOn"].set(tok(4), True)
        funcs, _ = base_funcs()
        funcs["BOTC_PrincessClearTok"] = lambda: scope["g_tokOn"].set(tok(4), False)
        scope["q"] = 3
        run_function_body(function_body("BOTC_PrincessGone"), scope, funcs)
        self.assertEqual(scope["g_princessNoKill"], 0)
        self.assertFalse(scope["g_tokOn"].get(tok(4)))

    def test_second_princess_keeps_token(self) -> None:
        scope = base_scope()
        scope["g_princessNoKill"] = 2
        scope["g_princessNight"].set(3, 2)
        scope["g_princessNight"].set(6, 2)
        scope["g_tokOn"].set(tok(4), True)
        funcs, calls = base_funcs()
        cleared = []
        funcs["BOTC_PrincessClearTok"] = lambda: cleared.append(True)
        # 通过 q 变量注入（galaxy_lite 的函数参数放在 scope 里）
        scope["q"] = 3
        run_function_body(function_body("BOTC_PrincessGone"), scope, funcs)
        self.assertEqual(scope["g_princessNoKill"], 2)
        self.assertEqual(cleared, [])
        scope["q"] = 6
        run_function_body(function_body("BOTC_PrincessGone"), scope, funcs)
        self.assertEqual(scope["g_princessNoKill"], 0)
        self.assertEqual(cleared, [True])


class PrincessWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.clean = mask_galaxy_comments_and_strings(cls.text).replace("\r\n", "\n")

    def _body(self, name: str) -> str:
        return function_body(name).replace("\r\n", "\n")

    def test_execution_entry_calls_princess_check(self) -> None:
        body = self._body("BOTC_ExecToggleAt")
        self.assertIn("BOTC_PrincessExecCheck(q);", body)
        self.assertLess(
            body.index("BOTC_PrincessExecCheck(q);"),
            body.index("g_fearTarget"),
            "公主记账必须早于恐惧之灵 / 尸体 / 免死等提前返回",
        )

    def test_nomination_records_princess_nominee(self) -> None:
        self.assertIn("BOTC_PrincessNomHook(p, q);", self._body("BOTC_NomPick"))

    def test_demon_strike_checks_princess_before_hag(self) -> None:
        body = self._body("BOTC_DemonStrike")
        self.assertIn("BOTC_PrincessNoKillNow()", body)
        self.assertNotIn("g_princessNoKill == g_nightNum", body)
        self.assertLess(
            body.index("BOTC_PrincessNoKillNow()"),
            body.index("g_hagNoDemonKill"),
            "公主必须在麻脸巫婆候选收集之前拦截",
        )
        self.assertLess(
            body.index("BOTC_PrincessNoKillNow()"),
            body.index("g_demonTar = q;"),
            "公主拦截分支仍要记下真恶魔今晚的第一个目标",
        )
        self.assertLess(
            body.index("g_demonTar = q;"),
            body.index("g_hagNoDemonKill"),
            "g_demonTar 记录必须在麻脸分支之前、公主分支之内",
        )

    def test_death_blocker_has_princess_fallback(self) -> None:
        body = self._body("BOTC_DeathBlocker")
        self.assertIn("BOTC_PrincessNoKillNow()", body)
        self.assertLess(
            body.index("BOTC_PrincessNoKillNow()"),
            body.index("if (ignoreProtect)"),
            "公主兜底必须早于穿透判断",
        )

    def test_dawn_queue_calls_princess_clear(self) -> None:
        body = self._body("BOTC_DawnFunc")
        self.assertIn("BOTC_PrincessDawnClear();", body)
        self.assertIn("BOTC_PrincessDawnClear();", self._body("BOTC_DawnResolveCore"))

    def test_no_player_notification(self) -> None:
        body = self._body("BOTC_PrincessNote")
        self.assertNotIn("BOTC_InfoSeat", body)
        self.assertNotIn("BOTC_InfoSeat", self._body("BOTC_PrincessExecCheck"))

    def test_cannibal_jinx_wired(self) -> None:
        attach = self._body("BOTC_AttachGrant")
        self.assertIn("if (cann && role == 179)", attach)
        self.assertIn("BOTC_PrincessCannTrig(q);", attach)
        self.assertIn("g_grantRoleSel - 1 == 179", self._body("BOTC_GrantApply"))
        self.assertIn("role == 179", self._body("BOTC_PreGrantStep"))

    def test_token_228_is_not_lost_ability_224(self) -> None:
        self.assertIn('g_tokName[228] = "没有死亡（公主）"', self.text)
        self.assertIn('g_tokIcon[228] = "botc_tk228.dds"', self.text)
        self.assertIn("g_tokRole[228] = 179", self.text)
        self.assertNotIn('g_tokName[228] = "失去能力', self.text)
        self.assertIn("if (t == 228) {", self._body("BOTC_TokHidden"))
        self.assertIn("if (t == 228) {", self._body("BOTC_IsHiddenTok"))

    def test_ability_seat_allows_179(self) -> None:
        body = self._body("BOTC_AbilitySeat")
        self.assertIn("role > 181", body)
        self.assertNotIn("role > 174", body)

    def test_source_gone_cleanup_allows_179(self) -> None:
        body = self._body("BOTC_SourceGoneCleanup")
        self.assertIn("r != 179", body)
        self.assertIn("BOTC_PrincessGone(q);", body)

    def test_revive_restores_princess_once_per_game(self) -> None:
        body = self._body("BOTC_RestoreOneShot")
        self.assertIn("g_princessDone[q] = false;", body)
        self.assertIn("g_princessNight[q] = 0;", body)
        self.assertIn("g_princessNom[q] = 0;", body)

    def test_first_day_state_wired(self) -> None:
        self.assertIn("g_seatFirstDay[i] = 1;", self._body("BOTC_GameStartGo"))
        swap = self._body("BOTC_SwapPerSeatRuntime")
        self.assertIn("g_seatFirstDay", swap)
        self.assertIn("g_princessNom", swap)
        set_role = self._body("BOTC_SetSeatRole")
        self.assertIn("roleIdx == 179", set_role)
        self.assertIn("BOTC_SetSeatFirstDayNow(seat);", set_role)

    def test_token_icon_is_48x48_bgra(self) -> None:
        dds = PROJECT_ROOT / "assets" / "game" / "botc_tk228.dds"
        data = read_asset(dds)
        self.assertEqual(data[:4], b"DDS ")
        self.assertEqual(len(data), 128 + 48 * 48 * 4)
        width, height = int.from_bytes(data[16:20], "little"), int.from_bytes(data[12:16], "little")
        self.assertEqual((width, height), (48, 48))
        bpp = int.from_bytes(data[88:92], "little")
        pf_flags = int.from_bytes(data[80:84], "little")
        self.assertEqual(bpp, 32)
        self.assertEqual(pf_flags & 0x41, 0x41)  # RGB | ALPHAPIXELS


if __name__ == "__main__":
    unittest.main()
