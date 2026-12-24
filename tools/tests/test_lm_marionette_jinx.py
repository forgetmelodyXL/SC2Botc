"""小怪宝 × 提线木偶：只搬 token、不动座位。

用户口径（2026-12-19 第二次调整）：
  · 玩家座位一个人都不动：把「是提线木偶」118 从原座位挪到恶魔 / 带宝者邻座的一个善良玩家身上。
  · 接手者真身被 118 覆盖成 93，认知仍是自己原来那个善良角色（不另抽假身份）；
    原座位撤掉 118 后，真身自然回退成镜像行上那个「不在场」的善良角色。
  · 整局只搬一次（`g_marionetteAligned`）：普通局在发牌结束时、小怪宝局在首夜带宝者确认后；
    之后换带宝者或角色变化都不再搬。搬完再发「谁是提线木偶」，所以带宝者看到的是新座位。

行为用例在 galaxy_lite 里执行脚本的真实代码块（注释按原样屏蔽），接线断言锁定两条正式
入局路径（`BOTC_LmCarryApply()` / 说书人手动打 134）、112 锚点与「不再换座」。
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

TOKEN_134_COND = (
    "if (ob == g_teller && t == 134 && g_tokOn[((((g_teller * 14) + seat) * 256) + t)])"
)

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


def block_after(source: str, condition: str) -> str:
    """取 `condition { ... }` 这一段（condition 为函数体里的一段原文）。"""
    start = source.find(condition)
    if start < 0:
        raise AssertionError(f"找不到代码块 {condition}")
    opening = source.find("{", start + len(condition))
    if opening < 0:
        raise AssertionError(f"代码块 {condition} 没有左花括号")
    closing = matching_brace(source, opening)
    if closing < 0:
        raise AssertionError(f"代码块 {condition} 没有闭合")
    return source[start : closing + 1]


def executable(body: str) -> str:
    """把字符串字面量换成 0 并屏蔽注释，交给 galaxy_lite 执行。"""
    return mask_galaxy_comments_and_strings(re.sub(r'"[^"]*"', "0", body))


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)

    @property
    def count(self) -> int:
        return len(self.calls)


def _seats() -> Array:
    arr = Array(14, "g_seatOn")
    for seat in SEATS:
        arr.set(seat, True)
    return arr


def _tokens(size: int = 12000) -> Array:
    return Array(size, "g_tokOn")


def ring_dist(a: int, b: int) -> int:
    n = 12
    d = abs(a - b) % n
    return 0 if a == b else min(d, n - d)


def ring_next(seat: int, step: int) -> int:
    return 2 + ((seat - 2 + step) % 12)


class LmMarionetteOnceBehaviourTests(unittest.TestCase):
    """`BOTC_LmMarionetteOnce()` 的开关、次数与调用顺序。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.once = executable(function_body(cls.text, cls.clean, "BOTC_LmMarionetteOnce"))

    def run_once(
        self,
        aligned: bool = False,
        lm_on: bool = True,
        lm_seat: int = 7,
        night: int = 1,
        marionette_seat: int = 5,
    ):
        align = _Recorder()
        send = _Recorder()
        scope = {
            "g_marionetteAligned": aligned,
            "g_marionettePending": False,
            "g_marionettePendingSeat": 0,
            "g_marionettePendingRole": 0,
            "g_lmOn": lm_on,
            "g_lmSeat": lm_seat,
            "g_nightNum": night,
        }
        funcs = {
            "BOTC_SeatOfRole": lambda role: marionette_seat if role == 93 else 0,
            "BOTC_MarionetteSeatAlign": align,
            "BOTC_SendMarionetteToDemons": send,
        }
        run_function_body(self.once, scope, funcs)
        return scope, align, send

    def test_first_night_carrier_aligns_once_and_notifies_once(self) -> None:
        scope, align, send = self.run_once(lm_seat=9, night=1, marionette_seat=4)
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertEqual(align.count, 1)
        self.assertEqual(send.count, 1)

    def test_second_carrier_same_game_does_not_realign_or_resend(self) -> None:
        scope, align, send = self.run_once(aligned=True, lm_seat=11)
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertEqual(align.calls, [])
        self.assertEqual(send.calls, [])

    def test_non_lil_monsta_game_keeps_normal_flow(self) -> None:
        scope, align, send = self.run_once(lm_on=False, lm_seat=7)
        self.assertFalse(scope["g_marionetteAligned"])
        self.assertEqual(align.calls, [])
        self.assertEqual(send.calls, [])

    def test_waits_until_a_carrier_is_known(self) -> None:
        scope, align, send = self.run_once(lm_seat=0)
        self.assertFalse(scope["g_marionetteAligned"])   # 留到真正确认带宝者那一次
        self.assertEqual(align.calls, [])
        self.assertEqual(send.calls, [])

    def test_second_night_and_later_never_realigns(self) -> None:
        scope, align, send = self.run_once(lm_seat=7, night=2)
        self.assertFalse(scope["g_marionetteAligned"])
        self.assertEqual(align.calls, [])
        self.assertEqual(send.calls, [])

    def test_no_marionette_in_play_skips_both_calls(self) -> None:
        scope, align, send = self.run_once(marionette_seat=0)
        self.assertTrue(scope["g_marionetteAligned"])    # 本局没有提线木偶：不用反复检查
        self.assertEqual(align.calls, [])
        self.assertEqual(send.calls, [])

    def test_token_move_runs_before_notifying_the_carrier(self) -> None:
        body = self.clean
        start = body.index("BOTC_MarionetteSeatAlign();")
        send = body.index("BOTC_SendMarionetteToDemons();", start)
        self.assertLess(start, send)


