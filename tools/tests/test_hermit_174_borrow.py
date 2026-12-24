"""隐士（174）两处修复（2026-12-25）。

① 戏子（改）（169）在场时的善良判定：`BOTC_RawSeatAlign()` 把「基础身份善良」的座位锁回善良，
   条件原来只写到 172，174 隐士被漏掉 —— 隐士身上打「邪恶」token 15 后会真的转成邪恶。
   现在 174 与 0..172 同口径；这是身份判定，不看能力是否生效（中毒 / 醉酒 / 失去能力仍锁回善良）。
② 借到隐士能力后拿不到任何能力：食人族吃到隐士、哲学家借到隐士、【赋予能力】给隐士都只写一条
   借用记录（`g_grantRoleBy = 175`），而「拥有剧本内全部外来者能力」原来只写在 `tr == 174` 分支。
   现在借用记录指向 174 的座位在能力判定上与真身 174 等价：剧本内全部外来者能力（排除 174 自身
   与 143..146 占位），借用者中毒 / 醉酒 / 失去能力仍按能力层失效。
   真身读取不变（`BOTC_SeatTrueRole()` 仍返回借用者本人的真实角色），模式 8「哲学家借隐士本身」
   与「哲学家借悟道者不得读成 174」两条既有口径都保持。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），不另抄一份算法。
"""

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
    8: 1,      # 管家（外来者）
    14: 1,     # 酒鬼（外来者）
    15: 1,     # 陌客（外来者）
    16: 1,     # 圣徒（外来者）
    56: 0,     # 哲学家（镇民）
    61: 1,     # 心上人（外来者）
    63: 1,     # 呆瓜（外来者）
    74: 0,     # 食人族（镇民）
    82: 1,     # 落难少女（外来者）
    93: 2,     # 提线木偶（爪牙）
    101: 1,    # 异端分子（外来者）
    111: 3,    # 堤丰之首（恶魔）
    118: 0,    # 悟道者（镇民）
    137: 1,    # 瘟疫医生（外来者）
    143: 0,    # 全员追忆占位（失忆的镇民）
    144: 1,    # 全员追忆占位（失忆的外来者）
    145: 2,    # 全员追忆占位（失忆的爪牙）
    146: 3,    # 全员追忆占位（失忆的恶魔）
    169: 0,    # 戏子（改）（镇民）
    174: 1,    # 隐士（外来者）
    179: 0,    # 公主（镇民）
}

_BODIES: dict[str, str] | None = None


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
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
    """去掉注释与字符串内容，得到 galaxy_lite 能直接执行的函数体。"""
    return mask_galaxy_comments_and_strings(body)


def bodies() -> dict[str, str]:
    global _BODIES
    if _BODIES is None:
        text = load_script()
        _BODIES = {
            name: executable(function_body(text, name, clean=False))
            for name in (
                "BOTC_RawSeatAlign",
                "BOTC_SeatTrueRole",
                "BOTC_HermitOutsiderAbility",
                "BOTC_HasAbility",
                "BOTC_AbilityWorksCore",
            )
        }
    return _BODIES


