import unittest
import numpy as np
from motion import Motion

class MotionTests(unittest.TestCase):
    def test_high_gain_tremor_and_fine_adjustment(self):
        size=np.array([1280,720])
        rng=np.random.default_rng(92)
        for rate in [15,30]:
            t=np.arange(rate*8)/rate
            noise=np.stack([2.8*np.cos(2*np.pi*6*t),2.8*np.sin(2*np.pi*6*t)],axis=1)+rng.normal(0,1.,(len(t),2))
            motion=Motion()
            out=np.array([motion.follow(row/size,size,1/rate) for row in noise])
            px=out[rate:]*[2880,1800]*1.8/[.4,.43]
            rms=np.mean(np.sum((px-px.mean(0))**2,axis=1))**.5
            self.assertLess(rms,5)
            for step in range(rate):
                after=motion.follow(np.array([8.,0])/size,size,1/rate)
            self.assertGreater(after[0]*size[0],5)
            self.assertLessEqual(after[0]*size[0],8)

    def test_lag_is_independent_of_frame_rate(self):
        for fps in (15,30,60):
            m=Motion()
            m.stability=0
            m.lag_ms=200
            m.follow(np.zeros(2),[1280,720],1/fps)
            for _ in range(fps//5):
                pos=m.follow(np.ones(2),[1280,720],1/fps)
            np.testing.assert_allclose(pos,1-np.exp(-1))
            m.lag_ms=0
            np.testing.assert_allclose(m.follow(np.ones(2),[1280,720],1/fps),1)

if __name__=='__main__': unittest.main()
