"""CPU next-response estimators. Training and scoring take explicit diagnostic events."""
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

from .schemas import ResponseEvent


def ordered(events):
    rows = list(events)
    if any(not isinstance(e, ResponseEvent) or e.hinted or e.source != "diagnostic" for e in rows):
        raise ValueError("Only independent diagnostic ResponseEvent observations are accepted")
    rows.sort(key=lambda e: (e.learner_id, e.sequence))
    if len({(e.learner_id, e.sequence) for e in rows}) != len(rows):
        raise ValueError("Duplicate learner sequence number")
    return rows


def sequences(events):
    groups = defaultdict(list)
    for e in ordered(events):
        groups[e.learner_id, e.concept_id].append(int(e.correct))
    return groups


class ConceptBaseRate:
    def fit(self, events):
        rows = ordered(events)
        counts = defaultdict(list)
        for e in rows:
            counts[e.concept_id].append(e.correct)
        self.rates = {c: (sum(y) + 1) / (len(y) + 2) for c, y in counts.items()}
        self.fallback = (1 + sum(e.correct for e in rows)) / (2 + len(rows))
        return self

    def predict(self, learner_id, concept_id):
        return self.rates.get(concept_id, self.fallback)

    def observe(self, event):
        ordered([event])  # fixed training baseline


@dataclass(frozen=True)
class BKTParameters:
    initial: float = 0.25
    learn: float = 0.12
    a: float = logit(0.22)
    b: float = logit((0.85 - 0.22) / (1 - 0.22))

    def __post_init__(self):
        if (not np.isfinite([self.initial, self.learn, self.a, self.b]).all()
                or not 0 < self.initial < 1 or not 0 <= self.learn <= 1):
            raise ValueError("Invalid BKT initial probability, transition probability or emission logits")
        q0, q1 = self.emissions
        guess, slip = self.guess_slip
        if not (0 < q0 < q1 < 1 and 0 < guess < 1 and 0 < slip < 1 and guess + slip < 1):
            raise ValueError("BKT emissions must satisfy 0 < q0 < q1 < 1 in floating point")

    @property
    def guess_slip(self):
        q0, q1 = self.emissions
        return float(q0), 1.0 - float(q1)

    @property
    def emissions(self):
        q0 = expit(float(self.a))
        return np.array([q0, q0 + (1 - q0) * expit(float(self.b))])


def _expected_counts(batches, params):
    """Scaled forward/backward probabilities, batched by sequence length."""
    q = params.emissions
    transition = np.array([[1 - params.learn, params.learn], [0, 1]])
    starts = np.zeros(2)
    transitions = np.zeros((2, 2))
    occupancy = np.zeros(2)
    hits = np.zeros(2)
    likelihood = 0.0
    for observations in batches:
        emission = np.where(observations[:, :, None], q, 1 - q)
        forward = np.empty_like(emission)
        scales = np.empty(observations.shape)
        prior = np.array([1 - params.initial, params.initial])
        for t in range(observations.shape[1]):
            unscaled = prior * emission[:, t]
            scales[:, t] = unscaled.sum(axis=1)
            forward[:, t] = unscaled / scales[:, t, None]
            prior = forward[:, t] @ transition
        likelihood += np.log(scales).sum()
        backward = np.ones_like(forward[:, -1])
        for t in reversed(range(observations.shape[1])):
            gamma = forward[:, t] * backward
            occupancy += gamma.sum(axis=0)
            hits += (gamma * observations[:, t, None]).sum(axis=0)
            if t == 0:
                starts += gamma.sum(axis=0)
            else:
                suffix = emission[:, t] * backward / scales[:, t, None]
                transitions += transition * (forward[:, t-1].T @ suffix)
                backward = suffix @ transition.T
    return starts, transitions, occupancy, hits, likelihood


def fit_bkt(series, max_iter=80):
    by_length = defaultdict(list)
    for y in series:
        if len(y):
            by_length[len(y)].append(y)
    batches = [np.array(batch, dtype=int) for batch in by_length.values()]
    params = BKTParameters()
    previous = -np.inf
    for _ in range(max_iter if batches else 0):
        starts, trans, weights, hits, ll = _expected_counts(batches, params)
        if abs(ll - previous) <= 1e-7 * (1 + abs(ll)):
            break
        previous = ll
        q0, q1 = np.clip(hits / np.maximum(weights, 1e-15), 1e-5, 1-1e-5)
        if q0 >= q1:
            # Isotonic binomial M-step at the equality boundary, moved just inside.
            q0 = np.clip(hits.sum() / weights.sum(), 1e-5, 1-1e-5)
            q1 = q0 + (1 - q0) * 1e-7
        learn = trans[0, 1] / trans[0].sum() if trans[0].sum() else params.learn
        params = BKTParameters(float(np.clip(starts[1] / starts.sum(), 1e-5, 1-1e-5)),
                               float(np.clip(learn, 1e-5, 1-1e-5)), logit(q0),
                               logit((q1 - q0) / (1 - q0)))
    return params


