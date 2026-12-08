import unittest
import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from .extract import ROOT, SHA
from .run import splits
from .models import features, state_predict


class Contracts(unittest.TestCase):
    def test_tables(self):
        a=pd.read_csv(ROOT/"data/ye_track.csv")
        b=pd.read_csv(ROOT/"data/ye_bulk.csv")
        s=pd.read_csv(ROOT/"data/s02_track.csv")
        self.assertEqual(a.table.value_counts().to_dict(),{"A.3":15,"B.1":25})
        self.assertEqual((len(b),b.recipe.nunique()),(25,25))
        self.assertEqual((len(s),s.recipe.nunique()),(29,25))
        self.assertEqual(set(a.pdf_sha256)|set(b.pdf_sha256),{SHA})
        self.assertEqual(set(a.page),{439})
        self.assertEqual(set(b.page),{440})

    def test_folds(self):
        d=pd.read_csv(ROOT/"data/ye_track.csv")
        x=d[["P","v","M"]].to_numpy()
        for kind,_,_,a,b in splits(d,x):
            self.assertFalse(set(d.recipe.iloc[a])&set(d.recipe.iloc[b]))
            if kind=="feed":
                self.assertFalse(set(x[a,2])&set(x[b,2]))

    def test_ratios(self):
        x=np.array([[500.,5.,.2,600.,100.]])
        assert_allclose(features(x,"ems"),[[100,.04,5.]])
        assert_allclose(features(x,"specific"),[[100,.04,2500.]])
        assert_allclose(features(x,"planned")[0,-2:], [100/(.6*.1),.04/(.6*.1)])

    def test_state_query_only(self):
        d=pd.read_csv(ROOT/"data/ye_bulk.csv")
        x=d[["P","v","M","h","t"]].to_numpy()
        y=d.YS.to_numpy().copy()
        den=d.density.to_numpy().copy()
        args=("SoftState",1.,42)
        original=state_predict(x[:20],y[:20],x[20:],den[:20],*args)
        den[20:]=0
        y[20:]=-15
        assert_allclose(original,state_predict(x[:20],y[:20],x[20:],den[:20],*args))


if __name__=="__main__":
    unittest.main()
