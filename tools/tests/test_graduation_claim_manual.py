"""《毕业考试》（板 18）声称 / 猜测：与其它剧本同流程，只停自动判定（2026-12-26）。

用户口径：
    · 板 18 的声称 / 猜测流程要和其它剧本完全一致：正常弹面板、正常选身份与座位、
      正常公聊声称；只取消后续的自动化判定（不自动结算 / 不自动判胜 / 不自动发 token / 不给结果），
      改由说书人手动处理，并给说书人一条私聊「本剧本需手动处理」；
    · 冷却、每日次数、按钮可见性、座位号与死亡状态校验保持与其它剧本一致；
    · 覆盖所有声称 / 猜测入口：猎手、精神病患者、月之子、呆瓜、猜书生、猜醉酒、猜落难、
      戏法师、炼金术士、杂耍艺人、维齐尔、哥布林、异教领袖，以及死后声称那一行；
    · 其它剧本行为不变（同一批函数在非板 18 上照常弹判定、照常结算）。

行为用例直接执行 ``scripts/BOTC.galaxy`` 的真实函数体（galaxy_lite）；
哥布林 / 异教领袖这两条内联在 ``BOTC_PickChoose`` 里的分支用「闸门必须排在公聊声称之后、
自动判胜与自动投票之前」的结构断言。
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


def claim_skip(manual: bool, calls: list):
    """替身：记录调用参数，按板号决定是否「静默跳过」。"""

    def impl(seat, what):
        calls.append((seat, what))
        return manual

    return impl


class ManualSkipHelperTests(unittest.TestCase):
    """闸门本身：板 18 发一条「本剧本需手动处理」，其它剧本什么都不做。"""

    def run_helper(self, manual: bool, pms: list) -> object:
        funcs = {
            "BOTC_BoardManualOnly": lambda: manual,
            "BOTC_PmStore": lambda p, text: pms.append((p, text)),
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        return run_body(
            "BOTC_ClaimManualSkip",
            {"g_teller": 1},
            funcs,
            ["seat", "what"],
            [5, "公开声称自己是【猎手】。"],
        )

    def test_board_18_sends_one_manual_notice(self) -> None:
        pms: list = []
        self.assertTrue(self.run_helper(True, pms))
        self.assertEqual(len(pms), 1, pms)
        self.assertEqual(pms[0][0], 1, "只私聊说书人")
        self.assertIn("座位5", pms[0][1])
        self.assertIn("本剧本需手动处理", pms[0][1])

    def test_other_boards_do_nothing(self) -> None:
        pms: list = []
        self.assertFalse(self.run_helper(False, pms))
        self.assertEqual(pms, [])

    def test_helper_is_the_only_manual_gate(self) -> None:
        # 旧的「只发公聊声明」路径已删除，避免两套并存。
        self.assertNotIn("BOTC_ClaimManualDeclare", RAW)
        self.assertIn("bool BOTC_ClaimManualSkip (", RAW)


class HunterClaimTests(unittest.TestCase):
    """猎手：公聊声称 + 每日一次照常，只跳过判定弹窗与自动击杀。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_started": True,
            "g_isNight": False,
            "g_who": Array(14, "g_who"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_moonDeclare": Array(14, "g_moonDeclare"),
            "g_klutzDeclare": Array(14, "g_klutzDeclare"),
            "g_psyDeclare": Array(14, "g_psyDeclare"),
            "g_declareUsed": Array(14, "g_declareUsed"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_seatOn": Array(14, "g_seatOn"),
        }
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        pub: list = []
        cds: list = []
        asks: list = []
        skips: list = []
        funcs = {
            "BOTC_TargetLeft": lambda q: False,
            "BOTC_SlayAskBusy": lambda: False,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: cds.append(p),
            "BOTC_SeatPid": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_SlayAsk": lambda p, q: asks.append((p, q)),
        }
        run_body("BOTC_DeclareSlay", scope, funcs, ["p", "q"], [5, 7])
        return scope, pub, cds, asks, skips

    def test_board_18_announces_and_keeps_accounting(self) -> None:
        scope, pub, cds, asks, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("声称自己是【猎手】", pub[0])
        self.assertIn("座位7", pub[0])
        self.assertTrue(scope["g_declareUsed"].get(5), "猎手每天一次的记账必须照常消耗")
        self.assertEqual(cds, [5], "声称冷却必须照常设置")
        self.assertEqual(asks, [], "板 18 不弹猎手判定框、不自动击杀")
        self.assertEqual(len(skips), 1, skips)
        self.assertIn("猎手", skips[0][1])

    def test_other_boards_still_ask_storyteller(self) -> None:
        scope, pub, cds, asks, _ = self.run_claim(False)
        self.assertEqual(asks, [(5, 7)], "其它剧本照常弹判定框")
        self.assertTrue(scope["g_declareUsed"].get(5))
        self.assertEqual(cds, [5])
        self.assertEqual(len(pub), 1)


class PsychopathClaimTests(unittest.TestCase):
    """精神病患者：公聊声称、当日封锁照常，只跳过驳回询问与自动结算。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_started": True,
            "g_isNight": False,
            "g_phase": 0,
            "g_dayNum": 2,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_psyDeclare": Array(14, "g_psyDeclare"),
            "g_psyDone": Array(14, "g_psyDone"),
            "g_psyDay": Array(14, "g_psyDay"),
            "g_psyLockDay": Array(14, "g_psyLockDay"),
            "g_psyRedoMust": Array(14, "g_psyRedoMust"),
            "g_psyRedoFrom": Array(14, "g_psyRedoFrom"),
            "g_alcBorrowBy": Array(14, "g_alcBorrowBy"),
        }
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        scope["g_declarePick"].set(5, True)
        scope["g_psyDeclare"].set(5, True)
        pub: list = []
        asks: list = []
        redo: list = []
        skips: list = []
        funcs = {
            "BOTC_SlayAskBusy": lambda: False,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_HasAbility": lambda q, r: r == 84,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_SeatPid": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_PsyAlchemistInScript": lambda: False,
            "BOTC_PsyRedoAsk": lambda p, q: redo.append((p, q)),
            "BOTC_PsyAsk": lambda p, q: asks.append((p, q)),
        }
        run_body("BOTC_PsyPick", scope, funcs, ["p", "q"], [5, 7])
        return scope, pub, asks, redo, skips

    def test_board_18_announces_but_skips_resolution(self) -> None:
        scope, pub, asks, redo, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("精神病患者", pub[0])
        self.assertTrue(scope["g_psyDone"].get(5), "每天一次的记账必须照常消耗")
        self.assertEqual(scope["g_psyLockDay"].get(5), 2, "猜拳后当日封锁声称照常")
        self.assertEqual(asks, [], "板 18 不自动结算")
        self.assertEqual(redo, [], "板 18 不弹驳回询问")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_resolve(self) -> None:
        scope, _, asks, _, _ = self.run_claim(False)
        self.assertEqual(asks, [(5, 7)], "其它剧本照常按目标结算")
        self.assertTrue(scope["g_psyDone"].get(5))


class MoonChildClaimTests(unittest.TestCase):
    """月之子：公聊声明与每天一次照常，只跳过「记下目标 + 今晚结算」。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_started": True,
            "g_isNight": False,
            "g_phase": 0,
            "g_nightNum": 1,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_moonDeclare": Array(14, "g_moonDeclare"),
            "g_moonDone": Array(14, "g_moonDone"),
            "g_moonClaimed": Array(14, "g_moonClaimed"),
            "g_moonPick": Array(14, "g_moonPick"),
            "g_moonPickNight": Array(14, "g_moonPickNight"),
            "g_moonPickGood": Array(14, "g_moonPickGood"),
            "g_moonBy": 0,
        }
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        scope["g_declarePick"].set(5, True)
        scope["g_moonDeclare"].set(5, True)
        pub: list = []
        ends: list = []
        pms: list = []
        skips: list = []
        funcs = {
            "BOTC_TargetIsLiving": lambda q: True,
            "BOTC_PublicDead": lambda q: False,
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_DeadClaimDayOK": lambda q: True,
            "BOTC_BigHintHide": lambda p: None,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_SeatPid": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_RegIsGood": lambda q: True,
            "BOTC_PmStore": lambda p, text: pms.append(text),
            "BOTC_DeathChoiceEnd": lambda q: ends.append(q),
        }
        run_body("BOTC_MoonChildDeclare", scope, funcs, ["p", "q"], [5, 7])
        return scope, pub, ends, pms, skips

    def test_board_18_announces_without_scheduling_death(self) -> None:
        scope, pub, ends, pms, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("月之子", pub[0])
        self.assertTrue(scope["g_moonClaimed"].get(5), "每天一次的记账必须照常消耗")
        self.assertFalse(scope["g_moonDone"].get(5))
        self.assertEqual(scope["g_moonPick"].get(5), 0, "板 18 不记目标、不安排今晚死亡")
        self.assertEqual(ends, [], "板 18 不进入死亡选择收尾")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_schedule_death(self) -> None:
        scope, _, ends, pms, _ = self.run_claim(False)
        self.assertTrue(scope["g_moonDone"].get(5))
        self.assertEqual(scope["g_moonPick"].get(5), 7)
        self.assertEqual(ends, [5])
        self.assertEqual(scope["g_moonPickNight"].get(5), 2, "选人当天只登记，结算留到下一个夜晚")
        self.assertTrue(any("下一个夜晚" in text for text in pms), pms)


