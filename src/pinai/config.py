"""Run configuration: paths, determinism (seed), device resolution.

Implements research R8 (device fallback) and Constitution V (seeding).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class RunConfig:
    """Central, serializable settings for any pipeline run."""

    seed: int = 42
    device: str = "auto"            # auto | cpu | cuda
    chunk_frames: int = 256         # streaming window (research R4)
    whisper_model: str = "base"
    crf: int = 23                   # re-encode quality for final mux (FR-014 default)
    noise_std: float = 0.15         # denoiser augmentation (research R5)
    epochs: int = 5
    lr: float = 1e-3
    batch_size: int = 32
    psnr_gate_db: float = 2.0       # SC-006 enhancement acceptance gate
    misspellings: dict = field(default_factory=lambda: {"arcarne": "arcane"})

    def apply_seed(self) -> None:
        """Seed all RNGs used by noise generation / shuffling (Constitution V)."""
        random.seed(self.seed)
        try:
            import numpy as np
            import torch

            np.random.seed(self.seed)
            torch.manual_seed(self.seed)
        except ImportError:  # pragma: no cover - deps are pinned
            pass

    def resolve_device(self):
        """Return a torch.device; 'auto' falls back to CPU with a logged warning."""
        import torch

        from pinai.log import get_logger

        log = get_logger()
        if self.device == "cpu":
            dev = torch.device("cpu")
        elif self.device == "cuda":
            if not torch.cuda.is_available():
                log.warning("device: requested cuda but it is unavailable — falling back to cpu")
                dev = torch.device("cpu")
            else:
                dev = torch.device("cuda")
        else:  # auto
            dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            if dev.type == "cpu":
                log.info("device: cpu (cuda unavailable)")
        log.info(f"device: {dev.type}")
        return dev

    def to_dict(self) -> dict:
        return {
            "seed": self.seed, "device": self.device, "chunk_frames": self.chunk_frames,
            "whisper_model": self.whisper_model, "crf": self.crf, "noise_std": self.noise_std,
            "epochs": self.epochs, "lr": self.lr, "batch_size": self.batch_size,
            "psnr_gate_db": self.psnr_gate_db,
        }


def require_dir(path: Path | str, label: str) -> Path:
    """Validate an input directory exists; exit-style error per CLI contract."""
    p = Path(path)
    if not p.is_dir():
        raise FileNotFoundError(f"{label} directory does not exist: {p}")
    return p
