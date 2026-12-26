# Companion tests for "Build a Large Language Model (From Scratch)" by Sebastian Raschka.
# They exercise the author's package (llms_from_scratch) and are not part of the upstream repo.

import pytest
import torch

from llms_from_scratch.ch03 import (
    CausalAttention,
    MultiHeadAttention,
    MultiHeadAttentionWrapper,
    PyTorchMultiHeadAttention,
    SelfAttention_v1,
    SelfAttention_v2,
)

D_IN, D_OUT, CTX = 16, 8, 10


def test_self_attention_shapes():
    x = torch.rand(5, D_IN)
    assert SelfAttention_v1(D_IN, D_OUT)(x).shape == (5, D_OUT)
    assert SelfAttention_v2(D_IN, D_OUT)(x).shape == (5, D_OUT)


def test_v1_matches_v2_with_shared_weights():
    torch.manual_seed(123)
    v1, v2 = SelfAttention_v1(D_IN, D_OUT), SelfAttention_v2(D_IN, D_OUT)
    v1.W_query.data = v2.W_query.weight.data.T.clone()
    v1.W_key.data = v2.W_key.weight.data.T.clone()
    v1.W_value.data = v2.W_value.weight.data.T.clone()
    x = torch.rand(5, D_IN)
    assert torch.allclose(v1(x), v2(x), atol=1e-6)


def test_causal_attention_shape():
    x = torch.rand(2, 6, D_IN)
    assert CausalAttention(D_IN, D_OUT, CTX, 0.0)(x).shape == (2, 6, D_OUT)


def test_wrapper_concatenates_heads():
    x = torch.rand(2, 6, D_IN)
    out = MultiHeadAttentionWrapper(D_IN, D_OUT, CTX, 0.0, num_heads=2)(x)
    assert out.shape == (2, 6, 2 * D_OUT)


@pytest.mark.parametrize("make", [
    lambda: MultiHeadAttention(D_IN, D_OUT, CTX, dropout=0.0, num_heads=2),
    lambda: PyTorchMultiHeadAttention(D_IN, D_OUT, num_heads=2),
])
def test_multihead_shape_and_causality(make):
    torch.manual_seed(123)
    mha = make().eval()
    x = torch.rand(2, 6, D_IN)
    out = mha(x)
    assert out.shape == (2, 6, D_OUT)

    # Causal: changing the last token must not affect earlier positions
    x2 = x.clone()
    x2[:, -1] += 1.0
    out2 = mha(x2)
    assert torch.allclose(out[:, :-1], out2[:, :-1], atol=1e-6)
    assert not torch.allclose(out[:, -1], out2[:, -1])


def test_multihead_shorter_sequence_than_context():
    mha = MultiHeadAttention(D_IN, D_OUT, CTX, dropout=0.0, num_heads=2)
    assert mha(torch.rand(1, 3, D_IN)).shape == (1, 3, D_OUT)
