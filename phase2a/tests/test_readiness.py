import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np

from phase2a.budget import track_budget, multilayer_budget
from phase2a.intake import generate, validate, SCHEMA


class DesignTests(unittest.TestCase):
    def test_track_budget_and_disjoint_holdout(self):
        summaries, points = track_budget()
        self.assertEqual(len(points),60)
        for row in summaries:
            self.assertEqual(tuple(row[k] for k in ("n_initial","additional_repeats","prospective")),(12,4,4))
            self.assertTrue(row["validation_disjoint"])
            self.assertEqual(row["quadratic_rank"],10)
            self.assertGreater(min(row[k] for k in ("matched_E","matched_M","matched_S")),0)
        normalized=lambda scheme: {(p["E"],p["M"],p["S"]) for p in points
                                   if p["design"]==scheme and p["role"]=="DEV_INITIAL"}
        self.assertEqual(normalized("maximin"),normalized("D_optimal"))

    def test_multilayer_batch_estimability_and_budget(self):
        rows=multilayer_budget()
        for row in rows:
            self.assertEqual(row["n_builds"],12)
            self.assertEqual(row["n_tensile_slots"],24)
            self.assertEqual(row["prospective_target_builds"]+row["prospective_reference_builds"],4)
            self.assertEqual(row["contrast_estimable"],row["block_design"]!="separate_unbridged")
            if row["block_design"]=="pre_freeze_reference_bridge":
                self.assertEqual(row["prefreeze_dev_reference_within_block_df"],1)
        pairs=[row["contrast_variance_per_sigma2"] for row in rows
               if row["validation_design"]=="two_by_two" and row["block_design"]=="same_block"]
        np.testing.assert_allclose(pairs,1/2+1/3)


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        generate(self.path)

    def add(self, name, **values):
        with (self.path/f"{name}.csv").open("a",newline="",encoding="utf-8") as f:
            csv.DictWriter(f,fieldnames=SCHEMA[name]).writerow(values)

    def test_empty_templates_and_prospective_reference(self):
        self.assertEqual(sum(validate(self.path).values()),0)
        with self.assertRaises(FileExistsError):
            generate(self.path)
        self.add("recipes",recipe_id="R0",role="DEV")
        self.add("builds",build_id="D0",recipe_id="R0",independence_group="ID0")
        self.add("builds",build_id="Vref",recipe_id="R0",use_role="PROSPECTIVE_BLOCK_REFERENCE",independence_group="IV")
        self.add("specimens",specimen_id="Sref",build_id="Vref")
        self.assertEqual(validate(self.path)["builds"],2)

    def test_overlapping_group_is_rejected(self):
        self.add("recipes",recipe_id="R0",role="DEV")
        self.add("recipes",recipe_id="RV",role="PROSPECTIVE")
        self.add("builds",build_id="D0",recipe_id="R0",independence_group="group")
        self.add("builds",build_id="V0",recipe_id="RV",independence_group="group")
        with self.assertRaisesRegex(ValueError,"crosses"):
            validate(self.path)

    def test_mass_feed_cannot_be_recorded_without_calibration_id(self):
        self.add("recipes",recipe_id="R0",role="DEV",feeder_rpm=3,feed_measured_g_min=6)
        with self.assertRaisesRegex(ValueError,"mass flow"):
            validate(self.path)

    def test_missing_parent_is_rejected(self):
        self.add("hardness_measurements",measurement_id="H1",build_id="unknown",hv_value=300)
        with self.assertRaisesRegex(ValueError,"unknown build_id"):
            validate(self.path)

    def test_incomplete_tensile_traceability_is_rejected(self):
        self.add("recipes",recipe_id="R0",role="DEV")
        self.add("builds",build_id="D0",recipe_id="R0",independence_group="ID0")
        self.add("specimens",specimen_id="S0",build_id="D0")
        self.add("tensile_measurements",measurement_id="M0",specimen_id="S0",qc_status="VALID")
        with self.assertRaisesRegex(ValueError,"lacks traceability"):
            validate(self.path)


if __name__=="__main__":
    unittest.main()
