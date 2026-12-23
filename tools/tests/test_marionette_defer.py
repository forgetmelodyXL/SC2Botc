"""提线木偶 · 暂不落位（召唤师局 / 小怪宝局配板）。

用户口径（2026-12-23）：
  · 配板抽到提线木偶、并且是召唤师局或小怪宝局时，先把「是提线木偶」118 收回来（不落位），
    只留一张「以为自己是」的善良卡，并给说书人一条系统提醒。
  · 恶魔首次出现（召唤师造出恶魔 / 小怪宝带宝者确定）时自动落到恶魔邻座的善良玩家身上，
    邻座顺序与接手者规则沿用 `BOTC_MarionetteTakerOk()` / `BOTC_MarionetteMove()`。
  · 其他局（有真恶魔的普通局）配板行为完全不变。

行为用例在 galaxy_lite 里执行脚本的真实代码块（注释按原样屏蔽），接线断言锁定
`BOTC_MarionetteSync()` 的调用顺序、重置点、开局配比口径与告知去重。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
SEATS = range(2, 14)


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


def executable(body: str) -> str:
    """把字符串字面量换成 0 并屏蔽注释，交给 galaxy_lite 执行。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)
        return 0

    @property
    def count(self) -> int:
        return len(self.calls)


def ring_dist(a: int, b: int) -> int:
    n = 12
    d = abs(a - b) % n
    return 0 if a == b else min(d, n - d)


def ring_next(seat: int, step: int) -> int:
    return 2 + ((seat - 2 + step) % 12)


def _seats() -> Array:
    arr = Array(14, "g_seatOn")
    for seat in SEATS:
        arr.set(seat, True)
    return arr


def _tokens(size: int = 12000) -> Array:
    return Array(size, "g_tokOn")


class _Script(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)


class DeferSwitchTests(_Script):
    """`BOTC_MarionetteDeferOn()`：只有「召唤师局 / 小怪宝局 + 恶魔还没出现」才延后。"""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.defer = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteDeferOn"))

    def run_defer(
        self,
        lm_on: bool = False,
        summoner_seat: int = 0,
        summoner_role_seat: int = 0,
        demon: int = 0,
        lm_seat: int = 0,
        aligned: bool = False,
    ) -> bool:
        scope = {
            "g_lmOn": lm_on,
            "g_lmSeat": lm_seat,
            "g_marionetteAligned": aligned,
        }
        funcs = {
            "BOTC_SummonerSeat": lambda: summoner_seat,
            "BOTC_SeatOfRole": lambda role: summoner_role_seat if role == 150 else 0,
            "BOTC_FindDemon": lambda: demon,
        }
        return bool(run_function_body(self.defer, scope, funcs))

    def test_plain_game_is_untouched(self) -> None:
        self.assertFalse(self.run_defer())

    def test_summoner_game_without_demon_defers(self) -> None:
        self.assertTrue(self.run_defer(summoner_seat=6))
        self.assertTrue(self.run_defer(summoner_role_seat=4))

    def test_lil_monsta_game_without_carrier_defers(self) -> None:
        self.assertTrue(self.run_defer(lm_on=True))

    def test_existing_demon_keeps_normal_alignment(self) -> None:
        self.assertFalse(self.run_defer(summoner_seat=6, demon=9))
        self.assertFalse(self.run_defer(lm_on=True, demon=9))

    def test_known_carrier_keeps_normal_alignment(self) -> None:
        self.assertFalse(self.run_defer(lm_on=True, lm_seat=9))

    def test_already_aligned_never_defers_again(self) -> None:
        self.assertFalse(self.run_defer(summoner_seat=6, aligned=True))
        self.assertFalse(self.run_defer(lm_on=True, aligned=True))


