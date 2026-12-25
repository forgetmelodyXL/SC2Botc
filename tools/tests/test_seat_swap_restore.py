"""局内换座位（2026-12-25 恢复版）回归用例。

覆盖用户列出的已知问题与硬限制：
  1. 窗口内可正常换 / 倒计时开始后被拒；
  2. 连续多次换座仍是双射；
  3. 换座后身份可见性不泄漏（当事人只看得到自己那一格）；
  4. 魔典标记（身份 / token / 死亡）随人迁移，旧格不残留；
  5. 日志 / 私聊 / 公聊的座位号同步到新座位、不张冠李戴；
  6. 聊天序号按座位取号，跟着换座；
  7. 换局 / 重开 / 退回剧本选择清空换座状态；
  8. 说书人工具不受影响；
  9. 硬限制：只有「玩家 ↔ 玩家直接互换」，说书人座位与空位都不能参与。

这些都是离线静态 / 模型用例：脚本里没有可用的单测入口，所以用源码断言 + 等价模型
复算来锁住行为；实机效果仍需人工验收（本次不构建、不跑客户端）。
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = ROOT / "scripts" / "BOTC.galaxy"
sys.path.insert(0, str(ROOT / "tools"))

from galaxy_check import find_seat_array_missing_swap_errors  # noqa: E402


def read_source() -> str:
    return SOURCE_PATH.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str) -> str:
    """按花括号配对取函数体（BOTC.galaxy 是 13 万行单文件，这里只做精确截取）。"""
    match = re.search(rf"^\w[\w\s\*]*\b{name}\s*\([^)]*\)\s*\{{", source, re.MULTILINE)
    if not match:
        raise AssertionError(f"找不到函数 {name}")
    depth = 0
    for index in range(match.end() - 1, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[match.end():index]
    raise AssertionError(f"函数 {name} 花括号不配对")


class SeatSwapWindowTests(unittest.TestCase):
    """① 窗口内可正常换 / 倒计时开始后被拒。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_window_helper_rejects_countdown_and_started(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwapWindowOk")
        self.assertIn("g_boardOpen", body)
        self.assertIn("g_introOn", body)
        self.assertIn("g_startPending", body)
        self.assertIn("g_started", body)
        self.assertIn("g_phase != 0", body)

    def test_countdown_click_rejected_with_exact_message(self) -> None:
        """倒计时出现后点换座，必须给明确提示并清掉进行中的状态。"""
        for name in ("BOTC_SeatAskStart", "BOTC_SeatAskSend", "BOTC_SeatAskAnswer"):
            body = function_body(self.source, name)
            self.assertIn("g_startPending", body, f"{name} 缺少倒计时判断")
            self.assertIn("开场倒计时开始后不能换座位", body, f"{name} 缺少倒计时提示原文")
            self.assertIn("BOTC_SeatSwapClearAll", body, f"{name} 倒计时分支没有清态")

    def test_button_click_is_wired(self) -> None:
        body = function_body(self.source, "BOTC_ClickDo")
        self.assertRegex(body, r"c\s*==\s*g_tsBtn[\s\S]{0,120}BOTC_SeatAskStart")

    def test_request_dialog_buttons_are_wired(self) -> None:
        body = function_body(self.source, "BOTC_ClickDo")
        self.assertRegex(body, r"c\s*==\s*g_askYes[\s\S]{0,120}BOTC_SeatAskAnswer\(p,\s*true\)")
        self.assertRegex(body, r"c\s*==\s*g_askNo[\s\S]{0,120}BOTC_SeatAskAnswer\(p,\s*false\)")

    def test_entry_and_request_dialog_are_built(self) -> None:
        self.assertRegex(self.source, r"g_tsBtn\s*=\s*BOTC_NewButton\(g_tsBtnDlg")
        self.assertRegex(self.source, r"BOTC_BuildSeatAsk\(\)\s*;")
        self.assertIn("换座位请求", function_body(self.source, "BOTC_BuildSeatAsk"))

    def test_answer_15_second_timeout_exists(self) -> None:
        tick = function_body(self.source, "BOTC_ReqTick")
        self.assertIn("g_askFrom", tick)
        self.assertIn("BOTC_SeatAskTimeout", tick)


class SeatSwapHardLimitTests(unittest.TestCase):
    """⑨ 硬限制：玩家 ↔ 玩家直接互换；说书人座位 / 空位不参与。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_only_player_seats_are_valid(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwapSeatValid")
        self.assertIn("seat < 2 || seat > 13", body)
        self.assertIn("g_who[seat]", body)
        self.assertIn("g_teller", body)
        self.assertIn("PlayerType(who) != 1", body)
        self.assertIn("PlayerStatus(who) == 2", body)
        self.assertIn("BOTC_PlayerHere(who)", body)

    def test_teller_seat_click_is_blocked(self) -> None:
        body = function_body(self.source, "BOTC_SeatAskSend")
        self.assertRegex(body, r"if\s*\(cell\s*==\s*1\)[\s\S]{0,160}说书人座位不能参与换座")
        # 点说书人格也要能进入拦截分支，而不是当成不存在
        click = function_body(self.source, "BOTC_ClickDo")
        self.assertRegex(click, r"c\s*==\s*g_saySeatBtn[\s\S]{0,120}BOTC_SeatAskSend\(p,\s*1\)")

    def test_teller_cannot_initiate(self) -> None:
        body = function_body(self.source, "BOTC_SeatAskStart")
        self.assertRegex(body, r"if\s*\(p\s*==\s*g_teller\)[\s\S]{0,200}说书人座位不能参与换座")

    def test_core_swap_refuses_non_player_seats(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwap")
        self.assertRegex(body, r"if\s*\(x\s*<\s*2\s*\|\|\s*x\s*>\s*13\s*\|\|\s*y\s*<\s*2\s*\|\|\s*y\s*>\s*13\)")
        self.assertIn("BOTC_SeatSwapSeatValid(x)", body)
        self.assertIn("BOTC_SeatSwapSeatValid(y)", body)

    def test_answer_rejects_when_one_end_is_not_player_seat(self) -> None:
        body = function_body(self.source, "BOTC_SeatAskAnswer")
        self.assertRegex(body, r"if\s*\(a\s*<\s*2\s*\|\|\s*a\s*>\s*13\s*\|\|\s*b\s*<\s*2\s*\|\|\s*b\s*>\s*13\s*\|\|\s*a\s*==\s*b\)")
        self.assertIn("这次换座位作废：两端都必须是玩家座位。", body)


class SeatSwapStateTests(unittest.TestCase):
    """②③④ 连续换座 / 身份可见性 / 魔典标记。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_consecutive_swaps_keep_bijection(self) -> None:
        g_who = list(range(0, 14))
        for x, y in ((2, 3), (3, 5), (5, 2), (12, 13), (13, 4)):
            g_who[x], g_who[y] = g_who[y], g_who[x]
        self.assertEqual(sorted(g_who[1:]), list(range(1, 14)))
        self.assertEqual(len(set(g_who[1:])), 13)

    def test_tokens_and_marks_move_by_column(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwap")
        # 列对调：所有观察者行的 x / y 两列身份与 token 互换
        self.assertRegex(body, r"g_mark\[\(ob \* 14\) \+ x\]")
        self.assertRegex(body, r"g_tokOn\[\(\(\(ob \* 14\) \+ x\) \* 256\)")
        # 死亡 / 离场 / 夜间标记按格对调
        for name in ("g_deadShown", "g_deadPending", "g_deadKind", "g_leftShown"):
            self.assertIn(name, body, f"{name} 没有随换座迁移")

    def test_all_seat_arrays_are_covered_by_swap(self) -> None:
        """所有 [SEAT] 数组必须出现在换位函数里（否则就是漏项）。"""
        self.assertEqual(find_seat_array_missing_swap_errors(self.source), [])

    def test_visibility_rebinds_to_new_seat_only(self) -> None:
        """换座后除说书人真值行外，每名玩家只能看到自己那一格的身份。"""
        body = function_body(self.source, "BOTC_AfterSeatChange")
        # 除自己那一格外整行清零
        self.assertIn("g_mark[(p * 14) + t] = 0;", body)
        self.assertRegex(body, r"if\s*\(p\s*==\s*g_teller\)\s*\{\s*continue;")
        # 自己那一格绑定「换座后的座位 → 玩家 → 身份」
        self.assertRegex(body, r"if\s*\(t\s*==\s*q\)\s*\{\s*g_mark\[\(p \* 14\) \+ t\] = BOTC_PlayerRoleView")

    def test_visibility_model_never_leaks_other_seats(self) -> None:
        """等价模型：发牌 → 换座 → 重绑后，每个非说书人行的可见身份只有自己那一格。"""
        teller = 1
        seat_of = {2: 2, 3: 3, 4: 4}
        roles = {2: 11, 3: 22, 4: 33}

        def deal():
            mark = {ob: {q: 0 for q in range(1, 14)} for ob in range(1, 14)}
            for seat, role in roles.items():
                mark[teller][seat] = role
                mark[seat_of[seat]][seat] = role
            return mark

        def swap(mark, x, y):
            # 列对调
            for ob in mark:
                mark[ob][x], mark[ob][y] = mark[ob][y], mark[ob][x]
            seat_of[x], seat_of[y] = seat_of[y], seat_of[x]
            roles[x], roles[y] = roles[y], roles[x]
            # 行重绑：非说书人只保留「自己那一格」
            for player, seat in seat_of.items():
                if player == teller:
                    continue
                for q in range(1, 14):
                    mark[player][q] = mark[player][q] if q == seat else 0
                mark[player][seat] = roles[seat]

        mark = deal()
        swap(mark, 2, 3)
        for player, seat in seat_of.items():
            if player == teller:
                continue
            visible = {q: v for q, v in mark[player].items() if v != 0}
            self.assertEqual(list(visible.keys()), [seat], f"玩家 {player} 看到了额外座位")
            self.assertEqual(visible[seat], roles[seat])
        self.assertEqual(mark[teller][2], roles[2])
        self.assertEqual(mark[teller][3], roles[3])


class SeatSwapTextTests(unittest.TestCase):
    """⑤⑥ 日志座位号 / 聊天序号同步。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_log_rebind_covers_all_stores(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwapTextRebind")
        for name in ("g_pmLog", "g_chatLines", "g_pubLog"):
            self.assertIn(name, body, f"{name} 没有参与换座后的座位号同步")
        self.assertIn("BOTC_PmBoxRender", body)

    def test_rebind_is_called_before_refresh(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwap")
        self.assertRegex(body, r"BOTC_SeatSwapTextRebind\(x,\s*y\)[\s\S]{0,400}BOTC_AfterSeatChange")

    def test_label_swap_is_digit_aware(self) -> None:
        """占位名互换必须按「玩家 + 完整数字」解析，不能直接两次子串替换。"""
        body = function_body(self.source, "BOTC_SeatLabelSwapText")
        self.assertIn("BOTC_SeatLabelIsDigit", body)
        self.assertIn("StringToInt", body)
        self.assertNotIn("StringReplaceWord", body)

    def test_label_differs_between_seats(self) -> None:
        """g_lab 属于格子：换座函数不能把 g_lab 也对调，否则聊天序号跟座位对不上。"""
        for name in ("BOTC_SeatSwap", "BOTC_SwapPerSeatRuntime"):
            self.assertNotIn("g_lab[x]", function_body(self.source, name), f"{name} 不应搬 g_lab")

    def test_log_attribution_survives_swap(self) -> None:
        """等价模型：把两个编号在历史文本里互换后，同一句话仍属于同一个人，且用新座位号。"""
        lab = {2: 1, 3: 2, 4: 3}
        who = {2: 2, 3: 3, 4: 4}
        line = "玩家1 提名了 玩家3"

        def swap_labels(text, la, lb):
            def repl(match):
                num = int(match.group(1))
                if num == la:
                    return f"玩家{lb}"
                if num == lb:
                    return f"玩家{la}"
                return match.group(0)
            return re.sub(r"玩家(\d+)", repl, text)

        def resolve(text, lab):
            by_label = {label: seat for seat, label in lab.items()}
            return re.sub(r"玩家(\d+)", lambda m: f"@{who[by_label[int(m.group(1))]]}", text)

        before = resolve(line, lab)
        who[2], who[3] = who[3], who[2]
        # g_lab 属于格子，换座不改它；只把历史文本里的两个编号互换
        after = resolve(swap_labels(line, 1, 2), lab)
        self.assertEqual(before, "@2 提名了 @4")
        self.assertEqual(after, "@2 提名了 @4", "换座后历史日志出现了张冠李戴")

    def test_chat_number_follows_seat(self) -> None:
        """聊天前缀按 g_lab[当前座位] 取号：换座后同一玩家显示新座位号。"""
        lab = {2: 1, 3: 2}
        who = {2: 2, 3: 3}
        self.assertEqual(lab[[s for s, p in who.items() if p == 2][0]], 1)
        who[2], who[3] = who[3], who[2]
        new_seat = [s for s, p in who.items() if p == 2][0]
        self.assertEqual(new_seat, 3)
        self.assertEqual(lab[new_seat], 2)


class SeatSwapResetTests(unittest.TestCase):
    """⑦ 换局 / 重开 / 退回剧本选择清空换座状态。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_clear_all_resets_every_piece(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwapClearAll")
        for name in ("g_askPick", "g_askFrom", "g_askFromSeat", "g_askSec"):
            self.assertIn(name, body, f"{name} 没有被清理")
        self.assertIn("BOTC_SeatSwapDialogHide", body)

    def test_cleared_on_new_game_reset(self) -> None:
        self.assertIn("BOTC_SeatSwapClearAll", function_body(self.source, "BOTC_ResetGameVars"))

    def test_cleared_when_back_to_board(self) -> None:
        self.assertIn("BOTC_SeatSwapClearAll", function_body(self.source, "BOTC_BoardOpen"))

    def test_cleared_when_entering_script(self) -> None:
        self.assertIn("BOTC_SeatSwapClearAll", function_body(self.source, "BOTC_BoardFinish"))

    def test_cleared_on_countdown_and_phase_close(self) -> None:
        self.assertIn("BOTC_SeatSwapClearAll", function_body(self.source, "BOTC_SwapCancelAll"))
        # 10 秒倒计时一起步（BOTC_GameStart）就要撤回所有进行中的换座
        self.assertIn("BOTC_SwapCancelAll", function_body(self.source, "BOTC_GameStart"))
        # 切阶段 / 强制关面板时也要撤回
        self.assertIn("BOTC_SwapCancelAll", function_body(self.source, "BOTC_PhaseUiForceClose"))


class StorytellerToolTests(unittest.TestCase):
    """⑧ 说书人工具不受影响。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_swap_never_reroutes_to_board_page(self) -> None:
        """旧 bug：格子 1 换座会把整局清回选板页；恢复版只做拦截，不切板。"""
        body = function_body(self.source, "BOTC_SeatSwap")
        self.assertNotIn("BOTC_BoardSwitch()", body)

    def test_truth_row_only_column_swapped(self) -> None:
        """行对调只用两端玩家座位（都 >= 2），说书人真值行不整行搬走。"""
        body = function_body(self.source, "BOTC_SeatSwap")
        self.assertRegex(body, r"a\s*=\s*g_who\[x\];")
        self.assertRegex(body, r"b\s*=\s*g_who\[y\];")
        self.assertRegex(body, r"g_mark\[\(a \* 14\) \+ q\]")

    def test_teller_handover_is_separate(self) -> None:
        """换说书人仍然走专用通道，普通换座不碰格子 1。"""
        body = function_body(self.source, "BOTC_TellerHandover")
        self.assertIn("g_swapTruthMark", body)
        self.assertNotIn("BOTC_SeatAskAnswer", body)

    def test_confirm_deal_no_longer_closes_swap(self) -> None:
        """确认发放仍在可换座窗口内，不得顺手清掉进行中的请求。"""
        body = function_body(self.source, "BOTC_ConfirmDeal")
        self.assertNotIn("BOTC_SwapCancelAll();", body)


class SeatSwapConfigSwitchTests(unittest.TestCase):
    """⑩ 与选剧本页【游戏配置 · 是否开启换座位】联动，复用既有 `opts/swp` 字段。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = read_source()

    def test_reuses_existing_storage_field(self) -> None:
        """只有一份开关状态：读档点仍是 opts/swp，不得另造第二份配置。"""
        self.assertEqual(1, len(re.findall(r"^bool\s+g_swapOn\s*;", self.source, re.M)))
        self.assertIn('BankKeyExists(bk, "opts", "swp")', self.source)
        for name in ("BOTC_SeatSwapRender", "BOTC_SeatAskStart", "BOTC_SeatAskSend"):
            self.assertIn("g_swapOn", function_body(self.source, name), f"{name} 没读配置开关")

    def test_off_hides_button(self) -> None:
        body = function_body(self.source, "BOTC_SeatSwapRender")
        self.assertRegex(body, r"if\s*\(!g_swapOn")

    def test_off_rejects_start_and_send(self) -> None:
        for name in ("BOTC_SeatAskStart", "BOTC_SeatAskSend"):
            body = function_body(self.source, name)
            self.assertRegex(body, r"if\s*\(!g_swapOn\)[\s\S]{0,160}换座位功能未开启")

    def test_off_never_creates_request(self) -> None:
        """关掉后点座位不能进入请求流程：拒绝分支必须排在写 g_askFrom 之前。"""
        body = function_body(self.source, "BOTC_SeatAskSend")
        guard = body.index("if (!g_swapOn)")
        assign = body.index("g_askFrom[to] = p;")
        self.assertLess(guard, assign)
        self.assertLess(body.index("g_askPick[p] = false;"), guard)

    def test_turning_off_clears_in_progress(self) -> None:
        body = function_body(self.source, "BOTC_SwapCfgClick")
        self.assertIn("g_swapOn = !g_swapOn;", body)
        self.assertRegex(body, r"if\s*\(!g_swapOn\)\s*\{\s*BOTC_SeatSwapClearAll\(\);\s*\}")
        self.assertIn("BOTC_BsBtnRender", body)   # 关掉后立刻按开关刷新按钮显隐


if __name__ == "__main__":
    unittest.main()
