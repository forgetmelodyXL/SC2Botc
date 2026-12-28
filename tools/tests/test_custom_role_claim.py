"""自定义角色「允许公开声称」P0 回归（2026-12-24）。

覆盖用户确认的九项口径：
  1. 一次点击 = 一次公开声明，不进入选目标流程，不写魔典 / token / 身份能力层；
  2. 每人每角色每天最多一次（日期戳比对 g_dayNum，次日自动清零，不同角色各算各的）；
  3. 每次声明都走全局 15 秒声称冷却（BOTC_DeclareCdSet 的 30 拍）；
  4. 提名阶段（g_phase 1..6）可用，与猎手同口径；夜晚 / 小提琴手讨论期沿用拦截；
     毕业考试（18）自 2026-12-26 起与其它剧本同流程，不再单独拦自定义角色声称；
  5. 声称面板第三行独立控件（Y=338，一行 10 格），不复用 50..63 与身份网格 0..49；
  6. 标题固定「声称一个身份（内置 a 项 / 自定义 b 项）」，a / b 取实际显示条数；
  7. 编辑器勾选仅 team 0..3 显示，传奇 / 奇遇复位并隐藏；Bank 键 cl{ID}，无键按关闭；
  8. 同一剧本最多 10 个，第 11 次拒绝；绕过编辑器只显示前 10 条并提示说书人一次；
  9. 允许重名：显示 / 播报统一「角色名（自定义）」，本剧本内重名时追加角色 ID。

纯函数与点击行为用 galaxy_lite 直接跑脚本里的真实函数体；Bank 键与接线做源码结构断言。
"""

from __future__ import annotations

import re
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

CUSTOM_MIN = 301
CUSTOM_MAX = 500
ROLE_ID_MAX = 1000
TELLER = 2

_CLEAN: str | None = None


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def _function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body(name: str) -> str:
    start, end = _function_span(name)
    return clean_source()[start:end]


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start():match.end()]
        inner = signature[signature.index("(") + 1:signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_raw(name: str) -> str:
    start, end = _function_span(name)
    return load_script()[start:end]


_STRING_RE = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def strip_comments_keep_strings(text: str) -> str:
    saved: list[str] = []

    def _keep(match: re.Match[str]) -> str:
        saved.append(match.group())
        return f"\x00{len(saved) - 1}\x00"

    masked = mask_galaxy_comments_and_strings(_STRING_RE.sub(_keep, text))
    return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], masked)


def function_code(name: str) -> str:
    start, end = _function_span(name)
    return strip_comments_keep_strings(load_script()[start:end])


