import unittest
import numpy as np
from phase1f4.contracts import Query,Context
from phase1f3.posterior_mixture import Mixture
from phase1f2.structured_inference.covariance_reference import condition
from .information import information,moments
from .oracle import make_task
from .tensile import corr_candidates,decode

class Checks(unittest.TestCase):
    def test_psd_and_noise_monotonicity(self):
        cov=np.array([[1,.3,.6],[.3,1,.4],[.6,.4,1.]])
        n=np.array([.15,.15,.15]);i=np.array([0]);h=np.array([1]);q=np.array([2])
        x=information(cov,n,i,h,q)
        n[2]=3
        z=information(cov,n,i,h,q)
        self.assertGreater(x[4][0,0],z[4][0,0])
        self.assertGreaterEqual(np.linalg.eigvalsh(x[4]).min(),0)
        self.assertAlmostEqual(x[0][0,0]-x[3][0,0],x[4][0,0])

    def test_independent_and_joint_equivalence(self):
        a=np.diag([1.,2.,3.,4.])
        x=information(a,np.ones(4)*.2,np.array([0,3]),np.array([1]),np.array([2]))
        np.testing.assert_array_equal(x[4],np.zeros((2,2)))
        self.assertTrue(np.allclose(x[0],x[3]))
        rng=np.random.default_rng(7);z=rng.normal(size=(4,4));a=z@z.T
        n=np.ones(4)*.15;idx=np.array([1,2]);target=np.array([0,3])
        info=information(a,n,target,np.array([1]),np.array([2]))
        c=a+np.diag(n*n)
        v=condition(np.zeros(2),np.zeros(2),np.zeros(2),c[np.ix_(idx,idx)],c[np.ix_(target,idx)],c[np.ix_(target,target)])[1]
        np.testing.assert_allclose(info[3],v,atol=1e-12)

    def test_prior_with_fixed_weights_includes_between(self):
        p=Mixture([.5,.5],[[-3],[3]],[[[2]],[[2]]])
        _,a,b,c=moments(p)
        np.testing.assert_allclose([a[0,0],b[0,0],c[0,0]],[2,9,11])

    def test_query_has_no_oracle_metadata(self):
        q=Query(np.ones((1,3)),np.array([1]),np.array([2]))
        self.assertEqual(set(q.__dataclass_fields__),{"x","recipe","response"})
        self.assertFalse(hasattr(q,"y"))

    def test_exact_replay_noise_and_duplicated_mechanism(self):
        q,y,k,s,d,p,r,_=make_task(52954,"high_noise","frozen")
        self.assertTrue(np.all(s==.4))
        a=make_task(734,"positive","frozen")
        b=make_task(734,"strength_only","frozen")
        np.testing.assert_array_equal(a[1],b[1])
        self.assertTrue(np.all(np.linalg.eigvalsh(k) >= -1e-10))

    def test_tensile_definition(self):
        for label in ("T0","T1","T2","T3"):
            for mat in corr_candidates(label,np.arange(15.).reshape(5,3))[0]:
                self.assertGreater(np.linalg.eigvalsh(mat).min(),0)
        x=decode(np.array([[6.,0.,2.]]),3)
        self.assertLess(x[0,0,0],x[0,0,1])