class KlutzClaimTests(unittest.TestCase):
    """呆瓜：公聊声明与每天一次照常，只跳过判负 / 自动判胜。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_started": True,
            "g_isNight": False,
            "g_phase": 0,
            "g_klutzWaitSeat": 0,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_klutzDeclare": Array(14, "g_klutzDeclare"),
            "g_klutzDone": Array(14, "g_klutzDone"),
            "g_klutzClaimed": Array(14, "g_klutzClaimed"),
            "g_klutzPick": Array(14, "g_klutzPick"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_skillDlg": Array(14, "g_skillDlg"),
        }
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        scope["g_declarePick"].set(5, True)
        scope["g_klutzDeclare"].set(5, True)
        pub: list = []
        ends: list = []
        wins: list = []
        skips: list = []
        funcs = {
            "BOTC_TargetIsLiving": lambda q: True,
            "BOTC_PublicDead": lambda q: False,
            "BOTC_HasAbility": lambda q, r: r == 63,
            "BOTC_DeadClaimDayOK": lambda q: True,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_SeatGroup": lambda q: q,
            "DialogSetVisible": lambda dlg, grp, show: None,
            "PlayerGroupSingle": lambda p: p,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_SeatPid": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_ProtectTokOn": lambda q, t: False,
            "BOTC_PmStore": lambda p, text: None,
            "BOTC_SeatAlign": lambda q: 0,
            "BOTC_KlutzTargetEvil": lambda q: True,
            "BOTC_ShowWin": lambda side, a, b: wins.append(side),
            "BOTC_DeathChoiceEnd": lambda q: ends.append(q),
        }
        run_body("BOTC_KlutzPick", scope, funcs, ["p", "q"], [5, 7])
        return scope, pub, ends, wins, skips

    def test_board_18_announces_without_auto_verdict(self) -> None:
        scope, pub, ends, wins, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("呆瓜", pub[0])
        self.assertTrue(scope["g_klutzClaimed"].get(5), "每天一次的记账必须照常消耗")
        self.assertEqual(wins, [], "板 18 不自动判胜")
        self.assertEqual(ends, [5], "死亡选择状态仍要收尾")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_auto_verdict(self) -> None:
        _, _, ends, wins, _ = self.run_claim(False)
        self.assertTrue(wins, "其它剧本照常判负 / 判胜")
        self.assertEqual(ends, [5])


class GuessClaimTests(unittest.TestCase):
    """猜书生 / 猜醉酒：每局一次与提交反馈照常，只跳过 token 与自动结果。"""

    def pedant_scope(self) -> dict:
        return {
            "g_teller": 1,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_pedantKnown": Array(14, "g_pedantKnown"),
            "g_pedantGuessUsed": Array(14, "g_pedantGuessUsed"),
            "g_pedantChanceUsed": False,
        }

    def pedant_funcs(self, manual: bool, notices: list, skips: list, grim: list) -> dict:
        return {
            "BOTC_DeclareRender": lambda: None,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_IsDemonSeat": lambda p: False,
            "BOTC_IsLunatic": lambda p: False,
            "BOTC_SeatTrueRole": lambda q: 44,
            "BOTC_RoleTeam": lambda r: 0,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_GrimRender": lambda p: grim.append(p),
        }

    def test_pedant_guess_board_18_skips_tokens(self) -> None:
        scope = self.pedant_scope()
        scope["g_who"].set(5, 5)
        notices: list = []
        skips: list = []
        grim: list = []
        run_body("BOTC_GuessPedant", scope, self.pedant_funcs(True, notices, skips, grim), ["p", "q"], [5, 7])
        self.assertTrue(scope["g_pedantGuessUsed"].get(5), "每局一次的记账必须照常消耗")
        self.assertFalse(scope["g_pedantChanceUsed"], "板 18 不消耗共享的真实机会")
        self.assertTrue(notices and "提交给说书人" in notices[0], notices)
        self.assertEqual(len(skips), 1, skips)
        self.assertEqual(grim, [], "没有自动结果就不需要重画魔典")

    def test_pedant_guess_other_boards_unchanged(self) -> None:
        scope = self.pedant_scope()
        scope["g_who"].set(5, 5)
        notices: list = []
        skips: list = []
        grim: list = []
        run_body("BOTC_GuessPedant", scope, self.pedant_funcs(False, notices, skips, grim), ["p", "q"], [5, 7])
        self.assertTrue(scope["g_pedantGuessUsed"].get(5))
        self.assertEqual(grim, [1], "其它剧本照常重画说书人魔典")

    def puzzle_scope(self) -> dict:
        return {
            "g_teller": 1,
            "g_who": Array(14, "g_who"),
            "g_declarePick": Array(14, "g_declarePick"),
            "g_guessKind": Array(14, "g_guessKind"),
            "g_puzzleGuessUsed": Array(14, "g_puzzleGuessUsed"),
            "g_puzzleGuessRight": False,
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
        }

    def puzzle_funcs(self, manual: bool, infos: list, skips: list) -> dict:
        return {
            "BOTC_DeclareRender": lambda: None,
            "BOTC_Notice": lambda p, text: None,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_PublicDead": lambda q: False,
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_PuzzleDrunkText": lambda: "醉酒标记缺失",
            "BOTC_ManInfoOpen": lambda p, r, text: infos.append((p, r)),
            "BOTC_GrimRender": lambda p: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
        }

    def test_puzzle_guess_board_18_skips_token_and_panel(self) -> None:
        scope = self.puzzle_scope()
        scope["g_who"].set(5, 5)
        infos: list = []
        skips: list = []
        run_body("BOTC_GuessPuzzle", scope, self.puzzle_funcs(True, infos, skips), ["p", "q"], [5, 7])
        self.assertTrue(scope["g_puzzleGuessUsed"].get(5), "每局一次的记账必须照常消耗")
        self.assertFalse(any(scope["g_tokOn"].data), "板 18 不发 token 130")
        self.assertEqual(infos, [], "板 18 不弹说书人作答面板")
        self.assertEqual(len(skips), 1, skips)

    def test_puzzle_guess_other_boards_unchanged(self) -> None:
        scope = self.puzzle_scope()
        scope["g_who"].set(5, 5)
        infos: list = []
        skips: list = []
        run_body("BOTC_GuessPuzzle", scope, self.puzzle_funcs(False, infos, skips), ["p", "q"], [5, 7])
        self.assertEqual(infos, [(5, 109)], "其它剧本照常弹作答面板")
        self.assertTrue(scope["g_tokOn"].get(((1 * 14) + 5) * 256 + 130), "其它剧本照常发 token 130")


class DamselGuessTests(unittest.TestCase):
    """猜落难：公聊猜测与每天一次照常，只跳过 token 102 与自动判胜。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_damselPick": Array(14, "g_damselPick"),
            "g_damselDone": Array(14, "g_damselDone"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
        }
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        scope["g_damselPick"].set(5, True)
        pub: list = []
        wins: list = []
        skips: list = []
        funcs = {
            "BOTC_TargetLeft": lambda q: False,
            "BOTC_SeatPid": lambda p: p,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_DamselMinionLike": lambda p: True,
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_SeatAlign": lambda q: 0,
            "BOTC_ShowWin": lambda side, a, b: wins.append(side),
            "BOTC_PmStore": lambda p, text: None,
        }
        run_body("BOTC_DamselGuess", scope, funcs, ["p", "q"], [5, 7])
        return scope, pub, wins, skips

    def test_board_18_announces_without_win(self) -> None:
        scope, pub, wins, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("落难少女", pub[0])
        self.assertTrue(scope["g_damselDone"].get(5), "每天一次的记账必须照常消耗")
        self.assertEqual(wins, [], "板 18 不自动判胜")
        self.assertFalse(any(scope["g_tokOn"].data), "板 18 不打「已被猜测」102")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_judge(self) -> None:
        _, _, wins, _ = self.run_claim(False)
        self.assertTrue(wins, "其它剧本照常判胜")


