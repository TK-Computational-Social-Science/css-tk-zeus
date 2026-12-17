"""Backend of the scorer service for the paper scorer (a LoRA on Qwen3.5-9B-Base, run rfdt_c12_e2b): how often a
whole article will be cited by other scholarly works within 12 months, 31 classes (0, 1, ... 29, 30 or more).

    CUDA_VISIBLE_DEVICES=0 python scorer_service.py --backend paper_backend.py --port 8077

The model is loaded and the text is put to it exactly as in frank_rfdt_eval2.py (same prompt, same token cap, same
answer logits), so "logit_text" equals the evaluation's logit_text for the same article. The scorer was trained with
a prior for the journal and year of each article added to those logits. A new paper has no journal, so the prior
used here is the share of each count among all training papers (paper_base_rates.json, written by base_rates.py):
p = softmax(logit_text + log base rate). It was trained on anonymised articles without their reference lists.

PAPER_CKPT    the adapter checkpoint (default ~/frank/runs/rfdt_c12_e2b/ckpt_best.pt)
PAPER_DEVICE  which of the visible cards (default 0)
"""
import glob
import json
import os
import sys

import torch
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

sys.path.insert(0, os.path.expanduser("~/frank/simple-jev/RFDT"))
sys.path.insert(0, os.path.expanduser("~/frank/simple-jev/hf-server"))
from data import validate_record  # noqa: E402
from hf_server import PromptCompiler  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj",
           "in_proj_qkv", "in_proj_z", "in_proj_a", "in_proj_b", "out_proj"]


def load() -> dict:
    ckpt = os.path.expanduser(os.environ.get("PAPER_CKPT", "~/frank/runs/rfdt_c12_e2b/ckpt_best.pt"))
    dev = int(os.environ.get("PAPER_DEVICE", "0"))
    ck = torch.load(ckpt, map_location="cpu", weights_only=False)
    targs = ck["args"]
    repo, limit, rank = targs["repo"], targs.get("max_total_tokens", 24576), targs["lora_rank"]
    assert not targs["no_offsets"], "this checkpoint was trained without a prior: serve softmax(logit) instead"
    with open(os.path.join(targs["data"], "train.jsonl"), encoding="utf-8") as f:
        template = json.loads(f.readline())                  # the question and the template, as in training
    question = template["request"]["questions"]
    n_classes = len(question["citations"]["criteria"])
    classes = [str(i) for i in range(n_classes - 1)] + [f"{n_classes - 1}+"]
    with open(os.path.join(HERE, "paper_base_rates.json"), encoding="utf-8") as f:
        base = json.load(f)
    assert len(base["share"]) == n_classes and abs(sum(base["share"]) - 1) < 1e-6
    torch.set_num_threads(2)
    snap = glob.glob(os.path.expanduser(f"~/frank/hf/hub/models--{repo.replace('/', '--')}/snapshots/*"))[0]
    tok = AutoTokenizer.from_pretrained(snap)
    compiler = PromptCompiler(tok, max_tokens=10 ** 6, version="v1")
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=torch.float16, llm_int8_skip_modules=["lm_head", "visual"])
    model = AutoModelForCausalLM.from_pretrained(snap, quantization_config=q, dtype=torch.float16,
                                                 device_map={"": dev}, attn_implementation="sdpa")
    model = get_peft_model(model, LoraConfig(r=rank, lora_alpha=2 * rank, lora_dropout=0.0, target_modules=TARGETS,
                                             task_type="CAUSAL_LM"))
    res = set_peft_model_state_dict(model, ck["lora"])
    assert not getattr(res, "unexpected_keys", []), "checkpoint does not match the adapter"
    model.eval()
    log_base = torch.tensor(base["share"], device=f"cuda:{dev}", dtype=torch.float32).log()
    name = (f"paper scorer {os.path.basename(os.path.dirname(ckpt))}/{os.path.basename(ckpt)} (LoRA on {repo}); "
            f"journal unknown: base rates of {base['n']} training papers")
    print(f"loaded {name}: {len(ck['lora'])} tensors, token cap {limit}", flush=True)

    def record(text: str) -> dict:
        return {"id": "paper", "group_id": "paper", "template_version": template["template_version"],
                "request": {"model": template["request"]["model"], "state": text, "questions": question},
                "targets": {"citations": {"answer": 0}}}           # a placeholder: it is not read here

    def score(text: str) -> dict:
        core = record(text.strip())
        req, _ = validate_record(core)
        br = compiler.compile(req).branches[0]
        cut = False
        if len(br.token_ids) > limit:                              # as in frank_rfdt_eval2.py: the end is cut off
            st = tok(core["request"]["state"], add_special_tokens=False).input_ids
            keep = max(1000, len(st) - (len(br.token_ids) - limit) - 16)
            core = record(tok.decode(st[:keep]))
            req, _ = validate_record(core)
            br = compiler.compile(req).branches[0]
            cut = True
        if len(br.output_ids) != n_classes:
            raise RuntimeError(f"{len(br.output_ids)} answer tokens, not {n_classes}")
        ids = torch.tensor([br.token_ids], device=f"cuda:{dev}")
        allowed = torch.tensor(br.output_ids, device=f"cuda:{dev}")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            logit = model(input_ids=ids, use_cache=False, logits_to_keep=1).logits[0, -1].float().gather(0, allowed)
        p = (logit + log_base).softmax(-1)
        return {"p": [round(x, 5) for x in p.tolist()], "classes": classes, "scorer": name, "tokens": len(br.token_ids),
                "cut": cut, "logit_text": [round(x, 4) for x in logit.tolist()]}

    return {"paper-scorer": score}
