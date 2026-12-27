"""Negative binomial density, computed as R does (Loader's saddle point method), for an array of counts.

R's own code (nmath) is the reference: the fit follows the same path only if the density is as exact as there.
"""
import numpy as np

LN_2PI = 1.837877066409345483560659472811
S = 1 / 12, 1 / 360, 1 / 1260, 1 / 1680, 1 / 1188


def stirlerr(n):
    """log(n!) - log(sqrt(2 pi n) (n/e)^n) for n > 0"""
    n = np.asarray(n, float)
    shift = np.zeros_like(n)
    small = n < 16
    if small.any():
        m = n[small]
        add = np.zeros_like(m)
        for i in range(16):
            add += (m + i + 0.5) * np.log1p(1 / (m + i)) - 1
        shift[small] = add
        n = np.where(small, n + 16, n)
    nn = n * n
    return shift + (S[0] - (S[1] - (S[2] - (S[3] - S[4] / nn) / nn) / nn) / nn) / n


def bd0(x, m):
    """x log(x/m) + m - x, exact also for x close to m"""
    x, m = np.broadcast_arrays(np.asarray(x, float), np.asarray(m, float))
    with np.errstate(all='ignore'):
        out = x * np.log(x / m) + m - x
        near = np.abs(x - m) < 0.1 * (x + m)
        if near.any():
            a, b = x[near], m[near]
            v = (a - b) / (a + b)
            s, e, v = (a - b) * v, 2 * a * v, v * v
            for j in range(1, 1000):
                e = e * v
                new = s + e / (2 * j + 1)
                if (new == s).all():
                    break
                s = new
            out[near] = s
    return out


class Counts:
    """coverages x (whole numbers above 0) at which densities are wanted; keeps what does not depend on the model"""

    def __init__(self, x):
        self.x = np.asarray(x, float)
        self.delta = stirlerr(self.x)
        self.lgamma1 = self.delta + 0.5 * np.log(2 * np.pi * self.x) + self.x * np.log(self.x) - self.x
        self.known = {}

    def __len__(self):
        return len(self.x)


def dnbinom(x, size, mu):
    """x: Counts. Between two steps of the fit most components stay the same, so the last ones are kept"""
    key = float(size), float(mu)
    got = x.known.get(key)
    if got is None:
        if len(x.known) > 64:
            x.known.clear()
        got = x.known[key] = density(x, *key)
    return got


def density(c, size, mu):
    x = c.x
    if np.isnan(size) or np.isnan(mu) or mu < 0 or size < 0:
        return np.full(len(x), np.nan)
    with np.errstate(all='ignore'):
        if size == np.inf:  # Poisson
            if mu == 0:
                return np.zeros(len(x))
            return np.exp(-c.delta - bd0(x, mu)) / np.sqrt(2 * np.pi * x)
        if size + mu == 0:
            return np.full(len(x), np.nan)
        if size == 0 or mu == 0:
            return np.zeros(len(x))
        p, q, n = size / (size + mu), mu / (size + mu), x + size
        # binomial density of `size` successes among n, times size / n
        lc = stirlerr(n) - stirlerr(np.array([size]))[0] - c.delta - bd0(size, n * p) - bd0(x, n * q)
        out = size / n * np.exp(lc - 0.5 * (LN_2PI + np.log(size) + np.log1p(-size / n)))
        flat = x < 1e-10 * size
        if flat.any():
            lp = np.log(size / (1 + size / mu)) if size < mu else np.log(mu / (1 + mu / size))
            y = x[flat]
            out[flat] = np.exp(y * lp - mu - c.lgamma1[flat] + np.log1p(y * (y - 1) / (2 * size)))
        return out
