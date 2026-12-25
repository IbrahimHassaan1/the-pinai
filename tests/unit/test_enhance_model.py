"""US4 unit tests: FullFrameCNN shape/range + PSNR util + checkpoint round-trip (T032)."""
from __future__ import annotations

import numpy as np
import pytest
import torch

from pinai.enhance.model import FullFrameCNN, psnr


@pytest.mark.parametrize("h,w", [(64, 64), (48, 80), (37, 123), (128, 72)])
def test_output_shape_preserved(h, w):
    model = FullFrameCNN()
    model.eval()
    x = torch.rand(2, 3, h, w)
    with torch.no_grad():
        out = model(x)
    assert out.shape == x.shape, f"{tuple(out.shape)} != {tuple(x.shape)}"


def test_psnr_identical_is_infinite():
    img = np.random.rand(8, 8, 3)
    assert psnr(img, img) == float("inf")


def test_psnr_known_constant_offset():
    # uniform 0.1 difference -> MSE = 0.01 -> PSNR = 20*log10(1/0.1) = 20 dB
    clean = np.zeros((8, 8, 3))
    noisy = clean + 0.1
    assert psnr(clean, noisy) == pytest.approx(20.0, abs=1e-6)


def test_psnr_improvement_ordering():
    clean = np.random.rand(16, 16, 3)
    near = np.clip(clean + 0.05, 0, 1)
    far = np.clip(clean + 0.3, 0, 1)
    assert psnr(clean, near) > psnr(clean, far)


def test_predict_normalized_clamps_to_unit_range():
    from pinai.enhance.inference import predict_normalized

    model = FullFrameCNN()
    model.eval()
    x = torch.randn(4, 3, 32, 32) * 5.0  # wildly out of range
    out = predict_normalized(model, x)
    assert out.shape == x.shape
    assert float(out.min()) >= 0.0 and float(out.max()) <= 1.0


def test_checkpoint_save_load_equal_outputs(tmp_path):
    from pinai.enhance.train import save_checkpoint
    from pinai.enhance.inference import load_model

    cfg_model = FullFrameCNN()
    ckpt = tmp_path / "model.pt"
    save_checkpoint(cfg_model, ckpt, {"psnr_gate_passed": True, "epochs": 1})
    reloaded = load_model(ckpt, cfg=None)
    model = FullFrameCNN()  # sanity that class is constructible
    x = torch.rand(1, 3, 40, 40)
    with torch.no_grad():
        a = cfg_model(x)
        b = reloaded(x)
    assert torch.allclose(a, b, atol=1e-5)
