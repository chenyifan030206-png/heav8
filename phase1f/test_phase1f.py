import unittest

import numpy as np
import torch

from .gaussian import episode, posterior
from .model import GaussianPFN
from .process_prior.energy_mass import line_budgets
from .process_prior.latent_material_state import HELD_OUT, TRAIN_FAMILIES
from .process_prior.mechanical_response import decode, encode
from .process_prior.observation import visible
from .process_prior.task_sampler import sample
from .process_prior.thermal_memory import memory
from .run import config


class Tests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(2)
        self.model = GaussianPFN(config()).eval()
        self.x,self.y,self.obs,self.q,self.label,_,_ = episode(8,3,72)

    def test_scalar_conjugacy(self):
        x = y = q = torch.ones(1,1,1)
        m,v = posterior(x,y.squeeze(-1),q,1,torch.ones(1))
        torch.testing.assert_close(m,torch.tensor([[0.5]]))
        torch.testing.assert_close(v,torch.tensor([[1.5]]))

    def test_context_permutation_invariance(self):
        order = torch.arange(7,-1,-1)
        a = self.model(self.x,self.y,self.obs,self.q)
        b = self.model(self.x[:,order],self.y[:,order],self.obs[:,order],self.q)
        torch.testing.assert_close(a,b,atol=1e-6,rtol=1e-6)

    def test_unobserved_labels_do_not_change_predictions(self):
        self.obs[:,2:4] = False
        y = self.y.clone()
        y[:,2:4] = float("nan")
        a = self.model(self.x,self.y,self.obs,self.q)
        b = self.model(self.x,y,self.obs,self.q)
        for u,v in zip(a,b):
            self.assertTrue(torch.equal(u,v))

    def test_query_labels_and_other_queries_isolated(self):
        def predict(label, q):
            self.assertEqual(label.shape, q.shape[:2])
            return self.model(self.x,self.y,self.obs,q)
        q = self.q.clone()
        q[:,1:] += 3
        a = predict(self.label,self.q)
        b = predict(self.label.flip(1),q)
        for u,v in zip(a,b):
            torch.testing.assert_close(u[:,0],v[:,0],atol=1e-7,rtol=0)

    def test_mechanical_constraints_roundtrip(self):
        z=encode(650,1020,26,True)
        np.testing.assert_allclose(decode(z),[650,1020,26])
        self.assertTrue(np.isnan(encode(1020,1020,0,True)[1:]).all())
        self.assertTrue(np.isnan(encode(100,200,10,False)[1]))

    def test_nominal_budget_and_decay(self):
        self.assertEqual(tuple(line_budgets(4,2,2,.25,.5)),(2,.5,1,.5))
        np.testing.assert_allclose(memory([1,0],[0,1],1),[1,1/np.e])
        with self.assertRaises(ValueError):
            line_budgets(1,1,1,1.2,.5)

    def test_family_holdout_and_visibility(self):
        self.assertFalse(set(HELD_OUT)&set(TRAIN_FAMILIES))
        records=sample(1,"stress")["observations"]
        query=records[4]
        for key in ("pre","post_track","post_build"):
            selected=visible(key,records,query,set())
            self.assertTrue(all(r.observed_mask and r.build_id==query.build_id
                                and r.measurement_type in ("geometry","state_proxy") for r in selected))
            if key=="pre":
                self.assertEqual(selected,())
