"""赏金猎人（90）· 首夜黄昏由说书人选择转邪恶（2026-12-28）。

用户口径：
  · 配板阶段不再自动随机挑一名镇民转邪恶；
  · 游戏正式开始后的首个夜晚黄昏，在传奇角色（革命者 / 天使）行动之后，
    如果赏金猎人在场且尚未转化，由说书人点选一名镇民加入邪恶阵营；
  · 被选玩家当场收到私聊，说书人侧记录来源；只触发一次；
  · 没有合法目标或说书人取消时给明确提示，不自动随机；
  · 非赏金猎人局、卡扎力相克、无神论局都不触发转化。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
结构用例锁定黄昏 / 自动唤醒里的调用顺序与面板接线。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BOUNTY = 90          # 赏金猎人
KAZALI = 135         # 卡扎力
TOKEN_GOOD = 14      # 「善良」token
TOKEN_EVIL = 15      # 「邪恶」token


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


def find_span(source: str, name: str) -> tuple[int, int]:
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing >= 0:
            return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def code_body(source: str, name: str) -> str:
    """取函数体：去掉注释、保留字符串（供 galaxy_lite 执行带文案的函数）。"""
    start, end = find_span(source, name)
    text = source[start:end]
    out = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        following = text[index + 1] if index + 1 < size else "\0"
        if char == '"':
            out.append(char)
            index += 1
            while index < size:
                inner = text[index]
                out.append(inner)
                if inner == "\\" and index + 1 < size:
                    out.append(text[index + 1])
                    index += 2
                    continue
                index += 1
                if inner == '"':
                    break
            continue
        if char == "/" and following == "/":
            newline = text.find("\n", index)
            if newline < 0:
                break
            out.append("\n")
            index = newline + 1
            continue
        if char == "/" and following == "*":
            closing = text.find("*/", index + 2)
            index = size if closing < 0 else closing + 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def token_arrays(pick: int | None = None) -> Array:
    tok = Array(14 * 14 * 256, "g_tokOn")
    if pick is not None:
        tok.set(((1 * 14) + pick) * 256 + TOKEN_GOOD, True)
    return tok


class DuskStepTests(unittest.TestCase):
    """BOTC_BountyFirstDuskBegin：触发条件、无目标 / 非赏金局 / 相克 / 无神论提示。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = code_body(cls.text, "BOTC_BountyFirstDuskBegin")

    def run_dusk(self, bounty_seat: int = 2, kazali: bool = False, atheist: bool = False,
                 evil_seat: int = 0, target: bool = True):
        scope = {
            "g_nightNum": 1,
            "g_teller": 1,
            "g_bountyDuskDone": False,
            "g_bountyDuskSeat": 0,
        }
        opened = []
        pm = []
        funcs = {
            "BOTC_SeatOfRole": lambda r: bounty_seat if r == BOUNTY else 0,
            "BOTC_RoleInPlay": lambda r: kazali if r == KAZALI else False,
            "BOTC_AtheistOn": lambda: atheist,
            "BOTC_BountyEvilSeat": lambda: evil_seat,
            "BOTC_BountyTargetExists": lambda except_seat: target,
            "BOTC_PmStore": lambda who, msg: pm.append(msg),
            "BOTC_ManualDeathOpen": lambda src, role: opened.append((src, role)),
        }
        run_function_body(self.body, scope, funcs)
        return scope, opened, pm

    def test_opens_panel_after_dusk_with_bounty_present(self) -> None:
        scope, opened, pm = self.run_dusk()
        self.assertEqual(opened, [(2, BOUNTY)])
        self.assertEqual(scope["g_bountyDuskSeat"], 2)
        self.assertFalse(scope["g_bountyDuskDone"])
        self.assertTrue(any("首夜黄昏" in m for m in pm))

    def test_non_bounty_game_does_not_trigger(self) -> None:
        scope, opened, pm = self.run_dusk(bounty_seat=0)
        self.assertEqual(opened, [])
        self.assertEqual(pm, [])
        self.assertTrue(scope["g_bountyDuskDone"])

    def test_no_target_gives_clear_notice_without_random_pick(self) -> None:
        scope, opened, pm = self.run_dusk(target=False)
        self.assertEqual(opened, [])
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertTrue(any("没有可转为邪恶的存活镇民" in m for m in pm))

    def test_kazali_jinx_skips_conversion(self) -> None:
        scope, opened, pm = self.run_dusk(kazali=True)
        self.assertEqual(opened, [])
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertTrue(any("卡扎力" in m for m in pm))

    def test_atheist_game_skips_conversion(self) -> None:
        scope, opened, pm = self.run_dusk(atheist=True)
        self.assertEqual(opened, [])
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertTrue(any("无神论" in m for m in pm))

    def test_already_converted_does_not_repeat(self) -> None:
        scope, opened, pm = self.run_dusk(evil_seat=4)
        self.assertEqual(opened, [])
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertTrue(any("不再重复转化" in m for m in pm))


