"""说书人手动唤醒与自动唤醒的「建立私聊」一致性回归（2026-12-22）。

问题：说书人手动唤醒自定义角色（301..500）时只写了说书人日志，没有像自动唤醒那样
建立说书人 ↔ 该玩家的私聊入口。根因是 ``BOTC_WakeManualApply()`` 把「自定义角色不弹
能力面板」和「不建立私聊」写在同一个 ``!BOTC_RoleIsCustom(own)`` 守卫里。

用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体：

* ``BOTC_WakeManualApply()``：手动唤醒成立后必须调用一次 ``BOTC_TellerPmTo(q)``；
  自定义角色与内置角色一致；插入结算（排队唤醒）同样建立私聊；
* ``BOTC_TellerPmTo()``：真正建出 1:1 会话、把说书人的聊天切到私聊；
  越界座位 / 未入座 / 已退出（蓝叉）不建空房；
* 收回唤醒、唤醒被拒绝（死亡 / 离场 / 未入座等由 ``BOTC_WakeApply`` 拦下的情况）
  不得误建私聊；
* 自动唤醒链路的结构不变：``BOTC_AutoWakeNext()`` 仍在唤醒成功后调用
  ``BOTC_TellerPmTo(chatTo)``。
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
TELLER = 1
CUSTOM_ROLE_INDEX = 301


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


_CLEAN: str | None = None


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class ChatHarness:
    """手动唤醒 + 真实 BOTC_TellerPmTo 的共享状态。"""

    def __init__(self) -> None:
        self.scope = {
            "g_teller": TELLER,
            # BOTC_WakeManualApply 用到的唤醒状态
            "g_awake": Array(14, "g_awake"),
            "g_boffinActing": Array(14, "g_boffinActing"),
            "g_boffinActingSource": Array(14, "g_boffinActingSource"),
            "g_boffinDoneBy": Array(196, "g_boffinDoneBy"),
            "g_grantActing": Array(14, "g_grantActing"),
            "g_grantDoneNight": Array(14, "g_grantDoneNight"),
            "g_bnestActing": Array(14, "g_bnestActing"),
            "g_bnestSource": Array(14, "g_bnestSource"),
            "g_bnestDoneBy": Array(196, "g_bnestDoneBy"),
            "g_insertWake": Array(14, "g_insertWake"),
            "g_autoWoke": Array(14, "g_autoWoke"),
            "g_autoLast": 0,
            "g_manualWakeInsert": False,
            "g_manualWakeSeat": 0,
            "g_manualWakeDoneBefore": False,
            "g_wakeDone": False,
            # 私聊状态
            "g_who": Array(14, "g_who"),
            "g_leftDeadP": Array(14, "g_leftDeadP"),
            "g_mySess": Array(14, "g_mySess"),
            "g_sessAlive": Array(14, "g_sessAlive"),
            "g_member": Array(196, "g_member"),
            "g_joinPending": Array(14, "g_joinPending"),
            "g_joinWho": Array(14, "g_joinWho"),
            "g_lmSess": 0,
            "g_chatSay": Array(14, "g_chatSay"),
        }
        self.wake_apply_calls: list[tuple[int, bool]] = []
        self.wake_result = True
        self.dissolve_calls: list[int] = []
        self.render_calls = 0
        self.create_calls: list[tuple[int, int]] = []
        self._wake_body = function_body("BOTC_WakeManualApply")
        self._pm_body = function_body("BOTC_TellerPmTo")
        self._chat_funcs = {
            "BOTC_CreateSess": self.create_sess,
            "BOTC_SayRender": lambda p: None,
            "BOTC_RefreshSessListAll": lambda: None,
            "BOTC_ManInfoReShow": lambda: None,
            # 【测试模式 · 假座位不建私聊】（2026-12-26）：默认按「正常局 + 有真人客户端」，
            # 这一组用例只验证普通私聊链路；假座位的跳过见 test_testmode_proxy_delivery.py。
            "BOTC_TestSoloOn": lambda: False,
            "BOTC_SeatHasHuman": lambda seat: True,
        }

    # ── 私聊底层：模拟 BOTC_CreateSess 的最小可用状态 ──────────────
    def create_sess(self, a: int, b: int) -> None:
        self.create_calls.append((a, b))
        alive = self.scope["g_sessAlive"]
        for s in range(1, 14):
            if alive.get(s):
                continue
            alive.set(s, True)
            self.scope["g_member"].set((s * 14) + a, True)
            self.scope["g_member"].set((s * 14) + b, True)
            self.scope["g_mySess"].set(a, s)
            self.scope["g_mySess"].set(b, s)
            return

    def teller_pm_to(self, seat: int) -> None:
        run_function_body(
            self._pm_body,
            self.scope,
            self._chat_funcs,
            params=["seat"],
            args=[seat],
        )

    def wake_apply(self, q: int, manual: bool) -> None:
        """模拟一次唤醒：wake_result 为真 / 假表示是否真的进入唤醒状态。"""
        self.wake_apply_calls.append((q, manual))
        self.scope["g_awake"].set(q, self.wake_result)

    # ── 运行入口 ──────────────────────────────────────────────────
    def run(self, seat: int, wake_result: bool = True, custom: bool = False) -> None:
        self.wake_result = wake_result
        funcs = {
            "BOTC_WakeApply": self.wake_apply,
            "BOTC_TellerPmTo": self.teller_pm_to,
            "BOTC_RoleIsCustom": lambda r: custom,
            "BOTC_DissolveSessForNight": lambda s: self.dissolve_calls.append(s),
            "BOTC_WakeRender": self._wake_render,
        }
        run_function_body(
            self._wake_body,
            self.scope,
            funcs,
            params=["q"],
            args=[seat],
        )

    def _wake_render(self) -> None:
        self.render_calls += 1

    # ── 断言辅助 ──────────────────────────────────────────────────
    def session_with(self, player: int) -> int:
        return int(self.scope["g_mySess"].get(player))

    def members(self, sess: int) -> list[int]:
        return [
            p
            for p in range(1, 14)
            if self.scope["g_member"].get((sess * 14) + p)
        ]


class ManualWakeChatTests(unittest.TestCase):
    """手动唤醒成立后必须建立说书人私聊。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def harness(self, seat: int = 5) -> ChatHarness:
        h = ChatHarness()
        h.scope["g_who"].set(seat, seat)
        return h

    def test_custom_role_manual_wake_opens_chat(self) -> None:
        h = self.harness()
        h.run(5, custom=True)
        self.assertTrue(h.scope["g_awake"].get(5))
        self.assertEqual(h.create_calls, [(TELLER, 5)])
        sess = h.session_with(5)
        self.assertGreaterEqual(sess, 1)
        self.assertEqual(sorted(h.members(sess)), [TELLER, 5])
        self.assertEqual(h.scope["g_chatSay"].get(TELLER), 1)

    def test_builtin_role_manual_wake_opens_chat(self) -> None:
        h = self.harness()
        h.run(5, custom=False)
        self.assertTrue(h.scope["g_awake"].get(5))
        self.assertEqual(h.create_calls, [(TELLER, 5)])
        self.assertEqual(sorted(h.members(h.session_with(5))), [TELLER, 5])

    def test_queued_manual_wake_opens_chat_without_taking_over_button(self) -> None:
        # 有人正在行动时排队的「插入结算」同样要进私聊，但不能占用【结束手动唤醒】。
        h = self.harness()
        h.scope["g_manualWakeInsert"] = True
        h.run(5, custom=True)
        self.assertEqual(h.create_calls, [(TELLER, 5)])
        self.assertEqual(h.scope["g_manualWakeSeat"], 0)
        self.assertFalse(h.scope["g_manualWakeInsert"])

    def test_existing_chat_is_reused_instead_of_rebuilt(self) -> None:
        h = self.harness()
        h.scope["g_sessAlive"].set(3, True)
        h.scope["g_member"].set((3 * 14) + TELLER, True)
        h.scope["g_member"].set((3 * 14) + 5, True)
        h.scope["g_mySess"].set(TELLER, 3)
        h.scope["g_mySess"].set(5, 3)
        h.run(5, custom=True)
        self.assertEqual(h.create_calls, [])
        self.assertEqual(h.scope["g_chatSay"].get(TELLER), 1)
        self.assertEqual(h.session_with(5), 3)

    def test_withdraw_does_not_open_chat(self) -> None:
        h = self.harness()
        h.scope["g_awake"].set(5, True)
        h.run(5, wake_result=False, custom=True)
        self.assertFalse(h.scope["g_awake"].get(5))
        self.assertEqual(h.create_calls, [])
        self.assertEqual(h.dissolve_calls, [])

    def test_refused_wake_does_not_open_chat(self) -> None:
        # 死亡 / 离场 / 未入座等被 BOTC_WakeApply 拦下的情况：没有真的唤醒就不建私聊。
        h = self.harness()
        h.run(5, wake_result=False, custom=True)
        self.assertFalse(h.scope["g_awake"].get(5))
        self.assertEqual(h.create_calls, [])

    def test_out_of_range_seat_is_ignored(self) -> None:
        for seat in (1, 14):
            with self.subTest(seat=seat):
                h = self.harness()
                h.run(seat, custom=True)
                self.assertEqual(h.wake_apply_calls, [])
                self.assertEqual(h.create_calls, [])

    def test_left_player_does_not_get_chat(self) -> None:
        h = self.harness()
        h.scope["g_leftDeadP"].set(5, True)
        h.run(5, custom=True)
        self.assertEqual(h.create_calls, [])

    def test_unseated_player_does_not_get_chat(self) -> None:
        # 未入座（g_who 没有有效玩家）：即使唤醒状态成立，也不建空私聊。
        h = self.harness()
        h.scope["g_who"].set(5, 0)
        h.run(5, wake_result=True, custom=True)
        self.assertTrue(h.scope["g_awake"].get(5))
        self.assertEqual(h.create_calls, [])

    def test_manual_apply_has_no_custom_role_branch(self) -> None:
        # 防回归：建立私聊不能再次被「自定义角色不弹面板」的守卫一起跳过。
        body = function_body("BOTC_WakeManualApply")
        self.assertNotIn("BOTC_RoleIsCustom", body)
        self.assertIn("BOTC_TellerPmTo(q);", body)


