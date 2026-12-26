# Project context for the tutor (read by the Ask tab; edit freely)

## What the learner is doing
They are working through "Build a Large Language Model (From Scratch)" by Sebastian Raschka using the author's
public code repository (Apache 2.0), cloned in the current directory. The dashboard they use is an unofficial companion.

## How the book is organised (three stages)
1. Foundations: Ch 2 text data (tokenizing, byte-pair encoding, sliding-window dataloader, embeddings), Ch 3 attention
   (self-attention, causal mask, multi-head), Ch 4 the GPT model (layer norm, GELU, feed-forward, residual connections,
   transformer block, text generation).
2. Pretraining: Ch 5 (cross-entropy loss, training loop, temperature and top-k sampling, loading OpenAI GPT-2 weights).
3. Finetuning: Ch 6 classification (spam detector), Ch 7 instruction following (and evaluation with Ollama).
Appendices: A PyTorch intro, D training-loop extras (warmup, cosine decay, gradient clipping), E LoRA.

## How the code is organised
- `chNN/01_main-chapter-code/` holds the book's own code: a notebook that mirrors the chapter, an `exercise-solutions.ipynb`,
  and condensed `.py` scripts (for example `gpt.py`, `gpt_train.py`, `gpt_generate.py`, `gpt_class_finetune.py`,
  `gpt_instruction_finetuning.py`). `previous_chapters.py` repeats earlier chapters' code so a script runs on its own.
- Every other folder in a chapter (`02_...`, `03_...`) is optional bonus material beyond the book (KV cache, GQA, MoE,
  Llama/Qwen/Gemma ports, DPO, and so on). Say so when a question is about those.
- `pkg/llms_from_scratch/` is the same code packaged as an importable library (`ch02.py` to `ch07.py`, plus `llama3.py`,
  `qwen3.py`) with its tests in `pkg/llms_from_scratch/tests/`.
- GPT-2 small (124M) uses: vocab 50257, context length 1024, embedding dim 768, 12 heads, 12 layers.

## Things that often confuse learners (explain these well)
- Targets are the inputs shifted by one token; the loss is next-token prediction.
- The causal mask sets future positions to -inf before softmax; attention scores are scaled by sqrt(head dimension).
- Multi-head attention splits d_out across heads (d_out must be divisible by num_heads).
- An untrained model produces gibberish; the same code with pretrained weights does not.
- Chapters 5 to 7 download GPT-2 weights and datasets the first time; finetuning is slow without a GPU.

## How to answer
- Prefer the repo's actual code: find the exact class or function and cite `path:line`.
- Explain the idea first, then show the code that implements it, then give one small experiment to try.
- If the learner includes book pages, use them for context but explain in your own words; do not reproduce passages.
- Be honest about version differences: the repository is updated by the author and may differ slightly from the printed book.
