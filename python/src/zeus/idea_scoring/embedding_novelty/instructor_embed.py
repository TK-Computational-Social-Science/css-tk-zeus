"""Faithful local re-implementation of the INSTRUCTOR encoder used to build
`Qdrant/arxiv-abstracts-instructorxl-embeddings`.

Reference implementation: xlang-ai/instructor-embedding (repo
InstructorEmbedding/instructor.py, classes INSTRUCTOR / INSTRUCTORTransformer /
INSTRUCTORPooling), applied to `hkunlp/instructor-xl` with the instruction
`Represent the Research Paper abstract for retrieval; Input:`.

Behaviour reproduced exactly:
  * input string = instruction + text (no separator), tokenized with the T5
    tokenizer (which appends an EOS token), padding to max_seq_length (512),
    truncated to max_seq_length;
  * a separate tokenization of the instruction alone provides an
    "instruction mask": its attention mask with the first column dropped
    (the original code's `[:, 1:]` "omit the end_token" step), left-aligned
    onto the combined sequence, inverted;
  * mean pooling over (attention_mask * instruction_mask) — i.e. the
    instruction's content tokens are EXCLUDED from the pool;
  * linear Dense projection 1024 -> 768 (no bias, weights from
    2_Dense/pytorch_model.bin);
  * L2 normalization.

Local only: torch on CPU, no network calls.
"""
from __future__ import annotations

import os

import numpy as np
import torch
from torch import nn
from transformers import AutoTokenizer, T5EncoderModel


class InstructorXL:
    def __init__(self, model_path: str, max_seq_length: int = 512, batch_size: int = 16):
        self.max_seq_length = max_seq_length
        self.batch_size = batch_size
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = T5EncoderModel.from_pretrained(model_path)
        self.dense = nn.Linear(1024, 768, bias=False)
        sd = torch.load(os.path.join(model_path, "2_Dense", "pytorch_model.bin"),
                        map_location="cpu", weights_only=True)
        sd = {k.removeprefix("linear."): v for k, v in sd.items()}
        self.dense.load_state_dict(sd)
        self.model.eval()

    def _features(self, pairs: list[list[str]]):
        combined = [f"{i}{t}" for i, t in pairs]
        instrs = [i for i, _ in pairs]
        input_features = self.tokenizer(
            combined, padding="max_length", truncation="longest_first",
            max_length=self.max_seq_length, return_tensors="pt",
        )
        instr_features = self.tokenizer(
            instrs, padding="max_length", truncation="longest_first",
            max_length=self.max_seq_length, return_tensors="pt",
        )
        # mirrors INSTRUCTOR.prepare_input_features exactly
        ia = instr_features["attention_mask"][:, 1:]  # omit the end_token column
        expanded = torch.zeros(input_features["attention_mask"].shape, dtype=torch.int64)
        expanded[: ia.size(0), : ia.size(1)] = ia
        input_features["instruction_mask"] = 1 - expanded  # 1 => input-text token
        return input_features

    @torch.no_grad()
    def encode(self, pairs: list[list[str]]) -> np.ndarray:
        """pairs: list of [instruction, text] -> (n, 768) float32, L2-normalized."""
        out = []
        for start in range(0, len(pairs), self.batch_size):
            feats = self._features(pairs[start:start + self.batch_size])
            hidden = self.model(
                input_ids=feats["input_ids"],
                attention_mask=feats["attention_mask"],
            ).last_hidden_state
            mask = (feats["attention_mask"] * feats["instruction_mask"]).float()
            mask_exp = mask.unsqueeze(-1).expand(hidden.size()).float()
            pooled = (hidden * mask_exp).sum(1) / torch.clamp(mask.sum(1).unsqueeze(-1), min=1e-9)
            pooled = self.dense(pooled)
            pooled = torch.nn.functional.normalize(pooled, p=2, dim=1)
            out.append(pooled.numpy())
        return np.concatenate(out, axis=0).astype(np.float32)
