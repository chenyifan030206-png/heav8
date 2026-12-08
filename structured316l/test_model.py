import unittest
import numpy as np
from .model import coordinate,predict


class ResponseTests(unittest.TestCase):
    def test_ems_round_trip(self):
        x=np.array([[300.,4.,.2,4.],[600.,10.,.5,6.]])
        z=coordinate(x,"ems")
        recovered=np.exp(np.c_[z[:,0]+z[:,2],z[:,2],z[:,1]+z[:,2],z[:,3]])
        np.testing.assert_allclose(recovered,x)

    def test_near_constant_square_and_batch_equivalence(self):
        x=np.array([[100.,2.,1.],[120.,3.,1.],[140.,2.,2.],[163.,5.,2.]])
        y=np.array([3.,4.,2.,5.])
        q=np.array([[142.,3.,3.],[120.,2.,1.]])
        opt=("log",(1.,1.,1.),0.,1.,False)
        p,sd,edf,terms=predict(x,y,q,*opt)
        self.assertLess(max(abs(p)),100)
        self.assertLess(terms,10)
        self.assertTrue(np.all(sd>0))
        self.assertGreater(edf,0)
        single=predict(x,y,q[:1],*opt)
        np.testing.assert_allclose(single[0],p[:1])
        np.testing.assert_allclose(single[1],sd[:1])


if __name__=="__main__":
    unittest.main()
