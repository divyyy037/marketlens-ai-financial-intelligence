"""Local headline sentiment inference with a pinned ONNX FinBERT snapshot."""

import json
from pathlib import Path

import numpy as np
import requests

REVISION = "8f269abebfdd9009d7d9b5e96af7e5c6bfe50b20"
MODEL = "Xenova/finbert"
ROOT = Path(__file__).resolve().parents[3]


def asset(name):
    path = ROOT / "data/models" / REVISION / name
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        tmp = path.with_suffix(".part")
        with requests.get(
            f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}",
            timeout=(10, 90),
            stream=True,
        ) as response:
            response.raise_for_status()
            with tmp.open("wb") as out:
                for chunk in response.iter_content(1024 * 1024):
                    out.write(chunk)
        tmp.replace(path)
    return path


def classify(titles):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    labels = json.loads(asset("config.json").read_text())["id2label"]
    tokenizer = Tokenizer.from_file(str(asset("tokenizer.json")))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        str(asset("onnx/model.onnx")), options, providers=["CPUExecutionProvider"]
    )
    for i in range(0, len(titles), 16):
        batch = tokenizer.encode_batch(titles[i : i + 16])
        fields = {
            "input_ids": "ids",
            "attention_mask": "attention_mask",
            "token_type_ids": "type_ids",
        }
        inputs = {
            v.name: np.asarray([getattr(item, fields[v.name]) for item in batch], dtype=np.int64)
            for v in session.get_inputs()
        }
        for logits in session.run(None, inputs)[0]:
            weights = np.exp(logits - logits.max())
            yield {
                labels[str(j)].lower(): round(float(p), 5)
                for j, p in enumerate(weights / weights.sum())
            }
