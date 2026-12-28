"""随机配板 · 两套路径口径一致（2026-12-24 审计收口）。

用户口径（本轮把审计清单 15 条一次修完）：
  · 设置调整（堤丰之首爪牙数 / 邻座重排 / 无神论纯善良 / 巡山人→落难少女 /
    唱诗男孩→国王 / 气球驾驶员×提线木偶 / 卡扎力 / 召唤师 / 隐士名额）只保留一份实现，
    随机一键发牌与手动配板【随机选择】都走 BOTC_CompPlanBuild / BOTC_SetupAdjustRun；
  · 提示只播实际生效的调整：夹断、上限、未生效都要说清楚，不允许先播随机值再播调整值；
    配比汇总只留收尾后的「【配比】实际发放」一条，不再播「【配比】最终」；
  · 军团局配比不被后面的 maxOc 重算覆盖；外来者兜底走统一抽取；自定义 +N 爪牙不被发座覆盖；
  · 提线木偶移动时交换两格真实身份；早退回滚魔典并给「本次发牌未完成」；
  · 毕业考试（18）纯手动：手动配板链路一条配比提示都不播，其它剧本口径不变。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），接线用原文断言锁定。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str) -> str:
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return source[opening + 1:closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def clean_body(body: str) -> str:
    """去掉 // 注释，保留字符串字面量（galaxy_lite 不跳过注释）。"""
    out = []
    i = 0
    size = len(body)
    while i < size:
        ch = body[i]
        if ch == '"':
            j = i + 1
            while j < size:
                if body[j] == "\\":
                    j += 2
                    continue
                if body[j] == '"':
                    break
                j += 1
            out.append(body[i:j + 1])
            i = j + 1
            continue
        if ch == "/" and i + 1 < size and body[i + 1] == "/":
            while i < size and body[i] != "\n":
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


CP_INPUTS = (
    "g_cpBaseTc", "g_cpBaseOc", "g_cpBaseMc", "g_cpAth", "g_cpLegion", "g_cpTyphon",
    "g_cpXaan", "g_cpBaron", "g_cpGfOn", "g_cpGfPlus", "g_cpFanggu", "g_cpWanggu",
    "g_cpTaotie", "g_cpZhaishiren", "g_cpBalloon", "g_cpHermit", "g_cpHermitPool",
    "g_cpSentOn", "g_cpSentAdj", "g_cpKazOut", "g_cpOutPool",
)


class _PlanEnv:
    """BOTC_CompPlanReset / Note / Build / Flush 的最小执行环境。"""

    def __init__(self, **inputs) -> None:
        self.scope = {name: 0 for name in CP_INPUTS}
        self.scope.update({
            "g_cpOc": 0, "g_cpTc": 0, "g_cpMc": 0, "g_cpGoodSeats": 0,
            "g_cpOutCapped": False, "g_cpMsg": "",
            "g_cpMsgHead": True,
        })
        for key, value in inputs.items():
            self.scope[key] = value
        self.stored = []
        self.funcs = {
            "IntToString": str,
            "BOTC_PmStore": self._store,
            "BOTC_CompPlanNote": self._note,
            "BOTC_BoardManualOnly": lambda: False,
        }

    def _note(self, text) -> None:
        if not text:
            return
        if self.scope["g_cpMsgHead"]:
            self.scope["g_cpMsg"] = text
            self.scope["g_cpMsgHead"] = False
        else:
            self.scope["g_cpMsg"] = self.scope["g_cpMsg"] + "；" + text

    def _store(self, who, text) -> None:
        self.stored.append((who, text))


