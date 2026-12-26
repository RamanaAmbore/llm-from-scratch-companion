# Code outline of the author's repository
<!-- generated from rasbt/LLMs-from-scratch commit 5c08640. Refresh: python server.py --refresh-outline -->
Author's code version: 5c08640

Cell numbers count every notebook cell from 1. Section numbers are the book's own.

## Chapter 2: Working with text data  (ch02/01_main-chapter-code/)
Notebooks: ch02.ipynb, dataloader.ipynb, exercise-solutions.ipynb
Bonus folders (beyond the book): 02_bonus_bytepair-encoder, 03_bonus_embedding-vs-matmul, 04_bonus_dataloader-intuition, 05_bpe-from-scratch, 06_bonus_simple-tokenizer-v3, 07_bonus_efficient-data-loader
Sections of ch02.ipynb:
  - 2.1 Understanding word embeddings (cell 7)
  - 2.2 Tokenizing text (cell 13)
  - 2.3 Converting tokens into token IDs (cell 33): class SimpleTokenizerV1
  - 2.4 Adding special context tokens (cell 52): class SimpleTokenizerV2
  - 2.5 BytePair encoding (cell 70)
  - 2.6 Data sampling with a sliding window (cell 79): class GPTDatasetV1, def create_dataloader_v1
  - 2.7 Creating token embeddings (cell 104)
  - 2.8 Encoding word positions (cell 121)

## Chapter 3: Coding attention mechanisms  (ch03/01_main-chapter-code/)
Notebooks: ch03.ipynb, multihead-attention.ipynb, exercise-solutions.ipynb
Bonus folders (beyond the book): 02_bonus_efficient-multihead-attention, 03_understanding-buffers
Sections of ch03.ipynb:
  - 3.1 The problem with modeling long sequences (cell 8)
  - 3.2 Capturing data dependencies with attention mechanisms (cell 13)
  - 3.3 Attending to different parts of the input with self-attention (cell 18)
  - 3.3.1 A simple self-attention mechanism without trainable weights (cell 19): def softmax_naive
  - 3.3.2 Computing attention weights for all input tokens (cell 42)
  - 3.4 Implementing self-attention with trainable weights (cell 59)
  - 3.4.1 Computing the attention weights step by step (cell 62)
  - 3.4.2 Implementing a compact SelfAttention class (cell 85): class SelfAttention_v1, class SelfAttention_v2
  - 3.5 Hiding future words with causal attention (cell 92)
  - 3.5.1 Applying a causal attention mask (cell 95)
  - 3.5.2 Masking additional attention weights with dropout (cell 112)
  - 3.5.3 Implementing a compact causal self-attention class (cell 119): class CausalAttention
  - 3.6 Extending single-head attention to multi-head attention (cell 125)
  - 3.6.1 Stacking multiple single-head attention layers (cell 126): class MultiHeadAttentionWrapper
  - 3.6.2 Implementing multi-head attention with weight splits (cell 130): class MultiHeadAttention

## Chapter 4: Implementing a GPT model from scratch  (ch04/01_main-chapter-code/)
Notebooks: ch04.ipynb, exercise-solutions.ipynb
- gpt.py: class GPTDatasetV1 (line 15); class MultiHeadAttention (line 55); class LayerNorm (line 114); class GELU (line 128); class FeedForward (line 139); class TransformerBlock (line 152); class GPTModel (line 185); def create_dataloader_v1 (line 37); def generate_text_simple (line 210); def main (line 236)
Bonus folders (beyond the book): 02_performance-analysis, 03_kv-cache, 04_gqa, 05_mla, 06_swa, 07_moe, 08_deltanet, 09_dsa, 10_kv-sharing
Sections of ch04.ipynb:
  - 4.1 Coding an LLM architecture (cell 6): class DummyGPTModel, class DummyTransformerBlock, class DummyLayerNorm
  - 4.2 Normalizing activations with layer normalization (cell 19): class LayerNorm
  - 4.3 Implementing a feed forward network with GELU activations (cell 39): class GELU, class FeedForward
  - 4.4 Adding shortcut connections (cell 51): class ExampleDeepNeuralNetwork, def print_gradients
  - 4.5 Connecting attention and linear layers in a transformer block (cell 60): class TransformerBlock
  - 4.6 Coding the GPT model (cell 67): class GPTModel
  - 4.7 Generating text (cell 83): def generate_text_simple