class AlsaahirClaimTests(unittest.TestCase):
    """戏法师：公开猜测与每天一次照常，只跳过自动比对与判胜。"""

    def run_claim(self, manual: bool, correct: bool):
        scope = {
            "g_teller": 1,
            "g_started": True,
            "g_isNight": False,
            "g_phase": 0,
            "g_dayNum": 2,
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_alsaOpen": Array(14, "g_alsaOpen"),
            "g_alsaDay": Array(14, "g_alsaDay"),
            "g_alsaChoice": Array(14 * 14, "g_alsaChoice"),
            "g_alsaRowType": Array(14 * 12, "g_alsaRowType"),
            "g_alsaSeatEdit": Array(12, "g_alsaSeatEdit"),
            "g_alsaDlg": 910,
        }
        for i in range(12):
            scope["g_alsaSeatEdit"].set(i, i)
        scope["g_who"].set(5, 5)
        scope["g_seatOn"].set(7, True)
        scope["g_alsaOpen"].set(5, True)
        scope["g_alsaRowType"].set((5 * 12) + 0, 1)      # 第 1 行选「爪牙」
        pub: list = []
        wins: list = []
        skips: list = []
        funcs = {
            "BOTC_PosOf": lambda p: p,
            "BOTC_PublicDead": lambda q: False,
            "libNtve_gf_DialogItemEditValue": lambda ctl, p: "6" if ctl == 0 else "",
            "libNtve_gf_SetDialogItemEditorValue": lambda ctl, text, grp: None,
            "BOTC_TextNum": lambda text: int(text),
            "StringLength": len,
            "PlayerGroupSingle": lambda p: p,
            "DialogSetVisible": lambda dlg, grp, show: None,
            "BOTC_DeclareRender": lambda: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_AlsaahirCorrect": lambda p: correct,
            "BOTC_PmStore": lambda p, text: None,
            "BOTC_ShowWin": lambda side, a, b: wins.append(side),
        }
        run_body("BOTC_AlsaahirSubmit", scope, funcs, ["p"], [5])
        return scope, pub, wins, skips

    def test_board_18_announces_without_judging(self) -> None:
        scope, pub, wins, skips = self.run_claim(True, True)
        self.assertTrue(any("戏法师" in text for text in pub), pub)
        self.assertEqual(scope["g_alsaDay"].get(5), 2, "每天一次的记账必须照常消耗")
        self.assertFalse(scope["g_alsaOpen"].get(5), "面板照常关闭")
        self.assertEqual(wins, [], "板 18 不自动判胜")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_judge(self) -> None:
        _, pub, wins, _ = self.run_claim(False, True)
        self.assertTrue(any("戏法师" in text for text in pub), pub)
        self.assertTrue(wins, "其它剧本照常判胜")


