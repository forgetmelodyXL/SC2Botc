"""哲学家借疯子：首夜与每夜完整链路（2026-12-27）。

用户口径：
  · 哲学家（56）借到疯子（38）能力后，就是「实际发动疯子能力的座位」之一：
    首夜要说书人唤醒、依次询问假疯子 → 假爪牙（上限与真疯子一致）→ 假提线木偶，
    假爪牙座位按座位写进 g_lunMin，信息只发给本人（175 开时按座位分别同步给真爪牙）。
  · 每个实际发动疯子能力的座位各自独立一整套：真疯子有自己的一套，哲学家 / 食人族借来的
    也各有一套，互不占用、互不覆盖；入口、BOTC_LunBiasScan、BOTC_LunBiasAnySeat、
    首夜第 15 / 19 位都不得拿「本局有没有真疯子」当别人的闸门。
  · 恶魔得知「获得疯子能力的玩家的座位 + 他是疯子」，文案只写「疯子」，不出现「哲学家」/ 56；
    真疯子被哲学家醉酒时恶魔仍收不到真疯子的座位与目标，但哲学家的身份与每晚目标照发；
    恶魔永远不收哲学家的假爪牙信息。
  · 「不在场身份」面板（BOTC_BluffSendToAllLunatics）真疯子与哲学家都能各自收到一份。
  · 175 关闭时假爪牙信息只发本人；军团支线与正常链共用同一份文案与同一套座位口径。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
弹窗 / 私聊 / 座位状态都走真实调用链，只有叶子查询（阵营、身份、聊天投递）用替身。
"""

from __future__ import annotations

import sys
import unittest
from functools import lru_cache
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

TELLER = 1
ROLE_MAX = 1000

PHILOSOPHER = 56
LUNATIC = 38
CANNIBAL = 74
HERMIT = 174
MARIONETTE = 93
POISONER = 17
DEMON = 21
LEGION = 94
TYPHON = 111
MAGICIAN = 136

TOK_LUNATIC = 49       # 是疯子
TOK_PHILO = 70         # 是哲学家
TOK_CANNIBAL = 97      # 是食人族

# 用例里用到的角色 → 阵营（与脚本 g_roleTeam 同口径）
TEAM_OF = {
    0: 0, 18: 0, 56: 0, 118: 0,
    14: 1, 38: 1, 174: 1,
    17: 2, 93: 2, 112: 2,
    21: 3, 94: 3, 111: 3, 134: 3,
    74: 1,
}

_CLEAN: str | None = None
_SOURCE: str | None = None


def load_script() -> str:
    global _SOURCE
    if _SOURCE is None:
        _SOURCE = SCRIPT.read_text(encoding="utf-8-sig")
    return _SOURCE


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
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


@lru_cache(maxsize=None)
def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(load_script()[start:end])


