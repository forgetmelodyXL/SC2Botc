"""失忆者（73）· 戏子（改）（169）黑名单 + 赏金猎人（90）转邪恶弹窗（2026-12-23 / 2026-12-24）。

用户口径：
  · 「戏子」加入失忆者选择能力面板的黑名单，沿用 `BOTC_AmneCanPickRole` 现有机制，
    不影响其他角色的可选性。
  · 失忆者获得赏金猎人能力时不再自动随机挑人：弹窗让说书人指定具体哪名善良角色
    （镇民）被挂上「邪恶」token；弹窗可点取消，取消则不挂 token。
  · 哲学家借到赏金猎人时同样改走这套弹窗（候选排除哲学家本人），不再自动随机挑人。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite），
弹窗出现与确认 / 取消的分流用原文断言锁定，避免另抄一份算法。
"""

import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import FUNCTION_DEF, mask_galaxy_comments_and_strings, matching_brace  # noqa: E402
from galaxy_lite import Array, run_function_body  # noqa: E402

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

ACTOR = 169          # 戏子（改）
AMNESIAC = 73        # 失忆者
BOUNTY = 90          # 赏金猎人
TOKEN_GOOD = 14      # 「善良」token
TOKEN_EVIL = 15      # 「邪恶」token
MANINFO_KIND = 30    # 【失忆者 × 赏金猎人】弹窗 kind


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def function_body(source: str, name: str, clean: bool = True) -> str:
    """取指定函数的函数体（clean=True 时去掉注释与字符串）。"""
    masked = mask_galaxy_comments_and_strings(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return (masked if clean else source)[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def strip_comments(source: str) -> str:
    """只把注释替换成空格，保留字符串字面量（长度与原文一致）。"""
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


def code_body(source: str, name: str) -> str:
    """取函数体：去掉注释、保留字符串（供 galaxy_lite 执行带文案的函数）。"""
    masked = mask_galaxy_comments_and_strings(source)
    stripped = strip_comments(source)
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return stripped[opening + 1 : closing]
    raise AssertionError(f"脚本里找不到函数 {name}()")


def token_arrays() -> Array:
    # 下标公式 ((g_teller * 14) + pick) * 256 + token，g_teller = 1
    return Array(14 * 14 * 256, "g_tokOn")


def run_bounty_apply(text: str, seat: int, pick: int, allowed: bool = True):
    tok = token_arrays()
    tok.set(((1 * 14) + pick) * 256 + TOKEN_EVIL, False)
    tok.set(((1 * 14) + pick) * 256 + TOKEN_GOOD, True)
    cleared = []
    pm = []
    told = []
    run_function_body(
        code_body(text, "BOTC_BountyEvilApply"),
        {"g_teller": 1, "g_tokOn": tok, "g_bountyAskSeat": seat},
        {
            "BOTC_BountyEvilSeatAllowed": lambda s, p: allowed,
            "BOTC_PairClearSeat": lambda q: cleared.append(q),
            "BOTC_GrimRender": lambda who: None,
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_PmStore": lambda who, msg: pm.append(msg),
            # 2026-12-28：确认后当场私聊告知本人，不再依赖首夜的提醒步骤。
            "BOTC_TellAlignChange": lambda q, a: told.append((q, a)),
        },
        params=["seat", "pick"],
        args=[seat, pick],
    )
    return tok, cleared, pm, told


def run_bounty_cancel(text: str, seat: int):
    tok = token_arrays()
    pm = []
    run_function_body(
        code_body(text, "BOTC_BountyEvilCancel"),
        {"g_teller": 1, "g_tokOn": tok, "g_bountyAskSeat": seat},
        {
            "BOTC_NameStr": lambda q: f"座位{q}",
            "BOTC_PmStore": lambda who, msg: pm.append(msg),
        },
        params=["seat"],
        args=[seat],
    )
    return tok, pm


class AmnesiacActorBlacklistTests(unittest.TestCase):
    """戏子（改）不再出现在失忆者可选能力里，其他角色照旧。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_AmneCanPickRole")
        cls.funcs = {
            "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
            "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
        }

    def can_pick(self, role: int) -> bool:
        return bool(run_function_body(self.body, {}, self.funcs, params=["r"], args=[role]))

    def test_actor_is_blocked(self) -> None:
        self.assertFalse(self.can_pick(ACTOR))

    def test_actor_block_is_narrow(self) -> None:
        # 只多挡 169：原来的镇民 / 外来者 / 爪牙 / 自定义角色可选性不变
        for role in (0, 3, 8, 90, 170, 301, 500):
            with self.subTest(role=role):
                self.assertTrue(self.can_pick(role))

    def test_existing_blacklist_still_applies(self) -> None:
        for role in (14, 15, 16, 18, 20, 73, 75, 77, 83, 93, 115, 118, 150):
            with self.subTest(role=role):
                self.assertFalse(self.can_pick(role))

    def test_actor_block_uses_shared_blacklist(self) -> None:
        # 首夜选择网格与失忆角色表共用同一个函数：只在 BOTC_AmneCanPickRole 里加，别处不再重复过滤
        self.assertEqual(self.text.count("bool BOTC_AmneCanPickRole (int r) {"), 1)
        self.assertIn("if (r == 169) {", self.body)
        self.assertIn(
            "return BOTC_AmneCanPickRole(r);",
            function_body(self.text, "BOTC_PickModeRoleAllowed"),
        )


class BountyAskDialogTests(unittest.TestCase):
    """失忆者 / 哲学家获得赏金猎人能力：弹窗出现，确认 / 取消分别走不同函数。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_attach_grant_opens_dialog_for_amnesiac(self) -> None:
        body = function_body(self.text, "BOTC_AttachGrant")
        self.assertIn("if (role == 90 && BOTC_SeatTrueRole(q) == 73) {", body)
        start = body.index("if (role == 90 && BOTC_SeatTrueRole(q) == 73) {")
        block = body[start : start + 120]
        self.assertIn("BOTC_BountyEvilAsk(q);", block)
        self.assertNotIn("BOTC_BountySetupEvilBorrow(q);", block)

    def test_philosopher_path_opens_same_dialog(self) -> None:
        # 哲学家借到赏金猎人同样改走 BOTC_BountyEvilAsk，不再有自动随机挑人的旧路径
        body = function_body(self.text, "BOTC_PhiloPick")
        self.assertIn("if (role == 90 && p >= 2 && p <= 13) {", body)
        start = body.index("if (role == 90 && p >= 2 && p <= 13) {")
        self.assertIn("BOTC_BountyEvilAsk(p);", body[start : start + 120])
        self.assertNotIn("BOTC_BountySetupEvilBorrow", self.text)

    def test_ask_opens_maninfo_with_kind_30(self) -> None:
        opened = []

        def open_seats(seat, title, kind):
            opened.append((seat, kind))
            return None

        run_function_body(
            code_body(self.text, "BOTC_BountyEvilAsk"),
            {"g_teller": 1, "g_bountyAskSeat": 0},
            {
                "BOTC_BountyEvilSeat": lambda: 0,
                "BOTC_NameStr": lambda seat: f"座位{seat}",
                "BOTC_PmStore": lambda who, msg: None,
                "BOTC_ManInfoOpenSeats": open_seats,
            },
            params=["seat"],
            args=[3],
        )
        self.assertEqual(opened, [(3, MANINFO_KIND)])
        # 上下文记在 g_bountyAskSeat，确认 / 取消都靠它判断弹窗还是不是这一位
        self.assertIn("g_bountyAskSeat = seat;", code_body(self.text, "BOTC_BountyEvilAsk"))

    def test_ask_skips_when_evil_town_already_exists(self) -> None:
        opened = []
        run_function_body(
            code_body(self.text, "BOTC_BountyEvilAsk"),
            {"g_teller": 1, "g_bountyAskSeat": 0},
            {
                "BOTC_BountyEvilSeat": lambda: 5,
                "BOTC_NameStr": lambda seat: f"座位{seat}",
                "BOTC_PmStore": lambda who, msg: None,
                "BOTC_ManInfoOpenSeats": lambda seat, title, kind: opened.append(kind),
            },
            params=["seat"],
            args=[3],
        )
        self.assertEqual(opened, [])

    def test_maninfo_wires_kind_30_single_seat_and_cancel(self) -> None:
        open_body = function_body(self.text, "BOTC_ManInfoOpenSeats")
        self.assertIn("kind == 29 || kind == 30", open_body)
        self.assertIn("kind == 28 || kind == 30", open_body)
        self.assertIn("g_miKind == 29 || g_miKind == 30", self.text)

    def test_ok_branch_applies_and_cancel_branch_aborts(self) -> None:
        ok_body = function_body(self.text, "BOTC_ManInfoOk")
        self.assertIn("if (kind == 30) {", ok_body)
        ok_start = ok_body.index("if (kind == 30) {")
        ok_block = ok_body[ok_start : ok_start + 900]
        self.assertIn("BOTC_BountyEvilSeatAllowed(seat, g_evilA)", ok_block)
        self.assertIn("BOTC_BountyEvilApply(seat, g_evilA);", ok_block)

        cancel_body = function_body(self.text, "BOTC_MiCancelApply")
        self.assertIn("if (g_miRole == 41 && g_miKind == 30) {", cancel_body)
        cancel_start = cancel_body.index("if (g_miRole == 41 && g_miKind == 30) {")
        cancel_block = cancel_body[cancel_start : cancel_start + 500]
        self.assertIn("BOTC_BountyEvilCancel(seat);", cancel_block)


class BountySeatAllowedTests(unittest.TestCase):
    """候选校验：在场镇民、不是失忆者本人、不是革命者同伴。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.body = function_body(cls.text, "BOTC_BountyEvilSeatAllowed")

    def allowed(self, seat: int, pick: int, team: int, on: bool = True, pair: bool = False) -> bool:
        seat_on = Array(14, "g_seatOn")
        if 0 <= pick < 14:
            seat_on.set(pick, on)
        return bool(
            run_function_body(
                self.body,
                {"g_seatOn": seat_on},
                {
                    "BOTC_SeatTeam": lambda q: team,
                    "BOTC_RevIsPair": lambda q: pair,
                },
                params=["seat", "pick"],
                args=[seat, pick],
            )
        )

    def test_accepts_townsfolk(self) -> None:
        self.assertTrue(self.allowed(2, 5, 0))

    def test_rejects_self(self) -> None:
        self.assertFalse(self.allowed(5, 5, 0))

    def test_rejects_non_townsfolk(self) -> None:
        for team in (1, 2, 3):
            with self.subTest(team=team):
                self.assertFalse(self.allowed(2, 5, team))

    def test_rejects_empty_or_out_of_range_seat(self) -> None:
        self.assertFalse(self.allowed(2, 5, 0, on=False))
        self.assertFalse(self.allowed(2, 1, 0))
        self.assertFalse(self.allowed(2, 14, 0))

    def test_rejects_revolutionary_pair(self) -> None:
        self.assertFalse(self.allowed(2, 5, 0, pair=True))


class BountyTokenApplyTests(unittest.TestCase):
    """确认后正确挂 token；取消后不挂 token。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def run_apply(self, seat: int, pick: int, allowed: bool = True):
        return run_bounty_apply(self.text, seat, pick, allowed)

    def test_confirm_places_evil_token(self) -> None:
        tok, cleared, pm, told = self.run_apply(2, 5)
        self.assertTrue(tok.get(((1 * 14) + 5) * 256 + TOKEN_EVIL))
        self.assertFalse(tok.get(((1 * 14) + 5) * 256 + TOKEN_GOOD))
        self.assertEqual(cleared, [5])
        self.assertEqual(len(pm), 1)
        self.assertEqual(told, [(5, 1)])

    def test_confirm_does_not_touch_other_seats(self) -> None:
        tok, _, _, _ = self.run_apply(2, 5)
        for seat in (2, 3, 4, 6):
            with self.subTest(seat=seat):
                self.assertFalse(tok.get(((1 * 14) + seat) * 256 + TOKEN_EVIL))

    def test_invalid_target_places_nothing(self) -> None:
        tok, cleared, pm, told = self.run_apply(2, 5, allowed=False)
        self.assertFalse(tok.get(((1 * 14) + 5) * 256 + TOKEN_EVIL))
        self.assertEqual(cleared, [])
        self.assertEqual(pm, [])
        self.assertEqual(told, [])

    def test_cancel_places_nothing(self) -> None:
        tok, pm = run_bounty_cancel(self.text, 3)
        for seat in range(2, 14):
            with self.subTest(seat=seat):
                self.assertFalse(tok.get(((1 * 14) + seat) * 256 + TOKEN_EVIL))
        self.assertEqual(len(pm), 1)
        self.assertIn("取消", pm[0])

    def test_cancel_clears_dialog_context(self) -> None:
        scope = {"g_teller": 1, "g_tokOn": token_arrays(), "g_bountyAskSeat": 3}
        run_function_body(
            code_body(self.text, "BOTC_BountyEvilCancel"),
            scope,
            {
                "BOTC_NameStr": lambda q: f"座位{q}",
                "BOTC_PmStore": lambda who, msg: None,
            },
            params=["seat"],
            args=[3],
        )
        self.assertEqual(scope["g_bountyAskSeat"], 0)


class PhilosopherBountyTests(unittest.TestCase):
    """哲学家借到赏金猎人：同一套弹窗，确认挂 token、取消不挂。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_philosopher_confirm_places_evil_token(self) -> None:
        tok, cleared, pm, told = run_bounty_apply(self.text, 4, 7)
        self.assertTrue(tok.get(((1 * 14) + 7) * 256 + TOKEN_EVIL))
        self.assertFalse(tok.get(((1 * 14) + 7) * 256 + TOKEN_GOOD))
        self.assertEqual(cleared, [7])
        self.assertEqual(len(pm), 1)
        self.assertEqual(told, [(7, 1)])

    def test_philosopher_cancel_places_nothing(self) -> None:
        tok, pm = run_bounty_cancel(self.text, 4)
        for seat in range(2, 14):
            with self.subTest(seat=seat):
                self.assertFalse(tok.get(((1 * 14) + seat) * 256 + TOKEN_EVIL))
        self.assertEqual(len(pm), 1)
        self.assertIn("取消", pm[0])

    def test_candidate_excludes_philosopher_self(self) -> None:
        seat_on = Array(14, "g_seatOn")
        seat_on.set(4, True)
        allowed = run_function_body(
            function_body(self.text, "BOTC_BountyEvilSeatAllowed"),
            {"g_seatOn": seat_on},
            {"BOTC_SeatTeam": lambda q: 0, "BOTC_RevIsPair": lambda q: False},
            params=["seat", "pick"],
            args=[4, 4],
        )
        self.assertFalse(bool(allowed))


class ResetWiringTests(unittest.TestCase):
    """新一局清空弹窗上下文。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()

    def test_new_game_resets_dialog_context(self) -> None:
        body = function_body(self.text, "BOTC_ResetGameVars")
        self.assertIn("g_bountyAskSeat = 0;", body)


if __name__ == "__main__":
    unittest.main()