class AlchemistClaimTests(unittest.TestCase):
    """炼金术士：公开猜测与每天一次照常，只跳过自动比对与结果记录。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_dayNum": 2,
            "g_nightNum": 1,
            "g_alcSeat": 7,
            "g_alcBy": 0,
            "g_alcGuess": 0,
            "g_alcDay": 0,
            "g_alcClaimDay": Array(14, "g_alcClaimDay"),
            "g_roleName": Array(1001, "g_roleName"),
        }
        scope["g_roleName"].set(18, "间谍")
        pub: list = []
        skips: list = []
        funcs = {
            "BOTC_AlcGuessRoleAllowed": lambda r: True,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_SeatDead": lambda q: False,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_SeatTrueRole": lambda q: 18,
            "BOTC_PmStore": lambda p, text: None,
        }
        run_body("BOTC_AlchemistGuess", scope, funcs, ["p", "role"], [5, 18])
        return scope, pub, skips

    def test_board_18_announces_without_recording_result(self) -> None:
        scope, pub, skips = self.run_claim(True)
        self.assertEqual(len(pub), 1, pub)
        self.assertIn("炼金术士", pub[0])
        self.assertEqual(scope["g_alcClaimDay"].get(5), 1, "每天一次的记账必须照常消耗")
        self.assertEqual(scope["g_alcGuess"], 0, "板 18 不自动比对、不记结果")
        self.assertEqual(scope["g_alcDay"], 0)
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_judge(self) -> None:
        scope, _, _ = self.run_claim(False)
        self.assertEqual(scope["g_alcGuess"], 7, "其它剧本照常记下猜中的座位")
        self.assertEqual(scope["g_alcDay"], 3)


class JugglerClaimTests(unittest.TestCase):
    """杂耍艺人：面板提交与公聊猜测照常，只跳过记账 / 干扰标记 / 夜间猜对数。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_phase": 0,
            "g_dayNum": 2,
            "g_who": Array(14, "g_who"),
            "g_juggRole": Array(14 * 5, "g_juggRole"),
            "g_juggBookSeat": Array(14 * 5, "g_juggBookSeat"),
            "g_juggBookRole": Array(14 * 5, "g_juggBookRole"),
            "g_juggBookN": Array(14, "g_juggBookN"),
            "g_juggDone": Array(14, "g_juggDone"),
            "g_juggSeatEdit": Array(5, "g_juggSeatEdit"),
            "g_juggDlg": 911,
            "g_roleName": Array(1001, "g_roleName"),
        }
        for i in range(5):
            scope["g_juggSeatEdit"].set(i, i)
        scope["g_who"].set(5, 5)
        scope["g_juggRole"].set((5 * 5) + 0, 28)
        scope["g_roleName"].set(28, "造谣者")
        pub: list = []
        skips: list = []
        funcs = {
            "BOTC_AbilityWorks": lambda q, r: True,
            "libNtve_gf_DialogItemEditValue": lambda ctl, p: "6" if ctl == 0 else "",
            "libNtve_gf_SetDialogItemEditorValue": lambda ctl, text, grp: None,
            "BOTC_TextNum": lambda text: int(text),
            "StringLength": len,
            "BOTC_PosOf": lambda p: p,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_SeatTrueRole": lambda q: 28,
            "BOTC_RoleDisguiseStr": lambda r: "",
            "BOTC_RegRoleOf": lambda q: 28,
            "BOTC_PmStore": lambda p, text: None,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_DeclareRender": lambda: None,
            "DialogSetVisible": lambda dlg, grp, show: None,
            "PlayerGroupSingle": lambda p: p,
            "BOTC_GrimRender": lambda p: None,
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_BoardManualOnly": lambda: manual,
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
        }
        run_body("BOTC_JugglerOk", scope, funcs, ["p"], [5])
        return scope, pub, skips

    def test_board_18_announces_without_bookkeeping(self) -> None:
        scope, pub, skips = self.run_claim(True)
        self.assertTrue(any("杂耍艺人" in text for text in pub), pub)
        self.assertTrue(any("座位7 是 造谣者" in text for text in pub), f"公聊声称的内容要照常带猜测：{pub}")
        self.assertTrue(scope["g_juggDone"].get(5), "每天一次的记账必须照常消耗")
        self.assertEqual(scope["g_juggBookN"].get(5), 0, "板 18 不记「猜对几个」")
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_book_guesses(self) -> None:
        scope, _, _ = self.run_claim(False)
        self.assertEqual(scope["g_juggBookN"].get(5), 1, "其它剧本照常记账")