## Chapter 5: Pretraining on unlabeled data  (ch05/01_main-chapter-code/)
Notebooks: ch05.ipynb, exercise-solutions.ipynb
- gpt_download.py: def download_and_load_gpt2 (line 17); def download_file (line 55); def load_gpt2_params_from_tf_ckpt (line 119)
- gpt_generate.py: def text_to_token_ids (line 21); def token_ids_to_text (line 27); def download_and_load_gpt2 (line 32); def download_file (line 62); def load_gpt2_params_from_tf_ckpt (line 91); def assign (line 120); def load_weights_into_gpt (line 126); def generate (line 187); def main (line 233)
- gpt_train.py: def text_to_token_ids (line 17); def token_ids_to_text (line 23); def calc_loss_batch (line 28); def calc_loss_loader (line 35); def evaluate_model (line 52); def generate_and_print_sample (line 61); def train_model_simple (line 75); def plot_losses (line 112); def main (line 131)
Bonus folders (beyond the book): 02_alternative_weight_loading, 03_bonus_pretraining_on_gutenberg, 04_learning_rate_schedulers, 05_bonus_hparam_tuning, 06_user_interface, 07_gpt_to_llama, 08_memory_efficient_weight_loading, 09_extending-tokenizers, 10_llm-training-speed, 11_qwen3, 12_gemma3, 13_olmo3, 14_ch05_with_other_llms, 15_tiny-aya, 16_qwen3.5, 17_gemma4, 18_muon, 19_cpu_mps_differences
Sections of ch05.ipynb:
  - 5.1 Evaluating generative text models (cell 8)
  - 5.1.1 Using GPT to generate text (cell 10): def text_to_token_ids, def token_ids_to_text
  - 5.1.2 Calculating the text generation loss: cross-entropy and perplexity (cell 18)
  - 5.1.3 Calculating the training and validation set losses (cell 52): def calc_loss_batch, def calc_loss_loader
  - 5.2 Training an LLM (cell 74): def train_model_simple, def evaluate_model, def generate_and_print_sample, def plot_losses
  - 5.3 Decoding strategies to control randomness (cell 85)
  - 5.3.1 Temperature scaling (cell 89): def print_sampled_tokens, def softmax_with_temperature
  - 5.3.2 Top-k sampling (cell 105)
  - 5.3.3 Modifying the text generation function (cell 113): def generate
  - 5.4 Loading and saving model weights in PyTorch (cell 117)
  - 5.5 Loading pretrained weights from OpenAI (cell 126): def assign, def load_weights_into_gpt

## Chapter 6: Finetuning for classification  (ch06/01_main-chapter-code/)
Notebooks: ch06.ipynb, load-finetuned-model.ipynb, exercise-solutions.ipynb
- gpt_class_finetune.py: class SpamDataset (line 78); def download_and_unzip_spam_data (line 26); def create_balanced_dataset (line 49); def random_split (line 62); def calc_accuracy_loader (line 126); def calc_loss_batch (line 149); def calc_loss_loader (line 156); def evaluate_model (line 173); def train_classifier_simple (line 182); def plot_values (line 220)
- gpt_download.py: def download_and_load_gpt2 (line 15); def download_file (line 47); def load_gpt2_params_from_tf_ckpt (line 126)
Bonus folders (beyond the book): 02_bonus_additional-experiments, 03_bonus_imdb-classification, 04_user_interface
Sections of ch06.ipynb:
  - 6.1 Different categories of finetuning (cell 5)
  - 6.2 Preparing the dataset (cell 11): def download_and_unzip_spam_data, def create_balanced_dataset, def random_split
  - 6.3 Creating data loaders (cell 26): class SpamDataset
  - 6.4 Initializing a model with pretrained weights (cell 42)
  - 6.5 Adding a classification head (cell 51)
  - 6.6 Calculating the classification loss and accuracy (cell 71): def calc_accuracy_loader, def calc_loss_batch, def calc_loss_loader
  - 6.7 Finetuning the model on supervised data (cell 92): def train_classifier_simple, def evaluate_model, def plot_values
  - 6.8 Using the LLM as a spam classifier (cell 108): def classify_review

