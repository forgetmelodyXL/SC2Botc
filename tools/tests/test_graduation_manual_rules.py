"""《毕业考试》（板 18）手动模式五条规则回归（2026-12-23）。

用户口径（只对板 18 生效，其它剧本行为不变）：
    ① 自动唤醒与手动唤醒按钮都禁用，两条提醒都让说书人改用【发起私聊】；
    ② 所有角色死亡触发能力与白天声称的**自动化**都关掉（不弹判定 / 输入面板、不自动结算）；
       声称入口本身保留（2026-12-25 放开，2026-12-26 改为与其它剧本同流程）：
       存活与死后都能点开面板、选身份与座位、正常公聊声称，只有自动判定被跳过；
       死亡触发能力自 2026-12-25 起连说书人私聊提醒也不发（全静默、仍由说书人手动结算）；
    ③ 锁定自动胜负结算，胜负必须由说书人手动宣布；
    ④ 点说书人座位只提示「无法使用技能」，不允许用该座位发动技能；
    ⑤ 夜间发到私聊频道的夜序提醒不再发给说书人。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
无法整体解释的大函数（夜序清单）用"闸门必须排在自动化调用之前"的结构断言。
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

BOARD = 18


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


class ManualSwitchTests(unittest.TestCase):
    def test_switch_is_board_18_only(self) -> None:
        start, end = function_span("BOTC_BoardManualOnly")
        for board in (18,):
            got = run_function_body(CLEAN[start:end], {"g_board": board}, {})
            self.assertTrue(got, board)
        for board in (0, 1, 7, 17, 19, 20, 21, 101):
            got = run_function_body(CLEAN[start:end], {"g_board": board}, {})
            self.assertFalse(got, board)

    def test_manual_wake_only_delegates_to_shared_switch(self) -> None:
        text = body("BOTC_BoardManualWakeOnly")
        self.assertIn("BOTC_BoardManualOnly()", text)
        self.assertNotIn("g_board == 18", text)

    def test_notice_helper_dedupes_same_trigger(self) -> None:
        scope = {"g_teller": 1, "g_manualHint": Array(196, "g_manualHint")}
        sent: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_PmStore": lambda p, text: sent.append((p, text)),
        }
        for _ in range(3):
            run_body("BOTC_BoardManualNotice", scope, funcs, ["seat", "kind", "what"], [5, 9, "玩家 点了【声称/猜测】"])
        self.assertEqual(len(sent), 1, sent)
        self.assertEqual(sent[0][0], 1)
        self.assertIn("【毕业考试】", sent[0][1])
        self.assertIn("手动结算", sent[0][1])
        # 换一个类别 = 另一条提醒
        run_body("BOTC_BoardManualNotice", scope, funcs, ["seat", "kind", "what"], [5, 10, "玩家 点了【死后声称】"])
        self.assertEqual(len(sent), 2, sent)

    def test_notice_helper_silent_on_other_boards(self) -> None:
        scope = {"g_teller": 1, "g_manualHint": Array(196, "g_manualHint")}
        sent: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_PmStore": lambda p, text: sent.append((p, text)),
        }
        run_body("BOTC_BoardManualNotice", scope, funcs, ["seat", "kind", "what"], [5, 1, "测试"])
        self.assertEqual(sent, [])


class WakeRuleTests(unittest.TestCase):
    """① 两条唤醒按钮都拒绝，并让说书人改用【发起私聊】。"""

    def wake_scope(self) -> dict:
        return {
            "g_teller": 1,
            "g_awake": Array(14, "g_awake"),
            "g_manualWakeSeat": 0,
            "g_wakeMode": False,
            "g_wakeChoiceSeat": 0,
            "g_wakeChoiceDlg": 0,
            "g_isNight": True,
        }

    def test_auto_wake_button_points_to_private_chat(self) -> None:
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_WakeBtnPress", self.wake_scope(), funcs)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("不自动唤醒", notices[0])
        self.assertIn("【发起私聊】", notices[0])

    def test_manual_wake_toggle_rejected_on_board_18(self) -> None:
        scope = self.wake_scope()
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_WakeRender": lambda: self.fail("板 18 不该重画唤醒按钮"),
        }
        run_body("BOTC_WakeManualToggle", scope, funcs)
        self.assertFalse(scope["g_wakeMode"], "板 18 不能进入手动唤醒模式")
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("不提供唤醒按钮", notices[0])
        self.assertIn("【发起私聊】", notices[0])

    def test_manual_wake_pick_rejected_on_board_18(self) -> None:
        scope = self.wake_scope()
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_WakeManualPick", scope, funcs, ["q"], [5])
        self.assertFalse(scope["g_awake"].get(5), "板 18 不写唤醒状态")
        self.assertIn("【发起私聊】", notices[0])

    def test_wake_manual_at_does_not_wake(self) -> None:
        scope = self.wake_scope()
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_WakeManualAt", scope, funcs, ["q"], [5])
        self.assertFalse(scope["g_awake"].get(5))
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("【发起私聊】", notices[0])

    def test_wake_apply_still_refuses_manual_wake_on_board_18(self) -> None:
        scope = {
            "g_teller": 1,
            "g_awake": Array(14, "g_awake"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(196, "g_mark"),
            "g_wakeBackSeat": 0,
            "g_twinInfoActive": 0,
        }
        scope["g_seatOn"].set(5, True)
        notices: list = []
        funcs = {
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_TestSoloOn": lambda: False,
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_WakeApply", scope, funcs, ["q", "manual"], [5, True])
        self.assertFalse(scope["g_awake"].get(5), "板 18 不建立唤醒状态")
        self.assertIn("【发起私聊】", notices[0])

    def test_night_order_hint_not_sent_on_board_18(self) -> None:
        text = body("BOTC_WakeListHint")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, text.index("BOTC_WakeHintSend("))
        self.assertLess(gate, text.index('s = "【唤醒】"'))
        self.assertIn("return;", text[gate:text.index("BOTC_WakeHintSend(")])
        # 非唤醒节点的夜序提示同属夜序提醒，本板也要停发
        nodes = body("BOTC_WakeHintNonWakeNodes")
        node_gate = nodes.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(node_gate, nodes.index("BOTC_WakeHintSend("))

    def test_other_boards_keep_original_wake_path(self) -> None:
        scope = self.wake_scope()
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_LegionPendBlock": lambda: False,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_WakeRender": lambda: None,
        }
        run_body("BOTC_WakeManualToggle", scope, funcs)
        self.assertTrue(scope["g_wakeMode"], "其它剧本照常进入手动唤醒模式")
        self.assertIn("手动唤醒", notices[0])

        auto: list = []
        run_body(
            "BOTC_WakeBtnPress",
            self.wake_scope(),
            {
                "BOTC_BoardManualOnly": lambda: False,
                "BOTC_AutoWakeNext": lambda: auto.append(1),
            },
        )
        self.assertEqual(auto, [1], "其它剧本的【唤醒下一个】照常推进自动唤醒")


class DeathTriggerRuleTests(unittest.TestCase):
    """② 死亡触发能力：板 18 全静默且仍手动；其它剧本照常自动处理。"""

    CASES = [
        ("BOTC_DeathChoiceStart", ["q", "role", "srcRole", "cog"], [5, 36, -1, False]),
        ("BOTC_SweetDeath", ["q"], [5]),
        ("BOTC_BarberDeath", ["q"], [5]),
        ("BOTC_HatDeath", ["q"], [5]),
        ("BOTC_SageOpen", ["q", "viaLevi"], [5, False]),
        ("BOTC_FarmerOpen", ["seat", "viaLevi"], [5, False]),
        ("BOTC_BansheeAnnounce", ["q"], [5]),
        ("BOTC_PlagueDoctorDeath", ["q"], [5]),
        ("BOTC_PoppyDeathMark", ["q"], [5]),
    ]

    def test_board_18_death_trigger_is_silent(self) -> None:
        # 2026-12-25：板 18 不再逐条播「【毕业考试】… 的死亡触发能力…」，也不再发任何别的播报。
        for name, params, args in self.CASES:
            with self.subTest(func=name):
                calls: list = []
                scope = {"g_manualHint": Array(196, "g_manualHint")}
                # 只留静默断言需要的函数：闸门没生效时 galaxy_lite 会因缺函数直接报错。
                funcs = {
                    "BOTC_BoardManualOnly": lambda: True,
                    "BOTC_BoardManualNotice": lambda seat, kind, what: calls.append(("hint", what)),
                    "BOTC_PmStore": lambda p, text: calls.append(("pm", text)),
                    "BOTC_Notice": lambda p, text: calls.append(("notice", text)),
                    "BOTC_NoticeKeep": lambda p, text: calls.append(("keep", text)),
                    "BOTC_PubAnnounce": lambda text: calls.append(("pub", text)),
                    "BOTC_RoleNameSafe": lambda r: "月之子",
                    "BOTC_NameStr": lambda q: "玩家",
                }
                run_body(name, scope, funcs, params, args)
                self.assertEqual(calls, [], (name, calls))
                self.assertNotIn("BOTC_BoardManualNotice", body(name), name)

    def test_gate_precedes_automation_calls(self) -> None:
        markers = {
            "BOTC_DeathChoiceStart": "g_dcOn[q] = true;",
            "BOTC_SweetDeath": "BOTC_SkillOpen(1);",
            "BOTC_BarberDeath": "g_barberWait = true;",
            "BOTC_HatDeath": "g_hatParty[q] = true;",
            "BOTC_SageOpen": "BOTC_ManInfoOpenSeats(q,",
            "BOTC_FarmerOpen": "DialogSetVisible(g_farmDlg",
            "BOTC_BansheeAnnounce": "BOTC_PubAnnounce(",
            "BOTC_PlagueDoctorDeath": "BOTC_PlagueDoctorOpenRole();",
            "BOTC_PoppyDeathMark": "g_poppyEvilNight",
        }
        for name, marker in markers.items():
            with self.subTest(func=name):
                text = body(name)
                gate = text.index("if (BOTC_BoardManualOnly()) {")
                self.assertLess(gate, text.index(marker), name)
                # 板 18 闸门里只剩 return，自动化一律不得进入
                self.assertIn("return;", text[gate:text.index(marker)], name)

    def test_other_boards_keep_automation_and_notices(self) -> None:
        # 非 18 剧本：死亡触发照常自动结算，原本的角色播报照旧（不以任何【毕业考试】文案替代）。
        scope = {
            "g_fangSkipSeat": 0,
            "g_sweetSeat": 0,
            "g_sweetPick": False,
            "g_sweetBySt": False,
            "g_skillTitle": Array(14, "g_skillTitle"),
            "g_teller": 1,
        }
        kept: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_SkillOpen": lambda q: kept.append(("skill", q)),
            "libNtve_gf_SetDialogItemText": lambda ctl, text, group: None,
            "StringToText": lambda s: s,
            "PlayerGroupSingle": lambda p: p,
            "BOTC_NoticeKeep": lambda p, text: kept.append(("keep", text)),
            "BOTC_NameStr": lambda q: "玩家",
        }
        run_body("BOTC_SweetDeath", scope, funcs, ["q"], [5])
        self.assertIn(("skill", 1), kept, kept)
        self.assertTrue(any(kind == "keep" and "【心上人】" in text for kind, text in kept), kept)
        self.assertTrue(scope["g_sweetPick"])
        self.assertNotIn("【毕业考试】", str(kept))

    def test_other_boards_still_open_death_choice_panel(self) -> None:
        scope = {
            "g_dcOn": Array(14, "g_dcOn"),
            "g_dcSt": Array(14, "g_dcSt"),
            "g_dcRole": Array(14, "g_dcRole"),
            "g_dcCog": Array(14, "g_dcCog"),
            "g_dcSec": Array(14, "g_dcSec"),
            "g_klutzWaitSeat": 0,
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_who": Array(14, "g_who"),
            "g_grimOn": Array(14, "g_grimOn"),
            "g_grimDlg": 7,
            "g_teller": 1,
        }
        scope["g_seatOn"].set(5, True)
        scope["g_skillPicking"].set(5, True)
        opened: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_DeathChoiceTicks": lambda r: 120,
            "BOTC_DeathChoiceSecText": lambda r: "60 秒",
            "BOTC_SkillOpen": lambda q: opened.append(q),
            "BOTC_PmStore": lambda p, text: None,
            "BOTC_InfoSeat": lambda q, text: None,
            "BOTC_SeatGroup": lambda q: 1,
            "DialogSetVisible": lambda dlg, group, flag: None,
            "BOTC_RoleNameSafe": lambda r: "月之子",
            "BOTC_NameStr": lambda q: "玩家",
        }
        run_body("BOTC_DeathChoiceStart", scope, funcs, ["q", "role", "srcRole", "cog"], [5, 36, -1, False])
        self.assertEqual(opened, [5], "其它剧本照常弹死亡选择面板")
        self.assertTrue(scope["g_dcOn"].get(5))


class DayClaimRuleTests(unittest.TestCase):
    """② 白天声称：入口保留（存活 / 死后都能点），面板与选择照常，只跳过自动判定。"""

    def claim_scope(self) -> dict:
        return {
            "g_blockPick": Array(14, "g_blockPick"),
            "g_kickMode": 0,
            "g_declarePick": Array(14, "g_declarePick"),
            "g_alcChoice": Array(14, "g_alcChoice"),
            "g_alcPick": Array(14, "g_alcPick"),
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
            "g_fidStage": 0,      # 小提琴手比赛未进行（183）
        }

    def test_declare_entry_still_opens_panel_on_board_18(self) -> None:
        opened: list = []
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_PublicDead": lambda q: False,
            "BOTC_PosOf": lambda p: p,
            "DialogIsVisible": lambda dlg, p: False,
            "BOTC_DeclareOpen": lambda p: opened.append(p),
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_DeclareClick", self.claim_scope(), funcs, ["p"], [5])
        self.assertEqual(opened, [5], "板 18 的声称入口不能被关掉")
        self.assertEqual(notices, [])

    def test_death_claim_entry_still_opens_the_same_panel_on_board_18(self) -> None:
        opened: list = []
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_PublicDead": lambda q: True,
            "BOTC_PosOf": lambda p: p,
            "DialogIsVisible": lambda dlg, p: False,
            "BOTC_DeclareOpen": lambda p: opened.append(p),
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_DeclareClick", self.claim_scope(), funcs, ["p"], [5])
        self.assertEqual(opened, [5], "板 18 死后不收回声称入口，仍用同一个【声称/猜测】面板")
        self.assertEqual(notices, [])

    def test_other_boards_open_claim_panel(self) -> None:
        opened: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_PublicDead": lambda q: False,
            "BOTC_PosOf": lambda p: p,
            "DialogIsVisible": lambda dlg, p: False,
            "BOTC_DeclareOpen": lambda p: opened.append(p),
        }
        run_body("BOTC_DeclareClick", self.claim_scope(), funcs, ["p"], [5])
        self.assertEqual(opened, [5], "其它剧本照常打开声称面板")


class WinLockTests(unittest.TestCase):
    """③ 锁定自动胜负：系统结果只提醒，说书人手动宣布照常。"""

    def show_win_scope(self, manual: bool) -> dict:
        return {
            "g_gameOver": False,
            "g_polSeat": 0,
            "g_started": True,
            "g_winLocked": False,
            "g_manualWin": manual,
        }

    def test_auto_result_blocked_on_board_18(self) -> None:
        # 【2026-12-25】本板的 kind 11 逐次提醒已删除：自动结果仍然静默拦下、不封盘，也不再播任何提示；
        #   「胜负必须手动宣布」改由进入剧本时 BOTC_GraduationIntroHints() 与其他两条一起只提醒一次。
        hints: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_BoardManualNotice": lambda seat, kind, what: hints.append((seat, kind, what)),
            "BOTC_WinFinalize": lambda side, a, b: self.fail("板 18 不该自动封盘"),
        }
        run_body("BOTC_ShowWin", self.show_win_scope(False), funcs, ["side", "why1", "why2"], [0, "善良胜", ""])
        self.assertEqual(hints, [], "板 18 不再逐次播 kind 11 提醒")
        self.assertNotIn("BOTC_BoardManualNotice(1, 11", body("BOTC_ShowWin"))

    def test_manual_declaration_not_blocked(self) -> None:
        text = body("BOTC_ShowWin")
        gate = text.index("if (BOTC_BoardManualOnly() && !g_manualWin) {")
        self.assertLess(gate, text.index("BOTC_WinFinalize("))
        self.assertIn("!g_manualWin", text[gate:text.index("BOTC_WinFinalize(")])
        # 说书人手动宣布时 BOTC_WinAdminClick 先置 g_manualWin，再调 BOTC_ShowWin
        admin = body("BOTC_WinAdminClick")
        self.assertLess(admin.index("g_manualWin = true;"), admin.index("BOTC_ShowWin("))

    def test_lock_does_not_use_storyteller_lock_flag(self) -> None:
        # 板 18 的锁定是"自动结算不许过"，不是把 g_winLocked 打开 ——
        # 否则说书人自己的【宣布胜负】也会被同样的锁挡住。
        self.assertNotIn("g_winLocked = true;", body("BOTC_ShowWin"))
        self.assertIn("g_manualWin = true;", body("BOTC_WinAdminClick"))

    def test_other_boards_keep_auto_settlement(self) -> None:
        text = body("BOTC_ShowWin")
        gate = text.index("if (BOTC_BoardManualOnly() && !g_manualWin) {")
        self.assertIn("BOTC_BoardManualOnly()", text[gate:gate + 60])


class TellerSeatRuleTests(unittest.TestCase):
    """④ 点说书人座位 = 无法使用技能。"""

    def test_teller_seat_click_rejected(self) -> None:
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_BoardManualNotice": lambda seat, kind, what: None,
            "BOTC_SpecClose": lambda: self.fail("板 18 不该打开使用技能面板"),
        }
        scope = {"g_teller": 1, "g_started": True, "g_isNight": True, "g_pickMode": Array(14, "g_pickMode")}
        run_body("BOTC_TellerCastOpen", scope, funcs)
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("无法使用技能", notices[0])
        self.assertEqual(scope["g_pickMode"].get(1), 0, "不能进入使用技能选角模式")

    def test_teller_cast_role_rejected(self) -> None:
        notices: list = []
        funcs = {
            "BOTC_BoardManualOnly": lambda: True,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_WakeApply": lambda q, manual: self.fail("板 18 不该给说书人座位赋予能力"),
        }
        scope = {"g_teller": 1, "g_awake": Array(14, "g_awake")}
        run_body("BOTC_TellerCastRole", scope, funcs, ["r"], [10])
        self.assertIn("无法使用技能", notices[0])

    def test_gate_precedes_skill_panel(self) -> None:
        text = body("BOTC_TellerCastOpen")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertLess(gate, text.index("g_pickMode[g_teller] = 52;"))
        self.assertLess(gate, text.index("DialogSetVisible(g_pickDlg"))


class RandomDealRuleTests(unittest.TestCase):
    """⑥ 板 18 不提供随机配板，只保留逐个角色手动分配。"""

    def test_random_deal_entry_blocked(self) -> None:
        text = body("BOTC_Deal")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertIn("不提供随机配板", text[gate:gate + 400])
        self.assertIn("【手动配板】", text[gate:gate + 400])
        self.assertLess(gate, text.index("BOTC_ResetGameVars();"))
        self.assertLess(gate, text.index("BOTC_CancelDeal()"))

    def test_panel_random_button_blocked(self) -> None:
        text = body("BOTC_RsRandom")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertIn("不提供随机配板", text[gate:gate + 400])
        self.assertLess(gate, text.index("BOTC_PmDealClear(g_teller);"))
        self.assertLess(gate, text.index("g_rsKazOut = -1;"))

    def test_manual_role_toggle_still_works(self) -> None:
        # 手动分配通路：点角色打勾（BOTC_RsToggle）必须照常可用，不能被板 18 闸门波及。
        self.assertNotIn("BOTC_BoardManualOnly", body("BOTC_RsToggle"))
        scope = {
            "g_teller": 1,
            "g_gridN": 24,
            "g_gridSlot": Array(24, "g_gridSlot"),
            "g_rsPick": Array(1001, "g_rsPick"),
        }
        scope["g_gridSlot"].set(3, 62)          # 理发师
        rendered: list = []
        funcs = {
            "BOTC_RsLayout": lambda: None,
            "BOTC_RsSelectableRole": lambda r: True,
            "BOTC_ActorJinxPickConflict": lambda r: False,
            "BOTC_RoleIsCustom": lambda r: False,
            "BOTC_RsRender": lambda p: rendered.append(p),
        }
        run_body("BOTC_RsToggle", scope, funcs, ["p", "slot"], [1, 3])
        self.assertTrue(scope["g_rsPick"].get(62), "手动打勾必须照常生效")
        self.assertEqual(rendered, [1])

    def test_manual_deal_and_confirm_untouched(self) -> None:
        for name in ("BOTC_RsToggle", "BOTC_RsApply", "BOTC_ConfirmDeal"):
            with self.subTest(func=name):
                self.assertNotIn("BOTC_BoardManualOnly", body(name), name)
        confirm = body("BOTC_ConfirmDeal")
        self.assertIn("g_dealConfirmed = true;", confirm)


class StartCheckRuleTests(unittest.TestCase):
    """⑦ 板 18 取消配板检测（2026-12-27 起检测只作提醒、不再拦截开局）。"""

    def test_start_check_passes_immediately_on_board_18(self) -> None:
        text = body("BOTC_StartCompCheck")
        gate = text.index("if (BOTC_BoardManualOnly()) {")
        self.assertIn('return "";', text[gate:gate + 200])
        # 闸门必须排在板 7 放行、召唤师×恶魔、配比统计之前
        self.assertLess(gate, text.index("if (g_board == 7) {"))
        self.assertLess(gate, text.index("召唤师在场时开局不能有恶魔"))
        self.assertLess(gate, text.index("BOTC_LmStartErr()"))

    def test_summoner_demon_check_kept_for_other_boards(self) -> None:
        self.assertIn("召唤师在场时开局不能有恶魔", RAW)
        self.assertIn("【配板检测】配板提醒（不拦截开局", RAW)

    def test_jinx_blocks_skipped_only_on_board_18(self) -> None:
        text = body("BOTC_StartCompRemind")
        for guard in (
            "if (!BOTC_BoardManualOnly()) {",
            "if (BOTC_RoleInPlay(100) && BOTC_RoleInPlay(101)) {",
            "BOTC_RoleInPlay(101) && (BOTC_RoleInPlay(20)",
            "if (BOTC_RoleInPlay(169) && BOTC_ActorJinxConflict(169, 0)) {",
        ):
            self.assertIn(guard, text, guard)
        self.assertLess(text.index("if (BOTC_RoleInPlay(100) && BOTC_RoleInPlay(101))"),
                        text.index("if (BOTC_RoleInPlay(169) && BOTC_ActorJinxConflict(169, 0))"))
        # 三段互斥已经离开正式开始入口：那边只提醒、不拦
        self.assertNotIn("BOTC_ActorJinxConflict", body("BOTC_GameStart"))
        self.assertEqual(RAW.count("BOTC_StartCompRemind();"), 1)

    def test_missing_role_notice_has_no_random_hint_on_board_18(self) -> None:
        text = body("BOTC_GameStart")
        gate = text.index("if (BOTC_BoardManualOnly()) {\n                BOTC_Notice(g_teller, \"还有座位没发牌，先手动指定身份再开始。\");")
        self.assertLess(gate, text.index("先【随机配板】或手动指定身份再开始"))


class BoardOnlyScopeTests(unittest.TestCase):
    """五条闸门都只认板号，不引入会残留的独立开关。"""

    def test_all_gates_use_the_shared_switch(self) -> None:
        names = [
            "BOTC_WakeBtnPress",
            "BOTC_WakeManualToggle",
            "BOTC_WakeManualPick",
            "BOTC_WakeManualAt",
            "BOTC_WakeApply",
            "BOTC_WakeListHint",
            "BOTC_ShowWin",
            "BOTC_TellerCastOpen",
            "BOTC_TellerCastRole",
            "BOTC_DeathChoiceStart",
            "BOTC_SweetDeath",
            "BOTC_BarberDeath",
            "BOTC_HatDeath",
            "BOTC_SageOpen",
            "BOTC_FarmerOpen",
            "BOTC_BansheeAnnounce",
            "BOTC_PlagueDoctorDeath",
            "BOTC_PoppyDeathMark",
            "BOTC_Deal",
            "BOTC_RsRandom",
            "BOTC_StartCompCheck",
            "BOTC_StartCompRemind",
            "BOTC_GameStart",
            # 2026-12-26：声称入口与面板选择照常，闸门从「选中身份」下移到各入口的自动判定处
            #   （猎手 / 精神病患者 / 月之子 / 呆瓜 / 猜书生 / 猜醉酒 / 落难少女 / 戏法师 /
            #   炼金术士 / 杂耍艺人 / 哥布林 / 异教领袖），用例见 test_graduation_claim_manual.py。
            "BOTC_ClaimManualSkip",
        ]
        for name in names:
            with self.subTest(func=name):
                self.assertIn("BOTC_BoardManualOnly()", body(name), name)

    def test_board_change_and_new_game_reset(self) -> None:
        self.assertIn("g_board = 0;", body("BOTC_GrimInitData"))
        self.assertIn("g_board = b;", body("BOTC_BoardFinish"))
        self.assertIn("g_manualHint[i] = false;", body("BOTC_GrimInitData"))
        self.assertNotIn("g_boardManualOnly", RAW)
        self.assertNotIn("g_manualMode", RAW)


if __name__ == "__main__":
    unittest.main()
