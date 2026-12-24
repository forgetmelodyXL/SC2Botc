"""认知互斥审计（2026-12-24）：悟道者（118）与酒鬼 / 疯子 / 提线木偶 / 隐士的七项互斥。

用户口径：118 是镇民（team 0），光靠阵营过滤挡不住，所以下面每个手动 / 自动入口都要单独排：
  ① BOTC_PickCogAllowed：k = 0 / 3 不得命中 118，k = 2 不得命中「含 14 / 38 剧本里的 174」；
  ② BOTC_CogTokenPlaceErr：开局校验补三条互斥，旧状态 / 手改状态也拦；
  ③ BOTC_PickModeRoleAllowed 模式 9 / 16：借用 14 / 38 / 118 时共用同一条认知皮黑名单；
  ④ BOTC_MarionetteFakeRole：兜底池与主池同口径，排除 118 / 73；
  ⑤ 模式 26 + BOTC_WudOutsiderPick：悟道者首夜「以为的外来者」排除 174；
  ⑥ BOTC_HagBelieve 的 118 分支：面板越权兜底；
  ⑦ BOTC_SeatTrueRole 的 174 兜底：哲学家借悟道者不得被读成真隐士；
  ⑧ 随机发牌里酒鬼认知皮抽到 118 时改为重抽，不留空。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
调用点与顺序用原文断言锁定，避免另抄一份算法。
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
    1: 0,      # 图书管理员（镇民）
    3: 0,      # 厨师（镇民）
    8: 1,      # 管家（外来者）
    14: 1,     # 酒鬼（外来者）
    15: 1,     # 陌客（外来者）
    38: 1,     # 疯子（外来者）
    56: 0,     # 哲学家（镇民）
    73: 0,     # 失忆者（镇民）
    93: 2,     # 提线木偶（爪牙）
    105: 0,    # 村夫（镇民）
    111: 3,    # 堤丰之首（恶魔）
    118: 0,    # 悟道者（镇民）
    174: 1,    # 隐士（外来者）
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串内容）。"""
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


def strip_comments(text: str) -> str:
    """只去注释、保留字符串字面量（galaxy_lite 需要真实文案做断言）。"""
    out: list[str] = []
    index = 0
    in_string = False
    escaped = False
    while index < len(text):
        char = text[index]
        following = text[index + 1] if index + 1 < len(text) else "\0"
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and following == "/":
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and following == "*":
            index += 2
            while index < len(text) - 1 and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def executable_body(source: str, name: str) -> str:
    """取函数体原文、只去注释（保留字符串字面量），供 galaxy_lite 直接执行。"""
    return strip_comments(function_body(source, name, clean=False))


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


def marks_and_tokens(seats: dict[int, tuple[int, tuple[int, ...]]]):
    """构造 g_mark / g_tokOn：seats = {座位: (魔典显示的角色, 已打 token 元组)}。"""
    marks = Array(14 * 14, "g_mark")
    tokens = Array(14 * 14 * 256, "g_tokOn")
    for seat, (role, toks) in seats.items():
        marks.set((1 * 14) + seat, role + 1)
        for tok in toks:
            tokens.set(((1 * 14) + seat) * 256 + tok, True)
    return marks, tokens


