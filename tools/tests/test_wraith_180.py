"""亡魂（180）实时唤醒推送 / 邪恶唤醒自动入聊 / 状态判定 / 相克单测。

2026-12-18 用户口径（第一版）：
    · 真实阵营邪恶的玩家夜间被唤醒时，亡魂同步进同一私聊，不弹技能面板；
      该次唤醒结束（说书人收回 / 唤醒下一个）时亡魂立刻退出，不留会话；
    · 当晚所有被唤醒玩家（善良 + 邪恶）的唤醒 / 目标 / 答案都实时推给亡魂；
    · 推送身份只用「座位号 + 玩家名」（BOTC_NameStr），不出现任何魔典 / 真实角色名；
    · 死亡、中毒 / 醉酒、多次唤醒、无唤醒按现有能力判定处理。

2026-12-18 规则核对（第二版）：按角色规则原文补齐，但不做玩家自主开关眼、也不需要任何指令
    · 亡魂在夜序第 1 位（非唤醒节点）判定一次「今晚能不能发动」，写入 g_wraithCanSee 并告知本人；
      之后整晚不再实时查能力状态：夜序后被下毒仍能看，夜序时中毒 / 醉酒、之后恢复也仍然不能；
    · 其他邪恶玩家被唤醒时，说书人自动把亡魂加进该次唤醒的私聊（军团集体唤醒同样覆盖）；
    · 入聊与推送只读夜序固定标记（BOTC_WraithSeesTonight）；死亡的亡魂标记作废并退出所有私聊。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（BOTC_WraithTargetMask / BOTC_WraithLeaveChat / BOTC_WraithJoinChat / BOTC_WraithPush /
BOTC_WraithStep / BOTC_WraithJudgeTonight / BOTC_WraithSeesTonight / BOTC_WraithDeath /
BOTC_WraithExecRemind / BOTC_WraithGroupWake），
不另抄算法；推送内容、接线与去重、胜负口径用结构断言锁定。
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
WRAITH = 180


def load_script() -> str:
    return SCRIPT.read_bytes().decode("utf-8-sig")


def function_body(source: str, name: str, raw: bool = False) -> str:
    clean = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return (source if raw else clean)[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


class WraithTargetMaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.mask_body = function_body(cls.text, "BOTC_WraithTargetMask")
        cls.text_body = function_body(cls.text, "BOTC_WraithTargetText")

    def mask(self, t1: int, t2: int, t3: int, off=()) -> int:
        scope = {
            "p": 6,
            "g_skillT1": Array(14, "g_skillT1"),
            "g_skillT2": Array(14, "g_skillT2"),
            "g_skillT3": Array(14, "g_skillT3"),
            "g_seatOn": Array(14, "g_seatOn"),
        }
        for seat in range(2, 14):
            if seat not in off:
                scope["g_seatOn"].set(seat, True)
        scope["g_skillT1"].set(6, t1)
        scope["g_skillT2"].set(6, t2)
        scope["g_skillT3"].set(6, t3)
        return run_function_body(self.mask_body, scope, {})

    def test_three_distinct_targets(self) -> None:
        self.assertEqual(self.mask(3, 5, 7), 7)

    def test_two_targets(self) -> None:
        self.assertEqual(self.mask(3, 5, 0), 3)

    def test_duplicate_targets_are_collapsed(self) -> None:
        self.assertEqual(self.mask(3, 3, 5), 5)
        self.assertEqual(self.mask(3, 0, 3), 1)

    def test_invalid_targets_are_ignored(self) -> None:
        self.assertEqual(self.mask(1, 14, 0), 0)

    def test_empty_seat_target_is_ignored(self) -> None:
        self.assertEqual(self.mask(3, 5, 7, off=[3]), 6)

    def test_mask_matches_rendered_text_order(self) -> None:
        # 掩码 1/2/4 与文本三个分支一一对应，避免只改其中一个。
        for token in ("g_skillT1", "g_skillT2", "g_skillT3"):
            self.assertIn(token, self.text_body)
        self.assertIn("(m % 2) == 1", self.text_body)
        self.assertIn("((m / 2) % 2) == 1", self.text_body)
        self.assertIn("((m / 4) % 2) == 1", self.text_body)

    def test_mask_reads_current_selection_for_multi_stage(self) -> None:
        # 多阶段技能第二次确认时要读到新的选择，不能一直用第一次的 g_choiceOrig*。
        self.assertEqual(self.mask(3, 0, 0), 1)
        self.assertEqual(self.mask(5, 6, 0), 3)
        self.assertEqual(self.mask(7, 8, 9), 7)
        self.assertNotIn("g_choiceOrig", self.mask_body)


class WraithChatHarness:
    """入聊 / 退聊共用的私聊状态：g_mySess / g_member 都按玩家记。"""

    def __init__(self) -> None:
        self.scope = {
            "g_mySess": Array(14, "g_mySess"),
            "g_member": Array(196, "g_member"),
            "g_sessAlive": Array(14, "g_sessAlive"),
            "g_wraithSess": Array(14, "g_wraithSess"),
            "g_wraithMine": Array(14, "g_wraithMine"),
            "g_wraithCanSee": Array(14, "g_wraithCanSee"),
            "g_who": Array(14, "g_who"),
            "g_teller": 1,
        }
        self.leave_calls: list[int] = []
        self.dissolve_calls: list[int] = []
        self.join_calls: list[tuple[int, int]] = []
        self.tell_calls: list[int] = []
        self.refresh = 0

    def sit(self, seat: int, player: int) -> None:
        self.scope["g_who"].set(seat, player)

    def session(self, s: int, members) -> None:
        self.scope["g_sessAlive"].set(s, True)
        for p in members:
            self.scope["g_member"].set(s * 14 + p, True)
            self.scope["g_mySess"].set(p, s)


class WraithLeaveChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.leave_body = function_body(cls.text, "BOTC_WraithLeaveChat")

    def harness(self) -> WraithChatHarness:
        harness = WraithChatHarness()
        harness.scope["q"] = 5
        harness.sit(5, 5)
        harness.funcs = {
            "BOTC_Leave": lambda p: harness.leave_calls.append(p),
            "BOTC_DissolveSessForNight": lambda s: harness.dissolve_calls.append(s),
            "BOTC_RefreshSessListAll": lambda: None,
        }
        return harness

    def test_dissolves_the_whole_wake_room(self) -> None:
        # 唤醒专用房（说书人 + 邪恶玩家 + 亡魂）：整间解散，说书人和该玩家一起结束。
        h = self.harness()
        h.session(3, [1, 5, 7, 8])
        h.scope["g_wraithSess"].set(5, 3)
        h.scope["g_wraithMine"].set(7, 3)
        h.scope["g_wraithMine"].set(8, 3)
        run_function_body(self.leave_body, h.scope, h.funcs)
        self.assertEqual(h.dissolve_calls, [3])
        self.assertEqual(h.leave_calls, [])
        self.assertEqual(h.scope["g_wraithSess"].get(5), 0)
        self.assertEqual(h.scope["g_wraithMine"].get(7), 0)
        self.assertEqual(h.scope["g_wraithMine"].get(8), 0)

    def test_dissolved_room_is_silent(self) -> None:
        h = self.harness()
        h.scope["g_wraithSess"].set(5, 4)          # 房间已经解散
        h.scope["g_wraithMine"].set(7, 4)
        h.scope["g_wraithMine"].set(8, 4)
        run_function_body(self.leave_body, h.scope, h.funcs)
        self.assertEqual(h.dissolve_calls, [])
        self.assertEqual(h.leave_calls, [])
        self.assertEqual(h.scope["g_wraithSess"].get(5), 0)
        self.assertEqual(h.scope["g_wraithMine"].get(7), 0)

    def test_larger_room_only_removes_wraiths(self) -> None:
        # 房间里还有别人（恶人频道 / 茶会）：不能整间拆掉，只撤亡魂。
        h = self.harness()
        h.session(3, [1, 5, 7, 8, 9])
        h.scope["g_wraithSess"].set(5, 3)
        h.scope["g_wraithMine"].set(7, 3)
        h.scope["g_wraithMine"].set(8, 3)
        run_function_body(self.leave_body, h.scope, h.funcs)
        self.assertEqual(h.dissolve_calls, [])
        self.assertEqual(h.leave_calls, [7, 8])
        self.assertEqual(h.scope["g_wraithMine"].get(7), 0)

    def test_wraith_already_out_of_room_is_skipped(self) -> None:
        h = self.harness()
        h.session(3, [1, 5, 9])
        h.scope["g_wraithSess"].set(5, 3)
        h.scope["g_wraithMine"].set(7, 3)           # 记录还在，但人已经不在这个房间
        h.scope["g_mySess"].set(7, 0)
        run_function_body(self.leave_body, h.scope, h.funcs)
        self.assertEqual(h.dissolve_calls, [])
        self.assertEqual(h.leave_calls, [])
        self.assertEqual(h.scope["g_wraithMine"].get(7), 0)

    def test_out_of_range_seat_keeps_state(self) -> None:
        h = self.harness()
        h.scope["q"] = 1
        h.scope["g_wraithSess"].set(5, 3)
        run_function_body(self.leave_body, h.scope, h.funcs)
        self.assertEqual(h.dissolve_calls, [])
        self.assertEqual(h.leave_calls, [])
        self.assertEqual(h.scope["g_wraithSess"].get(5), 3)


class WraithJoinChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.join_body = function_body(cls.text, "BOTC_WraithJoinChat")

    def harness(self, wraiths=(7,), evil_seat=5) -> WraithChatHarness:
        h = WraithChatHarness()
        h.scope["q"] = evil_seat
        h.sit(evil_seat, 5)
        h.sit(7, 7)
        h.sit(8, 8)
        h.wraiths = set(wraiths)
        for w in h.wraiths:
            h.scope["g_wraithCanSee"].set(w, True)

        def leave(q):
            h.leave_calls.append(q)

        def tell(seat):
            h.tell_calls.append(seat)
            h.session(3, [1, h.scope["g_who"].get(seat)])

        def join(player, s):
            h.join_calls.append((player, s))
            h.scope["g_mySess"].set(player, s)
            h.scope["g_member"].set(s * 14 + player, True)

        def refresh():
            h.refresh += 1

        h.funcs = {
            "BOTC_HasAbility": lambda q, role: role == WRAITH and q in h.wraiths,
            "BOTC_WraithAny": lambda: True,
            "BOTC_WraithSeesTonight": lambda w: w in h.wraiths,
            "BOTC_WraithLeaveChat": leave,
            "BOTC_TellerPmTo": tell,
            "BOTC_JoinSess": join,
            "BOTC_RefreshSessListAll": refresh,
        }
        return h

    def run_join(self, h: WraithChatHarness):
        return run_function_body(self.join_body, h.scope, h.funcs)

    def test_joins_existing_teller_room(self) -> None:
        h = self.harness()
        h.session(3, [1, 5])
        self.run_join(h)
        self.assertEqual(h.leave_calls, [5], "入聊前先清掉同一格留下的旧房间")
        self.assertEqual(h.join_calls, [(7, 3)])
        self.assertEqual(h.tell_calls, [])
        self.assertEqual(h.scope["g_wraithSess"].get(5), 3)
        self.assertEqual(h.scope["g_wraithMine"].get(7), 3)
        self.assertEqual(h.refresh, 1)

    def test_creates_room_when_missing(self) -> None:
        h = self.harness()
        self.run_join(h)
        self.assertEqual(h.tell_calls, [5])
        self.assertEqual(h.join_calls, [(7, 3)])
        self.assertEqual(h.scope["g_wraithSess"].get(5), 3)

    def test_wraith_already_in_room_is_recorded_not_rejoined(self) -> None:
        h = self.harness()
        h.session(3, [1, 5, 7])
        self.run_join(h)
        self.assertEqual(h.join_calls, [])
        self.assertEqual(h.scope["g_wraithMine"].get(7), 3)

    def test_wraith_own_wake_skips_join(self) -> None:
        h = self.harness(wraiths=(7,), evil_seat=7)
        h.scope["g_who"].set(7, 7)
        self.run_join(h)
        self.assertEqual(h.leave_calls, [])
        self.assertEqual(h.join_calls, [])
        self.assertEqual(h.tell_calls, [])


class WraithPushTests(unittest.TestCase):
    """中毒 / 醉酒的亡魂既不入聊，也收不到唤醒 / 目标 / 答案的任何推送。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithPush")

    def harness(self, wraiths=(7,), dead=(), impaired=()):
        scope = {
            "g_who": Array(14, "g_who"),
            "skipSeat": 5,
            "s": "【亡魂】玩家2 被唤醒。",
        }
        for seat in range(2, 14):
            scope["g_who"].set(seat, seat)
        delivered = []
        funcs = {
            "BOTC_WraithSeesTonight": lambda w: (
                w in wraiths and w not in dead and w not in impaired
            ),
            "BOTC_PmStore": lambda p, s: delivered.append((p, s)),
            "StringLength": len,
        }
        return scope, funcs, delivered

    def test_working_wraith_receives_push(self) -> None:
        scope, funcs, delivered = self.harness()
        run_function_body(self.body, scope, funcs)
        self.assertEqual(delivered, [(7, "【亡魂】玩家2 被唤醒。")])

    def test_dead_wraith_receives_nothing(self) -> None:
        scope, funcs, delivered = self.harness(dead=(7,))
        run_function_body(self.body, scope, funcs)
        self.assertEqual(delivered, [])

    def test_poisoned_wraith_receives_nothing(self) -> None:
        scope, funcs, delivered = self.harness(impaired=(7,))
        run_function_body(self.body, scope, funcs)
        self.assertEqual(delivered, [])

    def test_drunk_wraith_receives_nothing(self) -> None:
        scope, funcs, delivered = self.harness(impaired=(7,))
        scope["s"] = "【亡魂】玩家3 选择了 玩家5。"
        run_function_body(self.body, scope, funcs)
        self.assertEqual(delivered, [])

    def test_acting_seat_is_skipped(self) -> None:
        scope, funcs, delivered = self.harness(wraiths=(5, 7))
        run_function_body(self.body, scope, funcs)
        self.assertEqual([p for p, _ in delivered], [7])


