"""Training-context Gaussian conditioning for anchor-relative response models."""
from dataclasses import dataclass
from pathlib import Path
import json

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import logsumexp, ndtr
from scipy.spatial.distance import cdist
from phase1f2.structured_inference.joint_prediction import mixture

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "config.json").read_bytes())


def physical(x, domain):
    transformed = np.asarray(x, dtype=float).copy()
    transformed[:, 0] -= transformed[:, 1]
    if domain in ("AIMEN","Bon_IN625"):
        transformed[:, 3] -= transformed[:, 1]
    return transformed


def logged(x, domain):
    x = np.asarray(x, dtype=float).copy()
    count = 4 if domain in ("AIMEN", "LuoAl", "LeeTi64") else 2
    if domain=="Bon_IN625":
        count=5
    if np.any(x[:, :count] <= 0):
        raise ValueError("Nonpositive process variable")
    x[:, :count] = np.log(x[:, :count])
    return x


def standard_scale(x):
    sd = np.std(x, axis=0)
    return np.where(sd > 1e-12, sd, 1.0)


def residual_support(z):
    """Fraction of a direction left after projecting out all other columns."""
    centered = z - z.mean(axis=0)
    result = []
    for j, column in enumerate(centered.T):
        others = np.delete(centered, j, axis=1)
        residual = column - others @ np.linalg.lstsq(others, column, rcond=1e-10)[0]
        # Normalize by n because every nonconstant input has unit training SD.
        result.append(np.clip(residual @ residual / len(z), 0, 1))
    return np.array(result)


def matern(a, b, length, nu):
    r = np.sqrt(2 * nu) * cdist(a, b) / length
    poly = 1 + r if nu == 1.5 else 1 + r + r*r/3
    return poly * np.exp(-r)


@dataclass(frozen=True)
class Node:
    trend: float
    residual: float
    length: float
    nu: float
    noise: float


NODES = tuple(Node(*row) for row in CONFIG["nodes"])
MODELS = ("GP_fixed", "GP_integrated", "trend_GP", "raw_anchored", "physical_anchored",
          "contrast_anchored", "physical_linear")


@dataclass
class Posterior:
    weights: np.ndarray
    means: np.ndarray
    covariances: np.ndarray

    def moments(self):
        return mixture(self.weights, self.means, self.covariances)

    def linear(self, operator):
        return Posterior(self.weights, self.means @ operator.T,
                         operator @ self.covariances @ operator.T)

    def sample(self, rng, n):
        count = rng.multinomial(n, self.weights)
        return np.concatenate([rng.multivariate_normal(mu, cov, n_i, check_valid="raise")
                               for n_i, mu, cov in zip(count, self.means, self.covariances) if n_i])

    def marginal_scores(self, y):
        var = np.maximum(np.diagonal(self.covariances, axis1=-2, axis2=-1), 1e-14)
        sd = np.sqrt(var)
        u = (y-self.means)/sd
        nll = -logsumexp(np.log(self.weights)[:, None] - 0.5*(u*u + np.log(2*np.pi*var)), axis=0)

        def folded(mean, sigma):
            t = mean/sigma
            return sigma*np.sqrt(2/np.pi)*np.exp(-t*t/2)+mean*(2*ndtr(t)-1)

        crps = self.weights @ folded(self.means-y, sd)
        delta = self.means[:, None] - self.means[None, :]
        pair_sd = np.sqrt(var[:, None] + var[None, :])
        crps -= .5*np.einsum("i,j,ijq->q", self.weights, self.weights, folded(delta, pair_sd))

        def quantile(prob):
            lower = (self.means-10*sd).min(axis=0)
            upper = (self.means+10*sd).max(axis=0)
            for _ in range(38):
                m = (lower+upper)/2
                left = self.weights @ ndtr((m-self.means)/sd) < prob
                lower = np.where(left, m, lower)
                upper = np.where(left, upper, m)
            return (lower+upper)/2

        return nll, crps, quantile(.05), quantile(.95)


