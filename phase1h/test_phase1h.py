import unittest
import numpy as np
from numpy.testing import assert_allclose
from scipy.special import ndtr
from phase1f2.structured_inference.covariance_reference import condition
from .model import Posterior, Trend, logged, physical
from .evaluate import exact_pairs, tasks
from .design import replay_one, score_policy


class TrendTests(unittest.TestCase):
    def setUp(self):
        self.x=np.array([[0.,0.],[.7,.2],[-.4,.8],[.2,-.6]])
        self.y=np.array([1.,2.,.5,1.4])
        self.fit=Trend().fit(self.x,self.y,"synthetic","physical_anchored",anchor=self.x[0])

    def test_query_batch_order_duplicates_and_psd(self):
        q=np.array([[.1,.2],[1.,2.],[.1,.2]])
        post=self.fit.posterior(q)
        m,c=post.moments()
        assert_allclose(self.fit.posterior(q[[2,1,0]]).moments()[1],c,atol=1e-12)
        assert_allclose(self.fit.posterior(q[:1]).moments()[0],m[:1])
        assert_allclose(self.fit.posterior(q[:1]).moments()[1],c[:1,:1],atol=1e-12)
        self.assertGreater(np.linalg.eigvalsh(c).min(),-1e-10)
        self.assertTrue(np.all(np.linalg.eigvalsh(post.covariances)>=-1e-10))

    def test_reference_anchoring_and_zero_residual(self):
        z=self.fit.z
        for node in self.fit.nodes:
            assert_allclose(self.fit.residual(np.zeros_like(z[:1]),z,node),0,atol=1e-13)
        fit=Trend().fit(self.x,self.y,"synthetic","physical_linear")
        for n in fit.nodes:
            assert_allclose(fit.kernel(fit.z,fit.z,n),1+n.trend**2*fit.z@fit.z.T)

    def test_difference_covariance_reference_solver(self):
        q=self.fit.coordinates(np.array([[0.,0.],[.4,-.2]]))
        latent=self.fit.predict_coordinates(q)
        future=self.fit.predict_coordinates(q,True)
        op=np.array([[-1.,1.]])
        for i,n in enumerate(self.fit.nodes):
            x=self.fit.z
            obs=self.fit.kernel(x,x,n)+n.noise**2*np.eye(len(x))
            y=(self.y-self.fit.y_center)/self.fit.y_scale
            m,c=condition(y,np.zeros(len(x)),np.zeros(2),obs,self.fit.kernel(q,x,n),self.fit.kernel(q,q,n))
            assert_allclose(latent.means[i],self.fit.y_center+self.fit.y_scale*m,atol=1e-8)
            assert_allclose(latent.covariances[i],self.fit.y_scale**2*c,atol=1e-8)
            assert_allclose((future.linear(op).covariances-latent.linear(op).covariances)[i,0,0],
                            2*(n.noise*self.fit.y_scale)**2,atol=1e-12)
        parts,V=self.fit.direction_components(*q)
        p,pc=latent.linear(op).moments()
        assert_allclose([parts.sum(),V.sum()],[p[0],pc[0,0]],atol=1e-12)

    def test_mixture_between_component_variance_and_crps(self):
        p=Posterior(np.ones(2)/2,np.array([[0.],[2.]]),np.array([[[1.]],[[1.]]]))
        m,c=p.moments()
        assert_allclose(m,1)
        assert_allclose(c,2)
        single=Posterior(np.ones(1),np.zeros((1,1)),np.ones((1,1,1)))
        _,crps,lo,hi=single.marginal_scores(np.zeros(1))
        assert_allclose(crps,(np.sqrt(2)-1)/np.sqrt(np.pi))
        assert_allclose(ndtr(hi)-ndtr(lo),.9,atol=1e-9)

    def test_empty_context_and_correlated_noise(self):
        blank=Trend().fit(np.empty((0,2)),[], "synthetic","physical_anchored",anchor=self.x[0])
        m,c=blank.posterior(self.x[0:1]).moments()
        assert_allclose([m[0],c[0,0]],[0,1])
        x=np.repeat(self.x[:1],4,axis=0)
        err=np.full((4,4),.04)
        independent=Trend().fit(x,self.y,"synthetic","physical_linear",noise_cov=np.diag(np.diag(err)))
        shared=Trend().fit(x,self.y,"synthetic","physical_linear",noise_cov=err)
        self.assertGreater(shared.posterior(x[:1]).moments()[1][0,0],
                           independent.posterior(x[:1]).moments()[1][0,0])
        q=self.fit.posterior(self.x[:2],observation=True,future_cov=np.ones((2,2)))
        bare=self.fit.posterior(self.x[:2],observation=True)
        assert_allclose(q.linear(np.array([[-1,1]])).moments()[1],
                        bare.linear(np.array([[-1,1]])).moments()[1])

    def test_coordinate_roundtrip_and_exact_pair(self):
        raw=np.array([[100.,2.,1.,4.,1.,0.,0.],[200.,4.,1.,8.,1.,0.,0.]])
        log=logged(raw,"AIMEN")
        z=physical(log,"AIMEN")
        self.assertEqual(list(exact_pairs(raw,"AIMEN"))[0][2],"S")
        z[:,0]+=z[:,1]
        z[:,3]+=z[:,1]
        assert_allclose(z,log,atol=1e-13)


class IsolationTests(unittest.TestCase):
    def test_split_nesting_and_heldout_label_permutations(self):
        x=np.arange(60.).reshape(30,2)+1
        y=np.sin(x[:,0])
        previous={}
        for kind,seed,fold,shot,a,b in tasks(len(y)):
            self.assertFalse(set(a)&set(b))
            if kind=="curve":
                if seed in previous:
                    pa,pb=previous[seed]
                    assert_allclose(pa,a[:len(pa)])
                    assert_allclose(pb,b)
                previous[seed]=a,b
            swapped=y.copy()
            swapped[b]=y[b][::-1]
            p=Trend().fit(x[a],y[a],"LuoTi_round","contrast_anchored").posterior(x[b])
            q=Trend().fit(x[a],swapped[a],"LuoTi_round","contrast_anchored").posterior(x[b])
            assert_allclose(p.means,q.means)
            assert_allclose(p.covariances,q.covariances)

    def test_replay_hidden_label_firewall(self):
        rng=np.random.default_rng(30)
        x=rng.uniform(1,2,(25,2))
        y=rng.normal(size=(25,2))
        result,trace=replay_one(x,y,y,"test","LuoTi_round",42,np.nan)
        test=np.array(result[0]["test_groups"].split(";"),int)
        altered=y.copy()
        altered[test]=altered[test][::-1]+30
        _,again=replay_one(x,altered,altered,"test","LuoTi_round",42,np.nan)
        self.assertEqual([(r["policy"],r["recipe"]) for r in trace],
                         [(r["policy"],r["recipe"]) for r in again])
        self.assertTrue(set(map(str,test)).isdisjoint(r["recipe"] for r in trace))


if __name__=="__main__":
    unittest.main()
