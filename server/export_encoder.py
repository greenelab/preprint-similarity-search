"""Maintainer tool. Regenerate from the reviewed repository checkpoint only.

Use a separate environment with TensorFlow 2.22.0. Neither serving nor the
monthly updater needs TensorFlow or imports a serialized computation graph.
"""
import numpy as np
import tensorflow as tf

from find_coordinates import LAYERS, MODEL, project


def main():
    prefix = str(MODEL / "SAUCIE")
    checkpoint = tf.train.load_checkpoint(prefix)
    weights = {
        name + suffix: checkpoint.get_tensor(name + suffix)
        for name in LAYERS for suffix in ("/kernel", "/bias")
    }
    layers = [(weights[n + "/kernel"], weights[n + "/bias"]) for n in LAYERS]
    samples = np.random.default_rng(42).normal(size=(128, 300)).astype("float32")
    with tf.Graph().as_default(), tf.compat.v1.Session() as session:
        saver = tf.compat.v1.train.import_meta_graph(prefix + ".meta", clear_devices=True)
        saver.restore(session, prefix)
        expected = session.run("embeddings:0", {"x:0": samples, "is_training:0": False})
    actual = project(samples, layers)
    print("Maximum absolute coordinate difference", np.abs(actual - expected).max())
    np.testing.assert_allclose(actual, expected, rtol=1e-5, atol=1e-5)
    np.savez(MODEL / "encoder.npz", **weights)


if __name__ == "__main__":
    main()