class Seat:
    """一格座位的最小可执行环境：真身、借用记录、token、剧本与状态都可摆。"""

    def __init__(
        self,
        mark: int,
        borrow: int = 0,
        tokens: tuple[int, ...] = (),
        board: tuple[int, ...] = (0, 15, 174),
        dead: bool = False,
        impaired: bool = False,
        philo: int = 0,
        actor: bool = False,
        seal: bool = False,
        role_cats: tuple[tuple[int, int], ...] = (),
        seat: int = 5,
    ) -> None:
        self.body = bodies()
        self.seat = seat
        self.dead = dead
        self.impaired = impaired
        self.actor = actor
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        for token in tokens:
            self.tokens.set(((1 * 14) + seat) * 256 + token, True)
        if seal:
            self.tokens.set(((1 * 14) + seat) * 256 + 224, True)
        self.marks = Array(14 * 14, "g_mark")
        self.marks.set((1 * 14) + seat, mark)
        self.grant = Array(14, "g_grantRoleBy")
        self.grant.set(seat, borrow)
        self.grant_drunk = Array(14, "g_grantDrunkBy")
        self.philo_by = Array(14, "g_philoRoleBy")
        self.philo_by.set(seat, philo)
        self.alc_by = Array(14, "g_alcBorrowBy")
        self.cats = Array(1001 * 31, "g_roleAbilCat")
        for role, cat in role_cats:
            self.cats.set((role * 31) + cat, True)
        self.hag = Array(14, "g_hagMadeEvil")
        self.live = Array(14, "g_liveCorpse")
        self.board = tuple(board)
        self.scope = {
            "g_tokOn": self.tokens,
            "g_mark": self.marks,
            "g_teller": 1,
            "g_hermitSeat": 0,
            "g_grantRoleBy": self.grant,
            "g_grantDrunkBy": self.grant_drunk,
            "g_philoRoleBy": self.philo_by,
            "g_alcBorrowBy": self.alc_by,
            "g_roleAbilCat": self.cats,
            "g_hagMadeEvil": self.hag,
            "g_liveCorpse": self.live,
            "g_pdRole": 0,
        }
        self.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleAlign": lambda r: 0 if TEAM_OF.get(r, -1) in (0, 1) else 1,
            "BOTC_BoardHasRole": lambda r: r in self.board,
            "BOTC_SeatDead": lambda q: self.dead,
            "BOTC_SeatImpaired": lambda q: self.impaired,
            "BOTC_BoffinActiveFor": lambda q, r: False,
            "BOTC_BoffinNestedHasRole": lambda q, r: False,
            "BOTC_ActorInPlay": lambda: self.actor,
        }
        self.funcs["BOTC_SeatTrueRole"] = lambda q: run_function_body(
            self.body["BOTC_SeatTrueRole"], self.scope, {}, params=["q"], args=[q]
        )
        self.funcs["BOTC_HermitOutsiderAbility"] = lambda q, r: bool(
            run_function_body(
                self.body["BOTC_HermitOutsiderAbility"],
                self.scope,
                self.funcs,
                params=["q", "role"],
                args=[q, r],
            )
        )
        self.funcs["BOTC_HasAbility"] = lambda q, r: bool(
            run_function_body(
                self.body["BOTC_HasAbility"],
                self.scope,
                self.funcs,
                params=["q", "role"],
                args=[q, r],
            )
        )

    # ── 真实函数体入口 ────────────────────────────────────────
    def true_role(self) -> int:
        return run_function_body(
            self.body["BOTC_SeatTrueRole"], self.scope, {}, params=["q"], args=[self.seat]
        )

    def has(self, role: int) -> bool:
        return bool(
            run_function_body(
                self.body["BOTC_HasAbility"],
                self.scope,
                self.funcs,
                params=["q", "role"],
                args=[self.seat, role],
            )
        )

    def works(self, role: int) -> bool:
        return bool(
            run_function_body(
                self.body["BOTC_AbilityWorksCore"],
                self.scope,
                self.funcs,
                params=["q", "role"],
                args=[self.seat, role],
            )
        )

    def align(self) -> int:
        return run_function_body(
            self.body["BOTC_RawSeatAlign"], self.scope, self.funcs, params=["q"], args=[self.seat]
        )


# ---------------------------------------------------------------------------
# ① 戏子（改）169 的善良判定补 174
# ---------------------------------------------------------------------------
class ActorRawAlignTests(unittest.TestCase):
    """169 在场时，隐士（174）与其它善良角色同口径：邪恶 token 15 打上来也不转邪。"""

    def test_hermit_with_evil_token_stays_good(self) -> None:
        seat = Seat(mark=175, tokens=(15,), actor=True)
        self.assertEqual(seat.align(), 0)

    def test_hermit_without_actor_can_turn_evil(self) -> None:
        # 169 不在场时行为不变：邪恶 token 照旧让隐士转邪
        seat = Seat(mark=175, tokens=(15,), actor=False)
        self.assertEqual(seat.align(), 1)

    def test_hermit_impaired_or_sealed_still_good(self) -> None:
        # 身份判定不看能力是否生效：中毒 / 醉酒 / 失去能力（224）时仍锁回善良
        self.assertEqual(Seat(mark=175, tokens=(15,), actor=True, impaired=True).align(), 0)
        self.assertEqual(Seat(mark=175, tokens=(15,), actor=True, seal=True).align(), 0)

    def test_other_good_roles_unchanged(self) -> None:
        self.assertEqual(Seat(mark=1, tokens=(15,), actor=True).align(), 0)      # 洗衣妇
        self.assertEqual(Seat(mark=16, tokens=(15,), actor=True).align(), 0)     # 圣徒（外来者）

    def test_above_174_stays_evil(self) -> None:
        # 收窄口径：只补 174，不把 175 以上一起放进来
        self.assertEqual(Seat(mark=180, tokens=(15,), actor=True).align(), 1)    # 公主（179）

    def test_evil_roles_stay_evil(self) -> None:
        self.assertEqual(Seat(mark=94, tokens=(), actor=True).align(), 1)        # 提线木偶（93）：爪牙


