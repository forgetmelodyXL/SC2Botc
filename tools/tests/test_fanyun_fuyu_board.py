"""【翻云覆雨（板 21）】固定板、灯神归属词条、无神论随机配板与方古 × 红唇回归。

覆盖用户 2026-12-23 的确定口径：
    · 板 21 = 翻云覆雨，25 个角色（镇民 13 / 外来者 5 / 爪牙 4 / 恶魔 3），槽位顺序按方案文档；
    · 民间剧本页第 9 格（slot 9）进入板 21；封面 256×256、32bpp BGRA、未压缩、单 mip；
    · 灯神（176）作为板 21 的传奇角色默认开启，开局后不能再通过「添加传奇角色」面板加入；
    · 隐士 4 条可选规则做成 4 条相克词条，归属灯神，但灯神不写成配对角色；
    · 无神论局随机配板 0 邪恶；其余剧本的邪恶名额计算不变；
    · 无神论局发给说书人的配板提示只保留一条（2026-12-24，其余两句已删除）；
    · 方古传刀导致的方古死亡，红唇女郎不继承（只做核对 + 回归锚点，不改脚本）。
"""

import re
import struct
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from asset_guard import read_asset  # noqa: E402 - 需要先补 sys.path
from galaxy_lite import run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
DDS = PROJECT_ROOT / "assets" / "game" / "botc_board_fanyun.dds"
SOURCE_PNG = PROJECT_ROOT / "assets" / "source" / "board_21_fanyun_fuyu.png"


def function_body(text: str, name: str) -> str:
    """定位函数定义（跳过原型声明），返回到行首 } 为止的函数体。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = text.index(needle, pos)
        line_end = text.index("\r\n", pos)
        if text[line_end - 1] == "{":
            start = text.rindex("\n", 0, pos) + 1
            return text[start:text.find("\r\n}", line_end)]
        pos = line_end


def body_only(text: str, name: str) -> str:
    """去掉函数签名，只留最外层大括号里的语句（给 galaxy_lite 执行用）。"""
    full = function_body(text, name)
    return full[full.index("{") + 1:]


class FanyunBoardDataTests(unittest.TestCase):
    """板号 / 板名 / 角色集合 / 分类 / 槽位。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")

    def board_roles(self, board: int) -> list[int]:
        pattern = rf"g_boardRole\[\({board} \* 256\) \+ (\d+)\] = (\d+);"
        found = {
            int(i): int(r)
            for i, r in re.findall(pattern, self.text)
            if int(i) < 256
        }
        return [found[i] for i in range(len(found))]

    def test_board_name_and_slot(self) -> None:
        self.assertIn('if (b == 21) {\r\n        return "翻云覆雨";', function_body(self.text, "BOTC_BoardName"))
        slot = function_body(self.text, "BOTC_BoardAtSlot")
        # 合并后槽位：9 = 18 毕业考试、10 = 19 环首奇景、11 = 20 长夜险恶、12 = 21 翻云覆雨
        self.assertIn("if (slot == 12) {\r\n            return 21;", slot)
        for neighbour in ("if (slot == 9) {\r\n            return 18;",
                          "if (slot == 10) {\r\n            return 19;",
                          "if (slot == 11) {\r\n            return 20;"):
            self.assertIn(neighbour, slot)
        # 第 12 格不能和既有 0..8 冲突
        for used in ("return -1;", "return 4;", "return 5;", "return 6;",
                     "return 8;", "return 9;", "return 11;", "return 12;", "return 13;"):
            self.assertEqual(slot.count(used), 1, used)

    def test_role_count_and_classification(self) -> None:
        roles = self.board_roles(21)
        self.assertEqual(len(roles), 25)
        self.assertIn("g_boardRoleN[21] = 25;", self.text)
        teams = {
            5: 0, 24: 0, 49: 0, 48: 0, 55: 0, 56: 0, 30: 0, 26: 0,
            27: 0, 25: 0, 136: 0, 74: 0, 83: 0,
            174: 1, 15: 1, 14: 1, 38: 1, 35: 1,
            19: 2, 65: 2, 84: 2, 67: 2,
            69: 3, 45: 3, 68: 3,
        }
        self.assertEqual(sorted(roles), sorted(teams))
        counts = [0, 0, 0, 0]
        for r in roles:
            counts[teams[r]] += 1
        self.assertEqual(counts, [13, 5, 4, 3])

    def test_slot_order_matches_plan_table(self) -> None:
        self.assertEqual(
            self.board_roles(21),
            [5, 24, 49, 48, 55, 56, 30, 26, 27, 25, 136, 74, 83,
             174, 15, 14, 38, 35, 19, 65, 84, 67, 69, 45, 68],
        )

    def test_legacy_djinn_default_on(self) -> None:
        self.assertIn("g_boardLegacyN[21] = 1;", self.text)
        self.assertIn("g_boardLegacy[(21 * 8) + 0] = 176;", self.text)
        body = function_body(self.text, "BOTC_LegacyApply")
        self.assertIn("g_legacyOn[g_boardLegacy[(b * 8) + i]] = true;", body)
        # 176 不在内置剧本的默认关闭名单里
        for forced_off in ("g_legacyOn[176] = false;",):
            self.assertNotIn(forced_off, body)

    def test_cover(self) -> None:
        self.assertIn('return "botc_board_fanyun.dds";', function_body(self.text, "BOTC_BoardPic"))


