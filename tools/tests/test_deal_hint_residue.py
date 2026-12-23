"""重新配板后说书人私聊里的旧提示不残留（2026-12-23）。

用户口径：
  · 点【随机配板】重新发牌后，上一轮写进说书人私聊的认知偏差提示
    （如「【隐士】[3] … 真身是隐士，以为自己是一「珀」（疯子认知偏差）。」）必须整段清掉，
    不能留成这一次发牌的结果；本次发牌写入的提示照常重建。
  · 其他配板入口同一口径：随机发牌 `BOTC_Deal()`、魔典【随机配板】`BOTC_RsRandom()`、
    手动配板下发 `BOTC_RsApply()` 都先走 `BOTC_PmDealClear()`。

行为用例直接执行 scripts/BOTC.galaxy 的真实函数体（galaxy_lite）：
用真实的 `BOTC_PmDropPrefix()` 处理一段伪造的私聊记录，锁住「旧行 + 自动换行续行一起删、无关行保留」。
结构用例锁定清空前缀清单与各配板入口的调用顺序，避免以后新增提示又漏清。
"""

import re
import sys
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(TOOL_ROOT / "tests"))

from galaxy_check import mask_galaxy_comments_and_strings, matching_brace
from galaxy_lite import Array, run_function_body

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"

# 配板 / 发牌阶段会往说书人私聊写提示的入口（含共用子函数）
DEAL_WRITERS = (
    "BOTC_Deal",
    "BOTC_HermitCogSync",
    "BOTC_RsApply",
    "BOTC_KazaliCompositionApply",
    "BOTC_SummonerInitialSetup",
    "BOTC_BountySetupEvil",
    "BOTC_MarionetteSeatAlign",
    "BOTC_OpeningMarkSync",
)

# 本次报告的具体残留行（截图原文）
HERMIT_LINE = "【隐士】[3] 洛哈娜 真身是隐士，以为自己是一「珀」（疯子认知偏差）。"
HERMIT_WRAP = "（疯子认知偏差）。"
OTHER_LINE = "[私聊] 玩家4：你好"


def load_script() -> str:
    # 保留 CRLF：function_body 按 "\r\n" 找行尾，不能先被读成 "\n"
    return SCRIPT.read_bytes().decode("utf-8-sig")


def function_body(text: str, clean: str, name: str) -> str:
    """按函数定义取原始函数体（跳过原型声明）。"""
    needle = f" {name} ("
    pos = 0
    while True:
        pos = clean.index(needle, pos)
        line_end = clean.index("\r\n", pos)
        if "{" in clean[pos:line_end]:
            opening = clean.index("{", pos)
            closing = matching_brace(clean, opening)
            return text[opening + 1 : closing]
        pos = line_end


def strip_comments(text: str) -> str:
    """只去掉注释、保留字符串字面量（清空逻辑要靠真实前缀字符串才算数）。"""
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


def pm_store_prefixes(body: str) -> list[str]:
    """取出函数体里 BOTC_PmStore(g_teller, "【…") 的字面前缀（动态拼接的「【」单独跳过）。"""
    found = re.findall(r'BOTC_Pm(?:Store|StorePlain)\s*\(\s*g_teller\s*,\s*"([^"]*)"', body)
    return [item for item in found if item.startswith("【")]


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __call__(self, *args):
        self.calls.append(args)


class _PmBox:
    """伪造说书人（p = 1）的私聊环形缓冲，供真实 BOTC_PmDropPrefix 读写。"""

    CAP = 8

    def __init__(self, lines: list[tuple[str, bool]]) -> None:
        self.log = Array(14 * self.CAP, "g_pmLog")
        self.who = Array(14 * self.CAP, "g_pmWho")
        self.with_ = Array(14 * self.CAP, "g_pmWith")
        self.cont = Array(14 * self.CAP, "g_pmCont")
        self.box_only = Array(14 * self.CAP, "g_pmBoxOnly")
        self.base = Array(14, "g_pmLogBase")
        self.count = Array(14, "g_pmLogCount")
        for slot, (line, cont) in enumerate(lines):
            self.log.set((1 * self.CAP) + slot, line)
            self.cont.set((1 * self.CAP) + slot, cont)
        self.count.set(1, len(lines))

    def lines(self) -> list[str]:
        total = self.count.get(1)
        return [self.log.get((1 * self.CAP) + i) for i in range(total)]


