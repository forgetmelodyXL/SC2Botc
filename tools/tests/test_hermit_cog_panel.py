"""隐士（174）与认知偏差的三条入口回归（2026-12-26）。

用户口径：
  ① 剧本同时有隐士和酒鬼 / 疯子时，说书人点玩家座位的角色标记面板里，
     「认知偏差」多一枚「隐士」。
  ② 麻脸巫婆把玩家变成隐士时，要像变酒鬼 / 疯子那样先弹认知偏差面板；
     带认知偏差的隐士换到别的座位后仍是「带 179 的认知偏差隐士」，
     不能把接手的那名玩家显示成没有认知偏差的普通隐士。
  ③ 说书人点玩家座位直接把身份改成隐士时，同样先弹认知偏差面板。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
面板显隐、点击分发与调用顺序用原文断言锁定，避免另抄一份算法。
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
    3: 0,      # 厨师（镇民）
    111: 3,    # 堤丰之首（恶魔）
    112: 2,    # 小怪宝（爪牙）
    14: 1,     # 酒鬼（外来者）
    38: 1,     # 疯子（外来者）
    118: 0,    # 悟道者（镇民）
    174: 1,    # 隐士（外来者）
}

# 认知偏差面板前四枚对应的 token（与 BOTC_PickCogTok 一致）
COG_TOK = {0: 8, 1: 49, 2: 140, 3: 118}


def load_script() -> str:
    # 用 read_bytes 读，保留 CRLF：原文断言里有跨行片段
    return SCRIPT.read_bytes().decode("utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。"""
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


class _Board:
    """当前剧本（g_boardRole）的测试替身。"""

    def __init__(self, roles: list[int]) -> None:
        self.roles = list(roles)

    def has(self, r: int) -> bool:
        return r in self.roles


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


_ROLE_OK_BODY: str | None = None
_APPLY_BODY: str | None = None


def hermit_role_ok_body() -> str:
    """BOTC_PickCogHermitRoleOk() 的可执行函数体（多处复用，只解析一次）。"""
    global _ROLE_OK_BODY
    if _ROLE_OK_BODY is None:
        _ROLE_OK_BODY = function_body(load_script(), "BOTC_PickCogHermitRoleOk", clean=False)
    return _ROLE_OK_BODY


def hermit_apply_body() -> str:
    """BOTC_PickCogHermitApply() 的可执行函数体（只解析一次）。"""
    global _APPLY_BODY
    if _APPLY_BODY is None:
        _APPLY_BODY = function_body(load_script(), "BOTC_PickCogHermitApply", clean=False)
    return _APPLY_BODY


def hermit_panel_scope(
    roles: list[int], seat: int = 7, mark: int = 1, believe: int = -1
) -> tuple[dict, dict, Array, Array, _Recorder]:
    """面板第 5 枚「隐士」相关函数的执行作用域。"""
    tokens = Array(14 * 14 * 256, "g_tokOn")
    marks = Array(14 * 14, "g_mark")
    marks.set((1 * 14) + seat, mark)
    believe_arr = Array(14, "g_hermitBelieveRole")
    for i in range(14):
        believe_arr.set(i, -1)
    believe_arr.set(seat, believe)
    pick_mode = Array(14, "g_pickMode")
    pick_who = Array(14, "g_pickWho")
    pick_who.set(1, seat)
    names = Array(1001, "g_roleName")
    for r in TEAM_OF:
        names.set(r, r)
    pm = _Recorder()
    board = _Board(roles)
    scope = {
        "g_teller": 1,
        "g_tokOn": tokens,
        "g_mark": marks,
        "g_hermitSeat": 0,
        "g_hermitBelieveRole": believe_arr,
        "g_pickMode": pick_mode,
        "g_pickWho": pick_who,
        "g_pickCogPending": -1,
        "g_pickCogSeat": 0,
        "g_roleName": names,
        "c_messageAreaSubtitle": 0,
    }
    funcs = {
        "BOTC_BoardHasRole": board.has,
        "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
        "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
        "BOTC_PickCogTok": lambda k: COG_TOK.get(k, -1),
        "BOTC_GrimRender": _Recorder(),
        "BOTC_PickCogRender": _Recorder(),
        "BOTC_PmStore": pm,
        "BOTC_PmOff": lambda: False,
        "BOTC_Notice": _Recorder(),
        "BOTC_NameStr": lambda q: "玩家",
        "UIDisplayMessage": _Recorder(),
        "BOTC_SysSubText": lambda text: text,
        "PlayerGroupSingle": lambda p: p,
        # 以为的角色过滤器跑真实函数体（阵营 / 剧本 / 嵌套认知三条判断只有一份）
        "BOTC_PickCogHermitRoleOk": lambda role: bool(
            run_function_body(
                hermit_role_ok_body(),
                {},
                {
                    "BOTC_BoardHasRole": board.has,
                    "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
                    "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
                },
                params=["role"],
                args=[role],
            )
        ),
        "BOTC_PickCogHermitDenyMsg": lambda: "deny",
        # 点击结算跑真实的 BOTC_PickCogHermitApply（打 179 + 同步两条隐士记录）
        "BOTC_PickCogHermitApply": lambda s, r: run_function_body(
            hermit_apply_body(), scope, funcs, params=["seat", "role"], args=[s, r]
        ),
    }
    return scope, funcs, tokens, believe_arr, pm


