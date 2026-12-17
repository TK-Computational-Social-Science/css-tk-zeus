"""Backend of the scorer service for the idea grader (a separate LoRA on Qwen3.5-9B-Base): bad / ok / great.

    CUDA_VISIBLE_DEVICES=1 python scorer_service.py --backend idea_backend.py --port 8077

The model is loaded exactly as in mid_score.py / mid_train.py, and an idea is put into the record the grader was
trained on (state = the idea text; the question, template and model name are read from the training data itself),
so the numbers equal the trainer's held-out numbers.

IDEA_CKPT     the adapter checkpoint (default ~/mid_ideas/runs/v1_fresh/ckpt_best.pt)
IDEA_DEVICE   which of the visible cards (default 0)
IDEA_RECORDS  a file of training-format records to take the question from (default data_live/idea_val.jsonl)
"""
import glob
import json
import os
import sys

import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, set_peft_model_state_dict
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

sys.path.insert(0, os.path.expanduser("~/frank/simple-jev/RFDT"))
sys.path.insert(0, os.path.expanduser("~/frank/simple-jev/hf-server"))
from data import validate_record  # noqa: E402
from hf_server import PromptCompiler  # noqa: E402

REPO = "Qwen/Qwen3.5-9B-Base"
CLASSES = ["bad", "ok", "great"]
MAX_TOKENS = 2000            # an idea is a few hundred tokens; a longer text is not an idea (and the card is shared)
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj",
           "in_proj_qkv", "in_proj_z", "in_proj_a", "in_proj_b", "out_proj"]


def load() -> dict:
    ckpt = os.path.expanduser(os.environ.get("IDEA_CKPT", "~/mid_ideas/runs/v1_fresh/ckpt_best.pt"))
    records = os.path.expanduser(os.environ.get("IDEA_RECORDS", "~/mid_ideas/data_live/idea_val.jsonl"))
    with open(records, encoding="utf-8") as f:
        template = json.loads(f.readline())
    criteria = template["request"]["questions"]["citations"]["criteria"]
    assert [c.split(":")[0] for c in criteria] == CLASSES, criteria
    dev = int(os.environ.get("IDEA_DEVICE", "0"))
    torch.set_num_threads(2)
    snap = glob.glob(os.path.expanduser(f"~/frank/hf/hub/models--{REPO.replace('/', '--')}/snapshots/*"))[0]
    tok = AutoTokenizer.from_pretrained(snap)
    compiler = PromptCompiler(tok, max_tokens=10 ** 6, version="v1")
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=torch.float16, llm_int8_skip_modules=["lm_head", "visual"])
    model = AutoModelForCausalLM.from_pretrained(snap, quantization_config=q, dtype=torch.float16, device_map={"": dev},
                                                 attn_implementation="sdpa")
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                            gradient_checkpointing_kwargs={"use_reentrant": False})
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=TARGETS,
                                             task_type="CAUSAL_LM"))
    w = torch.load(ckpt, map_location=f"cuda:{dev}", weights_only=False)["lora"]
    res = set_peft_model_state_dict(model, w)
    bad = [k for k in getattr(res, "unexpected_keys", []) or [] if "lora" in k]
    assert w and not bad, f"adapter weights not loaded: {len(bad)} unknown keys"
    model.eval()
    name = f"idea grader {os.path.basename(os.path.dirname(ckpt))}/{os.path.basename(ckpt)} (LoRA on {REPO})"
    print(f"loaded {name}: {len(w)} tensors", flush=True)

    def score(text: str) -> dict:
        rec = {"id": "idea", "group_id": "idea", "template_version": template["template_version"],
               "request": {"model": template["request"]["model"], "state": text.strip(),
                           "questions": template["request"]["questions"]},
               "targets": {"citations": {"answer": 0}}}                     # a placeholder: it is not read here
        req, _ = validate_record(rec)
        br = compiler.compile(req).branches[0]
        if len(br.output_ids) != len(CLASSES):
            raise RuntimeError(f"{len(br.output_ids)} answer tokens, not {len(CLASSES)}")
        if len(br.token_ids) > MAX_TOKENS:
            raise ValueError(f"the text is {len(br.token_ids)} tokens with the question; an idea has at most {MAX_TOKENS}")
        ids = torch.tensor([br.token_ids], device=f"cuda:{dev}")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            out = model(input_ids=ids, use_cache=False, logits_to_keep=1)
        p = out.logits[0, -1].float().gather(0, torch.tensor(br.output_ids, device=f"cuda:{dev}")).softmax(-1)
        return {"p": [round(float(v), 4) for v in p], "classes": CLASSES, "scorer": name, "tokens": len(br.token_ids)}

    return {"idea-grader": score}
