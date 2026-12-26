"""Approximate a wrist ray using 2D pose and fixed virtual depth priors."""
import numpy as np


class WristRay:
    def __init__(self):
        self.shoulder = None
        self.last = None
        self.origin = None
        self.direction = None

    def intersect(self, points, shoulder, image_size, now):
        # Camera coordinates have already been mirrored. Smooth the shoulder
        # separately so body-pose noise doesn't tug the cursor. Reuse it only
        # while identity.py / Continuity still supplies this same hand.
        if shoulder is not None:
            sample = np.asarray(shoulder, dtype=float) / image_size
            if self.shoulder is None:
                self.shoulder = sample
            else:
                dt = min(.1,max(.001,now-self.last))
                self.shoulder += (1-np.exp(-dt/.28))*(sample-self.shoulder)
        self.last = now
        if self.shoulder is None:
            return None
        wrist = points[0]/image_size
        knuckles = np.average(points[[5,9,13,17]],axis=0,weights=[2,4,2,1])/image_size
        # Virtual camera-aligned plane z=1. Depth and direction are estimated,
        # not measured. Thumb/index tip motion does not steer the ray.
        self.origin = np.r_[wrist,0.]
        aim = .35*(wrist-self.shoulder) + .95*(knuckles-wrist)
        self.direction = np.r_[aim,1.]
        self.direction /= np.linalg.norm(self.direction)
        return (self.origin + self.direction/self.direction[2])[:2]