class FanyunCoverTests(unittest.TestCase):
    def test_cover_is_256_bgra_uncompressed_single_mip(self) -> None:
        self.assertTrue(DDS.is_file(), "缺少 21 号剧本封面")
        data = read_asset(DDS)
        self.assertEqual(data[:4], b"DDS ")
        _, _, height, width = struct.unpack("<4I", data[4:20])
        self.assertEqual((width, height), (256, 256))
        self.assertEqual(struct.unpack_from("<I", data, 28)[0], 0)    # 单 mip
        self.assertEqual(struct.unpack_from("<I", data, 84)[0], 0)    # 未压缩
        self.assertEqual(struct.unpack_from("<I", data, 88)[0], 32)   # BGRA 32 位
        self.assertEqual(len(data), 128 + 256 * 256 * 4)

    def test_source_png_tracked(self) -> None:
        self.assertTrue(SOURCE_PNG.is_file(), "缺少 21 号剧本源图")


class FanyunDjinnJinxTests(unittest.TestCase):
    """隐士 4 条可选规则：4 条相克词条，归属灯神，灯神不参与配对。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")

    def test_count_and_entries(self) -> None:
        # 2026-12-24：157 → 211（合并灯神 · 隐士重复条目 + 补 55 条缺失相克），
        # 归属灯神的词条仍是 153–155 三条。
        self.assertIn("g_jinxCount = 211;", self.text)
        for i in (153, 154, 155):
            self.assertIn(f"g_jinxA[{i}] = 174;", self.text)
            self.assertIn(f"g_jinxOwner[{i}] = 176;", self.text)
            for field in ("g_jinxText", "g_jinxText2", "g_jinxText3"):
                self.assertIn(f"{field}[{i}] =", self.text)
        self.assertIn("g_jinxB[153] = 14;", self.text)
        self.assertIn("g_jinxB[154] = 38;", self.text)
        self.assertIn("g_jinxB[155] = -1;", self.text)
        # 重复的「隐士 × 通用规则」第二版已删，156 起是补进来的新条目。
        self.assertNotIn("g_jinxOwner[156] = 176;", self.text)

    def test_djinn_never_paired(self) -> None:
        for field in ("g_jinxA", "g_jinxB"):
            self.assertNotRegex(self.text, rf"{field}\[\d+\] = 176;")

    def test_entries_are_registered_and_visible(self) -> None:
        body = function_body(self.text, "BOTC_JinxShown")
        self.assertIn("g_jinxOwner[i] >= 0", body)
        self.assertIn("BOTC_JinxRoleShown(g_jinxA[i])", body)
        self.assertIn("BOTC_JinxRoleShown(g_jinxB[i])", body)
        role_shown = function_body(self.text, "BOTC_JinxRoleShown")
        self.assertIn("if (r < 0)", role_shown)
        self.assertIn("g_legacyOn[r]", role_shown)
        render = function_body(self.text, "BOTC_JinxRender")
        self.assertIn("BOTC_JinxShown(i)", render)
        self.assertIn("BOTC_JinxTitle(i)", render)
        page = function_body(self.text, "BOTC_JinxPageCount")
        self.assertIn("BOTC_JinxShown(i)", page)

    def test_generic_rule_title(self) -> None:
        title = function_body(self.text, "BOTC_JinxTitle")
        self.assertIn('" × 通用规则"', title)
        self.assertIn('" · "', title)

    def test_hermit_rules_wording(self) -> None:
        self.assertIn("隐士要么以为自己是镇民（通过酒鬼能力）", self.text)
        self.assertIn("仅保留「恶魔知道你是疯子以及你在每个夜晚选择了哪些玩家」", self.text)
        self.assertIn("欺骗隐士本人", self.text)
        # 2026-12-24 合并 155 / 156：同一句通用规则只留一条，两句原本分属两版的内容都在这一条里。
        self.assertIn("从镇民转变为恶魔，或者反过来，并且可以欺骗该名玩家阵营发生了变化。", self.text)
        self.assertIn("欺骗该名玩家阵营发生了变化", self.text)


class FanyunLegacyBoundaryTests(unittest.TestCase):
    """灯神默认开启、开局后不能再中途添加。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")

    def test_board_legacy_panel_lists_djinn(self) -> None:
        body = function_body(self.text, "BOTC_LegacyPanelRender")
        listing = function_body(self.text, "BOTC_LegListRole")
        self.assertIn("g_boardLegacy[(g_board * 8) + idx]", listing)
        self.assertIn("BOTC_LegListRole(idx)", body)
        self.assertIn("g_legacyOn[r]", body)

    def test_panel_button_hidden_after_start(self) -> None:
        body = function_body(self.text, "BOTC_BsBtnRender")
        self.assertIn("if (g_started || g_boardOpen) {", body)
        hidden = body.index("DialogSetVisible(g_legBtnDlg, PlayerGroupAll(), false);")
        started = body.index("if (g_started || g_boardOpen) {")
        self.assertLess(hidden, started)

    def test_midgame_panel_never_offers_djinn(self) -> None:
        body = function_body(self.text, "BOTC_LegacyPanelRender")
        # 2026-12-24：中途添加改为白名单（177 天使 + 183 小提琴手），灯神 176 不在其中。
        # 2026-12-25：面板改为统一走 BOTC_LegListRole()，白名单在它里面转发给 BOTC_LegMidRole()。
        self.assertIn("r = BOTC_LegListRole(idx);", body)
        listing = function_body(self.text, "BOTC_LegListRole")
        self.assertIn("return BOTC_LegMidRole(idx);", listing)
        self.assertNotIn("n = 177 + idx;", body)
        self.assertNotIn("176", body)