class TellerPmToTests(unittest.TestCase):
    """BOTC_TellerPmTo 自身的边界。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def harness(self) -> ChatHarness:
        h = ChatHarness()
        h.scope["g_who"].set(5, 5)
        return h

    def test_valid_seat_creates_one_to_one(self) -> None:
        h = self.harness()
        h.teller_pm_to(5)
        self.assertEqual(h.create_calls, [(TELLER, 5)])
        self.assertEqual(sorted(h.members(h.session_with(5))), [TELLER, 5])
        self.assertEqual(h.scope["g_chatSay"].get(TELLER), 1)

    def test_invalid_seat_is_ignored(self) -> None:
        for seat in (1, 14, 0):
            with self.subTest(seat=seat):
                h = self.harness()
                h.teller_pm_to(seat)
                self.assertEqual(h.create_calls, [])

    def test_empty_seat_is_ignored(self) -> None:
        for player in (0, 14):
            with self.subTest(player=player):
                h = self.harness()
                h.scope["g_who"].set(5, player)
                h.teller_pm_to(5)
                self.assertEqual(h.create_calls, [])

    def test_left_player_is_ignored(self) -> None:
        h = self.harness()
        h.scope["g_leftDeadP"].set(5, True)
        h.teller_pm_to(5)
        self.assertEqual(h.create_calls, [])


class AutoWakeParityTests(unittest.TestCase):
    """自动唤醒链路保持原样。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.auto_body = function_body("BOTC_AutoWakeNext")
        cls.apply_body = function_body("BOTC_WakeApply")

    def test_auto_wake_still_opens_chat_after_successful_wake(self) -> None:
        self.assertIn("chatTo = best;", self.auto_body)
        self.assertIn("BOTC_TellerPmTo(chatTo);", self.auto_body)
        self.assertLess(
            self.auto_body.index("BOTC_TellerPmTo(chatTo);"),
            self.auto_body.index("BOTC_WakeRender();", self.auto_body.index("BOTC_TellerPmTo(chatTo);")),
        )

    def test_auto_wake_special_wakes_still_open_chat(self) -> None:
        # 书生 / 疯子×书生 / 狸猫 / 赋予能力 / 假能力等独立夜序也要建私聊。
        self.assertGreaterEqual(self.auto_body.count("BOTC_TellerPmTo(best);"), 6)

    def test_wake_apply_custom_branch_unchanged(self) -> None:
        # 自动路径的「自定义角色只记录状态」早退分支不能被本次修复改掉。
        self.assertIn("if (custom || (BOTC_RoleIsCustom(r))) {", self.apply_body)
        self.assertIn("BOTC_TellerPmTo(q);", self.apply_body)


if __name__ == "__main__":
    unittest.main()
