"""疯子与隐士同场：认知偏差按座位逐个发放（2026-12-23）。

用户口径：
  · 场上同时存在疯子（38）与「以为自己是恶魔」的隐士（174 + 恶魔认知）时，
    两名角色都要被认知为一只恶魔 → 各自发一整套假身份
    （假疯子 / 假爪牙 / 假提线木偶），互不覆盖、不串内容。
  · 单人场景（只有疯子 / 只有隐士）保持原有行为：单人疯子照旧发自己那一套，
    只有隐士（没有真疯子）时首夜不发假爪牙 / 假提线。
  · 判定只看座位状态（真身、魔典认知、阵营），内置剧本与自定义剧本同一口径。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
弹窗 / 私聊 / 状态都走真实调用链，只有叶子查询用替身。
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

TELLER = 1
ROLE_ID_MAX = 1000

LUNATIC = 38
HERMIT = 174
MARIONETTE = 93
DEMON = 21
POISONER = 17
CUSTOM_DEMON = 502

# 用例里用到的角色 → 阵营（与脚本 g_roleTeam 同口径）
TEAM_OF = {
    0: 0, 1: 0, 3: 0,
    14: 1, 38: 1, 118: 0, 174: 1,
    17: 2, 93: 2, 112: 2,
    21: 3, 111: 3, 134: 3, 502: 3,
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_CLEAN: str | None = None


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


def function_body(name: str) -> str:
    start, end = function_span(name)
    return strip_comments(load_script()[start:end])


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
    "BOTC_LunHermitDemonSeat",
    "BOTC_LunHermitCogOn",
    "BOTC_LunBiasAnySeat",
    "BOTC_LunCogSeatOk",
    "BOTC_LunBiasSeatOk",
    "BOTC_LunHasRealLunatic",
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
    "BOTC_LunInfoShareToEvil",
    "BOTC_LunIdentityToMinions",
    "BOTC_LunaticInfo",
    "BOTC_SendFirstNightMarionetteInfo",
)


class BiasHarness:
    """把「认知偏差按座位逐个发放」接进 galaxy_lite。"""

    def __init__(self) -> None:
        self.scope: dict = {
            "g_teller": TELLER,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
            "g_hermitSeat": 0,
            "g_hermitBelieveRole": Array(14, "g_hermitBelieveRole"),
            "g_legacyOn": Array(ROLE_ID_MAX + 1, "g_legacyOn"),
            "g_lunMin": Array(56, "g_lunMin"),
            "g_lunFake": Array(14, "g_lunFake"),
            "g_lunFakeKillNight": Array(14, "g_lunFakeKillNight"),
            "g_lunBiasSeat": Array(14, "g_lunBiasSeat"),
            "g_lunBiasFakeIdx": 0,
            "g_lunBiasMiIdx": 0,
            "g_lunInfoLine": Array(8, "g_lunInfoLine"),
            "g_lunInfoN": 0,
            "g_lunInfoTo": 0,
            "g_lunIdentityToMinions": False,
            "g_autoWoke": Array(14, "g_autoWoke"),
            "g_testWoke": Array(14, "g_testWoke"),
        }
        for i in range(14):
            self.scope["g_hermitBelieveRole"].set(i, -1)

        self.roles: dict[int, int] = {}
        self.cognition: dict[int, int] = {}
        self.tokens: dict[int, set[int]] = {}
        self.dead: set[int] = set()
        self.popups: list[tuple[int, int]] = []
        self.messages: list[tuple[int, str]] = []
        self.teller: list[str] = []
        self.demons_notified = 0
        self.marionette_sent = 0

        self.funcs: dict = {}
        for name in REAL_FUNCS:
            self.funcs[name] = self._real(name)
        self.funcs["BOTC_IsLunatic"] = lambda q: q in self.lunatics()
        self.funcs["BOTC_LunaticRealSeat"] = lambda q: self.roles.get(q) == LUNATIC
        self.funcs["BOTC_RealLunaticSeat"] = self.real_lunatic_seat
        self.funcs["BOTC_SeatTrueRole"] = lambda q: self.true_role(q)
        self.funcs["BOTC_SeatDead"] = lambda q: q in self.dead
        self.funcs["BOTC_IsMarionette"] = lambda q: self.true_role(q) == MARIONETTE
        self.funcs["BOTC_NightOrderOf"] = lambda q: 20
        self.funcs["BOTC_RoleIdValid"] = lambda r: 0 <= r <= ROLE_ID_MAX
        self.funcs["BOTC_RoleTeam"] = lambda r: TEAM_OF.get(r, -1)
        self.funcs["BOTC_RoleOnBoard"] = lambda r: r in self.roles.values()
        self.funcs["BOTC_LunaticMinionMax"] = lambda: 2
        self.funcs["BOTC_ManInfoOpenSeats"] = self.open_seats
        self.funcs["BOTC_InfoSeat"] = lambda seat, body: self.messages.append((seat, body))
        # 借来的疯子走的是带标签通道：同样记进 messages，便于核对收件人。
        self.funcs["BOTC_InfoSend"] = lambda seat, body, tag: self.messages.append((seat, body))
        # Galaxy 的 StringLength / StringSub 按 UTF-8 字节算；这里照字节语义喂给解释器，
        # 用例只核对收件人与座位号，不去美化「疯子得知「…」」的包装结果。
        self.funcs["StringLength"] = lambda s: len(str(s).encode("utf-8"))
        self.funcs["StringSub"] = self.string_sub
        self.funcs["BOTC_PmStore"] = lambda p, s: self.teller.append(s)
        self.funcs["BOTC_NameStr"] = lambda q: f"座位{q}"
        self.funcs["IntToString"] = lambda n: str(n)
        self.funcs["BOTC_NotifyDemonsLunatic"] = self.notify_demons
        self.funcs["BOTC_SendMarionetteToDemons"] = self.send_marionette

    # ── 真实函数接线 ────────────────────────────────────────────
    def _real(self, name: str):
        params = function_params(name)
        body = function_body(name)

        def wrapper(*args):
            for param, value in zip(params, args):
                self.scope[param] = value
            return run_function_body(body, self.scope, self.funcs)

        return wrapper

    # ── 替身 ──────────────────────────────────────────────────
    def string_sub(self, s, start, end):
        """Galaxy 的 StringSub：1 基、按 UTF-8 字节切；切在半个字上时丢掉残字节。"""
        raw = str(s).encode("utf-8")
        return raw[max(0, start - 1):end].decode("utf-8", "ignore")

    def open_seats(self, seat, title, kind):
        self.popups.append((seat, kind))

    def notify_demons(self):
        self.demons_notified = self.demons_notified + 1

    def send_marionette(self):
        self.marionette_sent = self.marionette_sent + 1

    def lunatics(self) -> set[int]:
        return {seat for seat, role in self.roles.items() if role == LUNATIC}

    def real_lunatic_seat(self) -> int:
        for seat in sorted(self.roles):
            if self.roles[seat] == LUNATIC and seat not in self.dead:
                return seat
        for seat in sorted(self.roles):
            if self.roles[seat] == LUNATIC:
                return seat
        return 0

    def true_role(self, q: int) -> int:
        if q < 1 or q > 13:
            return -1
        if self.scope["g_tokOn"].get(((TELLER * 14) + q) * 256 + 179):
            return HERMIT
        if self.scope["g_tokOn"].get(((TELLER * 14) + q) * 256 + 118):
            return 93
        role = self.cognition.get(q, self.roles.get(q, -1))
        return role

    # ── 布景 ──────────────────────────────────────────────────
    def seat(self, q: int, role: int, believes: int | None = None,
             tokens: tuple[int, ...] = ()) -> "BiasHarness":
        self.roles[q] = role
        self.scope["g_seatOn"].set(q, True)
        shown = role if believes is None else believes
        self.scope["g_mark"].set((TELLER * 14) + q, shown + 1)
        for tok in tokens:
            self.scope["g_tokOn"].set(((TELLER * 14) + q) * 256 + tok, True)
        if believes is not None:
            self.scope["g_hermitBelieveRole"].set(q, believes)
        if role == HERMIT:
            self.scope["g_hermitSeat"] = q
        return self

    # ── 调用 ──────────────────────────────────────────────────
    def call(self, name: str):
        return self.funcs[name]()

    def call1(self, name: str, arg):
        return self.funcs[name](arg)

    def seat_messages(self, seat: int) -> list[str]:
        return [text for target, text in self.messages if target == seat]

    def popup_seats(self, kind: int | None = None) -> list[int]:
        return [seat for seat, k in self.popups if kind is None or k == kind]


class TwoSeatsOneSetEachTests(unittest.TestCase):
    """疯子 + 以为自己是恶魔的隐士：各收一整套，内容互不串。"""

    def build(self) -> BiasHarness:
        h = BiasHarness()
        h.seat(4, LUNATIC)                              # 真疯子
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))  # 隐士，认知为恶魔
        h.seat(9, DEMON)                                # 真恶魔
        h.seat(5, MARIONETTE)                           # 剧本里有提线木偶
        return h

    def test_scan_marks_both_seats(self) -> None:
        h = self.build()
        self.assertEqual(h.call("BOTC_LunBiasScan"), 2)
        self.assertTrue(h.scope["g_lunBiasSeat"].get(4))
        self.assertTrue(h.scope["g_lunBiasSeat"].get(7))

    def test_first_popup_is_the_lunatic(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(4, 23)])

    def test_each_seat_gets_its_own_full_chain(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        # 座位 4：假疯子 → 假爪牙
        h.funcs["BOTC_LunInfoAdd"](4, "座位6是疯子")
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 4))
        self.assertEqual(h.popups[-1], (4, 0))
        h.scope["g_lunMin"].set((4 * 4), 6)
        h.funcs["BOTC_LunInfoAdd"](4, "座位6,座位8 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        # 座位 7：同样一整套，另起一份
        self.assertEqual(h.popups[-1], (7, 23))
        h.funcs["BOTC_LunInfoAdd"](7, "座位3是疯子")
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 7))
        self.assertEqual(h.popups[-1], (7, 0))
        h.scope["g_lunMin"].set((7 * 4), 3)
        h.funcs["BOTC_LunInfoAdd"](7, "座位3,座位10 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(len(h.popups), 4)              # 4×23 / 4×0 / 7×23 / 7×0
        self.assertEqual(h.demons_notified, 2)          # 每个座位答完都收口一次（一局一次，重复无副作用）

    def test_contents_do_not_cross(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAdd"](4, "座位6是疯子")
        h.funcs["BOTC_LunInfoAdd"](4, "座位6,座位8 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        h.funcs["BOTC_LunInfoAdd"](7, "座位3是疯子")
        h.funcs["BOTC_LunInfoAdd"](7, "座位3,座位10 是爪牙")
        h.call("BOTC_LunBiasFakeDone")

        lunatic_msgs = h.seat_messages(4)
        hermit_msgs = h.seat_messages(7)
        self.assertEqual(len(lunatic_msgs), 2)
        self.assertEqual(len(hermit_msgs), 2)
        self.assertTrue(all("座位6" in m or "座位8" in m for m in lunatic_msgs))
        self.assertTrue(all("座位3" in m or "座位10" in m for m in hermit_msgs))
        for msg in hermit_msgs:
            self.assertNotIn("座位8", msg)
        for msg in lunatic_msgs:
            self.assertNotIn("座位10", msg)
        # 其他座位一条都不该收到
        self.assertEqual(
            [seat for seat, _ in h.messages if seat not in (4, 7)], []
        )

    def test_fake_lunatic_and_minions_are_per_seat(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.scope["g_lunFake"].set(4, 6)
        h.scope["g_lunMin"].set((4 * 4), 6)
        h.call("BOTC_LunBiasFakeDone")
        h.scope["g_lunFake"].set(7, 3)
        h.scope["g_lunMin"].set((7 * 4), 3)
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(h.scope["g_lunFake"].get(4), 6)
        self.assertEqual(h.scope["g_lunFake"].get(7), 3)
        self.assertEqual(h.scope["g_lunMin"].get(4 * 4), 6)
        self.assertEqual(h.scope["g_lunMin"].get(7 * 4), 3)

    def test_marionette_is_asked_per_seat(self) -> None:
        h = self.build()
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popups[-1], (4, 15))
        h.funcs["BOTC_LunInfoAdd"](4, "座位5是提线木偶")
        h.call("BOTC_LunBiasMarionetteNext")
        self.assertEqual(h.popups[-1], (7, 15))
        h.funcs["BOTC_LunInfoAdd"](7, "座位5是提线木偶")
        self.assertFalse(h.call("BOTC_LunBiasMarionetteNext"))
        self.assertEqual(h.popup_seats(15), [4, 7])

    def test_dead_seat_is_skipped_but_the_other_is_still_asked(self) -> None:
        h = self.build()
        h.dead = {4}
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popup_seats(15), [7])

    def test_skip_rest_stops_the_remaining_seats(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertTrue(h.call("BOTC_LunBiasSkipRest"))
        self.assertFalse(h.call("BOTC_LunBiasFakeNext"))
        self.assertEqual(h.popup_seats(), [4])


class SingleSeatBehaviourTests(unittest.TestCase):
    """单人场景行为不变。"""

    def test_single_lunatic_gets_only_his_own_set(self) -> None:
        h = BiasHarness()
        h.seat(4, LUNATIC)
        h.seat(9, DEMON)
        h.seat(5, MARIONETTE)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(4, 23)])
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 4))
        self.assertEqual(h.popups[-1], (4, 0))
        h.funcs["BOTC_LunInfoAdd"](4, "座位9是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(len(h.popups), 2)
        self.assertEqual(h.seat_messages(4), ["【信息】你得知座位9是爪牙。"])

    def test_single_hermit_without_lunatic_uses_the_same_chain(self) -> None:
        # 【隐士获得疯子能力】（用户 2026-12-24）：没有真疯子牌时，认知偏差隐士照样走
        # 疯子那一整套（假疯子 → 假爪牙 → 假提线木偶），与真疯子同一处分发。
        h = BiasHarness()
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))
        h.seat(9, DEMON)
        h.seat(5, MARIONETTE)
        self.assertEqual(h.call("BOTC_LunBiasScan"), 1)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(7, 23)])
        h.funcs["BOTC_LunInfoAdd"](7, "座位3是疯子")
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 7))
        self.assertEqual(h.popups[-1], (7, 0))
        h.funcs["BOTC_LunInfoAdd"](7, "座位3,座位10 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(h.seat_messages(7), ["【信息】你得知座位3是疯子。", "【信息】你得知座位3,座位10 是爪牙。"])
        h.call("BOTC_SendFirstNightMarionetteInfo")
        self.assertEqual(h.popups[-1], (7, 15))

    def test_two_real_lunatics_each_get_their_own_set(self) -> None:
        # 【无神论者局 / 多名真疯子】过去是「一份内容同时发给所有真疯子」，现在各发各的。
        h = BiasHarness()
        h.seat(4, LUNATIC)
        h.seat(10, LUNATIC)
        h.seat(9, DEMON)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.popups, [(4, 23)])
        h.funcs["BOTC_LunInfoAdd"](4, "座位6是疯子")
        self.assertTrue(h.call1("BOTC_LunaticMinionAsk", 4))
        h.funcs["BOTC_LunInfoAdd"](4, "座位9 是爪牙")
        h.call("BOTC_LunBiasFakeDone")
        self.assertEqual(h.popups[-1], (10, 23))
        self.assertEqual(h.seat_messages(10), [])
        self.assertEqual(len(h.seat_messages(4)), 2)


class SeatPredicateTests(unittest.TestCase):
    """判定只看座位状态：真身、魔典认知阵营；内置与自定义剧本同一口径。"""

    def test_hermit_with_demon_cognition_counts(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))
        self.assertTrue(h.call1("BOTC_LunHermitDemonSeat", 7))
        self.assertTrue(h.call1("BOTC_LunCogSeatOk", 7))
        self.assertTrue(h.call1("BOTC_LunBiasSeatOk", 7))

    def test_custom_script_demon_cognition_counts(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=CUSTOM_DEMON, tokens=(179,))
        self.assertTrue(h.call1("BOTC_LunHermitDemonSeat", 7))

    def test_hermit_with_drunk_cognition_is_not_a_bias_seat(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=1, tokens=(179,))
        self.assertFalse(h.call1("BOTC_LunHermitDemonSeat", 7))
        self.assertFalse(h.call1("BOTC_LunBiasSeatOk", 7))

    def test_wudao_or_marionette_believing_hermit_is_not_a_hermit(self) -> None:
        h = BiasHarness()
        h.seat(7, 118, tokens=(140,))
        h.scope["g_mark"].set((TELLER * 14) + 7, HERMIT + 1)
        h.scope["g_tokOn"].set(((TELLER * 14) + 7) * 256 + 179, False)
        self.assertFalse(h.call1("BOTC_LunHermitDemonSeat", 7))
        h2 = BiasHarness()
        h2.seat(8, 0, tokens=(118,))
        h2.scope["g_mark"].set((TELLER * 14) + 8, HERMIT + 1)
        self.assertFalse(h2.call1("BOTC_LunHermitDemonSeat", 8))

    def test_unused_seat_is_ignored(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))
        h.scope["g_seatOn"].set(7, False)
        self.assertFalse(h.call1("BOTC_LunHermitDemonSeat", 7))
        self.assertFalse(h.call1("BOTC_LunBiasSeatOk", 7))

    def test_predicate_does_not_depend_on_board_type(self) -> None:
        for name in ("BOTC_LunHermitDemonSeat", "BOTC_LunCogSeatOk", "BOTC_LunBiasSeatOk"):
            body = function_body(name)
            self.assertNotIn("g_board", body, name)
            self.assertNotIn("BOTC_BoardValid", body, name)


class BiasWiringTests(unittest.TestCase):
    """接线守卫：两条链的推进点、取消点、清理点都必须留在正确位置。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_single_definition_of_helpers(self) -> None:
        for name in (
            "bool BOTC_LunHermitDemonSeat (int seat)",
            "bool BOTC_LunCogSeatOk (int seat)",
            "bool BOTC_LunBiasSeatOk (int seat)",
            "int BOTC_LunBiasScan ()",
            "bool BOTC_LunBiasFakeNext ()",
            "void BOTC_LunBiasFakeDone ()",
            "bool BOTC_LunBiasMarionetteNext ()",
            "bool BOTC_LunBiasSkipRest ()",
        ):
            self.assertEqual(self.text.count(name + " {"), 1, name)

    def test_info_add_is_per_seat(self) -> None:
        body = function_body("BOTC_LunInfoAdd")
        # 不能再出现「遍历所有真疯子群发同一份」的写法；单条投递统一走 BOTC_LunInfoSeatSend。
        self.assertNotIn("for (i = 2; i <= 13; i += 1) {", body)
        self.assertIn("BOTC_LunInfoSeatSend(seat, body);", body)
        self.assertIn("BOTC_InfoSeat(seat, body);", function_body("BOTC_LunInfoSeatSend"))

    def test_minion_ask_uses_the_bias_gate(self) -> None:
        for name in ("BOTC_LunaticFakeAsk", "BOTC_LunaticMinionAsk", "BOTC_LunaticMarionetteAsk"):
            body = function_body(name)
            self.assertIn("BOTC_LunCogSeatOk(seat)", body, name)
            self.assertNotIn("BOTC_IsLunatic(seat)", body, name)

    def test_minion_ask_records_are_per_seat(self) -> None:
        ok_body = function_body("BOTC_ManInfoOk")
        self.assertIn("g_lunMin[(seat * 4)] = g_evilA;", ok_body)
        self.assertIn("g_lunMin[(seat * 4) + 3] = g_evilD;", ok_body)
        self.assertIn("BOTC_LunBiasFakeDone();", ok_body)
        self.assertIn("if (g_lunMin[(seat * 4) + i] >= 2", ok_body)

    def test_marionette_branch_advances_the_chain(self) -> None:
        ok_body = function_body("BOTC_ManInfoOk")
        self.assertIn("BOTC_LunBiasMarionetteNext();", ok_body)

    def test_cancel_paths_advance_the_chain(self) -> None:
        body = function_body("BOTC_MiCancelApply")
        self.assertEqual(body.count("BOTC_LunBiasFakeDone();"), 2)
        self.assertIn("BOTC_LunBiasMarionetteNext();", body)
        self.assertEqual(body.count("BOTC_LunBiasSkipRest()"), 3)
        # 真人点【取消】传 true，随唤离场 / 自动清理传 false，不能靠调用方顺序猜。
        self.assertIn("if (userCancel) {", body)
        self.assertIn("BOTC_MiCancelApply(false);", load_script())
        self.assertIn("BOTC_MiCancelApply(true);", load_script())

    def test_popup_close_skips_the_rest(self) -> None:
        body = function_body("BOTC_InfoPopupClosePending")
        self.assertIn("BOTC_MiCancelApply(false);", body)
        self.assertNotIn("BOTC_LunBiasFakeNext()", body)
        self.assertNotIn("BOTC_LunBiasMarionetteNext()", body)

    def test_marionette_step_uses_the_per_seat_chain(self) -> None:
        body = function_body("BOTC_SendFirstNightMarionetteInfo")
        self.assertIn("BOTC_LunBiasAnySeat()", body)
        self.assertIn("BOTC_LunBiasMarionetteNext()", body)
        self.assertLess(body.index("BOTC_LunBiasMarionetteNext()"), body.index("BOTC_RealLunaticSeat()"))

    def test_lunatic_info_keeps_the_same_entry_for_hermit(self) -> None:
        body = function_body("BOTC_LunaticInfo")
        self.assertIn("BOTC_LunBiasAnySeat()", body)
        self.assertNotIn("BOTC_LunHasRealLunatic()", body)
        self.assertIn("BOTC_LunBiasScan()", body)
        self.assertIn("BOTC_LunBiasFakeNext()", body)

    def test_fake_kill_is_per_seat(self) -> None:
        self.assertIn("void BOTC_LunaticFakeKillAsk (int seat) {", self.text)
        ask = function_body("BOTC_LunaticFakeKillAsk")
        self.assertIn("g_lunFake[seat]", ask)
        auto = function_body("BOTC_AutoWakeNext")
        self.assertIn("g_lunFakeKillNight[q] == g_nightNum || g_lunFake[q] < 2", auto)
        self.assertIn("BOTC_LunaticFakeKillAsk(q);", auto)
        wake = function_body("BOTC_WakeApply")
        self.assertIn("g_lunFakeKillNight[q] != g_nightNum", wake)
        self.assertIn("BOTC_LunaticFakeKillAsk(q);", wake)

    def test_reset_clears_per_seat_state(self) -> None:
        body = function_body("BOTC_ResetGameVars")
        for line in (
            "g_lunFake[i] = 0;",
            "g_lunFakeKillNight[i] = 0;",
            "g_lunBiasSeat[i] = false;",
            "g_lunMin[(i * 4)] = 0;",
            "g_lunMin[(i * 4) + 3] = 0;",
            "g_lunBiasFakeIdx = 0;",
            "g_lunBiasMiIdx = 0;",
        ):
            self.assertIn(line, body, line)

    def test_night_reset_clears_fake_kill_per_seat(self) -> None:
        clean = clean_source()
        self.assertIn("g_lunFakeKillNight[i] = 0;", clean)
        self.assertNotIn("g_lunFakeKillNight = 0;", clean)

    def test_seat_swap_moves_per_seat_state(self) -> None:
        body = function_body("BOTC_SwapPerSeatRuntime")
        self.assertIn("g_lunFake[x]", body)
        self.assertIn("g_lunFakeKillNight[x]", body)
        self.assertIn("g_lunMin[(x * 4) + i]", body)