class Trend:
    def fit(self, x, y, domain, mode, *, anchor=None, noise_cov=None):
        self.mode = mode
        self.domain = domain
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        if not len(y):
            if anchor is None:
                raise ValueError("Empty fit needs a supplied anchor")
            reference = np.asarray(anchor, dtype=float)
            x = x.reshape(0, len(reference))
        raw = x if domain == "synthetic" else logged(x, domain)
        if anchor is None:
            distance = np.sum(((raw-raw.mean(axis=0))/standard_scale(raw))**2, axis=1)
            self.anchor = x[np.argmin(distance)].copy()
        else:
            self.anchor = np.asarray(anchor, dtype=float)
        self.physical = mode in {"physical_anchored", "contrast_anchored", "physical_linear"}
        transformed = physical(raw, domain) if self.physical and domain != "synthetic" else raw
        self.scale = standard_scale(transformed) if len(x) else np.ones(x.shape[1])
        self.z = self.coordinates(x)
        self.y_center = float(np.mean(y)) if len(y) else 0.
        self.y_scale = float(np.std(y)) if len(y) and np.std(y)>1e-12 else 1.
        self.support = residual_support(self.z) if len(y) else np.zeros(x.shape[1])
        self.shrink = .25 + .75*self.support if mode == "contrast_anchored" else np.ones(x.shape[1])
        target = (y-self.y_center)/self.y_scale
        if mode == "GP_fixed":
            self.nodes = (Node(0, 1, 1., 1.5, .3),)
        elif mode == "GP_integrated":
            self.nodes = tuple(Node(0, 1, n.length, n.nu, n.noise) for n in NODES[3:])
        elif mode == "physical_linear":
            # Same node count, weights and trend/noise priors as physical_anchored.
            self.nodes = tuple(Node(n.trend, 0, n.length, n.nu, n.noise) for n in NODES)
        else:
            self.nodes = NODES
        supplied = np.zeros((len(y),len(y))) if noise_cov is None else np.asarray(noise_cov)/self.y_scale**2
        if supplied.shape != (len(y),len(y)) or not np.allclose(supplied,supplied.T):
            raise ValueError("Invalid training observation covariance")
        if len(y) and np.linalg.eigvalsh(supplied)[0] < -1e-10:
            raise ValueError("Observation covariance is not PSD")
        fits = []
        evidence = []
        self.condition_numbers = []
        for node in self.nodes:
            cov = self.kernel(self.z, self.z, node) + supplied + node.noise**2*np.eye(len(y))
            factor = cho_factor(cov, lower=True)
            alpha = cho_solve(factor, target)
            fits.append((factor, alpha))
            evidence.append(-.5*(target@alpha + 2*np.log(np.diag(factor[0])).sum()))
            self.condition_numbers.append(np.linalg.cond(cov) if len(y) else np.nan)
        self.fits = fits
        self.weights = np.exp(evidence-logsumexp(evidence))
        return self

    def coordinates(self, x):
        exact = self.domain == "synthetic"
        x = np.asarray(x, dtype=float).reshape(-1, len(self.anchor))
        anchor = self.anchor[None]
        if not exact:
            x, anchor = logged(x, self.domain), logged(anchor, self.domain)
            if self.physical:
                x, anchor = physical(x, self.domain), physical(anchor, self.domain)
        return (x-anchor)/self.scale

    def residual(self, a, b, n):
        k = matern(a, b, n.length, n.nu)
        if "anchored" in self.mode:
            zero = np.zeros((1, a.shape[1]))
            k = k-matern(a, zero, n.length, n.nu)-matern(zero, b, n.length, n.nu)+1
        return n.residual**2*k

    def kernel(self, a, b, n):
        return 1 + n.trend**2*(a*self.shrink)@b.T + self.residual(a,b,n)

    def posterior(self, x, *, observation=False, future_cov=None):
        return self.predict_coordinates(self.coordinates(x), observation, future_cov)

    def predict_coordinates(self, z, observation=False, future_cov=None):
        means, covariances = [], []
        if future_cov is not None:
            future_cov=np.asarray(future_cov,dtype=float)
            if future_cov.shape!=(len(z),len(z)) or not np.allclose(future_cov,future_cov.T):
                raise ValueError("Invalid future observation covariance")
            if len(z) and np.linalg.eigvalsh(future_cov)[0]<-1e-10:
                raise ValueError("Future covariance is not PSD")
        for node, (factor, alpha) in zip(self.nodes,self.fits):
            cross = self.kernel(z,self.z,node)
            mean = self.y_center + self.y_scale*(cross@alpha)
            cov = self.kernel(z,z,node)-cross@cho_solve(factor,cross.T)
            if observation:
                cov += node.noise**2*np.eye(len(z))
            cov *= self.y_scale**2
            if future_cov is not None:
                cov += future_cov
            means.append(mean)
            covariances.append((cov+cov.T)/2)
        return Posterior(self.weights,np.stack(means),np.stack(covariances))

    def direction_components(self, left, right):
        """Joint posterior of linear and nonlinear differences in output units."""
        means, covariances = [], []
        points = np.asarray([left,right])
        for node, (factor, alpha) in zip(self.nodes, self.fits):
            step = right-left
            trend = node.trend**2*(step*self.shrink)
            k_gp = self.residual(points,points,node)
            d = np.array([-1.,1.])
            g_prior = d@k_gp@d
            g_cross = d@self.residual(points,self.z,node)
            cross = np.stack([self.z@trend,g_cross])
            prior = np.diag([step@trend,g_prior])
            means.append(self.y_scale*(cross@alpha))
            covariances.append(self.y_scale**2*(prior-cross@cho_solve(factor,cross.T)))
        return Posterior(self.weights,np.stack(means),np.stack(covariances)).moments()