class ConstrainedBKT:
    def __init__(self, pooled=False):
        self.pooled = pooled
        self.params = {}
        self.fallback = BKTParameters()
        self.mastery = {}
        self.last = {}

    def fit(self, events):
        grouped = sequences(events)
        self.fallback = fit_bkt(grouped.values())
        self.params.clear()
        if not self.pooled:
            for concept in sorted({c for _, c in grouped}):
                self.params[concept] = fit_bkt(y for (_, c), y in grouped.items() if c == concept)
        self.mastery.clear()
        self.last.clear()
        return self

    def predict(self, learner_id, concept_id):
        params = self.params.get(concept_id, self.fallback)
        p = self.mastery.get((learner_id, concept_id), params.initial)
        q0, q1 = params.emissions
        return float(q0 + p * (q1 - q0))

    def observe(self, event):
        ordered([event])
        key = (event.learner_id, event.concept_id)
        _check_order(self.last, event)
        params = self.params.get(event.concept_id, self.fallback)
        p = self.mastery.get(key, params.initial)
        q0, q1 = params.emissions if event.correct else 1 - params.emissions
        posterior = p*q1 / (p*q1 + (1-p)*q0)
        self.mastery[key] = posterior + (1-posterior)*params.learn


class PooledBKT(ConstrainedBKT):
    def __init__(self):
        super().__init__(pooled=True)


def _check_order(last, e):
    if e.sequence <= last.get(e.learner_id, -1):
        raise ValueError("Responses must arrive once in learner temporal order")
    last[e.learner_id] = e.sequence


class PFA:
    """Ridge-regularized concept intercept/slopes and learner intercept."""
    def fit(self, events):
        rows = ordered(events)
        if not rows:
            raise ValueError("PFA requires training observations")
        self.concepts = {c: i for i, c in enumerate(sorted({e.concept_id for e in rows}))}
        self.learners = {u: i for i, u in enumerate(sorted({e.learner_id for e in rows}))}
        n = len(self.concepts)
        # Four nonzero columns per observation, independent of cohort size.
        from scipy.sparse import csr_matrix
        columns, values = [], []
        prior = defaultdict(lambda: [0, 0])
        for e in rows:
            c = self.concepts[e.concept_id]
            counts = prior[e.learner_id, e.concept_id]
            columns.extend([c, n+c, 2*n+c, 3*n+self.learners[e.learner_id]])
            values.extend([1, *counts, 1])
            counts[int(not e.correct)] += 1
        width = 3*n + len(self.learners)
        X = csr_matrix((values, columns, np.arange(0, 4*len(rows)+1, 4)), shape=(len(rows), width))
        y = np.array([e.correct for e in rows], dtype=float)

        def objective(w):
            z = X @ w
            return np.sum(np.logaddexp(0, z) - y*z) + 0.5*w@w, X.T @ (expit(z)-y) + w

        result = minimize(objective, np.zeros(width), method="L-BFGS-B", jac=True,
                          options={"maxiter": 500, "ftol": 1e-11})
        if not result.success:
            raise RuntimeError(result.message)
        self.weights = result.x
        self.history = defaultdict(lambda: [0, 0])
        self.last = {}
        self.base = (1 + y.sum()) / (2 + len(y))
        return self

    def predict(self, learner_id, concept_id):
        c = self.concepts.get(concept_id)
        if c is None:
            return float(self.base)
        n = len(self.concepts)
        s, f = self.history[learner_id, concept_id]
        u = self.learners.get(learner_id)
        intercept = self.weights[3*n+u] if u is not None else 0
        return float(expit(self.weights[c] + intercept + self.weights[n+c]*s + self.weights[2*n+c]*f))

    def observe(self, event):
        ordered([event])
        _check_order(self.last, event)
        self.history[event.learner_id, event.concept_id][int(not event.correct)] += 1


def metrics(predictions, outcomes, n_bins=10):
    p = np.asarray(predictions, dtype=float)
    y = np.asarray(outcomes, dtype=float)
    if (not len(p) or p.ndim != 1 or p.shape != y.shape or not np.isfinite(p).all()
            or np.any((p<0)|(p>1)) or not np.isin(y, [0,1]).all() or n_bins < 1):
        raise ValueError("Expected aligned binary outcomes and finite probabilities")
    bins = []
    for i in range(n_bins):
        mask = np.minimum((p*n_bins).astype(int), n_bins-1) == i
        bins.append(dict(lower=i/n_bins, upper=(i+1)/n_bins, n=int(mask.sum()),
                         predicted=float(p[mask].mean()) if mask.any() else None,
                         observed=float(y[mask].mean()) if mask.any() else None))
    clipped = np.clip(p, 1e-15, 1-1e-15)
    return dict(log_loss=float(-np.mean(y*np.log(clipped) + (1-y)*np.log1p(-clipped))),
                brier=float(np.mean((y-p)**2)), calibration_bins=bins,
                ece=sum(b["n"]*abs(b["predicted"]-b["observed"]) for b in bins if b["n"])/len(y))


def evaluate(model, training, held_out):
    train, test = ordered(training), ordered(held_out)
    if {e.learner_id for e in train} & {e.learner_id for e in test}:
        raise ValueError("Held-out learners overlap training")
    model.fit(train)
    predictions = []
    for e in test:
        predictions.append(model.predict(e.learner_id, e.concept_id))
        model.observe(e)
    return metrics(predictions, [e.correct for e in test])