class Harness:
    """把脚本里的真实函数接进 galaxy_lite：叶子函数用 Python 替身。"""

    REAL_FUNCS = (
        "BOTC_CustomRoleClaimable",
        "BOTC_CustomRoleClaimOn",
        "BOTC_CClaimInScript",
        "BOTC_CClaimScriptCount",
        "BOTC_CClaimNameDup",
        "BOTC_CustomClaimLabel",
        "BOTC_CClaimRender",
        "BOTC_CustomClaimDo",
        "BOTC_CustomClaimClick",
    )

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.notices: list[str] = []
        self.pms: list[str] = []
        self.pubs: list[str] = []
        self.visible: dict[tuple[int, int], bool] = {}
        self.position: dict[tuple[int, int], tuple[int, int]] = {}
        self.text: dict[int, str] = {}
        self.scope = {
            "c_roleCustomMin": CUSTOM_MIN,
            "c_roleCustomMax": CUSTOM_MAX,
            "c_roleIdMax": ROLE_ID_MAX,
            "c_anchorTopLeft": 0,
            "g_board": 7,
            "g_teller": TELLER,
            "g_started": True,
            "g_isNight": False,
            "g_fidStage": 0,
            "g_phase": 0,
            "g_dayNum": 1,
            "g_pickDlg": 900,
            "g_csel": Array(ROLE_ID_MAX + 1, "g_csel"),
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
            "g_roleTeam": Array(ROLE_ID_MAX + 1, "g_roleTeam"),
            "g_cRoleClaim": Array(ROLE_ID_MAX + 1, "g_cRoleClaim"),
            "g_cClaimBtn": Array(10, "g_cClaimBtn"),
            "g_cClaimIcon": Array(10, "g_cClaimIcon"),
            "g_cClaimName": Array(10, "g_cClaimName"),
            "g_cClaimSlotRole": Array(140, "g_cClaimSlotRole"),
            "g_cClaimDay": Array(2801, "g_cClaimDay"),
            "g_cClaimOverflowHinted": False,
            "g_boardRoleN": Array(151, "g_boardRoleN"),
            "g_boardRole": Array(38656, "g_boardRole"),
            "g_pickMode": Array(14, "g_pickMode"),
        }
        for i in range(10):
            self.scope["g_cClaimBtn"].set(i, 700 + i)
        self.scope["g_pickMode"].set(1, 3)
        self.scope["g_pickMode"].set(2, 3)
        self.funcs: dict = {}
        self._install_leaf_stubs()
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)

    # ── 叶子替身 ─────────────────────────────────────────────────
    def _install_leaf_stubs(self) -> None:
        self.funcs["BOTC_RoleIsCustom"] = lambda r: CUSTOM_MIN <= r <= CUSTOM_MAX
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        # 【角色名显示访问器】声称文案本身不展开双色标签（展开规则由
        # tools/tests/test_custom_role_gradient.py 覆盖），这里只要原样拿回名字。
        self.funcs["BOTC_RoleNameStyled"] = lambda r: self.scope["g_roleName"].get(r)
        self.funcs["PlayerGroupSingle"] = lambda p: p
        self.funcs["StringToText"] = lambda s: s
        self.funcs["TextWithColor"] = lambda s, c: s
        self.funcs["IntToString"] = lambda v: str(v)
        self.funcs["BOTC_NightIconName"] = lambda r: f"night{r}"
        self.funcs["BOTC_RoleTeamColor"] = lambda r: 0
        self.funcs["BOTC_NameStr"] = lambda seat: f"座位{seat}"
        self.funcs["BOTC_PosOf"] = lambda p: p
        self.funcs["BOTC_BoardManualOnly"] = lambda: False
        self.funcs["BOTC_PublicDead"] = lambda seat: False
        self.funcs["BOTC_DeclareCdBlocked"] = self._cd_blocked
        self.funcs["BOTC_DeclareCdSet"] = self._cd_set
        self.funcs["BOTC_DeclareRender"] = lambda: None
        self.funcs["BOTC_NoticeSub"] = self._notice
        self.funcs["BOTC_Notice"] = self._notice
        self.funcs["BOTC_PmStore"] = self._pm
        self.funcs["BOTC_PubAnnounce"] = self._pub
        self.funcs["DialogSetVisible"] = lambda dlg, grp, show: None
        self.funcs["DialogIsVisible"] = lambda dlg, p: True
        self.funcs["DialogControlSetVisible"] = self._set_visible
        self.funcs["DialogControlSetPosition"] = self._set_position
        self.funcs["DialogControlSetSize"] = lambda ctl, grp, w, h: None
        self.funcs["libNtve_gf_SetDialogItemImage"] = lambda ctl, img, grp: None
        self.funcs["libNtve_gf_SetDialogItemText"] = self._set_text
        self.funcs["libNtve_gf_SetDialogItemStyle"] = lambda ctl, style, grp: None
        self.funcs["libNtve_gf_SetDialogItemAcceptMouse"] = lambda ctl, ok, grp: None

    def _cd_blocked(self, p: int) -> bool:
        self.calls.append("cdBlocked")
        return bool(self.scope.get("_cd_blocked", False))

    def _cd_set(self, p: int) -> None:
        self.calls.append("cdSet")

    def _notice(self, p: int, s: str) -> None:
        self.notices.append(s)

    def _pm(self, p: int, s: str) -> None:
        self.pms.append(s)

    def _pub(self, s: str) -> None:
        self.pubs.append(s)

    def _set_visible(self, ctl, grp, show) -> None:
        self.visible[(grp, ctl)] = bool(show)

    def _set_position(self, ctl, grp, anchor, x, y) -> None:
        self.position[(grp, ctl)] = (x, y)

    def _set_text(self, ctl, text, grp) -> None:
        self.text[ctl] = text

    def _real(self, name: str):
        params = function_params(name)
        body = function_code(name)

        def wrapper(*args):
            return run_function_body(body, self.scope, self.funcs, params=params, args=args)

        return wrapper

    def call(self, name: str, *args):
        if name not in self.funcs:
            self.funcs[name] = self._real(name)
        return self.funcs[name](*args)

    # ── 便捷操作 ─────────────────────────────────────────────────
    def add_role(self, r: int, name: str, team: int = 0, claim: bool = False, selected: bool = True) -> None:
        self.scope["g_roleName"].set(r, name)
        self.scope["g_roleTeam"].set(r, team)
        self.scope["g_cRoleClaim"].set(r, claim)
        self.scope["g_csel"].set(r, selected)
        n = self.scope["g_boardRoleN"].get(7)
        if selected and n < 256:
            self.scope["g_boardRole"].set((7 * 256) + n, r)
            self.scope["g_boardRoleN"].set(7, n + 1)

    def shown_slots(self, p: int = TELLER) -> list[tuple[int, int, int]]:
        out = []
        for i in range(10):
            ctl = self.scope["g_cClaimBtn"].get(i)
            if self.visible.get((p, ctl)):
                out.append((i, ctl, self.scope["g_cClaimSlotRole"].get((p * 10) + i)))
        return out


