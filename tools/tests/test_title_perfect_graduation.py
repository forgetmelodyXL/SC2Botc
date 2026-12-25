"""称号系统 P0「完美毕业」回归（2026-12-24）。

用户口径：
    · 只在选剧本页（g_boardOpen）公聊说话人前缀显示「完美毕业 张三」/「[说书人] 完美毕业 张三」；
      名册 / 顶部「称号：」/ 魔典 / 结算等一律不带称号。
    · 存储：BOTCSave2 的 `title` 段（n + t0..t15 + c{id}），跨局保留，不进 acct 校验和；
      离线审计 tools/bank_audit.py 必须登记这些键。
    · 判定：板 18 / 12 名真人 / 全程无传奇奇遇（局中开过也算）/ 天数 ≥ 3 / 封盘存活 ≤ 3 /
      手动宣布善良或邪恶胜利 / ≥ 6 人各打 5 分 / 无真人退出与换说书人。
    · 授予时机：封盘冻结硬条件，之后第 6 个 5 分到达就立刻授予并公聊公告一次；
      【重新开始】只做兜底，不会重复公告。
    · 重复获得完全静默（不公聊 / 不私聊 / 不字幕），只累计次数。

行为用例尽量执行真实函数体（galaxy_lite）；巨大的 UI / 流程函数用结构断言。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bank_audit import KNOWN_KEYS, Bank, BankEntry, _unknown_keys  # noqa: E402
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
    text = body(name)
    out: list[str] = []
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


# ── 字符串 / bank 的 Python 侧替身（Galaxy 字符串按字节下标，1 基、含首尾）──
def utf8_len(s: str) -> int:
    return len(s.encode("utf-8"))


def utf8_sub(s: str, start: int, end: int) -> str:
    raw = s.encode("utf-8")
    return raw[start - 1:end].decode("utf-8", "replace")


def utf8_find(s: str, needle: str, case: bool = True) -> int:
    hay = s if case else s.lower()
    target = needle if case else needle.lower()
    pos = hay.find(target)
    return -1 if pos < 0 else pos + 1


ASCII = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"

STRING_FUNCS = {
    "StringLength": utf8_len,
    "StringSub": utf8_sub,
    "StringFind": utf8_find,
    "IntToString": lambda v: str(int(v)),
    "StringCompare": lambda a, b, c=True: (a > b) - (a < b),
}


class FakeBank:
    def __init__(self) -> None:
        self.data: dict[tuple[str, str], int] = {}
        self.saves = 0
        self.seals = 0


def bank_funcs(bank: FakeBank) -> dict:
    return {
        "BankKeyExists": lambda bk, section, key: (section, key) in bank.data,
        "BankValueGetAsInt": lambda bk, section, key: int(bank.data.get((section, key), 0)),
        "BankValueSetFromInt": lambda bk, section, key, value: bank.data.__setitem__((section, key), int(value)),
        "BankSave": lambda bk: setattr(bank, "saves", bank.saves + 1),
    }


def title_helpers(bank: FakeBank) -> dict:
    """把真实 title 函数接到假 bank 上，供奖励流程直接复用。"""
    funcs = dict(STRING_FUNCS)
    funcs.update(bank_funcs(bank))
    funcs["BOTC_TitleName"] = lambda tid: "完美毕业" if tid == 1 else ""

    def cut(s: str) -> str:
        return run_body("BOTC_TitleCutName", {}, funcs, ["s"], [s])

    funcs["BOTC_TitleCutName"] = cut
    funcs["BOTC_TitlePrefix"] = lambda tid: run_body("BOTC_TitlePrefix", {}, funcs, ["id"], [tid])

    def key_int(bk, key: str) -> int:
        return run_body("BOTC_TitleKeyInt", {}, funcs, ["bk", "k"], [bk, key])

    funcs["BOTC_TitleKeyInt"] = key_int
    funcs["BOTC_TitleSlots"] = lambda bk: run_body("BOTC_TitleSlots", {}, funcs, ["bk"], [bk])

    def count_of(bk, tid: int) -> int:
        return run_body("BOTC_TitleCountOf", {}, funcs, ["bk", "id"], [bk, tid])

    funcs["BOTC_TitleCountOf"] = count_of
    funcs["BOTC_TitleOwned"] = lambda bk, tid: count_of(bk, tid) > 0

    def grant(bk, tid: int) -> bool:
        return run_body("BOTC_TitleGrant", {}, funcs, ["bk", "id"], [bk, tid])

    funcs["BOTC_TitleGrant"] = grant

    def bump(bk, tid: int) -> None:
        run_body("BOTC_TitleBump", {}, funcs, ["bk", "id"], [bk, tid])

    funcs["BOTC_TitleBump"] = bump
    return funcs


class TitleCutTests(unittest.TestCase):
    """称号名截断：上限 4 个字，不能切出半个汉字。"""

    def run_cut(self, s: str) -> str:
        funcs = dict(STRING_FUNCS)
        return run_body("BOTC_TitleCutName", {}, funcs, ["s"], [s])

    def test_keeps_four_chinese_chars(self) -> None:
        self.assertEqual(self.run_cut("完美毕业"), "完美毕业")

    def test_truncates_long_chinese_title(self) -> None:
        self.assertEqual(self.run_cut("完美毕业典礼"), "完美毕业")

    def test_truncates_ascii(self) -> None:
        self.assertEqual(self.run_cut("ABCDE"), "ABCD")

    def test_mixed_title_cuts_on_boundary(self) -> None:
        got = self.run_cut("AB毕业典礼")
        self.assertEqual(got, "AB毕业")
        got.encode("utf-8").decode("utf-8")  # 必须仍是合法 UTF-8

    def test_empty_stays_empty(self) -> None:
        self.assertEqual(self.run_cut(""), "")

    def test_prefix_only_known_title(self) -> None:
        funcs = dict(STRING_FUNCS)
        funcs["BOTC_TitleName"] = lambda tid: "完美毕业" if tid == 1 else ""
        funcs["BOTC_TitleCutName"] = lambda s: self.run_cut(s)
        self.assertEqual(run_body("BOTC_TitlePrefix", {}, funcs, ["id"], [1]), "完美毕业 ")
        self.assertEqual(run_body("BOTC_TitlePrefix", {}, funcs, ["id"], [9]), "")


class TitleBankTests(unittest.TestCase):
    """title 段：缺段按无称号、槽位边界、授予与累计。"""

    def test_missing_section_means_no_title(self) -> None:
        bank = FakeBank()
        funcs = title_helpers(bank)
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 0)
        self.assertFalse(funcs["BOTC_TitleOwned"](0, 1))
        self.assertFalse(funcs["BOTC_TitleGrant"](0, 1) is False)  # 首次可获得
        self.assertEqual(bank.data[("title", "n")], 1)
        self.assertEqual(bank.data[("title", "t0")], 1)
        self.assertEqual(bank.data[("title", "c1")], 1)

    def test_unknown_title_id_rejected(self) -> None:
        bank = FakeBank()
        funcs = title_helpers(bank)
        self.assertFalse(funcs["BOTC_TitleGrant"](0, 99))
        self.assertEqual(bank.data, {})

    def test_second_grant_reports_owned_and_bump_counts(self) -> None:
        bank = FakeBank()
        funcs = title_helpers(bank)
        self.assertTrue(funcs["BOTC_TitleGrant"](0, 1))
        self.assertFalse(funcs["BOTC_TitleGrant"](0, 1))
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 1)
        funcs["BOTC_TitleBump"](0, 1)
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 2)
        self.assertEqual(bank.data[("title", "n")], 1)

    def test_corrupt_pointer_is_clamped(self) -> None:
        bank = FakeBank()
        bank.data[("title", "n")] = 99
        funcs = title_helpers(bank)
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 0)   # 读 t0..t15 不越界
        bank.data[("title", "n")] = -3
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 0)

    def test_slots_full_refuses_new_title(self) -> None:
        bank = FakeBank()
        for slot in range(16):
            bank.data[("title", f"t{slot}")] = 100 + slot
        bank.data[("title", "n")] = 16
        funcs = title_helpers(bank)
        self.assertFalse(funcs["BOTC_TitleGrant"](0, 1))
        self.assertEqual(bank.data.get(("title", "c1"), 0), 0)

    def test_count_only_from_registered_slot(self) -> None:
        bank = FakeBank()
        bank.data[("title", "c1")] = 5            # 没有 t 槽位 → 不算拥有
        bank.data[("title", "n")] = 0
        funcs = title_helpers(bank)
        self.assertEqual(funcs["BOTC_TitleCountOf"](0, 1), 0)


class TitleDisplayTests(unittest.TestCase):
    """显示只落 in BOTC_SayNameText，且只在 g_boardOpen。"""

    def scope(self, board_open: bool) -> dict:
        who = Array(14, "g_who")
        who.set(1, 5)
        return {"g_boardOpen": board_open, "g_who": who}

    def funcs(self, teller: bool) -> dict:
        name = "[说书人] 张三" if teller else "张三"
        funcs = dict(STRING_FUNCS)
        funcs.update({
            "TextToString": lambda t: t,
            "StringToText": lambda s: s,
            "BOTC_PosOf": lambda seat: 1,
            "BOTC_PlayerNameText": lambda pos: name,
            "BOTC_NameTag": lambda pos: "[说书人] " if teller else "",
            "BOTC_TitlePrefixOf": lambda pid: "完美毕业 ",
        })
        return funcs

    def test_board_open_player_prefix(self) -> None:
        got = run_body("BOTC_SayNameText", self.scope(True), self.funcs(False), ["seat"], [5])
        self.assertEqual(got, "完美毕业 张三")

    def test_board_open_teller_prefix_after_tag(self) -> None:
        got = run_body("BOTC_SayNameText", self.scope(True), self.funcs(True), ["seat"], [5])
        self.assertEqual(got, "[说书人] 完美毕业 张三")

    def test_inside_script_no_title(self) -> None:
        funcs = self.funcs(True)
        funcs["BOTC_TitlePrefixOf"] = lambda pid: self.fail("剧本科内不该读取称号前缀")
        got = run_body("BOTC_SayNameText", self.scope(False), funcs, ["seat"], [5])
        self.assertEqual(got, "[说书人] 张三")

    def test_name_text_body_untouched(self) -> None:
        self.assertNotIn("Title", body("BOTC_PlayerNameText"))
        self.assertIn("BOTC_SayNameText(p)", body("BOTC_NameSubstText"))
        self.assertNotIn("BOTC_PlayerNameText(BOTC_PosOf(p))", body("BOTC_NameSubstText"))


class GradConditionTests(unittest.TestCase):
    """条件矩阵：任一不满足都不发称号。"""

    OK = dict(board=18, humanN=12, legacyN=0, polluted=False, dayNum=3, aliveN=3,
              manualWin=True, quit=False, swap=False, rate5=6)

    def check(self, **overrides) -> bool:
        values = dict(self.OK)
        values.update(overrides)
        return run_body(
            "BOTC_TitleGradOk",
            {},
            {},
            ["board", "humanN", "legacyN", "polluted", "dayNum", "aliveN",
             "manualWin", "quit", "swap", "rate5"],
            [values["board"], values["humanN"], values["legacyN"], values["polluted"],
             values["dayNum"], values["aliveN"], values["manualWin"], values["quit"],
             values["swap"], values["rate5"]],
        )

    def test_all_conditions_pass(self) -> None:
        self.assertTrue(self.check())
        self.assertTrue(self.check(dayNum=6, aliveN=0, rate5=11))

    def test_each_condition_alone_fails(self) -> None:
        cases = {
            "board": {"board": 1},
            "humanN": {"humanN": 11},
            "legacyN": {"legacyN": 1},
            "polluted": {"polluted": True},
            "dayNum": {"dayNum": 2},
            "aliveN": {"aliveN": 4},
            "manualWin": {"manualWin": False},
            "quit": {"quit": True},
            "swap": {"swap": True},
            "rate5": {"rate5": 5},
        }
        for name, override in cases.items():
            with self.subTest(condition=name):
                self.assertFalse(self.check(**override), name)

    def test_boundaries_inclusive(self) -> None:
        self.assertTrue(self.check(dayNum=3, aliveN=3, rate5=6))
        self.assertFalse(self.check(dayNum=2))
        self.assertFalse(self.check(aliveN=4))
        self.assertFalse(self.check(rate5=5))


class LegacyMidJoinExemptTests(unittest.TestCase):
    """小提琴手（183）局中中途加入不计污染；开局配板阶段开启仍算（用户 2026-12-25）。"""

    TEAMS = {183: 4, 177: 5, 182: 4, 178: 5, 173: 5}

    def legacy_scope(self, on: dict[int, bool], **extra) -> dict:
        arr = Array(184, "g_legacyOn")
        for role, value in on.items():
            arr.set(role, value)
        scope = {"g_legacyOn": arr, "c_roleIdMax": 183}
        scope.update(extra)
        return scope

    def legacy_funcs(self, scope: dict | None = None) -> dict:
        funcs = {"BOTC_RoleTeam": lambda r: self.TEAMS.get(r, 0)}
        funcs["BOTC_TitleIsLegacyTeam"] = lambda r: run_body(
            "BOTC_TitleIsLegacyTeam", {}, funcs, ["r"], [r]
        )
        funcs["BOTC_TitleMidJoinExempt"] = lambda r: run_body(
            "BOTC_TitleMidJoinExempt", {}, {}, ["r"], [r]
        )
        if scope is not None:
            funcs["BOTC_TitleLegacyOnCount"] = lambda: run_body(
                "BOTC_TitleLegacyOnCount", scope, funcs
            )
        return funcs

    def pollute(self, role: int, wasOn: bool, started: bool = True,
                game_over: bool = False, on: bool = True) -> dict:
        scope = self.legacy_scope(
            {role: on}, g_started=started, g_gameOver=game_over, g_titlePolluted=False
        )
        run_body("BOTC_TitleLegacyPollute", scope, self.legacy_funcs(), ["r", "wasOn"],
                 [role, wasOn])
        return scope

    def begin(self, on: dict[int, bool]) -> dict:
        """执行真实 BOTC_TitleGameBegin：拍开局快照。"""
        scope = self.legacy_scope(
            on,
            g_board=18,
            g_teller=1,
            g_titleSwap=False,
            g_titleQuit=False,
            g_titleHumanN=0,
            g_titleLegacyN=0,
            g_titleRate5=0,
            g_titlePolluted=False,
            g_titleManualWin=False,
            g_titleAliveFinal=0,
            g_titleDayFinal=0,
            g_titleTellerPid=0,
            g_titleAwarded=False,
            g_titleBoardOk=False,
            g_titleLive=False,
        )
        funcs = self.legacy_funcs(scope)
        funcs["BOTC_TitleHumanSeatsOk"] = lambda: True
        funcs["BOTC_TitleLegacyOnNames"] = lambda: "小提琴手（183）"
        funcs["BOTC_PmStore"] = lambda p, s: scope.setdefault("pms", []).append((p, s))
        run_body("BOTC_TitleGameBegin", scope, funcs)
        return scope

    def test_pre_game_fiddler_still_counts_as_pollution(self) -> None:
        """开局配板阶段带 183：快照照样统计，本局不具备资格。"""
        scope = self.begin({183: True})
        self.assertEqual(scope["g_titleLegacyN"], 1)
        self.assertTrue(scope["g_titleBoardOk"])
        self.assertTrue(scope["g_titleLive"])
        self.assertTrue(any("不具备称号资格" in s for _, s in scope.get("pms", [])))

    def test_pre_game_snapshot_without_fiddler_is_clean(self) -> None:
        scope = self.begin({})
        self.assertEqual(scope["g_titleLegacyN"], 0)
        self.assertFalse(any("不具备称号资格" in s for _, s in scope.get("pms", [])))

    def test_mid_game_fiddler_not_polluted(self) -> None:
        """局中中途加入 183（g_legacyOn[183] 已置 true）不再打污染标记。"""
        scope = self.pollute(183, False)
        self.assertFalse(scope["g_titlePolluted"])

    def test_mid_game_other_legacy_still_polluted(self) -> None:
        for role in (177, 182, 178, 173):
            with self.subTest(role=role):
                self.assertTrue(self.pollute(role, False)["g_titlePolluted"])

    def test_mid_game_fiddler_off_again_keeps_clean(self) -> None:
        """中途加入后取消（g_legacyOn 回到 false）同样不算污染。"""
        self.assertFalse(self.pollute(183, False, on=False)["g_titlePolluted"])

    def test_pollution_requires_started_game(self) -> None:
        """开局前 / 已经封盘：不记账，交给开局快照裁定。"""
        self.assertFalse(self.pollute(177, False, started=False)["g_titlePolluted"])
        self.assertFalse(self.pollute(177, False, game_over=True)["g_titlePolluted"])

    def test_mid_join_exempt_only_fiddler(self) -> None:
        funcs = {}
        for role in (183, 177, 182, 178):
            got = run_body("BOTC_TitleMidJoinExempt", {}, funcs, ["r"], [role])
            self.assertEqual(got, role == 183, role)

    def test_finalize_notes_fiddler_exemption(self) -> None:
        finalize = body("BOTC_TitleFinalize")
        self.assertIn("g_fidUsed", finalize)
        self.assertIn("小提琴手不计污染", finalize)
        # 污染分支的其它传奇 / 奇遇口径不变
        self.assertIn("开了又关也不合格", finalize)


class AwardFlowTests(unittest.TestCase):
    """结算阶段实时授予：第 6 个 5 分到达即授予 / 重复获得静默 / 重开不重复公告。"""

    def make_scope(self, **overrides) -> dict:
        who = Array(14, "g_who")
        who.set(1, 5)
        g_bank = Array(14, "g_bank")
        scope = {
            "g_titleLive": True,
            "g_titleAwarded": False,
            "g_winDraw": False,
            "g_board": 18,
            "g_titleHumanN": 12,
            "g_titleLegacyN": 0,
            "g_titlePolluted": False,
            "g_titleDayFinal": 4,
            "g_titleAliveFinal": 2,
            "g_titleManualWin": True,
            "g_titleQuit": False,
            "g_titleSwap": False,
            "g_titleRate5": 0,
            "g_titleTellerPid": 5,
            "g_who": who,
            "g_bank": g_bank,
            "g_teller": 1,
            "g_chatVer": 3,
        }
        scope.update(overrides)
        return scope

    def make_funcs(self, bank: FakeBank, scope: dict, teller_type: int = 1,
                   teller_status: int = 1) -> dict:
        funcs = title_helpers(bank)
        funcs.update({
            "BOTC_TitleGradOk": lambda *args: run_body(
                "BOTC_TitleGradOk", {}, {},
                ["board", "humanN", "legacyN", "polluted", "dayNum", "aliveN",
                 "manualWin", "quit", "swap", "rate5"],
                list(args),
            ),
            "BOTC_BankEnsure": lambda pid: None,
            "BOTC_AcctSeal": lambda bk, pid: setattr(bank, "seals", bank.seals + 1),
            "BOTC_PmStore": lambda p, s: scope.setdefault("pms", []).append((p, s)),
            "BOTC_PubAnnounce": lambda s: scope.setdefault("pub", []).append(s),
            "BOTC_FixedSeatNameColor": lambda pos: "说书人",
            "PlayerType": lambda pid: teller_type,
            "PlayerStatus": lambda pid: teller_status,
        })
        return funcs

    def rate_five(self, scope: dict, funcs: dict) -> None:
        """模拟 BOTC_RateSubmit 里一次 5 分到达（+1 后立刻判定）。"""
        scope["g_titleRate5"] = scope["g_titleRate5"] + 1
        run_body("BOTC_TitleAwardTry", scope, funcs)

    def test_sixth_five_star_awards_and_announces_once(self) -> None:
        bank = FakeBank()
        scope = self.make_scope()
        funcs = self.make_funcs(bank, scope)
        for _ in range(5):
            self.rate_five(scope, funcs)
        self.assertEqual(scope["g_titleRate5"], 5)
        self.assertFalse(scope.get("pub"), "未满 6 人不授予也不公告")
        self.assertEqual(bank.saves, 0)
        self.assertFalse(scope["g_titleAwarded"])
        self.assertTrue(scope["g_titleLive"], "差评分时保持判定中，不能提前作废")
        self.rate_five(scope, funcs)          # 第 6 个 5 分
        self.assertEqual(scope.get("pub"), ["【称号】说书人 达成全部条件，获得称号「完美毕业」！"])
        self.assertEqual(bank.data[("title", "c1")], 1)
        self.assertEqual(bank.data[("title", "n")], 1)
        self.assertEqual(bank.saves, 1)
        self.assertEqual(bank.seals, 1)
        self.assertTrue(scope["g_titleAwarded"])
        self.assertEqual(scope["g_chatVer"], 4)
        self.assertFalse(scope.get("pms"), "首次获得不再私聊")
        self.rate_five(scope, funcs)          # 第 7 个 5 分：已处理过，完全静默
        self.rate_five(scope, funcs)
        self.assertEqual(len(scope["pub"]), 1, "公告只发一次")
        self.assertEqual(bank.saves, 1, "不重复写盘")
        self.assertEqual(bank.data[("title", "c1")], 1)

    def test_sixth_arrival_before_other_conditions_blocks_award(self) -> None:
        """评分满 6 但硬条件不满足：不授予，也不把判定标成已处理。"""
        bank = FakeBank()
        scope = self.make_scope(g_titleRate5=6, g_titleManualWin=False)
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitleAwardTry", scope, funcs)
        self.assertFalse(scope.get("pub"))
        self.assertEqual(bank.saves, 0)
        self.assertFalse(scope["g_titleAwarded"])

    def test_repeat_award_is_completely_silent(self) -> None:
        bank = FakeBank()
        bank.data.update({("title", "n"): 1, ("title", "t0"): 1, ("title", "c1"): 2})
        scope = self.make_scope(g_titleRate5=6)
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitleAwardTry", scope, funcs)
        self.assertFalse(scope.get("pub"), "重复获得不公聊")
        self.assertFalse(scope.get("pms"), "重复获得不私聊、不提示「已拥有」")
        self.assertEqual(scope.get("pub", []), [])
        self.assertEqual(bank.data[("title", "c1")], 3, "只保留内部累计次数")
        self.assertEqual(bank.saves, 1)
        self.assertTrue(scope["g_titleAwarded"])

    def test_restart_fallback_does_not_announce_twice(self) -> None:
        bank = FakeBank()
        scope = self.make_scope(g_titleRate5=6)
        funcs = self.make_funcs(bank, scope)
        funcs["BOTC_TitleAwardTry"] = lambda: run_body("BOTC_TitleAwardTry", scope, funcs)
        run_body("BOTC_TitleAwardTry", scope, funcs)          # 第 6 个 5 分
        self.assertEqual(len(scope["pub"]), 1)
        run_body("BOTC_TitleAwardOnRestart", scope, funcs)    # 点【重新开始】兜底
        self.assertEqual(len(scope["pub"]), 1, "重开不再公告")
        self.assertEqual(bank.saves, 1, "重开不再写盘")
        self.assertFalse(scope["g_titleLive"])

    def test_restart_is_only_a_fallback(self) -> None:
        """第 6 个 5 分还没到时点【重新开始】：兜底照样能授予一次。"""
        bank = FakeBank()
        scope = self.make_scope(g_titleRate5=6)
        funcs = self.make_funcs(bank, scope)
        funcs["BOTC_TitleAwardTry"] = lambda: run_body("BOTC_TitleAwardTry", scope, funcs)
        run_body("BOTC_TitleAwardOnRestart", scope, funcs)
        self.assertEqual(len(scope.get("pub", [])), 1)
        self.assertEqual(bank.data[("title", "c1")], 1)
        self.assertFalse(scope["g_titleLive"])

    def test_ineligible_conditions_never_award(self) -> None:
        cases = {
            "人数不足": {"g_titleHumanN": 11},
            "传奇污染": {"g_titlePolluted": True},
            "开局带传奇": {"g_titleLegacyN": 1},
            "天数不足": {"g_titleDayFinal": 2},
            "存活过多": {"g_titleAliveFinal": 4},
            "平局": {"g_winDraw": True},
            "换说书人": {"g_titleSwap": True},
            "有人退出": {"g_titleQuit": True},
            "非手动胜负": {"g_titleManualWin": False},
            "非板18": {"g_board": 17},
        }
        for name, override in cases.items():
            with self.subTest(case=name):
                bank = FakeBank()
                scope = self.make_scope(g_titleRate5=6, **override)
                funcs = self.make_funcs(bank, scope)
                run_body("BOTC_TitleAwardTry", scope, funcs)
                self.assertFalse(scope.get("pub"), name)
                self.assertFalse(scope.get("pms"), name)
                self.assertEqual(bank.data, {}, name)
                self.assertEqual(bank.saves, 0, name)
                self.assertFalse(scope["g_titleAwarded"], name)

    def test_teller_left_no_award(self) -> None:
        bank = FakeBank()
        scope = self.make_scope(g_titleRate5=6)
        funcs = self.make_funcs(bank, scope, teller_status=2)
        run_body("BOTC_TitleAwardTry", scope, funcs)
        self.assertFalse(scope.get("pub"))
        self.assertEqual(bank.saves, 0)
        self.assertFalse(scope["g_titleLive"])

    def test_single_announcement_site(self) -> None:
        """公告只可能在 BOTC_TitleAwardTry 里发一次；重开兜底不自己公告。"""
        award = body("BOTC_TitleAwardTry")
        self.assertEqual(award.count("BOTC_PubAnnounce("), 1)
        self.assertNotIn("BOTC_PmStore", award)
        self.assertIn("g_titleAwarded = true;", award)
        restart = body("BOTC_TitleAwardOnRestart")
        self.assertNotIn("BOTC_PubAnnounce", restart)
        self.assertNotIn("BOTC_PmStore", restart)
        self.assertIn("BOTC_TitleAwardTry();", restart)
        # 全脚本只有「评分到达」与「重新开始兜底」两个调用点
        self.assertEqual(RAW.count("BOTC_TitleAwardTry();"), 2)

    def test_json_like_dict_guard_unknown_keys(self) -> None:
        # 防止有人把 title 段写成 acct 校验和的一部分：BOTC_AcctHash 仍是 14 键。
        self.assertIn("for (i = 0; i < 14; i += 1)", body("BOTC_AcctHash"))
        self.assertNotIn("title", body("BOTC_AcctHash"))


class WiringTests(unittest.TestCase):
    """流程接线：手动胜利在点击回调记账、封盘报告、重开授予、污染与退出标记。"""

    def test_manual_win_recorded_in_click_callback(self) -> None:
        text = body("BOTC_WinAdminClick")
        self.assertEqual(text.count("g_titleManualWin = true;"), 2)
        good = text.index("if (c == g_winAdminGoodBtn) {")
        evil = text.index("else if (c == g_winAdminEvilBtn) {")
        draw = text.index("BOTC_ShowWin(3,")
        self.assertLess(good, text.index("g_titleManualWin = true;", good))
        self.assertLess(evil, text.index("g_titleManualWin = true;", evil))
        self.assertLess(evil, draw)
        # 平局分支不置真
        self.assertNotIn("g_titleManualWin", text[draw:])

    def test_finalize_takes_alive_and_reports(self) -> None:
        finalize = body("BOTC_TitleFinalize")
        self.assertIn("BOTC_AliveCountTrue()", finalize)
        self.assertIn("g_titleAliveFinal = BOTC_AliveCountTrue();", finalize)
        self.assertIn("g_titleDayFinal = g_dayNum;", finalize)
        self.assertIn("g_titleTellerPid = g_who[1];", finalize)
        self.assertIn("5 分评分进度", finalize)
        for marker in ("① 剧本", "② 12 名", "③ 全程", "④ 游戏天数", "⑤ 封盘存活", "⑥ 说书人手动"):
            self.assertIn(marker, finalize, marker)
        win = body("BOTC_WinFinalize")
        self.assertIn("BOTC_TitleFinalize();", win)
        self.assertLess(win.index("g_gameOver = true;"), win.index("BOTC_TitleFinalize();"))

    def test_restart_fallback_kept_before_flush(self) -> None:
        text = body("BOTC_WinRestart")
        self.assertIn("BOTC_TitleAwardOnRestart();", text)
        self.assertLess(text.index("BOTC_TitleAwardOnRestart();"), text.index("BOTC_StatsSaveFlush();"))

    def test_game_begin_hooked_after_started(self) -> None:
        text = body("BOTC_GameStartGo")
        self.assertIn("BOTC_TitleGameBegin();", text)
        self.assertLess(text.index("g_started = true;"), text.index("BOTC_TitleGameBegin();"))

    def test_rate_submit_counts_only_after_successful_save(self) -> None:
        text = body("BOTC_RateSubmit")
        save = text.index("BankSave(bk);")
        counted = text.index("g_titleRate5 = g_titleRate5 + 1;")
        self.assertLess(save, counted)
        self.assertLess(text.index("if (g_ratedP[p]) {"), counted)
        self.assertIn("g_rateTeller == g_titleTellerPid", text)
        self.assertIn("if (v == 5) {", text)
        self.assertLess(counted, text.index("if (pt > 0) {"))
        # 【结算阶段实时授予】第 6 个 5 分到达就在评分入口里立刻判定，不等【重新开始】。
        awarded = text.index("BOTC_TitleAwardTry();")
        self.assertLess(counted, awarded)
        self.assertLess(awarded, text.index("if (pt > 0) {"))

    def test_legacy_pollution_marks_started_toggles(self) -> None:
        text = body("BOTC_LegacyRowToggle")
        self.assertEqual(text.count("BOTC_TitleLegacyPollute(r, wasOn);"), 4)
        pollution = body("BOTC_TitleLegacyPollute")
        self.assertIn("g_started", pollution)
        self.assertIn("g_gameOver", pollution)
        self.assertIn("if (wasOn)", pollution)
        self.assertIn("BOTC_RoleTeam(r)", body("BOTC_TitleIsLegacyTeam"))

    def test_leaves_and_swap_marked(self) -> None:
        self.assertIn("BOTC_TitleMarkLeave(q);", body("BOTC_LeftCheck"))
        self.assertIn("BOTC_TitleMarkLeave(q);", body("BOTC_KickRemove"))
        self.assertIn("BOTC_TitleMarkLeave(1);", body("BOTC_TellerLeftHandover"))
        self.assertIn("g_titleSwap = true;", body("BOTC_TellerHandover"))

    def test_session_flags_reset(self) -> None:
        board = body("BOTC_BoardOpen")
        self.assertIn("g_titleSwap = false;", board)
        self.assertIn("g_titleQuit = false;", board)
        reset = body("BOTC_ResetGameVars")
        self.assertIn("g_titleLive = false;", reset)
        self.assertIn("g_titleAwarded = false;", reset)
        self.assertIn("g_titleRate5 = 0;", reset)
        self.assertIn("g_titleDayFinal = 0;", reset)
        self.assertIn("g_titlePolluted = false;", reset)
        begin = body("BOTC_TitleGameBegin")
        self.assertIn("g_titleAwarded = false;", begin)
        self.assertIn("g_titleDayFinal = 0;", begin)

    def test_board_18_only_gate_and_hint(self) -> None:
        self.assertIn("g_board == 18", body("BOTC_TitleGameBegin"))
        # 【2026-12-25】称号获取提示从选板页本地提示改为「进入剧本」那三条私聊之一
        hints = body("BOTC_GraduationIntroHints")
        self.assertIn("【称号·完美毕业】本剧本可争取称号", hints)
        self.assertIn("骗人精", hints)
        self.assertIn("BOTC_PmStore(g_teller", hints)
        select = body("BOTC_BoardSelect")
        self.assertNotIn("本剧本可争取称号", select)


class AuditKnownKeyTests(unittest.TestCase):
    """title 段的键必须登记，正常档不能刷「未登记键」。"""

    def make_bank(self, extra: dict[str, int] | None = None) -> Bank:
        entries = {
            ("title", "n"): BankEntry("int", "1"),
            ("title", "t0"): BankEntry("int", "1"),
            ("title", "c1"): BankEntry("int", "3"),
        }
        for key, value in (extra or {}).items():
            entries[("title", key)] = BankEntry("int", str(value))
        return Bank(path=Path("fake.SC2Bank"), entries=entries)

    def test_known_title_keys_are_not_unknown(self) -> None:
        self.assertEqual(_unknown_keys(self.make_bank()), [])

    def test_all_sixteen_slots_recognized(self) -> None:
        extra = {f"t{slot}": 0 for slot in range(16)}
        extra.update({f"c{tid}": 0 for tid in range(1, 17)})
        self.assertEqual(_unknown_keys(self.make_bank(extra)), [])

    def test_unregistered_title_key_is_reported(self) -> None:
        self.assertEqual(_unknown_keys(self.make_bank({"zzz": 1})), ["title/zzz"])

    def test_known_keys_entry_shape(self) -> None:
        keys = KNOWN_KEYS["title"]
        self.assertIn("n", keys)
        self.assertIn("t15", keys)
        self.assertIn("c16", keys)
        self.assertNotIn("c17", keys)


class ScriptHygieneTests(unittest.TestCase):
    def test_no_lf_only_lines(self) -> None:
        raw = SCRIPT.read_bytes()
        self.assertFalse(
            b"\n" in raw.replace(b"\r\n", b""),
            "正式脚本必须是 CRLF",
        )

    def test_bom_and_four_spaces(self) -> None:
        raw = SCRIPT.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "必须保留 UTF-8 BOM")
        self.assertIn(b"\r\n    ", raw)


if __name__ == "__main__":
    unittest.main()
