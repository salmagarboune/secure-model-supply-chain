import hashlib
import os
import math
from pathlib import Path
from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from safetensors.torch import load_file

from model import FashionCNN


MODEL_NAME = "fashion-cnn"
MODEL_VERSION = "1.2.0"

MODEL_PATH = Path(
    os.getenv(
        "MODEL_PATH",
        "/models/fashion_cnn.safetensors"
    )
)

CLASSES = [
    "T-shirt/top",
    "Trouser",
    "Pullover",
    "Dress",
    "Coat",
    "Sandal",
    "Shirt",
    "Sneaker",
    "Bag",
    "Ankle boot"
]

model = None

torch.set_num_threads(1)


@asynccontextmanager
async def lifespan(app: FastAPI):

    global model

    if not MODEL_PATH.is_file():
        raise RuntimeError("Model artifact missing")

    if MODEL_PATH.suffix != ".safetensors":
        raise RuntimeError("Unsupported model format")

    if MODEL_PATH.stat().st_size > 10_000_000:
        raise RuntimeError("Model artifact too large")
    expected_hash = os.getenv(
        "EXPECTED_MODEL_SHA256"
    )

    if not expected_hash:
        raise RuntimeError(
            "Expected model SHA-256 is missing"
        )

    actual_hash = hashlib.sha256(
        MODEL_PATH.read_bytes()
    ).hexdigest()

    if actual_hash != expected_hash:
        raise RuntimeError(
            "Model SHA-256 verification failed"
        )

    print("[PASS] Runtime model integrity")
    weights = load_file(
        str(MODEL_PATH),
        device="cpu"
    )

    candidate = FashionCNN()
    expected = candidate.state_dict()

    if weights.keys() != expected.keys():
        raise RuntimeError("Invalid tensor names")

    for name, tensor in weights.items():

        if tensor.shape != expected[name].shape:
            raise RuntimeError("Invalid tensor shape")

        if tensor.dtype != expected[name].dtype:
            raise RuntimeError("Invalid tensor type")

        if not torch.isfinite(tensor).all():
            raise RuntimeError("Non-finite model weights")

    candidate.load_state_dict(
        weights,
        strict=True
    )

    candidate.eval()
    model = candidate

    print("Safetensors model loaded successfully")

    yield

    model = None


app = FastAPI(
    title="Secure Fashion-MNIST Inference",
    version=MODEL_VERSION,
    lifespan=lifespan
)


class InferenceInput(BaseModel):
    name: str
    shape: list[int]
    datatype: str
    data: list[float]


class InferenceRequest(BaseModel):
    id: str | None = None
    inputs: list[InferenceInput]


@app.get("/v2")
def server_metadata():

    return {
        "name": "secure-fashion-inference",
        "version": MODEL_VERSION,
        "extensions": []
    }


@app.get("/v2/health/live")
def liveness():

    return {"live": True}


@app.get("/v2/health/ready")
def readiness():

    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Model not ready"
        )

    return {"ready": True}


@app.get("/v2/models/fashion-cnn/ready")
def model_readiness():

    return readiness()


@app.get("/v2/models/fashion-cnn")
def model_metadata():

    return {
        "name": MODEL_NAME,
        "versions": [MODEL_VERSION],
        "platform": "pytorch",
        "inputs": [
            {
                "name": "image",
                "datatype": "FP32",
                "shape": [-1, 1, 28, 28]
            }
        ],
        "outputs": [
            {
                "name": "probabilities",
                "datatype": "FP32",
                "shape": [-1, 10]
            }
        ]
    }


@app.post("/v2/models/fashion-cnn/infer")
def predict(request: InferenceRequest):

    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Model not ready"
        )

    if len(request.inputs) != 1:
        raise HTTPException(
            status_code=400,
            detail="Exactly one input required"
        )

    item = request.inputs[0]

    if item.name != "image" or item.datatype != "FP32":
        raise HTTPException(
            status_code=400,
            detail="Invalid input name or datatype"
        )

    if (
        len(item.shape) != 4
        or item.shape[1:] != [1, 28, 28]
        or not 1 <= item.shape[0] <= 16
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid input shape"
        )

    batch_size = item.shape[0]

    if len(item.data) != batch_size * 784:
        raise HTTPException(
            status_code=400,
            detail="Invalid number of pixels"
        )

    if not all(
        math.isfinite(value) and 0 <= value <= 1
        for value in item.data
    ):
        raise HTTPException(
            status_code=400,
            detail="Pixels must be finite and in [0, 1]"
        )

    images = torch.tensor(
        item.data,
        dtype=torch.float32
    ).reshape(item.shape)

    with torch.inference_mode():

        logits = model(images)

        probabilities = torch.softmax(
            logits,
            dim=1
        )

    if not torch.isfinite(probabilities).all():
        raise HTTPException(
            status_code=500,
            detail="Invalid model output"
        )

    response = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "outputs": [
            {
                "name": "probabilities",
                "shape": [batch_size, 10],
                "datatype": "FP32",
                "data": probabilities.flatten().tolist()
            }
        ]
    }

    if request.id is not None:
        response["id"] = request.id

    return response
