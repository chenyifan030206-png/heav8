import unittest
import numpy as np
from scipy.linalg import cholesky
from phase1f2.structured_inference.covariance_reference import condition
from phase1f3.hyperparameter_quadrature import Node
from .models import Model,physical_directions
from .contracts import Query,Context,QueryEvidence
from .synthetic import task

class Tests(unittest.TestCase):
    def setUp(self):
        self.x,self.y,*_=task(25,"positive")
        self.node=Node("P0",1.,1.,.15,1.5)
        self.config=dict(nodes=[self.node],direction=physical_directions()[2],joint_t=True,rhos=[.6])
        sel=self.x.recipe<4
        self.h=Context(self.x.take(sel),self.y[sel])
        self.q=self.x.take((self.x.recipe>=8)&(self.x.response>=2))
        self.m=Model().fit(self.h,"POST_BUILD",self.config)

    def test_append_and_permute(self):
        idx=np.array([4,1,0,13])
        a=self.m.predict_observation(self.q.take(idx))
        b=self.m.predict_observation(self.q).marginal(idx)
        np.testing.assert_allclose(a.m,b.m,atol=1e-12)
        np.testing.assert_allclose(a.c,b.c,atol=1e-12)

    def test_raw_margins_and_joint_psd(self):
        x=self.x
        for r in (-.6,.6):
            a=self.m._kernel(x,x,self.node,r,(0,2))
            b=self.m._kernel(x,x,self.node,0,(0,2))
            q=x.response<2
            np.testing.assert_array_equal(a[np.ix_(q,q)],b[np.ix_(q,q)])
            np.testing.assert_array_equal(a[np.ix_(~q,~q)],b[np.ix_(~q,~q)])
            self.assertAlmostEqual(b[2,3],.2)
            self.assertGreaterEqual(np.linalg.eigvalsh(a).min(),-1e-10)

    def test_two_conditioning_paths(self):
        h=self.h.query;q=self.q
        a=self.m._kernel(h,h,self.node,.6,(0,2))+np.eye(len(h.x))*.15**2
        b=self.m._kernel(q,h,self.node,.6,(0,2));c=self.m._kernel(q,q,self.node,.6,(0,2))
        yy=(self.h.y-self.m.mu[h.response])/self.m.sd[h.response]
        low=h.response<2;tt=~low
        full=condition(yy,np.zeros(len(yy)),np.zeros(len(q.x)),a,b,c)
        cc=np.block([[a[np.ix_(tt,tt)],b[:,tt].T],[b[:,tt],c]])
        cross=np.r_[a[np.ix_(tt,low)],b[:,low]]
        mm,vv=condition(yy[low],np.zeros(low.sum()),np.zeros(len(cc)),a[np.ix_(low,low)],cross,cc)
        mid=tt.sum()
        second=condition(yy[tt],mm[:mid],mm[mid:],vv[:mid,:mid],vv[mid:,:mid],vv[mid:,mid:])
        np.testing.assert_allclose(full[0],second[0],atol=1e-8)
        np.testing.assert_allclose(full[1],second[1],atol=1e-8)
        log=self.m.diagnose()["conditional_log_evidence"][0]
        from phase1f2.structured_inference.likelihood import logpdf
        self.assertAlmostEqual(log,logpdf(yy[tt],mm[:mid],vv[:mid,:mid]),places=10)

    def test_no_qt_keeps_t_internal(self):
        z=Model().fit(self.h,"POST_BUILD",dict(self.config,rhos=[0.]))
        t=self.h.query.response>=2
        alt=Model().fit(Context(self.h.query.take(t),self.h.y[t]),"POST_BUILD",dict(self.config,rhos=[0.]))
        p=z.predict_observation(self.q);q=alt.predict_observation(self.q)
        np.testing.assert_allclose(p.m,q.m,atol=1e-10)
        np.testing.assert_allclose(p.c,q.c,atol=1e-10)

    def test_evidence_mask_and_empty(self):
        aux=(self.x.recipe>=8)&(self.x.response<2)
        h=Context(self.x.take(aux),self.y[aux])
        ev=QueryEvidence(h,np.full(aux.sum(),"POST_BUILD"),np.zeros(aux.sum(),bool))
        a=self.m.predict_observation(self.q,ev);b=self.m.predict_observation(self.q)
        np.testing.assert_array_equal(a.m,b.m)
        training_query=self.h.query.take(slice(0,3))
        with self.assertRaises(ValueError):self.m.predict_observation(training_query)
        empty=self.h.query.take(slice(0,0))
        z=Model().fit(Context(empty,np.array([])),"PRE_PROCESS",self.config)
        self.assertTrue(np.isfinite(z.predict_observation(self.q).mean()).all())

    def test_contrast_drdt_and_sampling(self):
        q=self.q.take(slice(0,6));d=np.array([[-1,0,0,1,0,0]])
        p=self.m.predict_latent(q);v=self.m.contrast_posterior(q,d)
        np.testing.assert_allclose(v.c[0],d@p.c[0]@d.T)
        _,o=self.m.posterior(q)
        np.testing.assert_allclose(d@(o.c[0]-p.c[0])@d.T,d@np.diag((self.m.sd[q.response]*.15)**2)@d.T)
        z=self.m.sample_joint(q,6000)
        self.assertLess(np.max(abs(z.mean(0)-o.mean())),.05)

    def test_y_only_missing_and_query_has_no_label(self):
        self.assertFalse(hasattr(self.q,"y"))
        y=self.h.y.copy();y[3]=np.nan
        m=Model().fit(Context(self.h.query,y),"PRE_PROCESS",self.config)
        self.assertEqual(len(m.h.x),len(y)-1)
