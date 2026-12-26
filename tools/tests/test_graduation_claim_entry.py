"""《毕业考试》（板 18）声称入口 + 死后 / 存活声称互斥回归（2026-12-26 修订）。

用户口径：
    · 板 18 的声称 / 猜测流程与其它剧本完全一致：正常弹面板、正常选身份与座位、正常公聊声称；
      只在「自动判定」这一步静默跳过（不自动结算 / 不自动判胜 / 不发 token / 不给结果）；
    · 声称入口一律保留：存活玩家与死后玩家都能点开面板并选到目标；
    · 死后声称不再复用存活【声称 / 猜测】的固定槽（50..63）与公共 g_gridSlot，
      改用独立控件 / 独立槽位 / 独立快照（g_dcSlotBtn 0..5 + g_dcSlotRole）；
    · 同一个玩家任何时刻只会看到一组入口（BOTC_DeclareRender 每个座位双向设置可见性）。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite），
控件排布与接线用源码结构断言。各角色入口的「面板 + 公聊声称 + 不自动判定」行为
见 ``test_graduation_claim_manual.py``。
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
DCLAIM_BTN = 102
PICK_BTN_BASE = 200        # g_pickBtn[0..63]
DC_SLOT_BASE = 400         # g_dcSlotBtn[0..5]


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


class DeclareRenderMutexTests(unittest.TestCase):
    """同一个玩家任何时刻只看到【声称】或【死后声称】其中一组。"""

    def render(self, dead_seats: set[int], who: dict[int, int]) -> dict:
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
            "g_dclaimBtn": DCLAIM_BTN,
        }
        for seat, player in who.items():
            if seat >= 2:
                scope["g_seatOn"].set(seat, True)
            scope["g_who"].set(seat, player)
        funcs = {
            "BOTC_WinAdminRender": lambda: None,
            "BOTC_PublicDead": lambda seat: seat in dead_seats,
            "BOTC_SeatGroup": lambda seat: who.get(seat, 0),
            "BOTC_DeclareBusyMode": lambda player: 0,
            "PlayerGroupAll": lambda: 0,
            "DialogControlSetVisible": set_visible,
            "libNtve_gf_SetDialogItemText": lambda ctl, text, grp: None,
            "StringToText": lambda text: text,
        }
        run_body("BOTC_DeclareRender", scope, funcs)
        return visible

    def test_one_group_per_player_even_with_duplicate_seat_map(self) -> None:
        # 座位 3 已死、座位 5 还活着，但两个座位都指向同一个物理玩家 7。
        visible = self.render({3}, {2: 7, 3: 7, 5: 7})
        self.assertFalse(
            visible.get((DECLARE_BTN, 7)) and visible.get((DCLAIM_BTN, 7)),
            "同一玩家不能同时看到存活声称与死后声称两组入口",
        )
        self.assertTrue(visible.get((DECLARE_BTN, 7)) or visible.get((DCLAIM_BTN, 7)))

    def test_alive_seat_sees_only_live_claim(self) -> None:
        visible = self.render(set(), {2: 2, 5: 5})
        for player in (2, 5):
            self.assertTrue(visible.get((DECLARE_BTN, player)), player)
            self.assertFalse(visible.get((DCLAIM_BTN, player)), player)

    def test_dead_seat_sees_only_death_claim(self) -> None:
        visible = self.render({2, 5}, {2: 2, 5: 5})
        for player in (2, 5):
            self.assertTrue(visible.get((DCLAIM_BTN, player)), player)
            self.assertFalse(visible.get((DECLARE_BTN, player)), player)

    def test_each_player_only_sees_his_own_seat_group(self) -> None:
        visible = self.render({2}, {2: 2, 3: 3})
        self.assertTrue(visible.get((DCLAIM_BTN, 2)))
        self.assertFalse(visible.get((DECLARE_BTN, 2)))
        self.assertTrue(visible.get((DECLARE_BTN, 3)))
        self.assertFalse(visible.get((DCLAIM_BTN, 3)))


class Mode3ClaimFlowTests(unittest.TestCase):
    """板 18 与其它剧本共用同一条 mode 3 分发：选身份后照常进入点头像阶段。"""

    def mode3_scope(self, slot: int, role: int) -> dict:
        scope = {
            "g_teller": 1,
            "g_board": 18,
            "g_pickDlg": 900,
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickWho": Array(14, "g_pickWho"),
            "g_pickSlotRole": Array(14 * 64, "g_pickSlotRole"),
            "g_declareUsed": Array(14, "g_declareUsed"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_pedantGuessUsed": Array(14, "g_pedantGuessUsed"),
            "g_pickAttachSeat": Array(14, "g_pickAttachSeat"),
        }
        scope["g_pickMode"].set(5, 3)
        scope["g_pickSlotRole"].set((5 * 64) + slot, role)
        return scope

    def mode3_funcs(self, notices: list, renders: list) -> dict:
        return {
            "PlayerGroupSingle": lambda p: p,
            "DialogSetVisible": lambda dlg, grp, show: None,
            "BOTC_DeclareIsGuess": lambda idx: False,
            "BOTC_DeclareCdBlocked": lambda p: False,
            "BOTC_DeclareRender": lambda: renders.append(1),
            "BOTC_NoticeSub": lambda p, text: notices.append(text),
            "BOTC_IsDeathClaimRole": lambda r: False,
        }

    def test_live_claim_enters_pick_target_stage(self) -> None:
        # 猎手：面板选完身份 → 进入「点头像」阶段（板 18 不再在这里收口）。
        scope = self.mode3_scope(7, 10)
        notices: list = []
        renders: list = []
        run_body("BOTC_PickChoose", scope, self.mode3_funcs(notices, renders), ["ob", "idx"], [5, 7])
        self.assertTrue(scope["g_declarePick"].get(5), "板 18 也要进入点头像阶段")
        self.assertTrue(renders, "按钮文字要切到「声称中」")
        self.assertTrue(notices and "猎手" in notices[0], notices)

    def test_guess_claim_enters_pick_target_stage(self) -> None:
        # 猜书生：与其它剧本一样进入猜测选人阶段（次数标记不在这个分支里消耗）。
        scope = self.mode3_scope(8, 152)
        notices: list = []
        renders: list = []
        run_body("BOTC_PickChoose", scope, self.mode3_funcs(notices, renders), ["ob", "idx"], [5, 8])
        self.assertTrue(scope["g_declarePick"].get(5))
        self.assertEqual(scope["g_guessKind"].get(5), 1)

    def test_mode3_no_longer_short_circuits_on_board_18(self) -> None:
        text = body("BOTC_PickChoose")
        self.assertNotIn("BOTC_BoardManualOnly", text, "闸门不能留在 mode 3 入口")
        self.assertNotIn("ClaimManualDeclare", text)
        # 旧的「只发公聊声明」函数已删除，不再有第二套路径
        self.assertNotIn("BOTC_ClaimManualDeclare", RAW)


class DeathClaimRowSeparationTests(unittest.TestCase):
    """死后声称换成独立控件 / 独立槽位 / 独立快照，不再复用存活声称那一批格子。"""

    def test_dead_panel_no_longer_uses_live_slots(self) -> None:
        text = body("BOTC_DClaimOpen")
        self.assertNotIn("BOTC_DeclareSlot(", text)
        self.assertNotIn("BOTC_DeclareGuessSlot(", text)
        self.assertNotIn("g_gridSlot", text)
        self.assertNotIn("g_pickSlotRole", text)
        self.assertIn("BOTC_DClaimSlot(p, 169, k,", text)
        self.assertIn("BOTC_DClaimSlot(p, 36, k,", text)
        self.assertIn("BOTC_DClaimSlot(p, 63, k,", text)
        self.assertIn("BOTC_DClaimSlot(p, 84, k,", text)
        self.assertIn("BOTC_DClaimSlot(p, 82, k,", text)

    def test_live_claim_slots_do_not_touch_death_row(self) -> None:
        for name in ("BOTC_DeclareSlot", "BOTC_DeclareGuessSlot"):
            with self.subTest(func=name):
                text = body(name)
                self.assertNotIn("g_dcSlot", text)
                self.assertNotIn("g_dcSlotRole", text)

    def test_buttons_are_two_distinct_handles(self) -> None:
        self.assertIn("g_declareBtn = BOTC_NewButton(", RAW)
        self.assertIn("g_dclaimBtn = BOTC_NewButton(", RAW)
        # 同位置是历史设计，但必须是两个不同的句柄、各自独立显隐。
        create = body("BOTC_BuildGrim")
        self.assertIn("g_declareBtn = BOTC_NewButton", create)
        self.assertIn("g_dclaimBtn = BOTC_NewButton", create)
        self.assertNotIn("g_dclaimBtn = g_declareBtn", RAW)
        self.assertNotIn("g_declareBtn = g_dclaimBtn", RAW)

    def test_death_row_has_its_own_slot_and_snapshot(self) -> None:
        scope = {
            "g_dcSlotBtn": Array(6, "g_dcSlotBtn"),
            "g_dcSlotIcon": Array(6, "g_dcSlotIcon"),
            "g_dcSlotName": Array(6, "g_dcSlotName"),
            "g_dcSlotRole": Array(84, "g_dcSlotRole"),
            "g_gridSlot": Array(64, "g_gridSlot"),
            "g_pickSlotRole": Array(896, "g_pickSlotRole"),
            "c_anchorTopLeft": 0,
        }
        for i in range(6):
            scope["g_dcSlotBtn"].set(i, DC_SLOT_BASE + i)
        funcs = {
            "PlayerGroupSingle": lambda p: p,
            "DialogControlSetPosition": lambda ctl, grp, anchor, x, y: None,
            "DialogControlSetVisible": lambda ctl, grp, show: None,
            "libNtve_gf_SetDialogItemImage": lambda ctl, img, grp: None,
            "libNtve_gf_SetDialogItemText": lambda ctl, text, grp: None,
            "BOTC_NightIconName": lambda r: f"night{r}",
            "BOTC_RoleTeamColor": lambda r: 0,
            "StringToText": lambda text: text,
            "TextWithColor": lambda text, color: text,
        }
        run_body("BOTC_DClaimSlot", scope, funcs, ["p", "r", "k", "lbl"], [5, 36, 2, "月之子"])
        self.assertEqual(scope["g_dcSlotRole"].get((5 * 6) + 2), 36)
        self.assertEqual(sum(1 for v in scope["g_gridSlot"].data if v), 0, "不能写公共身份网格")
        self.assertEqual(sum(1 for v in scope["g_pickSlotRole"].data if v), 0, "不能写存活的点击快照")

    def test_row_hide_clears_snapshot_for_that_player_only(self) -> None:
        scope = {
            "g_dcSlotBtn": Array(6, "g_dcSlotBtn"),
            "g_dcSlotIcon": Array(6, "g_dcSlotIcon"),
            "g_dcSlotName": Array(6, "g_dcSlotName"),
            "g_dcSlotRole": Array(84, "g_dcSlotRole"),
        }
        for i in range(6):
            scope["g_dcSlotRole"].set((5 * 6) + i, 36)
            scope["g_dcSlotRole"].set((6 * 6) + i, 63)
        run_body(
            "BOTC_DClaimRowHide",
            scope,
            {
                "PlayerGroupSingle": lambda p: p,
                "DialogControlSetVisible": lambda ctl, grp, show: None,
            },
            ["p"],
            [5],
        )
        for i in range(6):
            self.assertEqual(scope["g_dcSlotRole"].get((5 * 6) + i), -1)
            self.assertEqual(scope["g_dcSlotRole"].get((6 * 6) + i), 63, "别人那份快照不能动")

    def test_pick_filter_resets_the_death_row(self) -> None:
        self.assertIn("BOTC_DClaimRowHide(p);", body("BOTC_PickFilter"))

    def test_row_click_routes_through_shared_pick_choose(self) -> None:
        scope = {
            "g_pickMode": Array(14, "g_pickMode"),
            "g_dcSlotBtn": Array(6, "g_dcSlotBtn"),
            "g_dcSlotRole": Array(84, "g_dcSlotRole"),
            "g_pickSlotRole": Array(896, "g_pickSlotRole"),
            "g_pickDlg": 3,
        }
        scope["g_pickMode"].set(5, 3)
        scope["g_dcSlotRole"].set((5 * 6) + 1, 36)
        scope["g_dcSlotBtn"].set(1, DC_SLOT_BASE + 1)
        chosen: list = []
        funcs = {
            "DialogIsVisible": lambda dlg, p: True,
            "BOTC_PickChoose": lambda p, slot: chosen.append((p, slot)),
        }
        hit = run_body("BOTC_DClaimRowClick", scope, funcs, ["p", "c"], [5, DC_SLOT_BASE + 1])
        self.assertTrue(hit)
        self.assertEqual(chosen, [(5, 0)])
        self.assertEqual(scope["g_pickSlotRole"].get(5 * 64), 36)
        # 点存活声称那批句柄不算命中这一行。
        self.assertFalse(
            run_body("BOTC_DClaimRowClick", scope, funcs, ["p", "c"], [5, PICK_BTN_BASE + 7])
        )

    def test_board_18_panel_click_path_still_shared(self) -> None:
        # 存活声称那批格子与死后那一行都走同一条 mode 3 分发，板 18 不再单独分叉。
        self.assertIn("void BOTC_PickChoose (", RAW)
        self.assertNotIn("BOTC_ClaimManualDeclare", RAW)


class OtherBoardsUnaffectedTests(unittest.TestCase):
    """其它剧本的声称自动化不受影响。"""

    def test_claim_flow_has_no_board_split_in_mode3(self) -> None:
        text = body("BOTC_PickChoose")
        self.assertNotIn("BOTC_BoardManualOnly", text, "mode 3 不再按板号分叉")

    def test_dead_claim_row_click_keeps_original_mode3_flow(self) -> None:
        scope = {
            "g_pickMode": Array(14, "g_pickMode"),
            "g_dcSlotBtn": Array(6, "g_dcSlotBtn"),
            "g_dcSlotRole": Array(84, "g_dcSlotRole"),
            "g_pickSlotRole": Array(896, "g_pickSlotRole"),
            "g_pickDlg": 3,
        }
        scope["g_pickMode"].set(5, 3)
        scope["g_dcSlotRole"].set((5 * 6), 36)
        scope["g_dcSlotBtn"].set(0, DC_SLOT_BASE)
        chosen: list = []
        run_body(
            "BOTC_DClaimRowClick",
            scope,
            {
                "DialogIsVisible": lambda dlg, p: True,
                "BOTC_PickChoose": lambda p, slot: chosen.append((p, slot)),
            },
            ["p", "c"],
            [5, DC_SLOT_BASE],
        )
        self.assertEqual(chosen, [(5, 0)], "所有剧本（含板 18）都走同一条选身份分发")

    def test_live_claim_slots_still_backed_by_pick_snapshot(self) -> None:
        text = body("BOTC_DeclareSlot")
        self.assertIn("g_pickSlotRole[(p * 64) + slot] = role;", text)


if __name__ == "__main__":
    unittest.main()
