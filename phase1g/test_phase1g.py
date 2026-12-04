import unittest
import numpy as np
import pandas as pd
from .analysis import fold,grouped

class Isolation(unittest.TestCase):
    def test_group_aggregation_only_one_row_per_recipe(self):
        d=pd.DataFrame(dict(group=["A","A","B"],power=[3,3,5],UTS=[4,6,10],HV=[50,60,70]))
        a=grouped(d,["power"],["UTS","HV"])
        self.assertEqual(len(a),2)
        self.assertEqual(a.loc[a.group.eq("A"),"UTS"].item(),5)

    def test_hidden_aux_does_not_change_pre_process(self):
        x=np.arange(18.).reshape(9,2);y=np.sin(x[:,0]);q=x[:,1]**.65
        tr=np.arange(6);te=np.arange(6,9)
        p,_=fold("Ridge",x,y,q,tr,te,None,42)
        q[te]+=200;y[te]+=1000
        r,_=fold("Ridge",x,y,q,tr,te,None,42)
        for k in ("B0_PRE_PROCESS","B2_PRE_PROCESS"):
            np.testing.assert_array_equal(p[k],r[k])
        self.assertFalse(np.array_equal(p["B1_POST_BUILD"],r["B1_POST_BUILD"]))

    def test_test_targets_never_used(self):
        x=np.arange(18.).reshape(9,2);y=np.sin(x[:,0]);q=np.cos(x[:,0])
        a,_=fold("Ridge",x,y,q,np.arange(6),np.arange(6,9),None,17)
        y[6:]=999
        b,_=fold("Ridge",x,y,q,np.arange(6),np.arange(6,9),None,17)
        for k in a:np.testing.assert_array_equal(a[k],b[k])
