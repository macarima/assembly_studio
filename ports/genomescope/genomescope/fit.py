"""GenomeScope 2.1.0 (Ranallo-Benavidez, Jaron, Schatz 2020) without R: genome size, heterozygosity and repeats
from a k-mer histogram. Follows genomescope.R, nls_peak.R, score_model.R, eval_model.R, estimate_genome_peak.R and
the numbers of report_results.R, with the default values of the advanced options (transform_exp 1, topology 0).
"""
import math

import numpy as np

from . import models
from .dist import Counts
from .minpack import Singular, lmdif, standard_errors

ROUNDS = 4
START_SHIFT = 5
TYPICAL_ERROR = 15
SCORE_CLOSE = 0.20
RATES = {1: 0, 2: 1, 3: 2, 4: 4, 5: 6, 6: 10}  # number of heterozygosity rates for each ploidy
FORMS = {1: ('a',), 2: ('aa', 'ab'), 3: ('aaa', 'aab', 'abc'), 4: ('aaaa', 'aaab', 'aabb', 'aabc', 'abcd'),
         5: ('aaaaa', 'aaaab', 'aaabb', 'aaabc', 'aabbc', 'aabcd', 'abcde'),
         6: ('aaaaaa', 'aaaaab', 'aaaabb', 'aaabbb', 'aaaabc', 'aaabbc', 'aabbcc', 'aaabcd', 'aabbcd', 'aabcde', 'abcdef')}


class Fit:
    """one model that fits; parameters d, rates..., kmercov, bias, length"""

    def __init__(self, p, k, params, errors, deviance, iterations, points):
        self.p, self.k, self.params, self.errors, self.deviance = p, k, params, errors, deviance
        self.iterations, self.points = iterations, points
        self.d, self.rates = params[0], params[1:-3]
        self.kcov, self.bias, self.length = params[-3:]
        self.het = sum(self.rates)
        self.names = ['d'] + [f'r{i + 1}' for i in range(len(self.rates))] + ['kmercov', 'bias', 'length']

    def low_high(self, i, top=math.inf):
        """two standard errors around parameter i"""
        v, e = self.params[i], self.errors[i]
        return max(0.0, v - 2 * e), min(top, v + 2 * e)

    @property
    def kcov_range(self):
        return self.low_high(-3)

    @property
    def rate_ranges(self):
        return [self.low_high(1 + i, 1.0) for i in range(len(self.rates))] or [(0.0, 0.0)]

    def curve(self, counts, unique=False):
        """expected number of k-mers of each coverage, or of those outside of repeats"""
        f = getattr(models, f'predict{self.p}_0' + ('_unique' if unique else ''))
        with np.errstate(all='ignore'):
            return self.length * (f(*self.rates, self.k, self.d, np.float64(self.kcov), np.float64(self.bias), counts) + np.zeros(len(counts)))


def nls_peak(counts, y, k, p, kcov, length):
    """best of six starts, or None"""
    n = RATES[p]
    f = getattr(models, f'predict{p}_0')
    observed = counts.x * y

    def model(v):
        with np.errstate(all='ignore'):
            return counts.x * v[-1] * (f(*v[1:-3], k, v[0], np.float64(v[-3]), np.float64(v[-2]), counts) + np.zeros(len(counts)))

    lower = [0.0] + [0.00001] * n + [0.0, 0.0, 0.0]
    upper = [1.0] + [1.0] * n + [math.inf] * 3
    best = None
    for start in [[s] * n for s in (0.001,)] + [[0.001 * (i + 1) for i in range(n)], [0.001 * (n - i) for i in range(n)],
                                                [0.01] * n, [0.01 * (i + 1) for i in range(n)], [0.01 * (n - i) for i in range(n)]]:
        try:
            x, iterations = lmdif(lambda v: observed - model(v), [0.10, *start, kcov, 0.5, length / p], lower, upper)
            deviance, errors = standard_errors(model, x, upper, observed)
        except Singular:
            continue
        if best is None or deviance < best.deviance:
            best = Fit(p, k, x, errors, deviance, iterations, len(counts))
        if not n:  # without rates all six starts are the same
            break
    return best


def residuals(x, y, fit, counts):
    """-> (curve, k-mers from sequencing errors for each coverage below the first peak, index where they end)"""
    pred = fit.curve(counts)
    cut = max(1, math.floor(fit.kcov_range[0]))
    below = np.flatnonzero(x <= cut)
    n = below[-1] + 1 if len(below) else 1
    errors = y[:n] - pred[:n]
    zero = np.flatnonzero(errors < 1)
    first = zero[0] if len(zero) else n - 1
    if len(zero):
        errors[first + 1:] = 0
    return pred, errors, first


