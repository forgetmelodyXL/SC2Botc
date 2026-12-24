"""离线审计《血染钟楼》本地存档（`BOTCSave2.SC2Bank`）。

用途：不改动游戏、不依赖 SC2 客户端，直接读玩家本机的明文 XML 存档，输出
键值摘要、不变式结果、版本 / 序号 / 校验状态、异常项与修复建议。

与脚本的对应关系见 `scripts/BOTC.galaxy` 的「Bank 本地完整性 · acct 章节」：
    acct/ver   schema 版本（当前 1；更高版本按只读处理）
    acct/seq   写盘序号，每次 seal +1
    acct/sig   规范化弱校验和（本文件的 compute_sig 与 BOTC_AcctHash 必须逐位一致）
    acct/vfy   0 = 校验不一致 / 1 = 本地校验通过
    acct/leg   1 = 老档收养时不变式不自洽（之后跳过不变式判据）
    acct/bk    上一次自洽摘要（"ver,seq,sig,t,g,e,s,pt,rep,rs,rc,color"）
    acct/bq    上一次自洽序号（回退判据）
    acct/bt    上一次自洽总场次（单局增幅判据）
    acct/bp    上一次自洽积分（单局增幅判据）
    acct/as    异常累计条数
    acct/ax    环形写指针
    acct/a0..a7 异常记录

校验和规范化（与脚本一致）：
    · 固定 14 个键、固定顺序（SIG_KEYS），章节名与键名大小写敏感；
    · 缺失键 ≡ 0；
    · `stats/t1..t13` 这类旧键不参与校验和，只在算不变式时求和（与 BOTC_StatsOwnGet 一致）；
    · 只取十进制整数，不取浮点；
    · 未登记键（`custom*` 自由键名等）只列出、不参与计算。

边界：这是**检测**工具，不是防护。存档在本机明文可改、地图脚本随图公开，
会算校验和的人可以自造自洽档；权威账本需要服务端（P1）或伴生程序。

用法：
    python tools/bank_audit.py <BOTCSave2.SC2Bank> [--json] [--fix]
    python tools/bank_audit.py <BOTCSave2.SC2Bank> --fix --out <另存路径>

    --fix 只做「补齐与对齐」：重算 `stats/t`、补 `acct/ver`、重算 `acct/sig`、把 `vfy` 归 1；
          不做任何猜测性扣减，不动积分余额、不动商品权益。原文件先备份为 `<文件名>.orig`。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence
from xml.sax.saxutils import escape

ACCT_VER = 1

# 参与校验和的键：顺序与 BOTC_AcctHash 完全一致，不可调整。
SIG_KEYS: tuple[tuple[str, str], ...] = (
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
)

SIG_SEED1 = 7919
SIG_SEED2 = 4021
SIG_MUL1 = 251
SIG_MUL2 = 241
SIG_MOD1 = 65521
SIG_MOD2 = 65497
SIG_HALF = 32768

STAT_PREFIXES = ("t", "g", "e", "s")
LEGACY_MAX_SEAT = 13

KNOWN_KEYS: dict[str, frozenset[str]] = {
    "stats": frozenset(
        {"t", "g", "e", "s", "pt", "rep", "rs", "rc", "la"}
        | {
            f"{prefix}{seat}"
            for prefix in STAT_PREFIXES
            for seat in range(1, LEGACY_MAX_SEAT + 1)
        }
    ),
    "shop": frozenset({"color"}),
    "opts": frozenset({"jrs", "pmv", "nmk", "swp"}),
    "acct": frozenset(
        {"ver", "seq", "sig", "vfy", "leg", "bk", "bq", "bt", "bp", "as", "ax"}
        | {f"a{slot}" for slot in range(8)}
    ),
    "match": frozenset(
        {"mid", "n", "seq", "rx"} | {f"r{slot}" for slot in range(8)}
    ),
    # 【称号系统 · P0「完美毕业」】title 段：n = 已用槽位，t0..t15 = 称号 id，c{id} = 累计次数；
    #   P1（2026-12-25）新增 sel = 当前显示的称号 id（0 = 不显示称号；缺 key 按第一个已获得的称号）。
    #   按账号跨局保留，**不并入** acct 的 14 键校验和；这里只登记，避免审计把正常档刷成未登记键。
    "title": frozenset(
        {"n", "sel"}
        | {f"t{slot}" for slot in range(16)}
        | {f"c{title_id}" for title_id in range(1, 17)}
    ),
}

CUSTOM_SECTION_PREFIX = "custom"

# 单次进场的合理增幅（与 BOTC_AcctCheck 的 S4 阈值一致）。
MAX_T_JUMP = 5
MAX_PT_JUMP = 500

# 脚本写进 acct/a0..a7 的是 ASCII 短码，这里翻成人话，方便说书人 / 维护者直接读。
RECORD_DETAIL_HINTS = {
    "sig": "校验和不符",
    "seq_rollback": "序号回退（疑似旧档覆盖）",
    "t!=g+e+s": "总场次与分项之和不符",
    "pt<0": "积分为负",
    "rs/rc": "评分区间异常",
    "jump_t": "单次进场场次暴增",
    "jump_pt": "单次进场积分暴增",
    "dup_mid": "重复局 ID（复制存档 / 回放）",
}

RECORD_FIX_HINTS = {
    "resign": "重算签名",
    "restore_newer": "恢复更新的存档副本",
    "recompute_t": "重算总场次 t = g+e+s",
    "check_points": "人工核对积分来源",
    "check_rating": "人工核对评分记录",
    "offline_audit": "离线核对后按需 --fix",
    "upgrade_map": "升级到与该档匹配的地图版本",
    "none": "已跳过重复计场，无需处理",
}


def describe_record(record: str) -> str:
    """把 `acct/a0..a7` 里的 ASCII 短码翻成「原因 + 修复建议」。

    记录形如 `<seq>|<级别>|<原因;...>|fix=<建议;...>`。
    """
    parts = [item for item in record.split("|")]
    fix = ""
    if parts and parts[-1].startswith("fix="):
        fix = parts[-1][4:]
        parts = parts[:-1]
    if parts and parts[0].isdigit():
        parts = parts[1:]
    level = parts[0] if parts else ""
    detail = parts[1] if len(parts) > 1 else ""
    reasons = [RECORD_DETAIL_HINTS.get(item, item) for item in detail.split(";") if item]
    advices = [RECORD_FIX_HINTS.get(item, item) for item in fix.split(";") if item]
    text = "；".join(reasons) if reasons else "无细节"
    if advices:
        text += " → 建议：" + "、".join(advices)
    return f"{level}：{text}" if level else text


def compute_sig(values: Sequence[int]) -> int:
    """按固定顺序把整数折叠成 30 位弱校验和（与 BOTC_AcctHash 逐位一致）。"""
    h1 = SIG_SEED1
    h2 = SIG_SEED2
    for index, value in enumerate(values):
        folded = value % SIG_MOD1
        h1 = (h1 * SIG_MUL1 + folded + index + 1) % SIG_MOD1
        h2 = (h2 * SIG_MUL2 + folded + index * 7 + 13) % SIG_MOD2
    return (h1 % SIG_HALF) * SIG_HALF + (h2 % SIG_HALF)


@dataclass
class BankEntry:
    kind: str
    raw: str


@dataclass
class Bank:
    """最小的 `.SC2Bank` 只读/只改整数模型（保留其它键的原始值）。"""

    path: Path
    version: str = "1"
    entries: dict[tuple[str, str], BankEntry] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "Bank":
        root = ET.fromstring(path.read_bytes())
        if root.tag != "Bank":
            raise ValueError(f"{path.name} 不是 SC2 存档（根节点 {root.tag!r}）")
        bank = cls(path=path, version=root.get("version", "1"))
        for section in root.findall("Section"):
            section_name = section.get("name", "")
            for key in section.findall("Key"):
                key_name = key.get("name", "")
                value = key.find("Value")
                if value is None or not value.attrib:
                    bank.entries[(section_name, key_name)] = BankEntry("empty", "")
                    continue
                kind, raw = next(iter(value.attrib.items()))
                bank.entries[(section_name, key_name)] = BankEntry(kind, raw)
        return bank

    # -- 读取 -------------------------------------------------------------
    def has(self, section: str, key: str) -> bool:
        return (section, key) in self.entries

    def get_int(self, section: str, key: str, default: int = 0) -> int:
        entry = self.entries.get((section, key))
        if entry is None:
            return default
        if entry.kind == "int":
            try:
                return int(entry.raw)
            except ValueError:
                return default
        if entry.kind == "flag":
            return 1 if entry.raw.strip().lower() in {"1", "true"} else 0
        return default

    def own_stat(self, prefix: str) -> int:
        """账号总计：优先读 `stats/<pre>`，缺失时求和旧档 `stats/<pre>1..13`。"""
        if self.has("stats", prefix):
            return self.get_int("stats", prefix)
        total = 0
        for seat in range(1, LEGACY_MAX_SEAT + 1):
            total += self.get_int("stats", f"{prefix}{seat}")
        return total

    def sig_values(self) -> list[int]:
        return [self.get_int(section, key) for section, key in SIG_KEYS]

    def compute_sig(self) -> int:
        return compute_sig(self.sig_values())

    # -- 写入 -------------------------------------------------------------
    def set_int(self, section: str, key: str, value: int) -> None:
        self.entries[(section, key)] = BankEntry("int", str(int(value)))

    def to_xml(self) -> bytes:
        sections: dict[str, list[tuple[str, BankEntry]]] = {}
        for (section, key), entry in self.entries.items():
            sections.setdefault(section, []).append((key, entry))
        lines = ['<?xml version="1.0" encoding="UTF-8"?>', f'<Bank version="{escape(self.version)}">']
        for section, items in sections.items():
            lines.append(f'    <Section name="{escape(section)}">')
            for key, entry in items:
                lines.append(f'        <Key name="{escape(key)}">')
                if entry.kind == "empty":
                    lines.append("            <Value/>")
                else:
                    lines.append(
                        f'            <Value {entry.kind}="{escape(entry.raw)}"/>'
                    )
                lines.append("        </Key>")
            lines.append("    </Section>")
        lines.append("</Bank>")
        return ("\n".join(lines) + "\n").encode("utf-8")

    def save(self, path: Path, backup: bool = True) -> None:
        if backup and self.path.exists():
            shutil.copy2(self.path, path.with_suffix(path.suffix + ".orig"))
        path.write_bytes(self.to_xml())


@dataclass
class AuditReport:
    path: Path
    section_count: int
    key_count: int
    ver: int
    seq: int
    sig: int
    calc: int
    vfy: int
    leg: int
    bq: int
    bt: int
    bp: int
    audit_count: int
    audit_records: list[str]
    stat: dict[str, int]
    invariants: list[tuple[str, bool, str]]
    match_n: int = 0
    match_seq: int = 0
    match_mid: str = ""
    match_records: list[str] = field(default_factory=list)
    trusted: bool = False
    trusted_t: int = 0
    signals: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    unknown_keys: list[str] = field(default_factory=list)
    verdict: str = "ok"

    @property
    def exit_code(self) -> int:
        if self.verdict in {"ok", "legacy", "newer"}:
            return 0
        return 1

    @property
    def summary(self) -> str:
        return {
            "ok": "本地校验通过",
            "legacy": "老档（无 acct 段）→ 下次进图自动收养，不毁档",
            "legacy_inconsistent": "老档且不变式不自洽 → 下次进图收养并标记，建议离线核对",
            "newer": "acct 版本高于本工具 → 只读，请升级地图 / 工具",
            "L1": "低权重信号 → 静默记录",
            "L2": "不一致 → 已标记未验证（数据保留）",
        }.get(self.verdict, self.verdict)

    def to_json(self) -> str:
        payload = {
            "bank": str(self.path),
            "sections": self.section_count,
            "keys": self.key_count,
            "acct": {
                "ver": self.ver,
                "seq": self.seq,
                "sig": self.sig,
                "sig_calc": self.calc,
                "vfy": self.vfy,
                "leg": self.leg,
                "bq": self.bq,
                "bt": self.bt,
                "bp": self.bp,
                "audit_count": self.audit_count,
                "audit_records": self.audit_records,
            },
            "match": {
                "n": self.match_n,
                "seq": self.match_seq,
                "mid": self.match_mid,
                "records": self.match_records,
            },
            "trust": {
                "trusted": self.trusted,
                "trusted_t": self.trusted_t,
                "gate": (
                    "stats/t 参与发牌 / 继任 / 门槛判定"
                    if self.trusted
                    else "不可信：判定改用 acct/bt（且不超过现值），stats/s 钳到 0"
                ),
            },
            "stats": self.stat,
            "invariants": [
                {"name": name, "ok": ok, "detail": detail}
                for name, ok, detail in self.invariants
            ],
            "signals": self.signals,
            "suggestions": self.suggestions,
            "notes": self.notes,
            "unknown_keys": self.unknown_keys,
            "verdict": self.verdict,
            "summary": self.summary,
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)


def _unknown_keys(bank: Bank) -> list[str]:
    unknown: list[str] = []
    for section, key in bank.entries:
        if section.startswith(CUSTOM_SECTION_PREFIX):
            continue
        allowed = KNOWN_KEYS.get(section)
        if allowed is None or key not in allowed:
            unknown.append(f"{section}/{key}")
    return sorted(unknown)


def audit_bank(bank: Bank) -> AuditReport:
    """按脚本同一套判据出报告；本函数不改动任何数据。"""
    ver = bank.get_int("acct", "ver")
    seq = bank.get_int("acct", "seq")
    sig = bank.get_int("acct", "sig")
    vfy = bank.get_int("acct", "vfy")
    leg = bank.get_int("acct", "leg")
    bq = bank.get_int("acct", "bq")
    bt = bank.get_int("acct", "bt")
    bp = bank.get_int("acct", "bp")
    calc = bank.compute_sig()
    stat = {
        "t": bank.own_stat("t"),
        "g": bank.own_stat("g"),
        "e": bank.own_stat("e"),
        "s": bank.own_stat("s"),
        "pt": bank.get_int("stats", "pt"),
        "rep": bank.get_int("stats", "rep"),
        "rs": bank.get_int("stats", "rs"),
        "rc": bank.get_int("stats", "rc"),
        "color": bank.get_int("shop", "color"),
    }
    records = [
        entry.raw
        for (section, key), entry in bank.entries.items()
        if section == "acct" and key.startswith("a") and key[1:].isdigit()
    ]
    match_records = [
        entry.raw
        for (section, key), entry in bank.entries.items()
        if section == "match" and key.startswith("r") and key[1:].isdigit()
    ]
    trusted = (
        ver == ACCT_VER
        and bank.get_int("acct", "vfy") == 1
        and bank.get_int("acct", "leg") != 1
        and sig == calc
    )
    trusted_t = stat["t"]
    if not trusted:
        # 与 BOTC_TrustStatOf 同口径：不可信时 t 退到备份且不超过现值。
        trusted_t = min(stat["t"], max(0, bt))
    report = AuditReport(
        path=bank.path,
        section_count=len({section for section, _ in bank.entries}),
        key_count=len(bank.entries),
        ver=ver,
        seq=seq,
        sig=sig,
        calc=calc,
        vfy=vfy,
        leg=leg,
        bq=bq,
        bt=bt,
        bp=bp,
        audit_count=bank.get_int("acct", "as"),
        audit_records=records,
        stat=stat,
        invariants=[],
        unknown_keys=_unknown_keys(bank),
        match_n=bank.get_int("match", "n"),
        match_seq=bank.get_int("match", "seq"),
        match_mid=(
            bank.entries[("match", "mid")].raw if bank.has("match", "mid") else ""
        ),
        match_records=match_records,
        trusted=trusted,
        trusted_t=trusted_t,
    )

    # -- 不变式（老档收养时同样要体检）-------------------------------------
    counts_ok = stat["t"] == stat["g"] + stat["e"] + stat["s"]
    report.invariants.append(
        (
            "stats/t = stats/g + stats/e + stats/s",
            counts_ok,
            f"t={stat['t']} g={stat['g']} e={stat['e']} s={stat['s']}"
            f"（g+e+s={stat['g'] + stat['e'] + stat['s']}）",
        )
    )
    rating_ok = stat["rs"] >= 0 and stat["rc"] >= 0 and stat["rs"] <= stat["rc"] * 5
    report.invariants.append(
        (
            "0 <= stats/rs <= stats/rc * 5",
            rating_ok,
            f"rs={stat['rs']} rc={stat['rc']}",
        )
    )
    points_ok = stat["pt"] >= 0
    report.invariants.append(
        ("stats/pt >= 0", points_ok, f"pt={stat['pt']}")
    )
    # 余额与流水自洽：P0 没有 earn / spend 流水字段，这里只说明「无法校验」，不当异常。
    report.invariants.append(
        (
            "余额与流水自洽（wallet/ledger）",
            True,
            "P0 无 earn/spend 流水字段，余额只能标记、无法对账（P1 服务端账本后启用）",
        )
    )
    # match 计数与总场次同口径：match/n 只增不减，不可能超过 stats/t。
    counts_match_ok = report.match_n <= stat["t"]
    report.invariants.append(
        (
            "match/n <= stats/t",
            counts_match_ok,
            f"match/n={report.match_n} stats/t={stat['t']}"
            + ("" if report.match_n else "（老档没有 match 记录，属正常）"),
        )
    )

    if not report.trusted:
        report.notes.append(
            "可信门控：该档不可信（ver / vfy / leg），发牌权重改用 acct/bt 备份（不超过现值）、"
            "说书人继任的 stats/s 钳到 0"
        )
    if not counts_match_ok:
        report.notes.append(
            "match/n 大于 stats/t：场次可能被下调过，只提示、不改数据"
        )

    if ver <= 0:
        report.verdict = "legacy" if counts_ok and rating_ok and points_ok else "legacy_inconsistent"
        if not counts_ok:
            report.signals.append("t!=g+e+s")
            report.suggestions.append(
                "重算总场次：t 取 g+e+s（`--fix` 会按此对齐，并保留原值到输出）"
            )
        if not points_ok:
            report.signals.append("pt<0")
            report.suggestions.append("积分不是负数语义：人工核对来源后按需修正")
        if not rating_ok:
            report.signals.append("rs/rc")
            report.suggestions.append("评分累计与次数不匹配：人工核对评分记录")
        if report.verdict == "legacy_inconsistent":
            report.notes.append("老档收养会把该账号标为 leg=1，之后不再重复报不变式")
        return report

    if ver > ACCT_VER:
        report.verdict = "newer"
        report.notes.append(
            f"acct/ver={ver} 高于本工具已知版本 {ACCT_VER}：脚本按只读处理，不会覆盖该档"
        )
        return report

    # -- 信号（与 BOTC_AcctCheck 同一套阈值）-------------------------------
    score = 0
    if sig != calc:
        score += 3
        report.signals.append(f"S1 校验和不符：存档 {sig} / 重算 {calc}")
        report.suggestions.append("先用 --fix 对齐 sig；若关键数值也被改过，脚本下次进图会标记未验证")
    if seq < 0 or (bq > 0 and bq > seq):
        score += 3
        report.signals.append(f"S2 序号回退：seq={seq} < 上次记录 bq={bq}（疑似旧档覆盖）")
        report.suggestions.append("恢复更新的存档副本；不要用旧备份覆盖当前档")
    if leg != 1:
        if not counts_ok:
            score += 2
            report.signals.append("S3 不变式破坏：t != g+e+s")
            report.suggestions.append("`--fix` 会把 t 重算为 g+e+s（保留原值到输出）")
        if not points_ok:
            score += 2
            report.signals.append("S3 积分负数")
            report.suggestions.append("人工核对积分来源；工具不做猜测性扣减")
        if not rating_ok:
            score += 2
            report.signals.append("S3 评分不在 1..5 区间")
            report.suggestions.append("人工核对 rs/rc")
    if bt > 0 and stat["t"] - bt > MAX_T_JUMP:
        score += 1
        report.signals.append(
            f"S4 单次进场总场次 +{stat['t'] - bt}（阈值 {MAX_T_JUMP}）"
        )
    if bp > 0 and stat["pt"] - bp > MAX_PT_JUMP:
        score += 1
        report.signals.append(
            f"S4 单次进场积分 +{stat['pt'] - bp}（阈值 {MAX_PT_JUMP}）"
        )

    if stat["color"] == 1:
        report.notes.append(
            "已购买【彩色名称】：P0 没有购买流水（P1 权益回执），只能读存、不回收"
        )
    if report.unknown_keys:
        report.notes.append(
            "未登记键（不影响校验和，仅列出）：" + "、".join(report.unknown_keys[:12])
        )

    if score >= 3:
        report.verdict = "L2"
        report.suggestions.append(
            "数据保留、不扣积分、不回收商品；下次进图脚本会降 vfy=0 并写 acct/a0..a7"
        )
    elif score > 0:
        report.verdict = "L1"
    else:
        report.verdict = "ok"
    return report


def apply_fix(bank: Bank, report: AuditReport | None = None) -> list[str]:
    """把存档对齐回自洽状态：只补 ver、重算 t、重算 sig，不动余额、权益与 match 记录。

    有不一致信号（L1 / L2）时不把 `acct/vfy` 归 1：那是「工具替玩家宣布可信」，
    交给下次进图由脚本自己判定。
    """
    changes: list[str] = []
    t = bank.own_stat("t")
    g = bank.own_stat("g")
    e = bank.own_stat("e")
    s = bank.own_stat("s")
    if t != g + e + s:
        changes.append(f"stats/t: {t} -> {g + e + s}（按 g+e+s 重算）")
        bank.set_int("stats", "t", g + e + s)
    ver = bank.get_int("acct", "ver")
    if ver != ACCT_VER:
        changes.append(f"acct/ver: {ver} -> {ACCT_VER}")
        bank.set_int("acct", "ver", ACCT_VER)
    if bank.get_int("acct", "seq") < 1:
        bank.set_int("acct", "seq", 1)
        changes.append("acct/seq: 补齐为 1")
    calc = bank.compute_sig()
    if bank.get_int("acct", "sig") != calc:
        changes.append(f"acct/sig: {bank.get_int('acct', 'sig')} -> {calc}")
        bank.set_int("acct", "sig", calc)
    suspicious = report is not None and report.verdict == "L2"
    current_vfy = bank.get_int("acct", "vfy")
    if suspicious:
        if current_vfy != 0:
            changes.append("acct/vfy: 1 -> 0（有不一致信号，需人工确认后再信）")
            bank.set_int("acct", "vfy", 0)
    elif current_vfy != 1:
        changes.append("acct/vfy: 归 1")
        bank.set_int("acct", "vfy", 1)
    if bank.get_int("acct", "leg") == 1 and t == g + e + s:
        bank.set_int("acct", "leg", 0)
        changes.append("acct/leg: 不变式已对齐，清除老档标记")
    return changes


def format_report(report: AuditReport) -> str:
    lines = [
        f"存档      : {report.path}",
        f"结构      : {report.section_count} 个章节 / {report.key_count} 个键",
        (
            "acct      : "
            f"ver={report.ver} seq={report.seq} sig={report.sig}"
            f"（重算 {report.calc}）vfy={report.vfy} leg={report.leg}"
        ),
        f"备份摘要  : bq={report.bq} bt={report.bt} bp={report.bp} 异常条数={report.audit_count}",
        (
            "match     : "
            f"n={report.match_n} seq={report.match_seq} mid={report.match_mid or '（无）'}"
            f" 环形记录 {len(report.match_records)} 条"
        ),
        (
            "可信门控  : "
            + (
                f"可信，判定用 stats/t={report.trusted_t}"
                if report.trusted
                else f"不可信，判定改用备份 t={report.trusted_t}（stats/s 视为 0）"
            )
        ),
        (
            "场次      : "
            f"t={report.stat['t']} g={report.stat['g']} e={report.stat['e']} s={report.stat['s']}"
        ),
        (
            "积分/声誉 : "
            f"pt={report.stat['pt']} rep={report.stat['rep']} rs={report.stat['rs']}"
            f" rc={report.stat['rc']} color={report.stat['color']}"
        ),
    ]
    lines.append("不变式    :")
    for name, ok, detail in report.invariants:
        lines.append(f"  [{'通过' if ok else '异常'}] {name} —— {detail}")
    if report.signals:
        lines.append("异常项    :")
        for signal in report.signals:
            lines.append(f"  - {signal}")
    else:
        lines.append("异常项    : 无")
    if report.suggestions:
        lines.append("建议      :")
        for suggestion in report.suggestions:
            lines.append(f"  - {suggestion}")
    if report.notes:
        lines.append("说明      :")
        for note in report.notes:
            lines.append(f"  - {note}")
    if report.audit_records:
        lines.append("审计记录  :")
        for record in report.audit_records:
            lines.append(f"  - {record}")
            lines.append(f"      {describe_record(record)}")
    if report.match_records:
        lines.append("最近场次  :")
        for record in report.match_records:
            lines.append(f"  - {record}")
    lines.append(f"结论      : {report.verdict}（{report.summary}）")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bank_audit.py",
        description="离线审计 BOTCSave2.SC2Bank：不变式、版本 / 序号 / 校验状态与异常建议",
    )
    parser.add_argument("bank", type=Path, help="BOTCSave2.SC2Bank 路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON，便于脚本处理")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="只做补齐与对齐（重算 t / 补 ver / 重算 sig / vfy 归 1），不动余额与权益",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="修复结果另存路径（默认写回原文件，并备份为 *.orig）",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not args.bank.is_file():
        print(f"找不到存档：{args.bank}", file=sys.stderr)
        return 2
    try:
        bank = Bank.load(args.bank)
    except (ET.ParseError, ValueError, OSError) as error:
        print(f"读取失败：{error}", file=sys.stderr)
        return 2

    report = audit_bank(bank)
    print(report.to_json() if args.json else format_report(report))

    if args.fix:
        changes = apply_fix(bank, report)
        target = args.out or args.bank
        bank.save(target, backup=args.out is None)
        if changes:
            print("\n修复      :")
            for change in changes:
                print(f"  - {change}")
            print(f"写入      : {target}（原文件备份为 {args.bank.name}.orig）")
        else:
            print("\n修复      : 无需改动")
        fixed = audit_bank(Bank.load(target))
        print(f"修复后结论: {fixed.verdict}（{fixed.summary}）")
        return 0 if fixed.exit_code == 0 else 1
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