class MarionetteTokenMoveTests(unittest.TestCase):
    """`BOTC_MarionetteSeatAlign()`：只搬 118，座位不动。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.align = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteSeatAlign"))

    def run_align(
        self,
        marionette: int = 5,
        demon: int = 9,
        lm_on: bool = False,
        lm_seat: int = 0,
        anchor_112: int = 0,
        taker_ok=(10,),
        aligned: bool = False,
    ):
        moved = _Recorder()
        pm = _Recorder()
        taker_checks = _Recorder()
        seat_on = _seats()
        mark = Array(64, "g_mark")
        for seat in SEATS:
            mark.set((TELLER * 14) + seat, 61)      # 魔典镜像行：61 = 角色 60
        role_name = Array(180, "g_roleName")
        scope = {
            "g_marionetteAligned": aligned,
            "g_marionettePending": False,
            "g_marionettePendingSeat": 0,
            "g_marionettePendingRole": 0,
            "g_seatOn": seat_on,
            "g_teller": TELLER,
            "g_mark": mark,
            "g_roleName": role_name,
            "g_lmOn": lm_on,
            "g_lmSeat": lm_seat,
        }

        def check_taker(seat):
            taker_checks(seat)
            return seat in taker_ok

        funcs = {
            "BOTC_IsMarionette": lambda q: q == marionette,
            "BOTC_FindDemon": lambda: demon,
            "BOTC_SeatOfRole": lambda role: anchor_112 if role == 112 else 0,
            "BOTC_RingDist": ring_dist,
            "BOTC_RingNext": ring_next,
            "BOTC_MarionetteTakerOk": check_taker,
            "BOTC_MarionetteMove": moved,
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: 0,
        }
        run_function_body(self.align, scope, funcs)
        return scope, moved, pm, taker_checks

    def test_moves_token_to_positive_neighbour_once(self) -> None:
        scope, moved, pm, _ = self.run_align(marionette=5, demon=9, taker_ok=(10,))
        self.assertEqual(moved.calls, [(5, 10)])
        self.assertTrue(scope["g_marionetteAligned"])
        # 【位置替换静默】（2026-12-23）：只搬 token，不再给说书人写「已由 X 挪到 Y」的提示
        self.assertEqual(pm.calls, [])

    def test_move_notice_is_gone_from_the_script(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_MarionetteSeatAlign")
        self.assertNotIn('BOTC_PmStore(g_teller, "【提线木偶】「是提线木偶」已由', body)
        self.assertIn("BOTC_MarionetteMove(mq, cand);", body)

    def test_prefers_positive_neighbour_over_negative(self) -> None:
        _, moved, _, _ = self.run_align(marionette=5, demon=9, taker_ok=(10, 8))
        self.assertEqual(moved.calls, [(5, 10)])

    def test_falls_back_to_negative_neighbour(self) -> None:
        _, moved, _, _ = self.run_align(marionette=5, demon=9, taker_ok=(8,))
        self.assertEqual(moved.calls, [(5, 8)])

    def test_already_adjacent_does_nothing(self) -> None:
        scope, moved, pm, checks = self.run_align(marionette=10, demon=9)
        self.assertEqual(moved.calls, [])
        self.assertEqual(checks.calls, [])
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertEqual(pm.count, 1)            # 只提示「已经与恶魔相邻」
        self.assertIn(0, pm.calls[0])

    def test_no_good_neighbour_only_tells_the_storyteller(self) -> None:
        scope, moved, pm, checks = self.run_align(marionette=5, demon=9, taker_ok=())
        self.assertEqual(moved.calls, [])
        self.assertEqual(checks.calls, [(10,), (8,)])
        self.assertTrue(scope["g_marionetteAligned"])
        self.assertEqual(pm.count, 1)

    def test_second_call_never_moves_again(self) -> None:
        scope, moved, _, _ = self.run_align(marionette=5, demon=9, taker_ok=(10,))
        self.assertEqual(moved.count, 1)
        # 同一局第二次（换了带宝者 / 角色变化）：标记已落地，直接返回
        scope2, moved2, pm2, checks2 = self.run_align(
            marionette=5, demon=7, taker_ok=(6,), aligned=scope["g_marionetteAligned"]
        )
        self.assertEqual(moved2.calls, [])
        self.assertEqual(pm2.calls, [])
        self.assertEqual(checks2.calls, [])

    def test_lil_monsta_uses_carrier_as_anchor(self) -> None:
        _, moved, _, _ = self.run_align(
            marionette=5, demon=0, lm_on=True, lm_seat=9, taker_ok=(10,)
        )
        self.assertEqual(moved.calls, [(5, 10)])

    def test_unknown_anchor_does_not_burn_the_once_flag(self) -> None:
        scope, moved, _, _ = self.run_align(marionette=5, demon=0, lm_on=False, anchor_112=0)
        self.assertEqual(moved.calls, [])
        self.assertFalse(scope["g_marionetteAligned"])   # 小怪宝首夜带宝者之前那次不算处理过

    def test_without_marionette_nothing_happens(self) -> None:
        scope, moved, pm, _ = self.run_align(marionette=0, demon=9)
        self.assertEqual(moved.calls, [])
        self.assertEqual(pm.calls, [])
        self.assertFalse(scope["g_marionetteAligned"])


class MarionetteTakerTests(unittest.TestCase):
    """`BOTC_MarionetteTakerOk()`：只让恶魔邻座的善良活人接手。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.body = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteTakerOk"))

    def check(self, seat: int = 10, role: int = 60, team: int = 0, dead: bool = False, tokens=()):
        toks = _tokens()
        for tok in tokens:
            toks.set((((TELLER * 14) + seat) * 256) + tok, True)
        scope = {"g_seatOn": _seats(), "g_teller": TELLER, "g_tokOn": toks, "q": seat}
        funcs = {
            "BOTC_SeatDead": lambda q: dead,
            "BOTC_SeatTrueRole": lambda q: role,
            "BOTC_RoleTeam": lambda r: team,
        }
        return bool(run_function_body(self.body, scope, funcs))

    def test_townsfolk_and_outsider_can_take_it(self) -> None:
        self.assertTrue(self.check(team=0))
        self.assertTrue(self.check(team=1))

    def test_minion_demon_and_traveller_cannot(self) -> None:
        self.assertFalse(self.check(team=2))
        self.assertFalse(self.check(team=3))

    def test_dead_or_off_seat_cannot(self) -> None:
        self.assertFalse(self.check(dead=True))
        toks = _tokens()
        seat_on = _seats()
        seat_on.set(10, False)                   # 该座位没开
        scope = {"g_seatOn": seat_on, "g_teller": TELLER, "g_tokOn": toks, "q": 10}
        funcs = {
            "BOTC_SeatDead": lambda q: False,
            "BOTC_SeatTrueRole": lambda q: 60,
            "BOTC_RoleTeam": lambda r: 0,
        }
        self.assertFalse(bool(run_function_body(self.body, scope, funcs)))

    def test_cognition_tokens_block_the_taker(self) -> None:
        for tok in (8, 49, 70, 97, 118):
            with self.subTest(token=tok):
                self.assertFalse(self.check(tokens=(tok,)))


