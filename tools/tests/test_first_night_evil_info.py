"""首夜「恶魔与爪牙互认」触发入口的回归检查（2026-12-22）。

口径（用户报障 + 产品语义整理）：
  · 第一夜入夜时夜号**可能是 0**：准备阶段点【进入夜晚】就是这条路
    （`BOTC_NightGo()` 里镜像双子 64 的同一处坑）。
  · 首夜固定信息（爪牙信息 11 / 落难少女 13 / 疯子 15 / 恶魔信息 17 / 提线木偶 19）
    原来用 `g_nightNum == 1` 判首夜 → 准备阶段入夜时整段被**静默**跳过：
    说书人没有任何提示，恶魔与爪牙也收不到互认私聊。
  · 修好后：夜号 0 / 1 都发；`g_evilInfoDone` 一局一次收口，游戏正式开始把
    `g_evilStep` 归零后不得重发；第二个夜晚起不再走这一套。
  · 边界：剧本没有爪牙、爪牙 / 恶魔没入座时，说书人仍要看到一条提示；
    更早的角色（含自定义角色占用首夜位次）必须先行动，互认让位而不是抢跑。

行为用例直接在 galaxy_lite 里执行 `scripts/BOTC.galaxy` 的真实函数体，
夜序 / 说书人回执 / 玩家私聊都走真实调用链，只有叶子查询用替身。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 2
ROLE_ID_MAX = 1000

# 首夜位次（取自脚本 g_noAllFirst 表，只列用例用到的）
FIRST_ORDER = {
    0: 53, 1: 54, 2: 55, 3: 56, 4: 57, 5: 58, 13: 59,
    56: 6,        # 哲学家（更早，必须先行动）
    132: 4,       # 科学怪人
    136: 9,       # 魔术师（只占提示位，不唤醒）
    82: 13,       # 落难少女
    38: 15,       # 疯子
    93: 19,       # 提线木偶
    17: 30,       # 投毒者
    18: 79,       # 间谍
}
OTHER_ORDER = {4: 94, 17: 12, 18: 3, 38: 20, 56: 3, 82: 30}
ROLE_ACT = {0: 5, 1: 5, 2: 5, 3: 5, 4: 1, 5: 1, 13: 1, 17: 1, 18: 1, 21: 2,
            38: 5, 56: 1, 82: 5, 93: 5, 132: 1, 136: 0}
ROLE_TEAM = {17: 2, 18: 2, 93: 2, 20: 2, 21: 3, 22: 3}

DEMON = 21        # 小恶魔
POISONER = 17     # 投毒者
SPY = 18          # 间谍（首夜 79，晚于互认）
PHILOSOPHER = 56  # 哲学家（首夜 6，早于互认）
MARIONETTE = 93   # 提线木偶
DRUNK = 13        # 酒鬼（外来者，占位）
WASHERWOMAN = 0   # 洗衣妇


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_RAW: str | None = None
_CLEAN: str | None = None


def raw_source() -> str:
    global _RAW
    if _RAW is None:
        _RAW = load_script()
    return _RAW


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(raw_source())
    return _CLEAN


def strip_comments(text: str) -> str:
    """去掉 // 注释但保留字符串字面量（galaxy_lite 的 tokenizer 不认注释）。"""
    lines = []
    for line in text.splitlines():
        buf = []
        i = 0
        in_str = False
        while i < len(line):
            ch = line[i]
            if in_str:
                buf.append(ch)
                if ch == '"':
                    in_str = False
                i += 1
                continue
            if ch == '"':
                in_str = True
                buf.append(ch)
                i += 1
                continue
            if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                break
            buf.append(ch)
            i += 1
        lines.append("".join(buf))
    return "\n".join(lines)


def function_span(name: str) -> tuple[int, int]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(raw_source()[start:end])