class HermitCogPanelTests(unittest.TestCase):
    """① 认知偏差面板多一枚「隐士」，只在剧本同时有隐士与酒鬼 / 疯子时出现。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.panel_body = function_body(cls.text, "BOTC_PickCogHermitPanelOn", clean=False)
        cls.role_ok_body = function_body(cls.text, "BOTC_PickCogHermitRoleOk", clean=False)
        cls.apply_body = function_body(cls.text, "BOTC_PickCogHermitApply", clean=False)
        cls.toggle_body = function_body(cls.text, "BOTC_PickCogHermitToggle", clean=False)
        cls.pending_body = function_body(cls.text, "BOTC_PickCogApplyPending")

    # ── 控件与分发 ─────────────────────────────────────────────
    def test_button_array_has_five_slots(self) -> None:
        self.assertIn("int[5]      g_pickCogBtn;", self.text)

    def test_build_creates_five_buttons(self) -> None:
        build = function_body(self.text, "BOTC_BuildPick", clean=False)
        self.assertIn("for (j = 0; j < 5; j += 1) {", build)
        self.assertEqual(build.count("g_pickCogBtn[j] = BOTC_NewButton"), 1)

    def test_click_dispatch_handles_fifth_in_both_sections(self) -> None:
        self.assertEqual(self.text.count("if (c == g_pickCogBtn[4]) {"), 2)
        self.assertEqual(self.text.count("BOTC_PickCogToggle(4);"), 2)

    def test_render_uses_hermit_token_and_visibility(self) -> None:
        render = function_body(self.text, "BOTC_PickCogRender", clean=False)
        # 前四枚的判定保持原样，只把「全部隐藏」扩到第 5 枚
        self.assertIn("for (k = 0; k < 4; k += 1) {", render)
        self.assertIn("for (k = 0; k < 5; k += 1) {", render)
        self.assertIn("BOTC_PickCogHermitPanelOn()", render)
        self.assertIn("g_tokOn[base + 179]", render)
        self.assertIn("隐士", render)

    def test_toggle_routes_hermit_before_token_mutex(self) -> None:
        toggle = function_body(self.text, "BOTC_PickCogToggle")
        start = toggle.index("if (k == 4) {")
        self.assertLess(start, toggle.index("t = BOTC_PickCogTok(k);"))
        self.assertIn("BOTC_PickCogHermitToggle();", toggle[start:])

    # ── 显隐条件 ──────────────────────────────────────────────
    def run_panel(self, roles: list[int]) -> bool:
        board = _Board(roles)
        return bool(run_function_body(self.panel_body, {}, {"BOTC_BoardHasRole": board.has}))

    def test_panel_on_only_with_hermit_and_cognitive_role(self) -> None:
        self.assertTrue(self.run_panel([14, 174]))        # 隐士 + 酒鬼
        self.assertTrue(self.run_panel([38, 174]))        # 隐士 + 疯子
        self.assertTrue(self.run_panel([14, 38, 174]))    # 隐士 + 酒鬼 + 疯子（21 号板）
        self.assertFalse(self.run_panel([174]))           # 只有隐士 = 普通隐士
        self.assertFalse(self.run_panel([14, 38]))        # 没有隐士

    def test_panel_visibility_does_not_roll_dice(self) -> None:
        # 渲染阶段不能消耗随机数：显隐判定只看剧本里有没有这三张
        self.assertNotIn("BOTC_HermitCogKind", self.panel_body)
        self.assertNotIn("RandomInt", self.panel_body)

    # ── 以为的角色过滤器 ───────────────────────────────────────
    def run_role_ok(self, roles: list[int], role: int) -> bool:
        board = _Board(roles)
        funcs = {
            "BOTC_BoardHasRole": board.has,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
        }
        return bool(
            run_function_body(self.role_ok_body, {}, funcs, params=["role"], args=[role])
        )

    def test_role_filter_follows_cognition_kind(self) -> None:
        self.assertTrue(self.run_role_ok([14, 174], 0))       # 酒鬼认知 → 镇民
        self.assertFalse(self.run_role_ok([14, 174], 111))    # 不能以为自己是恶魔
        self.assertTrue(self.run_role_ok([38, 174], 111))     # 疯子认知 → 恶魔
        self.assertFalse(self.run_role_ok([38, 174], 0))
        self.assertTrue(self.run_role_ok([14, 38, 174], 0))   # 板 21：两种都行
        self.assertTrue(self.run_role_ok([14, 38, 174], 111))

    def test_nested_cognition_and_self_are_rejected(self) -> None:
        for role in (118, 174, 14, 38, 15):
            with self.subTest(role=role):
                self.assertFalse(self.run_role_ok([14, 38, 174], role))

    def test_deny_message_matches_script_kind(self) -> None:
        self.assertIn("「隐士」的酒鬼认知只能以为自己是镇民。", self.text)
        self.assertIn("「隐士」的疯子认知只能以为自己是恶魔。", self.text)
        self.assertIn("「隐士」的认知偏差只能以为自己是镇民或恶魔。", self.text)

    # ── 打标记 / 撤标记 ───────────────────────────────────────
    def test_apply_places_token_179_and_believe_role(self) -> None:
        scope, funcs, tokens, believe, pm = hermit_panel_scope([14, 174], mark=1)
        tokens.set(((1 * 14) + 7) * 256 + 8, True)        # 预置一枚旧的「是酒鬼」
        run_function_body(self.apply_body, scope, funcs, params=["seat", "role"], args=[7, 0])
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 8))   # 隐士只打 179
        self.assertEqual(scope["g_hermitSeat"], 7)
        self.assertEqual(believe.get(7), 0)
        self.assertTrue(pm.calls)

    def test_apply_rejects_role_outside_cognition_team(self) -> None:
        scope, funcs, tokens, believe, _ = hermit_panel_scope([14, 174], mark=111 + 1)
        run_function_body(self.apply_body, scope, funcs, params=["seat", "role"], args=[7, 111])
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 0)
        self.assertEqual(believe.get(7), -1)

    def test_toggle_off_removes_token_and_records(self) -> None:
        scope, funcs, tokens, believe, _ = hermit_panel_scope([14, 174], believe=0)
        tokens.set(((1 * 14) + 7) * 256 + 179, True)
        scope["g_hermitSeat"] = 7
        run_function_body(self.toggle_body, scope, funcs)
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 0)
        self.assertEqual(believe.get(7), -1)

    def test_toggle_with_role_marks_hermit(self) -> None:
        scope, funcs, tokens, believe, _ = hermit_panel_scope([14, 174], mark=1)
        run_function_body(self.toggle_body, scope, funcs)
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 7)
        self.assertEqual(believe.get(7), 0)

    def test_toggle_without_role_waits_for_the_grid(self) -> None:
        scope, funcs, tokens, _, _ = hermit_panel_scope([14, 174], mark=0)
        run_function_body(self.toggle_body, scope, funcs)
        self.assertEqual(scope["g_pickCogPending"], 4)
        self.assertEqual(scope["g_pickCogSeat"], 7)
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 179))

    def test_toggle_denies_mismatched_team(self) -> None:
        scope, funcs, tokens, _, _ = hermit_panel_scope([14, 174], mark=111 + 1)
        run_function_body(self.toggle_body, scope, funcs)
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 179))
        self.assertEqual(scope["g_hermitSeat"], 0)

    def test_pending_apply_routes_hermit(self) -> None:
        scope, funcs, _, _, _ = hermit_panel_scope([14, 174], mark=0)
        scope["g_pickCogPending"] = 4
        applied: list[tuple] = []
        funcs["BOTC_PickCogHermitApply"] = lambda seat, role: applied.append((seat, role))
        run_function_body(self.pending_body, scope, funcs, params=["seat", "role"], args=[7, 0])
        self.assertEqual(applied, [(7, 0)])

    def test_pending_apply_rejects_mismatched_team(self) -> None:
        scope, funcs, _, _, _ = hermit_panel_scope([14, 174], mark=0)
        scope["g_pickCogPending"] = 4
        applied: list[tuple] = []
        funcs["BOTC_PickCogHermitApply"] = lambda seat, role: applied.append((seat, role))
        run_function_body(self.pending_body, scope, funcs, params=["seat", "role"], args=[7, 111])
        self.assertEqual(applied, [])

    def test_pending_is_settled_after_the_role_lands(self) -> None:
        body = function_body(self.text, "BOTC_PickChoose", clean=False)
        write = body.index("BOTC_SetSeatRole(ob, g_pickWho[ob], idx);")
        apply_at = body.index("BOTC_PickCogApplyPending(g_pickWho[ob], idx);", write)
        self.assertLess(write, apply_at, "先点后选必须等身份落地之后再结算")


class HagHermitCognitionTests(unittest.TestCase):
    """② 麻脸巫婆创造隐士：先弹认知偏差面板，再落身份；只打「是隐士」179。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_hermit_branch_opens_believe_panel_before_role_write(self) -> None:
        body = function_body(self.text, "BOTC_HagApplyReal", clean=False)
        start = body.index("if (role == 174) {")
        popup = body.index("BOTC_HagBelieveOpen(who, 175);", start)
        write = body.index("g_seatFirstNight[who] = g_nightNum;", start)
        block = body[start:popup]
        self.assertIn("cogKind = BOTC_HermitCogKind();", block)
        self.assertIn("BOTC_HagBelieveOpen(who, 174);", block)   # 酒鬼认知
        self.assertLess(popup, write, "认知偏差面板必须排在身份落地之前")
        self.assertLess(body.index("BOTC_HagBelieveOpen(who, 174);", start), write)

    def test_believe_panel_writes_only_token_179(self) -> None:
        body = function_body(self.text, "BOTC_HagBelieve", clean=False)
        start = body.index("else if (kind == 174 || kind == 175) {")
        block = body[start : body.index("else {", start)]
        self.assertIn("+ 179] = true;", block)
        self.assertIn("g_hermitSeat = who;", block)
        self.assertIn("g_hermitBelieveRole[who] = role;", block)
        self.assertNotIn("+ 8] = true;", block)
        self.assertNotIn("+ 49] = true;", block)

    def test_hermit_picker_lists_townsfolk_or_demons(self) -> None:
        body = function_body(self.text, "BOTC_HagBelieveOpen", clean=False)
        self.assertIn("if (kind == 38 || kind == 175) {", body)
        self.assertIn("g_pickTeam = 3;", body)
        self.assertIn("if (kind == 14 || kind == 174) {", body)


