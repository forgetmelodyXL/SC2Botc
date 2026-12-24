from __future__ import annotations

import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "BOTC.galaxy"

DETAIL_INDEX = {143: 3632, 144: 3639, 145: 3646, 146: 3653}


class AmnesiacPlaceholderTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = SCRIPT_PATH.read_text(encoding="utf-8-sig")

    def detail_text(self, index: int) -> str:
        match = re.search(r'g_tipLine\[' + str(index) + r'\] = "([^"]*)";', self.script)
        if not match:
            raise AssertionError(f"缺少 g_tipLine[{index}]")
        return match.group(1)

    def ability_text(self, role: int) -> str:
        match = re.search(
            r'g_tipAbility\[' + str(role) + r'\] = StringToText\("([^"]*)"\);', self.script
        )
        if not match:
            raise AssertionError(f"缺少 g_tipAbility[{role}]")
        return match.group(1)

    def test_ability_table_matches_detail_page(self) -> None:
        for role, detail_index in DETAIL_INDEX.items():
            with self.subTest(role=role):
                self.assertEqual(self.ability_text(role), self.detail_text(detail_index))

    def test_all_four_placeholders_keep_their_own_type(self) -> None:
        for role, kind in ((143, "镇民"), (144, "外来者"), (145, "爪牙"), (146, "恶魔")):
            with self.subTest(role=role):
                self.assertEqual(
                    self.ability_text(role),
                    f"你只知道自己的角色类型是{kind}。真实角色名只有说书人知道。",
                )


if __name__ == "__main__":
    unittest.main()