class DealHintResidueBehaviourTests(unittest.TestCase):
    """真实执行 BOTC_PmDealClear() → BOTC_PmDropPrefix()，锁定旧提示被整段删掉。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.clear_body = strip_comments(function_body(cls.text, cls.clean, "BOTC_PmDealClear"))
        cls.drop_body = strip_comments(function_body(cls.text, cls.clean, "BOTC_PmDropPrefix"))

    def run_clear(self, lines: list[tuple[str, bool]]):
        box = _PmBox(lines)
        box_render = _Recorder()
        log_render = _Recorder()
        log_open = Array(14, "g_logOpen")
        log_mode = Array(14, "g_logMode")
        scope = {
            "g_pmLog": box.log,
            "g_pmWho": box.who,
            "g_pmWith": box.with_,
            "g_pmCont": box.cont,
            "g_pmBoxOnly": box.box_only,
            "g_pmLogBase": box.base,
            "g_pmLogCount": box.count,
            "c_pmLogCap": _PmBox.CAP,
            "g_logOpen": log_open,
            "g_logMode": log_mode,
        }
        funcs = {
            "StringLength": len,
            "StringSub": lambda s, start, end: s[start - 1 : end],
            "BOTC_RingSlot": lambda base, index, cap: (base + index) % cap,
            "BOTC_PmBoxRender": box_render,
            "BOTC_LogRender": log_render,
        }

        def drop(p: int, prefix: str) -> None:
            run_function_body(
                self.drop_body, scope, funcs, params=["p", "prefix"], args=[p, prefix]
            )

        funcs["BOTC_PmDropPrefix"] = drop
        run_function_body(self.clear_body, scope, funcs, params=["p"], args=[1])
        return box, box_render, log_render

    def test_old_hermit_hint_is_removed_on_redeal(self) -> None:
        box, box_render, _ = self.run_clear(
            [
                ("【配比】5 人：镇民 3 / 外来者 1 / 爪牙 1 / 恶魔 1。", False),
                (HERMIT_LINE, False),
                (HERMIT_WRAP, True),                      # 自动换行出来的续行
                ("【隐士】当前剧本没有可用的认知角色，保留真实身份；已放「是隐士」标记。", False),
                (OTHER_LINE, False),
            ]
        )
        self.assertEqual(box.lines(), [OTHER_LINE])       # 两行【隐士】+ 续行一起删，玩家私聊保留
        self.assertTrue(box_render.calls)                # 清完刷一次私聊框

    def test_non_deal_messages_are_kept(self) -> None:
        box, _, _ = self.run_clear([(OTHER_LINE, False)])
        self.assertEqual(box.lines(), [OTHER_LINE])

    def test_empty_log_is_untouched(self) -> None:
        box, box_render, _ = self.run_clear([])
        self.assertEqual(box.lines(), [])
        self.assertEqual(box_render.calls, [])           # 没有命中前缀时不重画


class DealHintResidueWiringTests(unittest.TestCase):
    """清空前缀清单与各配板入口的调用顺序。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = load_script()
        cls.clean = mask_galaxy_comments_and_strings(cls.text)
        cls.clear_body = strip_comments(function_body(cls.text, cls.clean, "BOTC_PmDealClear"))
        cls.clear_prefixes = re.findall(r'BOTC_PmDropPrefix\(p,\s*"([^"]*)"\)', cls.clear_body)

    def test_hermit_prefix_is_cleared(self) -> None:
        self.assertIn("【隐士】", self.clear_prefixes)

    def test_dynamic_cognition_prefixes_are_cleared(self) -> None:
        # BOTC_RsApply 用 "【" + g_roleName[cgSeat] + "】" 拼前缀，对应酒鬼 / 悟道者
        for prefix in ("【酒鬼】", "【悟道者】", "【疯子】"):
            with self.subTest(prefix=prefix):
                self.assertIn(prefix, self.clear_prefixes)

    def test_every_deal_hint_prefix_is_cleared(self) -> None:
        # 配板阶段写进私聊的每一类提示都要能按前缀删掉；新增提示漏加清单时这里直接失败
        for name in DEAL_WRITERS:
            body = strip_comments(function_body(self.text, self.clean, name))
            for prefix in pm_store_prefixes(body):
                if len(prefix) <= 1:
                    continue                           # 动态拼接的 "【" 由上面单独断言
                with self.subTest(function=name, prefix=prefix):
                    self.assertTrue(
                        any(prefix.startswith(cleared) for cleared in self.clear_prefixes),
                        f"{name} 的提示 {prefix} 不在 BOTC_PmDealClear 清单里",
                    )

    def test_random_deal_clears_before_writing_hints(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_Deal")
        self.assertEqual(body.count("BOTC_PmDealClear(g_teller)"), 1)
        self.assertLess(
            body.find("BOTC_PmDealClear(g_teller)"),
            body.find("BOTC_HermitCogSync(i)"),
        )

    def test_grim_random_board_button_clears(self) -> None:
        body = function_body(self.text, self.clean, "BOTC_RsRandom")
        self.assertEqual(body.count("BOTC_PmDealClear(g_teller)"), 1)

    def test_manual_apply_clears_and_rebuilds_its_own_hints(self) -> None:
        body = strip_comments(function_body(self.text, self.clean, "BOTC_RsApply"))
        self.assertEqual(body.count("BOTC_PmDealClear(g_teller)"), 1)
        cleared = body.find("BOTC_PmDealClear(g_teller)")
        # 先清旧提示，再按当前勾选重建配板修正，最后才写本次发牌的认知偏差提示
        self.assertLess(cleared, body.find("BOTC_RsAdjReport(g_teller)"))
        self.assertLess(cleared, body.find("BOTC_HermitCogSync(i)"))


if __name__ == "__main__":
    unittest.main()
