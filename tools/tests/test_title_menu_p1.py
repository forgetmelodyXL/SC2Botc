"""称号系统 P1 · 【玩家配置】里的称号切换入口（2026-12-25）。

用户口径：
    · 入口放进现有【玩家配置】面板，不另加选剧本页独立按钮；
      只列**自己已获得**的称号 + 一项「不显示称号」，没有称号的玩家整块隐藏。
    · 只能改自己的称号（按钮按玩家各建一份，点击者 p 就是写盘账号），说书人没有代改别人的入口。
    · 点选后立即写档（title/sel）并刷新显示，沿用 P0 的 g_chatVer 让聊天窗重绘。
    · 老存档缺 title/sel 时按「显示第一个已获得称号」回退；显式选 0 = 不显示。
    · 与 P0 显示口径一致：只在选剧本页（g_boardOpen）生效；局中整块隐藏，点进来也只会被拒绝并提示。
    · 新增称号要能自动扩展，UI 里不得写死「完美毕业」。

行为用例直接执行真实函数体（galaxy_lite），巨大的建面板函数用结构断言。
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

TITLE_MENU_MAX = 17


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
    """去掉注释（保留字符串），供 galaxy_lite 执行。"""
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


# ── 字符串替身（Galaxy 字符串按 UTF-8 字节下标，1 基、含首尾）──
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


STRING_FUNCS = {
    "StringLength": utf8_len,
    "StringSub": utf8_sub,
    "StringFind": utf8_find,
    "IntToString": lambda v: str(int(v)),
    "StringToText": lambda s: s,
    "TextToString": lambda t: t,
    "StringCompare": lambda a, b, c=True: (a > b) - (a < b),
}

# 两个已实现的称号名（第二个只在测试里用来验证「不写死第一个」）。
TITLE_NAMES = {1: "完美毕业", 2: "全勤说书"}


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


def title_funcs(bank: FakeBank) -> dict:
    """把真实 title 函数接到假 bank 上。"""
    funcs = dict(STRING_FUNCS)
    funcs.update(bank_funcs(bank))
    funcs["BOTC_TitleName"] = lambda tid: TITLE_NAMES.get(tid, "")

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
    funcs["BOTC_TitleSelRaw"] = lambda bk: run_body("BOTC_TitleSelRaw", {}, funcs, ["bk"], [bk])
    funcs["BOTC_TitleSelGet"] = lambda bk: run_body("BOTC_TitleSelGet", {}, funcs, ["bk"], [bk])

    def set_sel(bk, tid: int) -> bool:
        return run_body("BOTC_TitleSetSel", {}, funcs, ["bk", "id"], [bk, tid])

    funcs["BOTC_TitleSetSel"] = set_sel
    return funcs


def give(bank: FakeBank, *ids: int) -> None:
    """按 title 段格式发若干称号（同时写 n / t{i} / c{id}）。"""
    bank.data[("title", "n")] = len(ids)
    for slot, tid in enumerate(ids):
        bank.data[("title", f"t{slot}")] = tid
        bank.data[("title", f"c{tid}")] = 1


class SelectionStoreTests(unittest.TestCase):
    """title/sel：缺字段回退、显式不显示、脏数据与不受支持的称号。"""

    def test_missing_sel_falls_back_to_first_owned(self) -> None:
        bank = FakeBank()
        give(bank, 2, 1)
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 2, "老档缺 sel 必须显示槽位里第一个已获得的")

    def test_no_title_returns_zero(self) -> None:
        bank = FakeBank()
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 0)

    def test_explicit_none_stays_none(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = 0
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 0, "显式选「不显示称号」不能再回退到第一个")

    def test_selected_title_is_used(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        bank.data[("title", "sel")] = 2
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 2)

    def test_stale_selection_is_not_shown(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = 9
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 0)

    def test_negative_selection_reads_as_none(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = -5
        funcs = title_funcs(bank)
        self.assertEqual(funcs["BOTC_TitleSelRaw"](0), 0)
        self.assertEqual(funcs["BOTC_TitleSelGet"](0), 0)

    def test_set_sel_accepts_zero_and_owned(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        funcs = title_funcs(bank)
        self.assertTrue(funcs["BOTC_TitleSetSel"](0, 2))
        self.assertEqual(bank.data[("title", "sel")], 2)
        self.assertTrue(funcs["BOTC_TitleSetSel"](0, 0))
        self.assertEqual(bank.data[("title", "sel")], 0)

    def test_set_sel_rejects_unowned_and_negative(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        funcs = title_funcs(bank)
        self.assertFalse(funcs["BOTC_TitleSetSel"](0, 2))
        self.assertFalse(funcs["BOTC_TitleSetSel"](0, -1))
        self.assertNotIn(("title", "sel"), bank.data, "被拒绝时不得写任何键")

    def test_sel_does_not_enter_acct_hash(self) -> None:
        hash_body = body("BOTC_AcctHash")
        self.assertIn("for (i = 0; i < 14; i += 1)", hash_body)
        self.assertNotIn("sel", hash_body)
        self.assertNotIn("title", hash_body)


class PrefixTests(unittest.TestCase):
    """BOTC_TitlePrefixOf：只在选剧本页、按当前选择、明确不显示时为空。"""

    def make_scope(self, bank: FakeBank, board_open: bool = True) -> dict:
        g_bank = Array(14, "g_bank")
        g_bank.set(2, bank)
        on = Array(14, "g_bankOn")
        on.set(2, True)
        return {
            "g_boardOpen": board_open,
            "g_bankInit": True,
            "g_bank": g_bank,
            "g_bankOn": on,
        }

    def run_prefix(self, bank: FakeBank, board_open: bool = True) -> str:
        funcs = title_funcs(bank)
        return run_body("BOTC_TitlePrefixOf", self.make_scope(bank, board_open), funcs, ["pid"], [2])

    def test_board_open_uses_selected_title(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        bank.data[("title", "sel")] = 2
        self.assertEqual(self.run_prefix(bank), "全勤说书 ")

    def test_board_open_old_save_uses_first_owned(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        self.assertEqual(self.run_prefix(bank), "完美毕业 ")

    def test_board_open_explicit_none_is_empty(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = 0
        self.assertEqual(self.run_prefix(bank), "")

    def test_inside_script_never_reads_title(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        funcs = title_funcs(bank)
        funcs["BOTC_TitleSelGet"] = lambda bk: self.fail("非选剧本页不该读取称号")
        got = run_body("BOTC_TitlePrefixOf", self.make_scope(bank, False), funcs, ["pid"], [2])
        self.assertEqual(got, "")


class PickTests(unittest.TestCase):
    """点选：立即写档 + 刷新、只改自己、局中拒绝并提示。"""

    def make_scope(self, banks: dict[int, FakeBank], board_open: bool = True) -> dict:
        g_bank = Array(14, "g_bank")
        on = Array(14, "g_bankOn")
        for pid, bank in banks.items():
            g_bank.set(pid, bank)
            on.set(pid, True)
        return {
            "g_boardOpen": board_open,
            "g_bank": g_bank,
            "g_bankOn": on,
            "g_chatVer": 7,
            "g_teller": 1,
            "notices": [],
            "renders": [],
            "chatRenders": [],
            "seals": [],
        }

    def make_funcs(self, bank: FakeBank, scope: dict) -> dict:
        funcs = title_funcs(bank)
        funcs.update({
            "PlayerType": lambda pid: 1,
            "BOTC_BankEnsure": lambda pid: None,
            "BOTC_AcctSeal": lambda bk, pid: scope["seals"].append(pid),
            "BOTC_Notice": lambda pid, s: scope["notices"].append((pid, s)),
            "BOTC_JrTitleRender": lambda pid: scope["renders"].append(pid),
            "BOTC_ChatRender": lambda pid: scope["chatRenders"].append(pid),
        })
        return funcs

    def test_pick_writes_seals_saves_and_refreshes(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        scope = self.make_scope({2: bank})
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitlePick", scope, funcs, ["p", "id"], [2, 2])
        self.assertEqual(bank.data[("title", "sel")], 2)
        self.assertEqual(bank.saves, 1, "点选后必须立即 BankSave")
        self.assertEqual(scope["seals"], [2], "写盘前必须重算 acct 摘要")
        self.assertEqual(scope["g_chatVer"], 8, "沿用 P0：g_chatVer 递增让聊天窗重绘")
        self.assertEqual(scope["chatRenders"], [2], "本人聊天窗要当场重画")
        self.assertEqual(scope["renders"], [2], "写档后要重建自己那份按钮")
        self.assertFalse(scope["notices"])

    def test_pick_none_hides_title(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = 1
        scope = self.make_scope({2: bank})
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitlePick", scope, funcs, ["p", "id"], [2, 0])
        self.assertEqual(bank.data[("title", "sel")], 0)
        self.assertEqual(bank.saves, 1)
        self.assertEqual(scope["renders"], [2])

    def test_pick_inside_script_is_rejected_with_notice(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        scope = self.make_scope({2: bank}, board_open=False)
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitlePick", scope, funcs, ["p", "id"], [2, 1])
        self.assertEqual(bank.saves, 0)
        self.assertNotIn(("title", "sel"), bank.data)
        self.assertEqual(len(scope["notices"]), 1)
        self.assertIn("选剧本页", scope["notices"][0][1])
        self.assertFalse(scope["renders"])

    def test_pick_unowned_title_is_rejected(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        scope = self.make_scope({2: bank})
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_TitlePick", scope, funcs, ["p", "id"], [2, 2])
        self.assertEqual(bank.saves, 0)
        self.assertNotIn(("title", "sel"), bank.data)
        self.assertEqual(len(scope["notices"]), 1)

    def test_pick_only_touches_own_bank(self) -> None:
        own = FakeBank()
        give(own, 1)
        other = FakeBank()
        give(other, 2)
        scope = self.make_scope({2: own, 3: other})
        funcs = self.make_funcs(own, scope)
        run_body("BOTC_TitlePick", scope, funcs, ["p", "id"], [2, 1])
        self.assertEqual(own.data[("title", "sel")], 1)
        self.assertNotIn(("title", "sel"), other.data)
        self.assertEqual(other.saves, 0, "说书人 / 别人那份 bank 不得被写入")

    def test_teller_has_no_path_to_other_bank(self) -> None:
        # 结构守卫：点击分发只按点击者 p 取自己那份按钮和 bank，没有「目标玩家」参数。
        click = executable_body("BOTC_JrTitleClick")
        self.assertIn("g_jrTitleBtn[(p * c_titleMenuMax) + i]", click)
        self.assertNotIn("g_teller", click)
        pick = body("BOTC_TitlePick")
        self.assertIn("bk = g_bank[p];", pick)
        self.assertNotIn("g_teller", pick)


class RenderTests(unittest.TestCase):
    """按钮列表：随已获得称号数量扩展、没有称号整块隐藏、局中隐藏。"""

    def make_scope(self, bank: FakeBank, board_open: bool = True) -> dict:
        btn = Array(14 * TITLE_MENU_MAX, "g_jrTitleBtn")
        btn_id = Array(14 * TITLE_MENU_MAX, "g_jrTitleBtnId")
        lbl = Array(14, "g_jrTitleLbl")
        g_bank = Array(14, "g_bank")
        on = Array(14, "g_bankOn")
        for i in range(14 * TITLE_MENU_MAX):
            btn.set(i, 1000 + i)
            btn_id.set(i, -1)
        for p in range(14):
            lbl.set(p, 9000 + p)
        g_bank.set(2, bank)
        on.set(2, True)
        return {
            "g_boardOpen": board_open,
            "g_bank": g_bank,
            "g_bankOn": on,
            "g_jrTitleBtn": btn,
            "g_jrTitleBtnId": btn_id,
            "g_jrTitleLbl": lbl,
            "c_titleMenuMax": TITLE_MENU_MAX,
            "visible": {},
            "texts": {},
        }

    def make_funcs(self, bank: FakeBank, scope: dict) -> dict:
        funcs = title_funcs(bank)
        funcs.update({
            "BOTC_BankEnsure": lambda pid: None,
            "PlayerGroupSingle": lambda pid: pid,
            "DialogControlSetVisible": lambda cid, pg, v: scope["visible"].__setitem__(cid, bool(v)),
            "libNtve_gf_SetDialogItemText": lambda cid, t, pg: scope["texts"].__setitem__(cid, t),
        })
        funcs["BOTC_JrTitleSetBtn"] = lambda p, idx, tid, label, on_: run_body(
            "BOTC_JrTitleSetBtn", scope, funcs, ["p", "idx", "id", "label", "on"],
            [p, idx, tid, label, on_],
        )
        funcs["BOTC_JrTitleHideAll"] = lambda p: run_body(
            "BOTC_JrTitleHideAll", scope, funcs, ["p"], [p],
        )
        return funcs

    def render(self, bank: FakeBank, board_open: bool = True) -> dict:
        scope = self.make_scope(bank, board_open)
        funcs = self.make_funcs(bank, scope)
        run_body("BOTC_JrTitleRender", scope, funcs, ["p"], [2])
        return scope

    def visible_buttons(self, scope: dict) -> list[int]:
        return [i for i in range(TITLE_MENU_MAX) if scope["visible"].get(1000 + (2 * TITLE_MENU_MAX) + i)]

    def test_owned_titles_build_list_with_none_option(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        scope = self.render(bank)
        shown = self.visible_buttons(scope)
        self.assertEqual(shown, [0, 1, 2], "「不显示称号」+ 2 个已获得称号")
        self.assertEqual(scope["g_jrTitleBtnId"].get(2 * TITLE_MENU_MAX + 0), 0)
        self.assertEqual(scope["g_jrTitleBtnId"].get(2 * TITLE_MENU_MAX + 1), 1)
        self.assertEqual(scope["g_jrTitleBtnId"].get(2 * TITLE_MENU_MAX + 2), 2)
        self.assertTrue(scope["visible"].get(9002), "说明行要显示")
        self.assertIn("当前「完美毕业」", scope["texts"][9002])

    def test_list_follows_owned_count(self) -> None:
        bank = FakeBank()
        give(bank, *(range(1, 17)))
        scope = self.render(bank)
        self.assertEqual(len(self.visible_buttons(scope)), TITLE_MENU_MAX, "16 个称号 + 不显示 = 17 颗")
        bank2 = FakeBank()
        give(bank2, 1)
        scope2 = self.render(bank2)
        self.assertEqual(len(self.visible_buttons(scope2)), 2)

    def test_no_title_hides_whole_block(self) -> None:
        bank = FakeBank()
        scope = self.render(bank)
        self.assertEqual(self.visible_buttons(scope), [])
        self.assertFalse(scope["visible"].get(9002), "没有称号时说明行也要收起")

    def test_inside_script_hides_whole_block(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        scope = self.render(bank, board_open=False)
        self.assertEqual(self.visible_buttons(scope), [])
        self.assertFalse(scope["visible"].get(9002))
        self.assertNotIn(9002, scope["texts"], "局中不刷新说明行")

    def test_selected_title_is_marked(self) -> None:
        bank = FakeBank()
        give(bank, 1, 2)
        bank.data[("title", "sel")] = 2
        scope = self.render(bank)
        self.assertTrue(scope["texts"][1000 + (2 * TITLE_MENU_MAX) + 2].startswith("> "))
        self.assertIn("当前「全勤说书」", scope["texts"][9002])

    def test_none_selection_is_marked(self) -> None:
        bank = FakeBank()
        give(bank, 1)
        bank.data[("title", "sel")] = 0
        scope = self.render(bank)
        self.assertTrue(scope["texts"][1000 + (2 * TITLE_MENU_MAX) + 0].startswith("> "))
        self.assertIn("当前不显示", scope["texts"][9002])

    def test_button_labels_not_hardcoded(self) -> None:
        for name in ("BOTC_JrTitleRender", "BOTC_JrTitleSetBtn", "BOTC_BuildJoinRole", "BOTC_TitlePick"):
            self.assertNotIn("完美毕业", body(name), f"{name} 不得写死称号名")


class WiringTests(unittest.TestCase):
    """接线：面板里建按钮、打开时重建、点击分发、局中隐藏。"""

    def test_panel_builds_hidden_title_grid(self) -> None:
        text = body("BOTC_BuildJoinRole")
        self.assertIn("for (i = 0; i < c_titleMenuMax; i += 1) {", text)
        self.assertIn("g_jrTitleLbl[p] = BOTC_NewLabel", text)
        self.assertIn("DialogControlSetVisible(g_jrTitleBtn[(p * c_titleMenuMax) + i]", text)
        self.assertIn("PlayerGroupSingle(p), false);", text)

    def test_open_rebuilds_title_list(self) -> None:
        text = body("BOTC_JrOpen")
        self.assertIn("BOTC_JrTitleRender(p);", text)
        self.assertLess(text.index("BOTC_JrInfoRender(p);"), text.index("BOTC_JrTitleRender(p);"))

    def test_click_dispatch_wired_in_click_do(self) -> None:
        text = body("BOTC_ClickDo")
        self.assertIn("BOTC_JrTitleClick(p, c)", text)
        self.assertLess(text.index("BOTC_JrToggle(p);"), text.index("BOTC_JrTitleClick(p, c)"))

    def test_render_only_on_board_page(self) -> None:
        text = body("BOTC_JrTitleRender")
        gate = text.index("if (!g_boardOpen) {")
        self.assertIn("BOTC_JrTitleHideAll(p);", text[gate:])

    def test_pick_saves_after_seal(self) -> None:
        text = body("BOTC_TitlePick")
        self.assertLess(text.index("BOTC_AcctSeal(bk, p);"), text.index("BankSave(bk);"))
        self.assertLess(text.index("BankSave(bk);"), text.index("g_chatVer = g_chatVer + 1;"))
        self.assertLess(text.index("g_chatVer = g_chatVer + 1;"), text.index("BOTC_ChatRender(p);"))
        self.assertLess(text.index("BOTC_ChatRender(p);"), text.index("BOTC_JrTitleRender(p);"))

    def test_no_separate_board_button(self) -> None:
        # 入口只在【玩家配置】里：不得给称号另建入口按钮 / 面板。
        self.assertNotIn("g_titleBtnDlg", RAW)
        self.assertNotIn("BuildTitle", RAW)
        self.assertIn("BOTC_NewButton(g_jrDlg[p]", body("BOTC_BuildJoinRole"))


class AuditKnownKeyTests(unittest.TestCase):
    """title/sel 必须登记，正常档不能刷「未登记键」。"""

    def make_bank(self, extra: dict[str, int] | None = None) -> Bank:
        entries = {
            ("title", "n"): BankEntry("int", "1"),
            ("title", "t0"): BankEntry("int", "1"),
            ("title", "c1"): BankEntry("int", "3"),
            ("title", "sel"): BankEntry("int", "1"),
        }
        for key, value in (extra or {}).items():
            entries[("title", key)] = BankEntry("int", str(value))
        return Bank(path=Path("fake.SC2Bank"), entries=entries)

    def test_sel_registered(self) -> None:
        self.assertIn("sel", KNOWN_KEYS["title"])

    def test_sel_does_not_raise_unknown_key(self) -> None:
        self.assertEqual(_unknown_keys(self.make_bank()), [])

    def test_unregistered_still_reported(self) -> None:
        self.assertEqual(_unknown_keys(self.make_bank({"zzz": 1})), ["title/zzz"])


if __name__ == "__main__":
    unittest.main()
