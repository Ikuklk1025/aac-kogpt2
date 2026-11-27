"""LoRA 파인튜닝 (prefix-only / context 두 모델).

사용 예:
    python scripts/train_lora.py --mode prefix
    python scripts/train_lora.py --mode context --epochs 2 --bs 32

Colab T4 기준 모델당 10~20분 정도로 예상했던 설정 (실제 시간은 환경에 따라 다름).
OOM이 나면 --bs 16.
"""
import argparse
import os
import random
import sys
import time

import torch
from torch.optim import AdamW
from transformers import GPT2LMHeadModel, get_linear_schedule_with_warmup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import CKPT_DIR, build_turns, load_split, make_example  # noqa: E402
from aac.model import MODEL_ID, CharPredictor  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["prefix", "context"], required=True)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n_valid", type=int, default=2000)
    ap.add_argument("--out", default=None, help="저장 경로 (기본: checkpoints/lora_<mode>)")
    ap.add_argument("--overwrite", action="store_true", help="이미 있는 어댑터 덮어쓰기 허용")
    ap.add_argument("--limit", type=int, default=None, help="학습 발화 수 제한 (스모크 테스트용)")
    args = ap.parse_args()

    # 실험에 쓴 어댑터를 실수로 덮어쓰지 않도록 막는다
    out = args.out or os.path.join(CKPT_DIR, f"lora_{args.mode}")
    if os.path.exists(os.path.join(out, "adapter_model.safetensors")) and not args.overwrite:
        sys.exit(f"이미 어댑터가 있음: {out}\n다른 --out 을 쓰거나, 정말 덮어쓸 거면 --overwrite")

    from peft import LoraConfig, get_peft_model  # torchao 충돌 시: pip uninstall -y torchao

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    use_context = args.mode == "context"
    device = "cuda" if torch.cuda.is_available() else "cpu"

    pred = CharPredictor(device=device)
    tok, bos, eos = pred.tok, pred.bos, pred.eos

    train_turns = build_turns(load_split("train"))
    valid_turns = build_turns(load_split("valid"))
    if args.limit:
        train_turns = train_turns.iloc[:args.limit]
    print("발화 수 -> Train:", len(train_turns), "| Valid:", len(valid_turns))

    def mk(df):
        return [make_example(tok, bos, eos, p, s, use_context)
                for p, s in zip(df["PREVIOUS_CONTEXT"], df["SENTENCE"])]

    train_ex = mk(train_turns)
    valid_ex = mk(valid_turns.iloc[:args.n_valid])

    base = GPT2LMHeadModel.from_pretrained(MODEL_ID).to(device)
    cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                     target_modules=["c_attn", "c_proj"],
                     fan_in_fan_out=True, task_type="CAUSAL_LM")
    m = get_peft_model(base, cfg)
    m.print_trainable_parameters()

    def collate(batch):
        L = max(len(a) for a, _ in batch)
        ids = torch.full((len(batch), L), tok.pad_token_id)
        lab = torch.full((len(batch), L), -100)
        att = torch.zeros((len(batch), L), dtype=torch.long)
        for i, (a, b) in enumerate(batch):
            ids[i, :len(a)] = torch.tensor(a)
            lab[i, :len(b)] = torch.tensor(b)
            att[i, :len(a)] = 1
        return ids.to(device), lab.to(device), att.to(device)

    opt = AdamW([p for p in m.parameters() if p.requires_grad], lr=args.lr)
    steps = args.epochs * ((len(train_ex) + args.bs - 1) // args.bs)
    sch = get_linear_schedule_with_warmup(opt, int(0.05 * steps), steps)
    use_amp = device == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    for ep in range(args.epochs):
        m.train()
        random.shuffle(train_ex)
        t0, tot, n = time.time(), 0.0, 0
        for i in range(0, len(train_ex), args.bs):
            ids, lab, att = collate(train_ex[i:i + args.bs])
            with torch.autocast(device, dtype=torch.float16, enabled=use_amp):
                loss = m(input_ids=ids, attention_mask=att, labels=lab).loss
            opt.zero_grad()
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            sch.step()
            tot += loss.item()
            n += 1

        m.eval()
        vl, vn = 0.0, 0
        with torch.no_grad():
            for i in range(0, len(valid_ex), 64):
                ids, lab, att = collate(valid_ex[i:i + 64])
                with torch.autocast(device, dtype=torch.float16, enabled=use_amp):
                    vl += m(input_ids=ids, attention_mask=att, labels=lab).loss.item()
                vn += 1
        print(f"[{args.mode}] epoch {ep + 1}/{args.epochs} | train loss {tot / n:.4f} "
              f"| valid loss {vl / vn:.4f} | {time.time() - t0:.0f}s")

    m.save_pretrained(out)
    print("저장:", out)


if __name__ == "__main__":
    main()