# ---------------------------------------------------------------------------
# ① BOTC_PickCogAllowed
# ---------------------------------------------------------------------------
class PickCogAllowedTests(unittest.TestCase):
    """手动认知 token 与认知偏差面板 mode 62 共用的放置校验。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable_body(cls.text, "BOTC_PickCogAllowed")

    def run_allowed(self, k: int, r: int, hermit_ok: bool = True, custom_board: bool = False) -> bool:
        scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_teller": 1,
        }
        funcs = {
            "BOTC_RoleIdValid": lambda role: 0 <= role <= 1000,
            "BOTC_BoardHasCustomRole": lambda: custom_board,
            "BOTC_RoleTeam": lambda role: TEAM_OF.get(role, -1),
            "BOTC_SeatRealRole": lambda seat: -1,
            "BOTC_WudaoCogHermitOk": lambda: hermit_ok,
        }
        return bool(
            run_function_body(self.body, scope, funcs, params=["k", "r", "seat"], args=[k, r, 0])
        )

    # 酒鬼 / 提线木偶不能以为自己是悟道者
    def test_drunk_cannot_believe_wudao(self) -> None:
        self.assertFalse(self.run_allowed(0, 118))

    def test_marionette_cannot_believe_wudao(self) -> None:
        self.assertFalse(self.run_allowed(3, 118))

    def test_hermit_cognition_cannot_believe_wudao(self) -> None:
        # k = 4 / 5 是隐士的酒鬼认知 / 疯子认知，与 k = 0 / 1 同源，同样不能套悟道者
        self.assertFalse(self.run_allowed(4, 118))
        self.assertFalse(self.run_allowed(5, 118))

    def test_hermit_cognition_gate_is_explicit(self) -> None:
        self.assertIn(
            "if ((k == 0 || k == 3 || k == 4 || k == 5) && r == 118) {", self.body
        )

    def test_other_townsfolk_still_allowed_for_drunk(self) -> None:
        # 口径不变：普通镇民照常可以当酒鬼 / 木偶的认知皮
        self.assertTrue(self.run_allowed(0, 1))
        self.assertTrue(self.run_allowed(3, 1))
        self.assertTrue(self.run_allowed(3, 8))

    # 悟道者不能以为自己是酒鬼 / 疯子 / 含 14 或 38 剧本里的隐士
    def test_wudao_cannot_believe_drunk_or_lunatic(self) -> None:
        self.assertFalse(self.run_allowed(2, 14))
        self.assertFalse(self.run_allowed(2, 38))

    def test_wudao_hermit_gate_follows_board(self) -> None:
        self.assertFalse(self.run_allowed(2, 174, hermit_ok=False))
        # 剧本不含酒鬼 / 疯子时 174 仍是合法认知外来者（role_118 规格的放宽口径）
        self.assertTrue(self.run_allowed(2, 174, hermit_ok=True))

    def test_other_outsiders_still_allowed_for_wudao(self) -> None:
        self.assertTrue(self.run_allowed(2, 8))
        self.assertTrue(self.run_allowed(2, 15))

    # 互斥口径不受自定义剧本放行影响
    def test_custom_board_does_not_lift_the_exclusion(self) -> None:
        self.assertFalse(self.run_allowed(0, 118, custom_board=True))
        self.assertTrue(self.run_allowed(0, 1, custom_board=True))

    def test_board_with_custom_roles_branch_is_after_the_gate(self) -> None:
        body = self.body
        gate = body.index("if ((k == 0 || k == 3 || k == 4 || k == 5) && r == 118) {")
        self.assertLess(gate, body.index("if (BOTC_BoardHasCustomRole()) {"))
        self.assertIn("if (k == 2 && r == 174 && !BOTC_WudaoCogHermitOk()) {", body)


# ---------------------------------------------------------------------------
# ② BOTC_CogTokenPlaceErr
# ---------------------------------------------------------------------------
class CogTokenPlaceErrTests(unittest.TestCase):
    """开局校验：旧状态 / 手改状态也要被三条互斥拦住。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = strip_comments(function_body(cls.text, "BOTC_CogTokenPlaceErr", clean=False))

    def run_err(self, seats: dict[int, tuple[int, tuple[int, ...]]], hermit_ok: bool = True) -> str:
        marks, tokens = marks_and_tokens(seats)
        seat_list = Array(14, "g_seatList")
        for i in range(12):
            seat_list.set(i, i + 2)
        scope = {
            "g_seatN": 12,
            "g_seatList": seat_list,
            "g_mark": marks,
            "g_tokOn": tokens,
            "g_teller": 1,
        }
        funcs = {
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_NameStr": lambda q: f"P{q}",
            "IntToString": lambda n: str(n),
            "BOTC_WudaoCogHermitOk": lambda: hermit_ok,
        }
        return run_function_body(self.body, scope, funcs)

    def test_drunk_believing_wudao_is_reported(self) -> None:
        err = self.run_err({2: (118, (8,))})
        self.assertIn("不能以为自己是悟道者", err)

    def test_marionette_believing_wudao_is_reported(self) -> None:
        err = self.run_err({3: (118, (118,))})
        self.assertIn("不能以为自己是悟道者", err)

    def test_wudao_believing_drunk_or_lunatic_is_reported(self) -> None:
        for role in (14, 38):
            with self.subTest(role=role):
                err = self.run_err({4: (role, (140,))})
                self.assertIn("不能以为自己是酒鬼 / 疯子", err)

    def test_wudao_believing_hermit_depends_on_board(self) -> None:
        self.assertIn("不能以为自己是隐士", self.run_err({5: (174, (140,))}, hermit_ok=False))
        self.assertEqual(self.run_err({5: (174, (140,))}, hermit_ok=True), "")

    def test_valid_placements_stay_clean(self) -> None:
        self.assertEqual(self.run_err({2: (1, (8,))}), "")          # 酒鬼以为自己是镇民
        self.assertEqual(self.run_err({3: (8, (140,))}), "")        # 悟道者以为自己是外来者
        self.assertEqual(self.run_err({4: (111, (49,))}), "")       # 疯子以为自己是恶魔

    def test_old_team_check_still_reports(self) -> None:
        self.assertIn("必须是镇民", self.run_err({2: (111, (8,))}))

    def test_error_is_wired_into_start_check(self) -> None:
        body = function_body(self.text, "BOTC_StartCompCheck")
        self.assertIn("err = err + BOTC_CogTokenPlaceErr();", body)