class VizierClaimTests(unittest.TestCase):
    """维齐尔：公开声称与每轮一次照常，只跳过自动统计票数的结果提示。"""

    def run_claim(self, manual: bool):
        scope = {
            "g_teller": 1,
            "g_vizierClaimed": Array(14, "g_vizierClaimed"),
            "g_vizierSeat": 7,
            "g_vizierGood": 1,
        }
        pub: list = []
        pms: list = []
        notices: list = []
        skips: list = []
        funcs = {
            "BOTC_VizierClaimReady": lambda: True,
            "BOTC_PosOf": lambda p: p,
            "BOTC_PubAnnounce": lambda text: pub.append(text),
            "BOTC_DeclareCdSet": lambda p: None,
            "BOTC_ClaimManualSkip": claim_skip(manual, skips),
            "BOTC_HasAbility": lambda q, r: True,
            "BOTC_AbilityWorks": lambda q, r: True,
            "BOTC_PmStore": lambda p, text: pms.append(text),
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_NameStr": lambda q: f"座位{q}",
        }
        run_body("BOTC_VizierClaim", scope, funcs, ["p"], [5])
        return scope, pub, pms, notices, skips

    def test_board_18_announces_without_tallying(self) -> None:
        scope, pub, pms, notices, skips = self.run_claim(True)
        self.assertEqual(pub, ["座位5 宣布使用维齐尔能力"])
        self.assertTrue(scope["g_vizierClaimed"].get(5), "每轮一次的记账必须照常消耗")
        self.assertEqual(pms, [], "板 18 不自动统计票数、不给结果")
        self.assertTrue(notices and "由说书人手工结算" in notices[0], notices)
        self.assertEqual(len(skips), 1, skips)

    def test_other_boards_still_tally(self) -> None:
        _, _, pms, _, _ = self.run_claim(False)
        self.assertTrue(any("有善良玩家投票" in text for text in pms), pms)


