"""US4 integration test: denoiser training + PSNR gate + --enhance refusal (T033)."""
from __future__ import annotations

import numpy as np
import pytest
import torch

from pinai.config import RunConfig
from pinai.devfixture import make_clip
from pinai.enhance.inference import load_model
from pinai.enhance.model import FullFrameCNN
from pinai.enhance.train import save_checkpoint, train_denoiser


REQUIRED_META = {"epochs", "noise_std", "seed", "final_loss",
                 "psnr_noisy", "psnr_denoised", "gain_db", "psnr_gate_passed"}


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    root = tmp_path_factory.mktemp("us4")
    clip = make_clip(root / "src.mp4", with_audio=False, frames=24, size=48)
    cfg = RunConfig(seed=42, epochs=3, batch_size=8, device="cpu")
    ckpt = root / "model.pt"
    meta = train_denoiser(cfg, clip, ckpt)
    return ckpt, meta


def test_checkpoint_written_with_meta(trained):
    ckpt, meta = trained
    assert ckpt.is_file()
    assert REQUIRED_META.issubset(meta.keys())
    assert isinstance(meta["psnr_gate_passed"], bool)
    # PSNR numbers recorded (may be tiny on a 24-frame fixture, but present)
    assert np.isfinite(meta["psnr_noisy"])
    assert "psnr_denoised" in meta


def test_loss_decreases_across_epochs(trained):
    _, meta = trained
    losses = meta["epoch_losses"]
    assert len(losses) == meta["epochs"]
    assert losses[-1] <= losses[0], f"loss did not decrease: {losses}"


def test_enhance_loads_gated_checkpoint(tmp_path):
    # loading a *gated* checkpoint is a deterministic contract, independent of
    # whether the micro-fixture training happened to clear the quality gate.
    ckpt = tmp_path / "gated.pt"
    save_checkpoint(FullFrameCNN(), ckpt, {"psnr_gate_passed": True, "gain_db": 3.1})
    model = load_model(ckpt, cfg=RunConfig(device="cpu"))
    assert isinstance(model, FullFrameCNN)


def test_enhance_refuses_ungated_checkpoint(tmp_path):
    ckpt = tmp_path / "bad.pt"
    save_checkpoint(FullFrameCNN(), ckpt, {"psnr_gate_passed": False, "gain_db": 0.1})
    with pytest.raises(ValueError, match="gate"):
        load_model(ckpt, cfg=RunConfig(device="cpu"))
