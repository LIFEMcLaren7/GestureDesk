"""Absolute palm-to-primary-display mapping. Pinch actions stay at the pre-pinch location."""
import ctypes as ct
from gestures import Pinch, click, drag_button, cursor_position
from motion import Motion
from ray import WristRay
import threading
import time
import numpy as np

user32 = ct.WinDLL('user32', use_last_error=True)


def anchor(points):
    # Middle MCP dominates. Other knuckles and the wrist damp local jitter.
    return .50 * points[9] + .15 * (points[5] + points[13]) + .10 * (points[17] + points[0])


def move_cursor(x, y):
    if not user32.SetCursorPos(x, y):
        raise ct.WinError(ct.get_last_error())


class Pointer:
    DEAD_ZONE = .16

    def __init__(self, move=move_cursor, send_click=click, button=drag_button, position=cursor_position):
        self.position = position
        self.joystick = False
        self.ray_mode = False
        self.button = button
        self.held = False
        self.motion = Motion()
        self.pinch = Pinch()
        self.send_click = send_click
        self.move = move
        self.active = False
        self.reset()

    def reset(self, side='Right'):
        self.pause()
        self.motion.clear()
        self.side = side
        self.neutral_set = False
        self.ray = WristRay()
        self.center = np.array([.63 if side == 'Right' else .37, .58])
        self.point = None
        self.filtered = None
        self.last_seen = None
        self.hits = 0

    def cancel_gesture(self):
        if self.held:
            self.button(False, self.sent)
            self.held = False
        self.pinch.reset()

    def pause(self):
        self.cancel_gesture()
        self.action = None
        self.active = False
        self.sent = None

    def enable(self):
        self.active = True
        self.last_seen = None
        self.cancel_gesture()
        self.sent = None
        return True

    def calibrate(self, span):
        self.cancel_gesture()
        self.sent = None
        if self.point is None or self.hits < 3:
            return False
        self.center = self.point.copy() if self.joystick or self.ray_mode else np.clip(self.filtered, span/2, 1-span/2)
        self.neutral_set = True
        self.motion.clear()
        return True

    def velocity_target(self, image_size, extent, span, dt):
        actual = np.asarray(self.position(),dtype=float)
        if self.sent is None or np.linalg.norm(actual-self.sent)>3:
            self.pos = np.clip(actual,0,extent)
            if not self.neutral_set:
                self.center = self.point.copy()
                self.neutral_set = True
            self.sent = self.pos.round().astype(int)
            return self.sent
        radius = image_size[1]*span[1]*.5
        stick = (self.filtered-self.center)*image_size/radius
        dist = np.linalg.norm(stick)
        # Stop immediately on physical return to center, even with long lag.
        raw = (self.point-self.center)*image_size/radius
        if np.linalg.norm(raw) <= self.DEAD_ZONE or np.dot(raw,stick) < 0:
            self.motion.mean = self.motion.steady = self.motion.output = self.point.copy()
            self.filtered = self.motion.output
        elif dist > self.DEAD_ZONE:
            travel = min(1.,(dist-self.DEAD_ZONE)/(1.-self.DEAD_ZONE))
            speed = (.06*travel + .94*travel**2) * max(extent)
            self.pos = np.clip(self.pos + stick/dist*speed*min(dt,.10),0,extent)
        return np.rint(self.pos).astype(int)

    def update(self, points, image_size, screen, span, now, raw=None, shoulder=None):
        self.action = None
        # A missing hand suspends output, not the user's F8 selection.
        missing = points is None or not np.isfinite(points).all()
        if self.ray_mode and not missing:
            aim = self.ray.intersect(points, shoulder, image_size, now)
            missing = aim is None or not np.isfinite(aim).all()
        if missing or (self.last_seen is not None and now - self.last_seen > .30):
            self.cancel_gesture()
            self.motion.clear()
            self.point = self.filtered = self.sent = self.last_seen = None
            self.hits = 0
            if missing:
                return None
        self.point = aim if self.ray_mode else anchor(points) / image_size
        if self.last_seen is None:
            self.motion.clear()
        dt = max(.001, now-self.last_seen) if self.last_seen is not None else .001
        self.hits += 1
        self.last_seen = now
        if self.ray_mode and not self.neutral_set:
            self.center = self.point.copy()
            if self.hits >= 3:
                self.neutral_set = True
                self.motion.clear()
        controlling = self.active and self.hits >= 3
        if controlling:
            # Freeze the entire motion filter on pinch, including its history.
            # Keep evaluating finger separation on every raw frame.
            sample = points if raw is None else raw
            event = self.pinch.step(sample, now, self.sent)
            if event == 'drag':
                if self.button(True, self.sent):
                    self.held = True
                    # Start relative to the pre-pinch target even if the
                    # palm shifted while the fingers came together.
                    self.drag_offset = 0 if self.joystick else self.filtered - self.point
                else:
                    self.pinch.reset()
                    self.action = 'cancel'
                return self.sent
            if self.held and not self.pinch.dragging:
                self.cancel_gesture()
                self.action = 'drop'
                return self.sent
            if self.held and self.pinch.opening:
                return self.sent
            if self.pinch.lock is not None or event:
                locked = self.filtered if self.joystick else self.center + span * (self.sent / (np.array(screen)-1) - .5)
                self.motion.mean = self.motion.steady = self.motion.output = locked
                self.filtered = locked
                if event:
                    self.action = event if self.send_click(event, self.sent) else 'cancel'
                return self.sent
        destination = self.point + self.drag_offset if self.held else self.point
        self.filtered = self.motion.follow(destination, image_size, dt)
        extent = np.array(screen) - 1
        if self.joystick:
            target = self.velocity_target(image_size,extent,span,dt) if controlling else np.array(self.position())
        else:
            target = np.rint(np.clip((self.filtered-self.center)/span + .5, 0, 1)*extent).astype(int)
        if controlling:
            if self.sent is None or np.linalg.norm(target - self.sent) >= 1 + self.motion.stability or (
                    np.any((target == 0) | (target == extent)) and np.any(target != self.sent)):
                self.move(int(target[0]), int(target[1]))
                self.sent = target
        return target


class EscapeGuard:
    """Check Esc even while the foreground loop is busy with inference."""
    def __init__(self):
        self.armed = threading.Event()
        self.stop = threading.Event()
        self.closed = threading.Event()
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while not self.closed.is_set():
            if self.armed.wait(.1):
                if user32.GetAsyncKeyState(0x1B) & 0x8000:
                    self.stop.set()
                time.sleep(.01)
