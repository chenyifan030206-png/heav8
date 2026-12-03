import unittest
import numpy as np
from .model import Model,correlation
from .simulation import generate
from .hyperparameter_quadrature import nodes
from .diagnostics import qr_predict
from .prior_ensemble import Basis
from .sharing_guard import guarded

class Tests(unittest.TestCase):
    def setUp(self):
        self.b,_=generate(17,"strict")
        self.train=self.b.take(self.b.recipe<8)
        self.q=self.b.take((self.b.recipe==8)&(self.b.response>=2))
        self.cfg={"nodes":nodes(("P0","P1")),"sharing":"signed"}

    def test_query_labels_do_not_enter_inference(self):
        a=Model().fit(self.train,"PRE_PROCESS",self.cfg)
        one=a.predict(self.q,"PRE_PROCESS");self.q.y[:]=1e5
        two=a.predict(self.q,"PRE_PROCESS")
        np.testing.assert_array_equal(one.m,two.m)

    def test_query_recipe_and_missing_filtered(self):
        b=self.b.take(self.b.recipe<=8)
        a=Model().fit(b,"PRE_PROCESS",self.cfg)
        self.assertTrue(np.all(a._allow(self.q,"PRE_PROCESS").recipe<8))
        # A caller cannot fetch POST data through a PRE-fitted model.
        with self.assertRaises(ValueError):a.predict(self.q,"POST_TRACK")

    def test_conditional_visibility(self):
        b=self.b.take(self.b.recipe<=8)
        fit=Model().fit(b,"POST_TRACK",self.cfg)
        x=fit._allow(self.q,"POST_TRACK")
        self.assertEqual(x.response[x.recipe==8].tolist(),[0])
        old=fit.predict(self.q,"POST_TRACK").mean()
        b.y[(b.recipe==8)&(b.response>0)]+=100
        new=Model().fit(b,"POST_TRACK",self.cfg).predict(self.q,"POST_TRACK").mean()
        np.testing.assert_array_equal(old,new)

    def test_psd_margins_and_exact_independent(self):
        x=self.train
        idx=x.response[:,None]==x.response[None,:]
        for lab in ("zero","fixed","f2neg","strength","elongation","signed","rank2","shrink"):
            c=correlation(x,lab);self.assertTrue(np.all(c[idx]==1))
            self.assertGreaterEqual(np.linalg.eigvalsh(c).min(),-1e-10)
        c=correlation(x,"zero")
        np.testing.assert_array_equal(c,idx)
        other=Model().fit(x.take(x.response==2),"PRE_PROCESS",dict(self.cfg,sharing="zero"))
        model=Model().fit(x,"PRE_PROCESS",dict(self.cfg,sharing="zero",nodes=self.cfg["nodes"][:1]))
        other.cfg["nodes"]=other.cfg["nodes"][:1]
        # All responses share identical complete historical coordinates in this fixture.
        q=self.q.take(self.q.response==2)
        np.testing.assert_allclose(model.predict(q,"PRE_PROCESS").mean(),other.predict(q,"PRE_PROCESS").mean(),atol=1e-12)

    def test_qr_reference(self):
        a=np.array([[1.,1.],[2.,2.],[3.,3.]]);q=np.eye(2)
        args=(a,np.array([1.,2.,2.]),q,np.zeros(2),np.eye(2),np.eye(3)*.15)
        x=qr_predict(*args);y=qr_predict(*args,method="svd")
        np.testing.assert_allclose(x[0],y[0],atol=1e-12)
        np.testing.assert_allclose(x[1],y[1],atol=1e-12)

    def test_basis_permutation(self):
        x=self.train.raw[::5]
        a=Basis(x,"P2").features(x)
        b=Basis(x[:,::-1],"P2").features(x[:,::-1])
        np.testing.assert_allclose(a@a.T,b@b.T,atol=1e-12)

    def test_fallback(self):
        w,why=guarded(np.zeros((4,3)),0)
        np.testing.assert_array_equal(w,[1,0,0])
        w,why=guarded(np.tile([0,1,-.5],(4,1)),1)
        self.assertGreaterEqual(w[0],.5)