@lru_cache(maxsize=None)
def function_params(name: str) -> list[str]:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        signature = clean[match.start():match.end()]
        inner = signature[signature.index("(") + 1:signature.rindex(")")]
        return [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
    raise AssertionError(f"脚本里找不到函数 {name}()")


REAL_FUNCS = (
    "BOTC_IsLunatic",
    "BOTC_LunaticRealSeat",
    "BOTC_RealLunaticSeat",
    "BOTC_LunHermitDemonSeat",
    "BOTC_LunCogSeatOk",
    "BOTC_LunBiasSeatOk",
    "BOTC_LunBiasAnySeat",
    "BOTC_LunBiasActSeat",
    "BOTC_LunBiasScan",
    "BOTC_LunBiasFakeNext",
    "BOTC_LunBiasFakeDone",
    "BOTC_LunBiasMarionetteNext",
    "BOTC_LunBiasSkipRest",
    "BOTC_LunFakeSeatClean",
    "BOTC_LunaticFakeAsk",
    "BOTC_LunaticMinionAsk",
    "BOTC_LunaticMarionetteAsk",
    "BOTC_LunInfoClean",
    "BOTC_LunInfoAdd",
    "BOTC_LunInfoSeatSend",
    "BOTC_LunInfoAddFake",
    "BOTC_LunInfoShareText",
    "BOTC_LunInfoMinionSeat",
    "BOTC_LunInfoShareToMinions",
    "BOTC_LunIdentityToMinions",
    "BOTC_LunaticInfo",
    "BOTC_NotifyDemonsLunatic",
    "BOTC_PmInfoDemons",
    "BOTC_LunInfoDemonsExcept",
    "BOTC_SendFirstNightMarionetteInfo",
    "BOTC_LunaticMinionMax",
    "BOTC_LunaticActingSeat",
    "BOTC_LunaticPickNotify",
    "BOTC_LegionLunatic",
    "BOTC_LunBiasPedantNext",
    "BOTC_LunBiasPedantStart",
    "BOTC_LunBiasKingNext",
    "BOTC_LunBiasKingStart",
    "BOTC_BluffSendToAllLunatics",
)


class ChainHarness:
    """把「疯子假身份整条链」接进 galaxy_lite，真疯子 / 哲学家 / 食人族共用同一套函数。"""

    def __init__(self) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_cannLun": Array(14, "g_cannLun"),
            "g_seatFirstNight": Array(14, "g_seatFirstNight"),
            "g_legacyOn": Array(ROLE_MAX + 1, "g_legacyOn"),
            "g_lunMin": Array(56, "g_lunMin"),
            "g_lunFake": Array(14, "g_lunFake"),
            "g_lunFakeKillNight": Array(14, "g_lunFakeKillNight"),
            "g_lunBiasSeat": Array(14, "g_lunBiasSeat"),
            "g_lunBiasFakeIdx": 0,
            "g_lunBiasMiIdx": 0,
            "g_lunBiasPdIdx": 0,
            "g_lunBiasKgIdx": 0,
            "g_pedantKnown": Array(14, "g_pedantKnown"),
            "g_lunInfoLine": Array(8, "g_lunInfoLine"),
            "g_lunInfoN": 0,
            "g_lunInfoTo": 0,
            "g_lunIdentityToMinions": False,
            "g_lunaticIdentitySent": False,
            "g_autoWoke": Array(14, "g_autoWoke"),
            "g_testWoke": Array(14, "g_testWoke"),
            "g_bluffPick": Array(4, "g_bluffPick"),
            "g_boardNo": 1,
        }

        self.roles: dict[int, int] = {}         # 真值行（说书人魔典真身）
        self.shown: dict[int, int] = {}         # 魔典认知卡
        self.impaired: set[int] = set()         # 中毒 / 醉酒
        self.dead: set[int] = set()
        self.board_roles: set[int] = set()      # 剧本角色池（BOTC_RoleOnBoard）
        self.pedant_in_play = False
        self.popups: list[tuple[int, int]] = []
        self.messages: list[tuple[int, str, str]] = []   # (座位, 文案, 通道)
        self.teller: list[str] = []
        self.picks: list[tuple[str, int, bool]] = []
        self.bluffs: list[int] = []

        self.funcs: dict = {}
        for name in REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self.funcs["BOTC_SeatTrueRole"] = lambda q: self.roles.get(q, -1) if 1 <= q <= 13 else -1
        self.funcs["BOTC_SeatDead"] = lambda q: q in self.dead
        self.funcs["BOTC_SeatImpaired"] = lambda q: q in self.impaired
        self.funcs["BOTC_IsMarionette"] = lambda q: self.roles.get(q) == MARIONETTE
        self.funcs["BOTC_PedantInPlay"] = lambda: self.pedant_in_play
        self.funcs["BOTC_SeatOfRole"] = self.seat_of_role
        self.funcs["BOTC_NightOrderOf"] = lambda q: 20
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_MAX
        self.funcs["BOTC_RoleTeam"] = lambda r: TEAM_OF.get(r, -1)
        self.funcs["BOTC_RoleOnBoard"] = lambda r: r in self.board_roles
        self.funcs["BOTC_ManInfoOpenSeats"] = self.open_seats
        self.funcs["BOTC_InfoSeat"] = lambda seat, body: self.messages.append((seat, body, "info"))
        self.funcs["BOTC_InfoSend"] = lambda seat, body, tag: self.messages.append((seat, body, tag))
        self.funcs["BOTC_PmStore"] = lambda p, s: self.teller.append(s)
        self.funcs["BOTC_Notice"] = lambda p, s: self.teller.append(s)
        self.funcs["BOTC_NoticeBox"] = lambda p, s: self.teller.append(s)
        self.funcs["BOTC_NameStr"] = lambda q: f"座位{q}"
        self.funcs["IntToString"] = lambda n: str(n)
        self.funcs["StringLength"] = lambda s: len(str(s).encode("utf-8"))
        self.funcs["StringSub"] = self.string_sub
        self.funcs["BOTC_SendMarionetteToDemons"] = lambda: None
        self.funcs["BOTC_LunPickQueue"] = self.pick_queue
        self.funcs["BOTC_BluffPickReady"] = lambda: True
        self.funcs["BOTC_BluffGiveTo"] = self.bluff_give_to

    # ── 真实函数接线 ────────────────────────────────────────────
    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            # 形参绑到本次调用的局部帧：嵌套调用里的同名形参（例如 BOTC_IsLunatic 的 q）
            # 不会覆盖外层函数的 q，否则「选择了座位 N」会被串成别的座位号。
            return run_function_body(
                body, self.scope, self.funcs, params=params, args=args
            )

        return wrapper

    # ── 替身 ──────────────────────────────────────────────────
    def string_sub(self, s, start, end):
        raw = str(s).encode("utf-8")
        return raw[max(0, start - 1):end].decode("utf-8", "ignore")

    def seat_of_role(self, role):
        for q in sorted(self.roles):
            if self.roles[q] == role:
                return q
        return 0

    def open_seats(self, seat, title, kind):
        self.popups.append((seat, kind))

    def pick_queue(self, body, lu, cann):
        self.picks.append((str(body), int(lu), bool(cann)))

    def bluff_give_to(self, q, r1, r2, r3):
        self.bluffs.append(q)

    # ── 布景 ──────────────────────────────────────────────────
    def seat(self, q: int, role: int, tokens: tuple[int, ...] = (),
             shown: int | None = None) -> "ChainHarness":
        self.roles[q] = role
        self.scope["g_seatOn"].set(q, True)
        self.scope["g_mark"].set((TELLER * 14) + q, (role if shown is None else shown) + 1)
        for tok in tokens:
            self.scope["g_tokOn"].set(((TELLER * 14) + q) * 256 + tok, True)
        return self

    def philo_lunatic(self, q: int, believes: int = DEMON,
                      first_night: int = 1) -> "ChainHarness":
        """哲学家借到疯子能力：真值行是「他以为的那只恶魔」+ 是哲学家 / 是疯子两枚 token。

        first_night = 拿到这份能力的夜号（`BOTC_PhiloBelieve()` 记在 `g_seatFirstNight`）：
        只有第 1 夜就拿到的哲学家才参与首夜的假爪牙 / 不在场身份 / 假提线木偶。
        """
        self.seat(q, believes, tokens=(TOK_PHILO, TOK_LUNATIC), shown=believes)
        self.scope["g_seatFirstNight"].set(q, first_night)
        return self

    def cannibal_lunatic(self, q: int, believes: int = DEMON) -> "ChainHarness":
        """食人族吃到疯子：真身仍是食人族，认知状态 g_cannLun 打开（首夜不可能有，不参与首夜三件套）。"""
        self.seat(q, CANNIBAL, tokens=(TOK_CANNIBAL,), shown=believes)
        self.scope["g_cannLun"].set(q, True)
        return self

    def helper(self, on: bool) -> "ChainHarness":
        self.scope["g_legacyOn"].set(175, on)
        return self

    def board(self, *roles: int) -> "ChainHarness":
        for role in roles:
            self.board_roles.add(role)
        return self

    # ── 调用 ──────────────────────────────────────────────────
    def call(self, name: str):
        return self.funcs[name]()

    def call1(self, name: str, arg):
        return self.funcs[name](arg)

    def call2(self, name: str, a, b):
        return self.funcs[name](a, b)

    def seat_messages(self, seat: int) -> list[str]:
        return [text for target, text, _ in self.messages if target == seat]

    def seat_channels(self, seat: int) -> list[str]:
        return [tag for target, _, tag in self.messages if target == seat]

    def popup_seats(self, kind: int | None = None) -> list[int]:
        return [seat for seat, k in self.popups if kind is None or k == kind]