class InlineClaimBranchTests(unittest.TestCase):
    """内联在 BOTC_PickChoose 里的哥布林 / 异教领袖：闸门必须排在公聊声称之后。"""

    def test_goblin_gate_after_announce_and_before_auto_win(self) -> None:
        text = body("BOTC_PickChoose")
        announce = text.index('BOTC_PubAnnounce(BOTC_NameStr(gobSeat) + " 公开声明自己是【哥布林】。");')
        cd = text.index("BOTC_DeclareCdSet(ob);", announce)
        gate = text.index("BOTC_ClaimManualSkip(gobSeat", announce)
        claim = text.index("g_goblinClaim[gobSeat] = true;", announce)
        self.assertLess(announce, gate)
        self.assertLess(cd, gate)
        self.assertLess(gate, claim, "自动判胜的记账必须排在闸门之后")
        self.assertIn("g_goblinClaimDay[gobSeat] = g_nightNum;", text[:announce])

    def test_cult_gate_after_announce_and_before_auto_vote(self) -> None:
        text = body("BOTC_PickChoose")
        announce = text.index('BOTC_PubAnnounce(BOTC_NameStr(BOTC_PosOf(ob)) + " 公开声称自己是【异教领袖】')
        cd = text.index("BOTC_DeclareCdSet(ob);", announce)
        gate = text.index("BOTC_ClaimManualSkip(BOTC_PosOf(ob)", announce)
        start = text.index("BOTC_CultStart(BOTC_PosOf(ob));", announce)
        self.assertLess(announce, gate)
        self.assertLess(cd, gate)
        self.assertLess(gate, start, "20 秒全员投票必须排在闸门之后")
        self.assertIn("g_cultDeclDone[BOTC_PosOf(ob)] = true;", text[:announce])


