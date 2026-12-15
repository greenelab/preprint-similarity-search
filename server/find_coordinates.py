"""Inference only, using the checked-in SAUCIE encoder weights."""
from pathlib import Path

import numpy as np

MODEL = Path(__file__).with_name("saucie_model")
LAYERS = ("encoder0", "encoder1", "encoder2", "embedding")


def load_encoder():
    with np.load(MODEL / "encoder.npz", allow_pickle=False) as weights:
        return [(weights[name + "/kernel"], weights[name + "/bias"]) for name in LAYERS]


def project(vectors, layers):
    values = np.asarray(vectors, dtype=np.float32)
    for kernel, bias in layers[:-1]:
        values = values @ kernel + bias
        values = np.maximum(values, 0.2 * values)
    kernel, bias = layers[-1]
    return values @ kernel + bias


def get_coordinates(query_vector):
    x, y = project(query_vector, load_encoder())[0]
    return {"x": float(x), "y": float(y)}