class PhilosopherEntryTests(unittest.TestCase):
    """只有哲学家借到疯子能力时，首夜那一步必须真的走起来。"""

    def build(self, helper: bool = False) -> ChainHarness:
        h = ChainHarness()
        h.philo_lunatic(7)
        h.seat(9, DEMON)                       # 真恶魔
        h.seat(6, POISONER)                    # 真爪牙
        h.seat(11, MARIONETTE)                 # 提线木偶
        h.board(LUNATIC, PHILOSOPHER, MARIONETTE)
        h.helper(helper)
        return h

    def test_philosopher_counts_as_a_bias_seat(self) -> None:
        h = self.build()
        self.assertFalse(h.call1("BOTC_LunaticRealSeat", 7))   # 借来的不是真疯子
        self.assertTrue(h.call1("BOTC_LunBiasSeatOk", 7))
        self.assertTrue(h.call1("BOTC_LunCogSeatOk", 7))
        self.assertTrue(h.call("BOTC_LunBiasAnySeat"))
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        self.assertTrue(h.scope["g_lunBiasSeat"].get(7))

    def test_first_night_entry_opens_the_fake_lunatic_popup(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(7, 23)])
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 7))
        self.assertEqual(h.popups[-1], (7, 0))

    def test_full_chain_writes_fake_minions_per_seat(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.scope["g_lunFake"].set(7, 8)
        h.scope["g_lunMin"].set(7 * 4, 6)
        h.funcs["BOTC_LunInfoAddFake"](7, "座位6,座位10 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(h.scope["g_lunFake"].get(7), 8)
        self.assertEqual(h.scope["g_lunMin"].get(7 * 4), 6)
        # 175 关闭：假爪牙信息只有哲学家本人收到；爪牙 / 提线木偶一条都没有，
        # 恶魔只收正常夜序里那条「谁是疯子」，不收任何假爪牙座位。
        self.assertEqual(h.seat_messages(7), ["【信息】你得知座位6,座位10 是爪牙。"])
        for seat in (6, 11):
            self.assertEqual(h.seat_messages(seat), [], seat)
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位7是疯子。"])
        for text in h.seat_messages(9):
            self.assertNotIn("爪牙", text)

    def test_borrowed_lunatic_uses_the_tagged_channel(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](7, "座位6 是爪牙")
        self.assertEqual(h.seat_channels(7), ["疯子信息"])

    def test_fake_marionette_is_asked_for_the_philosopher(self) -> None:
        h = self.build()
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popup_seats(15), [7])
        h.funcs["BOTC_LunInfoAddFake"](7, "座位11是提线木偶")
        self.assertIn("【信息】你得知座位11是提线木偶。", h.seat_messages(7))

    def test_no_seat_costs_no_silent_click(self) -> None:
        h = ChainHarness()
        h.seat(9, DEMON)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [])
        self.assertTrue(any("没有任何需要发假身份的座位" in line for line in h.teller))