class ClaimablePureFunctionTests(unittest.TestCase):
    def test_custom_role_with_name_and_team_0_to_3(self) -> None:
        h = Harness()
        for team in (0, 1, 2, 3):
            with self.subTest(team=team):
                h.add_role(301, "自定义甲", team)
                self.assertTrue(h.call("BOTC_CustomRoleClaimable", 301))

    def test_legend_and_miracle_are_rejected(self) -> None:
        h = Harness()
        for team in (4, 5):
            with self.subTest(team=team):
                h.add_role(302, "自定义传奇", team, claim=True)
                self.assertFalse(h.call("BOTC_CustomRoleClaimable", 302))
                self.assertFalse(h.call("BOTC_CustomRoleClaimOn", 302))

    def test_empty_name_and_builtin_are_rejected(self) -> None:
        h = Harness()
        # Galaxy 里未赋值的 string 是 null，null 与 "" 都算空槽；解释器只有 ""，这里显式置空。
        h.scope["g_roleName"].set(350, "")
        h.scope["g_roleTeam"].set(350, 0)
        h.scope["g_cRoleClaim"].set(350, True)
        self.assertFalse(h.call("BOTC_CustomRoleClaimable", 350))
        h.add_role(5, "占卜师", 0, claim=True)
        self.assertFalse(h.call("BOTC_CustomRoleClaimable", 5))

    def test_claim_on_requires_both_switch_and_claimable(self) -> None:
        h = Harness()
        h.add_role(310, "自定义乙", 2, claim=True)
        self.assertTrue(h.call("BOTC_CustomRoleClaimOn", 310))
        h.add_role(311, "自定义丙", 2, claim=False)
        self.assertFalse(h.call("BOTC_CustomRoleClaimOn", 311))


