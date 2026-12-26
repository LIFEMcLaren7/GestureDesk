"""Short-lived continuity of previously verified hands, kept only in memory."""
import numpy as np

PALM = [0, 5, 9, 13, 17]


def center(face):
    return face[:2]+face[2:4]/2


def size(p):
    return max(np.linalg.norm(p[0]-p[9]),np.linalg.norm(p[5]-p[17]),1.)


def overlaps(p,face):
    # Include a margin for the borders of a partially detected face.
    delta = np.abs(p-center(face))
    return np.any((delta <= face[2:4]*.68).all(axis=1))


class Continuity:
    LIMIT = 5.0
    GAP = .30

    def __init__(self):
        self.reset()

    def reset(self):
        self.face = None
        self.last = None
        self.tracks = {}
        self.velocity = {}
        self.verified = {}
        self.inferred = set()

    def near(self,f):
        delta = np.linalg.norm((center(f)-center(self.face))/self.face[2:4])
        scale = f[2:4]/self.face[2:4]
        return delta < .68 and np.all((scale > .55) & (scale < 1.75))

    def can_follow(self,now,rows,names,owner):
        if not self.tracks or now-self.last > self.GAP:
            return False
        if owner is not None:
            return self.near(rows[owner][0])
        # Never transfer control to a detected different identity.
        if len(rows)>1 or any(n is not None for n in names):
            return False
        return not rows or self.near(rows[0][0])

    def match(self,points,now):
        # Compare the shape and motion of wrist and knuckles, not moving tips.
        costs = {}
        for side,old in self.tracks.items():
            radius = size(old)
            prediction = old[PALM]+self.velocity[side]*min(now-self.last,.10)
            for j,p in enumerate(points):
                if not .63 < size(p)/radius < 1.55:
                    continue
                offset = p[PALM]-prediction
                travel = np.linalg.norm(offset.mean(axis=0))/radius
                shape = np.linalg.norm(offset-offset.mean(axis=0),axis=1).mean()/radius
                if travel <= .85 and shape < .34:
                    costs[side,j] = travel+shape
        result = {}
        for (side,j),cost in costs.items():
            if any(other < cost+.22 for (s,k),other in costs.items()
                   if (side==s) != (j==k)):
                continue
            result[side] = points[j]
        return result

    def update(self,now,face,bound,points,follow):
        result = dict(bound)
        self.inferred.clear()
        if follow:
            matched = self.match(points,now)
            for side,p in matched.items():
                age = now-self.verified[side]
                if side in bound or age>self.LIMIT:
                    continue
                if any(np.linalg.norm(q[0]-p[0]) < .35*size(p) for q in bound.values()):
                    continue
                # Allow short detector flicker. Longer gaps require a hand
                # over the remembered face, never just a stale face location.
                if age>.25 and not overlaps(p,self.face):
                    continue
                result[side] = p
                self.inferred.add(side)
        if not result:
            self.reset()
            return {}
        velocities = {}
        for side,p in result.items():
            v = np.zeros(2)
            if follow and side in self.tracks:
                d = (p[PALM]-self.tracks[side][PALM]).mean(axis=0)
                v = .55*d/max(now-self.last,.015)+.45*self.velocity[side]
            velocities[side] = v
        self.verified = {s:now if s in bound else self.verified[s] for s in result}
        self.last = now
        self.velocity = velocities
        self.tracks = result.copy()
        if face is not None:
            self.face = face[:4].copy()
        return result