class HelperTurnOnTests(unittest.TestCase):
    """175 开启：按座位分别同步给真爪牙，恶魔永不收假爪牙。"""

    def build(self) -> ChainHarness:
        h = ChainHarness()
        h.philo_lunatic(7)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.seat(11, MARIONETTE)
        h.helper(True)
        return h

    def test_minions_learn_the_philosopher_seat_as_the_lunatic(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.seat_messages(6), ["【信息】你得知座位7是疯子。"])
        self.assertNotIn("哲学家", h.seat_messages(6)[0])

    def test_philosopher_does_not_receive_his_own_identity_line(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.seat_messages(7), [])

    def test_fake_minions_are_forwarded_to_real_minions_only(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](7, "座位6,座位10 是爪牙")
        self.assertEqual(
            h.seat_messages(6),
            ["【信息】你得知座位7是疯子。", "【信息】疯子得知「座位6,座位10 是爪牙」。"],
        )
        self.assertEqual(h.seat_messages(9), [])       # 恶魔不收假爪牙
        self.assertEqual(h.seat_messages(11), [])      # 提线木偶不算爪牙

    def test_identity_is_sent_once_per_game(self) -> None:
        h = self.build()
        h.call("BOTC_LunIdentityToMinions")
        h.call("BOTC_LunIdentityToMinions")
        self.assertEqual(len(h.seat_messages(6)), 1)
        self.assertTrue(h.scope["g_lunIdentityToMinions"])


class RealPlusPhilosopherTests(unittest.TestCase):
    """真疯子 + 哲学家同场：两人各一套，互不覆盖；爪牙收到两份身份。

    注意：哲学家选的就是「疯子」，所以 `BOTC_PhiloDrunkTargetFor()` 会把这个角色的真正持有者
    （真疯子）判成醉酒，`BOTC_PhiloDrunkSync()` 会给他打上「醉酒（哲学家）」90 —— 这是本场景的默认状态。
    """

    def build(self, real_clear: bool = False) -> ChainHarness:
        h = ChainHarness()
        h.seat(4, LUNATIC)                     # 真疯子
        h.philo_lunatic(7)                     # 哲学家借来的疯子
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.seat(11, MARIONETTE)
        h.helper(True)
        if not real_clear:
            # 哲学家借到疯子 ⇒ 真疯子被醉酒（说书人手动接管醉酒 / 哲学家中毒这两种边界才会是醒的）
            h.impaired.add(4)
        return h

    def test_scan_marks_both_seats(self) -> None:
        h = self.build()
        self.assertEqual(h.call("BOTC_LunBiasScan"), 2)
        self.assertTrue(h.scope["g_lunBiasSeat"].get(4))
        self.assertTrue(h.scope["g_lunBiasSeat"].get(7))

    def test_both_seats_get_their_own_popups(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(4, 23)])
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 4))
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(h.popups[-1], (7, 23))
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 7))
        self.assertEqual(h.popup_seats(), [4, 4, 7, 7])

    def test_fake_minion_records_do_not_cross(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.scope["g_lunMin"].set(4 * 4, 6)
        h.scope["g_lunMin"].set(7 * 4, 10)
        self.assertEqual(h.scope["g_lunMin"].get(4 * 4), 6)
        self.assertEqual(h.scope["g_lunMin"].get(7 * 4), 10)

    def test_minions_receive_two_identity_lines(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(
            h.seat_messages(6),
            ["【信息】你得知座位4是疯子。", "【信息】你得知座位7是疯子。"],
        )

    def test_messages_do_not_mix(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位6 是爪牙")
        h.funcs["BOTC_LunInfoAddFake"](7, "座位10 是爪牙")
        self.assertEqual(h.seat_messages(4), ["【信息】你得知座位6 是爪牙。"])
        self.assertEqual(h.seat_messages(7), ["【信息】你得知座位10 是爪牙。"])
        self.assertEqual(
            h.seat_messages(6),
            [
                "【信息】你得知座位4是疯子。",
                "【信息】你得知座位7是疯子。",
                "【信息】疯子得知「座位6 是爪牙」。",
                "【信息】疯子得知「座位10 是爪牙」。",
            ],
        )
        self.assertEqual(h.seat_messages(9), [])

    def test_same_board_with_drunk_real_lunatic_sends_only_one_line(self) -> None:
        """同场且真疯子被醉酒（哲学家借疯子的默认后果）→ 恶魔只收到哲学家那一条。"""
        h = self.build()
        # 因果链：哲学家身上的「是疯子」49 代表他选的角色就是疯子 → 真实链路里
        # BOTC_PhiloDrunkTargetFor() 指向这个角色的真正持有者（真疯子座位 4）→
        # BOTC_PhiloDrunkSync() 给他打「醉酒（哲学家）」90。
        self.assertTrue(h.scope["g_tokOn"].get(((TELLER * 14) + 7) * 256 + TOK_LUNATIC))
        self.assertTrue(h.call1("BOTC_SeatImpaired", 4))
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位7是疯子。"])
        line = h.seat_messages(9)[0]
        self.assertNotIn("座位4", line)                # 醉酒的真疯子不报座位号
        self.assertNotIn("哲学家", line)               # 文案只写「疯子」
        self.assertNotIn("56", line)

    def test_demon_notice_is_sent_once(self) -> None:
        h = self.build()
        h.call("BOTC_NotifyDemonsLunatic")
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位7是疯子。"])

    def test_both_lines_only_when_the_real_lunatic_is_not_drunk(self) -> None:
        """真疯子没被醉酒（说书人手动接管醉酒 / 哲学家中毒）时两条都发，顺序按座位。"""
        h = self.build(real_clear=True)
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(
            h.seat_messages(9),
            ["【信息】你得知座位4是疯子。", "【信息】你得知座位7是疯子。"],
        )
        for text in h.seat_messages(9):
            self.assertNotIn("哲学家", text)
            self.assertNotIn("56", text)

    def test_philosopher_never_receives_his_own_notice(self) -> None:
        h = self.build(real_clear=True)
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(7), ["【信息】你得知座位4是疯子。"])

    def test_fake_pedant_and_king_are_asked_per_seat(self) -> None:
        h = self.build()
        h.call("BOTC_LunBiasPedantStart")
        self.assertEqual(h.popups, [(4, 16)])
        h.call("BOTC_LunBiasPedantNext")
        self.assertEqual(h.popups, [(4, 16), (7, 16)])
        h.call("BOTC_LunBiasKingStart")
        self.assertEqual(h.popup_seats(21), [4])
        h.call("BOTC_LunBiasKingNext")
        self.assertEqual(h.popup_seats(21), [4, 7])


class HermitCogTests(unittest.TestCase):
    """同一套座位口径不能把「以为自己是恶魔」的隐士挤掉，也不能当成疯子去通知恶魔。"""

    def build(self) -> ChainHarness:
        h = ChainHarness()
        h.seat(5, HERMIT, shown=DEMON)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        return h

    def test_hermit_still_gets_his_own_set(self) -> None:
        h = self.build()
        self.assertTrue(h.call1("BOTC_LunHermitDemonSeat", 5))
        self.assertTrue(h.call1("BOTC_LunBiasSeatOk", 5))
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(5, 23)])

    def test_hermit_is_not_announced_as_a_lunatic(self) -> None:
        h = self.build()
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), [])
        self.assertFalse(h.scope["g_lunaticIdentitySent"])