class InScriptTests(unittest.TestCase):
    def test_only_board_7_and_selected(self) -> None:
        h = Harness()
        h.add_role(301, "自定义甲", 0, claim=True)
        self.assertTrue(h.call("BOTC_CClaimInScript", 301))
        h.scope["g_csel"].set(301, False)
        self.assertFalse(h.call("BOTC_CClaimInScript", 301))
        h.scope["g_csel"].set(301, True)
        h.scope["g_board"] = 3
        self.assertFalse(h.call("BOTC_CClaimInScript", 301))

    def test_script_count_only_counts_selected_and_on(self) -> None:
        h = Harness()
        h.add_role(301, "甲", 0, claim=True)
        h.add_role(302, "乙", 1, claim=True, selected=False)
        h.add_role(303, "丙", 2, claim=False)
        h.add_role(304, "丁", 4, claim=True)
        self.assertEqual(h.call("BOTC_CClaimScriptCount"), 1)


class LabelTests(unittest.TestCase):
    def test_unique_name_gets_plain_suffix(self) -> None:
        h = Harness()
        h.add_role(301, "占卜师", 0, claim=True)
        h.add_role(5, "占卜师二", 0)
        self.assertEqual(h.call("BOTC_CustomClaimLabel", 301), "占卜师（自定义）")

    def test_duplicate_with_builtin_adds_role_id(self) -> None:
        h = Harness()
        h.add_role(301, "占卜师", 0, claim=True)
        h.add_role(5, "占卜师", 0)
        self.assertEqual(h.call("BOTC_CustomClaimLabel", 301), "占卜师（自定义 301）")

    def test_duplicate_with_other_custom_adds_role_id(self) -> None:
        h = Harness()
        h.add_role(301, "同名角色", 0, claim=True)
        h.add_role(302, "同名角色", 1, claim=True)
        self.assertEqual(h.call("BOTC_CustomClaimLabel", 301), "同名角色（自定义 301）")
        self.assertEqual(h.call("BOTC_CustomClaimLabel", 302), "同名角色（自定义 302）")

    def test_duplicate_outside_script_does_not_matter(self) -> None:
        h = Harness()
        h.add_role(301, "同名角色", 0, claim=True)
        h.add_role(302, "同名角色", 1, claim=True, selected=False)
        self.assertEqual(h.call("BOTC_CustomClaimLabel", 301), "同名角色（自定义）")


class RenderTests(unittest.TestCase):
    def test_ten_slots_ascending_and_legend_ignored(self) -> None:
        h = Harness()
        for i in range(12):
            h.add_role(400 - i, f"自定义{400 - i}", 0, claim=True)
        h.add_role(399, "传奇", 4, claim=True)
        self.assertEqual(h.call("BOTC_CClaimRender", TELLER), 10)
        roles = [role for _, _, role in h.shown_slots()]
        self.assertEqual(roles, list(range(389, 399)))          # 角色 ID 升序前 10 条
        for i in range(10):
            ctl = h.scope["g_cClaimBtn"].get(i)
            self.assertEqual(h.position[(TELLER, ctl)], (55 + (i * 105), 338))

    def test_overflow_hints_teller_only_once(self) -> None:
        h = Harness()
        for i in range(11):
            h.add_role(301 + i, f"自定义{301 + i}", 0, claim=True)
        h.call("BOTC_CClaimRender", TELLER)
        self.assertEqual(len(h.pms), 1)
        self.assertIn("超过 10 个上限", h.pms[0])
        h.call("BOTC_CClaimRender", TELLER)
        self.assertEqual(len(h.pms), 1)                          # 第二次不再刷屏

    def test_hidden_entries_are_cleared(self) -> None:
        h = Harness()
        h.add_role(301, "甲", 0, claim=True)
        h.call("BOTC_CClaimRender", TELLER)
        h.scope["g_cRoleClaim"].set(301, False)
        self.assertEqual(h.call("BOTC_CClaimRender", TELLER), 0)
        self.assertEqual(h.shown_slots(), [])

    def test_unselected_custom_role_not_shown(self) -> None:
        h = Harness()
        h.add_role(301, "甲", 0, claim=True, selected=False)
        self.assertEqual(h.call("BOTC_CClaimRender", TELLER), 0)


class ClaimDoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.h = Harness()
        self.h.add_role(301, "甲", 0, claim=True)

    def test_one_click_announces_and_marks_day(self) -> None:
        h = self.h
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(len(h.pubs), 1)
        self.assertIn("公开声称自己是【甲（自定义）】", h.pubs[0])
        self.assertEqual(len(h.pms), 1)
        self.assertIn("公开声称自己是【甲（自定义）】", h.pms[0])
        self.assertIn("cdSet", h.calls)
        self.assertEqual(h.scope["g_cClaimDay"].get((TELLER * 200) + 0), 1)

    def test_same_role_same_day_blocked_next_day_resets(self) -> None:
        h = self.h
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(len(h.pubs), 1)
        self.assertTrue(any("每人每角色每天只能声称一次" in s for s in h.notices), h.notices)
        h.scope["g_dayNum"] = 2
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(len(h.pubs), 2)

    def test_different_roles_count_separately(self) -> None:
        h = self.h
        h.add_role(302, "乙", 1, claim=True)
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        h.call("BOTC_CustomClaimDo", TELLER, 302)
        self.assertEqual(len(h.pubs), 2)

    def test_cooldown_blocks_without_marking_day(self) -> None:
        h = self.h
        h.scope["_cd_blocked"] = True
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(h.pubs, [])
        self.assertEqual(h.scope["g_cClaimDay"].get((TELLER * 200) + 0), 0)

    def test_nomination_phase_still_available(self) -> None:
        h = self.h
        h.scope["g_phase"] = 3
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(len(h.pubs), 1)

    def test_night_and_fiddler_discussion_blocked(self) -> None:
        h = self.h
        h.scope["g_isNight"] = True
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(h.pubs, [])
        h.scope["g_isNight"] = False
        h.scope["g_fidStage"] = 3
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(h.pubs, [])

    def test_manual_board_no_longer_blocks_claim(self) -> None:
        # 2026-12-26：板 18 的声称与其它剧本完全一致，自定义角色声称（本入口只属于自定义剧本 7）
        # 不再维护板 18 专用拦截，以免出现第二套「只发公聊」的口径。
        h = self.h
        h.funcs["BOTC_BoardManualOnly"] = lambda: True
        h.call("BOTC_CustomClaimDo", TELLER, 301)
        self.assertEqual(len(h.pubs), 1, h.pubs)
        self.assertFalse(any("毕业考试" in s for s in h.notices), h.notices)

    def test_does_not_touch_grim_or_tokens(self) -> None:
        body = function_body("BOTC_CustomClaimDo")
        for forbidden in ("BOTC_SetSeatRole", "BOTC_GrimRender", "g_tokOn", "BOTC_Boffin", "g_mark"):
            self.assertNotIn(forbidden, body, forbidden)


class ClickTests(unittest.TestCase):
    def setUp(self) -> None:
        self.h = Harness()
        self.h.add_role(301, "甲", 0, claim=True)

    def test_click_reads_player_snapshot(self) -> None:
        h = self.h
        h.scope["g_cClaimSlotRole"].set((TELLER * 10) + 4, 301)
        self.assertTrue(h.call("BOTC_CustomClaimClick", TELLER, 700 + 4))
        self.assertEqual(len(h.pubs), 1)

    def test_click_ignored_when_panel_not_declare_mode(self) -> None:
        h = self.h
        h.scope["g_cClaimSlotRole"].set((TELLER * 10) + 4, 301)
        h.scope["g_pickMode"].set(TELLER, 0)
        self.assertTrue(h.call("BOTC_CustomClaimClick", TELLER, 700 + 4))
        self.assertEqual(h.pubs, [])

    def test_unrelated_control_is_not_swallowed(self) -> None:
        self.assertFalse(self.h.call("BOTC_CustomClaimClick", TELLER, 12345))


