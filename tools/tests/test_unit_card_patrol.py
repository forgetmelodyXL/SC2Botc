"""初始单位指令卡回归（2026-12-24）。

背景：
    · 玩家反馈 F2 能选中自己的初始单位（Zergling，俗称“小狗”），攻击移动（A）可用，
      但巡逻（P）用不了；
    · 底图 `Base.SC2Data\\GameData\\UnitData.xml` 里只给 Zergling 写了一条没有 `AbilCmd`
      的 `qiehuan` 按钮（旧 mod 遗留），指令卡因此只剩自动生成的基础指令，没有巡逻按钮；
    · 修复方式：在 `assets/game/Base.SC2Data/GameData/UnitData.xml` 里给出完整的官方指令卡，
      构建时按同名成员整份替换基础地图里的 UnitData。

本测试只做静态断言：指令卡必须包含 `move,Patrol`，且不能留下没有 `AbilCmd` 的 AbilCmd 按钮；
同时守住底图另外两条条目（观察者不可选/不可指挥、桥视野），避免整份替换时丢东西。
"""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UNIT_DATA = PROJECT_ROOT / "assets" / "game" / "Base.SC2Data" / "GameData" / "UnitData.xml"

EXPECTED_COMMANDS = {
    "move,Move",
    "stop,Stop",
    "move,HoldPos",
    "attack,Execute",
    "move,Patrol",
    "MorphZerglingToBaneling,Train1",
    "BurrowZerglingDown,Execute",
}

EXPECTED_OBSERVER_FLAGS = (
    "Uncommandable",
    "Unselectable",
    "Untargetable",
    "Uncursorable",
    "Undetectable",
)


def _catalog() -> ET.Element:
    return ET.fromstring(UNIT_DATA.read_text(encoding="utf-8-sig"))


def _unit(root: ET.Element, unit_id: str) -> ET.Element:
    for node in root.findall("CUnit"):
        if node.get("id") == unit_id:
            return node
    raise AssertionError(f"UnitData 缺少 {unit_id} 条目")


class UnitCardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = _catalog()

    def test_asset_member_matches_map_member(self) -> None:
        member = UNIT_DATA.relative_to(PROJECT_ROOT / "assets" / "game").as_posix()
        self.assertEqual(member, "Base.SC2Data/GameData/UnitData.xml")
        self.assertTrue(UNIT_DATA.is_file())

    def test_zergling_weapon_stays_removed(self) -> None:
        weapon = _unit(self.root, "Zergling").find("WeaponArray")
        self.assertIsNotNone(weapon)
        self.assertEqual(weapon.get("removed"), "1")

    def test_zergling_card_has_patrol(self) -> None:
        buttons = _unit(self.root, "Zergling").findall("./CardLayouts/LayoutButtons")
        commands = {b.get("AbilCmd") for b in buttons if b.get("AbilCmd")}
        self.assertEqual(commands, EXPECTED_COMMANDS)
        patrol = [b for b in buttons if b.get("AbilCmd") == "move,Patrol"]
        self.assertEqual(len(patrol), 1)
        self.assertEqual(patrol[0].get("Face"), "MovePatrol")
        self.assertEqual((patrol[0].get("Row"), patrol[0].get("Column")), ("0", "3"))

    def test_no_abil_button_without_command(self) -> None:
        for button in _unit(self.root, "Zergling").findall("./CardLayouts/LayoutButtons"):
            if button.get("Type") == "AbilCmd":
                self.assertTrue(button.get("AbilCmd"), f"指令按钮缺少 AbilCmd：{button.attrib}")

    def test_legacy_qiehuan_button_is_gone(self) -> None:
        faces = {b.get("Face") for b in _unit(self.root, "Zergling").findall("./CardLayouts/LayoutButtons")}
        self.assertNotIn("qiehuan", faces)

    def test_observer_flags_preserved(self) -> None:
        observer = _unit(self.root, "Observer")
        flags = {f.get("index"): f.get("value") for f in observer.findall("FlagArray")}
        for name in EXPECTED_OBSERVER_FLAGS:
            self.assertEqual(flags.get(name), "1", f"观察者缺少 {name} 标记")
        self.assertEqual(observer.find("Sight").get("value"), "32")

    def test_bridge_sight_preserved(self) -> None:
        bridge = _unit(self.root, "ExtendingBridgeNWWide10Out")
        self.assertEqual(bridge.find("Sight").get("value"), "32")
        self.assertEqual(bridge.find("VisionHeight").get("value"), "100")


if __name__ == "__main__":
    unittest.main()