class CannibalBorrowTests(unittest.TestCase):
    """食人族吃到疯子：首夜三件套不执行，夜间疯子行动与目标私聊照旧。"""

    def build(self, helper: bool = False) -> ChainHarness:
        h = ChainHarness()
        h.cannibal_lunatic(8)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.board(LUNATIC, PHILOSOPHER, MARIONETTE)
        h.helper(helper)
        return h

    def test_cannibal_is_not_a_first_night_seat(self) -> None:
        h = self.build()
        self.assertTrue(h.call1("BOTC_IsLunatic", 8))
        self.assertFalse(h.call1("BOTC_LunBiasSeatOk", 8))
        self.assertFalse(h.call1("BOTC_LunCogSeatOk", 8))
        self.assertFalse(h.call("BOTC_LunBiasAnySeat"))
        self.assertEqual(h.call("BOTC_LunBiasScan"), 0)
        self.assertEqual(h.call("BOTC_LunBiasActSeat"), 0)

    def test_no_first_night_panels(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popups, [])
        self.assertFalse(h.call1("BOTC_LunaticFakeAsk", 8))
        self.assertFalse(h.call1("BOTC_LunaticMinionAsk", 8))
        self.assertFalse(h.call1("BOTC_LunaticMarionetteAsk", 8))

    def test_no_fake_minion_info_even_when_called(self) -> None:
        h = self.build(helper=True)
        h.funcs["BOTC_LunInfoAddFake"](8, "座位6 是爪牙")
        self.assertEqual(h.seat_messages(8), [])
        self.assertEqual(h.seat_messages(6), [])

    def test_no_first_night_identity_line_to_demon_or_minions(self) -> None:
        h = self.build(helper=True)
        h.call("BOTC_NotifyDemonsLunatic")
        h.call("BOTC_LunIdentityToMinions")
        self.assertEqual(h.seat_messages(9), [])
        self.assertEqual(h.seat_messages(6), [])
        self.assertFalse(h.scope["g_lunaticIdentitySent"])
        self.assertFalse(h.scope["g_lunIdentityToMinions"])

    def test_no_bluffs(self) -> None:
        h = self.build()
        h.call("BOTC_BluffSendToAllLunatics")
        self.assertEqual(h.bluffs, [])

    def test_no_fake_pedant_or_king(self) -> None:
        h = self.build()
        h.call("BOTC_LunBiasPedantStart")
        h.call("BOTC_LunBiasKingStart")
        self.assertEqual(h.popups, [])

    def test_nightly_target_is_still_reported_to_the_demon(self) -> None:
        h = self.build()
        h.call1("BOTC_LunaticPickNotify", 10)
        self.assertEqual([lu for _, lu, _ in h.picks], [8])
        self.assertEqual([body for body, _, _ in h.picks], ["座位10"])