class ManualHermitPickTests(unittest.TestCase):
    """③ 魔典手改身份为隐士：同样先弹认知偏差面板。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_pick_choose_opens_cog_panel_for_hermit(self) -> None:
        body = function_body(self.text, "BOTC_PickChoose", clean=False)
        start = body.index("else if (idx == 174) {")
        block = body[start : start + 400]
        self.assertIn("cogKind = BOTC_HermitCogKind();", block)
        self.assertIn("g_cogManualKind = cogKind;", block)
        open_at = body.index("BOTC_CogPickOpen(g_pickWho[ob], cogKind);", start)
        write = body.index("BOTC_SetSeatRole(ob, g_pickWho[ob], idx);", start)
        self.assertLess(open_at, write, "认知偏差面板必须排在身份落地之前")
        self.assertLess(body.index("g_cogManualOldRole = g_mark[", start), open_at)

    def test_drunk_and_lunatic_keep_the_same_entry(self) -> None:
        body = function_body(self.text, "BOTC_PickChoose")
        self.assertIn("if (idx == 14) { cogKind = 0; }", body)
        self.assertIn("else if (idx == 38) { cogKind = 1; }", body)

    def test_cancel_reverts_and_clears_hermit_records(self) -> None:
        body = function_body(self.text, "BOTC_PickChoose", clean=False)
        cancel = body.index("if (cogKind == 4 || cogKind == 5) {")
        block = body[cancel : cancel + 400]
        self.assertIn("g_tokOn[base + 179] = false;", block)
        self.assertIn("g_hermitSeat = 0;", block)
        self.assertIn("g_hermitBelieveRole[cogSeat] = -1;", block)


class HermitSeatSwapTests(unittest.TestCase):
    """② 带认知偏差的隐士换座后仍是认知偏差隐士，不会把接手者变成普通隐士。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.runtime = function_body(cls.text, "BOTC_SwapPerSeatRuntime", clean=False)

    def remap_block(self) -> str:
        start = self.runtime.index("if (g_hermitSeat == x) {")
        end = self.runtime.index("g_hermitSeat = x; } }", start) + len("g_hermitSeat = x; } }")
        return self.runtime[start:end]

    def test_runtime_swaps_records_and_remaps_seat(self) -> None:
        self.assertIn("g_hermitBelieveRole[x] = g_hermitBelieveRole[y];", self.runtime)
        self.assertIn("if (g_hermitSeat == x) { g_hermitSeat = y; }", self.runtime)
        self.assertIn("if (g_hermitSeat == y) { g_hermitSeat = x; }", self.runtime)

    def test_remap_runs_both_directions_and_leaves_others(self) -> None:
        block = self.remap_block()
        for start, expected in ((7, 9), (9, 7), (5, 5), (0, 0)):
            with self.subTest(start=start):
                scope = {"g_hermitSeat": start, "x": 7, "y": 9}
                run_function_body(block, scope, {})
                self.assertEqual(scope["g_hermitSeat"], expected)

    def test_both_swap_entries_use_the_runtime_helper(self) -> None:
        swap = function_body(self.text, "BOTC_SeatSwap")
        handover = function_body(self.text, "BOTC_TellerHandover")
        self.assertIn("BOTC_SwapPerSeatRuntime(x, y);", swap)
        self.assertIn("BOTC_SwapPerSeatRuntime(posOld, seat);", handover)

    def test_tokens_and_marks_travel_with_the_seat(self) -> None:
        swap = function_body(self.text, "BOTC_SeatSwap")
        self.assertIn("ib = g_mark[(ob * 14) + x];", swap)
        self.assertIn(
            "g_tokOn[(((ob * 14) + x) * 256) + t] = g_tokOn[(((ob * 14) + y) * 256) + t];",
            swap,
        )

    def test_true_role_reads_hermit_seat_before_token(self) -> None:
        # 旧格子被读成 174 的根因就是这条优先判定：换座时必须同步 g_hermitSeat
        body = function_body(self.text, "BOTC_SeatTrueRole")
        self.assertIn("if (q == g_hermitSeat && g_hermitSeat > 0) {", body)
        self.assertLess(body.index("if (q == g_hermitSeat"), body.index("+ 179])"))


if __name__ == "__main__":
    unittest.main()
