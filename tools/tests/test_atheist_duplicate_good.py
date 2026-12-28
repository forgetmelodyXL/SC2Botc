"""无神论局善良角色可以不唯一（用户 2026-12-28）。

用户口径：
  · 无神论局允许重复善良角色，善良角色可以不唯一；
  · BOTC_PickBoardGood() 优先未使用的善良角色，找不到时允许重复善良角色；
  · 确保无神论局最终不残留爪牙 / 恶魔座位；
  · 非无神论局的唯一性与现有行为不变；
  · 剧本里一个能用的善良角色都没有时，仍然不静默留下邪恶座位：私聊说书人点名这一格。

用例分两层：
  1. 行为用例用 galaxy_lite 直接执行 BOTC_PickBoardGood / BOTC_SetupAdjustRun；
  2. 接线与顺序用调用点结构断言锁定。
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


# 角色索引对齐脚本：0 / 1 / 2 = 镇民（team 0），7 = 爪牙（team 2），3 = 恶魔（team 3），
# 83 = 无神论者、73 = 失忆者（BOTC_DealRoleSingleton 里带全局状态的唯一善良角色）。
TEAM = {0: 0, 1: 0, 2: 0, 7: 2, 3: 3, 83: 0, 73: 0}
ATHEIST = 83
AMNESIAC = 73
MINION = 7
DEMON = 3


def role_team(role: int) -> int:
    return TEAM.get(role, -1)


def singleton(role: int) -> bool:
    """直接跑脚本里的 BOTC_DealRoleSingleton，避免测试自己抄一份唯一角色清单。"""
    return run_body(
        "BOTC_DealRoleSingleton",
        {},
        {},
        params=["r"],
        args=[role],
    )


def make_scope(board_roles: list[int], seats: dict[int, int]) -> tuple[dict, dict]:
    """返回 (scope, seats)；seats 在桩函数里就地改写，用来观察最终座位。"""
    scope = {
        "g_teller": 1,
        "g_board": 1,
        "g_boardRole": Array(151 * 256, "g_boardRole"),
        "g_boardRoleN": Array(151, "g_boardRoleN"),
        "g_seatOn": Array(14, "g_seatOn"),
        "g_who": Array(14, "g_who"),
    }
    for index, role in enumerate(board_roles):
        scope["g_boardRole"].set((1 * 256) + index, role)
    scope["g_boardRoleN"].set(1, len(board_roles))
    for seat in range(2, 14):
        scope["g_seatOn"].set(seat, seat in seats)
        scope["g_who"].set(seat, seat)   # 观察者 = 同一格，桩函数不区分
    return scope, dict(seats)


def in_play_roles(seats: dict[int, int]) -> set[int]:
    return set(seats.values())


def pick_funcs(seats: dict[int, int]) -> dict:
    return {
        "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
        "BOTC_DealRoleSingleton": singleton,
        "BOTC_RoleTeam": role_team,
        "BOTC_RoleInPlay": lambda r: r in in_play_roles(seats),
    }


def pick_good(scope: dict, seats: dict[int, int], allow_dup: bool) -> int:
    funcs = pick_funcs(seats)
    return run_body(
        "BOTC_PickBoardGood",
        scope,
        funcs,
        params=["allowDup"],
        args=[allow_dup],
    )


def setup_funcs(scope: dict, seats: dict[int, int], atheist: bool, notices: list) -> dict:
    """BOTC_SetupAdjustRun 的外部依赖；只保留与「无神论清邪恶」相关的桩。"""
    def set_role(teller: int, seat: int, role: int) -> None:
        seats[seat] = role

    return {
        "BOTC_AtheistOn": lambda: atheist,
        "BOTC_SeatTrueRole": lambda seat: seats.get(seat, 0),
        "BOTC_SetSeatRole": set_role,
        "BOTC_NameStr": lambda seat: f"{seat} 号",
        "BOTC_PmStore": lambda p, text: notices.append((p, text)),
        "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
        "BOTC_DealRoleSingleton": singleton,
        "BOTC_RoleTeam": role_team,
        "BOTC_RoleInPlay": lambda r: r in in_play_roles(seats),
        "BOTC_PickBoardGood": lambda dup: pick_good(scope, seats, dup),
        "BOTC_KazaliCompositionApply": lambda oc: None,
        "BOTC_AlchemistSummonerEnsure": lambda: None,
        "BOTC_AlchemistJinxEnsure": lambda: None,
        "BOTC_SummonerInitialSetup": lambda: None,
        "BOTC_AlchemistMarionetteEnsure": lambda: None,
        "BOTC_MarionetteRoleSync": lambda: None,
        "BOTC_MarionetteFakeIs": lambda r: False,
        "BOTC_BalloonMarionetteComposition": lambda: None,
        "BOTC_RangerEnsure": lambda: None,
        "BOTC_ChoirboyEnsure": lambda: None,
        "BOTC_AlchemistStageEnsure": lambda: None,
        "BOTC_SeatOfRole": lambda r: 0,
        "BOTC_HfTyphonSetup": lambda: None,
        "BOTC_MarionetteSync": lambda: None,
        "BOTC_BountySetupEvil": lambda: None,
    }


def run_setup(board_roles: list[int], seats: dict[int, int], atheist: bool):
    scope, seats = make_scope(board_roles, seats)
    notices: list = []
    run_body(
        "BOTC_SetupAdjustRun",
        scope,
        setup_funcs(scope, seats, atheist, notices),
        params=["ocTarget"],
        args=[-1],
    )
    return seats, notices


class PickBoardGoodTests(unittest.TestCase):
    """BOTC_PickBoardGood：先未使用，无神论局才允许重复。"""

    def test_prefers_unused_good_role(self) -> None:
        # 剧本 0..2 三个镇民；0 / 1 已经在场 → 优先给还没发出去的 2。
        scope, seats = make_scope([0, 1, 2, ATHEIST], {2: 0, 3: 1, 4: ATHEIST})
        self.assertEqual(pick_good(scope, seats, True), 2)
        self.assertEqual(pick_good(scope, seats, False), 2)

    def test_atheist_reuses_good_role_when_all_used(self) -> None:
        # 全部镇民都发出去了：无神论局允许重复 → 复用剧本里的第一个善良角色（0）。
        scope, seats = make_scope([0, 1, 2, ATHEIST], {2: 0, 3: 1, 4: 2, 5: ATHEIST})
        self.assertEqual(pick_good(scope, seats, True), 0)

    def test_non_atheist_still_unique(self) -> None:
        # 非无神论局口径不变：没有未使用的善良角色就是 -1，绝不重复。
        scope, seats = make_scope([0, 1, 2], {2: 0, 3: 1, 4: 2})
        self.assertEqual(pick_good(scope, seats, False), -1)

    def test_singleton_good_roles_never_reused(self) -> None:
        # 无神论者（83）/ 失忆者（73）带全局状态：哪怕无神论局也不拿来兜底。
        scope, seats = make_scope([ATHEIST, AMNESIAC, 0], {2: ATHEIST, 3: AMNESIAC})
        self.assertEqual(pick_good(scope, seats, True), 0)
        only_singleton, seats = make_scope([ATHEIST, AMNESIAC], {2: ATHEIST, 3: AMNESIAC})
        self.assertEqual(pick_good(only_singleton, seats, True), -1)

    def test_evil_roles_never_returned(self) -> None:
        scope, seats = make_scope([MINION, DEMON], {2: MINION, 3: DEMON})
        self.assertEqual(pick_good(scope, seats, True), -1)


class SetupAdjustAtheistTests(unittest.TestCase):
    """BOTC_SetupAdjustRun：无神论局不残留爪牙 / 恶魔座位。"""

    def test_atheist_replaces_every_evil_seat(self) -> None:
        # 座位：2=0、3=1、4=爪牙、5=恶魔；剧本善良角色 0 / 1 / 2 + 无神论者。
        seats, notices = run_setup([0, 1, 2, ATHEIST], {2: 0, 3: 1, 4: MINION, 5: DEMON}, True)
        teams = [role_team(seats[4]), role_team(seats[5])]
        self.assertEqual(teams, [0, 0], f"邪恶座位没有被换掉：{seats}")
        self.assertEqual(sorted([seats[4], seats[5]]), [0, 2])   # 先给未使用的 2，再复用 0
        self.assertEqual(notices, [])

    def test_atheist_allows_duplicate_good_when_short(self) -> None:
        # 剧本只有一个可重复的善良角色（0）：剩下的邪恶座位照样换掉，善良角色重复。
        seats, notices = run_setup([0, ATHEIST], {2: 0, 3: ATHEIST, 4: MINION, 5: DEMON}, True)
        self.assertEqual([seats[4], seats[5]], [0, 0])
        self.assertEqual(notices, [])

    def test_non_atheist_seats_untouched(self) -> None:
        # 非无神论局：整段无神论清理不执行，座位保持原样（唯一性口径也没变）。
        seats, notices = run_setup([0, 1, 2], {2: 0, 3: 1, 4: MINION, 5: DEMON}, False)
        self.assertEqual([seats[4], seats[5]], [MINION, DEMON])
        self.assertEqual(notices, [])

    def test_no_usable_good_role_notifies_teller(self) -> None:
        # 剧本只剩唯一角色 + 邪恶角色：换不了就点名告知说书人，不静默留邪恶座位。
        seats, notices = run_setup([ATHEIST, MINION, DEMON], {2: ATHEIST, 3: MINION, 4: DEMON}, True)
        self.assertEqual([seats[3], seats[4]], [MINION, DEMON])
        self.assertEqual(len(notices), 2)
        targets = [seat for seat, _ in notices]
        self.assertEqual(targets, [1, 1])
        for _, text in notices:
            self.assertIn("没有可替换的善良角色", text)
        self.assertIn("3 号", notices[0][1])
        self.assertIn("4 号", notices[1][1])


class WiringTests(unittest.TestCase):
    """接线与顺序：唯一调用点、先找未使用、允许重复只在无神论分支。"""

    def test_pick_body_prefers_unused_then_reuse(self) -> None:
        text = body("BOTC_PickBoardGood")
        unused = text.index("if (!BOTC_RoleInPlay(r)) {")
        reuse = text.index("if (allowDup && reuse < 0) {")
        self.assertLess(unused, reuse)
        self.assertIn("return reuse;", text)
        self.assertIn("reuse = -1;", text)

    def test_pick_keeps_singleton_guard(self) -> None:
        text = body("BOTC_PickBoardGood")
        self.assertIn("if (BOTC_DealRoleSingleton(r)) {", text)
        self.assertLess(text.index("if (BOTC_DealRoleSingleton(r)) {"), text.index("if (!BOTC_RoleInPlay(r)) {"))

    def test_single_call_site_allows_duplicates_only_in_atheist_block(self) -> None:
        # 全脚本只有前置声明 + 定义两处签名，没有第三处按旧签名调用
        self.assertEqual(CLEAN.count("BOTC_PickBoardGood ("), 2)
        setup = body("BOTC_SetupAdjustRun")
        self.assertEqual(setup.count("BOTC_PickBoardGood(true);"), 1)
        self.assertNotIn("BOTC_PickBoardGood()", setup)
        self.assertNotIn("BOTC_PickBoardGood(false)", setup)
        atheist_block = setup.index("if (BOTC_AtheistOn()) {")
        replaced = setup.index("BOTC_PickBoardGood(true);")
        self.assertLess(atheist_block, replaced)
        # 无神论清理整段都在 BOTC_AtheistOn() 里，非无神论局不会走到这里
        #   （赏金猎人改到首夜黄昏后，块外第一条收尾是卡扎力，用它当越界锚点）
        after = setup.index("BOTC_KazaliCompositionApply(ocTarget);")
        self.assertLess(replaced, after)


if __name__ == "__main__":
    unittest.main()