class HermitLunaticNightPathTests(unittest.TestCase):
    """隐士获得疯子能力：与真疯子共用同一处夜序分发（2026-12-24）。"""

    def test_gate_helper_counts_the_hermit(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))
        self.assertTrue(h.call("BOTC_LunHermitCogOn"))
        self.assertTrue(h.call("BOTC_LunBiasAnySeat"))

    def test_gate_helper_ignores_drunk_cognition(self) -> None:
        h = BiasHarness()
        h.seat(7, HERMIT, believes=1, tokens=(179,))
        self.assertFalse(h.call("BOTC_LunHermitCogOn"))
        self.assertFalse(h.call("BOTC_LunBiasAnySeat"))

    def test_real_lunatic_still_passes_the_gate(self) -> None:
        h = BiasHarness()
        h.seat(4, LUNATIC)
        self.assertFalse(h.call("BOTC_LunHermitCogOn"))
        self.assertTrue(h.call("BOTC_LunBiasAnySeat"))

    def test_auto_wake_step_does_not_require_a_real_lunatic(self) -> None:
        body = function_body("BOTC_AutoWakeEvilStep")
        step = body[body.rindex("if (g_evilStep == 2) {"):]
        step = step[:step.index("if (g_evilStep == 3)")]
        self.assertIn("BOTC_LunBiasAnySeat()", step)
        self.assertIn("BOTC_LunaticInfo();", step)

    def test_poppy_path_also_accepts_the_hermit(self) -> None:
        body = function_body("BOTC_PoppyRecognize")
        self.assertIn("BOTC_LunHermitCogOn()", body)

    def test_single_definition(self) -> None:
        text = load_script()
        for name in ("bool BOTC_LunHermitCogOn ()", "bool BOTC_LunBiasAnySeat ()"):
            self.assertEqual(text.count(name + " {"), 1, name)


