"""声称 / 猜测单入口 + 板 18 手动声明回归（2026-12-26）。

用户口径：
    · 魔典上只保留一个【声称/猜测】按钮、一个面板；删掉独立的【死后声称】按钮与面板；
    · 原先只允许死后使用的条目（月之子 / 呆瓜 / 带保留能力的精神病患者 / 猜落难 / 想要死亡）
      并入同一个面板，按公开生死状态决定这一次显示哪些条目；
    · 生死状态只在点击条目时做放行判定（BOTC_DeathClaimEntryOK），不按生死切换整套面板；
    · 板 18（毕业考试）沿用同一套控件：选中身份后只发一条公开声明（BOTC_ClaimManualDeclare），
      不进入点头像 / 判定 / 输入弹窗。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite），
控件排布与接线用源码结构断言。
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
RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)

DECLARE_BTN = 101


def function_span(name: str) -> tuple[int, int]:
    for match in FUNCTION_DEF.finditer(CLEAN):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(CLEAN, opening)
        if closing < 0:
            raise AssertionError(f"{name} 括号不匹配")
        return opening + 1, closing
    raise AssertionError(f"找不到函数 {name}")


def body(name: str) -> str:
    start, end = function_span(name)
    return RAW[start:end]


def executable_body(name: str) -> str:
    """函数体去掉注释但保留字符串，交给 galaxy_lite 解析执行。"""
    text = body(name)
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            out.append(ch)
            i += 1
            while i < len(text):
                cur = text[i]
                out.append(cur)
                if cur == "\\" and i + 1 < len(text):
                    out.append(text[i + 1])
                    i += 2
                    continue
                i += 1
                if cur == '"':
                    break
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            newline = text.find("\n", i)
            if newline < 0:
                break
            out.append("\n")
            i = newline + 1
            continue
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
            closing = text.find("*/", i + 2)
            i = len(text) if closing < 0 else closing + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def run_body(name: str, scope: dict, funcs: dict, params=None, args=()):
    return run_function_body(executable_body(name), scope, funcs, params, args)


class DeclareRenderSingleButtonTests(unittest.TestCase):
    """魔典上只有一个【声称/猜测】按钮；存活与公开死亡都显示同一个句柄。"""

    def render(self, who: dict[int, int]) -> dict:
        visible: dict[tuple[int, int], bool] = {}

        def set_visible(handle: int, group: int, show: bool) -> None:
            visible[(handle, group)] = bool(show)

        scope = {
            "g_started": True,
            "g_isNight": False,
            "g_fidStage": 0,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_who": Array(14, "g_who"),
            "g_declareBtn": DECLARE_BTN,
        }
        for seat, player in who.items():
            if seat >= 2:
                scope["g_seatOn"].set(seat, True)
            scope["g_who"].set(seat, player)
        funcs = {
            "BOTC_WinAdminRender": lambda: None,
            "BOTC_SeatGroup": lambda seat: who.get(seat, 0),
            "BOTC_DeclareBusyMode": lambda player: 0,
            "PlayerGroupAll": lambda: 0,
            "DialogControlSetVisible": set_visible,
            "libNtve_gf_SetDialogItemText": lambda ctl, text, grp: None,
            "StringToText": lambda text: text,
        }
        run_body("BOTC_DeclareRender", scope, funcs)
        return visible

    def test_alive_and_public_dead_use_the_same_button(self) -> None:
        visible = self.render({2: 2, 5: 5})
        for player in (2, 5):
            self.assertTrue(visible.get((DECLARE_BTN, player)), player)

    def test_one_group_per_player_even_with_duplicate_seat_map(self) -> None:
        # 座位 3 与座位 5 指向同一个物理玩家 7：仍然只设置同一个句柄。
        visible = self.render({2: 7, 3: 7, 5: 7})
        self.assertTrue(visible.get((DECLARE_BTN, 7)))

    def test_render_does_not_branch_on_death_state(self) -> None:
        text = body("BOTC_DeclareRender")
        self.assertIn("g_declareBtn", text)
        self.assertNotIn("g_dclaimBtn", text)
        self.assertNotIn("BOTC_PublicDead", text, "按钮显隐不再随生死整体切换")


class DeathClaimEntryGateTests(unittest.TestCase):
    """死后专属条目：点击时先看公开生死，未公开死亡给提示且不放行。"""

    def gate(self, public_dead: bool, seat_dead: bool):
        notices: list[str] = []
        scope = {}
        funcs = {
            "BOTC_PosOf": lambda p: p,
            "BOTC_PublicDead": lambda q: public_dead,
            "BOTC_SeatDead": lambda q: seat_dead,
            "BOTC_NoticeSub": lambda p, text: notices.append(text),
        }
        ok = run_body("BOTC_DeathClaimEntryOK", scope, funcs, ["p"], [5])
        return ok, notices

    def test_public_dead_passes_without_notice(self) -> None:
        ok, notices = self.gate(True, True)
        self.assertTrue(ok)
        self.assertEqual(notices, [])

    def test_true_dead_but_not_announced_is_blocked_with_notice(self) -> None:
        ok, notices = self.gate(False, True)
        self.assertFalse(ok, "未公开宣布死亡不能放行死后声称")
        self.assertEqual(len(notices), 1)
        self.assertIn("还没有被公开宣布", notices[0])

    def test_alive_is_blocked_with_notice(self) -> None:
        ok, notices = self.gate(False, False)
        self.assertFalse(ok)
        self.assertEqual(len(notices), 1)
        self.assertIn("你还活着", notices[0])


class MergedDeathClaimPanelTests(unittest.TestCase):
    """死亡条目并入同一个声称面板：同一套固定槽，不再有独立面板 / 独立按钮。"""

    def test_no_separate_death_claim_surface(self) -> None:
        for name in (
            "g_dclaimBtn",
            "g_dcSlotBtn",
            "g_dcSlotIcon",
            "g_dcSlotName",
            "g_dcSlotRole",
            "BOTC_DClaimOpen",
            "BOTC_DClaimClick",
            "BOTC_DClaimSlot",
            "BOTC_DClaimRowClick",
            "BOTC_DClaimRowHide",
            "BOTC_BuildDClaimRow",
        ):
            with self.subTest(name=name):
                self.assertNotIn(name, RAW, "独立的死亡声称入口 / 面板必须删除")

    def test_death_entries_are_inside_the_same_panel_behind_public_dead_gate(self) -> None:
        text = body("BOTC_DeclareOpen")
        gate = text.index("if (BOTC_PublicDead(BOTC_PosOf(p))) {")
        for role, slot in ((169, 50), (36, 57), (63, 58), (84, 61), (82, 60)):
            with self.subTest(role=role):
                self.assertIn(f"BOTC_DeclareSlot(p, {slot}, {role},", text[gate:])
        self.assertIn("已公开宣布死亡 · ", text[gate:])
        self.assertLess(gate, text.index("BOTC_CClaimRender(p)"), "死后分支要先返回，不渲染存活入口")

    def test_alive_panel_keeps_original_entries(self) -> None:
        text = body("BOTC_DeclareOpen")
        gate = text.index("if (BOTC_PublicDead(BOTC_PosOf(p))) {")
        alive = text[text.index("// 固定入口、**按角色号从左往右**排：", gate):]
        for role in (10, 28, 58, 82, 84, 95, 99, 106, 141, 149):
            with self.subTest(role=role):
                self.assertIn(f"BOTC_DeclareSlot(p, ", alive)
                self.assertIn(f", {role}, k,", alive)
        for role in (152, 109):
            with self.subTest(role=role):
                self.assertIn(f", {role}, q,", alive)
        # 死后专属条目不能出现在存活分支里。
        self.assertNotIn(", 36, k,", alive)
        self.assertNotIn(", 63, k,", alive)
        self.assertIn('"声称一个身份（内置 " + IntToString(cc) + " 项 / 自定义 " + IntToString(cn) + " 项）"', alive)

    def test_click_gate_runs_before_death_claim_flow(self) -> None:
        text = body("BOTC_PickChoose")
        gate = text.index("if (BOTC_IsDeathClaimRole(idx)) {")
        check = text.index("BOTC_DeathClaimEntryOK(ob)", gate)
        self.assertLess(check, text.index("g_moonClaimed[", gate), "公开生死判定先于任何声称状态")
        self.assertIn("return;", text[check:check + 200])
        self.assertIn("BOTC_CanDeathClaimRole(84, BOTC_PosOf(ob))", text)

    def test_declare_click_opens_panel_for_public_dead(self) -> None:
        scope = {
            "g_blockPick": Array(14, "g_blockPick"),
            "g_kickMode": 0,
            "g_declarePick": Array(14, "g_declarePick"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_psyDeclare": Array(14, "g_psyDeclare"),
            "g_psyRedoFrom": Array(14, "g_psyRedoFrom"),
            "g_psyRedoMust": Array(14, "g_psyRedoMust"),
            "g_moonDeclare": Array(14, "g_moonDeclare"),
            "g_klutzDeclare": Array(14, "g_klutzDeclare"),
            "g_alcChoice": Array(14, "g_alcChoice"),
            "g_alcPick": Array(14, "g_alcPick"),
            "g_alcRolePick": Array(14, "g_alcRolePick"),
            "g_alsaOpen": Array(14, "g_alsaOpen"),
            "g_damselPick": Array(14, "g_damselPick"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_psyLockDay": Array(14, "g_psyLockDay"),
            "g_gossipDlg": 1,
            "g_juggDlg": 2,
            "g_pickDlg": 3,
            "g_started": True,
            "g_isNight": False,
            "g_dayNum": 2,
            "g_fidStage": 0,
        }
        opened: list = []
        notices: list = []
        funcs = {
            "BOTC_PublicDead": lambda q: True,
            "BOTC_PosOf": lambda p: p,
            "DialogIsVisible": lambda dlg, p: False,
            "BOTC_DeclareOpen": lambda p: opened.append(p),
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_DeclareClick", scope, funcs, ["p"], [5])
        self.assertEqual(opened, [5], "已公开宣布死亡的玩家点同一个按钮也要打开面板")
        self.assertEqual(notices, [])

    def test_panel_is_not_switched_by_death_state(self) -> None:
        self.assertNotIn("g_dclaimBtn", body("BOTC_DeclareOpen"))
        self.assertNotIn("g_dclaimBtn", body("BOTC_DeclareClick"))
        self.assertNotIn("BOTC_DClaimOpen", body("BOTC_DeclareClick"))


class ManualClaimDeclareTests(unittest.TestCase):
    """板 18：选中身份 = 一条公开声明，没有任何自动判定 / 弹窗 / 状态写入。"""

    def claim_scope(self) -> dict:
        return {
            "g_teller": 1,
            "g_declarePick": Array(14, "g_declarePick"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_pickMode": Array(14, "g_pickMode"),
            "g_roleName": Array(1001, "g_roleName"),
            "c_roleIdMax": 1000,
        }

    def claim_funcs(self, pub: list, pms: list, forbidden: list) -> dict:
        def no(_a=None, _b=None, _c=None, _d=None):
            forbidden.append((_a, _b))

        funcs = {
            "BOTC_PosOf": lambda p: p,
            "BOTC_NameStr": lambda seat: f"座位{seat}",
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_PmStore": lambda p, text: pms.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_NoticeSub": lambda p, text: forbidden.append(("notice", text)),
            "DialogSetVisible": no,
            "BOTC_GossipOpen": no,
            "BOTC_JugglerOpen": no,
            "BOTC_CultStart": no,
            "BOTC_ManInfoOpen": no,
            "BOTC_DWOpenSelf": no,
            "BOTC_DamselClick": no,
            "BOTC_SetSeatRole": no,
            "DialogControlSetVisible": lambda ctl, grp, show: no(ctl, grp),
        }
        return funcs

    def test_live_claim_only_announces(self) -> None:
        scope = self.claim_scope()
        scope["g_roleName"].set(28, "造谣者")
        pub: list = []
        pms: list = []
        forbidden: list = []
        run_body("BOTC_ClaimManualDeclare", scope, self.claim_funcs(pub, pms, forbidden), ["p", "r"], [5, 28])
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("公开声称自己是【造谣者】", pub[0])
        self.assertEqual(len(pms), 1, pms)
        self.assertIn("手动", pms[0])
        self.assertEqual(forbidden, [], "板 18 不能弹面板 / 写状态 / 自动结算")
        self.assertFalse(scope["g_declarePick"].get(5), "不进入点头像阶段")

    def test_dead_claim_only_announces(self) -> None:
        scope = self.claim_scope()
        scope["g_roleName"].set(36, "月之子")
        pub: list = []
        pms: list = []
        forbidden: list = []
        run_body("BOTC_ClaimManualDeclare", scope, self.claim_funcs(pub, pms, forbidden), ["p", "r"], [6, 36])
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("月之子", pub[0])
        self.assertIn("手动", pms[0])
        self.assertEqual(forbidden, [])

    def test_guess_entries_use_guess_wording(self) -> None:
        for role, label in ((82, "猜落难"), (152, "猜书生"), (109, "猜醉酒")):
            with self.subTest(role=role):
                scope = self.claim_scope()
                scope["g_roleName"].set(role, label)
                pub: list = []
                pms: list = []
                run_body(
                    "BOTC_ClaimManualDeclare",
                    scope,
                    self.claim_funcs(pub, pms, []),
                    ["p", "r"],
                    [5, role],
                )
                self.assertIn("公开猜测【" + label + "】", pub[0])
                self.assertNotIn("公开声称自己是【", pub[0])

    def test_unknown_role_is_rejected(self) -> None:
        scope = self.claim_scope()
        scope["g_roleName"].data[3] = ""
        pub: list = []
        pms: list = []
        notices: list = []
        funcs = self.claim_funcs(pub, pms, [])
        funcs["BOTC_NoticeSub"] = lambda p, text: notices.append(text)
        run_body("BOTC_ClaimManualDeclare", scope, funcs, ["p", "r"], [5, 3])
        self.assertEqual(pub, [])
        self.assertTrue(notices, "空格身份要给出提示")

    def test_mode3_gate_runs_before_any_automation(self) -> None:
        text = body("BOTC_PickChoose")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertIn("BOTC_ClaimManualDeclare(", text[gate:gate + 200])
        self.assertIn("return;", text[gate:gate + 200])
        for marker in (
            "if (idx == 169) {",
            "if (idx == 181) {",
            "BOTC_VizierClaim(ob)",
            "BOTC_GossipOpen(ob)",
            "BOTC_JugglerOpen(ob)",
            "BOTC_IsDeathClaimRole(idx)",
            "BOTC_DamselClick(ob)",
            "BOTC_SetSeatRole(ob, g_pickWho[ob], idx);",
        ):
            self.assertLess(gate, text.index(marker), marker)


class OtherBoardsUnaffectedTests(unittest.TestCase):
    """其它剧本的声称自动化不受影响。"""

    def test_manual_declare_is_only_reached_from_the_guard(self) -> None:
        text = body("BOTC_PickChoose")
        self.assertEqual(text.count("BOTC_ClaimManualDeclare("), 1)
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, text.index("BOTC_ClaimManualDeclare("))

    def test_dead_claim_entries_keep_original_mode3_flow(self) -> None:
        text = body("BOTC_PickChoose")
        gate = text.index("if (BOTC_IsDeathClaimRole(idx)) {")
        self.assertIn("g_moonDeclare[ob] = true;", text[gate:])
        self.assertIn("g_klutzDeclare[ob] = true;", text[gate:])
        self.assertIn("BOTC_DeclareRender();", text[gate:])

    def test_board_18_gate_still_runs_before_death_claim_gate(self) -> None:
        # 板 18 的弹窗 / 手动声明口径在 upstream，不能被死后条目的公开生死闸门提前拦掉。
        text = body("BOTC_PickChoose")
        self.assertLess(
            text.index("if (BOTC_BoardManualOnly()) {"),
            text.index("if (BOTC_IsDeathClaimRole(idx)) {"),
        )

    def test_live_claim_slots_still_backed_by_pick_snapshot(self) -> None:
        text = body("BOTC_DeclareSlot")
        self.assertIn("g_pickSlotRole[(p * 64) + slot] = role;", text)


if __name__ == "__main__":
    unittest.main()