class WraithJoinStateTests(unittest.TestCase):
    """加入前统一判状态：中毒 / 醉酒 / 死亡一律不进邪恶私聊。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.join_body = function_body(cls.text, "BOTC_WraithJoinChat")
        cls.group_body = function_body(cls.text, "BOTC_WraithGroupWake")

    def join_harness(self, wraiths=(7,), dead=(), impaired=()):
        scope = {
            "q": 5,
            "g_mySess": Array(14, "g_mySess"),
            "g_member": Array(196, "g_member"),
            "g_sessAlive": Array(14, "g_sessAlive"),
            "g_wraithSess": Array(14, "g_wraithSess"),
            "g_wraithMine": Array(14, "g_wraithMine"),
            "g_wraithCanSee": Array(14, "g_wraithCanSee"),
            "g_who": Array(14, "g_who"),
            "g_teller": 1,
        }
        for seat in range(2, 14):
            scope["g_who"].set(seat, seat)
        scope["g_mySess"].set(5, 3)
        scope["g_sessAlive"].set(3, True)
        scope["g_member"].set(3 * 14 + 1, True)
        scope["g_member"].set(3 * 14 + 5, True)
        joined = []
        funcs = {
            "BOTC_WraithSeesTonight": lambda w: (
                w in wraiths and w not in dead and w not in impaired
            ),
            "BOTC_WraithAny": lambda: any(
                w in wraiths and w not in dead and w not in impaired for w in range(2, 14)
            ),
            "BOTC_HasAbility": lambda q, role: role == WRAITH and q in wraiths,
            "BOTC_TellerPmTo": lambda q, s: 3,
            "BOTC_JoinSess": lambda p, s: joined.append((p, s)),
            "BOTC_WraithLeaveChat": lambda q: None,
            "BOTC_RefreshSessListAll": lambda: None,
        }
        return scope, funcs, joined

    def test_working_wraith_joins(self) -> None:
        scope, funcs, joined = self.join_harness()
        run_function_body(self.join_body, scope, funcs)
        self.assertEqual(joined, [(7, 3)])

    def test_dead_wraith_does_not_join(self) -> None:
        scope, funcs, joined = self.join_harness(dead=(7,))
        run_function_body(self.join_body, scope, funcs)
        self.assertEqual(joined, [])

    def test_poisoned_wraith_does_not_join(self) -> None:
        scope, funcs, joined = self.join_harness(impaired=(7,))
        run_function_body(self.join_body, scope, funcs)
        self.assertEqual(joined, [])

    def test_drunk_wraith_does_not_join(self) -> None:
        scope, funcs, joined = self.join_harness(impaired=(7,))
        run_function_body(self.join_body, scope, funcs)
        self.assertEqual(joined, [])

    def group_harness(self, wraiths=(7,), dead=(), impaired=()):
        scope = {
            "ses": 4,
            "s": "【亡魂】军团全体被唤醒。",
            "g_sessAlive": Array(14, "g_sessAlive"),
            "g_who": Array(14, "g_who"),
            "g_mySess": Array(14, "g_mySess"),
            "g_wraithMine": Array(14, "g_wraithMine"),
        }
        scope["g_sessAlive"].set(4, True)
        for seat in range(2, 14):
            scope["g_who"].set(seat, seat)
        pushed = []
        joined = []
        funcs = {
            "BOTC_WraithSeesTonight": lambda w: (
                w in wraiths and w not in dead and w not in impaired
            ),
            "BOTC_WraithAny": lambda: any(
                w in wraiths and w not in dead and w not in impaired for w in range(2, 14)
            ),
            "BOTC_PmStore": lambda p, s: pushed.append((p, s)),
            "BOTC_JoinSess": lambda p, s: joined.append((p, s)),
            "BOTC_RefreshSessListAll": lambda: None,
        }
        return scope, funcs, pushed, joined

    def test_group_wake_adds_working_wraith(self) -> None:
        scope, funcs, pushed, joined = self.group_harness()
        run_function_body(self.group_body, scope, funcs)
        self.assertEqual(joined, [(7, 4)])
        self.assertEqual(len(pushed), 1)

    def test_group_wake_skips_dead_poisoned_drunk(self) -> None:
        for kwargs in ({"dead": (7,)}, {"impaired": (7,)}):
            scope, funcs, pushed, joined = self.group_harness(**kwargs)
            run_function_body(self.group_body, scope, funcs)
            self.assertEqual(joined, [], kwargs)
            self.assertEqual(pushed, [], kwargs)


class WraithLeaveAllTests(unittest.TestCase):
    """死亡 / 中毒 / 醉酒 / 换局收口：只撤亡魂，不动别人的会话。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithLeaveAll")

    def test_removes_only_wraith_members(self) -> None:
        scope = {
            "g_wraithMine": Array(14, "g_wraithMine"),
            "g_wraithSess": Array(14, "g_wraithSess"),
            "g_mySess": Array(14, "g_mySess"),
            "g_member": Array(196, "g_member"),
            "g_sessAlive": Array(14, "g_sessAlive"),
        }
        scope["g_sessAlive"].set(3, True)
        scope["g_member"].set(3 * 14 + 1, True)
        scope["g_member"].set(3 * 14 + 5, True)
        scope["g_member"].set(3 * 14 + 7, True)
        scope["g_mySess"].set(5, 3)
        scope["g_mySess"].set(7, 3)
        scope["g_wraithMine"].set(7, 3)
        scope["g_wraithSess"].set(5, 3)
        left = []
        funcs = {
            "BOTC_Leave": lambda p: left.append(p),
            "BOTC_RefreshSessListAll": lambda: None,
        }
        run_function_body(self.body, scope, funcs)
        self.assertEqual(left, [7])
        self.assertEqual(scope["g_wraithMine"].get(7), 0)
        self.assertEqual(scope["g_wraithSess"].get(5), 0)