class ClaimEntryCoverageTests(unittest.TestCase):
    """逐个核对：所有声称 / 猜测入口都走同一道「只停自动判定」的闸门。"""

    ENTRIES = [
        "BOTC_DeclareSlay",        # 猎手 + 点头像分发
        "BOTC_PsyPick",            # 精神病患者
        "BOTC_MoonChildDeclare",   # 月之子（死后声称）
        "BOTC_KlutzPick",          # 呆瓜（死后声称）
        "BOTC_GuessPedant",        # 猜书生
        "BOTC_GuessPuzzle",        # 猜醉酒
        "BOTC_DamselGuess",        # 猜落难
        "BOTC_AlsaahirSubmit",     # 戏法师
        "BOTC_AlchemistGuess",     # 炼金术士
        "BOTC_JugglerOk",          # 杂耍艺人
        "BOTC_VizierClaim",        # 维齐尔（本身已是说书人结算，只停自动统计票数）
        "BOTC_PickChoose",         # 哥布林 / 异教领袖（内联分支）
    ]

    def test_every_claim_entry_gates_on_board_switch(self) -> None:
        for name in self.ENTRIES:
            with self.subTest(func=name):
                self.assertIn("BOTC_ClaimManualSkip(", body(name), name)

    def test_manual_gate_only_uses_the_shared_board_switch(self) -> None:
        text = body("BOTC_ClaimManualSkip")
        self.assertIn("BOTC_BoardManualOnly()", text)
        self.assertNotIn("g_board == 18", text)
        # 只有一处实现 + 一处原型声明，没有残留的板号特判
        self.assertEqual(RAW.count("BOTC_ClaimManualSkip ("), 2)