class CompPlanBehaviourTests(unittest.TestCase):
    """共用配比计算：数额、夹断与提示都只看最终值。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.reset = clean_body(function_body(cls.text, "BOTC_CompPlanReset"))
        cls.build = clean_body(function_body(cls.text, "BOTC_CompPlanBuild"))
        cls.flush = clean_body(function_body(cls.text, "BOTC_CompPlanFlush"))

    def plan(self, n: int, **inputs):
        env = _PlanEnv(**inputs)
        run_function_body(self.reset, env.scope, env.funcs)
        for key, value in inputs.items():
            env.scope[key] = value
        run_function_body(self.build, env.scope, env.funcs, params=["n"], args=[n])
        return env.scope

    def test_ath_deal_gets_pure_good_seats(self) -> None:
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseMc=1, g_cpAth=True)
        self.assertEqual(out["g_cpMc"], 0)
        self.assertEqual(out["g_cpGoodSeats"], 9)
        self.assertEqual(out["g_cpOc"] + out["g_cpTc"], 9)
        self.assertIn("无神论者本局在场", out["g_cpMsg"])

    def test_legion_good_seats_follow_legion_count(self) -> None:
        # 旧缺陷：军团分支算好的 gd 被后面的 maxOc = n - mc - 1 重算成 11
        out = self.plan(12, g_cpBaseOc=0, g_cpBaseMc=2, g_cpLegion=9)
        self.assertEqual(out["g_cpGoodSeats"], 3)
        self.assertEqual(out["g_cpTc"], 3)
        self.assertEqual(out["g_cpMc"], 0)
        out1 = self.plan(12, g_cpBaseOc=1, g_cpBaseMc=2, g_cpLegion=9)
        self.assertEqual(out1["g_cpTc"], 2)
        self.assertIn("军团 9 名", out1["g_cpMsg"])

    def test_baron_and_balloon_stack_before_single_clamp(self) -> None:
        out = self.plan(6, g_cpBaseOc=1, g_cpBaseTc=3, g_cpBaseMc=1,
                        g_cpBaron=True, g_cpBalloon=True)
        self.assertEqual(out["g_cpOc"], 4)      # 1 + 2 + 1
        self.assertEqual(out["g_cpTc"], 0)      # 善良座位 4，全部被外来者占满
        self.assertEqual(out["g_cpOc"], out["g_cpGoodSeats"])
        self.assertIn("男爵在场", out["g_cpMsg"])
        self.assertIn("气球驾驶员在场", out["g_cpMsg"])
        self.assertEqual(out["g_cpOc"] + out["g_cpTc"], out["g_cpGoodSeats"])

    def test_oc_clamped_by_physical_seats_is_announced(self) -> None:
        out = self.plan(5, g_cpBaseOc=0, g_cpBaseTc=3, g_cpBaseMc=1,
                        g_cpBaron=True, g_cpGfOn=True, g_cpGfPlus=True,
                        g_cpBalloon=True, g_cpSentOn=True, g_cpSentAdj=1)
        self.assertEqual(out["g_cpOc"], out["g_cpGoodSeats"])
        self.assertIn("超过善良座位上限", out["g_cpMsg"])

    def test_pool_shortage_reports_final_value(self) -> None:
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1,
                        g_cpBaron=True, g_cpOutPool=1)
        self.assertEqual(out["g_cpOc"], 1)
        self.assertTrue(out["g_cpOutCapped"])
        self.assertIn("当前剧本可分配的外来者不足：4 → 1", out["g_cpMsg"])

    def test_hermit_without_other_outsiders_keeps_count(self) -> None:
        out = self.plan(7, g_cpBaseOc=0, g_cpBaseTc=5, g_cpBaseMc=1,
                        g_cpHermit=True, g_cpHermitPool=False)
        self.assertEqual(out["g_cpOc"], 0)
        self.assertEqual(out["g_cpTc"], 5)
        self.assertIn("外来者 -0", out["g_cpMsg"])
        out2 = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1,
                         g_cpHermit=True, g_cpHermitPool=True)
        self.assertEqual(out2["g_cpOc"], 1)
        self.assertEqual(out2["g_cpTc"], 6)

    def test_kaz_out_override_keeps_rolled_number_only(self) -> None:
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1,
                        g_cpKazOut=1, g_cpBaron=True, g_cpBalloon=True)
        self.assertEqual(out["g_cpOc"], 1)
        self.assertEqual(out["g_cpTc"], 6)
        self.assertIn("不再叠加", out["g_cpMsg"])
        self.assertNotIn("男爵在场", out["g_cpMsg"])

    def test_typhon_adds_one_minion(self) -> None:
        out = self.plan(10, g_cpBaseOc=0, g_cpBaseTc=6, g_cpBaseMc=2, g_cpTyphon=True)
        self.assertEqual(out["g_cpMc"], 3)
        self.assertEqual(out["g_cpGoodSeats"], 6)

    def test_flush_only_announces_applied_adjustments(self) -> None:
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1,
                        g_cpBaron=True, g_cpOutPool=3)
        self.assertEqual(out["g_cpOc"], 3)
        self.assertEqual(out["g_cpTc"], 4)
        env = _PlanEnv()
        env.scope.update(out)
        run_function_body(self.flush, env.scope, env.funcs, params=["who"], args=[2])
        texts = [text for _, text in env.stored]
        # 收尾链路只剩「实际生效的设置调整」一条；配比汇总交给 BOTC_CompFinalActual 的「实际发放」
        self.assertEqual(len(texts), 1)
        self.assertTrue(texts[0].startswith("【配比】男爵在场"))
        self.assertIn("当前剧本可分配的外来者不足：4 → 3", texts[0])
        self.assertNotIn("最终", texts[0])
        self.assertNotIn("实际发放", texts[0])

    def test_flush_stays_silent_without_adjustments(self) -> None:
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1)
        env = _PlanEnv()
        env.scope.update(out)
        run_function_body(self.flush, env.scope, env.funcs, params=["who"], args=[2])
        self.assertEqual(env.stored, [])

    def test_manual_only_board_suppresses_ratio_notices(self) -> None:
        # 毕业考试（18）禁随机配板、纯手动：夹断提示与汇总一条都不播
        out = self.plan(9, g_cpBaseOc=2, g_cpBaseTc=5, g_cpBaseMc=1,
                        g_cpBaron=True, g_cpOutPool=1)
        self.assertIn("当前剧本可分配的外来者不足", out["g_cpMsg"])
        env = _PlanEnv()
        env.scope.update(out)
        env.funcs["BOTC_BoardManualOnly"] = lambda: True
        run_function_body(self.flush, env.scope, env.funcs, params=["who"], args=[2])
        self.assertEqual(env.stored, [])


class TyphonSeatBlockTests(unittest.TestCase):
    """BOTC_CompTyphonBlock：邪恶连续、恶魔居中，两条路径共用。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = clean_body(function_body(load_script(), "BOTC_CompTyphonBlock"))

    def run_block(self, seat_list, scr_seat, evil_n):
        env = _Envelope()
        env.scope.add("g_seatN", len(seat_list))
        env.scope.add("g_seatList", seat_list + [-1] * (16 - len(seat_list)))
        env.scope.add("g_scrSeat", scr_seat + [-1] * (16 - len(scr_seat)))
        run_function_body(self.body, env.scope, {}, params=["evilN"], args=[evil_n])
        return env.scope.arr("g_scrSeat")[:len(seat_list)]

    def test_evil_block_is_contiguous_and_centered(self) -> None:
        seats = [4, 5, 6, 7, 8, 9, 10, 11, 12]
        scr = [5, 9, 10, 11, 12, 4, 6, 7, 8]
        out = self.run_block(seats, scr, 3)
        self.assertEqual(out[0], 5)                   # 恶魔仍在正中
        self.assertEqual(sorted(out[:3]), [4, 5, 6])  # 三名邪恶坐成一段
        self.assertEqual(sorted(out[3:]), [7, 8, 9, 10, 11, 12])

    def test_even_evil_count_takes_left_middle(self) -> None:
        seats = [4, 5, 6, 7, 8, 9]
        scr = [5, 6, 7, 8, 9, 4]
        out = self.run_block(seats, scr, 2)
        self.assertEqual(out[0], 5)
        self.assertEqual(sorted(out[:2]), [4, 5])


