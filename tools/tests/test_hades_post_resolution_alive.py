"""哈迪寂亚（87）：「三个人都存活」按选择结算后的实际存活判定。

2026-12-24 用户口径（角色页【规则细节】原文）：
    「「如果他们都存活」判断条件不会关注这些玩家是如何做出选择的，而只看在这些选择结算后
      玩家是否存活。选择「死去」的存活玩家如果受到免死能力的保护，会因此存活并计入
      「如果他们都存活」的判断条件。」
    · 相克 · 主谋的原文仍是「三名善良玩家都选择了存活」→ 邪恶获胜，这一条继续按选择判。

行为用例直接执行 scripts/BOTC.galaxy 的真实 BOTC_HdResolve 函数体。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

TELLER = 1
TARGETS = (5, 6, 7)
CHOOSE_DEATH = 112
CHOOSE_LIVE = 113


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def strip_comments(source: str) -> str:
    chars = list(source)
    in_line = False
    in_block = False
    in_string = False
    escaped = False
    i = 0
    while i < len(source):
        char = source[i]
        following = source[i + 1] if i + 1 < len(source) else "\0"
        if in_line:
            if char in "\r\n":
                in_line = False
            else:
                chars[i] = " "
            i += 1
            continue
        if in_block:
            if char == "*" and following == "/":
                chars[i] = " "
                chars[i + 1] = " "
                in_block = False
                i += 2
            else:
                if char not in "\r\n":
                    chars[i] = " "
                i += 1
            continue
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            i += 1
            continue
        if char == "/" and following == "/":
            chars[i] = " "
            chars[i + 1] = " "
            in_line = True
            i += 2
            continue
        if char == "/" and following == "*":
            chars[i] = " "
            chars[i + 1] = " "
            in_block = True
            i += 2
            continue
        if char == '"':
            in_string = True
        i += 1
    return "".join(chars)


def function_span(source: str, name: str) -> tuple[int, int]:
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return opening + 1, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def code_body(source: str, name: str) -> str:
    start, end = function_span(source, name)
    return strip_comments(source)[start:end]


def tok(seat: int, token: int) -> int:
    return ((TELLER * 14) + seat) * 256 + token


class HadesHarness:
    def __init__(self, choices: dict[int, int], blocked: set[int] | None = None,
                 public_dead: set[int] | None = None) -> None:
        self.tokens = Array(14 * 14 * 256, "g_tokOn")
        seat_on = Array(14, "g_seatOn")
        for seat in TARGETS:
            seat_on.set(seat, True)
        hd_tar = Array(3, "g_hdTar")
        for index, seat in enumerate(TARGETS):
            hd_tar.set(index, seat)
        self.scope = {
            "g_teller": TELLER,
            "g_hdActive": True,
            "g_isNight": True,
            "g_hdTar": hd_tar,
            "g_seatOn": seat_on,
            "g_deadKind": Array(14, "g_deadKind"),
            "g_who": Array(14, "g_who"),
            "g_tokOn": self.tokens,
        }
        for seat, token in choices.items():
            self.tokens.set(tok(seat, token), True)
        self.blocked = set(blocked or ())
        self.public_dead = set(public_dead or ())
        self.kills: list[int] = []
        self.messages: list[str] = []
        self.wins: list[tuple] = []
        self.funcs = {
            "BOTC_HdHide": lambda: None,
            "BOTC_PmStore": lambda p, s: self.messages.append(s),
            "BOTC_NameStr": lambda q: f"{q}号",
            "BOTC_DeathBlocker": lambda q, kind, byDemon, ignore: "免死" if q in self.blocked else "",
            "BOTC_SeatDead": lambda q: q in self.public_dead,
            "BOTC_PublicDead": lambda q: q in self.public_dead,
            "BOTC_HdKill": self.kill,
            "BOTC_ClearDeath": lambda q: self.public_dead.discard(q),
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_SeatTrueRole": lambda q: 0,
            "BOTC_AbilityWorks": lambda q, r: False,
            "BOTC_ShowWin": lambda side, a, b: self.wins.append((side, a, b)),
            "BOTC_RoleTeam": lambda r: 0,
            "BOTC_SetSeatRole": lambda *args: None,
            "BOTC_SeatStateSync": lambda: None,
            "BOTC_ChangeRoleMsg": lambda *args: None,
        }

    def kill(self, q: int) -> None:
        if q in self.public_dead:
            return
        self.kills.append(q)

    def run(self, body: str) -> None:
        run_function_body(body, self.scope, self.funcs)


class HadesAllAliveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_HdResolve")

    def test_death_choice_saved_by_protection_counts_as_alive(self) -> None:
        # 2 人选择活着，1 人选择死去但被免死保护 → 结算后 3 人都活着 → 能被杀死的人全死。
        harness = HadesHarness(
            {TARGETS[0]: CHOOSE_LIVE, TARGETS[1]: CHOOSE_LIVE, TARGETS[2]: CHOOSE_DEATH},
            blocked={TARGETS[2]},
        )
        harness.run(self.body)
        self.assertEqual(sorted(harness.kills), sorted(TARGETS[:2]))
        self.assertFalse(harness.tokens.get(tok(TARGETS[2], CHOOSE_DEATH)))
        self.assertTrue(any("三个人结算后都存活" in s for s in harness.messages))

    def test_death_choice_without_protection_breaks_all_alive(self) -> None:
        # 1 人选择死去且没被保护 → 结算后不是都活着 → 只有他死。
        harness = HadesHarness(
            {TARGETS[0]: CHOOSE_LIVE, TARGETS[1]: CHOOSE_LIVE, TARGETS[2]: CHOOSE_DEATH},
        )
        harness.run(self.body)
        self.assertEqual(harness.kills, [TARGETS[2]])

    def test_all_choose_live_still_kills_everyone(self) -> None:
        harness = HadesHarness({seat: CHOOSE_LIVE for seat in TARGETS})
        harness.run(self.body)
        self.assertEqual(sorted(harness.kills), sorted(TARGETS))

    def test_all_choose_live_with_protection_keeps_protected_alive(self) -> None:
        # 免死保护的人仍然活着（页面：能被哈迪寂亚杀死的玩家才死亡）。
        harness = HadesHarness(
            {seat: CHOOSE_LIVE for seat in TARGETS},
            blocked={TARGETS[1]},
        )
        harness.run(self.body)
        self.assertEqual(sorted(harness.kills), sorted([TARGETS[0], TARGETS[2]]))
        self.assertFalse(harness.tokens.get(tok(TARGETS[1], CHOOSE_DEATH)))

    def test_dead_player_choosing_live_counts_as_alive(self) -> None:
        # 已公开死亡的玩家选了活着（天亮复活）+ 另外两人选活着 → 结算后都活着 → 全死。
        harness = HadesHarness(
            {seat: CHOOSE_LIVE for seat in TARGETS},
            public_dead={TARGETS[0]},
        )
        harness.run(self.body)
        # 已公开死亡的人不会重复记死亡，但另外两人照常死亡。
        self.assertEqual(sorted(harness.kills), sorted(TARGETS[1:]))

    def test_mastermind_jinx_still_requires_all_choose_live(self) -> None:
        # 相克原文是「三人都选择存活」：1 人选择死去（即使被保护而存活）不触发邪恶获胜。
        harness = HadesHarness(
            {TARGETS[0]: CHOOSE_LIVE, TARGETS[1]: CHOOSE_LIVE, TARGETS[2]: CHOOSE_DEATH},
            blocked={TARGETS[2]},
        )
        harness.funcs["BOTC_SeatTrueRole"] = lambda q: 87 if q == 9 else 42
        harness.funcs["BOTC_AbilityWorks"] = lambda q, r: r == 42
        harness.scope["g_seatOn"].set(9, True)
        harness.scope["g_deadKind"].set(9, 3)
        harness.public_dead.add(9)
        harness.run(self.body)
        self.assertEqual(harness.wins, [])


class HadesStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.body = code_body(load_script(), "BOTC_HdResolve")

    def test_uses_death_blocker_for_post_resolution_alive(self) -> None:
        self.assertIn("BOTC_DeathBlocker(t, 1, 1, false) == \"\"", self.body)

    def test_no_choice_only_three_live_counter(self) -> None:
        # 旧实现只数 113 的个数；现在应出现「结算后都存活」的注释与 allChoseLive 分开判。
        self.assertNotIn("nLive >= 3", self.body)
        self.assertIn("allChoseLive", self.body)
        self.assertIn("allLive", self.body)


if __name__ == "__main__":
    unittest.main()
