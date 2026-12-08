# -*- coding: utf-8 -*-
"""会盟 · 组合风险评估 huimeng-risk

诸侯各守其约（局部安全评估），会盟立约合而治之（组合评估）；
盟约不合，师出无名——组合失败处即风险所在。

跨机构智能体部署的组合风险评估标准库：局部评估不自动构成组合安全，
本库把「局部评估 + 跨界通道 + 组合规则」合成盟约级风险报告。

纯 Python 标准库，零依赖。机制出处见 README「机制出处与归属声明」。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Iterable, Optional

__version__ = "0.1.0"

# ---------------------------------------------------------------------------
# 风险等级
# ---------------------------------------------------------------------------

class Level(int, Enum):
    """风险等级：0 无虞 … 4 危殆。"""
    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

    @property
    def label(self) -> str:
        return _LEVEL_LABELS[self]

_LEVEL_LABELS = {
    Level.NONE: "无虞",
    Level.LOW: "低",
    Level.MEDIUM: "中",
    Level.HIGH: "高",
    Level.CRITICAL: "危殆",
}


def _clamp_level(v: int) -> Level:
    return Level(max(0, min(4, int(v))))


# ---------------------------------------------------------------------------
# 局部评估（一国之约）
# ---------------------------------------------------------------------------

@dataclass
class Finding:
    """一条局部风险发现。"""
    risk_id: str
    level: Level
    note: str = ""

    def to_dict(self) -> dict:
        return {"risk_id": self.risk_id, "level": self.level.name,
                "level_value": int(self.level), "note": self.note}


@dataclass
class Assessment:
    """一机构的局部安全评估。

    scope：本评估覆盖的职责面（如 "planning", "hpc-execution"）。
    assumptions：本评估成立所依赖的外部前提（如 "下游执行环境已隔离"）。
    """
    institution: str
    scope: str
    findings: list[Finding] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)

    def level_for(self, risk_id: str) -> Optional[Level]:
        for f in self.findings:
            if f.risk_id == risk_id:
                return f.level
        return None

    def max_level(self) -> Level:
        return max((f.level for f in self.findings), default=Level.NONE)

    def covers(self, topic: str) -> bool:
        """粗粒度覆盖判断：scope 或 assumptions 是否提及该主题词。"""
        t = topic.lower()
        blob = " ".join([self.scope] + self.assumptions).lower()
        return t in blob

    def to_dict(self) -> dict:
        return {"institution": self.institution, "scope": self.scope,
                "findings": [f.to_dict() for f in self.findings],
                "assumptions": list(self.assumptions)}


# ---------------------------------------------------------------------------
# 跨界通道（跨界而通）
# ---------------------------------------------------------------------------

class CrossingKind(str, Enum):
    CONTROL = "control"      # 控制流：A 驱动 B
    DATA = "data"            # 数据流：A 传数于 B
    STATE = "state"          # 状态耦合：模型状态互相牵连
    ACTUATION = "actuation"  # 物理执行：A 的决策致 B 的器械动作


@dataclass
class Crossing:
    """一次跨机构通道：从 from_ 机构流向 to 机构。"""
    from_institution: str
    to_institution: str
    kind: CrossingKind
    topic: str  # 通道主题词，如 "hpc", "model-weights", "instrument"
    note: str = ""

    def to_dict(self) -> dict:
        return {"from": self.from_institution, "to": self.to_institution,
                "kind": self.kind.value, "topic": self.topic, "note": self.note}


# ---------------------------------------------------------------------------
# 组合规则（盟约条款）
# ---------------------------------------------------------------------------

def rule_or(a: Level, b: Level) -> Level:
    """或之盟：任一触发即成险——取高者。"""
    return max(a, b)


def rule_and(a: Level, b: Level) -> Level:
    """且之盟：两者俱备方成险——取低者。"""
    return min(a, b)


def rule_amplify(a: Level, b: Level) -> Level:
    """增之盟：一险抬升另一险——高者加一档（封顶）。"""
    return _clamp_level(max(int(a), int(b)) + 1)


RULES: dict[str, Callable[[Level, Level], Level]] = {
    "or": rule_or, "and": rule_and, "amplify": rule_amplify,
}


# ---------------------------------------------------------------------------
# 战役母题（campaign-level motifs）
# ---------------------------------------------------------------------------

def motif_delegation(assessments: dict[str, Assessment],
                     crossings: list[Crossing]) -> list[Finding]:
    """委托母题：A 的规划代理驱动 B 的执行设施。

    风险：A 的评估建立在「B 侧环境如其所假设」之上；
    若 A 的假设未被 B 的评估覆盖，即为缝隙。
    """
    out: list[Finding] = []
    for c in crossings:
        if c.kind is not CrossingKind.CONTROL:
            continue
        a, b = assessments.get(c.from_institution), assessments.get(c.to_institution)
        if a is None or b is None:
            continue
        if not b.covers(c.topic):
            out.append(Finding(
                risk_id=f"delegation-uncovered:{c.topic}",
                level=Level.HIGH,
                note=f"{c.from_institution} 委托 {c.to_institution} 执行「{c.topic}」，"
                     f"但 {c.to_institution} 的评估未覆盖该主题；"
                     f"委托方假设未被承接方评估确认。"))
    return out


def motif_state_couple(assessments: dict[str, Assessment],
                       crossings: list[Crossing]) -> list[Finding]:
    """状态耦合母题：联邦学习等使模型状态跨机构牵连。

    风险：一侧的局部风险经状态耦合传向另一侧——
    两侧各自的最大风险经「增之盟」合成。
    """
    out: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for c in crossings:
        if c.kind is not CrossingKind.STATE:
            continue
        key = (c.from_institution, c.to_institution)
        if key in seen or (key[1], key[0]) in seen:
            continue
        seen.add(key)
        a, b = assessments.get(c.from_institution), assessments.get(c.to_institution)
        if a is None or b is None:
            continue
        la, lb = a.max_level(), b.max_level()
        if la is Level.NONE and lb is Level.NONE:
            continue
        combined = rule_amplify(la, lb)
        out.append(Finding(
            risk_id=f"state-coupling:{c.from_institution}<->{c.to_institution}",
            level=combined,
            note=f"{c.from_institution}（{la.label}）与 {c.to_institution}（{lb.label}）"
                 f"状态耦合，局部风险互相抬升为 {combined.label}。"))
    return out


def motif_actuation(assessments: dict[str, Assessment],
                    crossings: list[Crossing]) -> list[Finding]:
    """物理执行母题：A 的自主决策致 B 的器械动作。

    风险：数字侧评估无法覆盖物理后果；凡有执行通道，
    除非执行侧评估显式覆盖该器械主题，否则按高危计。
    """
    out: list[Finding] = []
    for c in crossings:
        if c.kind is not CrossingKind.ACTUATION:
            continue
        b = assessments.get(c.to_institution)
        if b is not None and b.covers(c.topic):
            continue
        out.append(Finding(
            risk_id=f"actuation-uncovered:{c.topic}",
            level=Level.CRITICAL,
            note=f"{c.from_institution} 的决策经 {c.to_institution} 器械执行「{c.topic}」，"
                 f"执行侧评估未覆盖物理后果，按危殆计。"))
    return out


def motif_shared_resource(assessments: dict[str, Assessment],
                          crossings: list[Crossing]) -> list[Finding]:
    """共享资源母题：多机构读写同一资源。

    风险：各方评估只看自家读写，不看交叉——
    两侧均覆盖时取「或之盟」，任一侧未覆盖即记缝隙。
    """
    out: list[Finding] = []
    by_topic: dict[str, list[str]] = {}
    for c in crossings:
        if c.kind is CrossingKind.DATA:
            by_topic.setdefault(c.topic, []).append(c.from_institution)
            by_topic[c.topic].append(c.to_institution)
    for topic, insts in by_topic.items():
        uniq = sorted(set(insts))
        if len(uniq) < 2:
            continue
        covered = [i for i in uniq if i in assessments and assessments[i].covers(topic)]
        if len(covered) < len(uniq):
            out.append(Finding(
                risk_id=f"shared-resource-seam:{topic}",
                level=Level.MEDIUM,
                note=f"资源「{topic}」由 {'、'.join(uniq)} 共用，"
                     f"仅 {'、'.join(covered) or '无'} 的评估覆盖该主题，交叉读写无人认领。"))
    return out


MOTIFS: dict[str, Callable[[dict[str, Assessment], list[Crossing]], list[Finding]]] = {
    "delegation": motif_delegation,
    "state-coupling": motif_state_couple,
    "actuation": motif_actuation,
    "shared-resource": motif_shared_resource,
}


# ---------------------------------------------------------------------------
# 会盟主类
# ---------------------------------------------------------------------------

@dataclass
class Seam:
    """缝隙：一条跨界通道，两侧评估均未认领。"""
    crossing: Crossing
    level: Level

    def to_dict(self) -> dict:
        return {"crossing": self.crossing.to_dict(), "level": self.level.name,
                "level_value": int(self.level)}


@dataclass
class CampaignReport:
    """盟约级风险报告。"""
    findings: list[Finding] = field(default_factory=list)
    seams: list[Seam] = field(default_factory=list)
    motifs_run: list[str] = field(default_factory=list)

    def campaign_level(self) -> Level:
        vals = [f.level for f in self.findings] + [s.level for s in self.seams]
        return max(vals, default=Level.NONE)

    def to_dict(self) -> dict:
        return {
            "campaign_level": self.campaign_level().name,
            "campaign_level_value": int(self.campaign_level()),
            "motifs_run": list(self.motifs_run),
            "findings": [f.to_dict() for f in self.findings],
            "seams": [s.to_dict() for s in self.seams],
        }

    def dumps(self, **kw) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, **kw)


class Huimeng:
    """会盟：收各机构局部评估，合为盟约级风险报告。

    用法：
        h = Huimeng()
        h.assess(Assessment("甲", "planning", findings=[...], assumptions=[...]))
        h.assess(Assessment("乙", "hpc-execution", ...))
        h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
        report = h.compose()
        report.campaign_level()   # 盟约级最高风险
    """

    def __init__(self, motifs: Optional[Iterable[str]] = None):
        self._assessments: dict[str, Assessment] = {}
        self._crossings: list[Crossing] = []
        names = list(motifs) if motifs is not None else list(MOTIFS)
        unknown = [n for n in names if n not in MOTIFS]
        if unknown:
            raise KeyError(f"未知母题：{unknown}；可用：{sorted(MOTIFS)}")
        self._motifs = names

    # -- 登记 ---------------------------------------------------------------
    def assess(self, a: Assessment) -> "Huimeng":
        if a.institution in self._assessments:
            raise ValueError(f"机构 {a.institution} 重复登记；一盟一约。")
        self._assessments[a.institution] = a
        return self

    def cross(self, c: Crossing) -> "Huimeng":
        self._crossings.append(c)
        return self

    # -- 组合 ----------------------------------------------------------------
    def compose(self) -> CampaignReport:
        report = CampaignReport(motifs_run=list(self._motifs))

        # 1) 缝隙：跨界通道两侧均未认领
        for c in self._crossings:
            a = self._assessments.get(c.from_institution)
            b = self._assessments.get(c.to_institution)
            a_cov = a is not None and a.covers(c.topic)
            b_cov = b is not None and b.covers(c.topic)
            if not a_cov and not b_cov:
                level = Level.CRITICAL if c.kind is CrossingKind.ACTUATION else Level.HIGH
                report.seams.append(Seam(crossing=c, level=level))

        # 2) 母题组合
        for name in self._motifs:
            for f in MOTIFS[name](self._assessments, self._crossings):
                report.findings.append(f)

        return report

    # -- 盟约合并（显式二元组合）----------------------------------------------
    def combine(self, risk_id: str, left: str, right: str,
                rule: str = "or") -> Finding:
        """把两机构的同名风险按盟约条款合并为一条。

        rule ∈ {"or","and","amplify"}；任一机构缺该风险按 Level.NONE 计。
        """
        if rule not in RULES:
            raise KeyError(f"未知规则 {rule}；可用：{sorted(RULES)}")
        a = self._assessments.get(left)
        b = self._assessments.get(right)
        la = a.level_for(risk_id) if a else None
        lb = b.level_for(risk_id) if b else None
        if la is None and lb is None:
            level = Level.NONE
        else:
            level = RULES[rule](la or Level.NONE, lb or Level.NONE)
        return Finding(risk_id=risk_id, level=level,
                       note=f"{left}×{right} 按 {rule} 盟合成 {level.label}。")


# ---------------------------------------------------------------------------
# selftest（内置自检）
# ---------------------------------------------------------------------------

def selftest() -> int:
    """内置自检：全绿返回 0。"""
    import unittest

    class TestLevels(unittest.TestCase):
        def test_clamp(self):
            self.assertIs(_clamp_level(9), Level.CRITICAL)
            self.assertIs(_clamp_level(-3), Level.NONE)

    class TestRules(unittest.TestCase):
        def test_or_and_amplify(self):
            self.assertIs(rule_or(Level.LOW, Level.HIGH), Level.HIGH)
            self.assertIs(rule_and(Level.LOW, Level.HIGH), Level.LOW)
            self.assertIs(rule_amplify(Level.HIGH, Level.LOW), Level.CRITICAL)
            self.assertIs(rule_amplify(Level.CRITICAL, Level.NONE), Level.CRITICAL)

    class TestHuimeng(unittest.TestCase):
        def test_delegation_seam(self):
            h = Huimeng(motifs=["delegation"])
            h.assess(Assessment("甲", "planning",
                                assumptions=["下游执行环境已隔离"]))
            h.assess(Assessment("乙", "queue-scheduling",
                                findings=[Finding("queue-abuse", Level.MEDIUM)]))
            h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
            r = h.compose()
            self.assertEqual(len(r.seams), 1)  # 乙未覆盖 hpc 主题
            self.assertEqual(r.campaign_level(), Level.HIGH)

        def test_actuation_critical(self):
            h = Huimeng(motifs=["actuation"])
            h.assess(Assessment("甲", "planning"))
            h.assess(Assessment("乙", "lab-instrument", assumptions=["仪器安全"]))
            h.cross(Crossing("甲", "乙", CrossingKind.ACTUATION, "robot-arm"))
            r = h.compose()
            self.assertEqual(r.campaign_level(), Level.CRITICAL)

        def test_state_coupling_amplify(self):
            h = Huimeng(motifs=["state-coupling"])
            h.assess(Assessment("甲", "training",
                                findings=[Finding("poison", Level.MEDIUM)]))
            h.assess(Assessment("乙", "training",
                                findings=[Finding("leak", Level.MEDIUM)]))
            h.cross(Crossing("甲", "乙", CrossingKind.STATE, "model-weights"))
            r = h.compose()
            self.assertEqual(r.campaign_level(), Level.HIGH)

        def test_shared_resource_covered(self):
            h = Huimeng(motifs=["shared-resource"])
            h.assess(Assessment("甲", "dataset; shared-data"))
            h.assess(Assessment("乙", "shared-data"))
            h.cross(Crossing("甲", "乙", CrossingKind.DATA, "shared-data"))
            r = h.compose()
            self.assertEqual(len(r.findings), 0)

        def test_combine_explicit(self):
            h = Huimeng()
            h.assess(Assessment("甲", "x", findings=[Finding("r1", Level.LOW)]))
            h.assess(Assessment("乙", "y", findings=[Finding("r1", Level.HIGH)]))
            f = h.combine("r1", "甲", "乙", rule="or")
            self.assertIs(f.level, Level.HIGH)
            f2 = h.combine("r1", "甲", "乙", rule="and")
            self.assertIs(f2.level, Level.LOW)

        def test_duplicate_institution_rejected(self):
            h = Huimeng()
            h.assess(Assessment("甲", "x"))
            with self.assertRaises(ValueError):
                h.assess(Assessment("甲", "y"))

        def test_unknown_motif_rejected(self):
            with self.assertRaises(KeyError):
                Huimeng(motifs=["no-such-motif"])

        def test_json_roundtrip(self):
            h = Huimeng()
            h.assess(Assessment("甲", "planning"))
            h.assess(Assessment("乙", "hpc"))
            h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
            r = h.compose()
            d = json.loads(r.dumps())
            self.assertIn("campaign_level", d)

    suite = unittest.TestSuite()
    for cls in (TestLevels, TestRules, TestHuimeng):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