class DeferHoldTests(_Script):
    """`BOTC_MarionetteHoldNow()`：配板抽到木偶 → 收回 118、记下待落位座位、提醒说书人。"""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.hold = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteHoldNow"))

    def run_hold(
        self,
        marionette: int = 5,
        defer: bool = True,
        lm_on: bool = False,
        pending: bool = False,
        pending_seat: int = 0,
        face_role: int = 61,
    ):
        toks = _tokens()
        mark = Array(64, "g_mark")
        for seat in SEATS:
            toks.set((((TELLER * 14) + seat) * 256) + 118, seat == marionette)
            mark.set((TELLER * 14) + seat, face_role)
        notice = _Recorder()
        scope = {
            "g_marionettePending": pending,
            "g_marionettePendingSeat": pending_seat,
            "g_marionettePendingRole": face_role if pending_seat >= 2 else 0,
            "g_seatOn": _seats(),
            "g_teller": TELLER,
            "g_tokOn": toks,
            "g_mark": mark,
            "g_lmOn": lm_on,
        }
        funcs = {
            "BOTC_MarionetteDeferOn": lambda: defer,
            "BOTC_IsMarionette": lambda q: q == marionette,
            "BOTC_NoticeKeep": notice,
        }
        held = bool(run_function_body(self.hold, scope, funcs))
        return scope, toks, notice, held

    def has_118(self, toks: Array, seat: int) -> bool:
        return bool(toks.get((((TELLER * 14) + seat) * 256) + 118))

    def test_marionette_is_taken_off_the_seat(self) -> None:
        scope, toks, _, held = self.run_hold()
        self.assertTrue(held)
        self.assertFalse(self.has_118(toks, 5))          # 不落位：118 不留在任何座位
        self.assertTrue(scope["g_marionettePending"])
        self.assertEqual(scope["g_marionettePendingSeat"], 5)
        self.assertEqual(scope["g_marionettePendingRole"], 61)   # 只留那张「以为自己是」的善良卡

    def test_storyteller_gets_one_reminder(self) -> None:
        _, _, notice, _ = self.run_hold()
        self.assertEqual(notice.count, 1)
        self.assertEqual(notice.calls[0][0], TELLER)
        raw = self.body("BOTC_MarionetteHoldNow")
        self.assertIn("木偶暂不落位", raw)
        self.assertIn("邻座", raw)

    def test_plain_game_keeps_the_token_in_place(self) -> None:
        scope, toks, notice, held = self.run_hold(defer=False)
        self.assertFalse(held)
        self.assertTrue(self.has_118(toks, 5))           # 普通局配板照旧落位
        self.assertFalse(scope["g_marionettePending"])
        self.assertEqual(notice.calls, [])

    def test_second_call_does_not_repeat_the_reminder(self) -> None:
        scope, toks, notice, held = self.run_hold(marionette=0, pending=True, pending_seat=5)
        self.assertTrue(held)
        self.assertTrue(scope["g_marionettePending"])
        self.assertEqual(scope["g_marionettePendingSeat"], 5)
        self.assertEqual(notice.calls, [])

    def test_no_marionette_in_play_changes_nothing(self) -> None:
        scope, _, notice, held = self.run_hold(marionette=0)
        self.assertFalse(held)
        self.assertFalse(scope["g_marionettePending"])
        self.assertEqual(notice.calls, [])