# ---------------------------------------------------------------------------
# ③⑤ BOTC_PickModeRoleAllowed 模式 9 / 16 / 26 / 62
# ---------------------------------------------------------------------------
class PickModeRoleAllowedCogTests(unittest.TestCase):
    """哲学家（9）/ 麻脸巫婆（16）/ 悟道者首夜（26）/ 手动认知偏差（62）的 118、174 门。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable_body(cls.text, "BOTC_PickModeRoleAllowed")

    def mode_scope(self, mode: int, hermit_ok: bool = True, cog_allowed=None) -> tuple[dict, dict]:
        pick_mode = Array(14, "g_pickMode")
        pick_mode.set(1, mode)
        scope = {
            "g_pickMode": pick_mode,
            "g_philoKind": 0,
            "g_cerenRole": 0,
            "g_cogManualKind": -1,
            "g_cogManualSeat": 0,
            "g_pickAttachSeat": Array(14, "g_pickAttachSeat"),
            "g_pickWho": Array(14, "g_pickWho"),
        }
        funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_PickModeGrantsAbility": lambda m: m in (8, 9, 21, 32, 33, 34),
            "BOTC_RoleInScript": lambda r: True,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_RoleOnBoard": lambda r: True,
            "BOTC_WudaoCogHermitOk": lambda: hermit_ok,
            "BOTC_WudHasOutsideOutsider": lambda: False,
            "BOTC_RoleTrueInPlay": lambda r: False,
            "BOTC_PickCogAllowed": cog_allowed if cog_allowed is not None else (lambda k, r, seat: True),
        }
        return scope, funcs

    def run_allowed(self, mode: int, r: int, hermit_ok: bool = True, cog_allowed=None) -> bool:
        scope, funcs = self.mode_scope(mode, hermit_ok, cog_allowed)
        return bool(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, r])
        )

    # ── 模式 9：哲学家借到认知偏差 ────────────────────────────
    def test_philo_drunk_cannot_pick_wudao(self) -> None:
        scope, funcs = self.mode_scope(9)
        scope["g_philoKind"] = 14
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 118])
        )

    def test_philo_lunatic_cannot_pick_wudao(self) -> None:
        scope, funcs = self.mode_scope(9)
        scope["g_philoKind"] = 38
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 118])
        )

    def test_philo_wudao_keeps_cognitive_skins_out(self) -> None:
        scope, funcs = self.mode_scope(9)
        scope["g_philoKind"] = 118
        for role in (14, 38, 93, 118):
            with self.subTest(role=role):
                self.assertFalse(
                    run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, role])
                )
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 8])
        )

    def test_philo_wudao_hermit_gate(self) -> None:
        scope, funcs = self.mode_scope(9, hermit_ok=False)
        scope["g_philoKind"] = 118
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )
        scope, funcs = self.mode_scope(9, hermit_ok=True)
        scope["g_philoKind"] = 118
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )

    # ── 模式 16：麻脸巫婆造认知偏差 ───────────────────────────
    def test_hag_drunk_cannot_believe_wudao(self) -> None:
        scope, funcs = self.mode_scope(16)
        scope["g_cerenRole"] = 14
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 118])
        )
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 3])
        )

    def test_hag_wudao_hermit_gate(self) -> None:
        scope, funcs = self.mode_scope(16, hermit_ok=False)
        scope["g_cerenRole"] = 118
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )
        scope, funcs = self.mode_scope(16, hermit_ok=True)
        scope["g_cerenRole"] = 118
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )

    def test_hag_wudao_cannot_believe_drunk_or_lunatic(self) -> None:
        scope, funcs = self.mode_scope(16)
        scope["g_cerenRole"] = 118
        for role in (14, 38):
            with self.subTest(role=role):
                self.assertFalse(
                    run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, role])
                )

    def test_hag_hermit_cognition_cannot_believe_wudao(self) -> None:
        # kind = 174 / 175 是隐士的酒鬼 / 疯子认知，同样不能再套一层悟道者
        for kind in (174, 175):
            with self.subTest(kind=kind):
                scope, funcs = self.mode_scope(16)
                scope["g_cerenRole"] = kind
                self.assertFalse(
                    run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 118])
                )

    def test_hag_hermit_cognition_normal_paths_untouched(self) -> None:
        scope, funcs = self.mode_scope(16)
        scope["g_cerenRole"] = 174                              # 隐士的酒鬼认知 → 以为自己是镇民
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 3])
        )
        scope, funcs = self.mode_scope(16)
        scope["g_cerenRole"] = 175                              # 隐士的疯子认知 → 以为自己是恶魔
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 111])
        )

    # ── 模式 26：悟道者首夜「以为的外来者」 ──────────────────
    def test_wudao_first_night_hermit_gate(self) -> None:
        self.assertFalse(self.run_allowed(26, 174, hermit_ok=False))
        self.assertTrue(self.run_allowed(26, 174, hermit_ok=True))

    def test_wudao_first_night_still_blocks_drunk_and_lunatic(self) -> None:
        self.assertFalse(self.run_allowed(26, 14))
        self.assertFalse(self.run_allowed(26, 38))
        self.assertTrue(self.run_allowed(26, 8))

    # ── 模式 62：手动认知偏差（二次校验沿用 ① 的口径）────────
    def test_manual_cog_panel_uses_shared_validator(self) -> None:
        cog_body = function_body(self.text, "BOTC_PickCogAllowed")
        scope, funcs = self.mode_scope(26)
        cog_scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_teller": 1,
        }
        cog_funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_BoardHasCustomRole": lambda: False,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_SeatRealRole": lambda seat: -1,
            "BOTC_WudaoCogHermitOk": lambda: False,
        }
        funcs["BOTC_PickCogAllowed"] = lambda k, r, seat: bool(
            run_function_body(cog_body, cog_scope, cog_funcs, params=["k", "r", "seat"], args=[k, r, seat])
        )
        scope, funcs = self.mode_scope(62, hermit_ok=False, cog_allowed=funcs["BOTC_PickCogAllowed"])
        scope["g_cogManualKind"] = 2                 # 悟道者
        scope["g_cogManualSeat"] = 7
        # 剧本含酒鬼 / 疯子时，面板不再提供 174（与第 ① 项二次校验同一口径）
        self.assertFalse(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 8])
        )

    def test_manual_cog_panel_keeps_hermit_when_allowed(self) -> None:
        cog_body = function_body(self.text, "BOTC_PickCogAllowed")
        cog_scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_teller": 1,
        }
        cog_funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_BoardHasCustomRole": lambda: False,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_SeatRealRole": lambda seat: -1,
            "BOTC_WudaoCogHermitOk": lambda: True,
        }
        allowed = lambda k, r, seat: bool(
            run_function_body(cog_body, cog_scope, cog_funcs, params=["k", "r", "seat"], args=[k, r, seat])
        )
        scope, funcs = self.mode_scope(62, hermit_ok=True, cog_allowed=allowed)
        scope["g_cogManualKind"] = 2
        scope["g_cogManualSeat"] = 7
        self.assertTrue(
            run_function_body(self.body, scope, funcs, params=["p", "r"], args=[1, 174])
        )


# ---------------------------------------------------------------------------
# ⑤' BOTC_WudOutsiderPick
# ---------------------------------------------------------------------------
class WudOutsiderPickTests(unittest.TestCase):
    """面板之外的直接调用同样不能把 174 写成悟道者的假外来者。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable_body(cls.text, "BOTC_WudOutsiderPick")

    def run_pick(self, role: int, hermit_ok: bool = True):
        marks = Array(14 * 14, "g_mark")
        tokens = Array(14 * 14 * 256, "g_tokOn")
        set_role = _Recorder()
        scope = {
            "g_wudSeat": 7,
            "g_wudBy": 0,
            "g_teller": 1,
            "g_who": Array(14, "g_who"),
            "g_mark": marks,
            "g_tokOn": tokens,
            "g_started": False,
            "g_roleName": Array(1001, "g_roleName"),
        }
        funcs = {
            "BOTC_RoleOnBoard": lambda r: True,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_WudaoCogHermitOk": lambda: hermit_ok,
            "BOTC_SetSeatRole": set_role,
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda p: None,
            "BOTC_PmStore": lambda *args: None,
            "BOTC_WudSetupCheck": lambda: None,
            "BOTC_NameStr": lambda q: f"P{q}",
        }
        run_function_body(self.body, scope, funcs, params=["role"], args=[role])
        return set_role, tokens

    def test_hermit_rejected_when_board_has_cognition_role(self) -> None:
        set_role, tokens = self.run_pick(174, hermit_ok=False)
        self.assertEqual(set_role.calls, [])
        self.assertFalse(tokens.get(((1 * 14) + 7) * 256 + 140))

    def test_hermit_allowed_when_board_has_neither(self) -> None:
        set_role, tokens = self.run_pick(174, hermit_ok=True)
        self.assertEqual(len(set_role.calls), 2)                 # 说书人 + 玩家本人两份
        self.assertTrue(tokens.get(((1 * 14) + 7) * 256 + 140))

    def test_drunk_and_lunatic_still_rejected(self) -> None:
        for role in (14, 38):
            with self.subTest(role=role):
                set_role, _ = self.run_pick(role)
                self.assertEqual(set_role.calls, [])