# ---------------------------------------------------------------------------
# ② 借用记录指向 174 = 真身 174（能力层等价）
# ---------------------------------------------------------------------------
class HermitBorrowTests(unittest.TestCase):
    """`g_grantRoleBy = 175` 的三条借用路径都拿到剧本内全部外来者能力。"""

    BOARD = (0, 14, 15, 16, 61, 63, 82, 101, 137, 144, 145, 146, 174)

    def cannibal(self, **kwargs) -> Seat:
        # 食人族（74）：真身 74 + 「是食人族」97 + 借用记录 175
        return Seat(mark=75, tokens=(97,), borrow=175, board=self.BOARD, **kwargs)

    def philosopher(self, **kwargs) -> Seat:
        # 哲学家借到哲学家能力后再选隐士：真身 56 + 「是哲学家」70 + 借用记录 175
        return Seat(mark=57, tokens=(70,), borrow=175, board=self.BOARD, **kwargs)

    def granted(self, **kwargs) -> Seat:
        # 说书人【赋予能力】：真身原样（洗衣妇 0），只写借用记录 175
        return Seat(mark=1, borrow=175, board=self.BOARD, **kwargs)

    def test_all_three_paths_get_every_board_outsider_ability(self) -> None:
        for name, make in (
            ("食人族吃到隐士", self.cannibal),
            ("哲学家借到隐士", self.philosopher),
            ("赋予能力给隐士", self.granted),
        ):
            with self.subTest(path=name):
                seat = make()
                for role in (14, 15, 16, 61, 63, 82, 101, 137):
                    self.assertTrue(seat.has(role), f"{name} 应拥有 {role} 的能力")

    def test_three_paths_share_the_real_hermit_branch(self) -> None:
        for seat in (self.cannibal(), self.philosopher(), self.granted()):
            self.assertTrue(seat.has(174))          # 借到隐士本身（与真身 174 同口径）
            self.assertTrue(seat.has(15))

    def test_self_and_recall_placeholders_are_excluded(self) -> None:
        for make in (self.cannibal, self.philosopher, self.granted):
            seat = make()
            self.assertFalse(seat.has(143))
            for role in (144, 145, 146):
                with self.subTest(role=role):
                    self.assertFalse(seat.has(role))

    def test_board_missing_outsider_is_not_granted(self) -> None:
        seat = Seat(mark=1, borrow=175, board=(0, 15, 174))
        self.assertFalse(seat.has(101))
        self.assertTrue(seat.has(15))

    def test_non_outsider_is_not_granted(self) -> None:
        seat = self.granted()
        self.assertFalse(seat.has(169))              # 镇民（戏子（改））
        self.assertFalse(seat.has(111))              # 恶魔

    def test_dead_borrower_keeps_only_retained_and_death_trigger_categories(self) -> None:
        board = (0, 15, 101, 137, 174)
        plain = Seat(mark=1, borrow=175, board=board, dead=True)
        self.assertFalse(plain.has(15))              # 陌客 15 没有类别 → 收回
        keep21 = Seat(mark=1, borrow=175, board=board, dead=True, role_cats=((15, 21),))
        self.assertTrue(keep21.has(15))
        keep22 = Seat(mark=1, borrow=175, board=board, dead=True, role_cats=((137, 22),))
        self.assertTrue(keep22.has(137))

    def test_impaired_borrower_fails_at_ability_layer(self) -> None:
        for make in (self.cannibal, self.philosopher, self.granted):
            with self.subTest(path=make.__name__):
                self.assertTrue(make().works(15))
                self.assertFalse(make(impaired=True).works(15))

    def test_seal_token_removes_every_ability(self) -> None:
        for make in (self.cannibal, self.philosopher, self.granted):
            with self.subTest(path=make.__name__):
                self.assertFalse(make(seal=True).has(15))
                self.assertFalse(make(seal=True).works(15))

    def test_true_role_is_still_the_borrower(self) -> None:
        self.assertEqual(self.cannibal().true_role(), 74)
        self.assertEqual(self.philosopher().true_role(), 56)
        self.assertEqual(self.granted().true_role(), 0)
        # 真身不是隐士，所以入殓师复制 / 死因 token 之类仍按借用者本人结算
        self.assertNotEqual(self.cannibal().true_role(), 174)

    def test_real_hermit_unchanged(self) -> None:
        seat = Seat(mark=175, board=self.BOARD)
        self.assertEqual(seat.true_role(), 174)
        self.assertTrue(seat.has(15))
        self.assertTrue(seat.works(15))

    def test_mode8_philosopher_borrowing_hermit_itself_still_works(self) -> None:
        # 模式 8 正常借用：借用记录是 g_philoRoleBy = 175（不是 g_grantRoleBy），真身读回 174
        seat = Seat(mark=175, tokens=(70,), philo=175, board=self.BOARD)
        self.assertEqual(seat.true_role(), 174)
        self.assertTrue(seat.has(15))

    def test_philosopher_wudao_cognition_is_not_hermit(self) -> None:
        # 反向用例：哲学家借到悟道者能力、认知选了隐士（70 + philoRoleBy 119）→ 真身仍是 56，拿不到外来者能力
        seat = Seat(mark=175, tokens=(70,), philo=119, board=self.BOARD)
        self.assertEqual(seat.true_role(), 56)
        self.assertFalse(seat.has(174))
        self.assertFalse(seat.has(15))

    def test_drunk_or_lunatic_true_role_gets_nothing(self) -> None:
        # 真身是酒鬼（14）/ 提线木偶（93）/ 悟道者（118）时，借用记录一律不算
        for mark in (15, 94, 119):
            with self.subTest(mark=mark):
                seat = Seat(mark=mark, borrow=175, board=self.BOARD)
                self.assertFalse(seat.has(15))


if __name__ == "__main__":
    unittest.main()