## Chapter 7: Finetuning to follow instructions  (ch07/01_main-chapter-code/)
Notebooks: ch07.ipynb, load-finetuned-model.ipynb, exercise-solutions.ipynb
- exercise_experiments.py: class InstructionDataset (line 37); class InstructionDatasetWithMasking (line 58); class InstructionDatasetPhi (line 87); class LinearWithLoRA (line 112); class LoRALayer (line 124); def replace_linear_with_lora (line 142); def custom_collate_fn (line 152); def custom_collate_with_masking_fn (line 195); def download_and_load_file (line 241); def format_input_phi (line 258); def format_input (line 268); def plot_losses (line 280); def main (line 302)
- gpt_download.py: def download_and_load_gpt2 (line 16); def download_file (line 48); def load_gpt2_params_from_tf_ckpt (line 95)
- gpt_instruction_finetuning.py: class InstructionDataset (line 35); def custom_collate_fn (line 56); def download_and_load_file (line 99); def format_input (line 113); def plot_losses (line 125); def main (line 147)
- ollama_evaluate.py: def query_model (line 14); def check_if_running (line 42); def format_input (line 51); def main (line 63); def generate_model_scores (line 79)
Bonus folders (beyond the book): 02_dataset-utilities, 03_model-evaluation, 04_preference-tuning-with-dpo, 05_dataset-generation, 06_user_interface
Sections of ch07.ipynb:
  - 7.1 Introduction to instruction finetuning (cell 5)
  - 7.2 Preparing a dataset for supervised instruction finetuning (cell 9): def download_and_load_file, def format_input
  - 7.3 Organizing data into training batches (cell 27): class InstructionDataset, def custom_collate_draft_1, def custom_collate_draft_2, def custom_collate_fn
  - 7.4 Creating data loaders for an instruction dataset (cell 57)
  - 7.5 Loading a pretrained LLM (cell 72)
  - 7.6 Finetuning the LLM on instruction data (cell 83)
  - 7.7 Extracting and saving responses (cell 94)
  - 7.8 Evaluating the finetuned LLM (cell 104): def check_if_running, def format_input, def query_model, def generate_model_scores
  - 7.9 Conclusions (cell 125)
  - 7.9.1 What's next (cell 126)
  - 7.9.2 Staying up to date in a fast-moving field (cell 127)
  - 7.9.3 Final words (cell 128)

## Library: pkg/llms_from_scratch/
- appendix_a.py: class NeuralNetwork (line 10); class ToyDataset (line 33)
- appendix_d.py: (functions)
- appendix_e.py: class LoRALayer (line 10); class LinearWithLoRA (line 25)
- ch02.py: class GPTDatasetV1 (line 11)
- ch03.py: class SelfAttention_v1 (line 10); class SelfAttention_v2 (line 32); class CausalAttention (line 52); class MultiHeadAttentionWrapper (line 86); class MultiHeadAttention (line 98); class PyTorchMultiHeadAttention (line 159)
- ch04.py: class LayerNorm (line 11); class GELU (line 25); class FeedForward (line 36); class TransformerBlock (line 49); class GPTModel (line 82); class FeedForwardFast (line 137); class TransformerBlockFast (line 150); class GPTModelFast (line 182)
- ch05.py: (functions)
- ch06.py: class SpamDataset (line 71)
- ch07.py: class InstructionDataset (line 69)
- generate.py: (functions)
- llama3.py: class Llama3Model (line 53); class TransformerBlock (line 92); class FeedForward (line 122); class GroupedQueryAttention (line 136); class Llama3Tokenizer (line 331); class ChatFormat (line 375); class GroupedQueryAttentionFast (line 431); class TransformerBlockFast (line 480); class Llama3ModelFast (line 514)
- qwen3.py: class Qwen3Model (line 123); class TransformerBlock (line 165); class FeedForward (line 199); class MoEFeedForward (line 213); class GroupedQueryAttention (line 266); class RMSNorm (line 427); class Qwen3Tokenizer (line 575)
- utils.py: (functions)
