"""FullFrameCNN denoiser + PSNR metric (research R5, data-model E6).

Architecture is ported verbatim from the validated notebook prototype:
5 hidden conv layers 3→32→64→128→64→32→3, `padding='same'`, ReLU, no
pooling/strides, so spatial dimensions are preserved end-to-end (frame→frame).
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn


class FullFrameCNN(nn.Module):
    def __init__(self, in_channels: int = 3, out_channels: int = 3):
        super().__init__()
        self.hidden1 = nn.Conv2d(in_channels, 32, kernel_size=3, padding="same")
        self.hidden2 = nn.Conv2d(32, 64, kernel_size=3, padding="same")
        self.hidden3 = nn.Conv2d(64, 128, kernel_size=3, padding="same")
        self.hidden4 = nn.Conv2d(128, 64, kernel_size=3, padding="same")
        self.hidden5 = nn.Conv2d(64, 32, kernel_size=3, padding="same")
        self.output_layer = nn.Conv2d(32, out_channels, kernel_size=3, padding="same")
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.relu(self.hidden1(x))
        x = self.relu(self.hidden2(x))
        x = self.relu(self.hidden3(x))
        x = self.relu(self.hidden4(x))
        x = self.relu(self.hidden5(x))
        return self.output_layer(x)   # linear output (residual-style target)

    def arch_params(self) -> dict:
        """Constructor kwargs needed to rebuild this module from a checkpoint."""
        return {"in_channels": self.hidden1.in_channels,
                "out_channels": self.output_layer.out_channels}


def psnr(clean, other) -> float:
    """Peak-signal-to-noise (dB) of `other` against `clean`, both in [0, 1].

    Accepts NumPy or Torch arrays. Identical inputs ⇒ +inf.
    """
    a = _to_numpy(clean).astype(np.float64)
    b = _to_numpy(other).astype(np.float64)
    mse = float(np.mean((a - b) ** 2))
    if mse == 0.0:
        return float("inf")
    return 10.0 * float(np.log10(1.0 / mse))


def _to_numpy(x) -> np.ndarray:
    if isinstance(x, torch.Tensor):
        return x.detach().cpu().numpy()
    return np.asarray(x)
