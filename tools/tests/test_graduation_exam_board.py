"""《毕业考试》内置板（18）接入回归（2026-12-23）。

覆盖用户拍板后的验收点：
    · 18 是合法板号，旧 18 不再重映射到 101；
    · 25 个内置角色、镇民 13 / 外来者 4 / 爪牙 4 / 恶魔 4，且与 roles/ 规格阵营一致；
    · 板名 / 玩家 3 星 / 说书人 5 星 / 选板页民间剧本槽位 / 封面资源；
    · 本板禁止自动唤醒（点自动唤醒只提示并拒绝），换板 / 新局靠 g_board 复位；
    · 本板手动唤醒只建立私聊，不弹能力面板、不发信息、不请求目标；
    · 召唤师（150）在场时不会被误判成小怪宝局。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）。
"""

from __future__ import annotations

import json
import re
import struct
import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from asset_guard import read_asset  # noqa: E402
from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
COVER = PROJECT_ROOT / "assets" / "game" / "botc_board_byks.dds"
COVER_SOURCE = PROJECT_ROOT / "assets" / "source" / "board_18_biyekaoshi.png"

BOARD = 18
ROLES = [
    91, 24, 49, 50, 7, 26, 107, 56, 28, 54, 73, 86, 74,   # 镇民 13
    62, 120, 137, 109,                                      # 外来者 4
    67, 75, 150, 99,                                        # 爪牙 4
    112, 44, 68, 69,                                        # 恶魔 4
]
TOWNSFOLK = set(ROLES[:13])
OUTSIDERS = set(ROLES[13:17])
MINIONS = set(ROLES[17:21])
DEMONS = set(ROLES[21:])

RAW = SCRIPT.read_text(encoding="utf-8-sig")
CLEAN = mask_galaxy_comments_and_strings(RAW)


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


class BoardNumberTests(unittest.TestCase):
    def test_board_18_is_valid(self) -> None:
        start, end = function_span("BOTC_BoardValid")
        value = run_function_body(
            CLEAN[start:end],
            {},
            {"BOTC_BoardMax": lambda: 150},
            ["b"],
            [BOARD],
        )
        self.assertTrue(value)
        for b, expected in ((1, True), (150, True), (0, False), (151, False)):
            got = run_function_body(
                CLEAN[start:end], {}, {"BOTC_BoardMax": lambda: 150}, ["b"], [b]
            )
            self.assertEqual(bool(got), expected, b)

    def test_old_18_is_not_remapped(self) -> None:
        start, end = function_span("BOTC_BoardRemapLegacy")
        for b, expected in ((18, 18), (7, 7), (101, 101), (200, 101)):
            got = run_function_body(CLEAN[start:end], {}, {}, ["b"], [b])
            self.assertEqual(got, expected, b)
        self.assertNotIn("b == 18", CLEAN[start:end])

    def test_legacy_add_all_still_skips_only_custom_board(self) -> None:
        text = body("BOTC_BoardLegacyAddAll")
        self.assertIn("if (b == 7)", text)
        self.assertNotIn("b == 18", text)


class BoardContentTests(unittest.TestCase):
    def test_board_roster_is_exact(self) -> None:
        self.assertIn("g_boardRoleN[18] = 25;", RAW)
        found = {
            int(slot): int(role)
            for slot, role in re.findall(
                r"g_boardRole\[\(18 \* 256\) \+ (\d+)\]\s*=\s*(\d+)\s*;", RAW
            )
        }
        self.assertEqual([found[i] for i in range(25)], ROLES)
        self.assertEqual(len(set(ROLES)), 25)

    def test_board_categories_are_13_4_4_4(self) -> None:
        self.assertEqual(len(TOWNSFOLK), 13)
        self.assertEqual(len(OUTSIDERS), 4)
        self.assertEqual(len(MINIONS), 4)
        self.assertEqual(len(DEMONS), 4)
        expected = {}
        expected.update({r: "townsfolk" for r in TOWNSFOLK})
        expected.update({r: "outsider" for r in OUTSIDERS})
        expected.update({r: "minion" for r in MINIONS})
        expected.update({r: "demon" for r in DEMONS})
        for role, team in expected.items():
            specs = list((PROJECT_ROOT / "roles").glob(f"role_{role:03d}_*.json"))
            self.assertEqual(len(specs), 1, role)
            spec = json.loads(specs[0].read_text(encoding="utf-8"))
            self.assertEqual(spec["team"], team, f"{role} {spec['name']}")

    def test_internal_name_is_used_for_puzzlemaster(self) -> None:
        self.assertIn('g_roleName[109] = "解谜大师";', RAW)
        self.assertIsNone(re.search(r'g_roleName\[[^\]]+\] = "解密大师"', RAW))
        self.assertEqual(ROLES[16], 109)

    def test_name_difficulty_and_cover(self) -> None:
        name_body = body("BOTC_BoardName")
        self.assertIn('if (b == 18) {', name_body)
        self.assertIn('return "毕业考试";', name_body)
        self.assertIn("if (b == 18) { return 3; }", body("BOTC_BoardPlayerDiff"))
        self.assertIn("if (b == 18) { return 5; }", body("BOTC_BoardTellerDiff"))
        pic_body = body("BOTC_BoardPic")
        self.assertIn('if (b == 18) {', pic_body)
        self.assertIn('return "botc_board_byks.dds";', pic_body)

    def test_board_is_in_folk_page_slot(self) -> None:
        start, end = function_span("BOTC_BoardAtSlot")
        got = run_function_body(
            CLEAN[start:end], {"g_boardPage": 2}, {}, ["slot"], [9]
        )
        self.assertEqual(got, 18)
        self.assertEqual(
            run_function_body(CLEAN[start:end], {"g_boardPage": 2}, {}, ["slot"], [2]),
            5,
        )


