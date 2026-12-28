"""传位读不到恶魔记录时改由说书人选择（2026-12-28）回归。

用户口径：
  · ``BOTC_PromoteTo()`` 读不到死掉的恶魔记录时不再静默默认小恶魔（21）；
  · 由说书人从当前剧本的合法恶魔角色中选择，选完写回 ``g_demonKind`` 并继续传位；
  · 取消 / 当前剧本没有合法恶魔：不默认 21，给明确提示并保持待处理；
  · 有效恶魔记录路径保持原行为（接位者原样继承那只恶魔）。

用例分两层：
  1. 行为用例用 galaxy_lite 直接执行 ``BOTC_PromoteTo`` / ``BOTC_PromoteDemonAsk`` /
     ``BOTC_PromoteDemonCancel`` / ``BOTC_PromoteDemonValid``；
  2. 选择面板与取消接线用结构断言锁定。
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

ROLE_ID_MAX = 1000
DEMON = 3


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


def team_of(role: int) -> int:
    return DEMON if role in (21, 43, 70, 301) else 0


def promote_scope(demon_kind: int) -> dict:
    scope = {
        "g_teller": 1,
        "g_who": Array(14, "g_who"),
        "g_demonKind": demon_kind,
        "g_pairImp": Array(14 * 14, "g_pairImp"),
        "g_pairVAlign": Array(14 * 14, "g_pairVAlign"),
        "g_dayNum": 2,
        "g_seatFirstNight": Array(14, "g_seatFirstNight"),
        "g_autoWoke": Array(14, "g_autoWoke"),
        "g_yaggaWord": "",
        "g_yaggaSay": 0,
        "g_yaggaDay": 0,
    }
    scope["g_who"].set(6, 3)
    return scope


def promote_funcs(log: list) -> dict:
    def set_role(ob: int, seat: int, role: int) -> None:
        log.append(("set", ob, seat, role))

    return {
        "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
        "BOTC_RoleTeam": team_of,
        "BOTC_SetSeatRole": set_role,
        "BOTC_PmStore": lambda p, text: log.append(("pm", text)),
        "BOTC_DiagStore": lambda p, text: None,
        "BOTC_GrimRender": lambda p: None,
        "BOTC_ChangeRoleMsg": lambda seat, role: log.append(("msg", seat, role)),
        "BOTC_SkillBtnRender": lambda: log.append(("skill",)),
        "BOTC_NoDashiiSync": lambda: log.append(("nod",)),
        "BOTC_NameStr": lambda q: f"座位{q}",
        "BOTC_PromoteDemonAsk": lambda q: log.append(("ask", q)),
    }


def ask_scope(roles: list) -> dict:
    scope = {
        "g_teller": 1,
        "g_board": 1,
        "g_boardRoleN": Array(151, "g_boardRoleN"),
        "g_boardRole": Array(151 * 256, "g_boardRole"),
        "g_promDemonSeat": 0,
        "g_promDemonAsk": False,
        "g_promDemonSrc": 0,
        "g_promoteOpen": False,
        "g_started": 1,
        "g_gameOver": 0,
        "g_pickMode": Array(14, "g_pickMode"),
        "g_pickWho": Array(14, "g_pickWho"),
        "g_pickCatSel": Array(14, "g_pickCatSel"),
        "g_pickTeam": -1,
        "g_pickAlign": -1,
        "g_pickTitle": 10,
        "g_pickClear": 11,
        "g_pickDlg": 12,
        "g_promDlg": 13,
    }
    scope["g_boardRoleN"].set(1, len(roles))
    for index, role in enumerate(roles):
        scope["g_boardRole"].set((1 * 256) + index, role)
    return scope


def ask_funcs(scope: dict, log: list, demon_ok=lambda r: team_of(r) == DEMON) -> dict:
    def pick_filter(p: int, good_only: bool) -> None:
        log.append(("filter", p, scope["g_pickTeam"], scope["g_pickAlign"], good_only))
        scope["g_pickTeam"] = -1
        scope["g_pickAlign"] = -1

    def set_text(control: int, text: str, pg) -> None:
        log.append(("text", control, text))

    return {
        "BOTC_BoardValid": lambda b: 1 <= b <= 150,
        "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
        "BOTC_RoleTeam": team_of,
        "BOTC_RoleInScript": lambda r: r in scope["_script"],
        "BOTC_PromoteDemonValid": demon_ok,
        "BOTC_RoleNameSafe": lambda r: f"角色{r}",
        "BOTC_BoardName": lambda b: "测试剧本",
        "BOTC_NameStr": lambda q: f"座位{q}",
        "BOTC_NameSubstText": lambda text: text,
        "StringToText": lambda text: text,
        "PlayerGroupSingle": lambda p: p,
        "libNtve_gf_SetDialogItemText": set_text,
        "DialogSetVisible": lambda dlg, pg, show: log.append(("visible", dlg, show)),
        "BOTC_NoticeKeep": lambda p, text: log.append(("notice", text)),
        "BOTC_PromoteHide": lambda: log.append(("hide",)),
        "BOTC_PromoteOpen": lambda: log.append(("open",)),
        "BOTC_PickFilter": pick_filter,
    }


def cancel_funcs(scope: dict, log: list) -> dict:
    def set_text(control: int, text: str, pg) -> None:
        log.append(("text", control, text))

    return {
        "StringToText": lambda text: text,
        "PlayerGroupSingle": lambda p: p,
        "PlayerGroupAll": lambda: 0,
        "libNtve_gf_SetDialogItemText": set_text,
        "DialogSetVisible": lambda dlg, pg, show: log.append(("visible", dlg, show)),
        "BOTC_NoticeKeep": lambda p, text: log.append(("notice", text)),
        "BOTC_NameStr": lambda q: f"座位{q}",
        "BOTC_PromoteOpen": lambda: log.append(("open",)),
    }


class PromoteValidRecordTests(unittest.TestCase):
    """有效恶魔记录路径保持原行为：不弹选择，接位者继承那只恶魔。"""

    def test_valid_record_does_not_open_picker(self) -> None:
        scope = promote_scope(43)
        log: list = []
        result = run_body("BOTC_PromoteTo", scope, promote_funcs(log), ["q"], (6,))
        self.assertTrue(result)
        self.assertNotIn("ask", [entry[0] for entry in log])
        # 说书人真值行 + 玩家本人镜像行都改成同一只恶魔。
        self.assertIn(("set", 1, 6, 43), log)
        self.assertIn(("set", 3, 6, 43), log)
        self.assertIn(("msg", 6, 43), log)
        self.assertIn(("skill",), log)
        self.assertEqual(scope["g_demonKind"], 43)

    def test_custom_demon_record_is_inherited(self) -> None:
        scope = promote_scope(301)
        log: list = []
        self.assertTrue(run_body("BOTC_PromoteTo", scope, promote_funcs(log), ["q"], (6,)))
        self.assertIn(("set", 1, 6, 301), log)
        self.assertIn(("set", 3, 6, 301), log)
        self.assertNotIn("ask", [entry[0] for entry in log])


class PromoteInvalidRecordTests(unittest.TestCase):
    """无效记录：交给说书人选择，绝不静默默认 21。"""

    def test_invalid_record_asks_teller_instead_of_defaulting(self) -> None:
        scope = promote_scope(-1)
        log: list = []
        result = run_body("BOTC_PromoteTo", scope, promote_funcs(log), ["q"], (6,))
        self.assertFalse(result)
        self.assertIn(("ask", 6), log)
        self.assertNotIn("set", [entry[0] for entry in log])
        self.assertEqual(scope["g_demonKind"], -1)

    def test_non_demon_record_asks_teller(self) -> None:
        scope = promote_scope(19)          # 红唇女郎（爪牙）不是合法恶魔记录
        log: list = []
        self.assertFalse(run_body("BOTC_PromoteTo", scope, promote_funcs(log), ["q"], (6,)))
        self.assertIn(("ask", 6), log)
        self.assertEqual(scope["g_demonKind"], 19)


class PromoteAfterChoiceTests(unittest.TestCase):
    """选择恶魔后继续传位：角色落到两份魔典，能力 / 夜序由 BOTC_SetSeatRole 统一重算。"""

    def test_choice_then_promote_applies_selected_demon(self) -> None:
        scope = promote_scope(-1)
        funcs = promote_funcs([])
        # 第一步：无效记录 → 待处理。
        run_body("BOTC_PromoteTo", scope, funcs, ["q"], (6,))
        # 第二步：说书人从当前剧本选择 70（诺-达鲺）→ 写回记录后继续传位。
        scope["g_demonKind"] = 70
        log: list = []
        funcs = promote_funcs(log)
        self.assertTrue(run_body("BOTC_PromoteTo", scope, funcs, ["q"], (6,)))
        self.assertIn(("set", 1, 6, 70), log)
        self.assertIn(("set", 3, 6, 70), log)
        self.assertIn(("msg", 6, 70), log)
        self.assertIn(("nod",), log)       # 新恶魔是诺-达鲺 → 重算两侧中毒标记

    def test_set_seat_role_recomputes_state_and_night_order(self) -> None:
        text = body("BOTC_SetSeatRole")
        self.assertIn("BOTC_SeatStateSync()", text)
        self.assertIn("BOTC_NightOrderOf(seat)", text)


class DemonPickerTests(unittest.TestCase):
    """说书人选择面板：只列当前剧本的合法恶魔。"""

    def test_picker_lists_script_demons(self) -> None:
        scope = ask_scope([0, 5, 21, 19, 43, 301])
        scope["_script"] = {0, 5, 21, 19, 43, 301}
        log: list = []
        result = run_body("BOTC_PromoteDemonAsk", scope, ask_funcs(scope, log), ["q"], (6,))
        self.assertTrue(result)
        self.assertEqual(scope["g_pickMode"].get(1), 66)
        self.assertEqual(scope["g_pickWho"].get(1), 6)
        self.assertEqual(scope["g_pickCatSel"].get(1), 3)
        self.assertIn(("filter", 1, 3, -1, False), log)
        notices = [entry[1] for entry in log if entry[0] == "notice"]
        self.assertTrue(any("角色21" in text and "角色43" in text for text in notices))
        self.assertFalse(any("角色5" in text for text in notices))
        self.assertTrue(any(entry[0] == "visible" and entry[2] for entry in log))

    def test_no_legal_demon_keeps_pending_and_notifies(self) -> None:
        scope = ask_scope([0, 5, 19])       # 没有恶魔
        scope["_script"] = {0, 5, 19}
        log: list = []
        result = run_body("BOTC_PromoteDemonAsk", scope, ask_funcs(scope, log), ["q"], (6,))
        self.assertFalse(result)
        self.assertEqual(scope["g_pickMode"].get(1), 0)
        self.assertTrue(scope["g_promDemonAsk"])
        self.assertEqual(scope["g_promDemonSeat"], 6)
        self.assertTrue(scope["g_promoteOpen"])
        notices = [entry[1] for entry in log if entry[0] == "notice"]
        self.assertTrue(any("没有可用的恶魔角色" in text for text in notices))
        self.assertTrue(any("不会默认变成小恶魔" in text for text in notices))
        self.assertIn(("open",), log)


class CancelTests(unittest.TestCase):
    """取消选择：不默认 21，保持待处理。"""

    def test_cancel_keeps_pending_without_imp_default(self) -> None:
        scope = ask_scope([21, 43])
        scope["_script"] = {21, 43}
        scope["g_demonKind"] = -1
        scope["g_pickMode"].set(1, 66)
        scope["g_pickTeam"] = 3
        scope["g_pickAlign"] = -1
        log: list = []
        run_body("BOTC_PromoteDemonCancel", scope, cancel_funcs(scope, log), ["q"], (6,))
        self.assertEqual(scope["g_demonKind"], -1)
        self.assertEqual(scope["g_pickMode"].get(1), 0)
        self.assertTrue(scope["g_promDemonAsk"])
        self.assertEqual(scope["g_promDemonSeat"], 6)
        self.assertTrue(scope["g_promoteOpen"])
        notices = [entry[1] for entry in log if entry[0] == "notice"]
        self.assertTrue(any("已取消选择" in text for text in notices))
        self.assertTrue(any("不会默认变成小恶魔" in text for text in notices))
        self.assertIn(("open",), log)


class ValidRoleTests(unittest.TestCase):
    """当前剧本的合法恶魔判定：角色 ID 合法 + 阵营是恶魔 + 在剧本内。"""

    def test_valid_requires_demon_and_script_member(self) -> None:
        script = {21, 43, 301}
        funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_RoleTeam": team_of,
            "BOTC_RoleInScript": lambda r: r in script,
        }
        for role, expected in ((21, True), (43, True), (301, True), (0, False), (19, False), (999, False)):
            with self.subTest(role=role):
                result = run_body("BOTC_PromoteDemonValid", {}, funcs, ["r"], (role,))
                self.assertEqual(bool(result), expected)

    def test_invalid_role_id_never_valid(self) -> None:
        funcs = {
            "BOTC_RoleIdValid": lambda r: False,
            "BOTC_RoleTeam": lambda r: DEMON,
            "BOTC_RoleInScript": lambda r: True,
        }
        self.assertFalse(run_body("BOTC_PromoteDemonValid", {}, funcs, ["r"], (1001,)))


class WiringTests(unittest.TestCase):
    """选择面板 / 取消 / 两条传位入口的接线锁定。"""

    def test_promote_to_delegates_instead_of_defaulting(self) -> None:
        text = body("BOTC_PromoteTo")
        self.assertIn("BOTC_PromoteDemonAsk(q);", text)
        self.assertNotIn("g_demonKind = 21", text)
        self.assertNotIn("= 21;", text)

    def test_picker_uses_script_demon_filter(self) -> None:
        text = body("BOTC_PromoteDemonAsk")
        self.assertIn("g_pickMode[g_teller] = 66;", text)
        self.assertIn("g_pickTeam = 3;", text)
        self.assertIn("g_pickCatSel[g_teller] = 3;", text)
        self.assertIn("BOTC_PickFilter(g_teller, false);", text)
        self.assertIn("取消", text)
        self.assertNotIn("g_demonKind = 21", text)

    def test_pick_choose_applies_choice_and_cancel(self) -> None:
        text = body("BOTC_PickChoose")
        start = text.index("g_pickMode[ob] == 66")
        end = text.index("g_pickMode[ob] == 64", start)
        block = text[start:end]
        self.assertIn("g_demonKind = idx;", block)
        self.assertIn("BOTC_PromoteTo(q)", block)
        self.assertIn("BOTC_PromoteDemonCancel(q);", block)

    def test_close_button_dispatches_cancel(self) -> None:
        self.assertGreaterEqual(body("BOTC_ClickDo").count("BOTC_PromoteDemonCancel(g_promDemonSeat);"), 2)

    def test_mode_66_restricted_to_script_demons(self) -> None:
        text = body("BOTC_PickModeRoleAllowed")
        self.assertRegex(text, r"mode == 66[^\n]*BOTC_RoleInScript\(r\)")
        self.assertRegex(text, r"mode == 66[^\n]*BOTC_RoleTeam\(r\) != 3")

    def test_promote_callers_check_result(self) -> None:
        text = body("BOTC_ClickDo")
        self.assertIn("if (BOTC_PromoteTo(g_promSeat[q])) {", text)
        choose = body("BOTC_PickChoose")
        self.assertIn("if (BOTC_PromoteTo(g_pickWho[ob])) {", choose)

    def test_scarlet_tail_runs_after_choice_only(self) -> None:
        # 红唇女郎的「是恶魔」token / 炼金借用清理推迟到选择完成后，取消时不会提前打标。
        for name in ("BOTC_ScarletPromote", "BOTC_ScarletCheck"):
            with self.subTest(function=name):
                text = body(name)
                self.assertIn("BOTC_ScarletPromoteTail(sw);", text)
                self.assertNotIn("+ 13] = true", text)
        tail = body("BOTC_ScarletPromoteTail")
        self.assertIn("+ 123] = false", tail)
        self.assertIn("+ 13] = true", tail)
        self.assertIn("g_wokeTonight[sw] = true", tail)
        choose = body("BOTC_PickChoose")
        self.assertIn("BOTC_ScarletPromoteTail(q);", choose)

    def test_new_game_still_defaults_imp(self) -> None:
        text = body("BOTC_GrimInitData")
        self.assertRegex(text, r"g_demonKind = 21\s*;")


if __name__ == "__main__":
    unittest.main()
