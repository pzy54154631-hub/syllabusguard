"""Bayes-risk reduction for finite diagnostic experiments."""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Probe:
    name: str
    action: str
    # Rows are latent states and columns are possible observations.
    likelihood: tuple[tuple[float, ...], ...]
    cost: float = 0.0


def information_value(prior, losses, likelihood):
    prior, losses, likelihood = map(lambda v: np.asarray(v, dtype=float), (prior, losses, likelihood))
    if (prior.ndim != 1 or losses.ndim != 2 or losses.shape[1] != len(prior)
            or likelihood.ndim != 2 or likelihood.shape[0] != len(prior)
            or not all(np.isfinite(x).all() for x in (prior, losses, likelihood))
            or np.any(prior < 0) or not np.isclose(prior.sum(), 1)
            or np.any(likelihood < 0) or not np.allclose(likelihood.sum(axis=1), 1)):
        raise ValueError("Invalid decision problem or observation probabilities")
    joint = prior[:, None] * likelihood
    evsi = float((losses @ prior).min() - (losses @ joint).min(axis=0).sum())
    if evsi < -1e-10:
        raise ArithmeticError("Negative value of sample information")
    return max(0.0, evsi)


def select_probe(probes, feasible_actions, prior, losses):
    """Filter both queries and terminal loss rows. Abstention is always feasible."""
    terminal_losses = [row for action, row in losses.items()
                       if action == "abstain" or action in feasible_actions]
    if not terminal_losses:
        return None
    best, best_net = None, 0.0
    for probe in probes:
        if probe.action not in feasible_actions:
            continue
        if not np.isfinite(probe.cost) or probe.cost < 0:
            raise ValueError("Expected a finite nonnegative query cost")
        net = information_value(prior, terminal_losses, probe.likelihood) - probe.cost
        if net > best_net:
            best, best_net = probe, net
    return best