class ManualWakeOnlyTests(unittest.TestCase):
    def test_only_board_18_disables_auto_wake(self) -> None:
        start, end = function_span("BOTC_BoardManualWakeOnly")
        for board, expected in ((18, True), (17, False), (19, False), (7, False), (0, False)):
            got = run_function_body(CLEAN[start:end], {"g_board": board}, {})
            self.assertEqual(bool(got), expected, board)

    def test_auto_wake_button_rejects_with_notice(self) -> None:
        text = body("BOTC_WakeBtnPress")
        manual = text.index("BOTC_WakeManualAt(q);")
        gate = text.index("if (BOTC_BoardManualWakeOnly()) {")
        auto = text.index("BOTC_AutoWakeNext();")
        self.assertLess(manual, gate)
        self.assertLess(gate, auto)
        self.assertIn("本剧本需手动唤醒", text)
        self.assertIn("自动唤醒已禁用", text)
        self.assertIn("请点【手动唤醒】", text)

    def test_setting_resets_on_new_game_and_board_change(self) -> None:
        self.assertIn("g_board = 0;", body("BOTC_GrimInitData"))
        self.assertIn("g_board = b;", body("BOTC_BoardFinish"))
        helper = body("BOTC_BoardManualWakeOnly")
        self.assertIn("g_board == 18", helper)
        # 限制完全由当前板号推导，没有会残留的独立开关。
        self.assertNotIn("g_boardNoAutoWake", RAW)