class LunFakeSeatDedupTests(unittest.TestCase):
    """疯子得知的三种假身份座位互斥（2026-12-24）。

    用户口径：假疯子 / 假爪牙 / 假提线木偶的座位号不能重复，也不能是疯子本人；
    数量不够时按现有「空格不补」的兜底少发几条。
    """

    def build(self) -> BiasHarness:
        h = BiasHarness()
        h.seat(4, LUNATIC)
        return h

    def clean(self, h: BiasHarness, seat: int, cand: int) -> int:
        return int(h.funcs["BOTC_LunFakeSeatClean"](seat, cand))

    def test_own_seat_is_dropped(self) -> None:
        h = self.build()
        self.assertEqual(self.clean(h, 4, 4), 0)

    def test_fake_lunatic_conflict_is_dropped(self) -> None:
        h = self.build()
        h.scope["g_lunFake"].set(4, 6)
        self.assertEqual(self.clean(h, 4, 6), 0)

    def test_fake_minion_conflict_is_dropped(self) -> None:
        h = self.build()
        h.scope["g_lunMin"].set(4 * 4, 7)
        self.assertEqual(self.clean(h, 4, 7), 0)

    def test_other_lunatic_seat_does_not_block(self) -> None:
        h = self.build()
        h.seat(10, LUNATIC)
        h.scope["g_lunFake"].set(10, 6)
        self.assertEqual(self.clean(h, 4, 6), 6)

    def test_valid_and_out_of_range_values(self) -> None:
        h = self.build()
        self.assertEqual(self.clean(h, 4, 9), 9)
        for cand in (0, 1, 14):
            self.assertEqual(self.clean(h, 4, cand), 0, cand)

    def test_ok_handler_uses_the_shared_filter(self) -> None:
        ok = function_body("BOTC_ManInfoOk")
        for line in (
            "g_evilA = BOTC_LunFakeSeatClean(seat, g_evilA);",
            "g_evilB = BOTC_LunFakeSeatClean(seat, g_evilB);",
            "g_evilC = BOTC_LunFakeSeatClean(seat, g_evilC);",
            "g_evilD = BOTC_LunFakeSeatClean(seat, g_evilD);",
        ):
            self.assertIn(line, ok, line)
        self.assertIn("BOTC_LunFakeSeatClean(seat, g_evilA) != g_evilA", ok)
        self.assertIn("g_lunFake[seat] >= 2 && g_lunFake[seat] == g_evilA", ok)


