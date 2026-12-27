"""配板检测改到【确认下发身份】之后、只作提醒不拦截开局（2026-12-27）。

用户口径：
  · 【游戏正式开始】的配板检测不再强制禁止开启，不通过也照样能进入第一夜；
  · 检测挪到点【确认下发身份】（BOTC_ConfirmDeal）之后执行，结果以一条提醒发给说书人；
  · 说书人可以无视提醒继续正式开始；原有检测项与提示内容不变；
  · 开始入口只有一个，检测只在这一处触发、同一个问题不重复弹。

用例分两层：
  1. 行为用例用 galaxy_lite 直接执行 BOTC_StartCompRemind / BOTC_StartCompCheck / BOTC_GameStart；
  2. 触发时机与唯一入口用调用点结构断言锁定。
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


# 五人有合法配板：3 镇民（0 / 1 / 2）+ 1 爪牙（7）+ 1 恶魔（3），无外来者
SEATS = [2, 3, 4, 5, 6]
ROLES = {2: 0, 3: 1, 4: 2, 5: 7, 6: 3}
TEAM = {0: 0, 1: 0, 2: 0, 7: 2, 3: 3}


def make_scope(roles: dict) -> dict:
    scope = {
        "g_teller": 1,
        "g_board": 1,
        "g_seatN": len(SEATS),
        "g_seatList": Array(14, "g_seatList"),
        "g_mark": Array(196, "g_mark"),
        "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
        "g_legacyOn": Array(100, "g_legacyOn"),
        "g_roleName": Array(1001, "g_roleName"),
        "g_ocTab": Array(16, "g_ocTab"),
        "g_mcTab": Array(16, "g_mcTab"),
        "g_marionettePending": False,
        "g_marionettePendingSeat": 0,
    }
    scope["g_mcTab"].set(5, 1)
    for index, seat in enumerate(SEATS):
        scope["g_seatList"].set(index, seat)
        scope["g_mark"].set((1 * 14) + seat, roles[seat] + 1)
    return scope


def detection_funcs(roles: dict, leftover_notice: list | None = None) -> dict:
    """BOTC_StartCompCheck 的外部依赖：只保留与配比 / 检测项相关的桩。"""
    in_play = set(roles.values())

    def seat_of_role(role: int) -> int:
        for seat, value in roles.items():
            if value == role:
                return seat
        return 0

    return {
        "BOTC_BoardManualOnly": lambda: False,
        "BOTC_LmSetupOk": lambda: False,
        "BOTC_LmStartErr": lambda: "",
        "BOTC_CogTokenPlaceErr": lambda: "",
        "BOTC_RoleInPlay": lambda role: role in in_play,
        "BOTC_SeatOfRole": seat_of_role,
        "BOTC_MarionetteFakeIs": lambda role: False,
        "BOTC_SeatRealRole": lambda seat: roles.get(seat, 0),
        "BOTC_RoleTeam": lambda role: TEAM.get(role, 0),
        "BOTC_NameStr": lambda seat: f"座位{seat}",
        "BOTC_RingDist": lambda a, b: 1,
        "BOTC_RingNext": lambda seat, step: 0,
        "BOTC_CompEvilCap": lambda n: 2,
        "BOTC_CompEvilNow": lambda demon_minion: demon_minion,
        "BOTC_BountyEvilSeat": lambda: 0,
        "BOTC_BountyTargetExists": lambda: False,
        "BOTC_AlchemistStageHas": lambda role: False,
        "BOTC_OutsiderAllowMatch": lambda oc, k, max_out, gf, bal, sent, huntsman, hermit: k == 0,
        "IntToString": lambda value: str(value),
        "BOTC_PmStore": lambda p, text: (leftover_notice.append((p, text)) if leftover_notice is not None else None),
    }


class DetectionKeepsItemsTests(unittest.TestCase):
    """检测项与原因文案原样保留，只是不再自己弹提示。"""

    def test_reasons_stay_in_the_check(self) -> None:
        text = body("BOTC_StartCompCheck")
        for reason in (
            "外来者数量不符合配比：",
            "场上出现重复角色：",
            "无神论者在场时不能有邪恶角色：",
            "场上有巡山人（含提线木偶假身份）但没有落难少女；",
            "提线木偶必须与恶魔相邻（",
            "堤丰之首在场时爪牙应为 ",
            "卡扎力局必须恰好有 1 名恶魔（",
            "召唤师在场时开局不能有恶魔（",
            "小怪宝局不能有其他恶魔（",
            "唱诗男孩在场时必须同时有国王；",
            "赏金猎人必须在场时有一名镇民已标记为「邪恶」（",
            "邪恶角色人数超出配比（最多 ",
        ):
            with self.subTest(reason=reason):
                self.assertIn(reason, text)

    def test_check_only_returns_reasons(self) -> None:
        text = body("BOTC_StartCompCheck")
        # 检测自身不再发提示、也不再自己决定拦不拦
        self.assertNotIn("BOTC_NoticeKeep", text)
        self.assertNotIn("return false;", text)
        self.assertNotIn("return true;", text)
        self.assertTrue(text.rstrip().endswith("return err;"))


class DetectionBehaviorTests(unittest.TestCase):
    """直接执行 BOTC_StartCompCheck：合法配板不误报、非法配板仍给出原因。"""

    def test_legal_board_reports_nothing(self) -> None:
        notices: list = []
        result = run_body(
            "BOTC_StartCompCheck",
            make_scope(ROLES),
            detection_funcs(ROLES, notices),
        )
        self.assertEqual(result, "")
        self.assertEqual(notices, [])

    def test_illegal_outsider_count_is_still_reported(self) -> None:
        roles = dict(ROLES)
        roles[4] = 10                      # 多一名外来者（10），配比表要求 0 名
        team = dict(TEAM)
        team[10] = 1
        funcs = detection_funcs(roles)
        funcs["BOTC_RoleTeam"] = lambda role: team.get(role, 0)
        result = run_body("BOTC_StartCompCheck", make_scope(roles), funcs)
        self.assertIn("外来者数量不符合配比", result)


class RemindBehaviorTests(unittest.TestCase):
    """提醒只发说书人、可无视；不发公聊、不重复。"""

    def scope(self, filled: bool = True) -> dict:
        scope = make_scope(ROLES)
        if not filled:
            scope["g_mark"].set((1 * 14) + 4, 0)
        return scope

    def run_remind(self, scope: dict, check_result: str, in_play=()) -> list:
        notices: list = []

        def role_in_play(role: int) -> bool:
            return role in in_play

        funcs = {
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_StartCompCheck": lambda: check_result,
            "BOTC_RoleInPlay": role_in_play,
            "BOTC_ActorJinxConflict": lambda role, mode: False,
            "BOTC_NoticeKeep": lambda p, text: notices.append((p, text)),
            "BOTC_PubAnnounce": lambda text: notices.append((0, text)),
        }
        run_body("BOTC_StartCompRemind", scope, funcs)
        return notices

    def test_bad_comp_warns_teller_once(self) -> None:
        notices = self.run_remind(self.scope(), "外来者数量不符合配比：允许 0 名；")
        self.assertEqual(len(notices), 1, notices)
        seat, text = notices[0]
        self.assertEqual(seat, 1, "只发给说书人")
        self.assertIn("【配板检测】", text)
        self.assertIn("外来者数量不符合配比", text)
        self.assertIn("不拦截开局", text)

    def test_good_comp_is_silent(self) -> None:
        self.assertEqual(self.run_remind(self.scope(), ""), [])

    def test_jinx_items_merge_into_the_same_reminder(self) -> None:
        notices = self.run_remind(self.scope(), "", in_play=(100, 101))
        self.assertEqual(len(notices), 1, notices)
        self.assertEqual(notices[0][0], 1)
        self.assertIn("【克星互斥】", notices[0][1])
        self.assertIn("异端分子", notices[0][1])

    def test_unfilled_seat_skips_reminder(self) -> None:
        notices = self.run_remind(self.scope(filled=False), "配比不符；")
        self.assertEqual(notices, [], "座位没发满时由正式开局的提示负责，不在这里误报")


class StartBehaviorTests(unittest.TestCase):
    """配板检测不通过时，【游戏正式开始】照样进入倒计时。"""

    def test_start_reaches_countdown_without_consulting_detection(self) -> None:
        scope = make_scope(ROLES)
        scope.update(
            {
                "g_startPending": False,
                "g_swapUnlocked": True,
                "g_dealConfirmed": True,
                "g_grimStart": 0,
                "g_sfxStartName": "start",
            }
        )
        started: list = []
        notices: list = []

        def fail_if_called():
            self.fail("正式开始不得再调用配板检测")

        funcs = {
            "BOTC_GrimRelayout": lambda: None,
            "BOTC_BoardManualOnly": lambda: False,
            "BOTC_Notice": lambda p, text: notices.append(text),
            "BOTC_PlaySfx": lambda name: None,
            "BOTC_SwapCancelAll": lambda: None,
            "BOTC_BsBtnRender": lambda: None,
            "BOTC_NomUI": lambda: None,
            "BOTC_StartCdBegin": lambda: started.append(True),
            "libNtve_gf_SetDialogItemText": lambda item, text, group: None,
            "StringToText": lambda text: text,
            "PlayerGroupSingle": lambda p: p,
            "BOTC_StartCompCheck": fail_if_called,
            "BOTC_StartCompRemind": fail_if_called,
        }
        run_body("BOTC_GameStart", scope, funcs)
        self.assertTrue(scope["g_startPending"], "配板检测不再拦下正式开始")
        self.assertEqual(started, [True])
        # 只演倒计时那一条，没有任何配板 / 克星提醒
        self.assertEqual(len(notices), 1, notices)
        self.assertIn("游戏正式开始", notices[0])
        for gone in ("配板", "克星"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, notices[0])


class TriggerPointTests(unittest.TestCase):
    """触发点：只在【确认下发身份】之后；开始入口不再检测、不重复弹。"""

    def test_confirm_deal_runs_the_reminder_after_dealing(self) -> None:
        text = body("BOTC_ConfirmDeal")
        self.assertEqual(text.count("BOTC_StartCompRemind();"), 1)
        self.assertGreater(
            text.index("BOTC_StartCompRemind();"),
            text.index("g_dealConfirmed = true;"),
        )
        self.assertNotIn("BOTC_StartCompCheck", text)

    def test_game_start_has_no_board_detection(self) -> None:
        text = executable_body("BOTC_GameStart")
        for gone in (
            "BOTC_StartCompCheck",
            "BOTC_StartCompRemind",
            "BOTC_RoleInPlay(100)",
            "BOTC_ActorJinxConflict",
        ):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, text)
        # 两条必要步骤保留
        self.assertIn("还有座位没发牌", text)
        self.assertIn("还没【确认发放】", text)
        self.assertIn("BOTC_StartCdBegin();", text)

    def test_only_one_trigger_and_one_start_entry(self) -> None:
        self.assertEqual(RAW.count("BOTC_StartCompRemind();"), 1, "提醒只在一个入口触发")
        self.assertEqual(RAW.count("BOTC_GameStart();"), 1, "开始入口只有一个")
        self.assertEqual(RAW.count("BOTC_StartCompCheck();"), 1, "检测只在提醒里调用一次")


if __name__ == "__main__":
    unittest.main()
