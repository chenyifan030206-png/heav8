"""Factorized query decoding: each query attends to the same context independently."""
import torch
from torch import nn
from torch.nn.functional import softplus


class GaussianPFN(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        d, h = cfg["hidden_dim"], cfg["num_heads"]
        self.token = nn.Linear(3, d)
        self.query = nn.Linear(2, d)
        encoder = nn.TransformerEncoderLayer(d, h, cfg["ffn_dim"], cfg["dropout"],
                                             activation="gelu", batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(encoder, cfg["num_layers"], enable_nested_tensor=False)
        self.readout = nn.MultiheadAttention(d, h, batch_first=True, dropout=cfg["dropout"])
        self.out = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, cfg["ffn_dim"]),
                                 nn.GELU(), nn.Linear(cfg["ffn_dim"], 2))

    def forward(self, x, y, observed, q):
        clean = torch.where(observed, y, 0)
        ctx = self.token(torch.cat([x, clean[..., None]], dim=-1))
        ctx = self.encoder(ctx, src_key_padding_mask=~observed)
        query = self.query(q)
        mix, _ = self.readout(query, ctx, ctx, key_padding_mask=~observed, need_weights=False)
        pred = self.out(mix + query)
        return pred[..., 0], softplus(pred[..., 1]) + 1e-5