class PhilosopherFirstNightOnlyTests(unittest.TestCase):
    """首夜三件套只给「首个夜晚就拿到疯子能力」的哲学家。"""

    def build(self, first_night: int) -> ChainHarness:
        h = ChainHarness()
        h.philo_lunatic(7, first_night=first_night)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.board(LUNATIC, PHILOSOPHER, MARIONETTE)
        h.helper(True)
        return h

    def test_first_night_philosopher_runs_the_chain(self) -> None:
        h = self.build(1)
        self.assertTrue(h.call1("BOTC_LunBiasSeatOk", 7))
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(7, 23)])
        h.funcs["BOTC_LunInfoAddFake"](7, "座位6 是爪牙")
        self.assertEqual(h.seat_messages(7), ["【信息】你得知座位6 是爪牙。"])
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popup_seats(15), [7])
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位7是疯子。"])

    def test_first_night_philosopher_gets_fake_pedant_and_king(self) -> None:
        h = self.build(1)
        h.call("BOTC_LunBiasPedantStart")
        self.assertEqual(h.popups, [(7, 16)])
        h.call("BOTC_LunBiasPedantStart")
        self.assertEqual(h.popups, [(7, 16)], "书生按座位只问一次")
        h.call("BOTC_LunBiasKingStart")
        self.assertEqual(h.popups[-1], (7, 21))

    def test_first_night_philosopher_gets_no_bluffs(self) -> None:
        """不在场身份只发给真身份是疯子的玩家（用户 2026-12-27 最后一版口径）。"""
        h = self.build(1)
        h.call("BOTC_BluffSendToAllLunatics")
        self.assertEqual(h.bluffs, [])

    def test_later_night_philosopher_runs_nothing(self) -> None:
        h = self.build(2)
        self.assertTrue(h.call1("BOTC_IsLunatic", 7))
        self.assertFalse(h.call1("BOTC_LunBiasSeatOk", 7))
        self.assertFalse(h.call("BOTC_LunBiasAnySeat"))
        self.assertEqual(h.call("BOTC_LunBiasActSeat"), 0)
        h.call("BOTC_LunaticInfo")
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popups, [])
        h.funcs["BOTC_LunInfoAddFake"](7, "座位6 是爪牙")
        self.assertEqual(h.seat_messages(7), [])
        self.assertEqual(h.seat_messages(6), [])
        h.call("BOTC_LunBiasPedantStart")
        h.call("BOTC_LunBiasKingStart")
        self.assertEqual(h.popups, [])
        h.call("BOTC_BluffSendToAllLunatics")
        self.assertEqual(h.bluffs, [])
        h.call("BOTC_NotifyDemonsLunatic")
        h.call("BOTC_LunIdentityToMinions")
        self.assertEqual(h.seat_messages(9), [])
        self.assertFalse(h.scope["g_lunaticIdentitySent"])

    def test_later_night_philosopher_keeps_the_nightly_action(self) -> None:
        h = self.build(2)
        h.call1("BOTC_LunaticPickNotify", 11)
        self.assertEqual([lu for _, lu, _ in h.picks], [7])
        self.assertEqual([body for body, _, _ in h.picks], ["座位11"])


class PhilosopherPlusCannibalTests(unittest.TestCase):
    """哲学家 + 食人族同场：只有哲学家那一条首夜链，食人族不占、不串。"""

    def build(self) -> ChainHarness:
        h = ChainHarness()
        h.philo_lunatic(7)
        h.cannibal_lunatic(8)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.board(LUNATIC, PHILOSOPHER, MARIONETTE)
        h.helper(True)
        return h

    def test_only_the_philosopher_is_scanned(self) -> None:
        h = self.build()
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        self.assertTrue(h.scope["g_lunBiasSeat"].get(7))
        self.assertFalse(h.scope["g_lunBiasSeat"].get(8))
        self.assertEqual(h.call("BOTC_LunBiasActSeat"), 7)

    def test_only_the_philosopher_gets_panels_and_records(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(7, 23)])
        self.assertFalse(h.call1("BOTC_LunaticFakeAsk", 8))
        h.funcs["BOTC_LunInfoAddFake"](8, "座位6 是爪牙")
        self.assertEqual(h.seat_messages(8), [])

    def test_demon_and_minions_only_hear_the_philosopher(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位7是疯子。"])
        self.assertEqual(h.seat_messages(6), ["【信息】你得知座位7是疯子。"])

    def test_bluffs_skip_borrowed_lunatics(self) -> None:
        h = self.build()
        h.call("BOTC_BluffSendToAllLunatics")
        self.assertEqual(h.bluffs, [])


class RealLunaticRegressionTests(unittest.TestCase):
    """真疯子单人场景行为不变。"""

    def build(self) -> ChainHarness:
        h = ChainHarness()
        h.seat(4, LUNATIC)
        h.seat(9, DEMON)
        h.seat(6, POISONER)
        h.seat(11, MARIONETTE)
        return h

    def test_single_real_lunatic_keeps_his_own_set(self) -> None:
        h = self.build()
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(4, 23)])
        h.funcs["BOTC_LunInfoAddFake"](4, "座位6 是爪牙")
        self.assertEqual(h.seat_messages(4), ["【信息】你得知座位6 是爪牙。"])
        self.assertEqual(h.seat_channels(4), ["info"])

    def test_real_lunatic_is_announced_to_the_demon(self) -> None:
        h = self.build()
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), ["【信息】你得知座位4是疯子。"])

    def test_real_lunatic_gets_fake_pedant_and_king(self) -> None:
        h = self.build()
        h.call("BOTC_LunBiasPedantStart")
        h.call("BOTC_LunBiasKingStart")
        self.assertEqual(h.popups, [(4, 16), (4, 21)])

    def test_drunk_real_lunatic_is_not_announced(self) -> None:
        h = self.build()
        h.impaired.add(4)
        h.call("BOTC_NotifyDemonsLunatic")
        self.assertEqual(h.seat_messages(9), [])
        self.assertFalse(h.scope["g_lunaticIdentitySent"])


