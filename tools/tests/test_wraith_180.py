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
ROLE_ID_MAX = 1000        # 角色索引上界（脚本里 c_roleIdMax；数组长度 1001）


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


class NightChainHarness:
    """首夜「非唤醒节点 ↔ 唤醒 / 固定信息」的先后判定：直接跑脚本里的真实函数体。

    2026-12-22 QA（D1）：亡魂只有非唤醒节点、没有 g_roleAct，BOTC_WakeSkipNow() 会把他按
    「今晚不能唤醒」处理，于是整条邪恶信息链（11/13/15/17/19）和科学怪人（4）都会抢在他前面。
    这里用真实 BOTC_WraithBeforeOrd / BOTC_FirstNightInfoHasEarlierWake / BOTC_WraithStep
    复核「没有哲学家 / 炼金术士」和「有哲学家 / 炼金术士」两种顺序。
    """

    REAL_FUNCS = (
        "BOTC_WraithBeforeOrd",
        "BOTC_FirstNightInfoHasEarlierWake",
        "BOTC_WraithStep",
        "BOTC_WraithStepScore",
        "BOTC_AmneFirstNightStep",
    )

    FIRST = {180: 3, 132: 4, 73: 5, 56: 6, 95: 7, 17: 30}
    OTHER = {180: 1, 132: 0, 73: 0, 56: 13, 95: 0, 17: 12}
    ACT = {180: 0, 132: 2, 73: 0, 56: 1, 95: 6, 17: 6}
    TELLER = 2

    def __init__(self, night: int = 1) -> None:
        self.night = night
        self.roles: dict[int, int] = {}
        self.dead: set[int] = set()
        self.told: list[tuple[int, str]] = []
        self.amne_picks: list[int] = []
        self.scope: dict = {
            "g_teller": self.TELLER,
            "g_nightNum": night,
            "g_isNight": True,
            "g_seatN": 0,
            "g_seatList": Array(14, "g_seatList"),
            "g_autoWoke": Array(14, "g_autoWoke"),
            "g_seatOn": Array(14, "g_seatOn"),
            "g_wraithStepDone": Array(14, "g_wraithStepDone"),
            "g_wraithCanSee": Array(14, "g_wraithCanSee"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_amneDoneNight": 0,
        }
        self.funcs: dict = {
            "BOTC_BuildSeatList": self._build_seat_list,
            "BOTC_NightOrderOf": self._night_order_of,
            "BOTC_NightOrder": self._night_order,
            "BOTC_NoFirstOf": lambda r: self.FIRST.get(r, 0),
            "BOTC_NoOtherOf": lambda r: self.OTHER.get(r, 0),
            "BOTC_WakeSkipNow": self._wake_skip_now,
            "BOTC_HasAbility": lambda q, role: self.roles.get(q) == role,
            "BOTC_SeatDead": lambda q: q in self.dead,
            "BOTC_SeatOfRole": self._seat_of_role,
            "BOTC_BoffinWakeSeat": lambda: 0,
            "BOTC_BoffinWakeOrder": lambda q: 0,
            "BOTC_GrantWakeSeat": lambda: 0,
            "BOTC_GrantWakeOrder": lambda q: 0,
            "BOTC_BoffinNestedWakeSeat": lambda: 0,
            "BOTC_BoffinNestedWakeOrder": lambda q: 0,
            "BOTC_WraithJudgeTonight": lambda q: True,
            "BOTC_WraithTellSeat": self._tell,
            "BOTC_AmnePickOpen": self._amne_pick,
        }
        for name in self.REAL_FUNCS:
            self.funcs[name] = self._real(name)

    # ── 座位 ──────────────────────────────────────────────────────
    def sit(self, seat: int, role: int) -> None:
        self.roles[seat] = role
        self.scope["g_seatOn"].set(seat, True)
        self.scope["g_mark"].set((self.TELLER * 14) + seat, role + 1)

    # ── 替身 ──────────────────────────────────────────────────────
    def _build_seat_list(self) -> None:
        n = 0
        for seat in range(2, 14):
            if not self.scope["g_seatOn"].get(seat):
                continue
            self.scope["g_seatList"].set(n, seat)
            n += 1
        self.scope["g_seatN"] = n

    def _night_order_of(self, seat: int) -> int:
        role = self.roles.get(seat)
        if role is None:
            return 0
        table = self.FIRST if self.night <= 1 else self.OTHER
        return table.get(role, 0)

    def _night_order(self, role: int) -> int:
        table = self.FIRST if self.night <= 1 else self.OTHER
        return table.get(role, 0)

    def _wake_skip_now(self, q: int) -> bool:
        # 与脚本同口径的粗粒度替身：没有夜序位 / act == 0（亡魂这类非唤醒节点）/ 失忆者首夜不唤醒。
        role = self.roles.get(q)
        if role is None:
            return True
        if self.ACT.get(role, 0) == 0:
            return True
        if role == 73 and self.night <= 1:
            return True
        return self._night_order_of(q) <= 0

    def _seat_of_role(self, role: int) -> int:
        for seat in sorted(self.roles):
            if self.roles[seat] == role and seat not in self.dead:
                return seat
        return 0

    def _tell(self, q: int, s: str) -> None:
        self.told.append((q, s))

    def _amne_pick(self, q: int) -> None:
        self.amne_picks.append(q)

    def _real(self, name: str):
        params = function_params_raw(name)
        body = code_body(name)

        def wrapper(*args):
            return run_function_body(body, self.scope, self.funcs, params, list(args))

        return wrapper

    # ── 判定 ──────────────────────────────────────────────────────
    def earlier_wake(self, ord_value: int) -> bool:
        return bool(self.funcs["BOTC_FirstNightInfoHasEarlierWake"](ord_value))

    def before_ord(self, ord_value: int) -> bool:
        return bool(self.funcs["BOTC_WraithBeforeOrd"](ord_value))

    def score(self) -> int:
        return int(self.funcs["BOTC_WraithStepScore"]())

    def wake_key(self, seat: int) -> int:
        return (self._night_order_of(seat) * 100) + 50

    def node_sequence(self, names) -> list[str]:
        """按 BOTC_AutoWakeNext 里的真实调用顺序返回这一组非唤醒节点的名字。"""
        body = function_body(load_script(), "BOTC_AutoWakeNext")
        return sorted(names, key=lambda n: body.index(f"{n}(stepOrd)"))

    def first_node(self, step_ord: int, names) -> str:
        for name in self.node_sequence(names):
            if self.funcs[name](step_ord):
                return name
        return ""


_CACHE: dict[str, str] = {}
_PARAMS: dict[str, list[str]] = {}


def code_body(name: str) -> str:
    """函数体：注释换成空格、字符串原样保留（可直接交给 galaxy_lite 执行）。"""
    if name not in _CACHE:
        clean = mask_galaxy_comments_and_strings(load_script())
        raw = load_script()
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            closing = matching_brace(clean, opening)
            if closing < 0:
                continue
            _CACHE[name] = strip_comments(raw[opening + 1 : closing])
            break
        else:
            raise AssertionError(f"脚本里找不到函数 {name}()")
    return _CACHE[name]


def function_params_raw(name: str) -> list[str]:
    if name not in _PARAMS:
        clean = mask_galaxy_comments_and_strings(load_script())
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            signature = clean[match.start() : match.end()]
            inner = signature[signature.index("(") + 1 : signature.rindex(")")]
            _PARAMS[name] = [part.strip().split()[-1] for part in inner.split(",") if part.strip()]
            break
        else:
            raise AssertionError(f"脚本里找不到函数 {name}()")
    return _PARAMS[name]


def strip_comments(text: str) -> str:
    """只把 ``//`` 注释换成空格，保留字符串字面量。"""
    out: list[str] = []
    in_str = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] not in "\r\n":
                out.append(" ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


class WraithBeforeEvilChainTests(unittest.TestCase):
    """D1（2026-12-22 QA）：首夜第 3 位的判定不能被整条邪恶信息链越过。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_pending_wraith_defers_every_evil_info_step(self) -> None:
        # 没有哲学家 / 炼金术士：过去 11/13/15/17/19 会整条先跑完，亡魂最后才判定。
        for evil_ord in (11, 13, 15, 17, 19):
            with self.subTest(ord=evil_ord):
                h = NightChainHarness()
                h.sit(7, 180)
                h.sit(5, 17)                       # 投毒者：首夜第 30 位，不会早于 11
                self.assertTrue(h.earlier_wake(evil_ord))

    def test_chain_resumes_after_the_wraith_judged(self) -> None:
        h = NightChainHarness()
        h.sit(7, 180)
        h.sit(5, 17)
        self.assertEqual(h.first_node(3050, ["BOTC_WraithStep"]), "BOTC_WraithStep")
        self.assertFalse(h.earlier_wake(11), "判定固定之后，邪恶信息链才继续")
        self.assertEqual(len(h.told), 1, "判定时私聊告知本人一次")

    def test_same_order_with_philosopher_or_alchemist(self) -> None:
        # 场上有哲学家（6）/ 炼金术士（7）时，过去靠他们「有更早唤醒」才碰巧让位；
        # 现在有没有他们都是「亡魂判定 → 哲学家 / 炼金术士行动」。
        for role in (56, 95):
            with self.subTest(role=role):
                h = NightChainHarness()
                h.sit(7, 180)
                h.sit(4, role)
                self.assertTrue(h.earlier_wake(11), "有更早唤醒时邪恶信息链也要让位")
                self.assertEqual(h.first_node(h.wake_key(4), ["BOTC_WraithStep"]), "BOTC_WraithStep")
                self.assertLess(h.score(), h.wake_key(4), "亡魂排序分严格小于本位次唤醒分")

    def test_wraith_precedes_the_amnesiac_node(self) -> None:
        # 首夜还同时有失忆者（第 5 位）时，第 3 位的亡魂判定必须先结算。
        h = NightChainHarness()
        h.sit(7, 180)
        h.sit(6, 73)
        self.assertEqual(
            h.first_node(650, ["BOTC_WraithStep", "BOTC_AmneFirstNightStep"]),
            "BOTC_WraithStep",
        )
        self.assertEqual(h.amne_picks, [], "这一拍还没轮到失忆者")
        self.assertEqual(h.first_node(650, ["BOTC_AmneFirstNightStep"]), "BOTC_AmneFirstNightStep")
        self.assertEqual(h.amne_picks, [6], "下一拍才弹失忆者选能力")

    def test_before_ord_gate(self) -> None:
        h = NightChainHarness()
        h.sit(7, 180)
        self.assertFalse(h.before_ord(2), "卡扎力（2）之前不能让位")
        self.assertTrue(h.before_ord(3))
        self.assertTrue(h.before_ord(11))
        self.assertTrue(h.before_ord(0), "0 = 不限位次")
        h.scope["g_wraithStepDone"].set(7, True)
        self.assertFalse(h.before_ord(11), "已经判定过的夜晚不再让位")

    def test_other_night_position_is_one(self) -> None:
        h = NightChainHarness(night=2)
        h.sit(7, 180)
        self.assertTrue(h.before_ord(1))
        self.assertEqual(h.score(), 99)

    def test_no_wraith_no_defer(self) -> None:
        h = NightChainHarness()
        h.sit(5, 17)
        self.assertFalse(h.earlier_wake(11))

    def test_dead_wraith_does_not_defer(self) -> None:
        # 死亡的亡魂这一步什么都不会发，不能把邪恶信息链整段拖后。
        h = NightChainHarness()
        h.sit(7, 180)
        h.dead.add(7)
        self.assertFalse(h.before_ord(11))

    def test_pre_scan_steps_yield_to_the_wraith(self) -> None:
        wake = function_body(self.text, "BOTC_AutoWakeNext").replace("\r\n", "\n")
        for line in (
            "if ((!BOTC_WraithBeforeOrd(0)) && BOTC_PreGrantStep()) {",
            "if ((!BOTC_WraithBeforeOrd(0)) && g_nightNum == 1 && !g_bountySetupDone[0]) {",
            "if ((!BOTC_WraithBeforeOrd(BOTC_NightOrder(132))) && BOTC_BoffinFirstWakeStep()) {",
            "if ((!BOTC_WraithBeforeOrd(0)) && BOTC_StormEvilStep()) {",
        ):
            self.assertIn(line, wake, line)
        # 非唤醒节点组按位次调用：亡魂（3）在异教领袖（78）与失忆者（5）之前
        self.assertLess(wake.index("BOTC_WraithStep(stepOrd)"), wake.index("BOTC_CultChoiceStep(stepOrd)"))
        self.assertLess(wake.index("BOTC_WraithStep(stepOrd)"), wake.index("BOTC_AmneFirstNightStep(stepOrd)"))

    def test_evil_chain_gate_uses_the_shared_helper(self) -> None:
        body = function_body(self.text, "BOTC_FirstNightInfoHasEarlierWake")
        self.assertIn("BOTC_WraithBeforeOrd(ord)", body)
        # 让位判定必须排在线性扫描之前，否则扫描先 return false 就轮不到亡魂。
        self.assertLess(body.index("BOTC_WraithBeforeOrd(ord)"), body.index("BOTC_BuildSeatList()"))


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


class WraithDisplayTests(unittest.TestCase):
    """D4（2026-12-22 QA）：亡魂要在夜序面板 / 剧本页预览和入夜提示里都看得见。

    现状：BOTC_WakeListHint() 有 r < 0 || r > 174 的 continue，BOTC_NightOrderRender()
    三处 r >= 0 && r <= 172；180 有位次也会真的执行，说书人却拿不到任何预告。
    """

    TELLER = 2
    NIGHT_FIRST = {180: 3, 73: 5, 132: 4, 56: 6}
    NIGHT_OTHER = {180: 1}

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    # ── 夜序面板 / 剧本页预览 ────────────────────────────────────
    def show_set_harness(self, board_roles=(), seated=(), legacy=()):
        scope = {
            "g_teller": self.TELLER,
            "g_board": 1,
            "g_nightNum": 1,
            "g_lmOn": False,
            "g_ordShow": Array(ROLE_ID_MAX + 1, "g_ordShow"),
            "g_ordSeqRole": Array(512, "g_ordSeqRole"),
            "g_ordSeqKey": Array(512, "g_ordSeqKey"),
            "g_ordSeqN": 0,
            "g_noAllFirst": Array(ROLE_ID_MAX + 1, "g_noAllFirst"),
            "g_noAllOther": Array(ROLE_ID_MAX + 1, "g_noAllOther"),
            "g_legacyOn": Array(ROLE_ID_MAX + 1, "g_legacyOn"),
            "g_boardRoleN": Array(256, "g_boardRoleN"),
            "g_boardRole": Array(256 * 256, "g_boardRole"),
            "g_mark": Array(14 * 14, "g_mark"),
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
            "c_roleBuiltinMin": 0,
            "c_roleBuiltinMax": 300,
            "c_roleIdMax": ROLE_ID_MAX,
        }
        for role, pos in self.NIGHT_FIRST.items():
            scope["g_noAllFirst"].set(role, pos)
        for role, pos in self.NIGHT_OTHER.items():
            scope["g_noAllOther"].set(role, pos)
        scope["g_boardRoleN"].set(1, len(board_roles))
        for i, role in enumerate(board_roles):
            scope["g_boardRole"].set((1 * 256) + i, role)
            scope["g_roleName"].set(role, f"角色{role}")
        for seat, role in seated:
            scope["g_mark"].set((self.TELLER * 14) + seat, role + 1)
        for role in legacy:
            scope["g_legacyOn"].set(role, True)
        funcs = {
            "BOTC_BoardValid": lambda b: True,
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= ROLE_ID_MAX,
            "BOTC_NoFirstOf": lambda r: int(scope["g_noAllFirst"].get(r)),
            "BOTC_NoOtherOf": lambda r: int(scope["g_noAllOther"].get(r)),
            "BOTC_NightOrderOf": lambda q: 0,
            # 传奇 / 奇遇过滤只看阵营（4 / 5），这里统一返回外来者，不影响 180 的显示集合断言。
            "BOTC_RoleTeam": lambda r: 2,
        }
        funcs["BOTC_NightOrderRoleShown"] = _real_with(scope, funcs, "BOTC_NightOrderRoleShown")
        return scope, funcs

    def test_panel_set_covers_beyond_172(self) -> None:
        scope, funcs = self.show_set_harness(board_roles=(180,))
        run_function_body(code_body("BOTC_NightOrderShowSet"), scope, funcs, ["b"], [1])
        self.assertTrue(scope["g_ordShow"].get(180), "亡魂（180）必须在夜序面板的显示集合里")

    def test_panel_set_covers_seated_and_legacy_wraith(self) -> None:
        # 说书人改身份 / 赋予能力拿到的 180 也要显示（不在剧本角色列表里时靠座位与 legacy 兜住）。
        scope, funcs = self.show_set_harness(seated=((7, 180),))
        run_function_body(code_body("BOTC_NightOrderShowSet"), scope, funcs, ["b"], [1])
        self.assertTrue(scope["g_ordShow"].get(180))
        scope, funcs = self.show_set_harness(legacy=(180,))
        run_function_body(code_body("BOTC_NightOrderShowSet"), scope, funcs, ["b"], [1])
        self.assertTrue(scope["g_ordShow"].get(180))

    def test_legendary_and_fated_roles_stay_out_of_the_panel(self) -> None:
        # 传奇（team 4）/ 奇遇（team 5）角色，无论内置还是自定义，都不进夜序预览（2026-12-23）。
        scope, funcs = self.show_set_harness(board_roles=(176, 177, 113, 301, 180))
        funcs["BOTC_RoleTeam"] = lambda r: 4 if r in (176, 177) else (5 if r in (113, 301) else 2)
        run_function_body(code_body("BOTC_NightOrderShowSet"), scope, funcs, ["b"], [1])
        for role in (176, 177, 113, 301):
            self.assertFalse(
                scope["g_ordShow"].get(role),
                f"{role} 是传奇 / 奇遇，不能进夜序预览",
            )
        self.assertTrue(scope["g_ordShow"].get(180), "外来者亡魂仍要显示")

    def test_panel_sequence_contains_the_wraith_at_position_three(self) -> None:
        # 面板顺序由 BOTC_OrdSeqBuild 生成：亡魂首夜第 3 位（排序键 350）必须排得出来。
        scope, funcs = self.show_set_harness(board_roles=(180, 132, 73))
        funcs["BOTC_OrdKeyOf"] = _real_with(scope, funcs, "BOTC_OrdKeyOf")
        funcs["BOTC_OrdSeqBuild"] = _real_with(scope, funcs, "BOTC_OrdSeqBuild")
        run_function_body(code_body("BOTC_NightOrderShowSet"), scope, funcs, ["b"], [1])
        funcs["BOTC_OrdSeqBuild"](0)
        seq = [
            (scope["g_ordSeqRole"].get(i), scope["g_ordSeqKey"].get(i))
            for i in range(scope["g_ordSeqN"])
        ]
        self.assertIn((180, 350), seq)
        roles = [role for role, _ in seq]
        self.assertLess(roles.index(180), roles.index(132), "亡魂（3）排在科学怪人（4）之前")
        self.assertLess(roles.index(180), roles.index(73), "亡魂（3）排在失忆者（5）之前")

    # ── 入夜提示 ──────────────────────────────────────────────────
    def test_hint_lists_the_wraith(self) -> None:
        scope = {
            "g_nightNum": 1,
            "g_seatFirstNight": Array(14, "g_seatFirstNight"),
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
        }
        scope["g_roleName"].set(180, "亡魂")
        sent: list[str] = []
        funcs = {
            "BOTC_NonWakeNodeRole": _real_with(scope, {}, "BOTC_NonWakeNodeRole"),
            "BOTC_NonWakeNodeSeat": lambda r: 7 if r == 180 else 0,
            "BOTC_NonWakeNodeDesc": _real_with(scope, {}, "BOTC_NonWakeNodeDesc"),
            "BOTC_SeatDead": lambda q: False,
            "BOTC_NightOrder": lambda r: self.NIGHT_FIRST.get(r, 0),
            "BOTC_WakeHintSend": lambda s, n: sent.append(s),
            "BOTC_BoardManualOnly": lambda: False,
            "IntToString": lambda v: str(v),
        }
        run_function_body(code_body("BOTC_WakeHintNonWakeNodes"), scope, funcs)
        self.assertEqual(len(sent), 1, sent)
        self.assertIn("第 3 位", sent[0])
        self.assertIn("亡魂", sent[0])
        self.assertIn("判定今晚能否发动", sent[0])

    def test_hint_skips_dead_wraith(self) -> None:
        scope = {
            "g_nightNum": 2,
            "g_seatFirstNight": Array(14, "g_seatFirstNight"),
            "g_roleName": Array(ROLE_ID_MAX + 1, "g_roleName"),
        }
        sent: list[str] = []
        funcs = {
            "BOTC_NonWakeNodeRole": _real_with(scope, {}, "BOTC_NonWakeNodeRole"),
            "BOTC_NonWakeNodeSeat": lambda r: 7 if r == 180 else 0,
            "BOTC_NonWakeNodeDesc": _real_with(scope, {}, "BOTC_NonWakeNodeDesc"),
            "BOTC_SeatDead": lambda q: True,
            "BOTC_NightOrder": lambda r: self.NIGHT_OTHER.get(r, 0),
            "BOTC_WakeHintSend": lambda s, n: sent.append(s),
            "BOTC_BoardManualOnly": lambda: False,
            "IntToString": lambda v: str(v),
        }
        run_function_body(code_body("BOTC_WakeHintNonWakeNodes"), scope, funcs)
        self.assertEqual(sent, [], "死亡的亡魂不占一步，提示里不列")

    def test_hint_wiring_and_old_bounds(self) -> None:
        hint = function_body(self.text, "BOTC_WakeListHint")
        self.assertIn("BOTC_WakeHintNonWakeNodes();", hint)
        nodes = function_body(self.text, "BOTC_WakeHintNonWakeNodes")
        self.assertIn("r == 180", nodes)
        # 面板的显示集合改由独立函数装填，旧边界 172 不再截断 180。
        show = function_body(self.text, "BOTC_NightOrderShowSet")
        self.assertIn("c_roleBuiltinMax", show)
        self.assertNotIn("r <= 172", show)
        render = function_body(self.text, "BOTC_NightOrderRender")
        self.assertIn("BOTC_NightOrderShowSet(b);", render)
        self.assertNotIn("r <= 172", render)
        self.assertNotIn("r > 174", nodes)


def _real_with(scope: dict, funcs: dict, name: str):
    params = function_params_raw(name)
    body = code_body(name)

    def wrapper(*args):
        return run_function_body(body, scope, funcs, params, list(args))

    return wrapper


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
        # 2026-12-23：毕业考试（18）的唤醒分支改为「不写 g_awake、只提醒说书人」，
        # 所以本函数里只剩 4 处「置已唤醒」，而且 4 处都配了亡魂推送。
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
        # 炼金术士：不获得亡魂能力 + 说书人提示（2026-12-25 起 7 条相克统一走黑名单助手）。
        self.assertIn("r == 180", self.body("BOTC_AlcJinxIsRole"))
        self.assertIn("BOTC_AlcJinxBorrowBanned(g_gridSlot[q])", self.body("BOTC_AlcBorrowOpen"))
        self.assertIn("亡魂", raw("BOTC_AlcBorrowOpen"))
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
