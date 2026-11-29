"""Compare an ONNX logistic head against scikit-learn on shared TF-IDF features."""

import json
from pathlib import Path
from time import perf_counter

import numpy as np

from livelens.ai.models import catalogue, classical
from livelens.ai.training import dataset, log_result, subset


def optimize(config, output: Path):
    import onnx
    import onnxruntime as ort
    from onnx import TensorProto, helper, numpy_helper

    model, manifest = classical(config)
    if model is None:
        raise ValueError("Fit the classical champion before exporting its numeric head")
    estimator = model.named_steps["model"]
    weights = estimator.coef_.T.astype("float32")
    bias = estimator.intercept_.astype("float32")
    graph = helper.make_graph(
        [
            helper.make_node("Gemm", ["features", "weights", "bias"], ["logits"]),
            helper.make_node("Softmax", ["logits"], ["probabilities"], axis=1),
        ],
        "livelens-logistic-head",
        [helper.make_tensor_value_info("features", TensorProto.FLOAT, [None, len(weights)])],
        [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [None, 3])],
        [numpy_helper.from_array(weights, "weights"), numpy_helper.from_array(bias, "bias")],
    )
    converted = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=10)
    onnx.checker.check_model(converted)
    filename = config.root / "models" / f"logistic-{manifest['version']}-head.onnx"
    onnx.save(converted, filename)
    options = ort.SessionOptions()
    options.intra_op_num_threads = config.threads
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(filename), options, providers=["CPUExecutionProvider"])
    rows, _ = dataset(config.root, catalogue()["tweeteval"], False)
    test = subset(rows["test"], manifest.get("test", 600), manifest["seed"])
    texts, gold = zip(*test, strict=True)
    classic, compiled, times_base, times_onnx = [], [], [], []
    for index in range(0, len(test), config.batch_size):
        features = model.named_steps["tfidf"].transform(texts[index : index + config.batch_size])
        dense = features.toarray().astype("float32")
        start = perf_counter()
        classic.extend(estimator.predict_proba(features))
        times_base.append((perf_counter() - start) * 1000)
        start = perf_counter()
        compiled.extend(session.run(None, {"features": dense})[0])
        times_onnx.append((perf_counter() - start) * 1000)
    classic, compiled = np.array(classic), np.array(compiled)
    result = {
        "examples": len(test),
        "batch_size": config.batch_size,
        "weights_bytes": weights.nbytes + bias.nbytes,
        "onnx_bytes": filename.stat().st_size,
        "original_accuracy": float(np.mean(classic.argmax(1) == gold)),
        "onnx_accuracy": float(np.mean(compiled.argmax(1) == gold)),
        "prediction_agreement": float(np.mean(classic.argmax(1) == compiled.argmax(1))),
        "max_absolute_probability_error": float(np.max(np.abs(classic - compiled))),
        "scikit_head_p50_batch_ms": float(np.median(times_base)),
        "scikit_head_p95_batch_ms": float(np.quantile(times_base, 0.95)),
        "onnx_head_p50_batch_ms": float(np.median(times_onnx)),
        "onnx_head_p95_batch_ms": float(np.quantile(times_onnx, 0.95)),
        "scope": "Numeric heads only; excludes shared text vectorization, densification, and calibration",
    }
    result["run_id"] = log_result(
        config, "onnx-optimization", {"model_version": manifest["version"]}, result, filename
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
