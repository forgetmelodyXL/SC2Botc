"""声称 / 猜测按钮「保持可见 + 点击提示」回归（2026-12-26）。

用户口径（三条显示规则）：
    1. 默认只显示本剧本里实际存在的角色对应的声称入口（剧本没有就不显示）；
    2. 剧本里有失忆者（73），或本来就是自定义剧本（板 7）时，所有声称 / 猜测入口全部显示；
    3. 阶段、状态、冷却、每日次数这类「暂时用不了」的条件不再隐藏按钮，
       入口保持可见，点击时给出明确的不可用原因。

对外表现：
    · 白天 / 提名 / 投票 / 小提琴手讨论期都能看到【声称 / 猜测】；
    · 活着只有【声称 / 猜测】，被公开宣布死亡后换成同位置的【死后声称】，两者永远有一个可见；
    · 猜落难 / 精神病患者 / 炼金术士 / 维齐尔 / 猜书生 / 猜醉酒 / 猜角色 等入口在
      「今天用过、每局用过、阶段不对」时仍然留在面板上。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite），
面板显隐与点击分支再用源码结构断言补充。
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


def clean_body(name: str) -> str:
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
    return run_function_body(clean_body(name), scope, funcs, params, args)


class ClaimPanelDisplayTests(unittest.TestCase):
    """显示规则：只用「本剧本有没有这个角色」决定入口在不在。"""

    def test_amnesia_or_custom_script_shows_everything(self) -> None:
        text = body("BOTC_DeclareOpen")
        self.assertIn("amne = (BOTC_BoardHasRole(73) || g_board == 7);", text)
        dead = body("BOTC_DClaimOpen")
        self.assertIn("amne = (BOTC_BoardHasRole(73) || g_board == 7);", dead)

    def test_presence_gates_are_kept(self) -> None:
        text = body("BOTC_DeclareOpen")
        for role in (10, 28, 58, 82, 84, 95, 99, 106, 141, 149, 152, 109):
            with self.subTest(role=role):
                self.assertIn(f"BOTC_BoardHasRole({role})", text)
        # 炼金术士仍然要求剧本里同时有相克对象。
        for role in (18, 75, 162, 180):
            with self.subTest(jinx=role):
                self.assertIn(f"BOTC_BoardHasRole({role})", text)

    def test_state_conditions_no_longer_hide_entries(self) -> None:
        text = body("BOTC_DeclareOpen")
        for marker in (
            "!g_damselDone[p]",
            "g_pedantGuessUsed[p]",
            "g_puzzleGuessUsed[p]",
            "g_guessRoleDone[p]",
            "g_guessRoleDay[p]",
            "g_vizierClaimed[p]",
            "g_vizierSeat",
            "nom",
            "g_phase",
        ):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, text, "入口不能再按状态 / 阶段隐藏")

    def test_vizier_entry_opens_with_presence_only(self) -> None:
        text = body("BOTC_DeclareOpen")
        self.assertIn("if (amne || BOTC_BoardHasRole(141)) {", text)
        self.assertIn("BOTC_DeclareSlot(p, 55, 141, k, g_roleName[141]);", text)

    def test_guess_entries_stay_after_use(self) -> None:
        text = body("BOTC_DeclareOpen")
        self.assertIn("BOTC_DeclareGuessSlot(p, 52, 152, q, \"猜书生\");", text)
        self.assertIn("BOTC_DeclareGuessSlot(p, 53, 109, q, \"猜醉酒\");", text)
        self.assertIn("BOTC_DeclareGuessSlot(p, 51, 0, q, \"猜角色\");", text)

    def test_death_panel_lists_roles_by_presence(self) -> None:
        text = body("BOTC_DClaimOpen")
        self.assertNotIn("BOTC_CanDeathClaimRole(", text)
        self.assertNotIn("g_damselDone[p]", text)
        self.assertNotIn("BOTC_DWAllowed(", text)
        for role in (36, 63, 84, 82):
            with self.subTest(role=role):
                self.assertIn(f"BOTC_DClaimSlot(p, {role}, k,", text)

    def test_dead_player_without_boffin_token_is_told_at_click(self) -> None:
        text = body("BOTC_PickChoose")
        guard = "BOTC_SeatDead(BOTC_PosOf(ob)) && !BOTC_CanDeathClaimRole(84, BOTC_PosOf(ob))"
        self.assertIn(guard, text)
        self.assertIn("只有能力被亡骨魔保住", text)


class ClaimButtonRenderTests(unittest.TestCase):
    """魔典上那颗【声称 / 猜测 / 死后声称】什么都看得见。"""

    def render(self, *, night: bool, fid_stage: int, dead: set[int], who: dict[int, int]) -> dict:
        visible: dict[tuple[int, int], bool] = {}
        texts: dict[tuple[int, int], str] = {}

        def set_visible(handle: int, group: int, show: bool) -> None:
            visible[(handle, group)] = bool(show)

        def set_text(handle: int, text, group: int) -> None:
            texts[(handle, group)] = text

        scope = {
            "g_started": True,
            "g_isNight": night,
            "g_fidStage": fid_stage,
            "g_teller": 1,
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
            "BOTC_PublicDead": lambda seat: seat in dead,
            "BOTC_SeatGroup": lambda seat: who.get(seat, 0),
            "BOTC_DeclareBusyMode": lambda player: 0,
            "PlayerGroupAll": lambda: 0,
            "DialogControlSetVisible": set_visible,
            "libNtve_gf_SetDialogItemText": set_text,
            "StringToText": lambda text: text,
        }
        run_body("BOTC_DeclareRender", scope, funcs)
        self.texts = texts
        return visible

    def test_alive_and_dead_each_keep_one_visible_entry(self) -> None:
        visible = self.render(night=False, fid_stage=0, dead={5}, who={2: 2, 5: 5})
        self.assertTrue(visible.get((DECLARE_BTN, 2)))
        self.assertFalse(visible.get((DCLAIM_BTN, 2)))
        self.assertTrue(visible.get((DCLAIM_BTN, 5)))
        self.assertFalse(visible.get((DECLARE_BTN, 5)))

    def test_death_button_is_labelled_death_claim(self) -> None:
        self.render(night=False, fid_stage=0, dead={5}, who={5: 5})
        self.assertEqual(self.texts.get((DCLAIM_BTN, 5)), "死后声称")

    def test_night_keeps_entry_for_players_but_not_for_teller(self) -> None:
        visible = self.render(night=True, fid_stage=0, dead=set(), who={1: 1, 2: 2})
        # 说书人夜里同一位置是【手动唤醒】，只有这一格让位。
        self.assertFalse(visible.get((DECLARE_BTN, 1)))
        self.assertTrue(visible.get((DECLARE_BTN, 2)), "夜晚不再隐藏玩家入口，点击时再提示")

    def test_fiddler_discussion_keeps_entry_visible(self) -> None:
        visible = self.render(night=False, fid_stage=3, dead=set(), who={1: 1, 2: 2})
        self.assertTrue(visible.get((DECLARE_BTN, 2)))
        self.assertTrue(visible.get((DECLARE_BTN, 1)))

    def test_before_game_start_entry_is_hidden(self) -> None:
        visible = {}
        scope = {
            "g_started": False,
            "g_isNight": False,
            "g_fidStage": 0,
            "g_teller": 1,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_who": Array(14, "g_who"),
            "g_declareBtn": DECLARE_BTN,
            "g_dclaimBtn": DCLAIM_BTN,
        }
        scope["g_who"].set(2, 2)
        scope["g_seatOn"].set(2, True)
        funcs = {
            "BOTC_WinAdminRender": lambda: None,
            "BOTC_PublicDead": lambda seat: False,
            "BOTC_SeatGroup": lambda seat: seat,
            "BOTC_DeclareBusyMode": lambda player: 0,
            "PlayerGroupAll": lambda: 0,
            "DialogControlSetVisible": lambda ctl, grp, show: visible.__setitem__((ctl, grp), bool(show)),
            "libNtve_gf_SetDialogItemText": lambda ctl, text, grp: None,
            "StringToText": lambda text: text,
        }
        run_body("BOTC_DeclareRender", scope, funcs)
        self.assertFalse(visible.get((DECLARE_BTN, 2)))
        self.assertFalse(visible.get((DCLAIM_BTN, 2)))


class ClaimClickReasonTests(unittest.TestCase):
    """点击入口时把「为什么现在用不了」说清楚，且不写状态。"""

    def test_damsel_click_reports_daily_use(self) -> None:
        notices: list[str] = []
        scope = {
            "g_started": True,
            "g_isNight": False,
            "g_damselDone": Array(14, "g_damselDone"),
            "g_damselPick": Array(14, "g_damselPick"),
        }
        scope["g_damselDone"].set(5, True)
        funcs = {
            "BOTC_BoardHasRole": lambda r: r == 82,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_DeclareRender": lambda: None,
        }
        run_body("BOTC_DamselClick", scope, funcs, ["p"], [5])
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("今天已经公开猜过一次", notices[0])
        self.assertFalse(scope["g_damselPick"].get(5), "提示原因时不能进入选人")

    def test_guess_role_reports_daily_use_and_done(self) -> None:
        cases = (
            ({"g_guessRoleDay": 6}, "你今天已经猜过角色了"),
            ({"g_guessRoleDone": True}, "你这局已经猜对过身份"),
        )
        for overrides, expected in cases:
            with self.subTest(expected=expected):
                notices: list[str] = []
                scope = {
                    "g_board": 13,
                    "g_started": True,
                    "g_teller": 1,
                    "g_dayNum": 6,
                    "g_guessRoleDay": Array(14, "g_guessRoleDay"),
                    "g_guessRoleDone": Array(14, "g_guessRoleDone"),
                    "g_pickMode": Array(14, "g_pickMode"),
                    "g_pickWho": Array(14, "g_pickWho"),
                }
                if "g_guessRoleDay" in overrides:
                    scope["g_guessRoleDay"].set(5, overrides["g_guessRoleDay"])
                if "g_guessRoleDone" in overrides:
                    scope["g_guessRoleDone"].set(5, True)
                funcs = {
                    "BOTC_PosOf": lambda p: p,
                    "BOTC_Notice": lambda p, text: notices.append(text),
                }
                run_body("BOTC_GuessRoleOpen", scope, funcs, ["p"], [5])
                self.assertTrue(notices and expected in notices[0], notices)
                self.assertEqual(scope["g_pickMode"].get(5), 0, "提示原因时不能打开身份网格")

    def test_vizier_claim_reports_stage_and_round_use(self) -> None:
        notices: list[str] = []
        scope = {"g_vizierClaimed": Array(14, "g_vizierClaimed")}
        funcs = {
            "BOTC_VizierClaimReady": lambda: False,
            "BOTC_Notice": lambda p, text: notices.append(text),
        }
        run_body("BOTC_VizierClaim", scope, funcs, ["p"], [5])
        self.assertIn("当前不能声称维齐尔", notices[0])
        notices.clear()
        scope["g_vizierClaimed"].set(5, True)
        funcs["BOTC_VizierClaimReady"] = lambda: True
        run_body("BOTC_VizierClaim", scope, funcs, ["p"], [5])
        self.assertIn("本轮已经声称过维齐尔", notices[0])

    def test_pick_choose_keeps_existing_reasons_for_panel_entries(self) -> None:
        """精神病患者 / 炼金术士 / 猜书生 / 猜醉酒的不可用原因仍在点击分支里。"""
        text = body("BOTC_PickChoose")
        for message in (
            "【精神病患者】的声称只能在提名阶段之前用",
            "你今天已经声称过【精神病患者】了",
            "【炼金术士】提名环节已经开始了",
            "你这一局已经用过「猜书生」了。",
            "你这一局已经用过「猜醉酒」了。",
        ):
            with self.subTest(message=message):
                self.assertIn(message, text)


if __name__ == "__main__":
    unittest.main()
