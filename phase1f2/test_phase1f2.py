import unittest
import numpy as np
from .observations import Build, Edge, Measurement, visible
from .prior import paired,simulate,basis
from .structured import covariance,noise_matrix,predict
from .structured_inference import gaussian_update, covariance_reference
from .structured_inference.joint_prediction import mixture,mechanical_draws
from .synthetic import mixture_calibration


class Tests(unittest.TestCase):
    def test_mask_nonfinite_and_empty(self):
        x=np.ones((2,1));mu=np.array([2.]);prior=np.array([[3.]])
        for solver in (gaussian_update,covariance_reference):
            a,c=solver.predict(x,[np.nan,1],x,mu,prior,np.eye(2),[False,False])
            np.testing.assert_allclose(a,[2,2]);np.testing.assert_allclose(c,np.ones((2,2))*3)
            a,_=solver.predict(x,[np.nan,1],x,mu,prior,np.eye(2),[False,True])
            np.testing.assert_allclose(a,[1.25,1.25])

    def test_correlated_noise(self):
        k=np.arange(12.).reshape(6,2)/3
        r=noise_matrix(np.repeat(.2,6),[0,0,0,1,1,2],.4)
        args=(k,np.arange(6.),k,[1,1],np.eye(2),r,[True]*6)
        for x,y in zip(gaussian_update.predict(*args),covariance_reference.predict(*args)):
            np.testing.assert_allclose(x,y,atol=1e-10)
        self.assertGreater(r[0,1],r[0,3])

    def test_shared_psd_and_equal_low_marginal(self):
        x=np.arange(27.).reshape(9,3)/9
        base=x@x.T; tasks=np.arange(9)
        for factors in (0,1,2):
            low=[]
            for m in ("independent","positive","negative","changing"):
                k=covariance(base,tasks,x[:,0],m,factors)
                self.assertGreaterEqual(np.linalg.eigvalsh(k).min(),-1e-10)
                low.append(k[:6,:6])
            np.testing.assert_array_equal(low[0],low[-1])

    def test_zero_tensile_no_evidence_update(self):
        prior=np.array([.7,.1,.1,.1])
        out=predict(np.eye(9),np.arange(9),np.zeros(9),np.eye(9)*.2,np.ones(6),6,6,prior=prior)
        np.testing.assert_allclose(out[4],prior)

    def test_joint_and_mixture_variance(self):
        mean,var=mixture([.5,.5],[[0],[4]],[[[1]],[[1]]])
        np.testing.assert_allclose(mean,[2]);np.testing.assert_allclose(var,[[5]])
        d=mechanical_draws(np.random.default_rng(7),[1],[[6.8,0,2.8]],[np.eye(3)*.1],200)
        self.assertTrue(np.all((d[:,0]<d[:,1])&(d[:,2]>0)))
        score=mixture_calibration(np.array([0.]),np.array([1.]),np.array([[0.]]),np.array([[1.]]))
        self.assertAlmostEqual(score["mixture_width90"],3.2897072,6)

    def test_observation_entity_links_and_holdout(self):
        tr=Build("s","r","t","track",(1,))
        bu=Build("s","r","b","multilayer",(2,))
        sib=Build("s","r","c","multilayer",(2,))
        p=lambda ent,typ,mask=True:Measurement(ent,"","p"+ent.entity+typ,typ,999.,mask,"local")
        rows=[p(tr,"track_hv"),p(tr,"area_dilution",False),p(sib,"build_hv"),p(bu,"defects"),p(bu,"UTS")]
        self.assertEqual(visible(rows,bu,{("s","r")},[],"PRE_PROCESS"),[])
        self.assertEqual(visible(rows,bu,set(),[Edge(tr,bu,"mapped")],"POST_TRACK"),[rows[0]])
        self.assertEqual(visible(rows,bu,set(),[Edge(tr,bu,"mapped")],"POST_BUILD"),[rows[0],rows[3]])
        self.assertEqual(visible(rows,bu,set(),[],"POST_BUILD"),[rows[3]])

    def test_generator_pair_and_dimensions(self):
        a,b=paired(17)
        np.testing.assert_allclose(a[:2],b[:2])
        self.assertNotEqual(a[2],b[2])
        raw,y,mask,*_=simulate(19,"unseen_family")
        self.assertEqual(y.shape,mask.shape)
        for kind in ("generic","process"):
            for d in (8,16,32):
                self.assertEqual(basis(raw,kind,d).shape,(len(raw),d))


    def test_tensile_label_definitions_and_units(self):
        from .measurement import physical, transformed_tensile
        value, status=transformed_tensile(550,np.nan,10,True)
        self.assertEqual(status,"missing_YS_or_UTS")
        self.assertTrue(np.isnan(value[1]))
        self.assertAlmostEqual(value[2],np.log(10))
        z=physical(np.zeros((2,9)))
        self.assertTrue(np.all((0<z[:,1:3])&(z[:,1:3]<1)))
        self.assertTrue(np.all(z[:,7]<z[:,6]))
