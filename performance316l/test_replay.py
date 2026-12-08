import unittest
import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from specific316l.models import ordinary
from .model import ranked_ridge
from .run import dataset,random_scores,ROOT


class ReplayTests(unittest.TestCase):
    def test_expected_random(self):
        assert_allclose(random_scores(np.array([3.,5.,8.]),6.),[1.,2/3,2/3])

    def test_zero_ranking_is_ridge(self):
        d=dataset("publication")
        x=d[["P","v","M","spot"]].to_numpy()
        y=d.HV.to_numpy()
        a,b=np.arange(12),np.arange(12,25)
        reference=ordinary(x[a],y[a],x[b],"Ridge",1.,"log")
        assert_allclose(reference,ranked_ridge(x[a],y[a],x[b],0.,"all",np.zeros(12)),atol=1e-5)

    def test_plate_and_recipe_isolation(self):
        d=pd.read_csv(ROOT/"data/pilagatti_table4.csv")
        self.assertEqual((len(d),d.recipe.nunique(),d.block.nunique()),(48,16,4))
        self.assertTrue(d.groupby("recipe").block.nunique().eq(1).all())
        self.assertTrue(d.groupby("recipe").size().eq(3).all())
        self.assertTrue(d.top_HV05.isna().all() and d.bottom_HV05.isna().all())

    def test_replay_regression(self):
        d=pd.read_csv(ROOT/"results/replay_summary.csv")
        a=d.query("order=='publication' and domain=='all'").set_index("model")
        self.assertEqual(a.loc["TrendGP","opportunities"],102)
        assert_allclose(a.loc["TrendGP","conditional_success"],79/102)
        assert_allclose(a.loc["Ridge","regret2"],5.29875)


if __name__=="__main__":
    unittest.main()
