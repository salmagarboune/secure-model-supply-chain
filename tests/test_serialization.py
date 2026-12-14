
import sys
from pathlib import Path

import torch
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from model import FashionCNN


ORIGINAL_PATH = ROOT / "artifacts/fashion_cnn.pth"
SECURE_PATH = ROOT / "artifacts/fashion_cnn.safetensors"


def load_original_model():
    model = FashionCNN()

    weights = torch.load(
        ORIGINAL_PATH,
        map_location="cpu",
        weights_only=True
    )

    model.load_state_dict(weights, strict=True)
    model.eval()

    return model


def load_secure_model():
    model = FashionCNN()

    weights = load_file(
        str(SECURE_PATH),
        device="cpu"
    )

    model.load_state_dict(weights, strict=True)
    model.eval()

    return model


def test_artifacts_exist():
    assert ORIGINAL_PATH.is_file()
    assert SECURE_PATH.is_file()


def test_tensor_equivalence():
    original = load_original_model().state_dict()
    secure = load_secure_model().state_dict()

    assert original.keys() == secure.keys()

    for name in original:
        assert original[name].shape == secure[name].shape
        assert original[name].dtype == secure[name].dtype
        assert torch.equal(original[name], secure[name])


def test_prediction_equivalence():
    torch.manual_seed(42)

    original_model = load_original_model()
    secure_model = load_secure_model()

    images = torch.rand(128, 1, 28, 28) * 2 - 1

    with torch.inference_mode():
        original_outputs = original_model(images)
        secure_outputs = secure_model(images)

    torch.testing.assert_close(
        original_outputs,
        secure_outputs,
        rtol=1e-6,
        atol=1e-7
    )

    original_predictions = original_outputs.argmax(dim=1)
    secure_predictions = secure_outputs.argmax(dim=1)

    assert torch.equal(
        original_predictions,
        secure_predictions
    )


def test_secure_model_output_shape():
    model = load_secure_model()

    images = torch.zeros(16, 1, 28, 28)

    with torch.inference_mode():
        outputs = model(images)

    assert outputs.shape == (16, 10)
    assert torch.isfinite(outputs).all()