class AtheistRandomDealTests(unittest.TestCase):
    """无神论 + 随机配板：0 邪恶；其余剧本邪恶名额不变。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")
        cls.body = body_only(cls.text, "BOTC_DealEvilRoleCount")

    def evil_slots(self, atheist: bool, base_mc: int) -> int:
        return run_function_body(
            self.body,
            {"g_athDeal": atheist},
            {},
            params=["baseMc"],
            args=[base_mc],
        )

    def test_atheist_never_deals_evil(self) -> None:
        for _ in range(200):
            base_mc = __import__("random").randint(0, 5)
            self.assertEqual(self.evil_slots(True, base_mc), 0)

    def test_non_atheist_unchanged(self) -> None:
        for base_mc in range(0, 6):
            self.assertEqual(self.evil_slots(False, base_mc), base_mc + 1)

    def test_deal_gates_demon_and_minion_picks(self) -> None:
        deal = function_body(self.text, "BOTC_Deal")
        gate = deal.index("BOTC_DealEvilRoleCount(mc) == 0")
        demon_pick = deal.index("pick = BOTC_PickBoardRole(3);")
        minion_pick = deal.index("pick = BOTC_PickBoardRole(2);")
        self.assertLess(gate, demon_pick)
        self.assertLess(gate, minion_pick)
        branch = deal[gate:demon_pick]
        self.assertIn("demonPick = -1;", branch)
        self.assertIn("mc = 0;", branch)
        self.assertIn("BOTC_DealLoadPlayers(n);", branch)

    def test_bounty_hunter_skipped_in_atheist_game(self) -> None:
        deal = function_body(self.text, "BOTC_Deal")
        # 2026-12-28：配板收尾不再自动转；无神论局在首夜黄昏这一步同样跳过。
        setup = function_body(self.text, "BOTC_SetupAdjustRun")
        dusk = function_body(self.text, "BOTC_BountyFirstDuskBegin")
        self.assertNotIn("BOTC_BountySetupEvil", setup)
        self.assertIn("if (BOTC_AtheistOn()) {", dusk)
        self.assertIn("BOTC_SetupAdjustRun(oc);", deal)

    def test_single_atheist_teller_notice(self) -> None:
        # 2026-12-24：无神论局只留一条配比提示（统一由 BOTC_CompPlanBuild 播报），
        #   钉入 83 与换掉邪恶座位都不再各发一条私聊（动作不变，只是不再重复播报）。
        deal = function_body(self.text, "BOTC_Deal")
        plan = function_body(self.text, "BOTC_CompPlanBuild")
        setup = function_body(self.text, "BOTC_SetupAdjustRun")
        self.assertEqual(
            plan.count("无神论者本局在场 → 不发放恶魔与爪牙，全部座位发放善良角色"), 1
        )
        self.assertNotIn('BOTC_PmStore(g_teller, "【配比】无神论者', deal)
        self.assertNotIn("【配比】无神论者（83）本局在场。", deal)
        self.assertNotIn("爪牙和恶魔的座位已换成不在场的善良角色", deal + setup)


class FangGuScarletRegressionTests(unittest.TestCase):
    """方古传刀导致的方古死亡，红唇女郎不继承。

    现状结论：成立，且不是红唇分支特判，而是通用顺序保证 ——
    BOTC_FangGuResolve 先把外来者改成新方古（同一座位写 68），再给老方古记死亡；
    BOTC_DemonGoneCheck 在「场上还有活着的恶魔」时直接返回，新的方古活着，红唇路径根本不会进入。
    本用例只锁定这个顺序与守卫，不改脚本。
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SCRIPT.read_bytes().decode("utf-8-sig")

    def test_new_demon_written_before_old_fanggu_death(self) -> None:
        body = function_body(self.text, "BOTC_FangGuResolve")
        new_demon = body.index("BOTC_SetSeatRole(g_teller, q, 68);")
        old_death = body.index("BOTC_MarkDeathByTok(p, 64);")
        self.assertLess(new_demon, old_death)

    def test_living_demon_guard_precedes_scarlet(self) -> None:
        body = function_body(self.text, "BOTC_DemonGoneCheck")
        living = body.index("if (!BOTC_SeatDead(q)) {\r\n                return false;")
        scarlet = body.index("if (BOTC_ScarletCheck()) {")
        self.assertLess(living, scarlet)

    def test_scarlet_refuses_when_any_demon_alive(self) -> None:
        body = function_body(self.text, "BOTC_ScarletCheck")
        self.assertIn("场上还有活着的恶魔：还轮不到红唇女郎", body)
        guard = body.index("if (BOTC_RoleTeam(BOTC_SeatTrueRole(q)) == 3) {")
        collect = body.index("if (BOTC_AbilityWorks(q, 19)) {")
        self.assertLess(guard, collect)


if __name__ == "__main__":
    unittest.main()
