"""Inference + checkpoint loading for the denoiser (FR-009/010, E6).

`load_model` enforces the SC-006 PSNR gate: a checkpoint whose training run
did not clear the improvement threshold is refused (raises) so `--enhance`
can never silently degrade a render.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from pinai.enhance.model import FullFrameCNN


def load_model(checkpoint_path: Path | str, cfg=None) -> FullFrameCNN:
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"checkpoint not found: {checkpoint_path}")
    blob = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    train_meta = blob.get("train_meta", {})
    if not train_meta.get("psnr_gate_passed", False):
        raise ValueError(
            "refusing checkpoint that failed the PSNR gate "
            f"(psnr_gate_passed=false, gain_db={train_meta.get('gain_db')!r}); "
            "retrain with more epochs/data")

    arch = blob.get("arch", {})
    model = FullFrameCNN(**arch)
    model.load_state_dict(blob["state_dict"])
    model.eval()
    if cfg is not None:
        model.to(cfg.resolve_device())
    return model


def predict_normalized(model: torch.nn.Module, x: torch.Tensor) -> torch.Tensor:
    """Run the denoiser and clamp output to the valid [0, 1] image range."""
    with torch.no_grad():
        return torch.clamp(model(x), 0.0, 1.0)


def enhance_chunk(chunk: np.ndarray, model: torch.nn.Module, cfg=None) -> np.ndarray:
    """Denoise a streamed RGB uint8 chunk [N,H,W,3] → same shape/dtype.

    Data path stays in [0,1] float internally (contract: values clamped);
    result is quantized back to uint8 for the frame writer.
    """
    device = cfg.resolve_device() if cfg is not None else torch.device("cpu")
    tensor = torch.from_numpy(chunk).permute(0, 3, 1, 2).float().div_(255.0).to(device)
    out = predict_normalized(model, tensor)
    out = (out.permute(0, 2, 3, 1).cpu().numpy() * 255.0).round().clip(0, 255)
    return out.astype(np.uint8)
