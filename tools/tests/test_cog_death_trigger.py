"""认知偏差身份为外来者时的死亡触发单测（用户 2026-12-24）。

覆盖口径：
    · 悟道者（118）/ 提线木偶（93）的认知身份是呆瓜（63）/ 月之子（36）时，
      死亡公开也走与真身同一条弹窗流程（同一入口、同一计时、同一超时转说书人代选）；
    · 只判定这两条认知来源，其它认知偏差（酒鬼 / 疯子 / 隐士）与真身一律不触发；
    · 选择只留痕：不判胜负、不击杀、不打标记，说书人提示带「认知偏差·」前缀；
    · 真身链路完全不变（BOTC_KlutzCheck / BOTC_MoonChildCheck 仍走 HasAbility + cog=false）。

行为用例执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
流程接线用结构断言锁定，避免测试自己另抄一份算法。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


_STRING_RE = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def strip_comments_keep_strings(text: str) -> str:
    """遮罩注释、保留字符串字面量：galaxy_lite 跑提示语文案时需要真实字符串。"""
    saved: list[str] = []

    def _keep(match: re.Match[str]) -> str:
        saved.append(match.group())
        return f"\x00{len(saved) - 1}\x00"

    masked = mask_galaxy_comments_and_strings(_STRING_RE.sub(_keep, text))
    return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], masked)


class _Source:
    text = SCRIPT.read_bytes().decode("utf-8-sig")
    clean = mask_galaxy_comments_and_strings(text)

    @classmethod
    def body(cls, name: str, raw: bool = False, strings: bool = False) -> str:
        if raw:
            return function_body(cls.text, cls.clean, name)
        if strings:
            return strip_comments_keep_strings(function_body(cls.text, cls.clean, name))
        return function_body(cls.clean, cls.clean, name)


class CogDeathBiasRoleTests(unittest.TestCase):
    """BOTC_CogDeathBiasRole：只有「悟道者 / 提线木偶 + 认知身份是呆瓜 / 月之子」才返回那张卡。"""

    def run_bias(self, q: int, true_role: int, believed: int) -> int:
        funcs = {
            "BOTC_SeatTrueRole": lambda seat: true_role,
            "BOTC_BelievedRole": lambda seat: believed,
        }
        return run_function_body(
            _Source.body("BOTC_CogDeathBiasRole", strings=True), {}, funcs, params=["q"], args=[q]
        )

    def test_wudao_believes_klutz(self) -> None:
        self.assertEqual(self.run_bias(5, 118, 63), 63)

    def test_wudao_believes_moonchild(self) -> None:
        self.assertEqual(self.run_bias(5, 118, 36), 36)

    def test_marionette_believes_klutz(self) -> None:
        self.assertEqual(self.run_bias(5, 93, 63), 63)

    def test_marionette_believes_moonchild(self) -> None:
        self.assertEqual(self.run_bias(5, 93, 36), 36)

    def test_real_klutz_and_moonchild_are_not_cognition(self) -> None:
        # 真身走 BOTC_KlutzCheck / BOTC_MoonChildCheck，这里必须一律拒绝。
        self.assertEqual(self.run_bias(5, 63, 63), -1)
        self.assertEqual(self.run_bias(5, 36, 36), -1)

    def test_other_cognition_sources_are_rejected(self) -> None:
        # 酒鬼（14）/ 疯子（38）/ 隐士（174）不在本次范围内。
        for true_role in (14, 38, 174, 0, -1):
            with self.subTest(true_role=true_role):
                self.assertEqual(self.run_bias(5, true_role, 63), -1)

    def test_other_believed_roles_are_rejected(self) -> None:
        # 认知身份不是「死亡后选人」形态的外来者时不触发。
        for believed in (0, 14, 38, 61, 137, 174, 93, -1):
            with self.subTest(believed=believed):
                self.assertEqual(self.run_bias(5, 118, believed), -1)

    def test_seat_bounds(self) -> None:
        self.assertEqual(self.run_bias(1, 118, 63), -1)
        self.assertEqual(self.run_bias(0, 118, 63), -1)
        self.assertEqual(self.run_bias(14, 118, 63), -1)

    def test_reads_live_belief_without_caching(self) -> None:
        """开局发放与中途变更 / 同步都走同一份 BOTC_BelievedRole()，不缓存旧认知。"""
        state = {"tr": 118, "br": 63}
        funcs = {
            "BOTC_SeatTrueRole": lambda seat: state["tr"],
            "BOTC_BelievedRole": lambda seat: state["br"],
        }
        body = _Source.body("BOTC_CogDeathBiasRole", strings=True)
        self.assertEqual(run_function_body(body, {}, funcs, params=["q"], args=[5]), 63)
        state["br"] = 0                      # 中途改成别的认知身份
        self.assertEqual(run_function_body(body, {}, funcs, params=["q"], args=[5]), -1)
        state["tr"] = 93                     # 中途换成提线木偶 + 月之子
        state["br"] = 36
        self.assertEqual(run_function_body(body, {}, funcs, params=["q"], args=[5]), 36)


class CogDeathCheckTests(unittest.TestCase):
    """BOTC_CogDeathCheck：按认知身份启动同一条死亡选择，并带 cog=true。"""

    def harness(self, role: int, seat_on: bool = True, fang_skip: int = 0):
        scope = {
            "g_seatOn": Array(14, "g_seatOn"),
            "g_fangSkipSeat": fang_skip,
        }
        scope["g_seatOn"].set(5, seat_on)
        started = []

        def start(q: int, r: int, src: int, cog: bool) -> None:
            started.append((q, r, src, cog))

        funcs = {
            "BOTC_CogDeathBiasRole": lambda q: role,
            "BOTC_DeathChoiceStart": start,
        }
        return scope, funcs, started

    def run_check(self, role: int, src_role: int = -1, **kwargs):
        scope, funcs, started = self.harness(role, **kwargs)
        run_function_body(
            _Source.body("BOTC_CogDeathCheck", strings=True),
            scope,
            funcs,
            params=["q", "srcRole"],
            args=[5, src_role],
        )
        return started

    def test_starts_cog_choice_for_believed_klutz(self) -> None:
        self.assertEqual(self.run_check(63), [(5, 63, -1, True)])

    def test_starts_cog_choice_with_death_source(self) -> None:
        # 暴乱（181）致死要沿用 3 秒窗口：srcRole 必须透传。
        self.assertEqual(self.run_check(36, 181), [(5, 36, 181, True)])

    def test_skips_when_not_cognition_role(self) -> None:
        self.assertEqual(self.run_check(-1), [])

    def test_skips_fang_transformed_seat(self) -> None:
        self.assertEqual(self.run_check(63, fang_skip=5), [])

    def test_skips_inactive_seat(self) -> None:
        self.assertEqual(self.run_check(63, seat_on=False), [])


class CogDeathPickTests(unittest.TestCase):
    """BOTC_CogDeathPick：只留痕 + 收尾，不产生任何真身效果。"""

    def harness(self, role: int = 63, living=(6,), public_dead=(), on=(5, 6)):
        scope = {
            "g_dcRole": Array(14, "g_dcRole"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_teller": 1,
        }
        scope["g_dcRole"].set(5, role)
        for seat in on:
            scope["g_seatOn"].set(seat, True)
        calls = {"end": [], "notice": [], "pm": []}
        funcs = {
            "BOTC_TargetIsLiving": lambda t: t in living,
            "BOTC_PublicDead": lambda t: t in public_dead,
            "BOTC_Notice": lambda pid, s: calls["notice"].append((pid, s)),
            "BOTC_PmStore": lambda pid, s: calls["pm"].append((pid, s)),
            "BOTC_SeatPid": lambda seat: 100 + seat,
            "BOTC_NameStr": lambda seat: f"座位{seat}",
            "BOTC_RoleNameSafe": lambda r: {36: "月之子", 63: "呆瓜"}.get(r, "未定"),
            "BOTC_SeatTrueRole": lambda seat: 93,
            "BOTC_DeathChoiceEnd": lambda seat: calls["end"].append(seat),
        }
        return scope, funcs, calls

    def run_pick(self, q: int, **kwargs):
        scope, funcs, calls = self.harness(**kwargs)
        run_function_body(
            _Source.body("BOTC_CogDeathPick", strings=True),
            scope,
            funcs,
            params=["p", "q"],
            args=[5, q],
        )
        return calls

    def test_records_choice_and_ends(self) -> None:
        calls = self.run_pick(6)
        self.assertEqual(calls["end"], [5])
        self.assertTrue(calls["notice"])
        self.assertIn("已记录你的选择", calls["notice"][0][1])
        self.assertTrue(calls["pm"])
        self.assertIn("认知偏差·呆瓜", calls["pm"][0][1])
        self.assertIn("不判胜负", calls["pm"][0][1])

    def test_never_leaks_cognition_marker_to_player(self) -> None:
        calls = self.run_pick(6)
        for _, text in calls["notice"]:
            self.assertNotIn("认知偏差", text)
            self.assertNotIn("提线木偶", text)
            self.assertNotIn("悟道者", text)

    def test_rejects_self(self) -> None:
        calls = self.run_pick(5)
        self.assertEqual(calls["end"], [])
        self.assertEqual(calls["pm"], [])
        self.assertIn("不是他自己", calls["notice"][0][1])

    def test_rejects_dead_target(self) -> None:
        calls = self.run_pick(6, living=())
        self.assertEqual(calls["end"], [])
        self.assertEqual(calls["pm"], [])

    def test_rejects_public_dead_target(self) -> None:
        calls = self.run_pick(6, public_dead=(6,))
        self.assertEqual(calls["end"], [])
        self.assertEqual(calls["pm"], [])

    def test_ignores_unknown_death_choice_role(self) -> None:
        calls = self.run_pick(6, role=0)
        self.assertEqual(calls["end"], [])
        self.assertEqual(calls["pm"], [])

    def test_body_has_no_real_settlement_calls(self) -> None:
        body = _Source.body("BOTC_CogDeathPick", raw=True)
        for needle in (
            "BOTC_KlutzPick",
            "BOTC_MoonChildDeclare",
            "BOTC_ShowWin",
            "BOTC_MarkDeath",
            "BOTC_SeatAlign",
            "g_klutzDone",
            "g_moonDone",
        ):
            self.assertNotIn(needle, body)


class DeathChoiceTagTests(unittest.TestCase):
    """BOTC_DeathChoiceTag：说书人提示必须能区分真身与认知偏差。"""

    def run_tag(self, cog: bool) -> str:
        scope = {"g_dcCog": Array(14, "g_dcCog")}
        scope["g_dcCog"].set(5, cog)
        funcs = {"BOTC_RoleNameSafe": lambda r: {36: "月之子", 63: "呆瓜"}.get(r, "未定")}
        return run_function_body(
            _Source.body("BOTC_DeathChoiceTag", strings=True),
            scope,
            funcs,
            params=["q", "role"],
            args=[5, 63],
        )

    def test_real_role_label(self) -> None:
        self.assertEqual(self.run_tag(False), "【呆瓜】")

    def test_cognition_label(self) -> None:
        self.assertEqual(self.run_tag(True), "【认知偏差·呆瓜】")


class CogDeathWiringTests(unittest.TestCase):
    """流程接线：触发点齐全、真身不变、认知标记的生命周期完整。"""

    def test_every_real_trigger_also_runs_cognition_check(self) -> None:
        # 5 处真身触发点（死亡公开 / 红叉 / MarkDeath / 炸弹人 / 活尸 / 天亮）共 7 条调用。
        self.assertEqual(_Source.text.count("BOTC_CogDeathCheck(q"), 7)

    def test_real_roles_keep_their_own_path(self) -> None:
        for name, role in (("BOTC_MoonChildCheck", 36), ("BOTC_KlutzCheck", 63)):
            with self.subTest(name=name):
                body = _Source.body(name, raw=True)
                self.assertIn(f"BOTC_HasAbility(q, {role})", body)
                self.assertIn(f"BOTC_DeathChoiceStart(q, {role}, srcRole, false);", body)

    def test_cognition_path_starts_with_cog_flag(self) -> None:
        body = _Source.body("BOTC_CogDeathCheck", raw=True)
        self.assertIn("BOTC_DeathChoiceStart(q, role, srcRole, true);", body)

    def test_cognition_reads_existing_belief_layer(self) -> None:
        # 不另建一套认知存储：现读 BOTC_BelievedRole。
        body = _Source.body("BOTC_CogDeathBiasRole", raw=True)
        self.assertIn("BOTC_BelievedRole(q)", body)
        self.assertNotIn("g_cog", body)

    def test_player_confirm_is_intercepted(self) -> None:
        body = _Source.body("BOTC_SkillConfirmCore", raw=True)
        gate = body.index("if (g_dcCog[p])")
        self.assertIn("BOTC_CogDeathPick(p, g_skillT1[p]);", body[gate:])
        self.assertLess(gate, body.index("BOTC_KlutzPick(p, g_skillT1[p]);"))

    def test_storyteller_confirm_is_intercepted(self) -> None:
        body = _Source.body("BOTC_DeathChoiceStConfirm", raw=True)
        gate = body.index("if (g_dcCog[q])")
        self.assertIn("BOTC_CogDeathPick(q, t);", body[gate:])
        self.assertLess(gate, body.index("BOTC_KlutzPick(q, t);"))

    def test_flag_is_cleared_and_swapped(self) -> None:
        self.assertIn("g_dcCog[q] = false;", _Source.body("BOTC_DeathChoiceEnd", raw=True))
        self.assertIn("g_dcCog[q] = false;", _Source.body("BOTC_DeathChoiceResetAll", raw=True))
        swap = _Source.body("BOTC_SwapPerSeatRuntime", raw=True)
        self.assertIn("g_dcCog[x] = g_dcCog[y]", swap)

    def test_flag_is_set_only_after_the_repeat_guard(self) -> None:
        body = _Source.body("BOTC_DeathChoiceStart", raw=True)
        guard = body.index("if (g_dcOn[q] || g_dcSt[q])")
        self.assertLess(guard, body.index("g_dcCog[q] = cog;"))


if __name__ == "__main__":
    unittest.main()
