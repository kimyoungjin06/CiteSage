#!/usr/bin/env python3
"""LoRA SFT of Qwen3-4B-Instruct on the RAFT-style SciSci data.

Two hardware paths:
- default:  full-precision base (bf16 where supported, else fp16) + LoRA.
            Fits an RTX 4080 16GB. bf16 needs Ampere+ (sm80).
- --qlora:  4-bit NF4 quantized base (QLoRA) + LoRA. ~2.5GB weights — the
            standard path for Colab T4 (no bf16 on sm75) and small GPUs.

    uv run python scisci/train_lora.py                 # local GPU
    uv run python scisci/train_lora.py --qlora         # T4 / low-VRAM
    uv run python scisci/train_lora.py --qlora --max-steps 10   # smoke test

Output: models/qwen3-4b-scisci-lora-v2/ (or --out)
"""

import argparse
import json
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "train" / "sft.jsonl"
BASE = "Qwen/Qwen3-4B-Instruct-2507"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qlora", action="store_true",
                    help="4-bit NF4 base (Colab T4 / low-VRAM path)")
    ap.add_argument("--out", default="qwen3-4b-scisci-lora-v2")
    ap.add_argument("--max-steps", type=int, default=0,
                    help="limit steps (smoke test); 0 = full run")
    ap.add_argument("--max-length", type=int, default=3072)
    args = ap.parse_args()
    out_dir = ROOT / "models" / args.out

    bf16_ok = torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if bf16_ok else torch.float16
    print(f"device={torch.cuda.get_device_name(0)} bf16={bf16_ok} "
          f"qlora={args.qlora} dtype={dtype}")

    rows = [json.loads(l) for l in DATA.open()]
    ds = Dataset.from_list(rows).train_test_split(test_size=0.03, seed=42)
    print(f"train={len(ds['train'])} eval={len(ds['test'])}")

    tok = AutoTokenizer.from_pretrained(BASE)
    if args.qlora:
        from transformers import BitsAndBytesConfig
        bnb = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
        model = AutoModelForCausalLM.from_pretrained(
            BASE, quantization_config=bnb, device_map="cuda",
            attn_implementation="sdpa")
    else:
        model = AutoModelForCausalLM.from_pretrained(
            BASE, dtype=dtype, device_map="cuda", attn_implementation="sdpa")
    model.config.use_cache = False

    lora = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"])

    cfg = SFTConfig(
        output_dir=str(out_dir),
        num_train_epochs=2,
        max_steps=args.max_steps if args.max_steps else -1,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=16,
        learning_rate=1e-4,
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        bf16=bf16_ok,
        fp16=not bf16_ok,
        gradient_checkpointing=True,
        max_length=args.max_length,
        logging_steps=5 if args.max_steps else 10,
        eval_strategy="no" if args.max_steps else "steps",
        eval_steps=50,
        save_strategy="no",
        optim="paged_adamw_8bit" if args.qlora else "adamw_torch",
        report_to=[],
    )

    trainer = SFTTrainer(
        model=model, args=cfg, peft_config=lora,
        train_dataset=ds["train"], eval_dataset=ds["test"],
        processing_class=tok)
    trainer.train()
    peak = torch.cuda.max_memory_allocated() / 2**30
    print(f"peak VRAM: {peak:.1f} GB")
    trainer.save_model(str(out_dir))
    print(f"saved -> {out_dir}")


if __name__ == "__main__":
    main()
