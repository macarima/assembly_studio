"""Levenberg-Marquardt with bounds, step by step like lmdif of MINPACK (Moré, Garbow, Hillstrom) in the R package
minpack.lm 1.2-4, which GenomeScope uses. The result depends on the path the fit takes, so the path is the same:
forward differences, factor 0.1, and parameters cut to their bounds inside the function.
"""
import math

import numpy as np

EPS = 2.220446049250313e-16
TOL = math.sqrt(EPS)  # ftol and ptol of nls.lm.control


class Singular(Exception):
    pass


class Limit(Exception):
    """maximum number of iterations"""


def norm(v):
    return math.sqrt(float(np.dot(v, v)))


def qrfac(a):
    """QR with column pivoting, in place -> (order, diagonal of R, column norms)"""
    n = a.shape[1]
    acnorm = [norm(a[:, j]) for j in range(n)]
    rdiag, wa, ipvt = acnorm[:], acnorm[:], list(range(n))
    for j in range(n):
        k = j
        for i in range(j, n):
            if rdiag[i] > rdiag[k]:
                k = i
        if k != j:
            a[:, [j, k]] = a[:, [k, j]]
            rdiag[k], wa[k] = rdiag[j], wa[j]
            ipvt[j], ipvt[k] = ipvt[k], ipvt[j]
        size = norm(a[j:, j])
        if size != 0:
            if a[j, j] < 0:
                size = -size
            a[j:, j] /= size
            a[j, j] += 1
            v = a[j:, j]
            for i in range(j + 1, n):
                a[j:, i] -= float(np.dot(v, a[j:, i])) / a[j, j] * v
                if rdiag[i] != 0:
                    t = a[j, i] / rdiag[i]
                    rdiag[i] *= math.sqrt(max(0.0, 1 - t * t))
                    if not 0.05 * (rdiag[i] / wa[i]) ** 2 > EPS:
                        rdiag[i] = wa[i] = norm(a[j + 1:, i])
        rdiag[j] = -size
    return ipvt, rdiag, acnorm


def qrsolv(r, ipvt, diag, qtb):
    """least squares solution of (R; diag) x = (qtb; 0) -> (x, diagonal of S); S stays below the diagonal of r"""
    n = len(qtb)
    keep = [r[j][j] for j in range(n)]
    for j in range(n):
        for i in range(j, n):
            r[i][j] = r[j][i]
    wa, sdiag = list(qtb), [0.0] * n
    for j in range(n):
        d = diag[ipvt[j]]
        if d != 0:
            for k in range(j, n):
                sdiag[k] = 0.0
            sdiag[j] = d
            q = 0.0
            for k in range(j, n):
                if sdiag[k] == 0:
                    continue
                if abs(r[k][k]) < abs(sdiag[k]):
                    cot = r[k][k] / sdiag[k]
                    sin = 0.5 / math.sqrt(0.25 + 0.25 * cot * cot)
                    cos = sin * cot
                else:
                    tan = sdiag[k] / r[k][k]
                    cos = 0.5 / math.sqrt(0.25 + 0.25 * tan * tan)
                    sin = cos * tan
                r[k][k] = cos * r[k][k] + sin * sdiag[k]
                wa[k], q = cos * wa[k] + sin * q, -sin * wa[k] + cos * q
                for i in range(k + 1, n):
                    r[i][k], sdiag[i] = cos * r[i][k] + sin * sdiag[i], -sin * r[i][k] + cos * sdiag[i]
        sdiag[j] = r[j][j]
        r[j][j] = keep[j]
    nsing = next((j for j in range(n) if sdiag[j] == 0), n)
    for j in range(nsing, n):
        wa[j] = 0.0
    for j in reversed(range(nsing)):
        wa[j] = (wa[j] - sum(r[i][j] * wa[i] for i in range(j + 1, nsing))) / sdiag[j]
    x = [0.0] * n
    for j in range(n):
        x[ipvt[j]] = wa[j]
    return x, sdiag


def lmpar(r, ipvt, diag, qtb, delta, par):
    """-> (step x with |diag x| about delta, parameter)"""
    n = len(qtb)
    nsing = next((j for j in range(n) if r[j][j] == 0), n)
    wa1 = [qtb[j] if j < nsing else 0.0 for j in range(n)]
    for j in reversed(range(nsing)):
        wa1[j] /= r[j][j]
        for i in range(j):
            wa1[i] -= r[i][j] * wa1[j]
    x = [0.0] * n
    for j in range(n):
        x[ipvt[j]] = wa1[j]
    wa2 = [d * v for d, v in zip(diag, x)]
    dxnorm = norm(wa2)
    fp = dxnorm - delta
    if fp <= 0.1 * delta:
        return x, 0.0
    parl = 0.0
    if nsing == n:
        wa1 = [diag[l] * (wa2[l] / dxnorm) for l in ipvt]
        for j in range(n):
            wa1[j] = (wa1[j] - sum(r[i][j] * wa1[i] for i in range(j))) / r[j][j]
        t = norm(wa1)
        parl = fp / delta / t / t
    gnorm = norm([sum(r[i][j] * qtb[i] for i in range(j + 1)) / diag[ipvt[j]] for j in range(n)])
    paru = gnorm / delta
    if paru == 0:
        paru = 2.2250738585072014e-308 / min(delta, 0.1)
    par = min(max(par, parl), paru)
    if par == 0:
        par = gnorm / dxnorm
    for count in range(1, 11):
        if par == 0:
            par = max(2.2250738585072014e-308, 0.001 * paru)
        t = math.sqrt(par)
        x, sdiag = qrsolv(r, ipvt, [t * d for d in diag], qtb)
        wa2 = [d * v for d, v in zip(diag, x)]
        dxnorm = norm(wa2)
        before, fp = fp, dxnorm - delta
        if abs(fp) <= 0.1 * delta or parl == 0 and fp <= before < 0 or count == 10:
            break
        wa1 = [diag[l] * (wa2[l] / dxnorm) for l in ipvt]
        for j in range(n):
            wa1[j] /= sdiag[j]
            for i in range(j + 1, n):
                wa1[i] -= r[i][j] * wa1[j]
        t = norm(wa1)
        parc = fp / delta / t / t
        if fp > 0:
            parl = max(parl, par)
        elif fp < 0:
            paru = min(paru, par)
        par = max(parl, par + parc)
    return x, par