class _Envelope:
    """极简 Arrays 容器：Array 需要标签，这里按名字登记。"""

    def __init__(self) -> None:
        self.scope = _Dict()

    def __getitem__(self, key):
        return self.scope[key]


class _Dict(dict):
    def add(self, name, values) -> None:
        if isinstance(values, list):
            arr = Array(len(values), name)
            for i, value in enumerate(values):
                arr.set(i, value)
            self[name] = arr
        else:
            self[name] = values

    def arr(self, name):
        values = []
        i = 0
        while True:
            try:
                values.append(self[name].get(i))
            except Exception:
                break
            i += 1
            if i > 64:
                break
        return values


class SharedWiringTests(unittest.TestCase):
    """两条路径共用一份实现 + 本轮各条修复的接线。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.deal = function_body(cls.text, "BOTC_Deal")
        cls.quota = function_body(cls.text, "BOTC_RsQuotaUpdate")
        cls.apply = function_body(cls.text, "BOTC_RsApply")
        cls.random = function_body(cls.text, "BOTC_RsRandom")
        cls.open = function_body(cls.text, "BOTC_RsOpen")
        cls.setup = function_body(cls.text, "BOTC_SetupAdjustRun")
        cls.check = function_body(cls.text, "BOTC_StartCompCheck")

    def test_both_paths_share_one_setup_tail(self) -> None:
        self.assertEqual(self.text.count("void BOTC_SetupAdjustRun (int ocTarget) {"), 1)
        self.assertIn("BOTC_SetupAdjustRun(oc);", self.deal)
        self.assertIn("BOTC_SetupAdjustRun(g_rsKazOut);", self.apply)
        for call in ("BOTC_KazaliCompositionApply(ocTarget);",
                     "BOTC_SummonerInitialSetup();",
                     "BOTC_RangerEnsure();",
                     "BOTC_ChoirboyEnsure();",
                     "BOTC_MarionetteSync();"):
            with self.subTest(call=call):
                self.assertIn(call, self.setup)
                self.assertEqual(self.text.count(call), 1 if "ocTarget" in call else self.text.count(call))

    def test_manual_quota_uses_shared_planner(self) -> None:
        self.assertIn("BOTC_CompPlanBuild(n);", self.quota)
        self.assertIn("g_cpTyphon = g_rsPick[111];", self.quota)
        self.assertIn("g_cpAth = g_rsPick[83];", self.quota)
        self.assertIn("g_cpHermit = (BOTC_BoardHasRole(174) && g_hermitMinus);", self.quota)
        self.assertIn("g_cpOutPool = pool;", self.quota)
        self.assertIn("g_rsQuota[3] = 0;", self.quota)
        self.assertNotIn("maxOc", self.quota)

    def test_manual_random_announces_adjustments_and_shortfall(self) -> None:
        self.assertIn("BOTC_CompPlanFlush(g_teller);", self.random)
        self.assertIn("剧本里只能选出", self.text)
        self.assertLess(self.random.index("BOTC_RsRandomSyncOutsiders();"),
                        self.random.index("BOTC_CompPlanFlush(g_teller);"))

    def test_deal_announces_adjustments_once(self) -> None:
        self.assertEqual(self.deal.count("BOTC_CompPlanFlush(g_teller);"), 1)
        self.assertLess(self.deal.index("BOTC_CompPlanBuild(n);"),
                        self.deal.index("BOTC_CompPlanFlush(g_teller);"))

    def test_no_final_composition_line_anywhere(self) -> None:
        # 随机一键发牌与手动配板的收尾都只留「【配比】实际发放」一条汇总
        self.assertNotIn("【配比】最终", self.text)
        self.assertEqual(self.text.count("【配比】实际发放"), 1)

    def test_typhon_block_is_shared_by_both_paths(self) -> None:
        self.assertEqual(self.text.count("void BOTC_CompTyphonBlock (int evilN) {"), 1)
        self.assertIn("BOTC_CompTyphonBlock(mc + 1);", self.deal)
        self.assertIn("BOTC_CompTyphonBlock(minionN + 1);", self.apply)

    def test_risk_hermit_minus_is_seeded_in_manual_open(self) -> None:
        self.assertIn("if (BOTC_BoardHasRole(174) && g_hermitSeeded == false) {", self.open)
        self.assertIn("g_hermitMinus = (RandomInt(1, 2) == 1);", self.open)

    def test_outsider_fallback_uses_unified_pick(self) -> None:
        self.assertIn("pick = BOTC_PickBoardRoleKind(1, -1);", self.deal)
        # 旧的手写兜底（只看剧本 + 阵营 1 + 不是 38）已经删除
        self.assertNotIn("疯子只由上面的 10% 判定放入，兜底不得绕过", self.deal)

    def test_pool_count_matches_pick_filters(self) -> None:
        for marker in ("if (r == 101 && g_scrUsed[100]) {",
                       "if (r == 100 && g_scrUsed[101]) {",
                       "if (BOTC_ActorJinxUsedConflict(r)) {"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.deal)

    def test_custom_plus_minion_advances_good_seat_start(self) -> None:
        start = self.deal.index("if (crPick2 > 0) {")
        end = self.deal.index("else if (crPick2 < 0) {", start)
        branch = self.deal[start:end]
        self.assertIn("g_mark[(g_teller * 14) + g_scrSeat[mc]] = pick + 1;", branch)
        self.assertIn("pos = pos + 1;", branch)

    def test_custom_adjust_messages_follow_actual_result(self) -> None:
        self.assertIn("未生效（受善良座位上限限制）", self.deal)
        self.assertIn("未生效（剧本爪牙或镇民不足）", self.deal)
        self.assertNotIn('crAdjMsg = "外来者 +" + IntToString(crPick1)', self.deal)
        self.assertNotIn('crAdjMsg = "爪牙 +" + IntToString(crPick2)', self.deal)

    def test_atheist_pin_skips_setup_pinned_cards(self) -> None:
        start = self.deal.index("if (g_athDeal && tc > 0 && !g_scrUsed[83]) {")
        end = self.deal.index("【随机配板 · 信息类角色配额】", start)
        pin = self.deal[start:end]
        self.assertIn("r == 72 || r == 105 || r == 86 || r == 73", pin)

    def test_village_elder_always_meets_setting(self) -> None:
        start = self.deal.index("【村夫（105）】")
        end = self.deal.index("【无神论者】（用户 2026-11-12）", start)
        block = self.deal[start:end]
        self.assertNotIn("g_villRoll > 0 && tc > 0", block)
        self.assertIn("if (k < 1 + g_villRoll) {", block)
        self.assertIn("【配比】村夫在场", block)

    def test_early_abort_rolls_back_grim(self) -> None:
        abort = function_body(self.text, "BOTC_DealAbort")
        self.assertIn("g_mark[(g_teller * 14) + i] = 0;", abort)
        self.assertIn("g_scrUsed[i] = false;", abort)
        self.assertIn("g_dealConfirmed = false;", abort)
        self.assertIn("本次发牌未完成", abort)
        self.assertEqual(self.deal.count("BOTC_DealAbort("), 6)

    def test_bounty_check_no_longer_requires_preplaced_token(self) -> None:
        # 【2026-12-28】转化改到首夜黄昏：配板检测不再要求开局前就有「邪恶」token 15。
        self.assertNotIn("BOTC_BountyEvilSeat", self.check)
        self.assertNotIn("必须已经有一名镇民被标成", self.check)

    def test_final_actual_line_follows_real_seats(self) -> None:
        body = clean_body(function_body(self.text, "BOTC_CompFinalActual"))
        self.assertIn("BOTC_SeatTrueRole(i)", body)
        self.assertIn("【配比】实际发放", body)
        self.assertIn("BOTC_CompFinalActual(g_teller);", self.deal)
        self.assertIn("BOTC_CompFinalActual(g_teller);", self.apply)
        env = _Envelope()
        seats = [False] * 14
        marks = [0] * 14
        for seat, role in ((2, 5), (3, 15), (4, 20), (5, 68)):
            seats[seat] = True
            marks[seat] = role
        env.scope.add("g_seatOn", seats)
        env.scope.add("g_mark", marks)
        stored = []
        funcs = {
            "BOTC_SeatTrueRole": lambda q: marks[q],
            "BOTC_RoleTeam": lambda r: {5: 0, 15: 1, 20: 2, 68: 3}.get(r, -1),
            "IntToString": str,
            "BOTC_PmStore": lambda who, text: stored.append(text),
            "BOTC_BoardManualOnly": lambda: False,
        }
        run_function_body(body, env.scope, funcs, params=["who"], args=[2])
        self.assertIn("外来者 1 名、镇民 1 名、爪牙 1 名、恶魔 1 名", stored[-1])
        # 毕业考试（18）纯手动：实际发放这一条同样不播
        funcs["BOTC_BoardManualOnly"] = lambda: True
        stored.clear()
        run_function_body(body, env.scope, funcs, params=["who"], args=[2])
        self.assertEqual(stored, [])

    def test_marionette_move_swaps_real_roles(self) -> None:
        move = function_body(self.text, "BOTC_MarionetteMove")
        self.assertIn("g_mark[(g_teller * 14) + from] = b;", move)
        self.assertIn("g_mark[(g_teller * 14) + to] = a;", move)
        self.assertIn("+ 179]", move)
        self.assertIn("g_hermitSeat", move)


class BountyTargetTests(unittest.TestCase):
    """BOTC_BountyTargetExists：首夜黄昏可转目标（存活镇民、排除赏金猎人本人 / 革命者同伴）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = clean_body(function_body(load_script(), "BOTC_BountyTargetExists"))

    def run_target(self, seats, roles, teams, except_seat=0):
        env = _Envelope()
        env.scope.add("g_seatOn", seats + [False] * (14 - len(seats)))
        marks = list(roles) + [0] * (14 - len(roles))
        env.scope.add("g_mark", marks)
        funcs = {
            "BOTC_SeatTrueRole": lambda q: marks[q],
            "BOTC_RoleTeam": lambda r: teams.get(r, -1),
            "BOTC_RevIsPair": lambda q: False,
            "BOTC_SeatDead": lambda q: False,
        }
        return run_function_body(self.body, env.scope, funcs, params=["except"], args=[except_seat])

    def test_townsfolk_seat_counts_as_target(self) -> None:
        self.assertTrue(self.run_target([False, False, True], [0, 0, 5], {5: 0}))

    def test_only_evil_seats_means_no_target(self) -> None:
        self.assertFalse(self.run_target([False, False, True], [0, 0, 68], {68: 3}))

    def test_bounty_hunter_self_is_not_a_target(self) -> None:
        self.assertFalse(self.run_target([False, True, False], [0, 90, 0], {90: 0}, except_seat=2))


if __name__ == "__main__":
    unittest.main()
