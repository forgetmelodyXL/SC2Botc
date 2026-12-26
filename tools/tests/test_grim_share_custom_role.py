"""【一键发送魔典】自定义角色与认知偏差回归（2026-12-26）。

玩家反馈：板 7「自定义剧本」里勾了自定义角色时，说书人点【发送魔典】只提示
「你的魔典上还没有可发送的身份或标注。」，一条标注都发不出去。

根因：`BOTC_GrimShareRoleText()` 的角色下标守卫写成 `role < 0 || role > 174`，
而魔典标记存的是「角色索引 + 1」；301..500 的玩家自定义角色、501..1000 的
DLC 角色全部被判成「没有身份」，整条标注被跳过，`n` 一直是 0。

同批需求（用户 2026-12-26）：带认知偏差的五类（酒鬼 / 疯子 / 悟道者 /
提线木偶 / 隐士）也要能发送，内容按魔典上展示的「他以为的身份」走，
后面用括号补魔典真值身份，形式 `以为的身份（真实：真身）`；
普通隐士（没打「是隐士」179、没有「以为的角色」）按普通角色发送，不拼括号。

覆盖：
  1. 自定义角色 301..500 与 DLC 角色 501..1000 都能生成标注文本；
  2. 空标记 / 没有名称的未定义角色仍然不发（不放开空槽）；
  3. 带「是哲学家 / 是酒鬼」token 的自定义角色按口径拼标签；
  4. 阵营倒置 token 按 BOTC_RoleTeam 给自定义角色加「（邪恶）/（善良）」；
  5. 五类认知偏差都发「以为的身份（真实：真身）」，普通隐士不加括号；
  6. `BOTC_ShareGrim()` 真实函数体在有自定义角色 / 认知偏差的魔典上真的发出
     私聊并起冷却。

`BOTC_RoleIdValid`、`BOTC_GrimShareCogRole`、`BOTC_GrimShareRoleText`、
`BOTC_ShareGrim` 都执行脚本里的真实函数体（galaxy_lite）；范围常量与守卫写法
另做源码断言锁定。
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

TELLER = 2
CUSTOM_ROLE = 350          # 玩家自定义角色（301..500）
CUSTOM_NAME = "占卜师·自定义"
DLC_ROLE = 601             # 原创 DLC 角色（501..1000）
DLC_NAME = "西西里街打手"
BUILTIN_ROLE = 174         # 隐士：旧守卫覆盖到的内置角色，用作对照

# 五类认知偏差：真身角色索引与名字（魔典真值行写的是「他以为的身份」）
DRUNK = 14
LUNATIC = 38
MARIONETTE = 93
ENLIGHTENED = 118
HERMIT = 174
COG_ROLE_NAMES = {
    DRUNK: "酒鬼",
    LUNATIC: "疯子",
    MARIONETTE: "提线木偶",
    ENLIGHTENED: "悟道者",
    HERMIT: "隐士",
}


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


_MASKED: str | None = None


def masked_source() -> str:
    global _MASKED
    if _MASKED is None:
        _MASKED = mask_galaxy_comments_and_strings(load_script())
    return _MASKED


def strip_comments(text: str) -> str:
    """只去掉 `//` 与 `/* */` 注释，保留字符串字面量（标注文本要真跑）。"""
    out: list[str] = []
    index = 0
    in_string = False
    while index < len(text):
        char = text[index]
        following = text[index + 1] if index + 1 < len(text) else "\0"
        if in_string:
            out.append(char)
            if char == "\\" and index + 1 < len(text):
                out.append(text[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and following == "/":
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and following == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def function_body(source: str, name: str) -> str:
    """取指定函数的可执行函数体：注释去掉，字符串字面量保留。"""
    masked = masked_source()
    for match in FUNCTION_DEF.finditer(masked):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(masked, opening)
        if closing < 0:
            continue
        return strip_comments(source[opening + 1 : closing])
    raise AssertionError(f"脚本里找不到函数 {name}()")


_ROLE_TEXT_BODY: str | None = None
_SHARE_BODY: str | None = None
_VALID_BODY: str | None = None
_COG_BODY: str | None = None
_SEAT_TRUE_BODY: str | None = None


def role_text_body() -> str:
    global _ROLE_TEXT_BODY
    if _ROLE_TEXT_BODY is None:
        _ROLE_TEXT_BODY = function_body(load_script(), "BOTC_GrimShareRoleText")
    return _ROLE_TEXT_BODY


def cog_body() -> str:
    global _COG_BODY
    if _COG_BODY is None:
        _COG_BODY = function_body(load_script(), "BOTC_GrimShareCogRole")
    return _COG_BODY


def is_cog_role(role: int) -> bool:
    """执行真实的 BOTC_GrimShareCogRole()。"""
    return bool(run_function_body(cog_body(), {}, {}, params=["r"], args=[role]))


def seat_true_body() -> str:
    global _SEAT_TRUE_BODY
    if _SEAT_TRUE_BODY is None:
        _SEAT_TRUE_BODY = function_body(load_script(), "BOTC_SeatTrueRole")
    return _SEAT_TRUE_BODY


def seat_true_role(mark: int, tokens: tuple[int, ...], seat: int = 5) -> int:
    """执行真实的 BOTC_SeatTrueRole()：魔典真值行的标记 + 该格 token → 真身。"""
    scope = {
        "g_teller": TELLER,
        "g_hermitSeat": 0,
        "g_philoRoleBy": Array(14, "g_philoRoleBy"),
        "g_mark": Array(14 * 14, "g_mark"),
        "g_tokOn": Array(14 * 14 * 256, "g_tokOn"),
    }
    scope["g_mark"].set((TELLER * 14) + seat, mark)
    base = (((TELLER * 14) + seat) * 256)
    for token in tokens:
        scope["g_tokOn"].set(base + token, True)
    return run_function_body(seat_true_body(), scope, {}, params=["q"], args=[seat])


def share_body() -> str:
    global _SHARE_BODY
    if _SHARE_BODY is None:
        _SHARE_BODY = function_body(load_script(), "BOTC_ShareGrim")
    return _SHARE_BODY


def valid_body() -> str:
    global _VALID_BODY
    if _VALID_BODY is None:
        _VALID_BODY = function_body(load_script(), "BOTC_RoleIdValid")
    return _VALID_BODY


_ROLE_RANGE: tuple[int, int] | None = None


def role_range() -> tuple[int, int]:
    """角色索引下界 / 上界：直接读脚本里的常量，避免测试另抄一份。"""
    global _ROLE_RANGE
    if _ROLE_RANGE is None:
        text = load_script()
        low = int(text.split("const int   c_roleBuiltinMin = ")[1].split(";")[0])
        high = int(text.split("const int   c_roleIdMax = ")[1].split(";")[0])
        _ROLE_RANGE = (low, high)
    return _ROLE_RANGE


def role_id_valid(role: int) -> bool:
    """执行真实的 BOTC_RoleIdValid()，范围常量按脚本源码取值。"""
    low, high = role_range()
    return bool(run_function_body(
        valid_body(),
        {"c_roleBuiltinMin": low, "c_roleIdMax": high},
        {},
        params=["r"],
        args=[role],
    ))


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args) -> None:
        self.calls.append(args)


class GrimShareCase:
    """把 BOTC_GrimShareRoleText / BOTC_ShareGrim 拼成一套可执行的桩环境。"""

    def __init__(
        self,
        marks: dict[int, int],
        names: dict[int, str],
        teams: dict[int, int],
        tokens: dict[tuple[int, int], int] | None = None,
        labels: dict[int, int] | None = None,
        seats: tuple[int, ...] = (),
        true_roles: dict[int, int] | None = None,
    ) -> None:
        self.marks = marks
        self.tokens = tokens or {}
        # 默认「魔典真值身份 = 魔典上写的角色」，与普通座位一致；认知偏差用例单独指定真身。
        self.true_roles = (
            true_roles if true_roles is not None
            else {q: m - 1 for q, m in marks.items()}
        )
        self.notices = _Recorder()
        self.messages = _Recorder()
        name_arr = Array(1001, "g_roleName")
        for role in range(1001):
            name_arr.set(role, "")
        for role, name in names.items():
            name_arr.set(role, name)
        self.lab = Array(14, "g_lab")
        for q, value in (labels or {}).items():
            self.lab.set(q, value)
        self.seat_on = Array(14, "g_seatOn")
        for q in seats:
            self.seat_on.set(q, True)
        self.share_cd = Array(14, "g_grimShareCd")
        self.chat_say = Array(14, "g_chatSay")
        self.my_sess = Array(14, "g_mySess")
        self.chat_say.set(TELLER, 1)
        self.my_sess.set(TELLER, 7)
        self.member = Array(14 * 14, "g_member")
        self.scope = {
            "g_roleName": name_arr,
            "g_lab": self.lab,
            "g_seatOn": self.seat_on,
            "g_grimShareCd": self.share_cd,
            "g_chatSay": self.chat_say,
            "g_mySess": self.my_sess,
            "g_chatMode": 1,
            "g_teller": TELLER,
            "g_member": self.member,
            "g_nameNumShift": 0,
        }
        self.funcs = {
            "BOTC_GrimShareMark": self.mark_of,
            "BOTC_GrimShareTok": self.tok_of,
            "BOTC_RoleIdValid": role_id_valid,
            "BOTC_RoleTeam": lambda r: teams.get(r, -1),
            "BOTC_SeatTrueRole": lambda q: self.true_roles.get(q, -1),
            "BOTC_GrimShareCogRole": is_cog_role,
            "IntToString": lambda n: str(n),
            "BOTC_Notice": self.notices,
            "BOTC_SayPmText": self.messages,
            "BOTC_RevPmRoom": lambda s: False,
            "BOTC_GrimShareRoleText": self.role_text,
        }

    def mark_of(self, ob: int, q: int) -> int:
        if ob != TELLER:
            return 0
        return self.marks.get(q, 0)

    def tok_of(self, ob: int, q: int, t: int) -> bool:
        return bool(self.tokens.get((q, t), 0))

    def role_text(self, ob: int, q: int) -> str:
        return run_function_body(
            role_text_body(), self.scope, self.funcs, params=["ob", "q"], args=[ob, q]
        )

    def share(self) -> None:
        run_function_body(
            share_body(), self.scope, self.funcs, params=["p"], args=[TELLER]
        )


def text_case(
    mark: int,
    name: str = "",
    team: int = 0,
    tokens: tuple[int, ...] = (),
    true_role: int | None = None,
) -> str:
    """按一个座位（格 5）的标记 / 名称 / 阵营 / token / 真身跑真实标注文本。"""
    names: dict[int, str] = dict(COG_ROLE_NAMES)
    if name:
        names[mark - 1] = name
    case = GrimShareCase(
        marks={5: mark},
        names=names,
        teams={mark - 1: team},
        tokens={(5, t): 1 for t in tokens},
        true_roles={5: true_role if true_role is not None else mark - 1},
    )
    return case.role_text(TELLER, 5)


class GrimShareRoleTextTest(unittest.TestCase):
    """标注文本：自定义 / DLC 角色必须能生成，空槽仍然不发。"""

    def test_guard_uses_role_id_valid(self) -> None:
        body = role_text_body()
        self.assertIn("if (!BOTC_RoleIdValid(role)) {", body)
        self.assertNotIn("role > 174", body)

    def test_role_id_range_covers_custom_and_dlc(self) -> None:
        self.assertTrue(role_id_valid(0))
        self.assertTrue(role_id_valid(BUILTIN_ROLE))
        self.assertTrue(role_id_valid(CUSTOM_ROLE))
        self.assertTrue(role_id_valid(DLC_ROLE))
        self.assertFalse(role_id_valid(-1))
        self.assertFalse(role_id_valid(1001))

    def test_custom_role_generates_label(self) -> None:
        self.assertEqual(text_case(CUSTOM_ROLE + 1, CUSTOM_NAME), CUSTOM_NAME)

    def test_dlc_role_generates_label(self) -> None:
        self.assertEqual(text_case(DLC_ROLE + 1, DLC_NAME), DLC_NAME)

    def test_builtin_role_unchanged(self) -> None:
        self.assertEqual(text_case(BUILTIN_ROLE + 1, "隐士"), "隐士")

    def test_empty_mark_still_skipped(self) -> None:
        self.assertEqual(text_case(0), "")

    def test_unnamed_role_still_skipped(self) -> None:
        # 184..300 属于已分配区间但没有名称的未定义角色，仍按空槽丢弃。
        self.assertEqual(text_case(185), "")

    def test_custom_role_with_philosopher_token(self) -> None:
        self.assertEqual(
            text_case(CUSTOM_ROLE + 1, CUSTOM_NAME, tokens=(70,)),
            "哲学家（" + CUSTOM_NAME + "）",
        )

    def test_custom_role_with_drunk_token(self) -> None:
        # 自定义角色只是「他以为的身份」，真身是酒鬼：按「以为的身份（真实：酒鬼）」发送。
        self.assertEqual(
            text_case(
                CUSTOM_ROLE + 1, CUSTOM_NAME, tokens=(8,), true_role=DRUNK,
            ),
            CUSTOM_NAME + "（真实：酒鬼）",
        )

    def test_custom_role_evil_align_badge(self) -> None:
        # token 15 = 「是邪恶」：原本善良（team 0/1）的自定义角色改按邪恶显示。
        self.assertEqual(
            text_case(CUSTOM_ROLE + 1, CUSTOM_NAME, team=0, tokens=(15,)),
            "（邪恶）" + CUSTOM_NAME,
        )

    def test_custom_role_good_align_badge(self) -> None:
        # token 14 = 「是善良」：原本邪恶（team 2/3）的自定义角色改按善良显示。
        self.assertEqual(
            text_case(CUSTOM_ROLE + 1, CUSTOM_NAME, team=2, tokens=(14,)),
            "（善良）" + CUSTOM_NAME,
        )


class CognitionShareTest(unittest.TestCase):
    """认知偏差五类：发「魔典上展示的以为身份（真实：真身）」，普通隐士不加括号。"""

    def test_cog_role_set_is_exactly_five(self) -> None:
        for role in (DRUNK, LUNATIC, MARIONETTE, ENLIGHTENED, HERMIT):
            self.assertTrue(is_cog_role(role), COG_ROLE_NAMES[role])
        for role in (0, 1, 56, 74, 95, 112, CUSTOM_ROLE, DLC_ROLE):
            self.assertFalse(is_cog_role(role), role)

    def test_label_uses_believed_role_then_real_role(self) -> None:
        body = role_text_body()
        self.assertIn("cogRole = BOTC_SeatTrueRole(q);", body)
        self.assertIn("BOTC_GrimShareCogRole(cogRole)", body)
        self.assertIn('"（真实："', body)

    def test_drunk_sends_believed_with_real(self) -> None:
        # 酒鬼：魔典写他以为的镇民（厨师），真身酒鬼。
        self.assertEqual(
            text_case(3 + 1, "厨师", tokens=(8,), true_role=DRUNK),
            "厨师（真实：酒鬼）",
        )

    def test_lunatic_sends_believed_with_real(self) -> None:
        # 疯子：魔典写他以为的恶魔，真身疯子。
        self.assertEqual(
            text_case(21 + 1, "小恶魔", tokens=(49,), true_role=LUNATIC),
            "小恶魔（真实：疯子）",
        )

    def test_marionette_sends_believed_with_real(self) -> None:
        # 提线木偶：魔典写他以为的镇民，真身提线木偶。
        self.assertEqual(
            text_case(3 + 1, "厨师", tokens=(118,), true_role=MARIONETTE),
            "厨师（真实：提线木偶）",
        )

    def test_enlightened_sends_believed_with_real(self) -> None:
        # 悟道者：魔典写他以为的外来者，真身悟道者。
        self.assertEqual(
            text_case(HERMIT + 1, "隐士", tokens=(140,), true_role=ENLIGHTENED),
            "隐士（真实：悟道者）",
        )

    def test_hermit_deviation_sends_believed_with_real(self) -> None:
        # 带 179、登记了「以为的角色」的隐士：括号标真身。
        self.assertEqual(
            text_case(3 + 1, "厨师", tokens=(179,), true_role=HERMIT),
            "厨师（真实：隐士）",
        )

    def test_plain_hermit_has_no_bracket(self) -> None:
        # 普通隐士：真身与魔典写的都是隐士，按普通角色发送。
        self.assertEqual(
            text_case(HERMIT + 1, "隐士", true_role=HERMIT),
            "隐士",
        )

    def test_plain_hermit_without_token_does_not_raise(self) -> None:
        # 剧本没给隐士做认知偏差、也没打 179：仍然只发「隐士」，不误判成偏差角色。
        self.assertEqual(
            text_case(HERMIT + 1, "隐士", tokens=(), true_role=HERMIT),
            "隐士",
        )

    def test_hermit_token_without_role_is_skipped(self) -> None:
        # 只打了 179、魔典上没有任何身份标记：按空槽跳过，不报错也不硬拼括号。
        self.assertEqual(text_case(0, tokens=(179,)), "")

    def test_cannibal_borrow_style_unchanged(self) -> None:
        # 食人族不属于五类认知偏差，沿用「食人族（吃到的角色）」旧口径。
        self.assertEqual(
            text_case(HERMIT + 1, "隐士", tokens=(97,), true_role=74),
            "食人族（隐士）",
        )

    def test_cog_label_keeps_align_badge(self) -> None:
        # 阵营倒置 token 仍然加在整条前面（阵营按魔典上展示的那张牌算）。
        self.assertEqual(
            text_case(3 + 1, "厨师", team=0, tokens=(8, 15), true_role=DRUNK),
            "（邪恶）厨师（真实：酒鬼）",
        )

    def test_true_role_comes_from_grim_tokens(self) -> None:
        # 真身走 BOTC_SeatTrueRole()：按魔典真值行的标记 + token 读回，不看展示座位。
        self.assertEqual(seat_true_role(3 + 1, (8,)), DRUNK)
        self.assertEqual(seat_true_role(21 + 1, (49,)), LUNATIC)
        self.assertEqual(seat_true_role(HERMIT + 1, (140,)), ENLIGHTENED)
        self.assertEqual(seat_true_role(3 + 1, (179,)), HERMIT)
        self.assertEqual(seat_true_role(HERMIT + 1, ()), HERMIT)      # 普通隐士
        self.assertEqual(seat_true_role(CUSTOM_ROLE + 1, ()), CUSTOM_ROLE)

    def test_label_uses_true_role_from_tokens(self) -> None:
        # 端到端：魔典写厨师 + 是酒鬼 8 → 「厨师（真实：酒鬼）」。
        self.assertEqual(
            text_case(
                3 + 1, "厨师", tokens=(8,),
                true_role=seat_true_role(3 + 1, (8,)),
            ),
            "厨师（真实：酒鬼）",
        )


class ShareGrimSendTest(unittest.TestCase):
    """发送：自定义角色 / 认知偏差在场的魔典真的发出私聊；空魔典仍然只提示。"""

    def test_custom_role_grim_is_sent(self) -> None:
        case = GrimShareCase(
            marks={2: CUSTOM_ROLE + 1, 4: BUILTIN_ROLE + 1},
            names={CUSTOM_ROLE: CUSTOM_NAME, BUILTIN_ROLE: "隐士"},
            teams={CUSTOM_ROLE: 0, BUILTIN_ROLE: 1},
            labels={2: 2, 4: 4},
            seats=tuple(range(2, 14)),
        )
        case.share()
        self.assertEqual(
            case.messages.calls,
            [(TELLER, "2：" + CUSTOM_NAME + "；4：隐士")],
        )
        self.assertEqual(case.notices.calls, [])
        self.assertEqual(case.share_cd.get(TELLER), 30)

    def test_cognition_seat_is_sent_with_real_role(self) -> None:
        names = dict(COG_ROLE_NAMES)
        names[CUSTOM_ROLE] = CUSTOM_NAME
        names[3] = "厨师"
        names[6] = "士兵"
        case = GrimShareCase(
            marks={2: 3 + 1, 4: 6 + 1, 5: CUSTOM_ROLE + 1},
            names=names,
            teams={3: 0, 6: 0, CUSTOM_ROLE: 0},
            tokens={(2, 8): 1, (4, 179): 1},
            true_roles={2: DRUNK, 4: HERMIT, 5: CUSTOM_ROLE},
            labels={2: 2, 4: 4, 5: 5},
            seats=tuple(range(2, 14)),
        )
        case.share()
        self.assertEqual(
            case.messages.calls,
            [(TELLER, "2：厨师（真实：酒鬼）；4：士兵（真实：隐士）；5：" + CUSTOM_NAME)],
        )
        self.assertEqual(case.notices.calls, [])
        self.assertEqual(case.share_cd.get(TELLER), 30)

    def test_grim_without_roles_still_refused(self) -> None:
        case = GrimShareCase(
            marks={},
            names={CUSTOM_ROLE: CUSTOM_NAME},
            teams={CUSTOM_ROLE: 0},
            labels={2: 2},
            seats=tuple(range(2, 14)),
        )
        case.share()
        self.assertEqual(case.messages.calls, [])
        self.assertEqual(
            case.notices.calls,
            [(TELLER, "你的魔典上还没有可发送的身份或标注。")],
        )
        self.assertEqual(case.share_cd.get(TELLER), 0)


if __name__ == "__main__":
    unittest.main()
