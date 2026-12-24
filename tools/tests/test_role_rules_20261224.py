"""2026-12-24 角色口径批次的回归检查。

每个条目一个 TestCase：能直跑真实函数体的用 ``galaxy_lite`` 解释执行，
只做源码结构断言的在测试名或注释里写明「结构断言」。
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from galaxy_check import (  # noqa: E402
    FUNCTION_DEF,
    mask_galaxy_comments_and_strings,
    matching_brace,
)

SCRIPT = PROJECT_ROOT / "scripts" / "BOTC.galaxy"
ROLES = PROJECT_ROOT / "roles"
DOCS = PROJECT_ROOT / "docs" / "agents"

_CLEAN: str | None = None


def load_script() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def clean_source() -> str:
    global _CLEAN
    if _CLEAN is None:
        _CLEAN = mask_galaxy_comments_and_strings(load_script())
    return _CLEAN


def function_body(name: str) -> str:
    clean = clean_source()
    for match in FUNCTION_DEF.finditer(clean):
        if match.group(1) != name:
            continue
        opening = match.end() - 1
        closing = matching_brace(clean, opening)
        if closing < 0:
            continue
        return clean[opening + 1 : closing].replace("\r\n", "\n")
    raise AssertionError(f"脚本里找不到函数 {name}()")


def load_spec(index: int) -> dict:
    for path in sorted(ROLES.glob("role_*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        if int(spec.get("index", -1)) == index:
            return spec
    raise AssertionError(f"roles/ 下找不到索引 {index} 的规格")


class MayorRedirectRuleTests(unittest.TestCase):
    """1 镇长：替死目标必须今晚必死（既定规则，只补规格与文档，不改逻辑）。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.body = function_body("BOTC_MayorVictimAt")
        cls.spec = load_spec(12)

    def test_victim_is_prechecked_with_night_death_sure(self) -> None:
        # 结构断言：BOTC_MayorVictimAt 用 BOTC_NightDeathSure(v, true) 预检替死目标。
        self.assertIn("BOTC_NightDeathSure(v, true)", self.body)

    def test_precheck_runs_before_moving_death(self) -> None:
        # 结构断言：预检不通过时先 return，不能把死亡 token 转移过去。
        check = self.body.index("BOTC_NightDeathSure(v, true)")
        move = self.body.index("BOTC_MarkDeathRowTok(v,")
        self.assertLess(check, move)
        gap = self.body[check:move]
        self.assertIn("return;", gap)

    def test_spec_declares_rule(self) -> None:
        ids = {item.get("id") for item in self.spec.get("effects", [])}
        self.assertIn("redirect_target_must_die", ids)

    def test_regression_doc_declares_rule(self) -> None:
        text = (DOCS / "regression.md").read_text(encoding="utf-8")
        self.assertIn("BOTC_NightDeathSure(v, true)", text)
        self.assertIn("今晚必死", text)


if __name__ == "__main__":
    unittest.main()