class BoardIndependenceTests(unittest.TestCase):
    """板 7（自定义）/ 18（毕业考试）与内置板同一口径；假爪牙框数跟剧本走。"""

    def chain_for(self, board_no: int) -> list[tuple[int, int]]:
        h = ChainHarness()
        h.scope["g_boardNo"] = board_no
        h.philo_lunatic(7)
        h.seat(9, DEMON)
        h.board(LUNATIC, PHILOSOPHER, MARIONETTE)
        h.call("BOTC_LunaticInfo")
        return h.popups

    def test_custom_and_graduation_boards_behave_the_same(self) -> None:
        self.assertEqual(self.chain_for(7), [(7, 23)])
        self.assertEqual(self.chain_for(18), [(7, 23)])
        self.assertEqual(self.chain_for(3), [(7, 23)])

    def test_minion_box_limit_matches_the_real_lunatic(self) -> None:
        for roles, expect in (
            ((), 2),
            ((TYPHON,), 3),
            ((MAGICIAN,), 3),
            ((TYPHON, MAGICIAN), 4),
        ):
            h = ChainHarness()
            h.board(*roles)
            self.assertEqual(h.call("BOTC_LunaticMinionMax"), expect, roles)

    def test_philosopher_uses_the_same_limit(self) -> None:
        h = ChainHarness()
        h.philo_lunatic(7)
        h.board(TYPHON)
        h.call("BOTC_LunaticInfo")
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 7))
        self.assertEqual(h.popups[-1], (7, 0))
        self.assertEqual(h.call("BOTC_LunaticMinionMax"), 3)


class NightlyTargetTests(unittest.TestCase):
    """每晚目标：哲学家的目标照发恶魔，真疯子醉酒时仍不发。"""

    def build(self) -> ChainHarness:
        h = ChainHarness()
        h.seat(4, LUNATIC)
        h.philo_lunatic(7)
        h.seat(9, DEMON)
        return h

    def test_philosopher_targets_reach_the_demon_every_night(self) -> None:
        h = self.build()
        h.impaired.add(4)                      # 真疯子醉酒，只有哲学家能动手
        h.call1("BOTC_LunaticPickNotify", 10)
        h.call1("BOTC_LunaticPickNotify", 11)
        self.assertEqual([lu for _, lu, _ in h.picks], [7, 7])
        self.assertEqual([body for body, _, _ in h.picks], ["座位10", "座位11"])
        self.assertTrue(any("疯子选择了座位10" in line for line in h.teller))

    def test_real_lunatic_target_is_silent_when_drunk(self) -> None:
        h = self.build()
        h.impaired.add(4)
        h.impaired.add(7)
        h.call1("BOTC_LunaticPickNotify", 10)
        self.assertEqual(h.picks, [])
        self.assertTrue(any("没有发送给恶魔" in line for line in h.teller))

    def test_sober_real_lunatic_keeps_the_old_behaviour(self) -> None:
        h = self.build()
        h.call1("BOTC_LunaticPickNotify", 10)
        self.assertEqual([lu for _, lu, _ in h.picks], [4])

    def test_pick_text_never_says_philosopher(self) -> None:
        h = self.build()
        h.impaired.add(4)
        h.call1("BOTC_LunaticPickNotify", 10)
        self.assertEqual(h.picks, [("座位10", 7, False)])
        for line in h.teller:
            self.assertNotIn("哲学家选择了", line)


class BluffPanelTests(unittest.TestCase):
    """不在场身份面板：只发真身份是疯子的玩家，借来的疯子一个都不发。"""

    def test_only_the_true_lunatic_receives_bluffs(self) -> None:
        h = ChainHarness()
        h.seat(4, LUNATIC)
        h.philo_lunatic(7)
        h.cannibal_lunatic(8)
        h.seat(9, DEMON)
        h.call("BOTC_BluffSendToAllLunatics")
        self.assertEqual(h.bluffs, [4])


class LegionPathTests(unittest.TestCase):
    """军团支线：与正常链共用同一套座位口径与同一份文案。"""

    def test_legion_lunatic_uses_the_acting_seat(self) -> None:
        body = function_body("BOTC_LegionLunatic")
        self.assertIn("BOTC_LunBiasActSeat()", body)
        self.assertNotIn("BOTC_RealLunaticSeat()", body)

    def test_acting_seat_prefers_the_real_lunatic(self) -> None:
        h = ChainHarness()
        h.philo_lunatic(7)
        self.assertEqual(h.call("BOTC_LunBiasActSeat"), 7)
        h.seat(4, LUNATIC)
        self.assertEqual(h.call("BOTC_LunBiasActSeat"), 4)

    def test_legion_branch_shares_the_minion_notice(self) -> None:
        body = function_body("BOTC_AutoWakeEvilStep")
        step = body[body.rindex("if (g_evilStep == 2) {"):]
        step = step[:step.index("if (g_evilStep == 3)")]
        self.assertIn("BOTC_LunBiasActSeat()", step)
        self.assertIn("BOTC_LunIdentityToMinions();", step)
        self.assertLess(
            step.index("BOTC_LunIdentityToMinions();"),
            step.rindex("BOTC_LunaticInfo();"),
        )

    def test_philosopher_believing_legion_enters_the_legion_branch(self) -> None:
        h = ChainHarness()
        h.philo_lunatic(7, believes=LEGION)
        h.seat(9, DEMON)
        self.assertTrue(h.call("BOTC_LegionLunatic"))
        h.philo_lunatic(8, believes=DEMON)
        self.assertTrue(h.call("BOTC_LegionLunatic"))   # 代表座位仍是真疯子优先后第一个借来的