def lmdif(residual, x, lower, upper, maxiter=200, factor=0.1):
    """-> (parameters, iterations)"""
    n, x = len(x), [float(v) for v in x]
    state = {'iterations': 0}

    def cut(p):
        for i in range(n):
            if p[i] < lower[i]:
                p[i] = lower[i]
            if p[i] > upper[i]:
                p[i] = upper[i]

    def fcn(p):
        cut(p)
        out = residual(p)
        if state['iterations'] == maxiter:
            raise Limit
        return out

    maxfev = 100 * (n + 1)
    fvec = fcn(x)
    nfev, fnorm, par, first = 1, norm(fvec), 0.0, True
    fjac = np.empty((len(fvec), n), order='F')
    try:
        while True:
            for j in range(n):
                t = x[j]
                h = TOL * abs(t) or TOL
                x[j] = t + h
                fjac[:, j] = (fcn(x) - fvec) / h
                x[j] = t
            nfev += n
            cut(x)
            state['iterations'] += 1
            if state['iterations'] == maxiter:
                raise Limit
            ipvt, rdiag, acnorm = qrfac(fjac)
            if first:
                diag = [v or 1.0 for v in acnorm]
                xnorm = norm([d * v for d, v in zip(diag, x)])
                delta = factor * xnorm or factor
            wa4 = fvec.copy()
            qtf = []
            for j in range(n):
                if fjac[j, j] != 0:
                    v = fjac[j:, j]
                    wa4[j:] -= float(np.dot(v, wa4[j:])) / fjac[j, j] * v
                fjac[j, j] = rdiag[j]
                qtf.append(float(wa4[j]))
            r = fjac[:n, :n].tolist()
            gnorm = 0.0
            if fnorm != 0:
                for j in range(n):
                    if acnorm[ipvt[j]] != 0:
                        g = abs(sum(r[i][j] * (qtf[i] / fnorm) for i in range(j + 1)) / acnorm[ipvt[j]])
                        gnorm = g if g > gnorm else gnorm
            if gnorm <= 0:
                return x, state['iterations']
            diag = [max(d, a) for d, a in zip(diag, acnorm)]
            while True:
                step, par = lmpar(r, ipvt, diag, qtf, delta, par)
                step = [-v for v in step]
                new = [a + b for a, b in zip(x, step)]
                pnorm = norm([d * v for d, v in zip(diag, step)])
                if first:
                    delta = min(delta, pnorm)
                trial = fcn(new)
                nfev += 1
                fnorm1 = norm(trial)
                actred = 1 - (fnorm1 / fnorm) ** 2 if 0.1 * fnorm1 < fnorm else -1.0
                temp1 = norm([sum(r[i][j] * step[ipvt[j]] for j in range(i, n)) for i in range(n)]) / fnorm
                temp2 = math.sqrt(par) * pnorm / fnorm
                prered = temp1 ** 2 + temp2 ** 2 / 0.5
                dirder = -(temp1 ** 2 + temp2 ** 2)
                ratio = actred / prered if prered != 0 else 0.0
                if ratio <= 0.25:
                    t = 0.5 if actred >= 0 else 0.5 * dirder / (dirder + 0.5 * actred)
                    if 0.1 * fnorm1 >= fnorm or t < 0.1:
                        t = 0.1
                    delta = t * min(delta, pnorm / 0.1)
                    par /= t
                elif par == 0 or ratio >= 0.75:
                    delta = pnorm / 0.5
                    par *= 0.5
                if ratio >= 0.0001:
                    x, fvec, fnorm, first = new, trial, fnorm1, False
                    xnorm = norm([d * v for d, v in zip(diag, x)])
                small = abs(actred) <= TOL and prered <= TOL and 0.5 * ratio <= 1
                if small or delta <= TOL * xnorm or nfev >= maxfev or gnorm <= EPS:
                    return x, state['iterations']
                if ratio >= 0.0001:
                    break
    except Limit:
        cut(x)
        return x, maxiter
    except (ValueError, ZeroDivisionError, OverflowError):  # what the Fortran code carries along as NaN
        raise Singular from None


def standard_errors(model, x, upper, observed):
    """-> (sum of squares, standard errors) as nlsModel and summary.nls of R; Singular where they refuse the fit"""
    base = model(x)
    with np.errstate(all='ignore'):
        resid = observed - base
        dev = float(np.dot(resid, resid))
        grad = np.empty((len(observed), len(x)))
        for j, v in enumerate(x):
            sign = 1 if v < upper[j] else -1
            h = TOL * abs(v) or TOL
            p = list(x)
            p[j] = v + sign * h
            grad[:, j] = sign * (model(p) - base) / h
    if not (math.isfinite(dev) and np.isfinite(grad).all()):
        raise Singular
    size = np.sqrt((grad * grad).sum(0))
    r = np.linalg.qr(grad, mode='r')
    if (np.abs(np.diag(r)) < 1e-7 * size).any() or (size == 0).any():
        raise Singular
    inv = np.linalg.inv(r)
    var = (inv * inv).sum(1) * dev / (len(observed) - len(x))
    return dev, [math.sqrt(v) for v in var]
