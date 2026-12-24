"""不在场身份面板：新增「发放给所有隐士」（2026-12-23）。

用户口径：
  · 面板（发送不在场身份给：）新增一个「所有隐士」按钮；
  · 仅当疯子（38）与隐士（174）在同一剧本、且隐士真的在场时出现，其余情况隐藏；
  · 点击后把当前这套 3 个不在场身份发给场上所有隐士；
  · 文案、去重与「最新一份覆盖旧的」沿用现有 BOTC_BluffGiveTo 规则。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
显示条件与发放对象都锁在真实判定上，不另抄一份规则。
"""

from __future__ import annotations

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
LUNATIC = 38
HERMIT = 174
WUDAO = 118
MARIONETTE = 93
DEMON = 21


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def strip_comments(text: str) -> str:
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


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return strip_comments(load_script()[opening + 1:closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start():match.end()]
        inner = signature[signature.index("(") + 1:signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class HermitButtonHarness:
    """把面板判定与「发放给所有隐士」接进 galaxy_lite。"""

    def __init__(self, board: int = 1, roles: tuple[int, ...] = (0, 3, LUNATIC, HERMIT)) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_board": board,
            "g_boardRole": Array(151 * 256, "g_boardRole"),
            "g_boardRoleN": Array(151, "g_boardRoleN"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_bluffPick": Array(4, "g_bluffPick"),
        }
        for index, role in enumerate(roles):
            self.scope["g_boardRole"].set((board * 256) + index, role)
        self.scope["g_boardRoleN"].set(board, len(roles))
        for slot in range(3):
            self.scope["g_bluffPick"].set(slot, 10 + slot)

        self.true_roles: dict[int, int] = {}
        self.given: list[tuple] = []
        self.notices: list[str] = []
        self.pm: list[str] = []
        self.pick_ready = True

        self.funcs = {
            "BOTC_BoardValid": lambda b: 1 <= b <= 150,
            "BOTC_BoardHasRole": self._real("BOTC_BoardHasRole"),
            "BOTC_BluffHermitBtnOn": self._real("BOTC_BluffHermitBtnOn"),
            "BOTC_BluffSendToAllHermits": self._real("BOTC_BluffSendToAllHermits"),
            "BOTC_SeatTrueRole": lambda q: self.true_roles.get(q, -1),
            "BOTC_BluffPickReady": lambda: self.pick_ready,
            "BOTC_BluffGiveTo": self.give_to,
            "BOTC_Notice": lambda p, s: self.notices.append(s),
            "BOTC_NoticeBox": lambda p, s: self.notices.append(s),
            "BOTC_PmStore": lambda p, s: self.pm.append(s),
            "IntToString": lambda n: str(n),
        }

    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

        return wrapper

    def give_to(self, q, r1, r2, r3):
        self.given.append((q, r1, r2, r3))

    def seat(self, q: int, true_role: int) -> "HermitButtonHarness":
        self.scope["g_seatOn"].set(q, True)
        self.true_roles[q] = true_role
        return self


class HermitButtonVisibleTests(unittest.TestCase):
    """显示条件：疯子与隐士同剧本 + 隐士在场。"""

    def test_visible_with_both_roles_and_hermit_in_play(self) -> None:
        h = HermitButtonHarness(board=1, roles=(0, 3, LUNATIC, HERMIT))
        h.seat(4, 0).seat(7, HERMIT)
        self.assertTrue(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_hidden_without_lunatic_in_script(self) -> None:
        h = HermitButtonHarness(board=1, roles=(0, 3, HERMIT))
        h.seat(7, HERMIT)
        self.assertFalse(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_hidden_without_hermit_in_script(self) -> None:
        h = HermitButtonHarness(board=1, roles=(0, 3, LUNATIC))
        h.seat(4, LUNATIC)
        self.assertFalse(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_hidden_when_no_hermit_is_seated(self) -> None:
        h = HermitButtonHarness(board=1, roles=(0, 3, LUNATIC, HERMIT))
        h.seat(4, LUNATIC)
        h.seat(8, 0)
        self.assertFalse(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_hidden_when_the_hermit_seat_left(self) -> None:
        h = HermitButtonHarness(board=1, roles=(0, 3, LUNATIC, HERMIT))
        h.seat(4, LUNATIC).seat(7, HERMIT)
        h.scope["g_seatOn"].set(7, False)
        self.assertFalse(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_wudao_believing_hermit_does_not_count(self) -> None:
        # 悟道者（118）的假外来者身份是隐士：桌上的 174 不是真隐士，不能露出这个按钮。
        h = HermitButtonHarness(board=1, roles=(0, 3, LUNATIC, HERMIT))
        h.seat(4, LUNATIC).seat(7, WUDAO)
        self.assertFalse(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_custom_script_board_also_shows(self) -> None:
        h = HermitButtonHarness(board=7, roles=(301, 302, LUNATIC, HERMIT))
        h.seat(4, 301).seat(7, HERMIT)
        self.assertTrue(h.funcs["BOTC_BluffHermitBtnOn"]())

    def test_check_does_not_depend_on_board_number(self) -> None:
        body = function_body("BOTC_BluffHermitBtnOn")
        self.assertNotIn("g_board ", body)
        self.assertNotIn("g_board ==", body)


class HermitSendTargetsTests(unittest.TestCase):
    """发放对象：场上所有真隐士，且走同一套 BOTC_BluffGiveTo。"""

    def build(self) -> HermitButtonHarness:
        h = HermitButtonHarness()
        h.seat(4, HERMIT).seat(7, HERMIT).seat(9, WUDAO).seat(10, MARIONETTE).seat(11, DEMON)
        return h

    def test_sends_same_three_roles_to_every_hermit(self) -> None:
        h = self.build()
        h.funcs["BOTC_BluffSendToAllHermits"]()
        self.assertEqual(
            h.given,
            [(4, 10, 11, 12), (7, 10, 11, 12)],
        )

    def test_fake_hermits_are_not_targets(self) -> None:
        h = self.build()
        h.funcs["BOTC_BluffSendToAllHermits"]()
        self.assertEqual([seat for seat, *_ in h.given], [4, 7])

    def test_empty_pick_is_rejected_first(self) -> None:
        h = self.build()
        h.pick_ready = False
        h.funcs["BOTC_BluffSendToAllHermits"]()
        self.assertEqual(h.given, [])
        self.assertTrue(any("请先选出不在场身份" in s for s in h.notices))

    def test_no_hermit_on_board_reports(self) -> None:
        h = HermitButtonHarness()
        h.seat(4, LUNATIC).seat(11, DEMON)
        h.funcs["BOTC_BluffSendToAllHermits"]()
        self.assertEqual(h.given, [])
        self.assertTrue(any("场上没有隐士" in s for s in h.notices))

    def test_same_helper_as_other_targets(self) -> None:
        body = function_body("BOTC_BluffSendToAllHermits")
        self.assertIn("BOTC_BluffPickReady()", body)
        self.assertIn("BOTC_BluffGiveTo(q, g_bluffPick[0], g_bluffPick[1], g_bluffPick[2]);", body)
        self.assertIn("BOTC_SeatTrueRole(q) != 174", body)
        self.assertIn("g_seatOn[q]", body)


class HermitButtonWiringTests(unittest.TestCase):
    """接线守卫：按钮创建、显示、点击与文案都接到同一个入口。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_target_button_array_has_four_slots(self) -> None:
        self.assertIn("int[4]      g_bluffTgtBtn;", self.text)

    def test_build_creates_the_hermit_button(self) -> None:
        body = function_body("BOTC_BuildBluff")
        self.assertIn('g_bluffTgtBtn[3] = BOTC_NewButton(g_bluffTgtDlg, 280, 36, 40, 194, "所有隐士");', body)
        # 取消按钮顺延到第 5 行，面板高度一起加高，不能把按钮压到框外。
        self.assertIn('g_bluffTgtCancelBtn = BOTC_NewButton(g_bluffTgtDlg, 280, 36, 40, 240, "取消");', body)
        self.assertIn("DialogCreate(360, 306, c_anchorCenter, 0, 0, false);", body)
        self.assertIn("BOTC_FrameSilver(g_bluffTgtDlg, 360, 306);", body)

    def test_open_hides_then_shows_under_guard(self) -> None:
        body = function_body("BOTC_BluffTgtOpen")
        self.assertIn("DialogControlSetVisible(g_bluffTgtBtn[3], PlayerGroupAll(), false);", body)
        guard = body.index("if (BOTC_BluffHermitBtnOn()) {")
        segment = body[guard:body.index("g_bluffTgtCancelBtn", guard)]
        self.assertIn("DialogControlSetVisible(g_bluffTgtBtn[3], PlayerGroupAll(), true);", segment)
        self.assertIn("56 + (n * 46)", segment)

    def test_click_maps_to_the_new_entry(self) -> None:
        body = function_body("BOTC_ClickDo")
        start = body.index("if (c == g_bluffTgtBtn[3]) {")
        segment = body[start:start + 200]
        self.assertIn("BOTC_BluffTgtClose();", segment)
        self.assertIn("BOTC_BluffSendToAllHermits();", segment)

    def test_target_dialog_opens_for_the_hermit_case(self) -> None:
        body = function_body("BOTC_BluffTgtNeed")
        self.assertIn("BOTC_BluffHermitBtnOn()", body)

    def test_prototypes_exist(self) -> None:
        self.assertIn("void   BOTC_BluffSendToAllHermits ();", self.text)
        self.assertIn("bool   BOTC_BluffHermitBtnOn ();", self.text)


class BluffSendButtonTextTests(unittest.TestCase):
    """面板右上角发送文案（2026-12-24）：多角色发放固定文案，单个接收对象才写角色名。"""

    def text_for(self, need: bool, summoner: bool = False) -> str:
        scope: dict = {}
        funcs = {
            "BOTC_BluffTgtNeed": lambda: need,
            "BOTC_BluffSummonerMode": lambda: summoner,
        }
        return run_function_body(function_body("BOTC_BluffSendBtnText"), scope, funcs)

    def test_multiple_targets_use_the_fixed_title(self) -> None:
        self.assertEqual(self.text_for(True, False), "打开发送不在场角色面板")
        self.assertEqual(self.text_for(True, True), "打开发送不在场角色面板")

    def test_single_demon_target_keeps_the_role_name(self) -> None:
        self.assertEqual(self.text_for(False, False), "发送给所有恶魔")

    def test_single_summoner_target_keeps_the_role_name(self) -> None:
        self.assertEqual(self.text_for(False, True), "发送给召唤师")

    def test_text_never_joins_roles_into_a_list(self) -> None:
        body = function_body("BOTC_BluffSendBtnText")
        # 不能再把多个接收对象拼成一长串（会被按钮截成省略号）。
        self.assertNotIn("、所有爪牙", body)
        self.assertNotIn("、所有疯子", body)
        self.assertNotIn("、所有隐士", body)
        self.assertIn("BOTC_BluffTgtNeed()", body)

    def test_button_is_wide_enough_for_the_fixed_title(self) -> None:
        build = function_body("BOTC_BuildBluff")
        self.assertIn(
            'g_bluffSendAllBtn = BOTC_NewButton(g_bluffDlg, 240, 26, 147, 2, "发送给所有恶魔");',
            build,
        )


class BluffSendToDemonsCognitionTests(unittest.TestCase):
    """「所有恶魔」只收真身恶魔（2026-12-24）。

    用户口径：隐士（174）通过疯子认知「以为自己是恶魔」只是认知覆盖，
    不能和真恶魔同列收同一批不在场身份（他另有「所有隐士」这一路）。
    """

    TEAM_OF = {0: 0, 14: 1, 33: 1, 38: 1, 118: 0, 174: 1, 93: 2, 21: 3, 111: 3}

    def run_send(self, true_roles: dict[int, int], shown: dict[int, int]):
        scope: dict = {
            "g_teller": TELLER,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_bluffPick": Array(4, "g_bluffPick"),
        }
        for seat in range(2, 14):
            scope["g_seatOn"].set(seat, seat in true_roles)
        for seat, role in shown.items():
            scope["g_mark"].set((TELLER * 14) + seat, role + 1)
        for slot in range(3):
            scope["g_bluffPick"].set(slot, 10 + slot)
        given: list[tuple] = []
        funcs = {
            "BOTC_BluffSummonerMode": lambda: False,
            "BOTC_AtheistOn": lambda: False,
            "BOTC_RoleCogSeenInPlay": lambda role: False,
            "BOTC_RoleInPlay": lambda role: False,
            "BOTC_BluffPickReady": lambda: True,
            "BOTC_BluffGiveTo": lambda *args: given.append(args),
            "BOTC_RoleIdValid": lambda role: 0 <= role <= 1000,
            "BOTC_RoleTeam": lambda role: self.TEAM_OF.get(role, -1),
            "BOTC_SeatTrueRole": lambda seat: true_roles.get(seat, -1),
            "BOTC_Notice": lambda *args: None,
            "BOTC_NoticeBox": lambda *args: None,
            "BOTC_PmStore": lambda *args: None,
            "IntToString": lambda value: str(value),
        }
        run_function_body(function_body("BOTC_BluffSendToDemons"), scope, funcs)
        return [call[0] for call in given]

    def test_hermit_with_demon_cognition_is_not_a_demon_recipient(self) -> None:
        seats = self.run_send(
            {4: HERMIT, 9: DEMON},
            {4: DEMON, 9: DEMON},        # 隐士魔典上写着恶魔，真身仍是 174
        )
        self.assertEqual(seats, [9])

    def test_real_demon_and_lunatic_mixed(self) -> None:
        seats = self.run_send(
            {4: LUNATIC, 9: DEMON},
            {4: DEMON, 9: DEMON},
        )
        self.assertEqual(seats, [9])

    def test_team_check_reads_true_role_not_grim_mark(self) -> None:
        body = function_body("BOTC_BluffSendToDemons")
        self.assertIn("r = BOTC_SeatTrueRole(q);", body)
        self.assertNotIn("r = g_mark[(g_teller * 14) + q] - 1;", body)


if __name__ == "__main__":
    unittest.main()