class ManualWakeChatOnlyTests(unittest.TestCase):
    """18 号板手动唤醒只建私聊：不弹面板、不发信息、不请求目标。"""

    def wake_scope(self) -> dict:
        scope = {
            "g_teller": 1,
            "g_tellCastRole": 0,
            "g_twinInfoActive": 0,
            "g_lunFakeAbil": 0,
            "g_wakeBackSeat": 0,
            "g_wakeCurrentOrd": 0,
            "g_nightCursorOrd": 0,
            "g_awake": Array(14, "g_awake"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(196, "g_mark"),
            "g_wokeTonight": Array(14, "g_wokeTonight"),
            "g_skillT1": Array(14, "g_skillT1"),
            "g_skillT2": Array(14, "g_skillT2"),
            "g_skillT3": Array(14, "g_skillT3"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_lunFakeAct": Array(14, "g_lunFakeAct"),
            "g_philoLostRole": Array(14, "g_philoLostRole"),
            "g_boffinActing": Array(14, "g_boffinActing"),
            "g_grantActing": Array(14, "g_grantActing"),
            "g_bnestActing": Array(14, "g_bnestActing"),
            "g_pedantActing": Array(14, "g_pedantActing"),
            "g_lunPedantActing": Array(14, "g_lunPedantActing"),
        }
        for q in range(2, 14):
            scope["g_seatOn"].set(q, True)
        return scope

    def wake_funcs(self, board_18: bool, custom: bool, calls: list, forbidden: list) -> dict:
        return {
            "BOTC_RoleIsCustom": lambda r: custom,
            "BOTC_TestSoloOn": lambda: False,
            "BOTC_BoardManualWakeOnly": lambda: board_18,
            "BOTC_WraithNoteWake": lambda q: calls.append(("wraith", q)),
            "BOTC_SkillBtnRender": lambda: calls.append(("skill-btn", 0)),
            "BOTC_NoticeKeep": lambda p, text: calls.append(("notice", text)),
            "BOTC_NameStr": lambda q: "玩家",
            "BOTC_SeatRoleStr": lambda q: "角色",
            "BOTC_ActRoleOf": lambda q: 300,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_SkillOpen": lambda q: forbidden.append(("skill-open", q)),
            "BOTC_InfoSeat": lambda q, text: forbidden.append(("info", q)),
            "BOTC_InfoSend": lambda q, text, tag: forbidden.append(("info-send", q)),
            "BOTC_PmStore": lambda p, text: forbidden.append(("pm", p)),
            "BOTC_AskTarget": lambda q: forbidden.append(("target", q)),
            "BOTC_InfoPopupClosePending": lambda: forbidden.append(("info-popup", 0)),
            "BOTC_ManInfoOpen": lambda q, role, extra: forbidden.append(("man-info", q)),
            "BOTC_ManInfoOpenAnswer": lambda q, role, extra, answer: forbidden.append(("man-answer", q)),
            "BOTC_ManInfoOpenSeats": lambda q, title, kind: forbidden.append(("man-seats", q)),
            "BOTC_MiAnswerNum": lambda q, role: forbidden.append(("mi-num", q)) or 0,
            "BOTC_MiAnswerYesNo": lambda q, role: forbidden.append(("mi-yesno", q)) or 0,
            "BOTC_MalfInfoRole": lambda role: forbidden.append(("malf-info", role)) or False,
            "BOTC_MalfAutoOn": lambda: forbidden.append(("malf-auto", 0)) or False,
        }

    def run_wake(self, board_18: bool, custom: bool = False):
        scope = self.wake_scope()
        calls: list = []
        forbidden: list = []
        run_function_body(
            executable_body("BOTC_WakeApply"),
            scope,
            self.wake_funcs(board_18, custom, calls, forbidden),
            ["q", "manual"],
            [5, True],
        )
        return scope, calls, forbidden

    def test_board_18_manual_wake_suppresses_all_automation(self) -> None:
        scope, calls, forbidden = self.run_wake(True)
        self.assertTrue(scope["g_awake"].get(5))
        self.assertEqual(scope["g_wakeCurrentOrd"], 0)
        self.assertTrue(scope["g_wokeTonight"].get(5))
        self.assertEqual(forbidden, [], "18 号板手动唤醒不应开面板 / 发信息 / 请求目标 / 自动统计")
        notices = [text for kind, text in calls if kind == "notice"]
        self.assertTrue(any("只建立私聊" in text for text in notices), notices)
        self.assertTrue(any("手动处理" in text for text in notices), notices)

    def test_board_18_manual_wake_still_opens_teller_chat(self) -> None:
        scope = self.wake_scope()
        wake_calls: list = []
        pm_calls: list = []
        wake_body = executable_body("BOTC_WakeApply")

        def wake_apply(q: int, manual: bool) -> None:
            run_function_body(
                wake_body,
                scope,
                self.wake_funcs(True, False, wake_calls, []),
                ["q", "manual"],
                [q, manual],
            )

        scope.update(
            {
                "g_boffinActingSource": Array(14, "g_boffinActingSource"),
                "g_boffinDoneBy": Array(196, "g_boffinDoneBy"),
                "g_grantDoneNight": Array(14, "g_grantDoneNight"),
                "g_bnestSource": Array(14, "g_bnestSource"),
                "g_bnestDoneBy": Array(196, "g_bnestDoneBy"),
                "g_insertWake": Array(14, "g_insertWake"),
                "g_autoWoke": Array(14, "g_autoWoke"),
                "g_autoLast": 0,
                "g_manualWakeInsert": False,
                "g_manualWakeSeat": 0,
                "g_manualWakeDoneBefore": False,
                "g_wakeDone": False,
            }
        )
        run_function_body(
            executable_body("BOTC_WakeManualApply"),
            scope,
            {
                "BOTC_WakeApply": wake_apply,
                "BOTC_TellerPmTo": lambda q: pm_calls.append(q),
                "BOTC_WakeRender": lambda: None,
            },
            ["q"],
            [5],
        )
        self.assertEqual(pm_calls, [5], "18 号板手动唤醒必须建立说书人私聊")
        self.assertTrue(scope["g_awake"].get(5))
        self.assertEqual(scope["g_manualWakeSeat"], 5)
        self.assertTrue(any("只建立私聊" in text for kind, text in wake_calls if kind == "notice"))

    def test_other_boards_keep_the_original_path(self) -> None:
        scope, calls, forbidden = self.run_wake(False, custom=True)
        self.assertTrue(scope["g_awake"].get(5))
        notices = [text for kind, text in calls if kind == "notice"]
        self.assertTrue(any("自定义角色" in text for text in notices), notices)
        self.assertFalse(any("只建立私聊" in text for text in notices), notices)
        self.assertEqual(forbidden, [])
        wake_body = body("BOTC_WakeApply")
        gate = wake_body.index("if (manual && BOTC_BoardManualWakeOnly()) {")
        self.assertLess(gate, wake_body.index("BOTC_SkillOpen(q);"))
        self.assertIn("BOTC_ManInfoOpenAnswer", wake_body)
        self.assertLess(gate, wake_body.index("BOTC_ManInfoOpenAnswer"))

    def test_board_18_manual_wake_entry_skips_panel_pickers(self) -> None:
        scope = self.wake_scope()
        applied: list = []
        panels: list = []
        run_function_body(
            executable_body("BOTC_WakeManualAt"),
            scope,
            {
                "BOTC_BoardManualWakeOnly": lambda: True,
                "BOTC_WakeManualApply": lambda q: applied.append(q),
                "BOTC_InfoPopupClosePending": lambda: panels.append("info-popup"),
                "BOTC_WakeAbilityChoiceOpen": lambda q: panels.append("ability-choice"),
                "BOTC_BoffinOpenRole": lambda q: panels.append("boffin-grid"),
                "BOTC_RoleIsCustom": lambda r: False,
            },
            ["q"],
            [5],
        )
        self.assertEqual(applied, [5])
        self.assertEqual(panels, [], "18 号板手动唤醒入口不得打开任何面板选择")
        text = body("BOTC_WakeManualAt")
        gate = text.index("if (BOTC_BoardManualWakeOnly()) {")
        self.assertLess(gate, text.index("BOTC_InfoPopupClosePending();"))
        self.assertLess(gate, text.index("BOTC_WakeAbilityChoiceOpen(q);"))
        self.assertLess(gate, text.index("BOTC_BoffinOpenRole(q);"))


class SummonerLilMonstaTests(unittest.TestCase):
    def run_lm(self, board_has_112: bool, summoner: bool, slots: int, need: int) -> bool:
        start, end = function_span("BOTC_LmSetupOk")
        return bool(
            run_function_body(
                CLEAN[start:end],
                {},
                {
                    "BOTC_BoardHasRole": lambda r: board_has_112 if r == 112 else False,
                    "BOTC_RoleInPlay": lambda r: summoner if r == 150 else False,
                    "BOTC_LmMinionSlots": lambda: slots,
                    "BOTC_LmMinionNeed": lambda: need,
                },
            )
        )

    def test_lil_monsta_requires_small_monster_and_extra_minion(self) -> None:
        self.assertTrue(self.run_lm(True, False, 4, 4))
        self.assertFalse(self.run_lm(False, False, 4, 4))
        self.assertFalse(self.run_lm(True, False, 3, 4))

    def test_summoner_never_treated_as_lil_monsta(self) -> None:
        self.assertFalse(self.run_lm(True, True, 4, 4))
        self.assertIn("BOTC_RoleInPlay(150)", body("BOTC_LmSetupOk"))


class CoverAssetTests(unittest.TestCase):
    def test_cover_and_source_exist(self) -> None:
        self.assertTrue(COVER.is_file(), COVER)
        self.assertTrue(COVER_SOURCE.is_file(), COVER_SOURCE)
        self.assertGreater(COVER.stat().st_size, 0)
        self.assertGreater(COVER_SOURCE.stat().st_size, 0)

    def test_cover_matches_board_cover_spec(self) -> None:
        raw = read_asset(COVER)
        self.assertEqual(raw[:4], b"DDS ")
        self.assertEqual(struct.unpack_from("<I", raw, 4)[0], 124)
        self.assertEqual(struct.unpack_from("<I", raw, 12)[0], 256)
        self.assertEqual(struct.unpack_from("<I", raw, 16)[0], 256)
        self.assertEqual(struct.unpack_from("<I", raw, 84)[0], 0)
        self.assertEqual(struct.unpack_from("<I", raw, 88)[0], 32)
        self.assertEqual(len(raw), 128 + 256 * 256 * 4)
        self.assertTrue(any(raw[128 + i] for i in range(3, len(raw), 4)), "封面没有不透明像素")


if __name__ == "__main__":
    unittest.main()
