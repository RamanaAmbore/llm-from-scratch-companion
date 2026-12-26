# Companion tests for "Build a Large Language Model (From Scratch)" by Sebastian Raschka.
# They exercise the author's package (llms_from_scratch) and are not part of the upstream repo.

from pathlib import Path

import tiktoken
import torch

from llms_from_scratch.ch02 import GPTDatasetV1, create_dataloader_v1

TEXT_PATH = (Path(__file__).resolve().parents[1] / "LLMs-from-scratch"
             / "ch02" / "01_main-chapter-code" / "the-verdict.txt")


def load_text():
    return TEXT_PATH.read_text(encoding="utf-8")


def test_tokenizer_roundtrip():
    tokenizer = tiktoken.get_encoding("gpt2")
    text = "Hello, do you like tea? <|endoftext|> In the sunlit terraces"
    ids = tokenizer.encode(text, allowed_special={"<|endoftext|>"})
    assert 50256 in ids  # <|endoftext|> maps to a single token
    assert tokenizer.decode(ids) == text


def test_dataset_targets_are_inputs_shifted_by_one():
    tokenizer = tiktoken.get_encoding("gpt2")
    dataset = GPTDatasetV1(load_text(), tokenizer, max_length=4, stride=2)
    assert len(dataset) > 0
    for i in range(min(len(dataset), 20)):
        x, y = dataset[i]
        assert x.shape == y.shape == (4,)
        assert torch.equal(x[1:], y[:-1])


def test_dataset_stride_overlap():
    tokenizer = tiktoken.get_encoding("gpt2")
    dataset = GPTDatasetV1(load_text(), tokenizer, max_length=4, stride=2)
    assert torch.equal(dataset[0][0][2:], dataset[1][0][:2])


def test_dataloader_batch_shapes_and_embeddings():
    loader = create_dataloader_v1(
        load_text(), batch_size=8, max_length=4, stride=4, shuffle=False
    )
    x, y = next(iter(loader))
    assert x.shape == y.shape == (8, 4)

    tok_emb = torch.nn.Embedding(50257, 256)
    pos_emb = torch.nn.Embedding(4, 256)
    out = tok_emb(x) + pos_emb(torch.arange(4))
    assert out.shape == (8, 4, 256)
