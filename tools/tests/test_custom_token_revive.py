"""自定义 token 方案 V5：复活能力自动化（2026-12-26）。

V5 只接「复活」这一档（kind 2），口径与内置 42 / 43 / 113 完全一致：
  1. 当夜按存活：BOTC_PendingRevive 认自定义复活 token → 可被唤醒、可被选为目标、不计入胜负死亡数。
  2. 天亮：本来没死 → 静默撤标（不播报、不私聊）；已公开死亡 → 天亮队列 ② 自动复活，
     撤红叉 + 只播一次 + 恢复一次性能力，清标与 42 / 43 / 113 一起做。
  3. 白天：已公开死亡 → 立即复活（复用 BOTC_DeathToggle 的复活分支，与 113 的白天分支同一段收口）。
  4. 与自定义死亡 token 同座：已公开死亡时 ② 先复活（③ 的 pending 被清，不重复播报）；
     还没公开死亡时 ① 把复活标记静默撤掉，③ 照常公布死亡（V4 链路不失效）。
  5. 撤销 / 换局 / 角色变化：复活状态只存在 g_cTokOn，标记被清掉即等于没有复活状态。
  6. kind 0 / 3 仍然只写标记（醉酒中毒留 V6）。

行为用例在 galaxy_lite 里执行脚本的真实函数体；接线用结构断言锁定。
BOTC_DeathToggle / BOTC_ClearDeath / BOTC_RestoreOneShot 是既有共享收口，这里用可观测替身记录调用。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, Interpreter, Parser, tokenize

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

BLOCK_SIZE = 196 * 256
TELLER = 1
SEAT = 3
OTHER_SEAT = 4
CUSTOM = 256
CUSTOM_DEATH = 257
CUSTOM_REVIVE = 258

CONSTANTS = {
    "c_tokIdCap": 512,
    "c_tokBuiltinUsedMax": 231,
    "c_tokCustomMin": 256,
    "c_tokCustomMax": 447,
    "c_tokCustomSlots": 192,
    "c_tokKindNone": 0,
    "c_tokKindDeath": 1,
    "c_tokKindRevive": 2,
    "c_tokKindImpair": 3,
}

# 死亡类型表（脚本里 BOTC_GrimInitData 的子集）：只给 V4 死亡链路用。
DEATH_TOKENS = (16, 19, 21, 10)
DEATH_KINDS = (1, 1, 2, 3)
DEATH_BY_DEMON = (1, 0, 0, 0)
DEATH_IMP = (1, 0, 0, 0)

REAL = (
    "BOTC_TokStored",
    "BOTC_TokKindOf",
    "BOTC_TokGet",
    "BOTC_TokSet",
    "BOTC_TokCustomLive",
    "BOTC_TokCustomToggle",
    "BOTC_SeatHasCustomDeathTok",
    "BOTC_SeatHasCustomReviveTok",
    "BOTC_CustomReviveTokClear",
    "BOTC_CustomReviveApply",
    "BOTC_CustomTokApply",
    "BOTC_IsDeathTok",
    "BOTC_DeathTokClearOthers",
    "BOTC_SeatDead",
    "BOTC_SeatRegDead",
    "BOTC_SettledDead",
    "BOTC_PendingRevive",
    "BOTC_CanWakeAt",
    "BOTC_CustomDeathTokApply",
    "BOTC_CustomDeathTokClear",
    "BOTC_DeathTokTail",
    "BOTC_DawnRevealCore",
    "BOTC_CustomTokRelease",
)

_SOURCE_CACHE: dict[str, str] = {}


def load_script() -> str:
    if "source" not in _SOURCE_CACHE:
        _SOURCE_CACHE["source"] = SCRIPT.read_bytes().decode("utf-8-sig")
    return _SOURCE_CACHE["source"]


def load_clean() -> str:
    if "clean" not in _SOURCE_CACHE:
        _SOURCE_CACHE["clean"] = mask_galaxy_comments_and_strings(load_script())
    return _SOURCE_CACHE["clean"]


def _locate(name: str) -> tuple[int, int]:
    clean = load_clean()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return opening, closing
    raise AssertionError(f"脚本里找不到函数 {name}()")


def code_body(name: str) -> str:
    """只去掉注释、保留字符串字面量的函数体，供 galaxy_lite 执行。"""
    opening, closing = _locate(name)
    return strip_comments(load_script()[opening + 1 : closing])


def strip_comments(text: str) -> str:
    out: list[str] = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        nxt = text[index + 1] if index + 1 < size else "\0"
        if char == '"':
            out.append(char)
            index += 1
            while index < size:
                inner = text[index]
                out.append(inner)
                if inner == "\\" and index + 1 < size:
                    out.append(text[index + 1])
                    index += 2
                    continue
                index += 1
                if inner == '"':
                    break
            continue
        if char == "/" and nxt == "/":
            while index < size and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and nxt == "*":
            index += 2
            while index + 1 < size and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def masked_body(name: str) -> str:
    opening, closing = _locate(name)
    return load_clean()[opening + 1 : closing]


def declared_capacity(name: str) -> int:
    match = re.search(
        rf"^[ \t]*(?:bool|int|string)\s*\[\s*(\d+)\s*\]\s+{re.escape(name)}\s*;",
        load_clean(),
        re.MULTILINE,
    )
    if match is None:
        raise AssertionError(f"脚本里找不到数组声明 {name}")
    return int(match.group(1))


def str_array(size: int, label: str) -> Array:
    arr = Array(size, label)
    arr.data = [""] * size
    return arr


def int_array(size: int, label: str, default: int = 0) -> Array:
    arr = Array(size, label)
    arr.data = [default] * size
    return arr


_PARAM_CACHE: dict[str, tuple[str, ...]] = {}


def _param_names(name: str) -> tuple[str, ...]:
    if name not in _PARAM_CACHE:
        clean = load_clean()
        names: list[str] = []
        for match in FUNCTION_DEF.finditer(clean):
            if match.group(1) != name:
                continue
            opening = match.end() - 1
            header = clean[match.start() : opening]
            inner = header[header.index("(") + 1 : header.rindex(")")]
            names = [part.split()[-1] for part in inner.split(",") if part.strip()]
            break
        _PARAM_CACHE[name] = tuple(names)
    return _PARAM_CACHE[name]


class ReviveHarness:
    """执行脚本里真实的自定义 token 复活链路（PendingRevive / 放置 / 天亮复活 / 释放）。"""

    def __init__(self) -> None:
        self.scope = dict(CONSTANTS)
        self.scope["g_teller"] = TELLER
        self.scope["g_tokOn"] = Array(BLOCK_SIZE, "g_tokOn")
        self.scope["g_cTokOn"] = Array(BLOCK_SIZE, "g_cTokOn")
        self.scope["g_grimSnapTok"] = Array(BLOCK_SIZE, "g_grimSnapTok")
        self.scope["g_fakeTok"] = Array(14 * 256, "g_fakeTok")
        self.scope["g_tokName"] = str_array(512, "g_tokName")
        self.scope["g_tokShort"] = str_array(512, "g_tokShort")
        self.scope["g_tokIcon"] = str_array(512, "g_tokIcon")
        self.scope["g_tokKind"] = Array(512, "g_tokKind")
        self.scope["g_tokRole"] = int_array(512, "g_tokRole", -1)
        self.scope["g_tokBindRole"] = int_array(512, "g_tokBindRole", -1)
        self.scope["g_tokWho"] = Array(14, "g_tokWho")
        self.scope["g_cTokAlloc"] = int_array(192, "g_cTokAlloc", -1)
        self.scope["g_cTokN"] = 0
        self.scope["g_cTokTruncNotified"] = False
        self.scope["g_board"] = 7
        self.scope["g_started"] = True
        self.scope["g_isNight"] = True
        self.scope["g_dayNum"] = 1
        self.scope["g_nightNum"] = 1
        # 死亡类型表
        self.scope["g_deathN"] = len(DEATH_TOKENS)
        self.scope["g_deathTok"] = Array(32, "g_deathTok")
        self.scope["g_deathKind"] = Array(32, "g_deathKind")
        self.scope["g_deathByDemon"] = Array(32, "g_deathByDemon")
        self.scope["g_deathImp"] = Array(32, "g_deathImp")
        for index, token in enumerate(DEATH_TOKENS):
            self.scope["g_deathTok"].set(index, token)
            self.scope["g_deathKind"].set(index, DEATH_KINDS[index])
            self.scope["g_deathByDemon"].set(index, DEATH_BY_DEMON[index])
            self.scope["g_deathImp"].set(index, DEATH_IMP[index])
        # 每格的死亡 / 复活记录
        for name, default in (
            ("g_deadKind", 0),
            ("g_deadByDemon", 0),
            ("g_deadType", -1),
            ("g_deadNightNum", 0),
            ("g_deadDay", 0),
            ("g_deadClaimDay", -1),
            ("g_revFxCt", 0),
            ("g_revFxSnd", 0),
            ("g_zombUsed", 0),
            ("g_skinTarget", 0),
            ("g_seatFirstNight", 0),
        ):
            self.scope[name] = int_array(14, name, default)
        for name in (
            "g_deadShown",
            "g_deadPending",
            "g_deadByCTok",
            "g_liveCorpse",
            "g_liveCorpseLost",
            "g_zombFake",
            "g_deathLearned",
            "g_farmPending",
            "g_goonChosenBy",
            "g_levJinxLost",
            "g_riotJinxLost",
            "g_skinChainBroken",
            "g_leftDeadP",
            "g_hatDone",
            "g_levJinxWake",
            "g_riotJinxWake",
            "g_who",
        ):
            self.scope[name] = Array(14, name)
        for seat in range(14):
            self.scope["g_who"].set(seat, seat)
        self.scope["g_mayorAskCTok"] = 0          # 【V4 派生】释放时清掉挂起中的自定义死亡
        self.scope["g_mark"] = Array(196, "g_mark")
        self.scope["g_roleAct"] = Array(200, "g_roleAct")
        self.scope["g_roleAct"].set(0, 1)          # 默认角色：夜晚主动
        self.scope["g_exoBlock"] = 0
        self.scope["g_exoNight"] = 0
        self.scope["g_summonerDone"] = False
        self.scope["g_tcSeat"] = 0
        self.scope["g_tcPending"] = 0
        self.scope["g_twinA"] = 0
        self.scope["g_twinRemake"] = False
        self.scope["g_leftMark"] = False
        self.toggles: list[tuple[int, int, int, int]] = []
        self.announces: list[str] = []
        self.restores: list[int] = []
        self.clear_calls: list[int] = []
        self.choirboy: list[int] = []
        self.pms: list[tuple[int, str]] = []
        self.notices: list[tuple[int, str]] = []
        self.compiled = {name: Parser(tokenize(code_body(name))).parse_program() for name in REAL}
        self.funcs: dict[str, object] = {
            "BOTC_LivingCorpseCountsAlive": lambda q: False,
            "BOTC_DeathRowOf": self.death_row_of,
            "BOTC_DeathBlocker": lambda q, kind, by, ig: "",
            # 本文件只测「死亡 / 复活两档互不干扰」：绑定角色一律按非恶魔，不触发恶魔击杀派生。
            "BOTC_CustomTokBoundDemon": lambda t: False,
            "BOTC_MayorTakeOver": lambda q, row, by, sr, src, tp, tok: False,
            "BOTC_NanaLinkCheck": lambda q: None,
            "BOTC_PublicDead": lambda q: bool(self.scope["g_deadShown"].get(q)),
            "BOTC_PublishDeathNow": self.publish,
            "BOTC_ClearDeath": self.clear_death,
            "BOTC_RestoreOneShot": self.restore_one_shot,
            "BOTC_DeathToggle": self.death_toggle,
            "BOTC_HasAbility": lambda q, r: False,
            "BOTC_KeepsAbilityAlive": lambda q: False,
            "BOTC_IsLunatic": lambda q: False,
            "BOTC_SomeoneDiedToday": lambda: False,
            "BOTC_BorrowedSpyWidow": lambda q, r: False,
            "BOTC_NightLimitUsed": lambda q, r: False,
            "BOTC_LeechHostMode": lambda q: False,
            "BOTC_WitchCanAct": lambda q: True,
            "BOTC_MissionaryActive": lambda: False,
            "BOTC_ChoirboyKingDead": lambda: False,
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
            "BOTC_NameStr": lambda q: f"座位{q - 1}",
            "BOTC_Notice": self.notice,
            "BOTC_NoticeKeep": self.notice,
            # 【V6】放置入口在写入之前统一问一次「无神论者拦不拦」；本文件只测复活档，不拦。
            "BOTC_AtheistBlockTokAdd": lambda ob, seat, t: False,
            "BOTC_AtheistImpairNotice": lambda seat, kind, t: None,
            "BOTC_PmStore": self.pm_store,
            "BOTC_GrimRender": lambda ob: None,
            "BOTC_HatDeath": lambda q: None,
            "BOTC_BansheeAnnounce": lambda q: None,
            "BOTC_ChoirboyCheck": lambda q: self.choirboy.append(q),
            "BOTC_BartenderSync": lambda: None,
            "BOTC_GoonRelease": lambda q: None,
            "BOTC_PlaySfx": lambda name: None,
            "BOTC_PubAnnounce": self.pub_announce,
            "BOTC_PeriodRecord": lambda text: None,
            "BOTC_PeriodStr": lambda: "第 1 天",
            "BOTC_DeadKindStr": lambda q: "夜间死亡",
            "BOTC_DeclareRender": lambda: None,
            "BOTC_MoonChildCheck": lambda q, src: None,
            "BOTC_KlutzCheck": lambda q, src: None,
            "BOTC_CogDeathCheck": lambda q, src: None,
            "BOTC_SailorSync": lambda: None,
            "BOTC_LleechSync": lambda: None,
            "BOTC_TeaLadySync": lambda: None,
            "BOTC_VillageSync": lambda: None,
            "BOTC_DeadVoteMarkClear": lambda q: None,
            "BOTC_DeathChoiceEnd": lambda q: None,
        }
        for name in REAL:
            self.funcs[name] = self._make(name)
        self.scope["g_tokWho"].set(TELLER, SEAT)
        self.scope["g_mark"].set((TELLER * 14) + SEAT, 1)      # 角色 0（镇民）
        self.scope["g_mark"].set((TELLER * 14) + OTHER_SEAT, 1)

    # ── 脚本函数的真实执行 ─────────────────────────────────────
    def notice(self, player: int, message: str) -> None:
        self.notices.append((player, message))

    def pm_store(self, player: int, message: str) -> None:
        self.pms.append((player, message))

    def pub_announce(self, message: str) -> None:
        self.announces.append(message)

    def publish(self, q: int) -> None:
        """BOTC_PublishDeathNow 的可观测替身：记一次播报并公开红叉。"""
        self.announces.append(f"【结果】{q} 已死亡。")
        self.scope["g_deadShown"].set(q, True)
        self.scope["g_deadPending"].set(q, False)

    def restore_one_shot(self, q: int) -> None:
        """BOTC_RestoreOneShot 的可观测替身：只记录「一次性能力恢复了」。"""
        self.restores.append(q)

    def death_toggle(self, q: int, kind: int, by_demon: int, src_role: int) -> None:
        """BOTC_DeathToggle 的可观测替身：只记录调用；已公开死亡时按真实复活分支收口一次。"""
        self.toggles.append((q, kind, by_demon, src_role))
        if not self.scope["g_deadShown"].get(q):
            return
        self.clear_death(q)
        self.restores.append(q)
        self.announces.append(f"【结果】座位{q - 1} 已复活。")

    def clear_death(self, q: int) -> None:
        """BOTC_ClearDeath 的可观测替身：清死亡记录 + 该格的自定义死亡标记（与真实函数同口径）。"""
        self.clear_calls.append(q)
        self.scope["g_deadShown"].set(q, False)
        self.scope["g_deadPending"].set(q, False)
        self.scope["g_deadByCTok"].set(q, False)
        self.scope["g_deadKind"].set(q, 0)
        self.scope["g_deadByDemon"].set(q, 0)
        self.scope["g_deadType"].set(q, -1)
        self.scope["g_deadNightNum"].set(q, 0)
        self.scope["g_deadDay"].set(q, 0)
        self.scope["g_deadClaimDay"].set(q, -1)
        for t in range(CUSTOM, CUSTOM + 8):
            if self.scope["g_tokKind"].get(t) == CONSTANTS["c_tokKindDeath"]:
                self.scope["g_cTokOn"].set((((TELLER * 14) + q) * 256) + (t - 256), False)

    def death_row_of(self, kind: int, by_demon: int) -> int:
        """与脚本同口径的最小实现：先精确匹配 (kind, byDemon)，再退到同 kind，最后 0。"""
        rows = range(len(DEATH_TOKENS))
        for row in rows:
            if DEATH_KINDS[row] == kind and DEATH_BY_DEMON[row] == by_demon:
                return row
        for row in rows:
            if DEATH_KINDS[row] == kind:
                return row
        return 0

    def _make(self, name: str):
        def call(*args):
            interp = Interpreter(self.scope, self.funcs, lenient=False)
            for param, value in zip(_param_names(name), args):
                interp.frame.vars[param] = value
            return interp.run(self.compiled[name])

        return call

    def call(self, name: str, *args):
        return self.funcs[name](*args)

    # ── 场景准备 ───────────────────────────────────────────────
    def assign(self, kinds) -> None:
        """按顺序分配自定义 token（下标 0 起 = 256 起），kinds = 每枚的能力档。"""
        for index, kind in enumerate(kinds):
            token = CUSTOM + index
            self.scope["g_tokName"].set(token, f"自定义{index}")
            self.scope["g_tokShort"].set(token, f"自{index}")
            self.scope["g_tokIcon"].set(token, "botc_role301.dds")
            self.scope["g_tokRole"].set(token, 301)
            self.scope["g_tokBindRole"].set(token, 301)
            self.scope["g_tokKind"].set(token, kind)
            self.scope["g_cTokAlloc"].set(index, 301)
        self.scope["g_cTokN"] = len(kinds)

    def toggle(self, seat: int, token: int) -> None:
        self.scope["g_tokWho"].set(TELLER, seat)
        self.call("BOTC_TokCustomToggle", TELLER, token)

    def dawn_reveal(self, seat: int, kind: int) -> None:
        self.call("BOTC_DawnRevealCore", seat, kind)

    def dead(self, seat: int) -> None:
        """把座位设成「已公开死亡」（红叉 + 死因记录）。"""
        self.scope["g_deadShown"].set(seat, True)
        self.scope["g_deadPending"].set(seat, False)
        self.scope["g_deadKind"].set(seat, 1)
        self.scope["g_deadType"].set(seat, 1)

    def seat_dead(self, seat: int) -> bool:
        return bool(self.call("BOTC_SeatDead", seat))

    def settled_dead(self, seat: int) -> bool:
        return bool(self.call("BOTC_SettledDead", seat))

    def pending_revive(self, seat: int) -> bool:
        return bool(self.call("BOTC_PendingRevive", seat))

    def can_wake(self, seat: int) -> bool:
        return bool(self.call("BOTC_CanWakeAt", seat))

    def marked(self, seat: int, token: int) -> bool:
        return bool(self.call("BOTC_TokGet", TELLER, seat, token))

    def builtin_on(self, seat: int, token: int) -> bool:
        return bool(self.scope["g_tokOn"].get((((TELLER * 14) + seat) * 256) + token))

    def set_builtin(self, seat: int, token: int, on: bool) -> None:
        self.scope["g_tokOn"].set((((TELLER * 14) + seat) * 256) + token, on)

    def custom_marks_on(self, seat: int) -> list[int]:
        return [t for t in range(CUSTOM, CUSTOM + 32) if self.marked(seat, t)]


class NightReviveTests(unittest.TestCase):
    """① 当夜按存活：可被唤醒、可被选为目标、不计入胜负死亡数。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([2])
        self.h.dead(SEAT)

    def test_publicly_dead_seat_blocks_wake_before_placement(self) -> None:
        self.assertTrue(self.h.seat_dead(SEAT))
        self.assertFalse(self.h.can_wake(SEAT))

    def test_night_placement_treats_seat_as_alive(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.assertTrue(self.h.pending_revive(SEAT))
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertTrue(self.h.can_wake(SEAT))
        self.assertFalse(self.h.settled_dead(SEAT))     # 胜负计数先不算死
        self.assertEqual(self.h.announces, [])          # 夜里不提前播报
        self.assertEqual(self.h.toggles, [])             # 夜里不立即复活
        self.assertTrue(any("天亮统一公布" in text for _, text in self.h.pms))

    def test_pending_revive_only_applies_at_night(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.seat_dead(SEAT))
        self.h.scope["g_isNight"] = False
        self.assertFalse(self.h.pending_revive(SEAT))   # 与 42 / 43 / 113 同口径：只算当夜
        self.assertTrue(self.h.seat_dead(SEAT))

    def test_other_seat_is_unaffected(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.pending_revive(OTHER_SEAT))


class DawnReviveTests(unittest.TestCase):
    """② 天亮：自动复活、只播一次、恢复一次性能力。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([2])
        self.h.dead(SEAT)

    def test_dawn_revives_once_and_restores_one_shot(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.h.dawn_reveal(SEAT, 1)
        self.assertEqual(self.h.clear_calls, [SEAT])
        self.assertEqual(self.h.restores, [SEAT])
        self.assertEqual(len(self.h.announces), 1)
        self.assertIn("已复活", self.h.announces[0])
        self.assertFalse(self.h.marked(SEAT, CUSTOM))   # 标记清干净
        self.assertFalse(self.h.seat_dead(SEAT))
        # 同一格再进一次队列：已不再公开死亡 → 不重复播报
        self.h.dawn_reveal(SEAT, 1)
        self.assertEqual(len(self.h.announces), 1)
        self.assertEqual(self.h.restores, [SEAT])

    def test_coexist_with_builtin_marks_announces_once(self) -> None:
        self.h.set_builtin(SEAT, 42, True)
        self.h.set_builtin(SEAT, 113, True)
        self.h.toggle(SEAT, CUSTOM)
        self.h.dawn_reveal(SEAT, 1)
        self.assertEqual(len(self.h.announces), 1)
        self.assertFalse(self.h.builtin_on(SEAT, 42))
        self.assertFalse(self.h.builtin_on(SEAT, 113))
        self.assertFalse(self.h.marked(SEAT, CUSTOM))

    def test_only_that_seat_is_cleared(self) -> None:
        self.h.set_builtin(OTHER_SEAT, 42, True)
        self.h.toggle(SEAT, CUSTOM)
        self.h.dawn_reveal(SEAT, 1)
        self.assertTrue(self.h.builtin_on(OTHER_SEAT, 42))


class DayReviveTests(unittest.TestCase):
    """③ 白天：已公开死亡 → 立即复活；没死 → 什么都不做。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([2])
        self.h.scope["g_isNight"] = False

    def test_day_placement_on_dead_seat_revives_now(self) -> None:
        self.h.dead(SEAT)
        self.h.toggle(SEAT, CUSTOM)
        self.assertEqual(self.h.toggles, [(SEAT, 0, 0, -1)])   # 与 113 白天分支同一段收口
        self.assertFalse(self.h.seat_dead(SEAT))
        self.assertEqual(self.h.restores, [SEAT])
        self.assertEqual(len(self.h.announces), 1)
        self.assertIn("已复活", self.h.announces[0])

    def test_day_placement_on_living_seat_does_nothing(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.assertEqual(self.h.toggles, [])
        self.assertEqual(self.h.announces, [])
        self.assertEqual(self.h.pms, [])
        self.assertEqual(self.h.clear_calls, [])

    def test_night_placement_on_living_seat_does_nothing(self) -> None:
        self.h.scope["g_isNight"] = True
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.assertEqual(self.h.toggles, [])
        self.assertEqual(self.h.announces, [])
        self.assertEqual(self.h.pms, [])


class LivingTargetTests(unittest.TestCase):
    """④ 目标没死：静默撤标，不产生多余播报。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([2])

    def test_silent_clear_has_no_output(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertTrue(self.h.marked(SEAT, CUSTOM))
        self.h.pms.clear()
        self.h.notices.clear()
        self.h.call("BOTC_CustomReviveTokClear", SEAT)
        self.assertFalse(self.h.marked(SEAT, CUSTOM))
        self.assertEqual(self.h.announces, [])
        self.assertEqual(self.h.pms, [])
        self.assertEqual(self.h.notices, [])
        self.assertEqual(self.h.clear_calls, [])        # 不改生死

    def test_revive_kind_does_not_touch_other_marks(self) -> None:
        self.h.assign([2, 0])
        self.h.toggle(SEAT, CUSTOM + 1)                 # kind 0
        self.h.toggle(SEAT, CUSTOM)                     # kind 2
        self.h.call("BOTC_CustomReviveTokClear", SEAT)
        self.assertEqual(self.h.custom_marks_on(SEAT), [CUSTOM + 1])


class RevokeAndResetTests(unittest.TestCase):
    """⑤ 撤销 / 换局 / 角色变化：清理复活状态，不改生死。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([2])
        self.h.dead(SEAT)
        self.h.toggle(SEAT, CUSTOM)

    def test_revoke_only_drops_the_mark(self) -> None:
        self.h.toggle(SEAT, CUSTOM)
        self.assertFalse(self.h.marked(SEAT, CUSTOM))
        self.assertFalse(self.h.pending_revive(SEAT))
        self.assertTrue(self.h.seat_dead(SEAT))        # 撤标不等于处死 / 复活
        self.assertEqual(self.h.announces, [])
        self.assertEqual(self.h.toggles, [])
        self.assertEqual(self.h.clear_calls, [])

    def test_release_clears_revive_state(self) -> None:
        self.h.call("BOTC_CustomTokRelease")
        self.assertEqual(int(self.h.scope["g_cTokN"]), 0)
        self.assertEqual(self.h.custom_marks_on(SEAT), [])
        self.assertFalse(self.h.pending_revive(SEAT))  # 换局 / 换板后不再按存活
        self.assertTrue(self.h.seat_dead(SEAT))

    def test_release_before_start_keeps_death_records(self) -> None:
        self.h.scope["g_started"] = False
        self.h.call("BOTC_CustomTokRelease")
        self.assertEqual(self.h.clear_calls, [])
        self.assertEqual(int(self.h.scope["g_cTokN"]), 0)


class DeathReviveComboTests(unittest.TestCase):
    """⑥ 与 V4 死亡 token 组合：已公开死亡时复活优先，未公开时死亡照常公布。"""

    def setUp(self) -> None:
        self.h = ReviveHarness()
        self.h.assign([1, 2])
        self.h.scope["g_isNight"] = True

    def test_revive_wins_while_publicly_dead(self) -> None:
        self.h.dead(SEAT)
        self.h.toggle(SEAT, CUSTOM)
        self.h.toggle(SEAT, CUSTOM + 1)
        self.assertEqual(self.h.custom_marks_on(SEAT), [CUSTOM, CUSTOM + 1])
        self.assertFalse(self.h.seat_dead(SEAT))       # 复活档压过死亡档
        self.h.dawn_reveal(SEAT, 1)
        self.assertEqual(len(self.h.announces), 1)
        self.assertIn("已复活", self.h.announces[0])
        self.assertFalse(self.h.marked(SEAT, CUSTOM + 1))   # 自定义死亡标记一起清
        self.assertEqual(self.h.custom_marks_on(SEAT), [])

    def test_pending_death_still_publishes_when_not_publicly_dead(self) -> None:
        self.h.toggle(SEAT, CUSTOM)                    # kind 1：夜间只登记待公布
        self.assertTrue(bool(self.h.scope["g_deadPending"].get(SEAT)))
        self.h.toggle(SEAT, CUSTOM + 1)                # kind 2：当夜按存活
        self.assertFalse(self.h.seat_dead(SEAT))
        # 天亮队列 ① 的静默撤标（未公开死亡 → 撤掉复活标记），③ 照常公布死亡
        self.h.call("BOTC_CustomReviveTokClear", SEAT)
        self.h.dawn_reveal(SEAT, 1)                    # 未公开死亡：复活分支直接返回
        self.assertEqual(self.h.announces, [])
        self.h.dawn_reveal(SEAT, 2)
        self.assertEqual(len(self.h.announces), 1)
        self.assertIn("已死亡", self.h.announces[0])
        self.assertTrue(self.h.seat_dead(SEAT))

    def test_custom_death_and_revive_are_independent_kinds(self) -> None:
        self.h.toggle(SEAT, CUSTOM)                    # kind 1
        self.assertEqual(self.h.custom_marks_on(SEAT), [CUSTOM])
        self.assertFalse(bool(self.h.call("BOTC_SeatHasCustomReviveTok", SEAT)))
        self.h.toggle(SEAT, CUSTOM + 1)                # kind 2
        self.assertTrue(bool(self.h.call("BOTC_SeatHasCustomReviveTok", SEAT)))
        self.assertTrue(bool(self.h.call("BOTC_SeatHasCustomDeathTok", SEAT)))


class WiringTests(unittest.TestCase):
    """⑦ 结构接线：判定 / 天亮队列 ①② / 复活收尾 / 分派 / 静默清除。"""

    def test_pending_revive_reads_custom_revive_token(self) -> None:
        body = masked_body("BOTC_PendingRevive")
        self.assertIn("BOTC_SeatHasCustomReviveTok(q)", body)
        self.assertIn("g_isNight", body)               # 仍然只算当夜

    def test_dawn_queue_uses_custom_revive_in_both_loops(self) -> None:
        body = masked_body("BOTC_DawnResolveCore")
        # ①-b 静默撤标 + ② 复活排队：两处都认自定义复活 token
        self.assertEqual(body.count("BOTC_SeatHasCustomReviveTok(q)"), 2)
        self.assertIn("!BOTC_SeatHasCustomReviveTok(q)", body)
        self.assertIn("BOTC_CustomReviveTokClear(q);", body)
        first = body.index("BOTC_SeatHasCustomReviveTok(q)")
        second = body.index("BOTC_SeatHasCustomReviveTok(q)", first + 1)
        # 顺序：①-b 静默撤标 → ② 复活排队 → ③ 死亡排队（复活优先，V4 的死亡扫描仍在）
        self.assertLess(body.index("BOTC_CustomReviveTokClear(q);"), second)
        self.assertLess(second, body.index("BOTC_SeatHasCustomDeathTok(q)"))

    def test_dawn_reveal_clears_custom_revive_with_builtin_marks(self) -> None:
        body = masked_body("BOTC_DawnRevealCore")
        self.assertIn("BOTC_CustomReviveTokClear(q);", body)
        self.assertLess(body.index("BOTC_RestoreOneShot(q);"), body.index("BOTC_CustomReviveTokClear(q);"))
        self.assertLess(body.index("BOTC_CustomReviveTokClear(q);"), body.index("BOTC_PubAnnounce("))

    def test_dispatch_covers_revive_at_placement_entry(self) -> None:
        toggle = masked_body("BOTC_TokCustomToggle")
        self.assertIn("BOTC_CustomTokApply(seat, t, on);", toggle)
        self.assertIn("BOTC_TokKindOf(t) == c_tokKindRevive", toggle)
        self.assertIn("BOTC_CustomReviveApply(seat, t);", toggle)
        # 只有「放置」才结算：撤销分支不调 ReviveApply
        self.assertLess(toggle.index("if (on && BOTC_TokKindOf(t) == c_tokKindRevive)"), toggle.index("BOTC_CustomReviveApply(seat, t);"))
        # 死亡档入口保持 V4 契约不变（只接 kind 1），醉酒中毒留 V6
        apply_body = masked_body("BOTC_CustomTokApply")
        self.assertIn("c_tokKindDeath", apply_body)
        self.assertNotIn("c_tokKindRevive", apply_body)
        self.assertNotIn("c_tokKindImpair", apply_body)

    def test_revive_apply_paths(self) -> None:
        body = masked_body("BOTC_CustomReviveApply")
        self.assertIn("if (!BOTC_PublicDead(q)) {", body)
        self.assertIn("if (g_isNight) {", body)
        self.assertIn("BOTC_DeathToggle(q, 0, 0, -1);", body)
        # 立即复活只走既有收口，不自己再播一遍
        for forbidden in ("BOTC_PubAnnounce", "BOTC_RestoreOneShot", "BOTC_ClearDeath", "BOTC_PlaySfx"):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)

    def test_revive_clear_is_silent_and_never_touches_life_state(self) -> None:
        body = masked_body("BOTC_CustomReviveTokClear")
        self.assertIn("BOTC_TokSet(g_teller, q, t, false);", body)
        self.assertIn("c_tokKindRevive", body)
        for forbidden in ("BOTC_ClearDeath", "BOTC_PubAnnounce", "BOTC_PmStore", "BOTC_Notice"):
            with self.subTest(symbol=forbidden):
                self.assertNotIn(forbidden, body)

    def test_revive_scan_is_zero_cost_outside_board7(self) -> None:
        body = masked_body("BOTC_SeatHasCustomReviveTok")
        self.assertIn("if (g_cTokN <= 0) {", body)
        self.assertLess(body.index("g_cTokN <= 0"), body.index("c_tokCustomMin"))

    def test_clear_death_does_not_clear_revive_marks(self) -> None:
        """与内置 42 / 43 / 113 同口径：复活标记只在天亮 / 复活收尾里清，不在撤死里清。"""
        body = masked_body("BOTC_ClearDeath")
        self.assertNotIn("c_tokKindRevive", body)

    def test_no_new_global_storage_for_revive(self) -> None:
        """复活状态只存在 g_cTokOn 里：不新增按座位的记账数组。"""
        self.assertEqual(declared_capacity("g_cTokOn"), BLOCK_SIZE)
        self.assertEqual(declared_capacity("g_tokKind"), 512)
        self.assertNotIn("g_cTokRevive", load_clean())


if __name__ == "__main__":
    unittest.main()
