"""Windows mouse events and thumb/index tap recognition."""
import ctypes as ct
from ctypes import wintypes as wt
import numpy as np

user32 = ct.WinDLL("user32", use_last_error=True)


class MouseInput(ct.Structure):
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('data', wt.DWORD),
                ('flags', wt.DWORD), ('time', wt.DWORD), ('extra', ct.c_size_t)]


class Input(ct.Structure):
    _fields_ = [('type', wt.DWORD), ('mouse', MouseInput)]


def cursor_position():
    pos = wt.POINT()
    if not user32.GetCursorPos(ct.byref(pos)):
        raise ct.WinError(ct.get_last_error())
    return pos.x, pos.y


def drag_button(pressed, position):
    # Only start a drag at the original target. Always allow button-up.
    if pressed and (cursor_position() != tuple(position) or
                    any(user32.GetAsyncKeyState(k) & 0x8000 for k in (1,2,27))):
        return False
    event = Input(0, MouseInput(flags=2 if pressed else 4))
    if user32.SendInput(1, ct.byref(event), ct.sizeof(Input)) != 1:
        raise OSError("Drag input rejected")
    return True


def click(button, position):
    # Never send a delayed tap to a new target after manual mouse movement.
    if cursor_position() != tuple(position) or user32.GetAsyncKeyState(27) & 0x8000:
        return False
    if any(user32.GetAsyncKeyState(key) & 0x8000 for key in (1, 2)):
        return False
    down, up = {'left': (2, 4), 'right': (8, 16)}[button]
    events = (Input * 2)(Input(0, MouseInput(flags=down)),Input(0, MouseInput(flags=up)))
    sent = user32.SendInput(2, events, ct.sizeof(Input))
    if sent != 2:
        if sent == 1:
            user32.SendInput(1, ct.byref(events[1]), ct.sizeof(Input))
        raise OSError("SendInput failed")
    return True


class Pinch:
    # Distances are measured relative to the hand, independent of camera scale.
    DOUBLE = .38
    HOLD = .40

    def __init__(self):
        self.set_sensitivity(.40)

    def set_sensitivity(self, value):
        self.close = float(np.clip(value, .26, .52))
        # Moving the slider right reduces BOTH strokes needed for a tap.
        self.stroke = float(np.interp(self.close, [.26,.40,.52], [.105,.05,.025]))
        self.rebound = self.stroke * .8
        self.reset()

    def reset(self):
        self.dragging = False
        self.opening = False
        self.peak = None
        self.bottom = None
        self.released_at = None
        self.down = None
        self.deadline = None
        self.lock = None
        self.last = None
        self.ratio = None
        self.confirmed = False

    def step(self, points, now, cursor):
        if self.last is not None and now-self.last > .30:
            self.reset()
        elapsed = 0 if self.last is None else now-self.last
        self.last = now
        length = max(np.linalg.norm(points[0]-points[9]), np.linalg.norm(points[5]-points[17]))
        if length < 15 or cursor is None or not np.isfinite(points).all():
            self.reset()
            return None
        gap = self.ratio = float(np.linalg.norm(points[4]-points[8])/length)
        if self.dragging:
            # A single noisy frame must not drop the object. Freeze the
            # pointer on the first open frame so release cannot move it.
            if gap >= self.bottom + self.rebound - 1e-6:
                if self.opening or gap > self.close + .1:
                    self.reset()
                    self.peak = gap
                    self.released_at = now
                    return 'drop'
                self.opening = True
            else:
                self.opening = False
                self.bottom = .85*self.bottom + .15*gap
            return None
        if self.down is not None:
            if self.deadline is not None and now-self.down > .70:
                self.reset()
                return None
            self.bottom = min(self.bottom, gap)
            # A small rebound from the closest observed position completes the tap.
            if gap-self.bottom + 1e-6 < self.rebound:
                if gap <= self.close + .045:
                    self.confirmed = True
                if self.confirmed and self.deadline is None and now-self.down >= self.HOLD:
                    self.dragging = True
                    self.lock = None
                    self.down = None
                    self.bottom = gap
                    return 'drag'
                return None
            self.down = None
            self.peak = gap
            if not self.confirmed:
                if self.deadline is None:
                    self.lock = None
                return None
            if self.deadline is not None:
                self.reset()
                self.peak = gap
                self.released_at = now
                return 'right'
            self.released_at = now
            self.deadline = now+self.DOUBLE
            return None

        if self.deadline is not None and now >= self.deadline:
            self.reset()
            self.peak = gap
            return 'left'

        # Track the local resting gap. Slow posture drift should not build up
        # into a click. A first observation alone can never press a button.
        if self.peak is None:
            self.peak = gap
            return None
        if self.released_at is not None and now-self.released_at < .065:
            self.peak = max(self.peak,gap)
            return None
        travel = self.peak-gap
        if gap <= self.close and travel + 1e-6 >= self.stroke:
            self.down = now
            self.bottom = gap
            self.confirmed = gap <= self.close - .05 and travel >= self.stroke
            if self.lock is None:
                self.lock = cursor.copy()
        else:
            self.peak = max(gap, self.peak - elapsed * self.stroke * .85)
        return None