class WiringTests(unittest.TestCase):
    """接线守卫：入口、扫描、通知都落在同一套座位口径上。"""

    def test_cog_gate_delegates_to_the_bias_gate(self) -> None:
        body = function_body("BOTC_LunCogSeatOk")
        self.assertIn("return BOTC_LunBiasSeatOk(seat);", body)

    def test_bias_gate_only_takes_first_night_sources(self) -> None:
        body = function_body("BOTC_LunBiasSeatOk")
        self.assertIn("BOTC_IsLunatic(seat)", body)
        self.assertIn("BOTC_LunaticRealSeat(seat)", body)     # 真疯子：开局就在场
        self.assertIn("if (g_cannLun[seat]) {", body)         # 食人族：首夜拿不到
        self.assertIn("g_seatFirstNight[seat] <= 1", body)    # 借来的：必须首夜拿到
        self.assertIn("BOTC_LunHermitDemonSeat(seat)", body)  # 认知偏差隐士：口径不变

    def test_any_seat_shares_the_gate(self) -> None:
        body = function_body("BOTC_LunBiasAnySeat")
        self.assertIn("BOTC_LunBiasSeatOk(i)", body)
        self.assertNotIn("BOTC_LunHasRealLunatic", body)
        self.assertNotIn("BOTC_LunHermitCogOn", body)

    def test_first_night_step_uses_the_acting_seat(self) -> None:
        body = function_body("BOTC_AutoWakeEvilStep")
        step = body[body.rindex("if (g_evilStep == 2) {"):]
        step = step[:step.index("if (g_evilStep == 3)")]
        self.assertIn("q = BOTC_LunBiasActSeat();", step)
        self.assertNotIn("q = BOTC_RealLunaticSeat();", step)

    def test_marionette_step_uses_the_acting_seat(self) -> None:
        body = function_body("BOTC_SendFirstNightMarionetteInfo")
        self.assertIn("BOTC_LunBiasScan()", body)
        self.assertIn("lu = BOTC_LunBiasActSeat();", body)

    def test_identity_notice_is_per_seat(self) -> None:
        body = function_body("BOTC_NotifyDemonsLunatic")
        self.assertIn("for (lu = 2; lu <= 13; lu += 1) {", body)
        self.assertIn("BOTC_IsLunatic(lu)", body)
        self.assertIn("BOTC_SeatImpaired(lu)", body)
        self.assertIn("BOTC_PmInfoDemons(\"【信息】你得知\" + BOTC_NameStr(lu) + \"是疯子。\")", body)
        self.assertNotIn("BOTC_RealLunaticSeat", body)
        self.assertNotIn("哲学家", body)

    def test_demon_notice_skips_the_borrowed_seat_itself(self) -> None:
        body = function_body("BOTC_NotifyDemonsLunatic")
        self.assertIn("BOTC_LunInfoDemonsExcept(", body)
        helper = function_body("BOTC_LunInfoDemonsExcept")
        self.assertIn("if (i == skip) {", helper)
        self.assertIn("BOTC_RoleTeam(BOTC_SeatTrueRole(i)) != 3", helper)

    def test_minion_step_is_per_seat(self) -> None:
        body = function_body("BOTC_LunIdentityToMinions")
        self.assertIn("for (lu = 2; lu <= 13; lu += 1) {", body)
        self.assertIn("BOTC_LunBiasSeatOk(lu)", body)
        self.assertNotIn("BOTC_RealLunaticSeat", body)

    def test_bluff_panel_uses_every_lunatic_seat(self) -> None:
        body = function_body("BOTC_BluffSendToAllLunatics")
        self.assertIn("BOTC_LunaticRealSeat(q)", body)
        self.assertNotIn("BOTC_IsLunatic(q)", body)

    def test_fake_minion_sender_rechecks_the_seat(self) -> None:
        body = function_body("BOTC_LunInfoAddFake")
        self.assertIn("if (!BOTC_LunCogSeatOk(seat)) {", body)

    def test_fake_pedant_and_king_use_the_per_seat_chain(self) -> None:
        for name in ("BOTC_PedantDealInfo", "BOTC_FakePedantAsk"):
            self.assertIn("BOTC_LunBiasPedantStart();", function_body(name), name)
        for name in ("BOTC_FakeKingAsk", "BOTC_KingAnnounce"):
            self.assertIn("BOTC_LunBiasKingStart();", function_body(name), name)
        for name in ("BOTC_LunBiasPedantNext", "BOTC_LunBiasKingNext"):
            body = function_body(name)
            self.assertIn("BOTC_LunCogSeatOk(i)", body)
            self.assertNotIn("BOTC_RealLunaticSeat", body)

    def test_minion_identity_step_rechecks_the_seat(self) -> None:
        body = function_body("BOTC_LunIdentityToMinions")
        self.assertIn("if (!BOTC_LunBiasSeatOk(lu)) {", body)

    def test_demon_notice_rechecks_the_seat(self) -> None:
        body = function_body("BOTC_NotifyDemonsLunatic")
        self.assertIn("if (!BOTC_LunBiasSeatOk(lu)) {", body)


if __name__ == "__main__":
    unittest.main()