class DeferPlacementTests(_Script):
    """`BOTC_MarionetteSeatAlign()`：恶魔首次出现时把 118 落到邻座善良玩家身上。"""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.align = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteSeatAlign"))

    def run_align(
        self,
        pending_seat: int = 5,
        demon: int = 9,
        taker_ok=(10,),
        pending: bool = True,
        face_role: int = 61,
        seat_role: int = 61,
        aligned: bool = False,
        lm_on: bool = False,
        lm_seat: int = 0,
    ):
        moved = _Recorder()
        pm = _Recorder()
        checks = _Recorder()
        mark = Array(64, "g_mark")
        for seat in SEATS:
            mark.set((TELLER * 14) + seat, seat_role)
        if pending and pending_seat >= 2 and face_role > 0:
            mark.set((TELLER * 14) + pending_seat, face_role)
        scope = {
            "g_marionetteAligned": aligned,
            "g_marionettePending": pending,
            "g_marionettePendingSeat": pending_seat,
            "g_marionettePendingRole": face_role,
            "g_seatOn": _seats(),
            "g_teller": TELLER,
            "g_mark": mark,
            "g_roleName": Array(180, "g_roleName"),
            "g_lmOn": lm_on,
            "g_lmSeat": lm_seat,
        }

        def check_taker(seat):
            checks(seat)
            return seat in taker_ok

        funcs = {
            "BOTC_IsMarionette": lambda q: False,
            "BOTC_FindDemon": lambda: demon,
            "BOTC_SeatOfRole": lambda role: 0,
            "BOTC_RingDist": ring_dist,
            "BOTC_RingNext": ring_next,
            "BOTC_MarionetteTakerOk": check_taker,
            "BOTC_MarionetteMove": moved,
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: 0,
        }
        run_function_body(self.align, scope, funcs)
        return scope, moved, pm, checks

    def test_places_118_on_the_neighbour_once_the_demon_appears(self) -> None:
        scope, moved, pm, _ = self.run_align(pending_seat=5, demon=9, taker_ok=(10,))
        self.assertEqual(moved.calls, [(5, 10)])         # 沿用「先 +1 再 -1」的邻座规则
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertFalse(scope["g_marionettePending"])
        self.assertEqual(scope["g_marionettePendingSeat"], 0)
        self.assertEqual(pm.calls, [])

    def test_waits_until_the_demon_exists(self) -> None:
        scope, moved, _, _ = self.run_align(pending_seat=5, demon=0)
        self.assertEqual(moved.calls, [])
        self.assertFalse(scope["g_marionetteAligned"])   # 恶魔还没出现：不算处理过
        self.assertTrue(scope["g_marionettePending"])

    def test_pending_seat_next_to_the_demon_keeps_the_seat(self) -> None:
        _, moved, _, _ = self.run_align(pending_seat=10, demon=9, taker_ok=(10,))
        self.assertEqual(moved.calls, [(10, 10)])

    def test_falls_back_to_the_negative_neighbour(self) -> None:
        _, moved, _, _ = self.run_align(pending_seat=5, demon=9, taker_ok=(8,))
        self.assertEqual(moved.calls, [(5, 8)])

    def test_no_good_neighbour_only_tells_the_storyteller(self) -> None:
        scope, moved, pm, _ = self.run_align(pending_seat=5, demon=9, taker_ok=())
        self.assertEqual(moved.calls, [])
        self.assertEqual(pm.count, 1)
        self.assertIn("请手动", self.body("BOTC_MarionetteSeatAlign"))
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertFalse(scope["g_marionettePending"])

    def test_lil_monsta_carrier_is_the_anchor(self) -> None:
        _, moved, _, _ = self.run_align(
            pending_seat=5, demon=0, lm_on=True, lm_seat=9, taker_ok=(10,)
        )
        self.assertEqual(moved.calls, [(5, 10)])

    def test_storyteller_changed_the_seat_drops_the_pending_placement(self) -> None:
        scope, moved, pm, checks = self.run_align(
            pending_seat=5, demon=9, face_role=0, seat_role=47
        )
        self.assertEqual(moved.calls, [])
        self.assertEqual(checks.calls, [])
        self.assertFalse(scope["g_marionettePending"])
        self.assertFalse(scope["g_marionetteAligned"])   # 没落位，也没占用「只做一次」
        self.assertEqual(pm.calls, [])


class DeferWiringTests(_Script):
    """接线：Sync 顺序、换局重置、开局配比与告知文案。"""

    def test_sync_holds_before_align(self) -> None:
        body = self.body("BOTC_MarionetteSync")
        self.assertLess(
            body.index("BOTC_MarionetteRoleSync();"),
            body.index("BOTC_MarionetteHoldNow()"),
        )
        self.assertLess(
            body.index("if (BOTC_MarionetteHoldNow())"),
            body.index("BOTC_MarionetteSeatAlign();"),
        )

    def test_flags_are_reset_between_games(self) -> None:
        self.assertIn("bool        g_marionettePending;", self.clean)
        self.assertIn("int         g_marionettePendingSeat;", self.clean)
        reset = self.body("BOTC_ResetGameVars")
        self.assertEqual(reset.count("g_marionettePending = false;"), 1)
        self.assertEqual(reset.count("g_marionettePendingSeat = 0;"), 1)
        self.assertEqual(reset.count("g_marionettePendingRole = 0;"), 1)

    def test_setup_check_still_counts_the_minion(self) -> None:
        body = self.body("BOTC_StartCompCheck")
        start = body.index("if (g_marionettePending && q == g_marionettePendingSeat)")
        block = body[start : body.index("r = BOTC_SeatRealRole(q);", start)]
        self.assertIn("mn = mn + 1;", block)
        self.assertIn("evilN = evilN + 1;", block)

    def test_pending_seat_keeps_the_fake_identity_reads(self) -> None:
        body = self.body("BOTC_MarionetteFakeIs")
        self.assertIn("g_marionettePending && i == g_marionettePendingSeat", body)

    def test_lil_monsta_once_still_places_a_deferred_marionette(self) -> None:
        body = self.body("BOTC_LmMarionetteOnce")
        self.assertIn("g_marionettePending && g_marionettePendingSeat >= 2", body)
        self.assertIn("BOTC_MarionetteSeatAlign();", body)
        self.assertIn("BOTC_SendMarionetteToDemons();", body)

    def test_send_message_does_not_claim_there_is_no_marionette(self) -> None:
        body = self.body("BOTC_SendMarionetteToDemons")
        start = body.index("else if (g_marionettePending")
        block = body[start : body.index("else {", start)]
        self.assertIn("暂不落位", block)


if __name__ == "__main__":
    unittest.main()