class Scored:
    def __init__(self, x, y, fit, counts):
        pred, _, first = residuals(x, y, fit, counts)
        obs, diff = x * y, x * y - x * pred
        cov, p, n = max(1, math.floor(fit.kcov_range[0])), fit.p, len(x)
        self.fit = fit
        self.all = float((diff[first:] ** 2).sum())
        self.share = {name: 1 - float(np.abs(diff[first:end]).sum() / obs[first:end].sum()) if end > first else math.nan
                      for name, end in (('all', n), ('full', min(n, (2 * p + 1) * cov)), ('unique', min(n, (p + 1) * cov)))}


def better(a, b):
    """of two scored models (or None), as eval_model does"""
    if a is None or b is None:
        return b if a is None else a
    if abs(a.all - b.all) / max(a.all, b.all) < SCORE_CLOSE:
        if b.fit.het + 0.01 < a.fit.het:
            return b
        if a.fit.het + 0.01 < b.fit.het:
            return a
    return a if a.all < b.all else b


def better_round(best, new):
    if best is None or new is None:
        return new if best is None else best
    a, b = new.fit.deviance, best.fit.deviance
    if abs(a - b) / max(a, b) < SCORE_CLOSE:
        if best.fit.het + 0.01 < new.fit.het:
            return best
        if new.fit.het + 0.01 < best.fit.het:
            return new
    return new if a < b else best


def estimate(x, y, start, k, p, kcov, step):
    whole = Counts(x)
    part = slice(start, None)
    px, py = x[part], y[part]
    fitted, counts = slice(0, 2000), Counts(px[:2000])
    total = float((px * py).sum())
    guesses = [kcov] if kcov else [float(px[np.argmax(px * py)]) / i for i in range(1, p + 1)]
    best = None
    for guess in guesses:
        fit = nls_peak(counts, py[fitted], k, p, guess, total / guess)
        best = better(best, Scored(x, y, fit, whole) if fit else None)
        step()
    return best


class Report:
    """numbers of the summary; each range is (min, max) with the average as third"""

    def __init__(self, x, y, best, k, p):
        self.x, self.y, self.k, self.p = x, y, k, p
        fit = self.fit = best.fit
        self.share = best.share
        counts = Counts(x)
        self.curve, errors, _ = residuals(x, y, fit, counts)
        self.unique = fit.curve(counts, unique=True)
        self.errors = np.maximum(errors, 1e-10)
        wrong = float((self.errors * x[:len(errors)]).sum())
        total = float((x * y).sum())
        self.error_rate = 1 - (1 - wrong / total) ** (1 / k)
        low, high = fit.kcov_range

        def size(kmers):
            return tuple(kmers / (p * c) if c > 0 else math.inf for c in (high, low, fit.kcov))
        self.total = size(total - wrong)
        unique = float((x * self.unique).sum())
        repeat = max(0.0, total - unique - wrong)
        self.repeat_len = size(repeat)
        self.unique_len = size(unique) if repeat else self.total
        lows, highs = zip(*fit.rate_ranges)
        self.het = sum(lows), sum(highs), fit.het
        self.homo = 1 - self.het[1], 1 - self.het[0], 1 - fit.het
        self.forms = list(zip(FORMS[p][1:], [(*r, v) for r, v in zip(fit.rate_ranges, fit.rates)]))


def analyse(x, y, k, p, kcov=0, max_kcov=0, step=lambda done, total: None):
    """x, y: histogram; -> Report, or None if no model fits. ValueError if there is too little data"""
    keep = x > 0
    x, y = x[keep].astype(float), y[keep].astype(float)
    if len(x) < TYPICAL_ERROR + START_SHIFT * (ROUNDS - 1) + 10:
        raise ValueError('histogram too short')
    trans = (x * y)[:-1]  # the last row collects everything above
    head = trans[:TYPICAL_ERROR]
    start = int(np.flatnonzero(head == head.min())[-1])
    end = int((x[:-1] <= max_kcov).sum()) if max_kcov else len(x) - 1
    if end < start + START_SHIFT * (ROUNDS - 1) + 10:
        raise ValueError('coverage limit too low')
    total = ROUNDS * (1 if kcov else p)
    done, best = 0, None

    def tick():
        nonlocal done
        done += 1
        step(done, total)
    for i in range(ROUNDS):
        best = better_round(best, estimate(x[:end], y[:end], start + START_SHIFT * i, k, p, kcov, tick))
    return Report(x, y, best, k, p) if best else None
