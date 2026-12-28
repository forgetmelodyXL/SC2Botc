"""全员追忆：配板期间「发送角色」的玩家侧遮罩（2026-12-27）。

用户口径：
  · 完全员追忆剧本（板 13）配板期间，说书人给某座位发送任何角色时，玩家侧只能看到
    失忆占位身份（失忆的镇民 143 / 外来者 144 / 爪牙 145 / 恶魔 146），不能看到真实角色名。
    149 戏法师是镇民，必须显示「失忆的镇民」；147 以后的 174 隐士、179..183、301+ 自定义角色
    以及传奇 / 奇遇同样不能漏出真实角色。
  · 说书人侧的真值行、魔典与私聊保留实际发送的角色与标记，不丢数据。
  · 非全员追忆剧本（g_board != 13）的显示与配板流程不变，非追忆者座位不受影响。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite）；
「说书人真值行写原始角色 / 玩家镜像行写遮罩卡」这类写入分工用原文断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BOARD_AMNESIA = 13     # 全员追忆
BOARD_CUSTOM = 7       # 自定义剧本（非全员追忆对照）

TOWNSFOLK = 0
OUTSIDER = 1
MINION = 2
DEMON = 3
LEGEND = 4
MIRACLE = 5

# 真实阵营取自脚本 g_roleTeam[]：0 洗衣妇 / 149 戏法师 / 15 陌客 / 17 投毒者 / 21 小恶魔 /
# 130 私货商人（奇遇）/ 182 骗人精（传奇）；301 / 380 是玩家自定义角色，阵营由说书人建角色时写入。
ROLE_TEAM = {
    0: TOWNSFOLK,
    149: TOWNSFOLK,
    179: TOWNSFOLK,
    15: OUTSIDER,
    17: MINION,
    21: DEMON,
    130: MIRACLE,
    173: MIRACLE,
    182: LEGEND,
    301: MINION,
    380: TOWNSFOLK,
}

PLACEHOLDERS = {143: TOWNSFOLK, 144: OUTSIDER, 145: MINION, 146: DEMON}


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


class AmnesiaSentRoleMaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.mask_body = function_body(cls.text, "BOTC_AmnesiaMaskRole")
        cls.view_body = function_body(cls.text, "BOTC_PlayerRoleView")

    # ---- 真实函数体执行 ----------------------------------------------------
    def run_mask(self, role: int, board: int = BOARD_AMNESIA) -> int:
        scope = {"g_board": board}
        funcs = {"BOTC_RoleTeam": lambda r: ROLE_TEAM.get(r, -1)}
        return run_function_body(
            self.mask_body, scope, funcs, params=["roleIdx"], args=[role]
        )

    def run_view(self, seat: int, role: int, board: int = BOARD_AMNESIA,
                 night: int = 0, guessed: bool = False, who: int = 5) -> int:
        believe = Array(14, "g_hermitBelieveRole")
        for i in range(14):
            believe.set(i, -1)
        tokens = Array(14 * 14 * 256, "g_tokOn")
        guess = Array(14, "g_guessRoleDone")
        guess.set(who, guessed)
        why = Array(14, "g_who")
        why.set(seat, who)
        scope = {
            "g_board": board,
            "g_nightNum": night,
            "g_hermitSeat": 0,
            "g_hermitBelieveRole": believe,
            "g_tokOn": tokens,
            "g_guessRoleDone": guess,
            "g_who": why,
        }
        funcs = {
            "BOTC_AmnesiaMaskRole": lambda r: self.run_mask(r, board),
        }
        return run_function_body(
            self.view_body, scope, funcs, params=["seat", "roleIdx"], args=[seat, role]
        )

    # ---- 配板期间发送角色：玩家侧统一显示占位身份 --------------------------
    def test_sent_townsfolk_shows_amnesiac_townsfolk(self) -> None:
        # 149 戏法师是镇民：配板期间发给座位后玩家侧必须显示「失忆的镇民」。
        self.assertEqual(self.run_mask(149), 143)
        self.assertEqual(self.run_mask(0), 143)

    def test_sent_roles_of_each_team_map_to_their_placeholder(self) -> None:
        expected = {
            0: 143,      # 镇民
            149: 143,    # 戏法师（镇民，147 以后曾经整段漏出遮罩）
            179: 143,    # 公主（镇民）
            15: 144,     # 外来者
            17: 145,     # 爪牙
            21: 146,     # 恶魔
            182: 143,    # 传奇角色：不是玩家可玩角色，统一给「失忆的镇民」
            130: 143,    # 奇遇角色：同上
            173: 143,    # 奇遇角色：同上
        }
        for role, placeholder in expected.items():
            with self.subTest(role=role):
                self.assertEqual(self.run_mask(role), placeholder)

    def test_custom_roles_follow_their_team(self) -> None:
        self.assertEqual(self.run_mask(301), 145)      # 自定义爪牙
        self.assertEqual(self.run_mask(380), 143)      # 自定义镇民

    def test_cognitive_cover_roles_keep_their_own_placeholder(self) -> None:
        self.assertEqual(self.run_mask(14), 143)       # 酒鬼：以为自己是镇民
        self.assertEqual(self.run_mask(93), 143)       # 提线木偶：以为自己是好人
        self.assertEqual(self.run_mask(38), 146)       # 疯子：以为自己是恶魔
        self.assertEqual(self.run_mask(118), 144)      # 悟道者：以为自己是外来者

    def test_placeholders_are_returned_unchanged(self) -> None:
        for role in PLACEHOLDERS:
            with self.subTest(role=role):
                self.assertEqual(self.run_mask(role), role)

    def test_empty_or_history_values_are_untouched(self) -> None:
        self.assertEqual(self.run_mask(-1), -1)

    # ---- 非追忆者 / 普通剧本对照 -------------------------------------------
    def test_other_boards_are_not_masked(self) -> None:
        for role in (0, 15, 17, 21, 149, 182, 301):
            with self.subTest(role=role):
                self.assertEqual(self.run_mask(role, BOARD_CUSTOM), role)

    def test_player_role_view_masks_during_setup_only(self) -> None:
        # 配板 / 正式开始前：149 → 失忆的镇民
        self.assertEqual(self.run_view(5, 149), 143)
        # 猜出身份后（或进入第 1 夜后）不再遮罩：玩家已被告知真实新身份
        self.assertEqual(self.run_view(5, 149, guessed=True), 149)
        self.assertEqual(self.run_view(5, 149, night=1), 149)
        # 普通剧本（非全员追忆）保持原样：非追忆者座位不受影响
        self.assertEqual(self.run_view(5, 149, board=BOARD_CUSTOM), 149)

    # ---- 说书人侧保留真实角色 ---------------------------------------------
    def test_teller_truth_row_keeps_real_role(self) -> None:
        body = function_body(self.text, "BOTC_SetSeatRole", clean=True)
        # 说书人自己那一份（真值行）写原始角色
        self.assertRegex(body, r"g_mark\[\(ob \* 14\) \+ seat\] = roleIdx \+ 1;")
        # 玩家镜像行才走遮罩
        self.assertIn("g_mark[(ob * 14) + seat] = BOTC_PlayerRoleView(seat, roleIdx) + 1;", body)
        self.assertIn(
            "g_mark[(g_who[seat] * 14) + seat] = BOTC_PlayerRoleView(seat, roleIdx) + 1;", body
        )

    def test_confirm_deal_masks_player_copy_only(self) -> None:
        body = function_body(self.text, "BOTC_ConfirmDeal", clean=True)
        self.assertIn("BOTC_AmnesiaMaskRole(vself) + 1", body)
        self.assertIn("g_mark[(g_teller * 14) + t] - 1", body)

    def test_teller_seat_role_name_is_never_masked(self) -> None:
        body = function_body(self.text, "BOTC_SeatRoleStr", clean=True)
        # 说书人侧仍读真身角色，只经显示访问器展开双色标签，读者不会被遮罩
        self.assertIn("BOTC_RoleNameStyled(r)", body)
        self.assertNotIn("AmnesiaMaskRole", body)
        self.assertNotIn("PlayerRoleView", body)


if __name__ == "__main__":
    unittest.main()
