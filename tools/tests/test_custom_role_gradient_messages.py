"""自定义角色名双色渐变：玩家可见消息路径 + 静态守卫（用户 2026-12-28）。

承接 ``test_custom_role_gradient.py``：那里验证展开器与 UI 显示点，这里验证
**公聊播报 / 私聊信息 / 角色声称 / 夜间结果 / 说书人提示** 这五条消息路径都不会露出
原始双色标签，并且可见宽度、非法格式回退与渐变取色保持一致。

另外加一条静态守卫：主脚本里任何读取 ``g_roleName[..]`` 的行都必须命中「内部逻辑白名单」
（赋值、比较、Bank、关键词表、查重、编辑器回显、token 搜索、数据载荷、显示访问器本身），
以后新增代码再直接拼原始角色名会立刻失败。
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_lite import Array  # noqa: E402
from test_custom_role_gradient import (  # noqa: E402
    GradientHarness,
    _SCRIPT,
    visible,
)


RAW_FOUR = '<c val="FF0000-0000FF">红蓝渐变</c>'
RAW_FOUR_STYLED = (
    '<c val="FF0000">红</c>'
    '<c val="AA0055">蓝</c>'
    '<c val="5500AA">渐</c>'
    '<c val="0000FF">变</c>'
)

MESSAGE_FUNCS = (
    "BOTC_InfoRoleLine",           # 夜间结果：你得知X
    "BOTC_InfoSeatBecameLine",     # 公聊 / 信息播报：N 号变成了善良的X
    "BOTC_TransitionRoleName",     # 私聊 / 身份转变通报
    "BOTC_SeatRoleStr",            # 说书人魔典上的角色名
    "BOTC_CustomClaimLabel",       # 角色声称标签
)


class MessageHarness(GradientHarness):
    """在渐变测试的沙箱上补消息路径函数与最小依赖。"""

    def __init__(self) -> None:
        super().__init__()
        self.scope.update(
            {
                "g_teller": 1,
                "g_tellCastRole": 0,
                "g_mark": self._array(200, -1),
                "g_seatAlign": self._array(14, 0),
                "g_seatRole": self._array(14, -1),
            }
        )
        self.funcs.update(
            {
                "BOTC_NameStr": lambda seat: f"{seat}号",
                "BOTC_AlignName": lambda align: "善良" if align == 0 else "邪恶",
                "BOTC_SeatAlign": lambda seat: self.scope["g_seatAlign"].get(seat),
                "BOTC_SeatTrueRole": lambda seat: self.scope["g_seatRole"].get(seat),
                "BOTC_RoleIdValid": lambda r: 0 <= r <= 1000,
                "BOTC_RoleIsCustom": lambda r: 301 <= r <= 500,
                "BOTC_IsLunatic": lambda seat: False,
                "BOTC_CClaimNameDup": lambda r: False,
            }
        )
        for name in MESSAGE_FUNCS:
            self._prepare(name)

    @staticmethod
    def _array(size: int, default) -> Array:
        array = Array(size)
        array.data = [default] * size
        return array

    def message(self, name: str, *args) -> str:
        return self.funcs[name](*args)


class MessagePathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.h = MessageHarness()
        self.h.set_name(301, RAW_FOUR, team=0)
        self.h.rebuild()

    def assert_no_raw_tag(self, text: str) -> None:
        self.assertNotIn("AAAAAA-BBBBBB", text)
        self.assertNotIn("FF0000-0000FF", text, f"消息里露出了原始双色标签：{text}")
        self.assertEqual(text.count("<c val="), text.count("</c>"))

    def test_night_result_line(self) -> None:
        text = self.h.message("BOTC_InfoRoleLine", 301)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, "你得知" + RAW_FOUR_STYLED + "。")
        self.assertEqual(visible(text), "你得知红蓝渐变。")

    def test_public_announce_line(self) -> None:
        self.h.scope["g_seatAlign"].data[5] = 0
        text = self.h.message("BOTC_InfoSeatBecameLine", 5, 301)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, "5号 变成了善良的" + RAW_FOUR_STYLED + "。")
        self.assertEqual(visible(text), "5号 变成了善良的红蓝渐变。")

    def test_private_transition_same_align(self) -> None:
        text = self.h.message("BOTC_TransitionRoleName", 0, 0, 301)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, RAW_FOUR_STYLED)

    def test_private_transition_changed_align(self) -> None:
        text = self.h.message("BOTC_TransitionRoleName", 0, 1, 301)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, "邪恶的" + RAW_FOUR_STYLED)

    def test_teller_seat_role_str(self) -> None:
        self.h.scope["g_mark"].data[(1 * 14) + 5] = 301 + 1
        text = self.h.message("BOTC_SeatRoleStr", 5)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, RAW_FOUR_STYLED)

    def test_teller_seat_role_str_suffix(self) -> None:
        # 酒鬼分支只对内置角色生效：把 0 号名字临时换成双色名再验证后缀。
        self.h.set_name(0, RAW_FOUR, team=0)
        self.h.rebuild()
        self.h.scope["g_mark"].data[(1 * 14) + 5] = 1  # 0 号角色
        self.h.scope["g_seatRole"].data[5] = 14        # 酒鬼
        text = self.h.message("BOTC_SeatRoleStr", 5)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, RAW_FOUR_STYLED + "（酒鬼）")

    def test_custom_claim_label(self) -> None:
        text = self.h.message("BOTC_CustomClaimLabel", 301)
        self.assert_no_raw_tag(text)
        self.assertEqual(text, RAW_FOUR_STYLED + "（自定义）")


class MessageWidthTests(unittest.TestCase):
    """消息里加了逐字标签后，可见宽度必须与纯文字一致。"""

    def test_widths_match_plain_text(self) -> None:
        h = MessageHarness()
        h.set_name(301, RAW_FOUR, team=0)
        h.rebuild()
        h.scope["g_seatAlign"].data[5] = 0
        cases = (
            ("BOTC_InfoRoleLine", (301,), "你得知红蓝渐变。"),
            ("BOTC_InfoSeatBecameLine", (5, 301), "5号 变成了善良的红蓝渐变。"),
            ("BOTC_TransitionRoleName", (0, 0, 301), "红蓝渐变"),
            ("BOTC_CustomClaimLabel", (301,), "红蓝渐变（自定义）"),
        )
        for name, args, plain in cases:
            with self.subTest(name=name):
                text = h.message(name, *args)
                self.assertEqual(h.plain_width(text), h.plain_width(plain))

    def test_each_char_tag_is_zero_width(self) -> None:
        h = MessageHarness()
        h.set_name(301, RAW_FOUR, team=0)
        h.rebuild()
        text = h.message("BOTC_InfoRoleLine", 301)
        units = h.units(text)
        tag_units = [u for u in units if u[0].startswith("<")]
        self.assertEqual(len(tag_units), 8)
        self.assertEqual({width for _, width in tag_units}, {0})
        self.assertEqual(sum(width for _, width in units), h.plain_width(visible(text)))


class IllegalFormatTests(unittest.TestCase):
    """非法格式在消息路径里同样原样透传，不截断、不吞字。"""

    CASES = (
        '<c val="FF0000">甲乙</c>',
        '<c val="FF0000-0000FF">甲乙',
        '<c val="FF000-0000FF">甲乙</c>',
    )

    def test_invalid_tag_passes_through_messages(self) -> None:
        h = MessageHarness()
        h.set_name(301, "", team=0)
        h.rebuild()
        for raw in self.CASES:
            h.set_name(301, raw)
            h.rebuild()
            with self.subTest(raw=raw):
                self.assertEqual(h.message("BOTC_InfoRoleLine", 301), "你得知" + raw + "。")
                self.assertEqual(h.message("BOTC_TransitionRoleName", 0, 0, 301), raw)
                self.assertEqual(
                    h.message("BOTC_CustomClaimLabel", 301), raw + "（自定义）"
                )


# --------------------------------------------------------------------------------------------------
# 静态守卫：主脚本里读 g_roleName[..] 的行只能是内部逻辑
# --------------------------------------------------------------------------------------------------
ALLOWED_LINE_PATTERNS = (
    r"g_roleName\[[^\[\]]*\]\s*=",          # 赋值：初始化 / 编辑器保存 / 读档
    r"==|!=|StringLength\(g_roleName",      # 比较与长度判断
    r"BankValueSet|BankValueGet|BankKey",   # Bank 键与读写
    r"nm = g_roleName|existing = g_roleName|g_kwName",  # 关键词表 / 查重
    r"StringFind\(g_roleName",              # token 搜索按原始名匹配
    r"g_cMgrNameEdit",                      # 编辑器输入框回显原文
    r"BOTC_RoleNameStyled",                 # 显示访问器自身的实现
    r"退回原始名",                          # 访问器在缓存建好之前的回退分支
    r"roles = roles \+ g_roleName",         # 剧本数据载荷
    r's = s \+ g_roleName\[i\] \+ " "',      # 汉字预热占位
)

MESSAGE_SINKS = (
    "BOTC_Notice(",
    "BOTC_NoticeKeep(",
    "BOTC_NoticeSub(",
    "BOTC_PmStore(",
    "BOTC_PmInfo(",
    "BOTC_PubAnnounce(",
    "BOTC_InfoSend(",
    "BOTC_InfoSeat(",
    "BOTC_AppendPm(",
    "BOTC_AppendChat(",
    "BOTC_ChatPush(",
    "BOTC_InfoRoleLine(",
    "BOTC_InfoSeatRoleLine(",
    "BOTC_InfoSeatBecameLine(",
    "BOTC_DeclareSlot(",
    "BOTC_DeclareGuessSlot(",
    "BOTC_ChangeRoleMsg(",
    "BOTC_WakeListHint(",
)


class StaticGuardTests(unittest.TestCase):
    def test_raw_role_name_only_in_internal_logic(self) -> None:
        offenders = []
        for lineno, line in enumerate(_SCRIPT.split("\n"), start=1):
            if "g_roleName[" not in line:
                continue
            if line.strip().startswith("//"):
                continue
            if any(re.search(pattern, line) for pattern in ALLOWED_LINE_PATTERNS):
                continue
            offenders.append(f"{lineno}: {line.strip()}")
        self.assertEqual(
            offenders,
            [],
            "这些行直接拼了原始角色名，玩家可见文本会露出双色标签，请改走 BOTC_RoleNameStyled()",
        )

    def test_message_sinks_never_take_raw_role_name(self) -> None:
        offenders = []
        for lineno, line in enumerate(_SCRIPT.split("\n"), start=1):
            if "g_roleName[" not in line:
                continue
            if not any(sink in line for sink in MESSAGE_SINKS):
                continue
            if "BOTC_RoleNameStyled" in line:
                continue
            offenders.append(f"{lineno}: {line.strip()}")
        self.assertEqual(offenders, [])

    def test_chat_path_is_not_double_styled(self) -> None:
        # 聊天由 BOTC_RoleHtml 统一包一层队伍色，调用点不要再自行套显示访问器。
        offenders = [
            f"{lineno}: {line.strip()}"
            for lineno, line in enumerate(_SCRIPT.split("\n"), start=1)
            if "BOTC_RoleHtml(" in line and "BOTC_RoleNameStyled(" in line
        ]
        self.assertEqual(offenders, [])

    def test_message_functions_use_display_accessor(self) -> None:
        from test_custom_role_gradient import function_body

        for name in MESSAGE_FUNCS:
            with self.subTest(name=name):
                body = function_body(name)
                self.assertIn("BOTC_RoleNameStyled(", body)
                self.assertNotIn("g_roleName[", body)


if __name__ == "__main__":
    unittest.main()
