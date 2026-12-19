"""Local CPU embedding service.

The model is loaded lazily on the first embedding call, so importing this
module or starting the API does not download or compile the model. Only the
OpenVINO runtime and the tokenizers library are needed at import time.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Sequence

import numpy as np
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from app.core.config import get_settings

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 384

_lock = threading.Lock()
_state: dict[str, object] = {"loaded": False, "compiled": None, "tokenizer": None}


def _cache_dir() -> str | None:
    settings = get_settings()
    if settings.embedding_cache_dir:
        return settings.embedding_cache_dir
    return os.environ.get("HF_HOME")


def _load() -> None:
    """Download (if needed) and compile the model. Called under ``_lock``."""
    if _state["loaded"]:
        return
    settings = get_settings()
    model_id = settings.embedding_model
    cache_dir = _cache_dir()
    onnx_path = hf_hub_download(
        repo_id=model_id, filename="onnx/model.onnx", cache_dir=cache_dir
    )
    tokenizer_path = hf_hub_download(
        repo_id=model_id, filename="tokenizer.json", cache_dir=cache_dir
    )

    import openvino as ov

    core = ov.Core()
    model = core.read_model(onnx_path)
    compiled = core.compile_model(model, "CPU")

    tokenizer = Tokenizer.from_file(tokenizer_path)
    # tokenizers 0.x exposes ``enable_*`` helpers; 1.x uses properties.
    if hasattr(tokenizer, "enable_padding"):
        tokenizer.enable_padding(pad_id=0, pad_token="<pad>")
        tokenizer.enable_truncation(max_length=settings.embedding_max_length)
    else:
        from tokenizers import Padding, Truncation

        tokenizer.padding = Padding(pad_id=0, pad_token="<pad>")
        tokenizer.truncation = Truncation(
            max_length=settings.embedding_max_length
        )

    _state["compiled"] = compiled
    _state["tokenizer"] = tokenizer
    _state["loaded"] = True
    logger.info("Loaded embedding model %s", model_id)


def _ensure_loaded() -> None:
    if not _state["loaded"]:
        with _lock:
            if not _state["loaded"]:
                _load()


def is_loaded() -> bool:
    """Whether the model has been loaded into memory."""
    return bool(_state["loaded"])


def _embed(texts: Sequence[str]) -> list[list[float]]:
    if not texts:
        return []
    _ensure_loaded()
    tokenizer = _state["tokenizer"]
    compiled = _state["compiled"]
    assert tokenizer is not None and compiled is not None

    encoding = tokenizer.encode_batch(list(texts))
    ids = np.array([e.ids for e in encoding], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encoding], dtype=np.int64)

    outputs = compiled({"input_ids": ids, "attention_mask": mask})
    hidden = outputs[compiled.outputs[0]]  # [batch, seq, dim]

    mask_f = mask[:, :, None].astype(np.float32)
    pooled = (hidden * mask_f).sum(axis=1) / mask_f.sum(axis=1).clip(min=1e-9)
    norms = np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)
    normalized = pooled / norms

    return [row.tolist() for row in normalized]


def embed_documents(texts: Sequence[str]) -> list[list[float]]:
    """Embed a batch of documents. Returns L2-normalized 384-dim vectors."""
    return _embed(texts)


def embed_query(text: str) -> list[float]:
    """Embed a single query string. Returns an L2-normalized 384-dim vector."""
    result = _embed([text])
    if not result:
        return [0.0] * EMBEDDING_DIM
    return result[0]


def reset() -> None:
    """Clear the cached model. Intended for tests only."""
    with _lock:
        _state["loaded"] = False
        _state["compiled"] = None
        _state["tokenizer"] = None
