"""认知偏差 token 合法性检测从配板阶段移到【游戏正式开始】（2026-12-26）。

用户口径：
  · 配板 / 摆位阶段不再拦截「是酒鬼」8 /「是疯子」49 /「是提线木偶」118 /
    「是悟道者」140 /「是隐士」179 的放置；
  · 统一由 BOTC_StartCompCheck() → BOTC_CogTokenPlaceErr() 校验；2026-12-27 起该检测
    只在点【确认下发身份】后的 BOTC_StartCompRemind() 里跑，结果作提醒、不拦截开局；
  · 其它角色、其它既有校验不放宽。

用例分两层：
  1. 行为用例直接执行 BOTC_CogTokenPlaceErr() 的真实函数体（galaxy_lite）；
  2. 配板阶段不拦截用调用点结构断言锁定（BOTC_TokToggleAt / BOTC_PickCogToggle /
     BOTC_PickCogApplyPending 三处都必须带 g_started 守卫）。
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

# 与脚本 g_roleTeam 一致（用例只覆盖用到的索引）
TEAM_OF = {
    3: 0,      # 厨师（镇民）
    8: 1,      # 管家（外来者）
    14: 1,     # 酒鬼（外来者）
    38: 1,     # 疯子（外来者）
    56: 0,     # 哲学家（镇民）
    93: 2,     # 提线木偶（爪牙）
    111: 3,    # 堤丰之首（恶魔）
    112: 3,    # 小怪宝（恶魔）
    118: 0,    # 悟道者（镇民）
    174: 1,    # 隐士（外来者）
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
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


def marks_and_tokens(seats: dict[int, tuple[int, tuple[int, ...]]]):
    marks = Array(14 * 14, "g_mark")
    tokens = Array(14 * 14 * 256, "g_tokOn")
    for seat, (role, toks) in seats.items():
        marks.set((1 * 14) + seat, role + 1)
        for tok in toks:
            tokens.set(((1 * 14) + seat) * 256 + tok, True)
    return marks, tokens


class CogTokenPlaceErrFiveTests(unittest.TestCase):
    """开局统一检测：五类认知偏差 token。"""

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

    # ── 隐士（179）合法放置 ─────────────────────────────────
    def test_plain_hermit_is_legal(self) -> None:
        # 普通隐士：魔典直接写 174，没有认知偏差
        self.assertEqual(self.run_err({2: (174, (179,))}), "")

    def test_hermit_believing_townsfolk_is_legal(self) -> None:
        # 酒鬼认知：以为自己是镇民
        self.assertEqual(self.run_err({2: (3, (179,))}), "")

    def test_hermit_believing_demon_is_legal(self) -> None:
        # 疯子认知：以为自己是恶魔
        self.assertEqual(self.run_err({2: (111, (179,))}), "")

    # ── 隐士（179）非法放置 ─────────────────────────────────
    def test_hermit_believing_drunk_is_reported(self) -> None:
        err = self.run_err({2: (14, (179,))})
        self.assertIn("「是隐士」的认知身份必须是镇民", err)

    def test_hermit_believing_wudao_is_reported(self) -> None:
        err = self.run_err({2: (118, (179,))})
        self.assertIn("「是隐士」的认知身份必须是镇民", err)

    def test_hermit_with_marionette_token_is_reported(self) -> None:
        err = self.run_err({2: (3, (179, 118))})
        self.assertIn("不能与「是提线木偶」/「是悟道者」同座位", err)

    def test_hermit_with_wudao_token_is_reported(self) -> None:
        err = self.run_err({2: (3, (179, 140))})
        self.assertIn("不能与「是提线木偶」/「是悟道者」同座位", err)

    def test_duplicate_hermit_token_is_reported(self) -> None:
        err = self.run_err({2: (174, (179,)), 3: (174, (179,))})
        self.assertIn("「是隐士」标记有 2 个（只允许 1 个）", err)

    # ── 从配板阶段搬过来的两条原有放置规则 ───────────────────
    def test_lunatic_cannot_believe_lil_monsta(self) -> None:
        err = self.run_err({2: (112, (49,))})
        self.assertIn("「是疯子」的认知身份不能是小怪宝", err)

    def test_marionette_cannot_believe_drunk_or_lunatic(self) -> None:
        for role in (14, 38):
            with self.subTest(role=role):
                err = self.run_err({2: (role, (118,))})
                self.assertIn("「是提线木偶」的认知身份不能是酒鬼 / 疯子", err)

    # ── 其它既有校验保持原样 ─────────────────────────────────
    def test_other_team_checks_stay(self) -> None:
        self.assertIn("必须是镇民", self.run_err({2: (111, (8,))}))
        self.assertIn("必须是恶魔", self.run_err({2: (3, (49,))}))
        self.assertIn("必须是外来者", self.run_err({2: (3, (140,))}))

    def test_wudao_hermit_gate_stays(self) -> None:
        self.assertIn(
            "不能以为自己是隐士",
            self.run_err({5: (174, (140,))}, hermit_ok=False),
        )


class PreStartNoInterceptionTests(unittest.TestCase):
    """配板 / 摆位阶段三处认知偏差入口都必须带 g_started 守卫。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_manual_token_toggle_guarded(self) -> None:
        body = function_body(self.text, "BOTC_TokToggleAt")
        self.assertIn(
            "if (g_started && ob == g_teller && seat >= 2 && seat <= 13", body
        )
        self.assertIn("BOTC_PickCogAllowed(cogK, cogR, seat)", body)
        self.assertIn("BOTC_PickCogDeny(cogK)", body)

    def test_identity_panel_cog_buttons_guarded(self) -> None:
        body = function_body(self.text, "BOTC_PickCogToggle")
        self.assertIn(
            "if (g_started && !BOTC_PickCogAllowed(k, r, g_pickWho[g_teller]))", body
        )

    def test_pending_cog_apply_guarded(self) -> None:
        body = function_body(self.text, "BOTC_PickCogApplyPending")
        self.assertIn("if (g_started && !BOTC_PickCogAllowed(k, role, seat))", body)

    def test_five_tokens_allowed_before_start(self) -> None:
        body = function_body(self.text, "BOTC_TokToggleAt")
        for token in (8, 49, 118, 140, 179):
            with self.subTest(token=token):
                self.assertIn(f"t != {token}", body)
        self.assertIn("t != 220", body)
        self.assertIn("t != 14 && t != 15", body)

    def test_start_check_is_the_only_trigger(self) -> None:
        comp_start = self.text.index("string BOTC_StartCompCheck () {")
        comp_end = self.text.index("void BOTC_StartCompRemind () {", comp_start)
        comp_check = self.text[comp_start:comp_end]
        self.assertEqual(comp_check.count("BOTC_CogTokenPlaceErr();"), 1)
        self.assertIn("err = err + BOTC_CogTokenPlaceErr();", comp_check)
        for name in (
            "BOTC_Deal",
            "BOTC_RsApply",
            "BOTC_RsRandom",
            "BOTC_ConfirmDeal",
        ):
            with self.subTest(deal_path=name):
                body = function_body(self.text, name)
                self.assertNotIn("BOTC_CogTokenPlaceErr();", body)


if __name__ == "__main__":
    unittest.main()