class Board18KeepsExistingSilentItemsTests(unittest.TestCase):
    """自查：本批只改声称 / 猜测，不破坏板 18 其它静默项与换座位重映射。"""

    def test_other_silent_items_unchanged(self) -> None:
        self.assertIn("if (BOTC_BoardManualOnly() && !g_manualWin) {", body("BOTC_ShowWin"))
        self.assertIn("if (BOTC_BoardManualOnly()) {", body("BOTC_WakeListHint"))
        self.assertIn("if (BOTC_BoardManualOnly()) {", body("BOTC_SpecOpen"))
        self.assertIn("if (!BOTC_BoardManualOnly()) {", body("BOTC_ToolPanelBlocked"))
        self.assertIn("if (BOTC_BoardManualOnly()) {\n        return;\n    }", body("BOTC_OpeningMarkSync"))
        self.assertIn("if (BOTC_BoardManualOnly()) {\n        return;\n    }", body("BOTC_ActorSync"))

    def test_seat_swap_still_carries_every_claim_state(self) -> None:
        text = body("BOTC_SwapPerSeatRuntime")
        for name in (
            "g_gossipDone",
            "g_juggDone",
            "g_psyDone",
            "g_cultDeclDone",
            "g_moonDone",
            "g_moonClaimed",
            "g_moonPick",
            "g_klutzDone",
            "g_klutzClaimed",
            "g_klutzPick",
            "g_damselDone",
            "g_goblinClaim",
            "g_goblinClaimDay",
        ):
            with self.subTest(field=name):
                self.assertIn(name, text, f"{name} 必须随座位交换")

    def test_custom_claim_has_no_board_18_special_case(self) -> None:
        # 自定义角色声称只属于自定义剧本（板 7），不再额外维护一条板 18 的旧口径。
        self.assertNotIn("BOTC_BoardManualOnly", body("BOTC_CustomClaimDo"))


if __name__ == "__main__":
    unittest.main()
