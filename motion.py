"""Hand motion smoothing in camera space before desktop gain is applied."""
import math
import numpy as np


class Motion:
    def __init__(self):
        self.stability = .65
        self.lag_ms = 65.
        self.clear()

    def clear(self):
        self.mean = self.steady = self.output = None

    def follow(self, point, image_size, dt):
        if self.output is None:
            self.mean = self.steady = self.output = point.copy()
            return self.output

        strength = self.stability
        # Work in equivalent 720p pixels. Gain and monitor DPI must not
        # change the threshold for distinguishing tremor from hand movement.
        units = np.asarray(image_size) * (720. / image_size[1])
        if strength > 0:
            delta = point - self.mean
            distance = np.linalg.norm(delta * units)
            # Suppress fine motion; deliberate moves quickly lower the smoothing.
            knee = 5. + 10.*strength
            tau = .225*strength / (1. + (distance/knee)**3)
            self.mean = self.mean + (-math.expm1(-dt/tau))*delta

            # A moving deadband holds the last stable point. Only the part
            # outside the radius is passed on, so crossing it never jumps.
            diff = self.mean - self.steady
            length = np.linalg.norm(diff * units)
            radius = 4. * strength**1.5
            if length > radius:
                self.steady = self.steady + diff * (1. - radius/length)
        else:
            self.mean = self.steady = point.copy()

        # Exponential following with a real time constant. No queued frames,
        # no overshoot, and identical response times at different frame rates.
        alpha = -math.expm1(-1000.*dt/self.lag_ms) if self.lag_ms else 1.
        self.output = self.output + (self.steady-self.output)*alpha
        return self.output
