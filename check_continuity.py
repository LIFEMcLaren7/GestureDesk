import unittest
import numpy as np
from continuity import Continuity

class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.m=Continuity()
        self.f=np.array([250.,200.,180.,190.])
        self.p=np.tile([310.,290.],(21,1))
        self.p[0]+=[0,85]
        self.p[5]+=[-30,0]
        self.p[17]+=[35,0]
        self.m.update(0,self.f,{'Right':self.p},[self.p],False)

    def step(self,t,points,rows=(),names=(),owner=None):
        follow=self.m.can_follow(t,rows,names,owner)
        return self.m.update(t,None,{},points,follow)

    def test_face_hidden(self):
        for n in range(1,51):
            p=self.p+[n,0]
            self.assertIs(self.step(n/10,[p])['Right'],p)
        self.assertFalse(self.step(5.1,[self.p]))
        self.assertFalse(self.step(5.2,[self.p]))

    def test_unknown_nearby_then_recognized(self):
        rows=[(self.f,None)]
        self.assertTrue(self.step(.1,[self.p],rows,[None]))
        self.assertTrue(self.m.can_follow(.2,rows,['me'],0))
        self.assertFalse(self.step(.3,[self.p],rows,['other']))

    def test_ambiguity(self):
        self.assertFalse(self.step(.1,[self.p,self.p+[6,0]]))

    def test_teleport(self):
        self.assertFalse(self.step(.1,[self.p+[250,0]]))

    def test_gap(self):
        self.assertFalse(self.step(.4,[self.p]))

    def test_lost_hand(self):
        self.assertFalse(self.step(.1,[]))
        self.assertFalse(self.step(.2,[self.p]))

    def test_far_from_face(self):
        p=self.p+[400,0]
        self.m.update(0,self.f,{'Right':p},[p],False)
        self.assertTrue(self.step(.1,[p]))
        self.assertFalse(self.step(.31,[p]))

if __name__=='__main__':unittest.main()
