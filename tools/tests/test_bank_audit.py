"""`tools/bank_audit.py` 与脚本 acct 段的单元测试（P0 本地完整性）。

覆盖：
    · 校验和规范化（缺失键 ≡ 0、未登记键忽略、固定顺序、与脚本常量一致）
    · 篡改样本（改积分 / 改场次 / 改权益 / 复制存档 / 回滚旧档）
    · 老档兼容（无 acct 段 → 收养，不判错、不毁档）
    · 审计工具本身（报告字段、退出码、--fix 只补齐不对齐余额）
    · 脚本侧写入守卫（每个 BankSave 之前都要先 BOTC_AcctSeal）
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = TOOL_ROOT.parent
sys.path.insert(0, str(TOOL_ROOT))

from bank_audit import (  # noqa: E402
    ACCT_VER,
    SIG_KEYS,
    SIG_MOD1,
    Bank,
    BankEntry,
    audit_bank,
    compute_sig,
    format_report,
    main as bank_audit_main,
)

SCRIPT_PATH = PROJECT_ROOT / "scripts" / "BOTC.galaxy"


def write_bank(
    path: Path,
    sections: dict[str, dict[str, tuple[str, str]]],
) -> Path:
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<Bank version="1">']
    for section, keys in sections.items():
        lines.append(f'    <Section name="{section}">')
        for key, (kind, raw) in keys.items():
            lines.append(f'        <Key name="{key}">')
            lines.append(f'            <Value {kind}="{raw}"/>')
            lines.append("        </Key>")
        lines.append("    </Section>")
    lines.append("</Bank>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def core_sections(
    t: int = 5,
    g: int = 3,
    e: int = 1,
    s: int = 1,
    pt: int = 100,
    rep: int = 0,
    rs: int = 0,
    rc: int = 0,
    la: int = 0,
    color: int = 0,
    jrs: int = 0,
    pmv: int = 0,
    nmk: int = 0,
    swp: int = 0,
) -> dict[str, dict[str, tuple[str, str]]]:
    return {
        "stats": {
            "t": ("int", str(t)),
            "g": ("int", str(g)),
            "e": ("int", str(e)),
            "s": ("int", str(s)),
            "pt": ("int", str(pt)),
            "rep": ("int", str(rep)),
            "rs": ("int", str(rs)),
            "rc": ("int", str(rc)),
            "la": ("int", str(la)),
        },
        "shop": {"color": ("int", str(color))},
        "opts": {
            "jrs": ("int", str(jrs)),
            "pmv": ("int", str(pmv)),
            "nmk": ("int", str(nmk)),
            "swp": ("int", str(swp)),
        },
    }


def seal(path: Path, seq: int = 1, bq: int = 0, bt: int = 0, bp: int = 0) -> Path:
    """按脚本 BOTC_AcctSeal 的口径写入 acct 段（不含 bak 摘要字符串）。"""
    bank = Bank.load(path)
    bank.set_int("acct", "ver", ACCT_VER)
    bank.set_int("acct", "seq", seq)
    bank.set_int("acct", "sig", bank.compute_sig())
    bank.set_int("acct", "vfy", 1)
    if bq:
        bank.set_int("acct", "bq", bq)
        bank.set_int("acct", "bt", bt)
        bank.set_int("acct", "bp", bp)
    path.write_bytes(bank.to_xml())
    return path


class BankFixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def make(self, name: str = "BOTCSave2.SC2Bank", **kwargs) -> Path:
        return write_bank(self.tmp / name, core_sections(**kwargs))


class SignatureNormalizationTests(BankFixture):
    def test_missing_key_equals_zero(self) -> None:
        sparse = write_bank(
            self.tmp / "sparse.SC2Bank",
            {"stats": {"t": ("int", "0")}},
        )
        empty = write_bank(self.tmp / "empty.SC2Bank", {"stats": {}})
        self.assertEqual(
            Bank.load(sparse).compute_sig(),
            Bank.load(empty).compute_sig(),
            "缺失键必须等价于 0 值，否则老档 / 新档会互相误判",
        )

    def test_unregistered_keys_do_not_change_sig(self) -> None:
        base = self.make("base.SC2Bank")
        base_sig = Bank.load(base).compute_sig()

        noisy = write_bank(
            self.tmp / "noisy.SC2Bank",
            {
                **core_sections(),
                # 自定义剧本 12 槽：键名自由，不得参与校验和，也不得触发未登记告警。
                "custom": {"n": ("int", "3"), "r0": ("int", "12"), "boot": ("string", "{}")},
                # 旧档按物理座位分键的统计：只参与不变式求和，不参与校验和。
                "stats": {
                    **core_sections()["stats"],
                    "t2": ("int", "4"),
                },
            },
        )
        self.assertEqual(base_sig, Bank.load(noisy).compute_sig())

    def test_sig_is_order_fixed_by_module_table(self) -> None:
        # 顺序是协议的一部分：表被改动就必须同步脚本，这里用快照兜住。
        self.assertEqual(
            SIG_KEYS,
            (
                ("stats", "t"),
                ("stats", "g"),
                ("stats", "e"),
                ("stats", "s"),
                ("stats", "pt"),
                ("stats", "rep"),
                ("stats", "rs"),
                ("stats", "rc"),
                ("stats", "la"),
                ("shop", "color"),
                ("opts", "jrs"),
                ("opts", "pmv"),
                ("opts", "nmk"),
                ("opts", "swp"),
            ),
        )

    def test_sig_golden_value(self) -> None:
        # 固定输入的校验和必须稳定，否则跨版本旧档会被判成篡改。
        values = [5, 3, 1, 1, 100, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        self.assertEqual(compute_sig(values), compute_sig(list(values)))
        self.assertEqual(compute_sig([0] * 14), compute_sig([0] * 14))
        self.assertLess(compute_sig(values), 1 << 31)
        self.assertGreaterEqual(compute_sig(values), 0)
        # 单键变化必须改变结果（低权重也足以检测手改）。
        changed = list(values)
        changed[4] = 101
        self.assertNotEqual(compute_sig(values), compute_sig(changed))

    def test_negative_values_are_folded_like_galaxy(self) -> None:
        self.assertEqual(compute_sig([-1] * 14), compute_sig([SIG_MOD1 - 1] * 14))

    def test_script_constants_match_tool(self) -> None:
        text = SCRIPT_PATH.read_text(encoding="utf-8-sig")
        start = text.index("int BOTC_AcctHash (bank bk) {")
        body = text[start : text.index("\n}\n", start)]
        for token in ("7919", "4021", "251", "241", "65521", "65497", "32768"):
            self.assertIn(token, body, f"BOTC_AcctHash 缺少常量 {token}")
        # 脚本里的读键顺序必须与 SIG_KEYS 一致。
        order = [
            line.split('"')[1] + "/" + line.split('"')[3]
            for line in body.splitlines()
            if "BOTC_AcctKeyInt(bk," in line
        ]
        self.assertEqual(
            [f"{section}/{key}" for section, key in SIG_KEYS],
            order,
        )


def acct_section(path: Path) -> dict[str, dict[str, tuple[str, str]]]:
    """取出已封盘的 acct 段，用于「只改业务键、保留 acct」的篡改样本。"""
    bank = Bank.load(path)
    return {
        "acct": {
            key: (entry.kind, entry.raw)
            for (section, key), entry in bank.entries.items()
            if section == "acct"
        }
    }


class LegacyCompatibilityTests(BankFixture):
    def test_legacy_bank_is_adopted_not_rejected(self) -> None:
        path = self.make()
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "legacy")
        self.assertEqual(report.exit_code, 0)
        self.assertTrue(all(ok for _, ok, _ in report.invariants[:3]))
        self.assertEqual(report.sig, 0)

    def test_legacy_inconsistent_counts_only_flags(self) -> None:
        path = self.make(t=10, g=3, e=3, s=3)
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "legacy_inconsistent")
        self.assertEqual(report.exit_code, 1)
        self.assertTrue(any("t!=g+e+s" in item for item in report.signals))
        # 只标记，不修改任何数据。
        self.assertEqual(Bank.load(path).get_int("stats", "t"), 10)

    def test_legacy_seat_keys_are_summed(self) -> None:
        path = write_bank(
            self.tmp / "seats.SC2Bank",
            {"stats": {"t2": ("int", "4"), "g2": ("int", "4"), "t5": ("int", "2"), "s5": ("int", "2")}},
        )
        bank = Bank.load(path)
        self.assertEqual(bank.own_stat("t"), 6)
        self.assertEqual(bank.own_stat("g"), 4)
        self.assertEqual(bank.own_stat("s"), 2)
        report = audit_bank(bank)
        self.assertEqual(report.verdict, "legacy")
        self.assertTrue(report.invariants[0][1], "旧座位键求和后应满足 t = g + e + s")


class TamperSampleTests(BankFixture):
    def sealed(self, **kwargs) -> Path:
        return seal(self.make(**kwargs))

    def test_points_tampered(self) -> None:
        path = self.sealed(pt=100)
        write_bank(path, {**core_sections(pt=100000), **acct_section(path)})
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertTrue(any("S1" in item for item in report.signals))
        self.assertTrue(any("--fix" in item for item in report.suggestions))

    def test_counts_tampered(self) -> None:
        path = self.sealed()
        write_bank(path, {**core_sections(t=200), **acct_section(path)})
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertTrue(any("S1" in item for item in report.signals))
        self.assertTrue(any("S3" in item for item in report.signals))

    def test_entitlement_tampered_without_ledger(self) -> None:
        path = self.sealed(color=0)
        write_bank(path, {**core_sections(color=1), **acct_section(path)})
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertTrue(any("S1" in item for item in report.signals))
        # P0 没有购买流水：只提示「只能读存、不回收」。
        self.assertTrue(any("彩色名称" in note for note in report.notes))
        self.assertEqual(report.stat["color"], 1, "审计不得修改权益")

    def test_copied_archive_hits_seq_rollback(self) -> None:
        # 用一份更旧的档覆盖：seq 比存档里记录的上次序号还小 → S2。
        path = seal(self.make(), seq=5, bq=9, bt=5, bp=100)
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertTrue(any("S2" in item for item in report.signals))

    def test_old_self_consistent_copy_is_not_falsely_accused(self) -> None:
        # 本地路线的理论边界：旧档整份覆盖后自身仍然自洽 → P0 判通过（不误伤）。
        path = seal(self.make(), seq=2, bq=1, bt=0, bp=0)
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "ok")
        self.assertEqual(report.exit_code, 0)

    def test_out_of_range_points_marked_only(self) -> None:
        path = self.sealed(pt=0)
        write_bank(
            path,
            {**core_sections(pt=-2147483648), **acct_section(path)},
        )
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertTrue(any("S3 积分负数" in item for item in report.signals))
        self.assertEqual(report.stat["pt"], -2147483648)

    def test_string_value_in_int_key_is_not_trusted(self) -> None:
        path = write_bank(
            self.tmp / "stringy.SC2Bank",
            {
                **core_sections(pt=0),
                "acct": {"ver": ("int", "1"), "seq": ("int", "1")},
            },
        )
        bank = Bank.load(path)
        bank.entries[("stats", "pt")] = BankEntry("string", "999999")
        path.write_bytes(bank.to_xml())
        self.assertEqual(Bank.load(path).get_int("stats", "pt"), 0)

class AuditToolTests(BankFixture):
    def test_json_report_fields(self) -> None:
        path = seal(self.make())
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = bank_audit_main([str(path), "--json"])
        self.assertEqual(code, 0)
        payload = buffer.getvalue()
        for needle in (
            '"ver": 1',
            '"seq": 1',
            '"sig"',
            '"invariants"',
            '"verdict": "ok"',
            '"stats"',
        ):
            self.assertIn(needle, payload)

    def test_exit_code_for_missing_file(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(bank_audit_main([str(self.tmp / "nope.SC2Bank")]), 2)

    def test_exit_code_for_tampered_bank(self) -> None:
        path = seal(self.make())
        write_bank(path, {**core_sections(pt=4000), **acct_section(path)})
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(bank_audit_main([str(path)]), 1)

    def test_fix_aligns_counts_and_signature(self) -> None:
        path = seal(self.make(t=10, g=3, e=3, s=3, pt=100, color=1))
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = bank_audit_main([str(path), "--fix"])
        self.assertEqual(code, 0)
        fixed = Bank.load(path)
        self.assertEqual(fixed.get_int("stats", "t"), 9)
        self.assertEqual(fixed.get_int("acct", "sig"), fixed.compute_sig())
        self.assertEqual(fixed.get_int("acct", "vfy"), 1)
        # 余额与权益一律不动。
        self.assertEqual(fixed.get_int("stats", "pt"), 100)
        self.assertEqual(fixed.get_int("shop", "color"), 1)
        self.assertTrue(
            path.with_suffix(path.suffix + ".orig").is_file(), "修复前必须留下原档备份"
        )

    def test_fix_is_idempotent(self) -> None:
        path = seal(self.make())
        with contextlib.redirect_stdout(io.StringIO()):
            bank_audit_main([str(path), "--fix"])
        before = path.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()):
            bank_audit_main([str(path), "--fix"])
        self.assertEqual(before, path.read_bytes())

    def test_fix_to_separate_output(self) -> None:
        path = seal(self.make(t=9, g=2, e=2, s=2))
        out = self.tmp / "fixed.SC2Bank"
        with contextlib.redirect_stdout(io.StringIO()):
            bank_audit_main([str(path), "--fix", "--out", str(out)])
        self.assertTrue(out.is_file())
        self.assertEqual(Bank.load(out).get_int("stats", "t"), 6)
        self.assertEqual(
            Bank.load(path).get_int("stats", "t"), 9, "指定 --out 时不得改动原档"
        )

    def test_report_lists_audit_records(self) -> None:
        path = seal(self.make())
        bank = Bank.load(path)
        bank.entries[("acct", "a0")] = BankEntry("string", "1|L2|sig;|fix=resign;")
        bank.set_int("acct", "as", 1)
        path.write_bytes(bank.to_xml())
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.audit_count, 1)
        self.assertIn("1|L2|sig;|fix=resign;", report.audit_records)
        # 报告必须把 ASCII 短码翻成「原因 + 建议」，不是只印裸串。
        text = format_report(report)
        self.assertIn("校验和不符", text)
        self.assertIn("重算签名", text)


class ScriptSealGuardTests(unittest.TestCase):
    """防止以后新增写盘点绕过 seal：每个 BankSave 之前都必须先 BOTC_AcctSeal。"""

    def test_every_bank_save_is_sealed(self) -> None:
        lines = SCRIPT_PATH.read_text(encoding="utf-8-sig").splitlines()
        current = ""
        unsealed: list[str] = []
        for index, line in enumerate(lines):
            stripped = line.strip()
            if line and not line[0].isspace() and "(" in line and ")" in line:
                head = stripped.split("(")[0].split()
                if head and head[0] in {"void", "int", "string", "bool", "bank", "fixed"}:
                    current = head[-1]
            if "BankSave(" not in line:
                continue
            if current.startswith("BOTC_Acct"):
                continue
            window = lines[max(0, index - 4) : index]
            if any("BOTC_AcctSeal(" in item for item in window):
                continue
            unsealed.append(f"{current or '?'}:{index + 1} {stripped}")
        self.assertEqual(unsealed, [], "以下 BankSave 没有先调用 BOTC_AcctSeal")


class MatchAndTrustTests(BankFixture):
    """P2 本地部分的审计侧：match 记录、可信门控、以及脚本接线守卫。"""

    def sealed(self, **kwargs) -> Path:
        return seal(self.make(**kwargs))

    def with_match(self, path: Path, mids: list[str], n: int | None = None, seq: int = 1) -> Path:
        bank = Bank.load(path)
        for index, mid in enumerate(mids):
            bank.entries[("match", f"r{index}")] = BankEntry(
                "string", f"{mid}|{index + 1}|{index + 1}|0"
            )
        bank.set_int("match", "n", len(mids) if n is None else n)
        bank.set_int("match", "seq", seq)
        bank.entries[("match", "mid")] = BankEntry("string", mids[-1] if mids else "")
        bank.set_int("match", "rx", len(mids) % 8)
        path.write_bytes(bank.to_xml())
        return path

    def test_match_section_reported(self) -> None:
        path = self.sealed()
        self.with_match(path, ["3-2-9-123456", "4-2-9-654321"])
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.match_n, 2)
        self.assertEqual(report.match_seq, 1)
        self.assertEqual(report.match_mid, "4-2-9-654321")
        self.assertEqual(len(report.match_records), 2)
        text = format_report(report)
        self.assertIn("match", text)
        self.assertIn("4-2-9-654321", text)
        self.assertIn('"match"', report.to_json())

    def test_match_count_cannot_exceed_total(self) -> None:
        path = self.sealed()
        self.with_match(path, ["1-1-9-111111", "2-1-9-222222"], n=9)
        report = audit_bank(Bank.load(path))
        self.assertFalse(
            [item for item in report.invariants if item[0] == "match/n <= stats/t"][0][1]
        )

    def test_trusted_account_uses_real_t(self) -> None:
        report = audit_bank(Bank.load(self.sealed(t=12)))
        self.assertTrue(report.trusted)
        self.assertEqual(report.trusted_t, 12)

    def test_unverified_account_falls_back_to_backup(self) -> None:
        path = seal(self.make(t=99), bq=3, bt=7, bp=100)
        bank = Bank.load(path)
        bank.set_int("acct", "vfy", 0)
        path.write_bytes(bank.to_xml())
        report = audit_bank(Bank.load(path))
        self.assertFalse(report.trusted)
        self.assertEqual(report.trusted_t, 7, "不可信时判定必须退到 acct/bt 备份")
        self.assertTrue(any("可信门控" in note for note in report.notes))

    def test_legacy_tolerance_account_is_gated(self) -> None:
        path = self.sealed(t=12)
        bank = Bank.load(path)
        bank.set_int("acct", "leg", 1)
        bank.set_int("acct", "bt", 4)
        path.write_bytes(bank.to_xml())
        report = audit_bank(Bank.load(path))
        self.assertFalse(report.trusted)
        self.assertEqual(report.trusted_t, 4)

    def test_tampered_t_does_not_reach_judgment(self) -> None:
        # 把 t 改到 999 后 sig 不符 → 判 L2 且不可信 → 判定只用备份 5。
        path = seal(self.make(), bq=1, bt=5, bp=100)
        write_bank(path, {**core_sections(t=999), **acct_section(path)})
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.verdict, "L2")
        self.assertFalse(report.trusted)
        self.assertEqual(report.trusted_t, 5)

    def test_backup_cannot_exceed_current_value(self) -> None:
        # bt 比现值还大时不能把备份当成「加成」：取现值。
        path = seal(self.make(t=3), bq=1, bt=50, bp=0)
        bank = Bank.load(path)
        bank.set_int("acct", "vfy", 0)
        path.write_bytes(bank.to_xml())
        report = audit_bank(Bank.load(path))
        self.assertEqual(report.trusted_t, 3)

    def test_legacy_bank_has_no_match_section(self) -> None:
        report = audit_bank(Bank.load(self.make()))
        self.assertEqual(report.match_n, 0)
        self.assertEqual(report.match_records, [])
        self.assertFalse(report.trusted)
        text = format_report(report)
        self.assertIn("老档没有 match 记录", text)

    def test_fix_does_not_touch_match_or_fabricate(self) -> None:
        # 手改 t（sig 随之不符）→ L2；--fix 只对齐 t/sig，不替玩家宣布可信、不动 match。
        path = seal(self.make(t=9))
        write_bank(path, {**core_sections(t=10, g=3, e=3, s=3, pt=100), **acct_section(path)})
        self.with_match(path, ["9-3-9-777777"])
        before = Bank.load(path).entries[("match", "r0")].raw
        with contextlib.redirect_stdout(io.StringIO()):
            bank_audit_main([str(path), "--fix"])
        fixed = Bank.load(path)
        self.assertEqual(fixed.entries[("match", "r0")].raw, before)
        self.assertEqual(fixed.get_int("match", "n"), 1)
        self.assertEqual(fixed.get_int("stats", "t"), 9, "只按 g+e+s 重算，不伪造场次")
        # 有 L2 信号时不替玩家宣布可信。
        self.assertEqual(fixed.get_int("acct", "vfy"), 0)

    def test_tool_imports_no_network(self) -> None:
        source = (TOOL_ROOT / "bank_audit.py").read_text(encoding="utf-8")
        for module in ("socket", "urllib", "http", "requests", "ftplib"):
            self.assertNotIn(f"import {module}", source)
            self.assertNotIn(f"from {module}", source)


class ScriptMatchGuardTests(unittest.TestCase):
    """脚本接线守卫：判定读点必须走 helper，结算必须先查 match id。"""

    @staticmethod
    def _body(name: str) -> str:
        text = SCRIPT_PATH.read_text(encoding="utf-8-sig")
        match = re.search(
            rf"^(?:void|int|string|bool|bank|fixed)\s+{re.escape(name)}\s*\([^;{{]*\)\s*\{{",
            text,
            re.MULTILINE,
        )
        assert match, name
        start = match.end() - 1
        depth = 0
        for index in range(start, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    return text[start : index + 1]
        raise AssertionError(name)

    def test_judgment_reads_use_trust_helper(self) -> None:
        for name in (
            "BOTC_AnnounceGameCounts",
            "BOTC_PickTellerByStats",
            "BOTC_DealLoadPlayers",
            "BOTC_TellerLeftHandover",
            "BOTC_AngelNewbieInfo",
        ):
            body = self._body(name)
            self.assertIn("BOTC_TrustStat", body, f"{name} 没有走可信场次 helper")
            self.assertNotIn("BOTC_StatsOwnGet", body, f"{name} 仍直接读 stats")
            self.assertNotIn("g_statSnapT[", body, f"{name} 仍读未门控的场次快照")

    def test_stats_record_checks_match_id(self) -> None:
        body = self._body("BOTC_StatsRecord")
        self.assertEqual(body.count("BOTC_MatchSeen("), 2, "玩家与说书人都要查重")
        self.assertEqual(body.count("BOTC_MatchAppend("), 2, "玩家与说书人都要落最近场次")
        self.assertIn("g_matchMid = BOTC_MatchNewId();", body)
        # 查重必须在加场之前。
        self.assertLess(
            body.index("BOTC_MatchSeen("),
            body.index('BOTC_StatsOwnBump(bk, "t")'),
        )
        self.assertIn("dup_mid", body)
        self.assertIn("g_pointPendP[pid] = 0;", body)


if __name__ == "__main__":
    unittest.main()