# ---------------------------------------------------------------------------
# ④ BOTC_MarionetteFakeRole
# ---------------------------------------------------------------------------
class MarionetteFakeRoleWudaoTests(unittest.TestCase):
    """木偶假身份兜底池与主池同口径：118 / 73 都不能被抽到。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable_body(cls.text, "BOTC_MarionetteFakeRole")

    def run_pick(self, board_roles: list[int], hermit_ok: bool = True) -> int:
        board_role = Array(151 * 256, "g_boardRole")
        board_role_n = Array(151, "g_boardRoleN")
        for i, role in enumerate(board_roles):
            board_role.set((7 * 256) + i, role)
        board_role_n.set(7, len(board_roles))
        scope = {
            "g_boardRole": board_role,
            "g_boardRoleN": board_role_n,
            "g_board": 7,
            "g_scrUsed": Array(1001, "g_scrUsed"),
            "g_athDeal": False,
        }
        funcs = {
            "BOTC_BiasRolePick": lambda mode, seat: -1,          # 强制走兜底池
            "BOTC_RoleInPlay": lambda r: False,
            "BOTC_DealAtheistKeep": lambda pct: True,
            "BOTC_WudaoCogHermitOk": lambda: hermit_ok,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "RandomInt": lambda lo, hi: lo,
        }
        return run_function_body(self.body, scope, funcs, params=["self"], args=[7])

    def test_wudao_is_never_picked(self) -> None:
        # 只剩 118 / 73 时宁可不选，也不能让木偶以为自己是悟道者
        self.assertEqual(self.run_pick([118, 73]), -1)

    def test_other_townsfolk_still_picked(self) -> None:
        self.assertEqual(self.run_pick([118, 73, 3]), 3)

    def test_outsider_fallback_still_works(self) -> None:
        self.assertEqual(self.run_pick([118, 8]), 8)

    def test_guard_matches_main_pool(self) -> None:
        body = self.body
        self.assertIn("if (r == 118 || r == 73) {", body)
        tier = function_body(self.text, "BOTC_BiasRoleTier")
        self.assertIn("if (r == 73 || r == 118) {", tier)


# ---------------------------------------------------------------------------
# ⑥ BOTC_HagBelieve 118 分支
# ---------------------------------------------------------------------------
class HagBelieveWudaoTests(unittest.TestCase):
    """麻脸巫婆把目标变成悟道者时，面板越权也不能选酒鬼 / 疯子当认知身份。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = executable_body(cls.text, "BOTC_HagBelieve")

    def run_believe(self, role: int, kind: int = 118):
        set_role = _Recorder()
        pm = _Recorder()
        names = Array(1001, "g_roleName")
        for role_id in TEAM_OF:
            names.set(role_id, role_id)
        scope = {"g_hagWho": 7, "g_cerenRole": kind, "g_teller": 1, "g_roleName": names}
        funcs = {
            "BOTC_PmStore": pm,
            "BOTC_NameStr": lambda q: f"P{q}",
            "BOTC_SetSeatRole": set_role,
        }
        run_function_body(self.body, scope, funcs, params=["role"], args=[role])
        return set_role, pm

    def test_drunk_and_lunatic_are_rejected_before_any_change(self) -> None:
        for role in (14, 38):
            with self.subTest(role=role):
                set_role, pm = self.run_believe(role)
                self.assertEqual(set_role.calls, [])             # 一点状态都没改
                self.assertTrue(pm.calls)                        # 私聊告知说书人

    def test_hermit_cognition_cannot_take_wudao(self) -> None:
        # kind = 174 / 175（隐士的酒鬼 / 疯子认知）同样不能把悟道者写成认知身份
        for kind in (174, 175):
            with self.subTest(kind=kind):
                set_role, pm = self.run_believe(118, kind)
                self.assertEqual(set_role.calls, [])
                self.assertTrue(pm.calls)

    def test_guard_sits_before_identity_changes(self) -> None:
        body = self.body
        guard = body.index("if (kind == 118 && (role == 14 || role == 38)) {")
        hermit_guard = body.index("if ((kind == 174 || kind == 175) && role == 118) {")
        self.assertLess(guard, body.index("if (role == g_hagOldRole) {"))
        self.assertLess(hermit_guard, body.index("if (role == g_hagOldRole) {"))
        self.assertLess(hermit_guard, body.index("BOTC_SetSeatRole(g_teller, who, role);"))