class ConfirmAndCancelTests(unittest.TestCase):
    """说书人确认 / 取消：token、阵营私聊、说书人来源记录与只触发一次。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.confirm = code_body(cls.text, "BOTC_MdAskConfirm")
        cls.cancel = code_body(cls.text, "BOTC_MdAskCancel")
        cls.dusk = code_body(cls.text, "BOTC_BountyFirstDuskBegin")

    def confirm_scope(self, pick: int = 5, bounty_seat: int = 2):
        seat_on = Array(14, "g_seatOn")
        seat_on.set(pick, True)
        seat_on.set(bounty_seat, True)
        skill = Array(14, "g_skillT1")
        skill.set(1, pick)
        return {
            "g_nightNum": 1,
            "g_teller": 1,
            "g_mdAsk": True,
            "g_mdRole": BOUNTY,
            "g_mdSrc": bounty_seat,
            "g_bountyDuskSeat": bounty_seat,
            "g_bountyDuskDone": False,
            "g_seatOn": seat_on,
            "g_skillT1": skill,
            "g_tokOn": token_arrays(pick),
        }

    def confirm_funcs(self, records: dict):
        return {
            "BOTC_SeatDead": lambda q: False,
            "BOTC_SeatAlign": lambda q: 0,
            "BOTC_BountyEvilSeatAllowed": lambda seat, pick: True,
            "BOTC_HolySoulBlocks": lambda q: False,
            "BOTC_PairClearSeat": lambda q: records["cleared"].append(q),
            "BOTC_TellAlignChange": lambda q, a: records["told"].append((q, a)),
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_GrimRender": lambda who: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_PmStore": lambda who, msg: records["pm"].append(msg),
            "BOTC_PeriodRecord": lambda msg: records["period"].append(msg),
            "BOTC_PeriodStr": lambda: "第1夜",
            "BOTC_Notice": lambda who, msg: records["notice"].append(msg),
        }

    def new_records(self):
        return {"cleared": [], "told": [], "pm": [], "period": [], "notice": []}

    def test_confirm_places_token_tells_player_and_records_source(self) -> None:
        scope = self.confirm_scope()
        records = self.new_records()
        run_function_body(self.confirm, scope, self.confirm_funcs(records))
        tok = scope["g_tokOn"]
        self.assertTrue(tok.get(((1 * 14) + 5) * 256 + TOKEN_EVIL))
        self.assertFalse(tok.get(((1 * 14) + 5) * 256 + TOKEN_GOOD))
        self.assertEqual(records["told"], [(5, 1)])
        self.assertEqual(records["cleared"], [5])
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertEqual(scope["g_bountyDuskSeat"], 0)
        self.assertFalse(scope["g_mdAsk"])
        self.assertTrue(any("来源：赏金猎人" in m for m in records["pm"]))
        self.assertTrue(any("因赏金猎人加入邪恶阵营" in m for m in records["period"]))

    def test_confirm_rejects_bounty_hunter_self(self) -> None:
        scope = self.confirm_scope(pick=2, bounty_seat=2)
        records = self.new_records()
        funcs = self.confirm_funcs(records)
        funcs["BOTC_BountyEvilSeatAllowed"] = lambda seat, pick: seat != pick
        run_function_body(self.confirm, scope, funcs)
        self.assertTrue(scope["g_mdAsk"])
        self.assertEqual(records["told"], [])
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 2) * 256 + TOKEN_EVIL))
        self.assertTrue(any("不能是赏金猎人本人" in m for m in records["notice"]))

    def test_cancel_gives_clear_notice_and_no_token(self) -> None:
        scope = {
            "g_teller": 1,
            "g_mdAsk": True,
            "g_mdRole": BOUNTY,
            "g_mdSrc": 2,
            "g_bountyDuskSeat": 2,
            "g_bountyDuskDone": False,
            "g_tokOn": token_arrays(),
        }
        pm = []
        run_function_body(self.cancel, scope, {"BOTC_PmStore": lambda who, msg: pm.append(msg)})
        self.assertTrue(scope["g_bountyDuskDone"])
        self.assertEqual(scope["g_bountyDuskSeat"], 0)
        self.assertFalse(scope["g_mdAsk"])
        self.assertTrue(any("取消" in m and "不会自动随机" in m for m in pm))
        self.assertFalse(scope["g_tokOn"].get(((1 * 14) + 5) * 256 + TOKEN_EVIL))

    def test_step_triggers_only_once_after_confirmation(self) -> None:
        scope = self.confirm_scope()
        records = self.new_records()
        run_function_body(self.confirm, scope, self.confirm_funcs(records))
        self.assertTrue(scope["g_bountyDuskDone"])

        opened = []
        dusk_funcs = {
            "BOTC_SeatOfRole": lambda r: 2,
            "BOTC_RoleInPlay": lambda r: False,
            "BOTC_AtheistOn": lambda: False,
            "BOTC_BountyEvilSeat": lambda: 5,
            "BOTC_BountyTargetExists": lambda except_seat: True,
            "BOTC_PmStore": lambda who, msg: None,
            "BOTC_ManualDeathOpen": lambda src, role: opened.append((src, role)),
        }
        run_function_body(self.dusk, scope, dusk_funcs)
        self.assertEqual(opened, [])
        self.assertEqual(scope["g_bountyDuskSeat"], 0)


class StructuralTests(unittest.TestCase):
    """配板不再自动转，且黄昏步骤排在传奇角色之后、确认 / 取消接线完整。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.dusk = function_body(cls.text, "BOTC_FirstNightDuskBegin")
        cls.wake = function_body(cls.text, "BOTC_AutoWakeNext")
        cls.step = function_body(cls.text, "BOTC_BountyFirstDuskBegin")
        cls.confirm = function_body(cls.text, "BOTC_MdAskConfirm", clean=False)
        cls.cancel = function_body(cls.text, "BOTC_MdAskCancel", clean=False)

    def test_setup_no_longer_auto_converts(self) -> None:
        setup = function_body(self.text, "BOTC_SetupAdjustRun")
        self.assertNotIn("BOTC_BountySetupEvil", setup)
        self.assertNotIn("BOTC_BountySetupEvil", self.text)
        self.assertNotIn("BOTC_BountyPickEvilSeat", self.text)
        self.assertNotIn("g_bountySetupDone", self.text)

    def test_dusk_runs_bounty_after_legend_actions(self) -> None:
        self.assertIn("BOTC_BountyFirstDuskBegin();", self.dusk)
        self.assertLess(self.dusk.index("BOTC_RevFirstNightBegin();"),
                        self.dusk.index("BOTC_BountyFirstDuskBegin();"))
        self.assertLess(self.dusk.index("BOTC_AngelFirstNightStep();"),
                        self.dusk.index("BOTC_BountyFirstDuskBegin();"))

    def test_auto_wake_runs_bounty_after_angel(self) -> None:
        self.assertLess(self.wake.index("BOTC_AngelFirstNightStep();"),
                        self.wake.index("BOTC_BountyFirstDuskBegin();"))
        self.assertIn("g_nightNum == 1 && !g_bountyDuskDone", self.wake)

    def test_confirm_and_cancel_use_dusk_context(self) -> None:
        self.assertIn("g_bountyDuskSeat >= 2", self.confirm)
        self.assertIn("g_bountyDuskDone = true;", self.confirm)
        self.assertIn("来源：赏金猎人", self.confirm)
        self.assertIn("g_bountyDuskSeat >= 2", self.cancel)
        self.assertIn("g_bountyDuskDone = true;", self.cancel)

    def test_dusk_step_guards_single_trigger(self) -> None:
        self.assertIn("g_nightNum != 1 || g_bountyDuskDone", self.step)
        self.assertEqual(self.step.count("g_bountyDuskDone = true;"), 5)
        self.assertIn("BOTC_BountyTargetExists(bs)", self.step)


if __name__ == "__main__":
    unittest.main()
