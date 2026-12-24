"""亡骨魔（69）× 主谋（42）相克：亡骨魔死亡后，被他杀死的主谋仍保留能力。

2026-12-24 用户口径（角色页原文）：
    · 亡骨魔【规则细节】「相克规则 · 主谋：如果亡骨魔死亡，被亡骨魔杀死的主谋依然保留能力。」
    · 【提示标记 · 保留能力】移除时机「亡骨魔死亡或离场，或被标记的玩家角色不再是爪牙角色时移除。」
      主谋这条相克是它的唯一例外。
    · 【提示标记 · 中毒】仍按「亡骨魔死亡或离场」移除 —— 只有 79 保留能力要留下，81 中毒照收。

BOTC_SourceGoneCleanup 是按来源角色扫全场 token 的大函数，无法在不重复实现逻辑的
前提下单独跑完；这里用结构断言锁住 79 的例外分支，并锁住 BOTC_CheckWin 里
「死亡主谋带 79 → 加时」的判定入口。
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

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

MASTERMIND = 42
VIGORMORTIS = 69
KEEP_TOKEN = 79
POISON_TOKEN = 81


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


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


def raw_body(source: str, name: str) -> str:
    start, end = function_span(source, name)
    return source[start:end]


class VigormortisMastermindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = load_script()
        cls.cleanup = raw_body(cls.source, "BOTC_SourceGoneCleanup")
        cls.checkwin = raw_body(cls.source, "BOTC_CheckWin")

    def test_keep_ability_token_is_kept_for_mastermind(self) -> None:
        guard = f"if (t == {KEEP_TOKEN} && BOTC_SeatTrueRole(i) == {MASTERMIND})"
        self.assertIn(guard, self.cleanup)
        # 例外必须在真正清 token 的那一行之前生效。
        self.assertLess(
            self.cleanup.index(guard),
            self.cleanup.index("g_tokOn[(((g_teller * 14) + i) * 256) + t] = false;"),
        )

    def test_keep_ability_token_is_still_source_gone(self) -> None:
        # 79 仍然在「随来源离场」表里，只是对主谋开了例外 —— 不能被误删出表。
        gone = raw_body(self.source, "BOTC_TokGoneWithSource")
        self.assertIn(f"if (t == {KEEP_TOKEN} || t == {POISON_TOKEN})", gone)

    def test_poison_token_still_cleared(self) -> None:
        # 81「中毒（亡骨魔）」仍按页面移除时机收掉，例外只针对 79。
        self.assertNotIn(f"t == {POISON_TOKEN} && BOTC_SeatTrueRole(i) == {MASTERMIND}", self.cleanup)

    def test_checkwin_counts_dead_mastermind_with_token(self) -> None:
        # BOTC_CheckWin 的主谋分支：死亡主谋带 79 时不能 continue 掉。
        self.assertIn(
            "if (BOTC_SeatDead(q) && !g_tokOn[(((g_teller * 14) + q) * 256) + 79]) {",
            self.checkwin,
        )
        self.assertIn("g_mmExtra = true;", self.checkwin)

    def test_vigormortis_still_requires_a_living_source_for_night_actions(self) -> None:
        # 79 保留的只是主谋的被动胜利能力；夜间行动那条仍要求亡骨魔活着（页面【角色简介】）。
        keeps = raw_body(self.source, "BOTC_KeepsAbilityAlive")
        self.assertIn("v = BOTC_AbilitySeat(69);", keeps)
        self.assertIn("BOTC_SeatDead(v)", keeps)


if __name__ == "__main__":
    unittest.main()