# ---------------------------------------------------------------------------
# ⑦ BOTC_SeatTrueRole 174 兜底 + BOTC_HasAbility
# ---------------------------------------------------------------------------
class PhilosopherWudaoTests(unittest.TestCase):
    """哲学家借到悟道者能力、认知选了隐士：真身仍是哲学家，不再读成真隐士。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.true_body = executable_body(cls.text, "BOTC_SeatTrueRole")
        cls.has_body = executable_body(cls.text, "BOTC_HasAbility")
        # 「剧本内全部外来者能力」已抽成 BOTC_HermitOutsiderAbility（真身 174 与借用记录 175 共用）
        cls.hermit_body = executable_body(cls.text, "BOTC_HermitOutsiderAbility")

    def make_scope(self, mark: int, tokens: tuple[int, ...] = (), borrowed: int = 0):
        marks, toks = marks_and_tokens({7: (mark, tokens)})
        philo = Array(14, "g_philoRoleBy")
        philo.set(7, borrowed)                                   # 借用记录：119 = 悟道者 / 175 = 隐士
        return {
            "g_mark": marks,
            "g_tokOn": toks,
            "g_teller": 1,
            "g_hermitSeat": 0,
            "g_philoRoleBy": philo,
        }

    def true_role(self, mark: int, tokens: tuple[int, ...] = (), borrowed: int = 0) -> int:
        scope = self.make_scope(mark, tokens, borrowed)
        return run_function_body(self.true_body, scope, {}, params=["q"], args=[7])

    def has_ability(self, mark: int, tokens: tuple[int, ...], role: int, board=(), borrowed: int = 0) -> bool:
        scope = self.make_scope(mark, tokens, borrowed)
        true_body = self.true_body
        scope.update({
            "g_hagMadeEvil": Array(14, "g_hagMadeEvil"),
            "g_roleAbilCat": Array(1001 * 31, "g_roleAbilCat"),
            "g_grantRoleBy": Array(14, "g_grantRoleBy"),
            "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
            "g_pdRole": 0,
        })
        funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_BoardHasRole": lambda r: r in board,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_SeatTrueRole": lambda q: run_function_body(
                true_body, scope, {}, params=["q"], args=[q]
            ),
            "BOTC_BoffinActiveFor": lambda q, r: False,
            "BOTC_BoffinNestedHasRole": lambda q, r: False,
        }
        funcs["BOTC_HermitOutsiderAbility"] = lambda q, r: run_function_body(
            self.hermit_body, scope, funcs, params=["q", "role"], args=[q, r]
        )
        return bool(
            run_function_body(self.has_body, scope, funcs, params=["q", "role"], args=[7, role])
        )

    def test_philosopher_believing_hermit_reads_back_philosopher(self) -> None:
        self.assertEqual(self.true_role(174, (70,), 119), 56)

    def test_philosopher_gets_no_hermit_ability(self) -> None:
        self.assertFalse(self.has_ability(174, (70,), 174, board=(15,), borrowed=119))

    def test_philosopher_gets_no_outsider_ability(self) -> None:
        # 隐士能力的真正危害：会给到全部外来者能力（例如陌客 15）
        self.assertFalse(self.has_ability(174, (70,), 15, board=(15,), borrowed=119))

    def test_philosopher_borrowing_hermit_keeps_the_borrowed_ability(self) -> None:
        # 模式 8 正常借到隐士本身（借用记录 175）时仍按 174 读回，全部外来者能力照旧生效
        self.assertEqual(self.true_role(174, (70,), 175), 174)
        self.assertTrue(self.has_ability(174, (70,), 15, board=(15,), borrowed=175))

    def test_real_hermit_keeps_hermit_ability(self) -> None:
        self.assertEqual(self.true_role(174, (179,)), 174)
        self.assertTrue(self.has_ability(174, (179,), 174, board=(15,)))
        self.assertTrue(self.has_ability(174, (179,), 15, board=(15,)))

    def test_plain_hermit_mark_still_reads_174(self) -> None:
        self.assertEqual(self.true_role(174), 174)

    def test_wudao_believing_hermit_still_reads_118(self) -> None:
        self.assertEqual(self.true_role(174, (140,)), 118)

    def test_exclusion_is_narrow_to_wudao_borrow(self) -> None:
        body = self.true_body
        fallback = body.index("if (g_mark[(g_teller * 14) + q] - 1 == 174 && !g_tokOn")
        head = body[fallback : body.index("{", fallback)]
        self.assertIn("g_philoRoleBy[q] == 119)", head)
        # 「是哲学家」分支必须排在 174 兜底之后，兜底才能把真身交回给 56
        philo = body.index("if (g_tokOn[(((g_teller * 14) + q) * 256) + 70]) {", fallback)
        self.assertLess(fallback, philo)
        self.assertIn("return 56;", body[philo : philo + 200])


# ---------------------------------------------------------------------------
# ⑧ 随机发牌：酒鬼认知皮抽到 118 时重抽
# ---------------------------------------------------------------------------
class DealDrunkCognitionTests(unittest.TestCase):
    """随机发牌里酒鬼的认知皮不再留空，也不会重抽到被禁角色。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        body = executable_body(cls.text, "BOTC_Deal")
        start = body.index("while (g_scrRole[tc + ei] == 118) {")
        cls.block = body[start : matching_brace(body, body.index("{", start)) + 1]

    def run_block(self, board_roles: list[int], current: int, used: dict[int, bool], last_resort=-1):
        board_role = Array(151 * 256, "g_boardRole")
        board_role_n = Array(151, "g_boardRoleN")
        for i, role in enumerate(board_roles):
            board_role.set((7 * 256) + i, role)
        board_role_n.set(7, len(board_roles))
        scr_role = Array(16, "g_scrRole")
        scr_role.set(0, current)
        scr_used = Array(1001, "g_scrUsed")
        for role, value in used.items():
            scr_used.set(role, value)
        scope = {
            "g_scrRole": scr_role,
            "g_scrUsed": scr_used,
            "g_boardRole": board_role,
            "g_boardRoleN": board_role_n,
            "g_board": 7,
            "g_athDeal": False,
        }
        funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleTeam": lambda r: TEAM_OF.get(r, -1),
            "BOTC_DealRoleSingleton": lambda r: False,
            "BOTC_DealAtheistKeep": lambda pct: True,
            "RandomInt": lambda lo, hi: lo,
            "BOTC_PickBoardLastResort": lambda t, exclude: last_resort,
        }
        run_function_body(
            self.block,
            scope,
            funcs,
            params=["tc", "ei", "candN", "pick", "i", "r"],
            args=[0, 0, 0, -1, 0, -1],
        )
        return scr_role, scr_used

    def test_wudao_card_is_redrawn(self) -> None:
        scr_role, scr_used = self.run_block([118, 3], 118, {118: True})
        self.assertEqual(scr_role.get(0), 3)                      # 重抽到别的镇民，不留空
        self.assertFalse(scr_used.get(118))                       # 118 的本局占用已撤回
        self.assertTrue(scr_used.get(3))

    def test_redraw_never_picks_wudao_again(self) -> None:
        # 剧本里 118 之外没有镇民 → 只能用补位，仍不得再写回 118
        scr_role, _ = self.run_block([118], 118, {118: True}, last_resort=-1)
        self.assertEqual(scr_role.get(0), -1)

    def test_non_wudao_card_is_untouched(self) -> None:
        scr_role, _ = self.run_block([118, 3], 3, {3: True})
        self.assertEqual(scr_role.get(0), 3)

    def test_old_blank_assignment_is_gone(self) -> None:
        body = function_body(self.text, "BOTC_Deal")
        self.assertNotIn("认知覆盖互斥：没有可用身份时保留真身", body)
        self.assertIn("while (g_scrRole[tc + ei] == 118) {", body)


if __name__ == "__main__":
    unittest.main()
