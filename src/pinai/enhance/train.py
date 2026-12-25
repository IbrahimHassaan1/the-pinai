"""Self-supervised denoiser training (US4, research R5, Constitution V seeding).

Task: a frame corrupted with seeded Gaussian noise (σ=cfg.noise_std) in,
the clean frame as target; MSE + Adam. An 80/20 frame split gives a
held-out PSNR measurement that drives the SC-006 improvement gate.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from pinai.config import RunConfig
from pinai.enhance.model import FullFrameCNN, psnr
from pinai.log import get_logger, stage_timer

_VIDEO_EXT = {".mp4", ".mkv", ".avi", ".mov", ".m4v", ".webm", ".flv", ".wmv"}


def _collect_frames(cfg: RunConfig, source: Path) -> np.ndarray:
    """Decode a video (or the first video in a dir) into RGB uint8 [N,H,W,3]."""
    from pinai.media import frames

    if source.is_dir():
        candidates = sorted(p for p in source.rglob("*")
                            if p.suffix.lower() in _VIDEO_EXT)
        if not candidates:
            raise FileNotFoundError(f"no video files under {source}")
        source = candidates[0]
    chunks = [chunk for _, chunk in frames.iter_chunks(source, 4096)]
    if not chunks:
        raise ValueError(f"no frames decoded from {source}")
    return np.concatenate(chunks, axis=0)


def save_checkpoint(model: nn.Module, path: Path | str, train_meta: dict) -> Path:
    """model.pt = state_dict + arch params + training metadata (E6)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(),
                "arch": model.arch_params(),
                "train_meta": train_meta}, path)
    return path


def train_denoiser(cfg: RunConfig, video_or_dir: Path | str,
                   checkpoint_path: Path | str,
                   timings: dict | None = None) -> dict:
    """Train the full-frame denoiser and write a gated checkpoint.

    Returns train_meta: epochs, noise_std, seed, final_loss, epoch_losses,
    psnr_noisy / psnr_denoised / gain_db (validation split), psnr_gate_passed.
    """
    log = get_logger()
    cfg.apply_seed()
    torch.manual_seed(cfg.seed)
    device = cfg.resolve_device()

    frames_np = _collect_frames(cfg, Path(video_or_dir))
    clean = torch.from_numpy(frames_np).permute(0, 3, 1, 2).float().div_(255.0)

    n = clean.shape[0]
    perm = torch.randperm(n, generator=torch.Generator().manual_seed(cfg.seed))
    split = max(1, int(round(n * 0.8)))
    train_x, val_x = clean[perm[:split]], clean[perm[split:]] if n > 1 else clean[:1]
    if val_x.shape[0] == 0:
        val_x = train_x[-1:]

    model = FullFrameCNN().to(device)
    criterion, optimizer = nn.MSELoss(), torch.optim.Adam(model.parameters(), lr=cfg.lr)
    gen = torch.Generator().manual_seed(cfg.seed)

    epoch_losses: list[float] = []
    with stage_timer(timings if timings is not None else {}, "train", Path(checkpoint_path).stem) as h:
        model.train()
        for _epoch in range(cfg.epochs):
            noise = torch.randn(train_x.shape, generator=gen) * cfg.noise_std
            noisy = torch.clamp(train_x + noise, 0.0, 1.0).to(device)
            target = train_x.to(device)
            running, batches = 0.0, 0
            order = torch.randperm(train_x.shape[0], generator=gen)
            for start in range(0, train_x.shape[0], cfg.batch_size):
                idx = order[start:start + cfg.batch_size]
                loss = criterion(model(noisy[idx.to(device)]), target[idx.to(device)])
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                running += float(loss.item())
                batches += 1
            epoch_losses.append(round(running / max(batches, 1), 6))
        h.outcome = f"loss {epoch_losses[0]} → {epoch_losses[-1]}"

    # --- validation PSNR + SC-006 gate --------------------------------------
    model.eval()
    val_x = val_x.to(device)
    vnoise = torch.randn(val_x.shape, generator=torch.Generator().manual_seed(cfg.seed + 1)) * cfg.noise_std
    noisy_val = torch.clamp(val_x + vnoise.to(device), 0.0, 1.0)
    with torch.no_grad():
        denoised_val = torch.clamp(model(noisy_val), 0.0, 1.0)
    psnr_noisy = psnr(val_x.cpu(), noisy_val.cpu())
    psnr_denoised = psnr(val_x.cpu(), denoised_val.cpu())
    gain_db = psnr_denoised - psnr_noisy
    gate_passed = bool(gain_db >= cfg.psnr_gate_db)

    meta = {
        "epochs": cfg.epochs, "noise_std": cfg.noise_std, "lr": cfg.lr,
        "batch_size": cfg.batch_size, "seed": cfg.seed,
        "epoch_losses": epoch_losses, "final_loss": epoch_losses[-1],
        "psnr_noisy": round(psnr_noisy, 3), "psnr_denoised": round(psnr_denoised, 3),
        "gain_db": round(gain_db, 3), "psnr_gate_passed": gate_passed,
        "device": str(device.type), "frame_count": int(n),
    }
    save_checkpoint(model, checkpoint_path, meta)
    log.info(f"[train] psnr_noisy={meta['psnr_noisy']} dB "
             f"psnr_denoised={meta['psnr_denoised']} dB gain={meta['gain_db']} dB "
             f"(gate {'PASSED' if gate_passed else 'FAILED'})")
    return meta