class MarionetteMoveTokenTests(unittest.TestCase):
    """`BOTC_MarionetteMove()`：118 换人，魔典镜像行不动。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.body = executable(function_body(cls.text, cls.clean, "BOTC_MarionetteMove"))

    def run_move(self, from_seat: int = 5, to_seat: int = 10, started: bool = False):
        toks = _tokens()
        toks.set((((TELLER * 14) + from_seat) * 256) + 118, True)
        toks.set((((TELLER * 14) + 7) * 256) + 6, True)     # 旧红鲱鱼
        mark = Array(64, "g_mark")
        for seat in SEATS:
            mark.set((TELLER * 14) + seat, 61)              # 每人镜像行 61 = 角色 60
        mark.set((TELLER * 14) + from_seat, 61)             # 原座位：抽到的「不在场」善良角色 60
        mark.set((TELLER * 14) + to_seat, 47)               # 接手者：本来就是善良角色 46
        who = Array(14, "g_who")
        for seat in SEATS:
            who.set(seat, seat + 10)
        scope = {
            "g_tokOn": toks,
            "g_teller": TELLER,
            "g_started": started,
            "g_who": who,
            "g_mark": mark,
            "from": from_seat,
            "to": to_seat,
        }
        red = _Recorder()
        grim = _Recorder()
        funcs = {"BOTC_PickRedHerring": red, "BOTC_GrimRender": grim}
        run_function_body(self.body, scope, funcs)

        def true_role(seat):
            if toks.get((((TELLER * 14) + seat) * 256) + 118):
                return 93
            return mark.get((TELLER * 14) + seat) - 1

        return scope, toks, mark, red, grim, true_role

    def test_token_moves_and_both_true_roles_flip(self) -> None:
        _, toks, _, _, _, true_role = self.run_move()
        self.assertFalse(toks.get((((TELLER * 14) + 5) * 256) + 118))
        self.assertTrue(toks.get((((TELLER * 14) + 10) * 256) + 118))
        self.assertEqual(true_role(10), 93)      # 接手者真身变提线木偶
        # 2026-12-24：交换两格真实身份 —— 原座位拿到接手者原来的真身份（46），
        # 不再「凭空变成那个不在场的善良角色（60）」（旧实现会让 60 从真实牌组消失）。
        self.assertEqual(true_role(5), 46)

    def test_swap_keeps_real_roles_and_moves_belief(self) -> None:
        _, _, mark, _, _, true_role = self.run_move()
        self.assertEqual(mark.get((TELLER * 14) + 10), 61)   # 接手者认知 = 木偶的「以为是」卡（60）
        self.assertEqual(mark.get((TELLER * 14) + 5), 47)    # 原座位 = 接手者原来的卡（46）
        self.assertEqual(sorted([true_role(5), true_role(10)]), [46, 93])
        # 真实牌组不增不减：46 与 93 各一张，假身份 60 只留在接手者的认知行
        self.assertNotIn(60, [true_role(5), true_role(10)])

    def test_red_herring_is_recomputed_and_grim_rerendered(self) -> None:
        _, toks, _, red, grim, _ = self.run_move()
        self.assertFalse(toks.get((((TELLER * 14) + 7) * 256) + 6))
        self.assertEqual(red.count, 1)
        self.assertEqual(grim.calls, [(TELLER,)])

    def test_player_grims_refresh_mid_game(self) -> None:
        _, _, _, _, grim, _ = self.run_move(started=True)
        self.assertEqual(grim.count, 3)          # 说书人 + 两个玩家各一次


class LmMarionetteJinxWiringTests(unittest.TestCase):
    """接线：两条正式入局路径、112 锚点、重置点、不静默提示与「不再换座」。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.clean, self.clean, name)

    def test_carry_apply_calls_once_after_seat_is_recorded(self) -> None:
        body = self.body("BOTC_LmCarryApply")
        self.assertEqual(body.count("BOTC_LmMarionetteOnce();"), 1)
        self.assertLess(body.index("g_lmSeat = t;"), body.index("BOTC_LmMarionetteOnce();"))

    def test_manual_token_134_path_also_calls_once(self) -> None:
        toggle = self.body("BOTC_TokToggleAt")
        block = block_after(toggle, TOKEN_134_COND)
        self.assertEqual(block.count("BOTC_LmMarionetteOnce();"), 1)
        self.assertLess(block.index("g_lmSeat = seat;"), block.index("BOTC_LmMarionetteOnce();"))

    def test_anchor_is_lil_monsta_role_112_not_typhon(self) -> None:
        body = self.body("BOTC_MarionetteSeatAlign")
        self.assertIn("BOTC_SeatOfRole(112)", body)
        self.assertNotIn("BOTC_SeatOfRole(111)", body)
        # 普通局仍优先用真恶魔，其次才退回带宝者
        self.assertLess(body.index("BOTC_FindDemon()"), body.index("BOTC_SeatOfRole(112)"))
        self.assertLess(body.index("g_lmSeat"), body.index("BOTC_SeatOfRole(112)"))

    def test_no_role_swap_any_more(self) -> None:
        for name in ("BOTC_MarionetteSeatAlign", "BOTC_LmMarionetteOnce"):
            body = self.body(name)
            self.assertNotIn("BOTC_MarionetteSwap", body)
            self.assertNotIn("BOTC_MarionetteCanSwap", body)
        self.assertNotIn("BOTC_MarionetteSwap", self.clean)
        self.assertNotIn("BOTC_MarionetteCanSwap", self.clean)

    def test_alignment_is_token_move(self) -> None:
        body = self.body("BOTC_MarionetteSeatAlign")
        self.assertIn("BOTC_MarionetteMove(mq, cand);", body)
        self.assertIn("BOTC_MarionetteTakerOk(nb)", body)

    def test_aligned_flag_is_reset_between_games(self) -> None:
        self.assertIn("bool        g_marionetteAligned;", self.clean)
        reset = self.body("BOTC_ResetGameVars")
        self.assertEqual(reset.count("g_marionetteAligned = false;"), 1)

    def test_setup_check_tells_storyteller_instead_of_silently_skipping(self) -> None:
        raw = function_body(self.text, self.clean, "BOTC_StartCompCheck")
        branch = block_after(self.body("BOTC_StartCompCheck"), "else if (lmOn)")
        self.assertIn("mqN", branch)
        self.assertIn("BOTC_PmStore(g_teller", branch)
        self.assertIn("小怪宝×提线木偶", raw)
        # 原有「与恶魔相邻」的硬校验没被删掉
        self.assertIn("提线木偶必须与恶魔相邻", raw)

    def test_marionette_dedupe_flag_still_guards_the_resend(self) -> None:
        body = self.body("BOTC_SendMarionetteToDemons")
        self.assertIn("if (g_marionetteSent)", body)
        self.assertLess(body.index("if (g_marionetteSent)"), body.index("BOTC_DemonInfoAdd"))


if __name__ == "__main__":
    unittest.main()
