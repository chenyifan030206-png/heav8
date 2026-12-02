import unittest
import numpy as np
from heav8_phase1c.design import basis, design, screen
from heav8_phase1c.__main__ import supported, summary


class DiagnosticTests(unittest.TestCase):
    def test_normalized_design_contract(self):
        left, right = design().values()
        np.testing.assert_equal(left[1],right[1])
        for x,v in (left,right):
            self.assertEqual(len(set(map(tuple,x))),12)
            self.assertEqual(len(set(map(tuple,v))),4)
            self.assertFalse(set(map(tuple,x)) & set(map(tuple,v)))
            self.assertTrue(np.array_equal(x[0],[0,0,0]))
            self.assertAlmostEqual(x[1,0]-x[1,1],x[2,0]-x[2,1])
            self.assertAlmostEqual(x[3,2]-x[3,1],x[4,2]-x[4,1])
            self.assertEqual(basis(x).shape,(12,10))

    def test_screen_defers_outside_and_omits_holdout(self):
        rows=[dict(id="A",support="OUTSIDE",width=1.5),dict(id="B",support="IN_DOMAIN",width=1.4)]
        self.assertEqual(screen(rows,{"width":(1.,2.)},{"B"}),[
            dict(id="A",status="DEFER",formation_status="UNVERIFIED")])
        with self.assertRaises(ValueError):
            screen(rows,{"hardness":(1.,2.)})

    def test_support_uses_training_only(self):
        distance,out=supported(np.array([[0.,0.],[1.,1.]]),np.array([[.5,.5],[2.,1.]]))
        self.assertTrue(np.isfinite(distance).all())
        self.assertEqual(out.tolist(),[False,True])

    def test_nonfinite_r2_for_constant_target(self):
        result=summary([1.,1.],[1.,2.],["A","B"],[0.,1.])
        self.assertTrue(np.isnan(result["R2"]))
        self.assertEqual(result["MAE"],0.5)


if __name__=="__main__":
    unittest.main()