class LunaticHelperRecipientTests(unittest.TestCase):
    """疯子助手（175）收件人与投递顺序（2026-12-26）。

    用户口径：
      · 第一步：全场爪牙（提线木偶除外）先得知「疯子是谁」—— 用疯子本人的真实座位；
      · 第二步：这些爪牙再得知疯子的假爪牙 / 假提线木偶座位；
      · 第三步：恶魔不再收到疯子的假爪牙座位（它自己的「疯子是谁」仍在正常夜序
        由 `BOTC_NotifyDemonsLunatic()` 发，本次不动）；
      · 说书人填的「假疯子」座位只告诉疯子本人，不再转发给爪牙 / 恶魔。
    """

    def build(self, helper: bool = True) -> BiasHarness:
        h = BiasHarness()
        h.seat(4, LUNATIC)                 # 疯子本人
        h.seat(6, POISONER)                # 真爪牙
        h.seat(9, DEMON)                   # 真恶魔
        h.seat(5, MARIONETTE)              # 提线木偶（善良，排除）
        h.scope["g_legacyOn"].set(175, helper)
        return h

    def test_minions_learn_the_real_lunatic_seat(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.seat_messages(6), ["【信息】你得知座位4是疯子。"])

    def test_fake_lunatic_seat_is_not_forwarded(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        # 说书人给疯子填的「假疯子」是座位8：这条只发给疯子本人。
        h.funcs["BOTC_LunInfoSeatSend"](4, "【信息】你得知座位8 是疯子。")
        self.assertIn("【信息】你得知座位8 是疯子。", h.seat_messages(4))
        for seat in (5, 6, 9):
            for msg in h.seat_messages(seat):
                self.assertNotIn("座位8", msg, f"座位{seat} 不该收到假疯子座位：{msg}")

    def test_identity_arrives_before_fake_minions(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位9,座位10 是爪牙")
        seq = h.seat_messages(6)
        self.assertEqual(len(seq), 2)
        self.assertEqual(seq[0], "【信息】你得知座位4是疯子。")
        self.assertEqual(seq[1], "【信息】疯子得知「座位9,座位10 是爪牙」。")

    def test_demon_gets_no_fake_minion_seats(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位9,座位10 是爪牙")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位5是提线木偶")
        self.assertEqual(h.seat_messages(9), [], "恶魔不得再收假爪牙 / 假提线木偶座位")

    def test_marionette_is_never_a_recipient(self) -> None:
        h = self.build()
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位9,座位10 是爪牙")
        self.assertEqual(h.seat_messages(5), [])

    def test_fake_marionette_still_reaches_lunatic_and_minions(self) -> None:
        h = self.build()
        h.funcs["BOTC_LunInfoAddFake"](4, "座位5是提线木偶")
        self.assertIn("【信息】你得知座位5是提线木偶。", h.seat_messages(4))
        self.assertEqual(
            h.seat_messages(6), ["【信息】疯子得知「座位5是提线木偶」。"]
        )

    def test_identity_is_sent_only_once(self) -> None:
        h = self.build()
        h.call("BOTC_LunIdentityToMinions")
        h.call("BOTC_LunIdentityToMinions")
        self.assertEqual(len(h.seat_messages(6)), 1)
        self.assertTrue(h.scope["g_lunIdentityToMinions"])

    def test_helper_off_sends_nothing(self) -> None:
        h = self.build(helper=False)
        h.call("BOTC_LunaticInfo")
        h.funcs["BOTC_LunInfoAddFake"](4, "座位9,座位10 是爪牙")
        for seat in (5, 6, 9):
            self.assertEqual(h.seat_messages(seat), [], seat)

    def test_no_real_lunatic_means_no_identity(self) -> None:
        # 只有「以为自己是恶魔」的隐士时没有疯子可指，第一步不发空信息。
        h = BiasHarness()
        h.seat(7, HERMIT, believes=DEMON, tokens=(179,))
        h.seat(6, POISONER)
        h.scope["g_legacyOn"].set(175, True)
        h.call("BOTC_LunaticInfo")
        self.assertEqual(h.seat_messages(6), [])


class LunaticHelperShareTextTests(unittest.TestCase):
    """转发文案只剥一层前缀（2026-12-26）。

    Galaxy 的 StringLength / StringSub 按 UTF-8 字节算；以前写死 `StringSub(core, 1, 10)`
    是字符数思路，前缀判断永远不成立，实机会输出「疯子得知「【信息】你得知…」」双层包装。
    """

    def share(self, body: str) -> str:
        return BiasHarness().funcs["BOTC_LunInfoShareText"](body)

    def test_strips_the_info_prefix(self) -> None:
        self.assertEqual(
            self.share("【信息】你得知座位5 是爪牙。"),
            "【信息】疯子得知「座位5 是爪牙」。",
        )

    def test_strips_the_bare_info_prefix(self) -> None:
        self.assertEqual(
            self.share("【信息】座位8 是疯子。"),
            "【信息】疯子得知「座位8 是疯子」。",
        )

    def test_keeps_bodies_without_prefix(self) -> None:
        self.assertEqual(
            self.share("座位9是爪牙。"),
            "【信息】疯子得知「座位9是爪牙」。",
        )

    def test_accepts_bodies_without_trailing_period(self) -> None:
        self.assertEqual(
            self.share("【信息】你得知座位5 是爪牙"),
            "【信息】疯子得知「座位5 是爪牙」。",
        )

    def test_output_has_exactly_one_wrapper(self) -> None:
        out = self.share("【信息】你得知座位5 是爪牙。")
        self.assertEqual(out.count("【信息】"), 1, out)
        self.assertEqual(out.count("疯子得知"), 1, out)
        self.assertNotIn("你得知", out)
        self.assertNotIn("?", out)

    def test_empty_body(self) -> None:
        self.assertEqual(self.share(""), "")

    def test_wiring_uses_byte_length_prefix_compare(self) -> None:
        body = function_body("BOTC_LunInfoShareText")
        self.assertNotIn("StringSub(core, 1, 10)", body)
        self.assertNotIn("StringSub(core, 1, 4)", body)
        self.assertIn('StringLength("【信息】你得知")', body)
        self.assertIn('StringSub(core, 1, plen) == "【信息】你得知"', body)


class LunaticHelperWiringTests(unittest.TestCase):
    """接线守卫：三步口径的入口、分支和文案都落在正确的位置上。"""

    def test_identity_step_runs_before_the_popup(self) -> None:
        body = function_body("BOTC_LunaticInfo")
        self.assertLess(
            body.index("BOTC_LunIdentityToMinions();"),
            body.index("BOTC_LunBiasFakeNext();"),
        )

    def test_fake_lunatic_branch_is_lunatic_only(self) -> None:
        ok = function_body("BOTC_ManInfoOk")
        self.assertIn("BOTC_LunInfoSeatSend(seat, s2);", ok)
        self.assertNotIn('BOTC_LunInfoAdd(seat, BOTC_NameStr(g_evilA) + "是疯子")', ok)

    def test_fake_minion_branches_use_the_minion_only_share(self) -> None:
        ok = function_body("BOTC_ManInfoOk")
        self.assertIn("BOTC_LunInfoAddFake(seat, s2);", ok)
        self.assertIn('BOTC_LunInfoAddFake(seat, BOTC_NameStr(g_evilA) + "是提线木偶");', ok)
        self.assertNotIn('BOTC_LunInfoAdd(seat, BOTC_NameStr(g_evilA) + "是提线木偶")', ok)

    def test_demon_receipt_is_untouched(self) -> None:
        body = function_body("BOTC_NotifyDemonsLunatic")
        self.assertIn('BOTC_PmInfoDemons("【信息】你得知" + BOTC_NameStr(lu) + "是疯子。")', body)

    def test_minion_only_share_excludes_marionette_and_demons(self) -> None:
        body = function_body("BOTC_LunInfoShareToMinions")
        self.assertIn("BOTC_LunInfoMinionSeat(q)", body)
        seat = function_body("BOTC_LunInfoMinionSeat")
        self.assertIn("BOTC_IsMarionette(q)", seat)
        self.assertIn("BOTC_LunaticRealSeat(q)", seat)
        self.assertIn("BOTC_RoleTeam(r) == 2", seat)

    def test_identity_flag_is_reset_per_game(self) -> None:
        self.assertIn("g_lunIdentityToMinions = false;", function_body("BOTC_ResetGameVars"))

    def test_public_announcement_is_one_short_sentence(self) -> None:
        # 公屏不展开三步细节，只报一句结论；自定义剧本页点选时同一句。
        sentence = '"疯子获得的爪牙 / 提线木偶信息，所有的爪牙也会同时得知。"'
        for name in ("BOTC_LegacyAnnounce", "BOTC_CustomToggle"):
            body = function_body(name)
            self.assertIn(sentence, body, name)
            self.assertNotIn("首夜所有爪牙", body, name)
            self.assertNotIn("所有真恶魔和真爪牙", body, name)

    def test_teller_notice_keeps_details_without_the_old_claim(self) -> None:
        # 说书人私聊说明保留细节，但不得再复述「所有真恶魔和真爪牙也会同时得知」。
        body = function_body("BOTC_LegacyRowToggle")
        self.assertNotIn("所有真恶魔和真爪牙", body)
        self.assertIn("恶魔不再收假爪牙座位", body)


if __name__ == "__main__":
    unittest.main()
