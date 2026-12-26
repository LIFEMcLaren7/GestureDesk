import unittest
from unittest.mock import Mock
import numpy as np
from pointer import Pointer,anchor

class MappingTest(unittest.TestCase):
    def setUp(self):
        self.move=Mock()
        self.click=Mock()
        self.button=Mock(return_value=True)
        self.p=Pointer(self.move,self.click,self.button)
        self.now=0.
        self.span=np.array([.4,.43])

    def feed(self,xy,n=1):
        for _ in range(n):
            self.now+=1/30
            pts=None if xy is None else np.tile(np.array(xy)*[1280,720],(21,1))
            self.p.update(pts,np.array([1280,720]),(2880,1800),self.span,self.now)

    def test_pinch(self):
        p=np.ones((21,2))
        p[[4,8,12]]*=80
        np.testing.assert_allclose(anchor(p),1)

    def pinch_frames(self,closed,count,gap=12,offset=0):
        for _ in range(count):
            self.now+=.04
            pts=np.tile([640.,360.],(21,1))
            pts[0,1]+=100
            pts[4,0]+=gap if closed else 75
            if closed:pts[:,0]+=14+offset
            self.p.update(pts,np.array([1280,720]),(2880,1800),self.span,self.now)

    def begin_drag(self):
        self.p.enable()
        self.pinch_frames(False,7)
        start=self.p.sent.copy()
        self.pinch_frames(True,8)
        self.assertFalse(self.p.held)
        self.pinch_frames(True,7)
        self.assertTrue(self.p.held)
        np.testing.assert_array_equal(start,self.p.sent)
        return start

    def test_drag_and_release(self):
        start=self.begin_drag()
        self.pinch_frames(True,18,offset=40)
        end=self.p.sent.copy()
        self.assertGreater(end[0],start[0]+100)
        self.pinch_frames(True,1,gap=19,offset=70)
        self.assertTrue(self.p.held)
        self.pinch_frames(True,1,gap=19,offset=70)
        self.assertFalse(self.p.held)
        np.testing.assert_array_equal(end,self.p.sent)
        self.pinch_frames(False,13)
        self.assertEqual([c.args[0] for c in self.button.call_args_list],[True,False])
        self.click.assert_not_called()

    def test_drag_interruptions(self):
        for interrupt in [self.p.pause,lambda:self.feed(None),
                          lambda:self.p.calibrate(self.span), self.p.reset]:
            self.begin_drag()
            interrupt()
            self.p.pause()
            self.assertFalse(self.p.held)
            self.assertEqual([c.args[0] for c in self.button.call_args_list],[True,False])
            self.button.reset_mock()

    def test_drag_denied(self):
        self.button.return_value=False
        self.p.enable()
        self.pinch_frames(False,7)
        self.pinch_frames(True,18)
        self.pinch_frames(False,14)
        self.assertFalse(self.p.held)
        self.button.assert_called_once()
        self.click.assert_not_called()

    def test_taps(self):
        self.p.enable()
        self.pinch_frames(False,6)
        for n in (1,2):
            for _ in range(n):
                self.pinch_frames(True,3)
                self.pinch_frames(False,3)
            self.pinch_frames(False,12)
        self.button.assert_not_called()
        self.assertEqual([call.args[0] for call in self.click.call_args_list],['left','right'])
        for call in self.click.call_args_list:
            np.testing.assert_array_equal(call.args[1],self.move.call_args_list[0].args)

    def test_cancel(self):
        for reason in ['pause','missing','hold','calibrate']:
            self.p.enable()
            self.pinch_frames(False,6)
            self.pinch_frames(True,20 if reason=='hold' else 3)
            self.pinch_frames(False,2)
            if reason=='pause':self.p.pause()
            if reason=='missing':self.feed(None)
            if reason=='calibrate':
                self.p.calibrate(self.span)
                self.assertTrue(self.p.active)
            self.pinch_frames(False,14)
            self.click.assert_not_called()

    def test_ray(self):
        self.p.ray_mode=True
        self.p.enable()
        pts=np.tile([640.,360.],(21,1))
        pts[0,1]+=90
        pts[4,0]+=95
        def frame(shoulder=(620,520)):
            self.now+=.04
            return self.p.update(pts,np.array([1280,720]),(2880,1800),self.span,self.now,shoulder=shoulder)
        self.assertIsNone(frame(None))
        for _ in range(5):center=frame()
        np.testing.assert_array_equal(center,[1440,900])
        pts[8,0]+=20
        np.testing.assert_array_equal(frame(),center)
        pts[[5,9,13,17],0]+=45
        for _ in range(25):aim=frame()
        self.assertGreater(aim[0],center[0]+180)
        for _ in range(20):still=frame(None)
        np.testing.assert_allclose(aim,still,atol=1)
        self.assertTrue(self.p.calibrate(self.span))
        np.testing.assert_array_equal(frame(),center)
        for _ in range(20):frame((700,520))
        self.assertLess(frame((700,520))[0],center[0]-50)

    def test_joystick(self):
        self.p.joystick=True
        cursor=np.array([500,400])
        self.p.position=lambda:cursor
        self.move.side_effect=lambda x,y:cursor.__setitem__(slice(None),(x,y))
        self.p.enable()
        self.feed([.5,.5],6)
        self.feed([.51,.5],8)
        np.testing.assert_array_equal(cursor,[500,400])
        self.feed([.56,.5],10)
        middle=cursor.copy()
        self.assertGreater(middle[0],500)
        self.feed([.56,.5],8)
        self.assertGreater(cursor[0],middle[0])
        stopped=cursor.copy()
        self.feed([.5,.5],12)
        np.testing.assert_array_equal(cursor,stopped)
        self.feed([.38,.5],20)
        self.assertEqual(cursor[0],0)

    def test_bounds(self):
        self.feed([.5,.5],5)
        self.assertFalse(self.move.called)
        self.assertTrue(self.p.calibrate(self.span))
        self.assertTrue(self.p.enable())
        self.feed([.5,.5])
        self.move.assert_called_with(1440,900)
        self.feed([0,0],3)
        self.move.assert_called_with(0,0)
        self.feed([1,1],3)
        self.move.assert_called_with(2879,1799)
        self.p.reset('Left')
        self.move.reset_mock()
        self.feed([.5,.5],6)
        self.assertFalse(self.move.called)

    def test_quick_taps(self):
        self.p.enable()
        self.pinch_frames(False,8)
        for taps in [1,2]:
            for _ in range(taps):
                self.pinch_frames(True,1,gap=33)
                self.pinch_frames(False,2)
            self.pinch_frames(False,12)
        self.assertEqual([c.args[0] for c in self.click.call_args_list],['left','right'])

    def test_sensitivity(self):
        self.p.enable()
        for count in [1,2]:
            self.pinch_frames(False,6)
            self.pinch_frames(True,count,gap=39)
            self.pinch_frames(False,12)
            self.assertEqual(self.click.call_count,count-1)
        self.p.pinch.set_sensitivity(.5)
        self.pinch_frames(False,6)
        self.pinch_frames(True,2,gap=47)
        self.pinch_frames(False,12)
        self.assertEqual(self.click.call_count,2)

    def test_small_strokes(self):
        # 100px palm. The fingertips never open past 14px, even between taps.
        self.p.enable()
        self.pinch_frames(True,8,14)
        for n in (1,2):
            for _ in range(n):
                for gap in (12,9,7,9,11,13,14):
                    self.pinch_frames(True,1,gap)
            self.pinch_frames(True,12,14)
        self.assertEqual([c.args[0] for c in self.click.call_args_list],['left','right'])

    def test_minor_rebound_after_full_press(self):
        self.p.enable()
        self.pinch_frames(False,7)
        self.pinch_frames(True,3,5)
        self.pinch_frames(True,14,9)
        self.click.assert_called_once()
        self.assertEqual(self.click.call_args.args[0],'left')

    def test_tiny_motion_setting_and_rest(self):
        self.p.enable()
        self.pinch_frames(True,8,10)
        for gap in [9,10,8,9,11,10]*5:
            self.pinch_frames(True,1,gap)
        self.pinch_frames(True,2,7)
        self.pinch_frames(True,15,10)
        self.click.assert_not_called()
        self.p.pinch.set_sensitivity(.52)
        self.pinch_frames(True,5,10)
        self.pinch_frames(True,2,7)
        self.pinch_frames(True,12,10)
        self.click.assert_called_once()

    def test_occlusion_during_tap(self):
        self.p.enable()
        self.pinch_frames(False,6)
        self.pinch_frames(True,3)
        self.pinch_frames(False,2)
        self.feed(None,90)
        self.pinch_frames(True,6)
        self.pinch_frames(False,15)
        self.assertTrue(self.p.active)
        self.click.assert_not_called()

    def test_lost(self):
        self.feed([.6,.55],3)
        self.p.enable()
        self.feed(None,5)
        self.feed([.6,.55],2)
        self.assertFalse(self.move.called)
        self.feed([.6,.55])
        self.assertTrue(self.move.called)
        self.move.reset_mock()
        self.feed(None,90)
        self.assertTrue(self.p.active)
        self.feed([.7,.6],2)
        self.move.assert_not_called()
        self.feed([.7,.6])
        self.move.assert_called_once()
        self.p.pause()
        self.move.reset_mock()
        self.feed(None,90)
        self.feed([.7,.6],8)
        self.move.assert_not_called()

if __name__=='__main__':unittest.main()