class WraithDeathTests(unittest.TestCase):
    """死亡的亡魂不能参与：死亡入口退出所有私聊。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithDeath")

    def run_death(self, seat: int, wraiths=(7,)):
        scope = {"q": seat, "g_wraithCanSee": Array(14, "g_wraithCanSee")}
        left = []
        funcs = {
            "BOTC_HasAbility": lambda q, role: role == WRAITH and q in wraiths,
            "BOTC_WraithLeaveAll": lambda: left.append(1),
        }
        run_function_body(self.body, scope, funcs)
        return left

    def test_wraith_death_leaves_chats(self) -> None:
        self.assertEqual(self.run_death(7), [1])

    def test_other_seat_death_is_ignored(self) -> None:
        self.assertEqual(self.run_death(8), [])


class WraithAliveMagicianTests(unittest.TestCase):
    """魔术师 × 亡魂：处决后只有存活魔术师才触发提醒。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithAliveMagician")

    def alive(self, magicians=(4,), dead=()):
        scope = {"g_seatOn": Array(14, "g_seatOn")}
        for seat in range(2, 14):
            scope["g_seatOn"].set(seat, True)
        funcs = {
            "BOTC_SeatDead": lambda q: q in dead,
            "BOTC_HasAbility": lambda q, role: role == 136 and q in magicians,
        }
        return int(run_function_body(self.body, scope, funcs))

    def test_returns_alive_magician(self) -> None:
        self.assertEqual(self.alive(), 4)

    def test_dead_magician_returns_zero(self) -> None:
        self.assertEqual(self.alive(dead=(4,)), 0)

    def test_no_magician_returns_zero(self) -> None:
        self.assertEqual(self.alive(magicians=()), 0)


