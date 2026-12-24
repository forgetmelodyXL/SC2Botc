"""入场认知 token 的四项回归：隐士 179 显示名、理发师交换带走 179、
手动发牌补 8 / 140、食人族 97 无自动放置点。

行为用例尽量直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
其余用结构断言锁定调用点与顺序，避免另抄一份算法。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str) -> str:
    """取指定函数的函数体（去掉注释与字符串，做代码结构断言时用）。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body_raw(source: str, name: str) -> str:
    """取函数体原文（保留中文注释，做「已弃用」说明断言时用）。"""
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return source[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class HermitTokenNameTests(unittest.TestCase):
    """①「是隐士」179 必须有名字，且 BOTC_TokHidden 不再按空槽 / 板子过滤藏掉。"""

    def test_token_179_is_registered(self) -> None:
        source = load_script()
        self.assertIn('g_tokName[179] = "是隐士";', source)
        self.assertIn('g_tokShort[179] = "隐士";', source)
        self.assertIn("g_tokRole[179] = 174;", source)
        icon = re.search(r'g_tokIcon\[179\] = "([^"]*)"', source)
        self.assertIsNotNone(icon)
        self.assertRegex(icon.group(1), r"^botc_tk\d+\.dds$")

    def test_token_179_is_listed_for_hermit(self) -> None:
        body = function_body(load_script(), "BOTC_TokHidden")
        self.assertIn("if (t == 179)", body)
        self.assertIn("!BOTC_RoleInScriptOrGrim(174)", body)
        # 名字不能再是空串：空名会在函数开头被当成空槽整枚藏掉
        self.assertNotIn('g_tokName[179] = "";', load_script())

    def test_round_table_uses_same_rule(self) -> None:
        body = function_body(load_script(), "BOTC_IsHiddenTok")
        self.assertIn("if (t == 179)", body)
        self.assertIn("!BOTC_RoleInScriptOrGrim(174)", body)


class BarberSwapHermitTests(unittest.TestCase):
    """③ 理发师交换时 179 与「以为的角色」跟着身份一起走。"""

    def test_cog_token_of_maps_hermit(self) -> None:
        body = function_body(load_script(), "BOTC_CogTokOf")
        mapping = {}
        for role, tok in re.findall(
            r"if \(tr == (\d+)\) \{ return (\d+); \}", body
        ):
            mapping[int(role)] = int(tok)
        self.assertEqual(
            mapping, {14: 8, 38: 49, 93: 118, 118: 140, 174: 179}
        )
        # 真跑一遍函数体：隐士 → 179，普通角色 → -1
        for role, tok in list(mapping.items()) + [(0, -1), (174, 179)]:
            result = run_function_body(
                body,
                {"tr": role},
                {},
            )
            self.assertEqual(result, tok, f"BOTC_CogTokOf({role}) 应为 {tok}")

    def test_put_cog_cover_restores_hermit_belief(self) -> None:
        body = function_body(load_script(), "BOTC_PutCogCover")
        self.assertIn("if (tok == 179)", body)
        self.assertIn("g_hermitSeat = q;", body)
        self.assertIn("g_hermitBelieveRole[q] = card;", body)
        # 仍然按身份卡 + 认知 token 整包写回
        self.assertIn("g_mark[(g_teller * 14) + q] = card + 1;", body)

    def test_barber_swap_puts_cover_after_set_seat_role(self) -> None:
        body = function_body(load_script(), "BOTC_BarberSwap")
        cog = body.find("BOTC_CogTokOf(ra)")
        self.assertGreaterEqual(cog, 0)
        self.assertIn("BOTC_CogTokOf(rb)", body)
        first_put = body.find("BOTC_PutCogCover(a, cardB, cogB)")
        second_put = body.find("BOTC_PutCogCover(b, cardA, cogA)")
        self.assertGreaterEqual(first_put, 0)
        self.assertGreaterEqual(second_put, 0)
        # BOTC_SetSeatRole 会清 179，整包必须在两次换身份之后写回
        self.assertLess(body.find("BOTC_SetSeatRole(g_teller, a, rb)"), first_put)
        self.assertLess(body.find("BOTC_SetSeatRole(g_teller, b, ra)"), second_put)
        # cardA / cardB 在换身份前就取好（隐士的「以为的角色」就是魔典那张卡）
        self.assertLess(body.find("cardA = g_mark[(g_teller * 14) + a] - 1;"), body.find("BOTC_SetSeatRole(g_teller, a, rb)"))


class ManualRsApplyCogTests(unittest.TestCase):
    """④ 手动发牌给酒鬼补 8、给悟道者补 140，规则对齐随机配板。"""

    def test_rs_apply_adds_drunk_and_wayfarer_tokens(self) -> None:
        body = function_body(load_script(), "BOTC_RsApply")
        self.assertIn("cgTeam = 0;", body)
        self.assertIn("cgTok = 8;", body)
        self.assertIn("cgTeam = 1;", body)
        self.assertIn("cgTok = 140;", body)
        self.assertIn("g_tokOn[(((g_teller * 14) + i) * 256) + cgTok] = true;", body)
        self.assertIn("g_mark[(g_teller * 14) + i] = cgPick + 1;", body)

    def test_rs_apply_picks_board_role_only(self) -> None:
        body = function_body(load_script(), "BOTC_RsApply")
        # 只在当前剧本池里取牌，避开认知皮与占位身份
        self.assertIn("for (k = 0; k < g_boardRoleN[g_board]; k += 1)", body)
        self.assertIn("BOTC_RoleTeam(s) != cgTeam", body)
        self.assertIn("s == 14 || s == 38 || s == 83 || s == 118 || (s >= 143 && s <= 146)", body)
        # 174 改由「剧本含酒鬼 / 疯子」决定是否排除（2026-12-20 隐士认知偏差规则）
        self.assertIn("if (s == 174 && !BOTC_WudaoCogHermitOk())", body)
        # 已经发给其他座位的身份不能再当认知皮，否则开局重复角色校验会报错
        self.assertIn("if (g_mark[(g_teller * 14) + cgOther] - 1 == s)", body)
        # 已经有认知 token 的座位不重掷、不重复打标
        self.assertIn(
            "if (g_tokOn[(((g_teller * 14) + i) * 256) + cgTok])", body
        )
        # 找不到认知牌时保留真实身份，不引用剧本外角色
        raw = function_body_raw(load_script(), "BOTC_RsApply")
        self.assertIn("没有可用的剧本内认知角色，保留真实身份", raw)

    def test_rs_apply_runs_after_lunatic_fix(self) -> None:
        text = load_script()
        body = function_body(text, "BOTC_RsApply")
        lunatic = body.find("+ 49] = true;")
        drunk = body.find("cgTok = 8;")
        tail = body.find("BOTC_SetupAdjustRun(g_rsKazOut);")
        self.assertGreaterEqual(lunatic, 0)
        self.assertGreaterEqual(drunk, 0)
        self.assertGreaterEqual(tail, 0)
        self.assertLess(lunatic, drunk)
        # 2026-12-24：提线木偶同步已并入两条路径共用的收尾 BOTC_SetupAdjustRun，
        # 必须排在酒鬼 / 悟道者认知皮之后（与 BOTC_Deal 的顺序一致），否则木偶假身份会被先占。
        setup = function_body(text, "BOTC_SetupAdjustRun")
        self.assertIn("BOTC_MarionetteSync();", setup)
        self.assertLess(drunk, tail)
        # 也要排在把身份下发给玩家副本之前
        self.assertLess(tail, body.find("BOTC_GrimResetPerPlayer();", tail))


class CannibalTokenDeprecatedTests(unittest.TestCase):
    """②「是食人族」97 只保留兼容与手动使用，没有任何自动放置点。"""

    def test_no_auto_placement(self) -> None:
        clean = mask_galaxy_comments_and_strings(load_script())
        self.assertIsNone(
            re.search(r"\+\s*97\]\s*=\s*true\s*;", clean),
            "97 已弃用，不应再出现自动放置（= true）",
        )

    def test_slot_kept_for_compat(self) -> None:
        source = load_script()
        self.assertIn('g_tokName[97] = "是食人族";', source)
        self.assertIn("g_tokRole[97] = 74;", source)

    def test_definition_and_cleanup_marked_deprecated(self) -> None:
        source = load_script()
        self.assertIn("已弃用，不再自动放置；仅保留兼容与手动使用", source)
        set_role = function_body_raw(source, "BOTC_SetSeatRole")
        revert = function_body_raw(source, "BOTC_CannRevert")
        self.assertIn("已弃用", set_role)
        self.assertIn("已弃用", revert)


if __name__ == "__main__":
    unittest.main()
