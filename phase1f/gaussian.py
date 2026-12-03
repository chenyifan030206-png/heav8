"""Exact generator and posterior teacher. The model never receives query labels."""
import torch


def episode(n, count, seed, sd=0.35, mode="ordinary"):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(count, n, 2, generator=g).clamp(-2, 2)
    q = torch.randn(count, 8, 2, generator=g).clamp(-2, 2)
    scale = torch.tensor([1.0, 1.0])
    if mode == "far_query":
        q = q * 1.8
    if mode == "anisotropic_prior":
        scale = torch.tensor([0.2, 2.0])
    if mode == "collinear_context":
        x[..., 1] = x[..., 0] + 0.01 * x[..., 1]
    w = torch.randn(count, 2, generator=g) * scale
    y = (x*w[:, None, :]).sum(-1) + sd * torch.randn(count, n, generator=g)
    label = (q*w[:, None, :]).sum(-1) + sd * torch.randn(count, q.shape[1], generator=g)
    return x, y, torch.ones_like(y, dtype=torch.bool), q, label, *posterior(x, y, q, sd, scale)


def posterior(x, y, q, sd, scale):
    xt = x.transpose(-1,-2)
    precision = torch.diag(1/scale.square()) + (xt@x)/sd**2
    rhs = xt@y[..., None]/sd**2
    beta = torch.linalg.solve(precision, rhs)
    variance = ((q @ torch.linalg.inv(precision)) * q).sum(-1) + sd**2
    return (q@beta).squeeze(-1), variance