def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start() : match.end()]
        inner = signature[signature.index("(") + 1 : signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


REAL_FUNCS = (
    "BOTC_NightOrderOf",
    "BOTC_NightOrder",
    "BOTC_FirstNightInfoHasEarlierWake",
    "BOTC_AutoWakeEvilStep",
    "BOTC_EvilMinionInfoSend",
    "BOTC_EvilDemonInfoSend",
    "BOTC_EvilInfoManualTopUp",
    "BOTC_EvilSeatAt",
    "BOTC_SendFirstNightMinionInfo",
    "BOTC_SendFirstNightDemonInfo",
    "BOTC_DemonInfoAdd",
    "BOTC_InfoSend",
)


class EvilInfoHarness:
    """把首夜固定信息接进 galaxy_lite：夜序、让位判定、互认发送全部跑真实函数体。"""

    def __init__(self) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_nightNum": 1,
            "g_dayNum": 0,
            "g_started": True,
            "g_evilStep": 0,
            "g_evilInfoDone": False,
            "g_evilMinionSent": False,
            "g_evilDemonSent": False,
            "g_autoOn": False,
            "g_autoWoke": Array(14, "g_autoWoke"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_seatList": Array(14, "g_seatList"),
            "g_seatN": 0,
            "g_seatFirstNight": Array(14, "g_seatFirstNight"),
            "g_noAllFirst": Array(ROLE_ID_MAX + 1, "g_noAllFirst"),
            "g_noAllOther": Array(ROLE_ID_MAX + 1, "g_noAllOther"),
            "g_roleAct": Array(ROLE_ID_MAX + 1, "g_roleAct"),
            "g_roleTeam": Array(ROLE_ID_MAX + 1, "g_roleTeam"),
            "g_cOrdFirstKey": Array(ROLE_ID_MAX + 1, "g_cOrdFirstKey"),
            "g_cOrdOtherKey": Array(ROLE_ID_MAX + 1, "g_cOrdOtherKey"),
            "g_philoLostRole": Array(14, "g_philoLostRole"),
            "g_philoLostNight": Array(14, "g_philoLostNight"),
            "g_nanaGainNight": Array(14, "g_nanaGainNight"),
            "g_tcSeat": 0,
            "g_tcPending": 0,
            "g_twinA": 0,
            "g_twinRemake": False,
            "g_lmOn": False,
            "g_lmSeat": 0,
            "g_lunInfoHold": False,
            "g_pmMirrorMute": False,
            "g_infoPhaseAnchorFirst": 50,
            "g_infoPhaseAnchorOther": 94,
            "g_minionActAnchorOther": 30,
            "g_who": Array(14, "g_who"),
        }
        for role, pos in FIRST_ORDER.items():
            self.scope["g_noAllFirst"].set(role, pos)
        for role, pos in OTHER_ORDER.items():
            self.scope["g_noAllOther"].set(role, pos)
        for role, act in ROLE_ACT.items():
            self.scope["g_roleAct"].set(role, act)
        for role, team in ROLE_TEAM.items():
            self.scope["g_roleTeam"].set(role, team)
        for seat in range(2, 14):
            self.scope["g_seatFirstNight"].set(seat, 1)

        self.roles: dict[int, int] = {}
        self.dead: set[int] = set()
        self.marionette: set[int] = set()
        self.skipped: set[int] = set()
        self.poppy = False
        self.legion = False
        self.damsel = 0
        self.lunatic = 0
        self.lm_no_demon = False

        self.player_info: list[tuple[int, str, str]] = []
        self.teller_notes: list[str] = []
        self.wake_renders = 0
        self.manual_wake_only = False      # 毕业考试（18）：手动唤醒只建私聊，不补发互认

        self.funcs: dict = {}
        for name in REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self.funcs["BOTC_WraithBeforeOrd"] = lambda ordv: False   # 本文件布景没有亡魂（180）
        self.funcs["BOTC_NoFirstOf"] = lambda r: int(self.scope["g_noAllFirst"].get(r))
        self.funcs["BOTC_NoOtherOf"] = lambda r: int(self.scope["g_noAllOther"].get(r))
        self.funcs["BOTC_RestoredOrderOf"] = lambda r: -1
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        self.funcs["BOTC_RoleIsCustom"] = lambda r: 301 <= r <= 1000
        self.funcs["BOTC_RoleTeam"] = lambda r: (int(self.scope["g_roleTeam"].get(r))
                                                 if 0 <= r <= ROLE_ID_MAX else -1)
        self.funcs["BOTC_SeatTrueRole"] = lambda q: self.roles.get(q, -1)
        self.funcs["BOTC_SeatDead"] = lambda q: q in self.dead
        self.funcs["BOTC_SeatImpaired"] = lambda q: False
        self.funcs["BOTC_IsLunatic"] = lambda q: self.lunatic == q
        self.funcs["BOTC_BelievedRole"] = lambda q: 0
        self.funcs["BOTC_IsMarionette"] = lambda q: q in self.marionette
        self.funcs["BOTC_MagicianSeatNow"] = lambda: 0
        self.funcs["BOTC_BuildSeatList"] = lambda: None
        self.funcs["BOTC_WakeSkipNow"] = lambda q: q in self.skipped
        self.funcs["BOTC_BoffinWakeSeat"] = lambda: 0
        self.funcs["BOTC_BoffinWakeOrder"] = lambda q: 0
        self.funcs["BOTC_GrantWakeSeat"] = lambda: 0
        self.funcs["BOTC_GrantWakeOrder"] = lambda q: 0
        self.funcs["BOTC_BoffinNestedWakeSeat"] = lambda: 0
        self.funcs["BOTC_BoffinNestedWakeOrder"] = lambda q: 0
        self.funcs["BOTC_PoppyActive"] = lambda: self.poppy
        self.funcs["BOTC_LegionOn"] = lambda: self.legion
        self.funcs["BOTC_LegionRecognize"] = lambda: self.teller_notes.append("legion")
        self.funcs["BOTC_LmHasDemon"] = lambda: not self.lm_no_demon
        self.funcs["BOTC_DamselSeat"] = lambda: self.damsel
        self.funcs["BOTC_DamselDealInfo"] = lambda: self.teller_notes.append("damsel")
        self.funcs["BOTC_RealLunaticSeat"] = lambda: self.lunatic
        # 【疯子链路 · 代表座位】（2026-12-27）：首夜第 15 位改取「实际发动疯子能力的座位」，
        #   本文件布景没有哲学家 / 食人族，代表座位就是真疯子那一个。
        self.funcs["BOTC_LunBiasActSeat"] = lambda: self.lunatic
        # 【隐士获得疯子能力】（2026-12-24）：入口判定合并真疯子与认知偏差隐士，
        #   本文件布景没有隐士，只按真疯子座位回答。
        self.funcs["BOTC_LunBiasAnySeat"] = lambda: self.lunatic >= 2
        self.funcs["BOTC_LegionLunatic"] = lambda: False
        self.funcs["BOTC_LunaticInfo"] = lambda: self.teller_notes.append("lunatic")
        self.funcs["BOTC_SendFirstNightMarionetteInfo"] = lambda: self.teller_notes.append("marionette")
        self.funcs["BOTC_SendMarionetteToDemons"] = lambda: self.teller_notes.append("marionette")
        self.funcs["BOTC_BoardManualWakeOnly"] = lambda: self.manual_wake_only
        self.funcs["BOTC_DemonInfoBegin"] = lambda: None
        self.funcs["BOTC_ActorRecognize"] = lambda: None
        self.funcs["BOTC_RoleOnBoard"] = lambda r: r in self.roles.values()
        self.funcs["BOTC_WakeRender"] = lambda: self._wake_render()
        self.funcs["BOTC_ManInfoOpenSeats"] = lambda *a: None
        self.funcs["libNtve_gf_SetDialogItemText"] = lambda *a: None
        self.funcs["StringToText"] = lambda s: s
        self.funcs["BOTC_PmInfo"] = lambda p, s: self.player_info.append((p, s, "pm"))
        self.funcs["BOTC_PmStore"] = lambda p, s: self.teller_notes.append(s)
        self.funcs["BOTC_SeatHasHuman"] = lambda seat: seat in self.roles
        self.funcs["BOTC_TestSeatSink"] = lambda seat, s: self.player_info.append((seat, s, "sink"))
        self.funcs["BOTC_NameStr"] = lambda q: f"座位{q}"
        self.funcs["StringLength"] = lambda s: len(s)

    # ── 真实函数接线 ────────────────────────────────────────────
    def _wake_render(self) -> None:
        self.wake_renders += 1

    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

        return wrapper

    # ── 布景 ──────────────────────────────────────────────────
    def set_board(self, board: dict[int, int]) -> None:
        """board: 座位 -> 角色；座位按到场处理。"""
        self.roles = dict(board)
        for seat in range(2, 14):
            self.scope["g_seatOn"].set(seat, seat in self.roles)
            self.scope["g_who"].set(seat, seat)
            self.scope["g_mark"].set(TELLER * 14 + seat,
                                     self.roles[seat] + 1 if seat in self.roles else 0)
        queues = sorted(self.roles)
        self.scope["g_seatN"] = len(queues)
        for index, seat in enumerate(queues):
            self.scope["g_seatList"].set(index, seat)

    def seat_of(self, role: int) -> int:
        for seat, value in self.roles.items():
            if value == role:
                return seat
        return 0

    def mark_woken(self, *seats: int) -> None:
        for seat in seats:
            self.scope["g_autoWoke"].set(seat, True)

    # ── 调用 ──────────────────────────────────────────────────
    def step(self, night: int) -> bool:
        self.scope["g_nightNum"] = night
        # 真正的第二夜起一定已经过了一个白天（天号 >= 1），用于区分「首夜编号异常」。
        self.scope["g_dayNum"] = max(0, night - 1)
        return bool(self.funcs["BOTC_AutoWakeEvilStep"]())

    def run_until_done(self, night: int, limit: int = 12) -> int:
        """模拟反复点【唤醒下一个】：返回真正推进了几步。"""
        moved = 0
        while moved < limit:
            if not self.step(night):
                break
            moved += 1
        return moved

    def manual_wake(self, night: int = 1) -> bool:
        """模拟整夜只点【手动唤醒】：真实入口 BOTC_WakeManualAt 里会先补发首夜互认。"""
        self.scope["g_nightNum"] = night
        self.scope["g_dayNum"] = max(0, night - 1)
        return bool(self.funcs["BOTC_EvilInfoManualTopUp"]())

    def player_messages(self) -> list[tuple[int, str]]:
        return [(seat, text) for seat, text, _ in self.player_info]

    def teller_text(self) -> str:
        return "\n".join(self.teller_notes)


def standard_board() -> dict[int, int]:
    """恶魔 21 在 4 号 + 投毒者 17 / 间谍 18 + 镇民若干。"""
    return {
        2: WASHERWOMAN,
        3: 3,
        4: DEMON,
        5: POISONER,
        6: SPY,
        7: DRUNK,
        8: 4,
    }


class FirstNightEvilInfoTests(unittest.TestCase):
    # ── 正常路径 ──────────────────────────────────────────────
    def test_first_night_sends_minion_and_demon_info(self) -> None:
        h = EvilInfoHarness()
        h.set_board(standard_board())
        self.assertTrue(h.step(1), "第一个夜晚应当推进爪牙互认")
        minion_text = h.teller_text()
        self.assertIn("邪恶信息", minion_text)
        poisoner_seat = h.seat_of(POISONER)
        spy_seat = h.seat_of(SPY)
        demon_seat = h.seat_of(DEMON)
        poisoner_msgs = [t for s, t in h.player_messages() if s == poisoner_seat]
        self.assertTrue(poisoner_msgs, "爪牙应当收到互认私聊")
        self.assertIn(f"座位{demon_seat}是恶魔", poisoner_msgs[0])
        self.assertIn(f"座位{spy_seat}", poisoner_msgs[0])

        h.run_until_done(1)
        demon_msgs = [t for s, t in h.player_messages() if s == demon_seat]
        self.assertTrue(demon_msgs, "恶魔应当收到互认私聊")
        demon_text = "\n".join(demon_msgs)
        self.assertIn(f"座位{poisoner_seat}", demon_text)
        self.assertIn(f"座位{spy_seat}", demon_text)
        self.assertTrue(h.scope["g_evilInfoDone"], "走完整段后应记为本局已发")

    def test_prep_night_zero_also_sends(self) -> None:
        """根因回归：准备阶段点【进入夜晚】时夜号是 0，整段原来被静默跳过。"""
        h = EvilInfoHarness()
        h.set_board(standard_board())
        self.assertTrue(h.step(0), "夜号 0（准备阶段入夜）也必须发首夜互认")
        poisoner_seat = h.seat_of(POISONER)
        self.assertTrue([t for s, t in h.player_messages() if s == poisoner_seat])
        self.assertTrue(h.teller_text().strip(), "说书人也应当看到回执")

    def test_second_night_never_repeats(self) -> None:
        h = EvilInfoHarness()
        h.set_board(standard_board())
        h.scope["g_evilStep"] = 0
        h.scope["g_evilInfoDone"] = False
        self.assertFalse(h.step(2), "第二个夜晚起不得再走首夜固定信息")
        self.assertFalse(h.player_messages(), "第二个夜晚不得补发互认")
        self.assertFalse(h.teller_notes)

    def test_done_flag_blocks_replay_after_restart(self) -> None:
        """游戏正式开始会把 g_evilStep 归零；一局一次标记必须挡住重发。"""
        h = EvilInfoHarness()
        h.set_board(standard_board())
        h.run_until_done(1)
        self.assertTrue(h.scope["g_evilInfoDone"])
        before = len(h.player_info)
        h.scope["g_evilStep"] = 0          # BOTC_AutoWakeReset() 的重置
        h.scope["g_autoWoke"] = Array(14, "g_autoWoke")
        self.assertFalse(h.step(1))
        self.assertEqual(len(h.player_info), before, "已经发过就不能再发一遍")

    # ── 让位 / 边界 ───────────────────────────────────────────
    def test_earlier_role_defers_info(self) -> None:
        h = EvilInfoHarness()
        board = standard_board()
        board[9] = PHILOSOPHER             # 首夜第 6 位，早于爪牙信息第 11 位
        h.set_board(board)
        self.assertFalse(h.step(1), "更早的角色还没行动时，互认必须让位")
        self.assertFalse(h.player_messages())
        h.mark_woken(h.seat_of(PHILOSOPHER))
        self.assertTrue(h.step(1), "更早的角色行动完之后互认照常发")
        self.assertTrue(h.player_messages())

    def test_custom_role_at_first_night_slot(self) -> None:
        """自定义角色占首夜位次：未唤醒时让位；位次在互认之后不影响互认。"""
        h = EvilInfoHarness()
        board = standard_board()
        board[10] = 301                    # 自定义角色，插在首夜第 6 位之后
        h.set_board(board)
        h.scope["g_cOrdFirstKey"].set(301, 660)
        h.scope["g_noAllFirst"].set(301, 6)
        self.assertFalse(h.step(1), "插在更早位次的自定义角色也要先行动")
        h.mark_woken(10)
        self.assertTrue(h.step(1), "之后互认照常发")

        h2 = EvilInfoHarness()
        board2 = standard_board()
        board2[10] = 302                   # 插在首夜第 12 位（互认之后）
        h2.set_board(board2)
        h2.scope["g_cOrdFirstKey"].set(302, 1260)
        h2.scope["g_noAllFirst"].set(302, 12)
        self.assertTrue(h2.step(1), "位次在互认之后的自定义角色不应挡住互认")

    def test_no_minions_still_tells_teller(self) -> None:
        """剧本没有爪牙：说书人仍要看到一条提示，恶魔收到「没有爪牙」。"""
        h = EvilInfoHarness()
        h.set_board({2: WASHERWOMAN, 3: 3, 4: DEMON, 5: 4, 6: 5})
        self.assertTrue(h.step(1))
        self.assertIn("没有可通知的爪牙", h.teller_text())
        h.run_until_done(1)
        demon_msgs = [t for s, t in h.player_messages() if s == 4]
        self.assertTrue(demon_msgs)
        self.assertIn("没有爪牙", "\n".join(demon_msgs))

    def test_unseated_minion_and_demon_are_reported(self) -> None:
        """爪牙 / 恶魔没入座：不发给他，但说书人要看到提示。"""
        h = EvilInfoHarness()
        h.set_board({2: WASHERWOMAN, 3: 3, 4: POISONER, 5: DEMON})
        h.scope["g_seatOn"].set(4, False)   # 唯一的爪牙不在座
        h.scope["g_seatOn"].set(5, False)   # 恶魔也不在座
        self.assertTrue(h.step(1))
        self.assertIn("没有可通知的爪牙", h.teller_text())
        h.run_until_done(1)
        self.assertIn("没有可通知的恶魔", h.teller_text())

    def test_marionette_not_counted_as_minion(self) -> None:
        """提线木偶不写进爪牙名单，但恶魔仍被告知提线木偶是谁。"""
        h = EvilInfoHarness()
        board = standard_board()
        board[9] = MARIONETTE
        h.set_board(board)
        h.marionette = {9}
        h.run_until_done(1)
        demon_msgs = [t for s, t in h.player_messages() if s == h.seat_of(DEMON)]
        self.assertTrue(demon_msgs)
        self.assertNotIn("座位9", "\n".join(demon_msgs))
        self.assertIn("marionette", h.teller_notes)


class FirstNightEvilInfoManualWakeTests(unittest.TestCase):
    """手动唤醒补发（2026-12-23 缺陷）：整夜不点【唤醒下一个】时互认也要真的发出去。

    玩家反馈「邪恶互认没有通知」，且自定义剧本里必现：自定义角色（301..500）没有内置
    夜序，按文档由说书人从魔典【手动唤醒】，而首夜固定信息原来只挂在自动链上，
    于是爪牙 / 恶魔互认一条都不会发。这里把内置剧本与自定义剧本两种场景都锁住。
    """

    CUSTOM_DEMON = 301
    CUSTOM_MINION = 302

    def custom_board(self) -> dict[int, int]:
        """自定义剧本：自定义恶魔 + 自定义爪牙 + 内置镇民 / 外来者。"""
        board = {
            2: WASHERWOMAN,
            3: 3,
            4: self.CUSTOM_DEMON,
            5: self.CUSTOM_MINION,
            6: DRUNK,
            7: 4,
        }
        return board

    def prepare_custom(self, h: EvilInfoHarness) -> None:
        h.set_board(self.custom_board())
        h.scope["g_roleTeam"].set(self.CUSTOM_DEMON, 3)
        h.scope["g_roleTeam"].set(self.CUSTOM_MINION, 2)

    def test_builtin_script_manual_wake_sends_recognition(self) -> None:
        h = EvilInfoHarness()
        h.set_board(standard_board())
        self.assertTrue(h.manual_wake(), "内置剧本整夜手动唤醒时，首夜互认要补发")
        poisoner_seat = h.seat_of(POISONER)
        demon_seat = h.seat_of(DEMON)
        poisoner_msgs = [t for s, t in h.player_messages() if s == poisoner_seat]
        demon_msgs = [t for s, t in h.player_messages() if s == demon_seat]
        self.assertTrue(poisoner_msgs, "爪牙应当收到互认私聊")
        self.assertIn(f"座位{demon_seat}是恶魔", poisoner_msgs[0])
        self.assertTrue(demon_msgs, "恶魔应当收到互认私聊")
        self.assertIn(f"座位{poisoner_seat}", "\n".join(demon_msgs))
        self.assertIn("已补发爪牙信息", h.teller_text())
        self.assertIn("已补发恶魔信息", h.teller_text())

    def test_custom_script_manual_wake_sends_recognition(self) -> None:
        """根因回归：自定义剧本 / 自定义角色整夜手动唤醒，互认不得漏发。"""
        h = EvilInfoHarness()
        self.prepare_custom(h)
        self.assertTrue(h.manual_wake(), "自定义剧本整夜手动唤醒时，首夜互认要补发")
        demon_seat = h.seat_of(self.CUSTOM_DEMON)
        minion_seat = h.seat_of(self.CUSTOM_MINION)
        minion_msgs = [t for s, t in h.player_messages() if s == minion_seat]
        demon_msgs = [t for s, t in h.player_messages() if s == demon_seat]
        self.assertTrue(minion_msgs, "自定义爪牙应当收到互认私聊")
        self.assertIn(f"座位{demon_seat}是恶魔", minion_msgs[0])
        self.assertIn("本局没有其他爪牙", minion_msgs[0])
        self.assertTrue(demon_msgs, "自定义恶魔应当收到互认私聊")
        self.assertIn(f"座位{minion_seat}", "\n".join(demon_msgs))
        self.assertTrue(h.scope["g_evilMinionSent"])
        self.assertTrue(h.scope["g_evilDemonSent"])

    def test_manual_topup_is_idempotent(self) -> None:
        h = EvilInfoHarness()
        self.prepare_custom(h)
        h.manual_wake()
        sent = len(h.player_info)
        notes = len(h.teller_notes)
        self.assertFalse(h.manual_wake(), "已经补发过就不该再动")
        self.assertEqual(len(h.player_info), sent, "不得重复私聊玩家")
        self.assertEqual(len(h.teller_notes), notes, "不得重复写说书人回执")

    def test_manual_topup_defers_to_earlier_custom_role(self) -> None:
        """插在首夜更早位次的自定义角色没行动之前，补发要让位。"""
        h = EvilInfoHarness()
        board = self.custom_board()
        board[10] = 305
        h.set_board(board)
        h.scope["g_roleTeam"].set(self.CUSTOM_DEMON, 3)
        h.scope["g_roleTeam"].set(self.CUSTOM_MINION, 2)
        h.scope["g_cOrdFirstKey"].set(305, 630)
        h.scope["g_noAllFirst"].set(305, 6)
        self.assertFalse(h.manual_wake(), "更早的自定义角色还没唤醒，互认先让位")
        self.assertFalse(h.player_messages())
        h.mark_woken(10)
        self.assertTrue(h.manual_wake(), "让位角色行动完后照常补发")
        self.assertTrue(h.player_messages())

    def test_manual_topup_skips_graduation_board(self) -> None:
        """毕业考试（18）保持全手动：手动唤醒只建私聊，不自动补发互认。"""
        h = EvilInfoHarness()
        h.set_board(standard_board())
        h.manual_wake_only = True
        self.assertFalse(h.manual_wake())
        self.assertFalse(h.player_messages())
        self.assertFalse(h.teller_notes)

    def test_manual_topup_skips_second_night(self) -> None:
        h = EvilInfoHarness()
        h.set_board(standard_board())
        self.assertFalse(h.manual_wake(2), "第二个夜晚不再走首夜固定信息")
        self.assertFalse(h.player_messages())

    def test_auto_then_manual_does_not_duplicate(self) -> None:
        """自动链已经发过爪牙信息后，手动唤醒不得再发一遍。"""
        h = EvilInfoHarness()
        h.set_board(standard_board())
        self.assertTrue(h.step(1))
        sent = len(h.player_info)
        self.assertTrue(h.scope["g_evilMinionSent"])
        self.assertFalse(h.manual_wake(), "自动链开始后交给自动链，手动不再越位补发")
        self.assertEqual(len(h.player_info), sent)


class FirstNightEvilInfoWiringTests(unittest.TestCase):
    """接线守卫：阶段判断与一局一次标记必须都在正确的位置上。"""

    def test_step_no_longer_uses_strict_night_one(self) -> None:
        body = function_body("BOTC_AutoWakeEvilStep")
        self.assertNotIn("g_nightNum != 1", body)
        self.assertIn("g_evilInfoDone", body)
        self.assertIn("g_started", body)
        self.assertIn("g_nightNum > 1", body)

    def test_done_flag_is_reset_per_game_and_kept_across_restart(self) -> None:
        self.assertIn("g_evilInfoDone = false", function_body("BOTC_GrimInitData"))
        self.assertIn("g_evilInfoDone = false", function_body("BOTC_ResetGameVars"))
        reset = function_body("BOTC_AutoWakeReset")
        self.assertIn("g_evilStep = 0", reset)
        self.assertNotIn("g_evilInfoDone || g_evilStep <= 0", reset)

    def test_empty_side_receipts_exist(self) -> None:
        self.assertIn("没有可通知的爪牙", function_body("BOTC_SendFirstNightMinionInfo"))
        self.assertIn("没有可通知的恶魔", function_body("BOTC_SendFirstNightDemonInfo"))

    def test_manual_wake_entry_runs_topup(self) -> None:
        """【手动唤醒】入口必须真的调用补发，否则整夜手动时互认又会漏发。"""
        body = function_body("BOTC_WakeManualAt")
        self.assertIn("BOTC_EvilInfoManualTopUp()", body)

    def test_topup_keeps_guards(self) -> None:
        body = function_body("BOTC_EvilInfoManualTopUp")
        self.assertIn("BOTC_BoardManualWakeOnly()", body)
        self.assertIn("g_evilInfoDone", body)
        self.assertIn("BOTC_FirstNightInfoHasEarlierWake(11)", body)
        self.assertIn("BOTC_FirstNightInfoHasEarlierWake(17)", body)

    def test_send_helpers_keep_poppy_legion_lm_branches(self) -> None:
        minion = function_body("BOTC_EvilMinionInfoSend")
        demon = function_body("BOTC_EvilDemonInfoSend")
        for body in (minion, demon):
            self.assertIn("BOTC_PoppyActive()", body)
            self.assertIn("BOTC_LegionOn()", body)
            self.assertIn("BOTC_LmHasDemon()", body)
        self.assertIn("BOTC_SendFirstNightMinionInfo()", minion)
        self.assertIn("BOTC_SendFirstNightDemonInfo()", demon)
        self.assertIn("BOTC_ActorRecognize()", demon)

    def test_auto_chain_uses_shared_send_helpers(self) -> None:
        body = function_body("BOTC_AutoWakeEvilStep")
        self.assertIn("BOTC_EvilMinionInfoSend()", body)
        self.assertIn("BOTC_EvilDemonInfoSend()", body)

    def test_split_flags_reset_per_game(self) -> None:
        for name in ("BOTC_GrimInitData", "BOTC_ResetGameVars"):
            body = function_body(name)
            self.assertIn("g_evilMinionSent = false", body)
            self.assertIn("g_evilDemonSent = false", body)


if __name__ == "__main__":
    unittest.main()
