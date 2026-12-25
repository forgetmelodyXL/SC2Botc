"""测试模式代理投递、询问框座位号与自动选目标死代码清理的回归（2026-12-26）。

用户在 2026-12-26 确认的四项收尾：

1. 测试模式下 ``BOTC_TellerPmTo(假座位)`` 不再建 1:1 私聊（镜像信息仍进说书人日志）；
2. 仍按 ``g_who[格]`` 直接投递的代理面板统一走 ``BOTC_SeatPid()`` / ``BOTC_SeatGroup()``：
   饕餮（154）多选面板、赌徒（27）身份网格、变脸师（117）面板、间谍 / 寡妇的魔典展示；
3. 已不可达的 ``BOTC_TestAutoSkill``（以及只被它使用的 ``BOTC_RandomBoardRole``）整段删除；
4. 代理场景下「是否发动能力」这类询问框标题带上座位号（``座位 10 · 是否发动能力（…）``）。

口径不变：只改投递与展示，不改结算判定；存档 / 积分 / 称号等只认真人的读点不动。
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
from galaxy_lite import Array, param_names, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
TELLER = 1
HUMAN = 7
FAKE = 10

_CLEAN: str | None = None
_RAW: str | None = None


def load_raw() -> str:
    global _RAW
    if _RAW is None:
        _RAW = SCRIPT.read_text(encoding="utf-8-sig")
    return _RAW


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_raw())
    return _CLEAN


def function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            break
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(text: str) -> str:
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


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(load_raw()[start:end])


def call(name: str, scope: dict, funcs: dict, args: tuple):
    """按真实形参名跑一段函数体（严格模式：拼错的全局变量会直接报错）。"""
    params = param_names(clean_source(), name)
    return run_function_body(function_body(name), scope, funcs, params, args)


def group(pid: int):
    return ("group", pid)


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def func(self, name: str):
        def record(*args):
            self.calls.append((name,) + tuple(args))
            return 0

        return record

    def named(self, name: str) -> list[tuple]:
        return [call for call in self.calls if call[0] == name]

    def has(self, name: str) -> bool:
        return bool(self.named(name))


# ==================================================================================================
# 第 1 项：测试模式下假座位不再建私聊
# ==================================================================================================
class PmToHarness:
    def __init__(self, solo: bool, has_human: bool, session: bool) -> None:
        self.rec = Recorder()
        self.scope = {
            "g_teller": TELLER,
            "g_who": Array(14, "g_who"),
            "g_leftDeadP": Array(14, "g_leftDeadP"),
            "g_mySess": Array(14, "g_mySess"),
            "g_sessAlive": Array(14, "g_sessAlive"),
            "g_member": Array(196, "g_member"),
            "g_chatSay": Array(14, "g_chatSay"),
        }
        self.scope["g_who"].set(FAKE, FAKE)
        self.scope["g_who"].set(HUMAN, HUMAN)
        self.scope["g_who"].set(TELLER, TELLER)
        if session:
            self.scope["g_mySess"].set(TELLER, 3)
            self.scope["g_sessAlive"].set(3, True)
            self.scope["g_member"].set((3 * 14) + FAKE, True)
            self.scope["g_member"].set((3 * 14) + HUMAN, True)
        self.funcs = {
            "BOTC_TestSoloOn": lambda: solo,
            "BOTC_SeatHasHuman": lambda seat: has_human,
            "BOTC_CreateSess": self.rec.func("BOTC_CreateSess"),
            "BOTC_SayRender": self.rec.func("BOTC_SayRender"),
            "BOTC_RefreshSessListAll": self.rec.func("BOTC_RefreshSessListAll"),
            "BOTC_ManInfoReShow": self.rec.func("BOTC_ManInfoReShow"),
        }
        # 建会话成功的兜底：免得走进「拆一条腾位子」那段循环
        self.funcs["BOTC_CreateSess"] = self._create_sess

    def _create_sess(self, a: int, b: int) -> None:
        self.rec.calls.append(("BOTC_CreateSess", a, b))
        self.scope["g_mySess"].set(TELLER, 5)


class TestPmToSkipsFakeSeat(unittest.TestCase):
    def test_test_mode_fake_seat_does_not_create_session(self) -> None:
        h = PmToHarness(solo=True, has_human=False, session=False)
        call("BOTC_TellerPmTo", h.scope, h.funcs, (FAKE,))
        self.assertFalse(h.rec.has("BOTC_CreateSess"))
        self.assertFalse(h.rec.has("BOTC_SayRender"))
        self.assertFalse(h.rec.has("BOTC_RefreshSessListAll"))

    def test_test_mode_human_seat_still_creates_session(self) -> None:
        h = PmToHarness(solo=True, has_human=True, session=False)
        call("BOTC_TellerPmTo", h.scope, h.funcs, (HUMAN,))
        self.assertEqual(h.rec.named("BOTC_CreateSess"), [("BOTC_CreateSess", TELLER, HUMAN)])
        self.assertTrue(h.rec.has("BOTC_SayRender"))

    def test_normal_game_computer_seat_keeps_old_behaviour(self) -> None:
        # 正常局（人数够）里没有客户端的座位：保持改前口径，仍然建 1:1
        h = PmToHarness(solo=False, has_human=False, session=False)
        call("BOTC_TellerPmTo", h.scope, h.funcs, (FAKE,))
        self.assertEqual(h.rec.named("BOTC_CreateSess"), [("BOTC_CreateSess", TELLER, FAKE)])

    def test_existing_session_not_rebuilt(self) -> None:
        h = PmToHarness(solo=True, has_human=True, session=True)
        call("BOTC_TellerPmTo", h.scope, h.funcs, (HUMAN,))
        self.assertFalse(h.rec.has("BOTC_CreateSess"))

    def test_left_seat_still_skipped(self) -> None:
        h = PmToHarness(solo=False, has_human=True, session=False)
        h.scope["g_leftDeadP"].set(HUMAN, True)
        call("BOTC_TellerPmTo", h.scope, h.funcs, (HUMAN,))
        self.assertFalse(h.rec.has("BOTC_CreateSess"))


# ==================================================================================================
# 第 2 项：代理面板统一走 BOTC_SeatPid() / BOTC_SeatGroup()
# ==================================================================================================
class TaotieHarness:
    def __init__(self, seat_pid: int) -> None:
        self.rec = Recorder()
        self.scope = {
            "g_taotieDlg": 900,
            "g_taotieOpen": Array(14, "g_taotieOpen"),
            "g_taotieActor": Array(14, "g_taotieActor"),
            "g_taotiePick": Array(196, "g_taotiePick"),
            "g_taotieOrder": Array(173, "g_taotieOrder"),
            "g_taotieN": Array(14, "g_taotieN"),
            "g_skillDlg": Array(14, "g_skillDlg"),
            "g_skillPicking": Array(14, "g_skillPicking"),
            "g_skillT1": Array(14, "g_skillT1"),
            "g_skillT2": Array(14, "g_skillT2"),
            "g_skillT3": Array(14, "g_skillT3"),
        }
        self.funcs = {
            "BOTC_SeatPid": lambda seat: seat_pid,
            "BOTC_TaotieRender": self.rec.func("BOTC_TaotieRender"),
            "DialogSetVisible": self.rec.func("DialogSetVisible"),
            "PlayerGroupSingle": group,
            "BOTC_Notice": self.rec.func("BOTC_Notice"),
        }

    def open(self, seat: int = FAKE):
        call("BOTC_TaotieOpen", self.scope, self.funcs, (seat,))


class TestTaotieProxyDelivery(unittest.TestCase):
    def test_fake_seat_panel_goes_to_teller(self) -> None:
        h = TaotieHarness(seat_pid=TELLER)
        h.open()
        self.assertTrue(h.scope["g_taotieOpen"].get(TELLER))
        self.assertEqual(h.scope["g_taotieActor"].get(TELLER), FAKE)
        self.assertFalse(h.scope["g_taotieOpen"].get(FAKE))
        self.assertIn(("DialogSetVisible", 900, group(TELLER), True), h.rec.calls)
        self.assertIn(("BOTC_Notice", TELLER, "点圆桌上的玩家头像选择目标；再次点击取消。选完后按【确认选择】。"), h.rec.calls)
        self.assertIn(("BOTC_TaotieRender", TELLER), h.rec.calls)

    def test_human_seat_unchanged(self) -> None:
        h = TaotieHarness(seat_pid=HUMAN)
        h.open()
        self.assertTrue(h.scope["g_taotieOpen"].get(HUMAN))
        self.assertFalse(h.scope["g_taotieOpen"].get(TELLER))

    def test_source_uses_seat_pid(self) -> None:
        body = function_body("BOTC_TaotieOpen")
        self.assertIn("cp = BOTC_SeatPid(p);", body)
        self.assertNotIn("g_who[p]", body)

    def test_seat_click_accepts_proxy_panel(self) -> None:
        # 说书人点圆桌：他的格上只有「代理来的」饕餮面板，不能只认 BOTC_ActRoleOf(p) == 154
        body = function_body("BOTC_SkillPickSeat")
        self.assertIn("g_taotieOpen[p]", body)
        self.assertIn("BOTC_TaotieToggle(BOTC_SeatPid(p), q);", body)

    def test_wake_close_looks_up_proxy_target(self) -> None:
        self.assertIn("ob = BOTC_SeatPid(q);", clean_source())

    def test_hag_branches_claim_own_actor(self) -> None:
        # 麻脸巫婆复用同一块面板（actor 才是说书人自己），代理来的饕餮面板不能被当成生死无常
        body = function_body("BOTC_TaotieSubmit")
        self.assertEqual(body.count("g_taotieActor[cp] == 1"), 2)


class TestGamblerPickerProxyDelivery(unittest.TestCase):
    def test_gambler_grid_goes_to_teller(self) -> None:
        rec = Recorder()
        scope = {
            "g_pickMode": Array(14, "g_pickMode"),
            "g_pickWho": Array(14, "g_pickWho"),
            "g_pickTeam": -1,
            "g_pickAlign": -1,
            "g_pickDlg": 900,
            "g_pickTitle": 901,
            "g_pickClear": 902,
        }
        funcs = {
            "BOTC_ActRoleOf": lambda p: 27,
            "BOTC_SeatPid": lambda seat: TELLER,
            "BOTC_PickFilter": rec.func("BOTC_PickFilter"),
            "libNtve_gf_SetDialogItemText": rec.func("SetItemText"),
            "StringToText": lambda s: s,
            "PlayerGroupSingle": group,
            "DialogSetVisible": rec.func("DialogSetVisible"),
        }
        call("BOTC_ComboRoleOpen", scope, funcs, (FAKE,))
        self.assertEqual(scope["g_pickMode"].get(TELLER), 41)
        self.assertEqual(scope["g_pickWho"].get(TELLER), FAKE)
        self.assertEqual(scope["g_pickMode"].get(FAKE), 0)
        self.assertIn(("DialogSetVisible", 900, group(TELLER), True), rec.calls)
        self.assertEqual(rec.named("BOTC_PickFilter"), [("BOTC_PickFilter", TELLER, False)])

    def test_source_uses_seat_pid(self) -> None:
        body = function_body("BOTC_ComboRoleOpen")
        self.assertIn("cp = BOTC_SeatPid(p);", body)
        self.assertNotIn("cp = g_who[p];", body)


class TestFaceChangerKeepsTellerPanel(unittest.TestCase):
    def test_face_pick_is_teller_owned(self) -> None:
        # 变脸师（117）的面板本来就只有说书人点：cp 固定 g_teller，不跟着座位号走
        body = function_body("BOTC_FacePickOpen")
        self.assertIn("cp = g_teller;", body)
        self.assertNotIn("g_who", body)


class TestSpyWidowProxyDelivery(unittest.TestCase):
    def spy_show(self, seat_pid: int, ask_copy: bool = False):
        rec = Recorder()
        scope = {
            "g_spyP": 0,
            "g_peekNoTok": 0,
            "g_grimViewOn": Array(14, "g_grimViewOn"),
            "g_grimView": Array(14, "g_grimView"),
            "g_grimFakeOn": Array(14, "g_grimFakeOn"),
            "g_grimOn": Array(14, "g_grimOn"),
            "g_grimDlg": 700,
            "g_teller": TELLER,
        }
        funcs = {
            "BOTC_SeatPid": lambda seat: seat_pid,
            "BOTC_SpyPeekEnd": rec.func("BOTC_SpyPeekEnd"),
            "BOTC_GrimRender": rec.func("BOTC_GrimRender"),
            "PlayerGroupSingle": group,
            "DialogSetVisible": rec.func("DialogSetVisible"),
            "BOTC_PmStore": rec.func("BOTC_PmStore"),
            "BOTC_CopyAskOpen": rec.func("BOTC_CopyAskOpen"),
            "BOTC_SeatRoleStr": lambda seat: "间谍",
            "BOTC_NameStr": lambda seat: f"座位{seat}",
        }
        call("BOTC_SpyPeekShow", scope, funcs, (FAKE, False, False, ask_copy))
        return scope, rec

    def test_fake_seat_grimoire_goes_to_teller(self) -> None:
        scope, rec = self.spy_show(seat_pid=TELLER)
        self.assertEqual(scope["g_spyP"], FAKE)
        self.assertTrue(scope["g_grimViewOn"].get(TELLER))
        self.assertEqual(scope["g_grimView"].get(TELLER), TELLER)
        self.assertTrue(scope["g_grimOn"].get(TELLER))
        self.assertFalse(scope["g_grimViewOn"].get(FAKE))
        self.assertIn(("DialogSetVisible", 700, group(TELLER), True), rec.calls)
        self.assertIn(("BOTC_GrimRender", TELLER), rec.calls)

    def test_human_spy_unchanged(self) -> None:
        scope, rec = self.spy_show(seat_pid=HUMAN)
        self.assertTrue(scope["g_grimViewOn"].get(HUMAN))
        self.assertIn(("DialogSetVisible", 700, group(HUMAN), True), rec.calls)

    def test_peek_end_closes_proxy_target(self) -> None:
        rec = Recorder()
        scope = {
            "g_spyP": FAKE,
            "g_peekFakeWidow": 0,
            "g_peekNoTok": FAKE,
            "g_grimViewOn": Array(14, "g_grimViewOn"),
            "g_grimView": Array(14, "g_grimView"),
            "g_grimFakeOn": Array(14, "g_grimFakeOn"),
        }
        scope["g_grimViewOn"].set(TELLER, True)
        funcs = {
            "BOTC_SeatPid": lambda seat: TELLER,
            "BOTC_CopyAskHide": rec.func("BOTC_CopyAskHide"),
            "BOTC_GrimRender": rec.func("BOTC_GrimRender"),
        }
        call("BOTC_SpyPeekEnd", scope, funcs, ())
        self.assertEqual(scope["g_spyP"], 0)
        self.assertFalse(scope["g_grimViewOn"].get(TELLER))
        self.assertIn(("BOTC_GrimRender", TELLER), rec.calls)

    def copy_answer(self, clicker: int, seat_pid: int, copy_p: int, yes: bool, widow: bool = False):
        rec = Recorder()
        scope = {
            "g_copyP": copy_p,
            "g_copyWidow": widow,
            "g_who": Array(14, "g_who"),
            "g_grimViewOn": Array(14, "g_grimViewOn"),
            "g_grimView": Array(14, "g_grimView"),
            "g_grimSnapOn": Array(14, "g_grimSnapOn"),
            "g_teller": TELLER,
        }
        for seat in (TELLER, HUMAN, FAKE):
            scope["g_who"].set(seat, seat)
        funcs = {
            "BOTC_SeatPid": lambda seat: seat_pid,
            "BOTC_CopyAskHide": rec.func("BOTC_CopyAskHide"),
            "BOTC_SpyCopyTruth": rec.func("BOTC_SpyCopyTruth"),
            "BOTC_NoticeKeep": rec.func("BOTC_NoticeKeep"),
            "BOTC_SpyPeekEnd": rec.func("BOTC_SpyPeekEnd"),
            "BOTC_GrimShareRender": rec.func("BOTC_GrimShareRender"),
            "BOTC_SkillOpen": rec.func("BOTC_SkillOpen"),
            "BOTC_SeatRoleStr": lambda seat: "寡妇" if widow else "间谍",
            "BOTC_NameStr": lambda seat: f"座位{seat}",
        }
        call("BOTC_CopyAskAnswer", scope, funcs, (clicker, yes))
        return scope, rec

    def test_proxy_teller_can_answer_copy_ask(self) -> None:
        scope, rec = self.copy_answer(clicker=TELLER, seat_pid=TELLER, copy_p=FAKE, yes=True)
        self.assertEqual(rec.named("BOTC_SpyCopyTruth"), [("BOTC_SpyCopyTruth", FAKE)])
        self.assertIn(("BOTC_NoticeKeep", TELLER, "【魔典】间谍 座位10 选择了抄录。"), rec.calls)
        self.assertTrue(rec.has("BOTC_CopyAskHide"))

    def test_other_player_cannot_answer_proxy_ask(self) -> None:
        _scope, rec = self.copy_answer(clicker=HUMAN, seat_pid=TELLER, copy_p=FAKE, yes=True)
        self.assertFalse(rec.has("BOTC_SpyCopyTruth"))
        self.assertFalse(rec.has("BOTC_CopyAskHide"))

    def test_widow_copy_ask_leads_to_poison_panel(self) -> None:
        _scope, rec = self.copy_answer(clicker=TELLER, seat_pid=TELLER, copy_p=FAKE, yes=False, widow=True)
        self.assertEqual(rec.named("BOTC_SkillOpen"), [("BOTC_SkillOpen", FAKE)])
        self.assertFalse(rec.has("BOTC_SpyCopyTruth"))

    def test_grim_close_ends_proxy_peek(self) -> None:
        rec = Recorder()
        scope = {"g_phase": 0, "g_spyP": FAKE, "g_copyP": 0, "g_peekFakeWidow": FAKE}
        funcs = {
            "BOTC_PosOf": lambda pid: TELLER,
            "BOTC_SeatPid": lambda seat: TELLER,
            "BOTC_SpyPeekEnd": rec.func("BOTC_SpyPeekEnd"),
            "BOTC_SkillOpen": rec.func("BOTC_SkillOpen"),
        }
        call("BOTC_GrimClose", scope, funcs, (TELLER,))
        self.assertTrue(rec.has("BOTC_SpyPeekEnd"))
        self.assertEqual(rec.named("BOTC_SkillOpen"), [("BOTC_SkillOpen", FAKE)])

    def test_token_filter_uses_seat_pid(self) -> None:
        clean = clean_source()
        self.assertNotIn("ob == g_who[g_spyP]", clean)
        self.assertIn("ob == BOTC_SeatPid(g_spyP)", clean)


# ==================================================================================================
# 第 4 项：代理询问框标题带座位号
# ==================================================================================================
class TestProxySeatTag(unittest.TestCase):
    def tag(self, seat: int, solo: bool, has_human: bool) -> str:
        funcs = {
            "BOTC_TestSoloOn": lambda: solo,
            "BOTC_SeatHasHuman": lambda s: has_human,
            "BOTC_SeatNum": lambda s: str(s),
        }
        return call("BOTC_ProxySeatTag", {}, funcs, (seat,))

    def test_fake_seat_in_test_mode_gets_prefix(self) -> None:
        self.assertEqual(self.tag(FAKE, solo=True, has_human=False), "座位 10 · ")

    def test_human_seat_has_no_prefix(self) -> None:
        self.assertEqual(self.tag(HUMAN, solo=True, has_human=True), "")

    def test_normal_game_has_no_prefix(self) -> None:
        self.assertEqual(self.tag(FAKE, solo=False, has_human=False), "")

    def test_invalid_seat_has_no_prefix(self) -> None:
        self.assertEqual(self.tag(1, solo=True, has_human=False), "")
        self.assertEqual(self.tag(14, solo=True, has_human=False), "")


class TestAskTitlesCarrySeat(unittest.TestCase):
    def limited_ask(self, p: int, r: int, solo: bool, has_human: bool) -> str:
        funcs = {
            "BOTC_ProxySeatTag": lambda seat: ("座位 10 · " if solo and not has_human else ""),
            "BOTC_RoleIsCustom": lambda role: False,
        }
        return call("BOTC_LimitedAskText", {}, funcs, (p, r))

    def test_limited_ask_title_matches_user_example(self) -> None:
        self.assertEqual(
            self.limited_ask(FAKE, 56, solo=True, has_human=False),
            "座位 10 · 是否发动能力（选择一个善良角色）",
        )

    def test_limited_ask_title_plain_for_human(self) -> None:
        self.assertEqual(
            self.limited_ask(HUMAN, 56, solo=True, has_human=True),
            "是否发动能力（选择一个善良角色）",
        )

    def test_other_ask_dialogs_use_tag(self) -> None:
        cases = (
            ("BOTC_GudiaoOpen", "BOTC_ProxySeatTag(p) + \"是否发动技能（改变方向）\""),
            ("BOTC_OrganOpen", "BOTC_ProxySeatTag(q) + \"是否发动能力（选择自己是否醉酒）\""),
            ("BOTC_HdStep", "BOTC_ProxySeatTag(t) + \"哈迪寂亚：你选择活着还是死亡？\""),
        )
        for name, anchor in cases:
            with self.subTest(function=name):
                self.assertIn(anchor, function_body(name))

    def test_limited_ask_text_uses_tag(self) -> None:
        body = function_body("BOTC_LimitedAskText")
        self.assertIn("tag = BOTC_ProxySeatTag(p);", body)
        self.assertIn("tag + \"是否发动能力（\"", body)


if __name__ == "__main__":
    unittest.main()
