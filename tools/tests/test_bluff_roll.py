"""不在场身份抽取规则（BOTC_BluffRoll）单测。

抽取顺序（2026-12-17 用户口径）：
    1. 先抽 3 个不在场的镇民；
    2. 不在场镇民不足 3 个时，用不在场的外来者补齐；
    3. 补完仍不足 3 个，剩余位置留空；
    4. 任何情况下都不选在场角色，也不选不在本剧本角色池里的角色。

行为用例直接在 galaxy_lite 里执行 scripts/BOTC.galaxy 的真实函数体，不是另抄一份算法；
留空之后的下游（显示 / 文本拼接 / 发送）用结构断言锁定。
"""

import random
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# 测试用角色 ID 分区：镇民 1..20 / 外来者 21..30 / 爪牙 31..40 / 恶魔 41..50，
# 自定义角色 301..400（善良）/ 401..450（外来者），DLC 角色 501..600。
TOWNSFOLK = list(range(1, 21))
OUTSIDERS = list(range(21, 31))
MINIONS = list(range(31, 41))
DEMONS = list(range(41, 51))


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明），保留字符串和注释。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


def strip_comments(raw: str) -> str:
    """去掉函数体里的 ``//`` 注释、保留字符串字面量。

    galaxy_lite 不认注释；遮罩版会把字符串抹成空格（``!= ""`` 会变成语法错误），
    所以这里只清行注释。
    """
    out: list[str] = []
    i = 0
    in_string = False
    while i < len(raw):
        char = raw[i]
        if in_string:
            out.append(char)
            if char == "\\" and i + 1 < len(raw):
                out.append(raw[i + 1])
                i += 2
                continue
            if char == '"':
                in_string = False
            i += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            i += 1
            continue
        if char == "/" and i + 1 < len(raw) and raw[i + 1] == "/":
            while i < len(raw) and raw[i] != "\n":
                i += 1
            continue
        out.append(char)
        i += 1
    return "".join(out)


def role_team(r: int) -> int:
    if r in MINIONS:
        return 2
    if r in DEMONS:
        return 3
    if r in OUTSIDERS or 401 <= r <= 450:
        return 1
    if 301 <= r <= 400 or 501 <= r <= 600:
        return 0
    if 0 <= r <= 300:
        return 0
    return -1


class BluffHarness:
    """给 BOTC_BluffRoll 提供全局状态和依赖函数。"""

    def __init__(
        self,
        pool: list[int],
        board: int = 1,
        in_play: tuple[int, ...] = (),
        cog: tuple[int, ...] = (),
        seed: int = 0,
    ) -> None:
        self.board = board
        self.pool = pool
        self.in_play = set(in_play)
        self.cog = set(cog)
        self.rng = random.Random(seed)
        self.scope = {
            "g_board": board,
            "g_boardRole": Array(38656, "g_boardRole"),
            "g_boardRoleN": Array(151, "g_boardRoleN"),
            "g_bfA": Array(1001, "g_bfA"),
            "g_bfB": Array(1001, "g_bfB"),
            "g_bluffPick": Array(4, "g_bluffPick"),
        }
        for index, role in enumerate(pool):
            self.scope["g_boardRole"].set((board * 256) + index, role)
        self.scope["g_boardRoleN"].set(board, len(pool))
        self.funcs = {
            "BOTC_BoardValid": self.board_valid,
            "BOTC_BluffRoleValid": self.bluff_role_valid,
            "BOTC_RoleAllowedOnBoard": self.allowed_on_board,
            "BOTC_RoleTeam": role_team,
            "BOTC_RoleCogSeenInPlay": lambda r: r in self.cog,
            "BOTC_RoleInPlay": lambda r: r in self.in_play,
            "BOTC_BluffRender": lambda: None,
            "RandomInt": self.random_int,
        }

    @staticmethod
    def board_valid(b: int) -> bool:
        return 1 <= b <= 150

    @staticmethod
    def bluff_role_valid(v: int) -> bool:
        return v >= 1 and role_team(v - 1) != -1

    @staticmethod
    def allowed_on_board(b: int, r: int) -> bool:
        if b == 7:
            return 0 <= r <= 500
        if 1 <= b <= 50:
            return 0 <= r <= 300
        if 51 <= b <= 150:
            return 0 <= r <= 300 or 501 <= r <= 1000
        return False

    def random_int(self, low: int, high: int) -> int:
        return self.rng.randint(low, high)

    def run(self, body: str) -> list[int]:
        """返回 g_bluffPick 的 3 个槽位（1-based 角色值，0 = 空位）。"""
        run_function_body(body, self.scope, self.funcs)
        pick = self.scope["g_bluffPick"]
        return [pick.get(i) for i in range(3)]


class BluffRollBehaviourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        # 执行时用去注释 / 去字符串的版本，断言时用原始正文。
        cls.body = function_body(cls.clean, cls.clean, "BOTC_BluffRoll")

    def roles(self, **kwargs) -> list[int]:
        """抽出来的角色 ID（0-based）；空位不返回。"""
        picks = BluffHarness(**kwargs).run(self.body)
        return [value - 1 for value in picks if value > 0]

    def test_three_townsfolk_when_pool_is_rich(self) -> None:
        picked = self.roles(pool=TOWNSFOLK[:8])
        self.assertEqual(len(picked), 3)
        for role in picked:
            self.assertEqual(role_team(role), 0, picked)

    def test_outsiders_fill_the_gap(self) -> None:
        picked = self.roles(pool=[1, 21, 22, 23])
        self.assertEqual(len(picked), 3)
        self.assertEqual([role for role in picked if role_team(role) == 0], [1])
        self.assertEqual(len([role for role in picked if role_team(role) == 1]), 2)

    def test_missing_slots_stay_empty(self) -> None:
        picks = BluffHarness(pool=[1, 21]).run(self.body)
        self.assertEqual(len([p for p in picks if p > 0]), 2)
        self.assertEqual(picks.count(0), 1, picks)

    def test_empty_slots_clear_previous_roll(self) -> None:
        harness = BluffHarness(pool=[1])
        harness.scope["g_bluffPick"].set(0, 30)
        harness.scope["g_bluffPick"].set(1, 31)
        harness.scope["g_bluffPick"].set(2, 32)
        self.assertEqual(harness.run(self.body), [2, 0, 0])

    def test_never_picks_roles_in_play(self) -> None:
        picked = self.roles(pool=[1, 2, 3, 4, 5, 6], in_play=(1, 3, 5))
        for role in picked:
            self.assertNotIn(role, (1, 3, 5), picked)

    def test_in_play_townsfolk_do_not_free_outsider_slots(self) -> None:
        # 3 个镇民全在场 → 只剩 1 个不在场镇民 + 1 个外来者，第 3 格留空。
        picks = BluffHarness(pool=[1, 2, 3, 4, 21], in_play=(1, 2, 3)).run(self.body)
        self.assertEqual(len([p for p in picks if p > 0]), 2)
        self.assertEqual(picks.count(0), 1, picks)
        roles = [p - 1 for p in picks if p > 0]
        self.assertEqual([role for role in roles if role_team(role) == 1], [21])

    def test_never_picks_roles_outside_board_pool(self) -> None:
        # 官方剧本 1 只用内置 0..300：301..500 即使还留在 g_boardRole 里也不能被抽到。
        picked = self.roles(pool=[1, 2, 3, 350, 360], board=1)
        self.assertEqual(sorted(picked), [1, 2, 3])

    def test_custom_script_allows_custom_roles(self) -> None:
        picked = self.roles(pool=[350, 351, 352, 353], board=7)
        self.assertEqual(len(picked), 3)
        for role in picked:
            self.assertGreaterEqual(role, 301)

    def test_dlc_board_allows_dlc_roles(self) -> None:
        picked = self.roles(pool=[600, 501, 502, 503, 350], board=60)
        self.assertEqual(len(picked), 3)
        for role in picked:
            self.assertTrue(role >= 501 or role <= 300, picked)
        self.assertNotIn(350, picked)

    def test_picks_are_distinct_even_with_duplicate_pool_entries(self) -> None:
        picked = self.roles(pool=[1, 1, 2, 2, 3, 3, 4, 4])
        self.assertEqual(len(picked), 3)
        self.assertEqual(len(picked), len(set(picked)))

    def test_blacklisted_roles_are_skipped(self) -> None:
        picked = self.roles(pool=[14, 38, 83, 104, 118, 136, 152, 169, 1, 2, 3])
        for role in picked:
            self.assertNotIn(role, (14, 38, 83, 104, 118, 136, 152, 169), picked)

    def test_magician_is_never_drawn_from_random_pool(self) -> None:
        # 【魔术师（136）】（用户 2026-12-26）：剧本里有、本局也不在场，但随机池不再抽到它；
        # 换多个随机种子确认不是碰巧没抽中。
        pool = [136, 137, 138, 139, 1, 2, 3]
        for seed in range(20):
            picked = self.roles(pool=pool, seed=seed)
            self.assertNotIn(136, picked, (seed, picked))
            self.assertEqual(len(picked), 3, (seed, picked))

    def test_cognitive_roles_are_skipped_in_official_board(self) -> None:
        picked = self.roles(pool=[1, 2, 3, 4], cog=(4,))
        self.assertNotIn(4, picked)

    def test_only_townsfolk_and_outsiders_are_candidates(self) -> None:
        picked = self.roles(pool=MINIONS + DEMONS + [1, 2], board=1)
        self.assertEqual(len(picked), 2)
        for role in picked:
            self.assertIn(role_team(role), (0, 1), picked)


class BluffRollStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def test_roll_checks_board_pool_and_in_play(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_BluffRoll")
        self.assertIn("BOTC_RoleAllowedOnBoard(b, r)", body)
        self.assertIn("BOTC_RoleInPlay(r)", body)
        self.assertNotIn("BOTC_AtheistOn", body)

    def test_roll_order_is_townsfolk_then_outsider(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_BluffRoll")
        townsfolk = body.index("if (g_bfB[k] != 0)")
        outsider = body.index("if (g_bfB[k] != 1)")
        self.assertLess(townsfolk, outsider)
        # 没有第三段补齐：外来者那段之后直接进入渲染。
        tail = body[outsider:]
        self.assertEqual(tail.count("g_bfB[k] !="), 1)
        self.assertIn("BOTC_BluffRender();", tail)

    def test_all_bluff_entrypoints_share_one_roll(self) -> None:
        ask = function_body(self.text, self.clean, "BOTC_BluffAskRoll")
        manual = function_body(self.text, self.clean, "BOTC_MBluffRoll")
        spec = function_body(self.text, self.clean, "BOTC_SpecBluffRoll")
        self.assertIn("BOTC_BluffRoll();", ask)
        self.assertIn("BOTC_BluffRoll();", manual)
        self.assertIn("BOTC_MBluffRoll();", spec)

    def test_prototypes_and_helpers_exist(self) -> None:
        self.assertIn("int    BOTC_BluffPickCount ();", self.clean)
        self.assertIn("bool   BOTC_BluffPickReady ();", self.clean)
        count_body = function_body(self.text, self.clean, "BOTC_BluffPickCount")
        self.assertIn("BOTC_BluffRoleValid(g_bluffPick[i])", count_body)


class BluffManualPickTests(unittest.TestCase):
    """随机池黑名单只作用在抽取处；手动选择 / 手动发送仍可选中魔术师（136）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.standard = strip_comments(function_body(cls.text, cls.clean, "BOTC_RsStandardRole"))
        cls.selectable = strip_comments(function_body(cls.text, cls.clean, "BOTC_RsSelectableRole"))
        cls.valid = strip_comments(function_body(cls.text, cls.clean, "BOTC_BluffRoleValid"))

    def bluff_role_valid(self, v: int) -> bool:
        """真实执行 BOTC_BluffRoleValid → BOTC_RsSelectableRole → BOTC_RsStandardRole。"""

        def standard(r):
            return run_function_body(self.standard, {}, {}, ["r"], [r])

        def selectable(r):
            return run_function_body(
                self.selectable,
                {},
                {"BOTC_RsStandardRole": standard, "BOTC_RoleIsCustom": lambda x: False},
                ["r"],
                [r],
            )

        return run_function_body(self.valid, {}, {"BOTC_RsSelectableRole": selectable}, ["v"], [v])

    def test_manual_selection_accepts_magician(self) -> None:
        # 手动选角 / 手动发送只校验 BOTC_BluffRoleValid：136（1 基 = 137）必须照旧可选。
        self.assertTrue(self.bluff_role_valid(137))
        self.assertTrue(self.bluff_role_valid(1))

    def test_blacklist_only_lives_in_the_draw(self) -> None:
        roll = function_body(self.text, self.clean, "BOTC_BluffRoll")
        self.assertIn("if (r == 136) {", roll)
        # 手动选角面板（模式 29 / 50）不得跟着排除魔术师。
        manual = function_body(self.text, self.clean, "BOTC_PickModeRoleAllowed")
        self.assertNotIn("r == 136", manual)
        self.assertIn("return BOTC_BluffRoleValid(r + 1);", manual)
        self.assertIn("BOTC_BluffRoleValid(r + 1) && BOTC_RoleTeam(r) <= 1", manual)


class BluffEmptySlotDownstreamTests(unittest.TestCase):
    """留空后：显示、文本拼接、长度判断都不能崩，也不能把 0 当角色发出去。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.clean = mask_galaxy_comments_and_strings(cls.text)

    def body(self, name: str) -> str:
        return function_body(self.text, self.clean, name)

    def test_slot_write_blanks_empty_slot(self) -> None:
        body = self.body("BOTC_BluffSlotWrite")
        guard = body.index("if (!BOTC_BluffRoleValid(v))")
        self.assertIn("botc_blank.dds", body[guard:])
        self.assertIn("return;", body[guard:])
        # 空白分支必须在读 g_roleName / BOTC_IconName 之前返回。
        self.assertLess(guard, body.index("BOTC_IconName(v - 1)"))

    def test_role_names_skips_empty_slot(self) -> None:
        body = self.body("BOTC_BluffRoleNames")
        self.assertIn("if (!BOTC_BluffRoleValid(v))", body)
        self.assertIn("continue;", body)
        self.assertIn('if (s != "")', body)
        self.assertNotIn("g_roleName[r1 - 1] +", body)

    def test_give_to_accepts_partial_slots(self) -> None:
        body = self.body("BOTC_BluffGiveTo")
        self.assertNotIn("!BOTC_BluffRoleValid(r1) || !BOTC_BluffRoleValid(r2)", body)
        self.assertIn("if (n <= 0)", body)
        self.assertIn("v = 0;", body)
        self.assertIn("BOTC_BluffSlotWrite(who, i, v);", body)

    def test_send_entries_require_at_least_one_slot(self) -> None:
        for name in (
            "BOTC_BluffSendAt",
            "BOTC_BluffSendStart",
            "BOTC_BluffSendToDemons",
            "BOTC_BluffSendToAllMinions",
            "BOTC_BluffSendToAllLunatics",
            "BOTC_BluffSendToAllHermits",
            "BOTC_BluffAskSend",
        ):
            body = self.body(name)
            self.assertIn("BOTC_BluffPickReady()", body, name)
            self.assertNotIn("请先把 3 个不在场身份选满", body, name)

    def test_manual_panels_accept_partial_selection(self) -> None:
        for name in ("BOTC_MBluffSend", "BOTC_SpecBluffSend"):
            body = self.body(name)
            self.assertIn("BOTC_BluffRoleValid(v)", body, name)
            self.assertIn("pickN <= 0", body, name)
            self.assertNotIn("请先把 3 个不在场身份选满", body, name)

    def test_send_to_demons_skips_empty_slot_in_validation(self) -> None:
        body = self.body("BOTC_BluffSendToDemons")
        head = body[body.index("for (i = 0; i < 3; i += 1)") :]
        self.assertIn("if (g_bluffPick[i] == 0) {", head[:200])
        self.assertIn("continue;", head[:260])


if __name__ == "__main__":
    unittest.main()
