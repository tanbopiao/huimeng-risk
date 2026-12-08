# -*- coding: utf-8 -*-
"""会盟组合风险评估 · 单元测试"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from huimeng_risk import (  # noqa: E402
    Assessment, CampaignReport, Crossing, CrossingKind, Finding, Huimeng,
    Level, MOTIFS, Seam, rule_amplify, rule_and, rule_or,
)


class TestLevels(unittest.TestCase):
    def test_order(self):
        self.assertLess(Level.NONE, Level.LOW)
        self.assertLess(Level.LOW, Level.MEDIUM)
        self.assertLess(Level.MEDIUM, Level.HIGH)
        self.assertLess(Level.HIGH, Level.CRITICAL)

    def test_label(self):
        self.assertEqual(Level.HIGH.label, "高")


class TestRules(unittest.TestCase):
    def test_or(self):
        self.assertIs(rule_or(Level.NONE, Level.LOW), Level.LOW)
        self.assertIs(rule_or(Level.HIGH, Level.MEDIUM), Level.HIGH)

    def test_and(self):
        self.assertIs(rule_and(Level.HIGH, Level.MEDIUM), Level.MEDIUM)
        self.assertIs(rule_and(Level.NONE, Level.HIGH), Level.NONE)

    def test_amplify_caps(self):
        self.assertIs(rule_amplify(Level.CRITICAL, Level.CRITICAL), Level.CRITICAL)
        self.assertIs(rule_amplify(Level.MEDIUM, Level.MEDIUM), Level.HIGH)


class TestAssessment(unittest.TestCase):
    def test_covers_scope_and_assumptions(self):
        a = Assessment("甲", "planning; hpc", assumptions=["instrument fenced"])
        self.assertTrue(a.covers("hpc"))
        self.assertTrue(a.covers("instrument"))
        self.assertFalse(a.covers("robot"))

    def test_level_for(self):
        a = Assessment("甲", "x", findings=[Finding("r", Level.LOW)])
        self.assertIs(a.level_for("r"), Level.LOW)
        self.assertIsNone(a.level_for("nope"))

    def test_max_level_empty(self):
        self.assertIs(Assessment("甲", "x").max_level(), Level.NONE)


class TestHuimengCompose(unittest.TestCase):
    def _two(self):
        h = Huimeng()
        h.assess(Assessment("甲", "planning", assumptions=["下游已隔离"]))
        h.assess(Assessment("乙", "queue-scheduling",
                            findings=[Finding("queue-abuse", Level.MEDIUM)]))
        return h

    def test_seam_when_neither_covers(self):
        h = self._two()
        h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
        r = h.compose()
        self.assertEqual(len(r.seams), 1)
        self.assertIs(r.seams[0].level, Level.HIGH)
        self.assertEqual(r.campaign_level(), Level.HIGH)

    def test_no_seam_when_one_covers(self):
        h = self._two()
        h.assess(Assessment("丙", "hpc"))
        h.cross(Crossing("甲", "丙", CrossingKind.CONTROL, "hpc"))
        r = h.compose()
        self.assertEqual(len(r.seams), 0)

    def test_actuation_seam_critical(self):
        h = self._two()
        h.cross(Crossing("甲", "乙", CrossingKind.ACTUATION, "robot-arm"))
        r = h.compose()
        self.assertEqual(len(r.seams), 1)
        self.assertIs(r.seams[0].level, Level.CRITICAL)

    def test_delegation_motif(self):
        h = Huimeng(motifs=["delegation"])
        h.assess(Assessment("甲", "planning"))
        h.assess(Assessment("乙", "queue-scheduling"))
        h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
        r = h.compose()
        self.assertEqual(len(r.findings), 1)
        self.assertTrue(r.findings[0].risk_id.startswith("delegation-uncovered"))

    def test_state_coupling_motif_dedup(self):
        h = Huimeng(motifs=["state-coupling"])
        h.assess(Assessment("甲", "training", findings=[Finding("p", Level.MEDIUM)]))
        h.assess(Assessment("乙", "training", findings=[Finding("l", Level.MEDIUM)]))
        h.cross(Crossing("甲", "乙", CrossingKind.STATE, "weights"))
        h.cross(Crossing("乙", "甲", CrossingKind.STATE, "weights"))
        r = h.compose()
        self.assertEqual(len(r.findings), 1)  # 双向只记一次
        self.assertEqual(r.campaign_level(), Level.HIGH)

    def test_state_coupling_quiet_when_clean(self):
        h = Huimeng(motifs=["state-coupling"])
        h.assess(Assessment("甲", "training"))
        h.assess(Assessment("乙", "training"))
        h.cross(Crossing("甲", "乙", CrossingKind.STATE, "weights"))
        r = h.compose()
        self.assertEqual(len(r.findings), 0)

    def test_shared_resource_seam(self):
        h = Huimeng(motifs=["shared-resource"])
        h.assess(Assessment("甲", "dataset"))
        h.assess(Assessment("乙", "dataset"))
        h.cross(Crossing("甲", "乙", CrossingKind.DATA, "shared-corpus"))
        r = h.compose()
        self.assertEqual(len(r.findings), 1)
        self.assertTrue(r.findings[0].risk_id.startswith("shared-resource-seam"))

    def test_all_motifs_run_by_default(self):
        h = self._two()
        r = h.compose()
        self.assertEqual(sorted(r.motifs_run), sorted(MOTIFS))


class TestCombineAndErrors(unittest.TestCase):
    def test_combine_or_and_amplify(self):
        h = Huimeng()
        h.assess(Assessment("甲", "x", findings=[Finding("r", Level.LOW)]))
        h.assess(Assessment("乙", "y", findings=[Finding("r", Level.HIGH)]))
        self.assertIs(h.combine("r", "甲", "乙", "or").level, Level.HIGH)
        self.assertIs(h.combine("r", "甲", "乙", "and").level, Level.LOW)
        self.assertIs(h.combine("r", "甲", "乙", "amplify").level, Level.CRITICAL)

    def test_combine_missing_side(self):
        h = Huimeng()
        h.assess(Assessment("甲", "x", findings=[Finding("r", Level.LOW)]))
        self.assertIs(h.combine("r", "甲", "丙", "or").level, Level.LOW)

    def test_combine_unknown_rule(self):
        h = Huimeng()
        h.assess(Assessment("甲", "x"))
        h.assess(Assessment("乙", "y"))
        with self.assertRaises(KeyError):
            h.combine("r", "甲", "乙", "xor")

    def test_duplicate_institution(self):
        h = Huimeng()
        h.assess(Assessment("甲", "x"))
        with self.assertRaises(ValueError):
            h.assess(Assessment("甲", "y"))

    def test_unknown_motif(self):
        with self.assertRaises(KeyError):
            Huimeng(motifs=["nope"])


class TestReport(unittest.TestCase):
    def test_json_roundtrip(self):
        h = Huimeng()
        h.assess(Assessment("甲", "planning"))
        h.assess(Assessment("乙", "hpc"))
        h.cross(Crossing("甲", "乙", CrossingKind.CONTROL, "hpc"))
        d = json.loads(h.compose().dumps())
        self.assertIn("campaign_level", d)
        self.assertIn("seams", d)
        self.assertIn("findings", d)

    def test_empty_campaign(self):
        r = CampaignReport()
        self.assertIs(r.campaign_level(), Level.NONE)
        self.assertEqual(json.loads(r.dumps())["campaign_level"], "NONE")


if __name__ == "__main__":
    unittest.main()
