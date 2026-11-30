"""Web Audio's AudioParam automation, as Chrome computes it, rendered to a sample array.

Only what Paperwing's exporter uses: setValueAtTime, linearRampToValueAtTime, cancelScheduledValues and reading
`.value` at the current time. Events are kept sorted by time; an event of the same type at the same time replaces the
old one (Chromium's AudioParamTimeline::InsertEvent), otherwise it goes after the events already at that time.

Because cancelScheduledValues changes the curve only from its time onward, the curve is rendered incrementally:
`advance(t)` fixes every sample before t with the events as they stand, and later edits only affect what follows.
"""
from __future__ import annotations

import math

import numpy as np

SET, RAMP = "set", "ramp"


class AudioParam:
    def __init__(self, default: float, sample_rate: int, total_samples: int):
        self.default = float(default)
        self.sr = sample_rate
        self.events: list[tuple[float, str, float]] = []
        self.out = np.full(total_samples, self.default, dtype=np.float32)
        self.done = 0  # samples [0, done) are final

    # ------------------------------------------------------------------ scheduling

    def _insert(self, t: float, kind: str, v: float):
        for i, (et, ek, _) in enumerate(self.events):
            if et == t and ek == kind:
                self.events[i] = (t, kind, float(v))
                return
        i = len(self.events)
        while i > 0 and self.events[i - 1][0] > t:
            i -= 1
        self.events.insert(i, (t, kind, float(v)))

    def set_value_at_time(self, v: float, t: float):
        self._insert(t, SET, v)

    def linear_ramp_to_value_at_time(self, v: float, t: float):
        self._insert(t, RAMP, v)

    def cancel_scheduled_values(self, t: float):
        self.events = [e for e in self.events if e[0] < t]

    # ------------------------------------------------------------------ evaluation

    def _eval(self, ts: np.ndarray) -> np.ndarray:
        vals = np.full(ts.shape, self.default, dtype=np.float64)
        ev = self.events
        for j, (t0, _, v0) in enumerate(ev):
            if j + 1 < len(ev):
                t1, k1, v1 = ev[j + 1]
            else:
                t1, k1, v1 = math.inf, SET, v0
            m = (ts >= t0) & (ts < t1)
            if not m.any():
                continue
            if k1 == RAMP and t1 > t0:
                vals[m] = v0 + (v1 - v0) * (ts[m] - t0) / (t1 - t0)
            else:
                vals[m] = v0
        return vals

    def value_at(self, t: float) -> float:
        return float(self._eval(np.array([t]))[0])

    @property
    def value(self) -> float:  # the `.value` getter at the time of the last advance()
        return self.value_at(self.done / self.sr)

    def advance(self, t: float):
        end = min(len(self.out), max(self.done, int(math.floor(t * self.sr))))
        if end > self.done:
            ts = np.arange(self.done, end, dtype=np.float64) / self.sr
            self.out[self.done:end] = self._eval(ts)
            self.done = end

    def finish(self) -> np.ndarray:
        self.advance(len(self.out) / self.sr + 1)
        return self.out
