"""Tests for the local embedding service."""

import numpy as np
import pytest

from app.services import embeddings as emb


class _Enc:
    def __init__(self, ids, mask):
        self.ids = ids
        self.attention_mask = mask


class _Tokenizer:
    def encode_batch(self, texts):
        out = []
        for text in texts:
            n = max(1, len(text.split()))
            # Pad to a fixed length so the batch stacks (mirrors the real tokenizer).
            ids = list(range(n)) + [0] * (4 - n)
            mask = [1] * n + [0] * (4 - n)
            out.append(_Enc(ids, mask))
        return out


class _Compiled:
    def __init__(self, dim=emb.EMBEDDING_DIM):
        self.dim = dim
        self.outputs = [object()]

    def __call__(self, inputs):
        batch = inputs["input_ids"].shape[0]
        seq = inputs["input_ids"].shape[1]
        arr = np.ones((batch, seq, self.dim), dtype=np.float32)
        return {self.outputs[0]: arr}


@pytest.fixture(autouse=True)
def _reset_state():
    emb.reset()
    yield
    emb.reset()


def test_dim_constant():
    assert emb.EMBEDDING_DIM == 384


def test_lazy_not_loaded_initially():
    assert emb.is_loaded() is False


def test_empty_input_returns_empty():
    assert emb.embed_documents([]) == []
    # embed_query with empty still returns a vector of the right size
    # (only reachable with a loaded model, so check via fake below)


def test_embed_documents_shape_and_normalization(monkeypatch):
    emb._state["loaded"] = True
    emb._state["tokenizer"] = _Tokenizer()
    compiled = _Compiled()
    emb._state["compiled"] = compiled

    vectors = emb.embed_documents(["hello world", "foo bar baz"])
    assert len(vectors) == 2
    for v in vectors:
        assert len(v) == emb.EMBEDDING_DIM
        norm = float(np.linalg.norm(v))
        assert abs(norm - 1.0) < 1e-5


def test_embed_query_returns_single_vector(monkeypatch):
    emb._state["loaded"] = True
    emb._state["tokenizer"] = _Tokenizer()
    emb._state["compiled"] = _Compiled()

    v = emb.embed_query("reset password")
    assert isinstance(v, list)
    assert len(v) == emb.EMBEDDING_DIM
    assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-5


def test_reset_clears_state():
    emb._state["loaded"] = True
    emb._state["tokenizer"] = _Tokenizer()
    emb._state["compiled"] = _Compiled()
    emb.reset()
    assert emb.is_loaded() is False
    assert emb._state["compiled"] is None
    assert emb._state["tokenizer"] is None
