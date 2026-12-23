"""初始单位指令卡回归（2026-12-24）。

背景：
    · 玩家反馈 F2 能选中自己的初始单位（Zergling，俗称“小狗”），攻击移动（A）、移动（M）可用，
      但巡逻（P）用不了；
    · 底图 `Base.SC2Data\\GameData\\UnitData.xml` 里只给 Zergling 写了一条没有 `AbilCmd`
      的 `qiehuan` 按钮（旧 mod 遗留），指令卡因此不完整，巡逻没有按钮可触发；
    · 修复方式：在 `assets/game/Base.SC2Data/GameData/UnitData.xml` 里**只**补 `move,Patrol`
      与 `BurrowZerglingDown` 两个按钮（索引 4 / 6，与依赖里的官方指令卡对齐），
      Move / Stop / Hold / Attack / Baneling 一律不写，继续沿用依赖默认值，
      保证 A / M 等现有按键不会被整份覆盖弄丢。

本测试只做静态断言：新增按钮只允许这两条，且不能留下没有 `AbilCmd` 的 AbilCmd 按钮；
同时守住底图另外两条条目（观察者不可选/不可指挥、桥视野），避免整份替换时丢东西。
"""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UNIT_DATA = PROJECT_ROOT / "assets" / "game" / "Base.SC2Data" / "GameData" / "UnitData.xml"

DECLARED_COMMANDS = {"move,Patrol", "BurrowZerglingDown,Execute"}

# 依赖默认指令卡已经提供，本文件不允许重复声明，否则等于把整张卡覆盖成自定义卡。
INHERITED_COMMANDS = {
    "move,Move",
    "stop,Stop",
    "move,HoldPos",
    "attack,Execute",
    "MorphZerglingToBaneling,Train1",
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


def _buttons(root: ET.Element) -> list[ET.Element]:
    return _unit(root, "Zergling").findall("./CardLayouts/LayoutButtons")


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

    def test_only_patrol_and_burrow_are_declared(self) -> None:
        commands = [b.get("AbilCmd") for b in _buttons(self.root)]
        self.assertEqual(len(commands), 2, f"只允许声明两条指令，实际：{commands}")
        self.assertEqual(set(commands), DECLARED_COMMANDS)

    def test_base_commands_are_not_overridden(self) -> None:
        commands = {b.get("AbilCmd") for b in _buttons(self.root)}
        self.assertEqual(commands & INHERITED_COMMANDS, set())
        faces = {b.get("Face") for b in _buttons(self.root)}
        for face in ("Move", "Stop", "MoveHoldPosition", "Attack", "Baneling"):
            self.assertNotIn(face, faces, f"不得覆盖依赖默认按钮 {face}")

    def test_patrol_slot_matches_official_card(self) -> None:
        patrol = [b for b in _buttons(self.root) if b.get("AbilCmd") == "move,Patrol"]
        self.assertEqual(len(patrol), 1)
        self.assertEqual(patrol[0].get("index"), "4")
        self.assertEqual(patrol[0].get("Face"), "MovePatrol")
        self.assertEqual((patrol[0].get("Row"), patrol[0].get("Column")), ("0", "3"))

    def test_burrow_slot_matches_official_card(self) -> None:
        burrow = [b for b in _buttons(self.root) if b.get("AbilCmd") == "BurrowZerglingDown,Execute"]
        self.assertEqual(len(burrow), 1)
        self.assertEqual(burrow[0].get("index"), "6")
        self.assertEqual(burrow[0].get("Face"), "BurrowDown")
        self.assertEqual((burrow[0].get("Row"), burrow[0].get("Column")), ("2", "3"))

    def test_no_abil_button_without_command(self) -> None:
        for button in _buttons(self.root):
            if button.get("Type") == "AbilCmd":
                self.assertTrue(button.get("AbilCmd"), f"指令按钮缺少 AbilCmd：{button.attrib}")

    def test_legacy_qiehuan_button_is_gone(self) -> None:
        faces = {b.get("Face") for b in _buttons(self.root)}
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