class WraithJudgeTonightTests(unittest.TestCase):
    """夜序那一刻的判定：正常能看；死亡 / 中毒 / 醉酒不能看。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithJudgeTonight")

    def judge(self, seat=7, dead=(), impaired=(), on=True):
        scope = {"q": seat, "g_seatOn": Array(14, "g_seatOn")}
        for i in range(2, 14):
            scope["g_seatOn"].set(i, True)
        if not on:
            scope["g_seatOn"].set(seat, False)
        funcs = {
            "BOTC_SeatDead": lambda q: q in dead,
            "BOTC_AbilityWorks": lambda q, role: q not in impaired,
        }
        return bool(run_function_body(self.body, scope, funcs))

    def test_healthy_wraith_can_see(self) -> None:
        self.assertTrue(self.judge())

    def test_dead_wraith_cannot_see(self) -> None:
        self.assertFalse(self.judge(dead=(7,)))

    def test_poisoned_or_drunk_cannot_see(self) -> None:
        self.assertFalse(self.judge(impaired=(7,)))

    def test_empty_seat_cannot_see(self) -> None:
        self.assertFalse(self.judge(on=False))

    def test_out_of_range_cannot_see(self) -> None:
        self.assertFalse(self.judge(seat=1))


class WraithStepFreezeTests(unittest.TestCase):
    """夜序时算一次并固定：之后中毒不影响；夜序时中毒、之后恢复也仍然不能。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.sees_body = function_body(cls.text, "BOTC_WraithSeesTonight")
        cls.push_body = function_body(cls.text, "BOTC_WraithPush")

    def sees(self, can_see: bool, dead: bool = False) -> bool:
        scope = {
            "w": 7,
            "g_seatOn": Array(14, "g_seatOn"),
            "g_wraithCanSee": Array(14, "g_wraithCanSee"),
        }
        for i in range(2, 14):
            scope["g_seatOn"].set(i, True)
        scope["g_wraithCanSee"].set(7, can_see)
        funcs = {"BOTC_SeatDead": lambda q: dead}
        return bool(run_function_body(self.sees_body, scope, funcs))

    def push(self, can_see: bool, dead: bool = False):
        scope = {
            "g_who": Array(14, "g_who"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_wraithCanSee": Array(14, "g_wraithCanSee"),
            "skipSeat": 5,
            "s": "【亡魂】玩家2 被唤醒。",
        }
        for i in range(2, 14):
            scope["g_who"].set(i, i)
            scope["g_seatOn"].set(i, True)
        scope["g_wraithCanSee"].set(7, can_see)
        delivered = []
        funcs = {
            "BOTC_SeatDead": lambda q: dead,
            "BOTC_WraithSeesTonight": lambda w: w == 7 and can_see and not dead,
            "BOTC_PmStore": lambda p, txt: delivered.append((p, txt)),
            "StringLength": len,
        }
        run_function_body(self.push_body, scope, funcs)
        return delivered

    def test_healthy_at_step_keeps_seeing_even_if_poisoned_later(self) -> None:
        # 夜序时判定「能看」→ 标记固定；模拟之后被下毒（能力失效）不影响标记与推送。
        self.assertTrue(self.sees(True))
        self.assertEqual(len(self.push(True)), 1)

    def test_impaired_at_step_stays_blind_even_if_cured_later(self) -> None:
        # 夜序时判定「不能看」→ 之后即使恢复能力，也仍然不能参与、收不到推送。
        self.assertFalse(self.sees(False))
        self.assertEqual(self.push(False), [])

    def test_poisoned_by_poisoner_after_step_still_sees(self) -> None:
        # 判定是夜序第 1 位、排在投毒者之前：当夜投毒者下的毒不体现在这位亡魂身上，
        # 这一夜他照常入聊、照常收到推送（结论在判定那一刻已固定）。
        self.assertTrue(self.sees(True))
        self.assertEqual(len(self.push(True)), 1)

    def test_death_after_step_revokes_participation(self) -> None:
        # 标记为能看，但夜序之后死亡 → 死亡的亡魂不能参与。
        self.assertFalse(self.sees(True, dead=True))
        self.assertEqual(self.push(True, dead=True), [])


class WraithStepOrderTests(unittest.TestCase):
    """夜序位置：首夜第 3 位（卡扎力之后、科学怪人之前）/ 其他夜晚第 1 位（黄昏之后第一个）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_WraithStepScore")

    def score(self, ord_value: int) -> int:
        return int(run_function_body(self.body, {}, {"BOTC_NightOrder": lambda r: ord_value}))

    def test_score_is_strictly_before_the_wake_at_same_position(self) -> None:
        # 排序分 = 位次 * 100 - 1（2026-12-20 夜序改造），必须严格小于同位次的任何唤醒分
        # （正常 sub=50、疯子 sub=0、自定义 sub=10..90）。
        for ord_value in (1, 3):
            self.assertEqual(self.score(ord_value), ord_value * 100 - 1)
            self.assertLess(self.score(ord_value), ord_value * 100 + 50)
            self.assertLess(self.score(ord_value), ord_value * 100 + 0)
            self.assertLess(self.score(ord_value), ord_value * 100 + 10)
        self.assertEqual(self.score(0), -1)   # 没有夜序位时不会被选中（ord <= 0 提前返回）

    def test_table_positions(self) -> None:
        # 首夜第 3 位：卡扎力（2）与科学怪人（4）之间；其他夜晚第 1 位：黄昏之后第一个。
        self.assertIn("g_noAllFirst[180] = 3;", self.text)
        self.assertIn("g_noAllOther[180] = 1;", self.text)
        self.assertNotIn("g_noAllFirst[180] = 1;", self.text)
        # 首夜实测顺序：堤丰之首（1）→ 卡扎力（2）→ 亡魂（3）→ 科学怪人（4）。
        self.assertEqual(self.score(2), 199)   # 卡扎力：250
        self.assertEqual(self.score(3), 299)   # 亡魂：299
        self.assertEqual(self.score(4), 399)   # 科学怪人：450
        self.assertLess(self.score(2), self.score(3))
        self.assertLess(self.score(3), self.score(4))
        # 其他夜晚实测顺序：亡魂（1）→ 失忆者（2）→ 哲学家（3）→ 帽匠（4）。
        self.assertLess(self.score(1), 2 * 100 + 0)
        self.assertLess(self.score(1), 2 * 100 + 50)

    def test_step_is_wired_before_other_nodes(self) -> None:
        wake = function_body(self.text, "BOTC_AutoWakeNext")
        self.assertIn("BOTC_WraithStep(stepOrd)", wake)
        self.assertLess(
            wake.index("BOTC_WraithStep(stepOrd)"),
            wake.index("BOTC_NonWakeOrderStep(stepOrd)"),
        )
        step = function_body(self.text, "BOTC_WraithStep", raw=True)
        self.assertIn("BOTC_WraithStepScore()", step)


class WraithStepMessageTests(unittest.TestCase):
    """夜序步骤的文案与接线（脚本里带中文，按原文断言）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def raw(self, name: str) -> str:
        return function_body(self.text, name, raw=True)

    def test_step_fixes_the_flag_and_tells_the_player(self) -> None:
        body = self.raw("BOTC_WraithStep")
        self.assertIn("BOTC_NightOrder(180)", body)
        self.assertIn("g_wraithCanSee[q] = true;", body)
        self.assertIn("g_wraithCanSee[q] = false;", body)
        self.assertIn("g_wraithStepDone[q] = true;", body)
        self.assertIn("可以看到并分享夜晚发生的事情", body)
        self.assertIn("看不到今晚发生的事情", body)
        self.assertIn("BOTC_WraithJudgeTonight(q)", body)

    def test_exec_remind_states_the_jinx(self) -> None:
        body = self.raw("BOTC_WraithExecRemind")
        self.assertIn("BOTC_WraithAliveMagician()", body)
        self.assertIn("必须选择亡魂", body)


class WraithWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.helper_names = [
            "BOTC_WraithAny",
            "BOTC_WraithReset",
            "BOTC_WraithPush",
            "BOTC_WraithTargetMask",
            "BOTC_WraithTargetText",
            "BOTC_WraithLeaveChat",
            "BOTC_WraithJoinChat",
            "BOTC_WraithNoteWake",
            "BOTC_WraithWakeEnd",
            "BOTC_WraithNoteTarget",
            "BOTC_WraithNoteCancel",
            "BOTC_WraithNoteAnswer",
            "BOTC_WraithTellSeat",
            "BOTC_WraithLeaveAll",
            "BOTC_WraithJudgeTonight",
            "BOTC_WraithStepScore",
            "BOTC_WraithStep",
            "BOTC_WraithSeesTonight",
            "BOTC_WraithDeath",
            "BOTC_WraithGroupWake",
            "BOTC_WraithExecRemind",
        ]
        cls.helpers = "\n".join(function_body(cls.text, n) for n in cls.helper_names)
        cls.raw_helpers = "\n".join(
            function_body(cls.text, n, raw=True) for n in cls.helper_names
        )

    def body(self, name: str) -> str:
        return function_body(self.text, name)

    def test_wake_apply_pushes_every_branch(self) -> None:
        body = self.body("BOTC_WakeApply")
        self.assertEqual(body.count("BOTC_WraithNoteWake(q);"), 4)
        self.assertEqual(body.count("g_awake[q] = true;"), 4)

    def test_wake_end_is_hooked_to_cancel_branch(self) -> None:
        body = self.body("BOTC_WakeApply")
        self.assertEqual(body.count("BOTC_WraithWakeEnd(q);"), 1)
        self.assertLess(body.index("g_awake[q] = false;"), body.index("BOTC_WraithWakeEnd(q);"))
        self.assertLess(body.index("BOTC_WraithWakeEnd(q);"), body.index("g_skillPicking[q] = false;"))

    def test_wake_end_leaves_the_room(self) -> None:
        body = function_body(self.text, "BOTC_WraithWakeEnd", raw=True)
        self.assertIn("g_wraithAwakeNow[q] = false;", body)
        self.assertIn("BOTC_WraithLeaveChat(q);", body)

    def test_wake_end_dissolves_the_whole_room(self) -> None:
        # 说书人 + 该邪恶玩家一起结束：唤醒专用房走 BOTC_DissolveSessForNight。
        body = self.body("BOTC_WraithLeaveChat")
        self.assertIn("BOTC_DissolveSessForNight(s);", body)
        self.assertIn("g_member[(s * 14) + g_teller]", body)
        self.assertIn("g_sessAlive[s]", body)
        self.assertIn("BOTC_RefreshSessListAll();", body)
        # 房里有别的成员时只撤亡魂，不拆别人的会话
        self.assertIn("wakeRoom = false;", body)
        self.assertIn("BOTC_Leave(p);", body)

    def test_multi_stage_targets_push_each_confirmation(self) -> None:
        body = function_body(self.text, "BOTC_WraithNoteTarget", raw=True)
        self.assertIn("g_wraithLastTgt[p]", body)
        self.assertIn("s == g_wraithLastTgt[p]", body)
        self.assertNotIn("g_wraithTgtTold", body)
        # 每次确认都从当前选择取目标，不再用只记第一次的 g_choiceOrig*
        self.assertNotIn("g_choiceOrig", self.body("BOTC_WraithTargetMask"))
        self.assertNotIn("g_choiceOrig", self.body("BOTC_WraithTargetText"))

    def test_cancel_is_pushed_from_the_unified_entry(self) -> None:
        cancel = self.body("BOTC_SkillCancel")
        self.assertIn("BOTC_WraithNoteCancel(p);", cancel)
        self.assertLess(
            cancel.index("if (p < 1 || p > 13)"),
            cancel.index("BOTC_WraithNoteCancel(p);"),
        )
        body = function_body(self.text, "BOTC_WraithNoteCancel", raw=True)
        self.assertIn('"【亡魂】" + BOTC_NameStr(p) + " 取消了技能。"', body)
        self.assertIn("g_wraithCancelTold[p]", body)
        self.assertIn("pl == g_teller", body)
        self.assertNotIn("选择目标", body)
        self.assertNotIn("的答案", body)

    def test_skill_confirm_pushes_targets_once(self) -> None:
        body = self.body("BOTC_SkillConfirmCore")
        self.assertIn("BOTC_ChoiceOrigCapture(p);", body)
        self.assertLess(
            body.index("BOTC_ChoiceOrigCapture(p);"),
            body.index("BOTC_WraithNoteTarget(p);"),
        )

    def test_answers_are_pushed_from_pm_info(self) -> None:
        body = self.body("BOTC_PmInfo")
        self.assertIn("BOTC_WraithNoteAnswer(p, s);", body)
        self.assertLess(body.index("BOTC_InfoWrap(s);"), body.index("BOTC_WraithNoteAnswer(p, s);"))

    def test_wake_push_covers_all_alignments_before_join(self) -> None:
        body = self.body("BOTC_WraithNoteWake")
        push = body.index("BOTC_WraithPush(q,")
        align_gate = body.index("BOTC_SeatAlign(q) == 1")
        join = body.index("BOTC_WraithJoinChat(q);")
        self.assertLess(push, align_gate, "唤醒推送必须先于阵营判断，善良玩家也要推送")
        self.assertLess(align_gate, join, "只有真实邪恶才同步入聊")

    def test_join_uses_private_chat_without_skill_panel(self) -> None:
        body = self.body("BOTC_WraithJoinChat")
        self.assertIn("BOTC_TellerPmTo(q);", body)
        self.assertIn("BOTC_JoinSess(pw, s);", body)
        self.assertNotIn("BOTC_SkillOpen", body)
        self.assertNotIn("BOTC_SkillBtn", body)

    def test_seat_is_converted_to_player_for_private_chat(self) -> None:
        # g_mySess / g_member / BOTC_PmStore / BOTC_JoinSess / BOTC_Leave 都按玩家记。
        push = self.body("BOTC_WraithPush")
        self.assertIn("pl = g_who[w];", push)
        self.assertIn("BOTC_PmStore(pl, s);", push)
        join = self.body("BOTC_WraithJoinChat")
        self.assertIn("pq = g_who[q];", join)
        self.assertIn("s = g_mySess[pq];", join)
        self.assertIn("g_member[(s * 14) + pq]", join)
        self.assertIn("pw = g_who[w];", join)
        self.assertIn("BOTC_JoinSess(pw, s);", join)
        leave = self.body("BOTC_WraithLeaveChat")
        self.assertIn("g_wraithMine[p] != s", leave)
        self.assertIn("g_mySess[p] != s", leave)
        self.assertIn("BOTC_Leave(p);", leave)

    def test_identity_is_seat_and_player_name_only(self) -> None:
        wake = function_body(self.text, "BOTC_WraithNoteWake", raw=True)
        target = function_body(self.text, "BOTC_WraithNoteTarget", raw=True)
        cancel = function_body(self.text, "BOTC_WraithNoteCancel", raw=True)
        answer = function_body(self.text, "BOTC_WraithNoteAnswer", raw=True)
        # 唤醒 / 目标 / 取消 / 答案的身份都用 BOTC_NameStr（座位号 + 玩家名占位符）
        self.assertIn('"【亡魂】" + BOTC_NameStr(q) + " 被唤醒。"', wake)
        self.assertIn('"【亡魂】" + BOTC_NameStr(p) + " 选择目标："', target)
        self.assertIn('"【亡魂】" + BOTC_NameStr(p) + " 取消了技能。"', cancel)
        self.assertIn('"【亡魂】" + BOTC_NameStr(seat) + " 的答案："', answer)
        # 任何地方都不再出现角色名 / 真实身份 / 角色卡
        for banned in (
            "BOTC_WraithRoleName",
            "BOTC_RoleNameSafe",
            "BOTC_SeatRoleStr",
            "BOTC_SeatTrueRole",
            "g_mark",
            "g_roleName",
            "（酒鬼）",
            "（疯子）",
            "（悟道者）",
            "BOTC_RoleHtml",
            "BOTC_ShowRole",
        ):
            self.assertNotIn(banned, self.raw_helpers, f"亡魂推送不得出现 {banned}")

    def test_helpers_do_not_claim_night_wake_state(self) -> None:
        self.assertNotIn("g_wokeTonight", self.helpers)
        self.assertNotIn("g_roleAct[180]", self.helpers)
        self.assertNotIn("BOTC_SkillOpen", self.helpers)

    def test_answer_filter_allows_info_and_result_only(self) -> None:
        body = function_body(self.text, "BOTC_WraithNoteAnswer", raw=True)
        self.assertIn("cat != c_sysInfo && cat != c_sysResult", body)
        self.assertIn("你被唤醒了", body)
        self.assertIn("说书人收回了你的技能", body)

    def test_duplicate_guards(self) -> None:
        self.assertIn("g_wraithAwakeNow[q]", self.body("BOTC_WraithNoteWake"))
        self.assertIn("s == g_wraithLastTgt[p]", self.body("BOTC_WraithNoteTarget"))
        self.assertIn("g_wraithCancelTold[p]", self.body("BOTC_WraithNoteCancel"))
        self.assertIn("s == g_wraithLastAns[seat]", self.body("BOTC_WraithNoteAnswer"))

    def test_state_resets_at_night_and_new_game(self) -> None:
        self.assertIn("BOTC_WraithReset();", self.body("BOTC_NightGo"))
        self.assertIn("BOTC_WraithReset();", self.body("BOTC_ResetGameVars"))
        self.assertIn("BOTC_WraithReset();", self.body("BOTC_GrimInitData"))
        reset = self.body("BOTC_WraithReset")
        for name in (
            "g_wraithSeen",
            "g_wraithAwakeNow",
            "g_wraithLastTgt",
            "g_wraithLastAns",
            "g_wraithCancelTold",
            "g_wraithSess",
            "g_wraithMine",
            "g_wraithCanSee",
            "g_wraithStepDone",
        ):
            self.assertIn(name, reset)

    def test_no_chat_commands_for_the_wraith(self) -> None:
        # 亡魂不需要指令，也不做玩家自主开关眼。
        raw = function_body(self.text, "BOTC_ChatDo", raw=True)
        self.assertNotIn("-睁眼", raw)
        self.assertNotIn("-闭眼", raw)
        self.assertNotIn("BOTC_WraithEyeCmd", raw)

    def test_every_push_path_shares_the_state_gate(self) -> None:
        # 唤醒 / 目标 / 取消 / 答案 / 入聊 / 集体入聊都必须过同一个状态判定：
        # 中毒、醉酒、死亡的亡魂既不入聊，也拿不到任何信息。
        for name in ("BOTC_WraithPush", "BOTC_WraithJoinChat", "BOTC_WraithGroupWake"):
            self.assertIn("BOTC_WraithSeesTonight(w)", self.body(name), name)
        for name in (
            "BOTC_WraithNoteWake",
            "BOTC_WraithNoteTarget",
            "BOTC_WraithNoteCancel",
            "BOTC_WraithNoteAnswer",
        ):
            body = self.body(name)
            self.assertTrue(
                "BOTC_WraithAny()" in body or "BOTC_WraithSeesTonight(w)" in body,
                name,
            )

    def test_wraith_has_its_own_night_step(self) -> None:
        # 夜序里补了亡魂的非唤醒节点（首夜第 3 位 / 其他夜晚第 1 位）：到点判定一次并固定，不唤醒本人。
        table = self.body("BOTC_NightOrderInit") if "BOTC_NightOrderInit" in self.text else ""
        self.assertIn("g_noAllFirst[180] = 3;", self.text)
        self.assertIn("g_noAllOther[180] = 1;", self.text)
        wake = self.body("BOTC_AutoWakeNext")
        self.assertIn("BOTC_WraithStep(stepOrd)", wake)
        self.assertLess(wake.index("BOTC_WraithStep(stepOrd)"), wake.index("BOTC_NonWakeOrderStep(stepOrd)"))
        step = function_body(self.text, "BOTC_WraithStep", raw=True)
        self.assertIn("BOTC_NightOrder(180)", step)
        # 入夜不再单独发「看不到」：结论只在夜序位上说一次。
        night = self.body("BOTC_NightGo")
        self.assertNotIn("BOTC_WraithNightTell", night)

    def test_death_leaves_all_chats(self) -> None:
        # 红叉死亡与夜间死亡 token 两条落账路径都要退出私聊，且之后不再被加入。
        self.assertIn("BOTC_WraithDeath(q);", self.body("BOTC_MarkDeadPlainCore"))
        self.assertIn("BOTC_WraithDeath(q);", self.body("BOTC_MarkDeathRowTokCore"))
        death = self.body("BOTC_WraithDeath")
        self.assertIn("BOTC_WraithLeaveAll();", death)

    def test_group_wake_is_covered(self) -> None:
        # 军团「想要死亡」也是邪恶玩家被唤醒 → 睁眼的亡魂同步入聊。
        self.assertIn("BOTC_WraithGroupWake(s,", self.body("BOTC_DWLegionOpen"))

    def test_jinx_wiring(self) -> None:
        raw = lambda name: function_body(self.text, name, raw=True)
        # 瘟疫医生：改为一名爪牙玩家获得亡魂能力。
        self.assertIn("role == 180", self.body("BOTC_PlagueDoctorPick"))
        # 炼金术士：不获得亡魂能力 + 说书人提示。
        self.assertIn("g_gridSlot[q] == 180", self.body("BOTC_AlcBorrowOpen"))
        self.assertIn("炼金术士×亡魂", raw("BOTC_AlcBorrowOpen"))
        # 姑获鸟：改为亡魂保留能力。
        self.assertIn("r == 180", self.body("BOTC_GuhuoRoleAllowed"))
        self.assertIn("姑获鸟×亡魂", raw("BOTC_GuhuoExecCheck"))
        # 戏子（改）：互为克星，同一时间只能有一个在场。
        self.assertIn("r == 180", self.body("BOTC_ActorJinxRole"))

    def test_wraith_is_a_non_wake_night_node_but_not_on_boards(self) -> None:
        # 夜序只补一个非唤醒节点（判定今晚能不能发动），不占 g_roleAct、不进唤醒面板。
        self.assertIn("g_noAllFirst[180] = 3;", self.text)
        self.assertIn("g_noAllOther[180] = 1;", self.text)
        self.assertNotIn("g_roleAct[180]", self.text)
        # 仍然不进板池 / 随机配板 / 追忆 / token 表。
        self.assertNotIn("g_boardRole", self.helpers)

    def test_no_night_end_summary(self) -> None:
        self.assertNotIn("NightSummary", self.text)
        self.assertNotIn("夜晚汇总", self.helpers)


if __name__ == "__main__":
    unittest.main()