class SourceWiringTests(unittest.TestCase):
    def test_third_row_is_independent_from_grid_slots(self) -> None:
        body = function_body("BOTC_BuildCClaimRow")
        self.assertNotIn("g_pickBtn", body)
        self.assertNotIn("g_gridSlot", body)
        self.assertIn("y = 338;", body)
        self.assertIn("i * 105", body)

    def test_title_uses_counts(self) -> None:
        raw = function_raw("BOTC_DeclareOpen")
        self.assertIn('"声称一个身份（内置 " + IntToString(cc) + " 项 / 自定义 " + IntToString(cn) + " 项）"', raw)
        self.assertIn('"本局没有可以公开声称的角色"', raw)
        self.assertIn("cn = BOTC_CClaimRender(p);", raw)

    def test_click_dispatch_before_phase_branches(self) -> None:
        body = function_body("BOTC_ClickDo")
        claim = body.index("BOTC_CustomClaimClick(p, c)")
        self.assertLess(claim, body.index("if (g_phase != 0) {"))

    def test_editor_toggle_only_team_0_to_3(self) -> None:
        body = function_body("BOTC_CMgrClaimRefresh")
        self.assertIn("t >= 0 && t <= 3", body)
        self.assertIn("BOTC_CustomRoleClaimable(g_cMgrSel)", body)
        switch = function_body("BOTC_CustomClick")
        self.assertNotIn("g_cMgrClaimBtn", switch)             # 编辑器路由不串到剧本页

    def test_legend_switch_resets_claim(self) -> None:
        body = function_body("BOTC_CMgrClick")
        self.assertIn("if (tm == 4 || tm == 5) {", body)
        self.assertIn("g_cRoleClaim[g_cMgrSel] = false;", body)

    def test_ten_limit_message_and_count(self) -> None:
        body = function_body("BOTC_CMgrClick")
        self.assertIn("BOTC_CClaimScriptCount() >= 10", body)
        self.assertIn("本剧本最多 10 个自定义角色可开放声称，请先取消一个", function_raw("BOTC_CMgrClick"))

    def test_bank_key_written_read_and_removed(self) -> None:
        save = function_raw("BOTC_CRolesSaveBank")
        self.assertIn('k = "cl" + IntToString(r);', save)
        self.assertIn("if (g_cRoleClaim[r] && BOTC_CustomRoleClaimable(r))", save)
        load = function_raw("BOTC_CRolesLoadBank")
        self.assertIn('k = "cl" + IntToString(keyIdx);', load)
        self.assertIn("g_cRoleClaim[r] = false;", load)
        self.assertIn("if (!BOTC_CustomRoleClaimable(r)) {", load)
        # 清空槽位 / 删除角色 / 旧键迁移都删 cl
        self.assertIn('BankKeyRemove(bk, sec, "cl" + IntToString(r));', save)
        self.assertIn('BankKeyRemove(bk, BOTC_CRoleSection(), "cl" + IntToString(r));', function_raw("BOTC_CMgrDelete"))
        self.assertIn('"cl" + IntToString(slot)', function_raw("BOTC_CRoleBankClearLegacy"))

    def test_pick_filter_hides_claim_row(self) -> None:
        body = function_body("BOTC_PickFilter")
        self.assertIn("g_cClaimBtn[q]", body)
        self.assertIn("g_cClaimSlotRole[(p * 10) + q] = -1;", body)

    def test_new_game_resets_daily_marks(self) -> None:
        body = function_body("BOTC_ResetGameVars")
        self.assertIn("for (i = 0; i < 2801; i += 1) {", body)
        self.assertIn("g_cClaimDay[i] = -1;", body)
        self.assertIn("g_cClaimOverflowHinted = false;", body)


if __name__ == "__main__":
    unittest.main()
