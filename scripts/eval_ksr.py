"""KSR 평가 (문장 단위, 중간 저장/이어하기 지원).

    python scripts/eval_ksr.py --split valid --n 500          # 설정 확인용 (4조건)
    python scripts/eval_ksr.py --split test                   # 최종 (LoRA 2조건, 전체 5,480문장)

Test는 최종 평가에만 사용할 것. 결과: results/ksr_<split>_<조건>.pkl, ksr_<split>_by_sentence.csv
(--n 을 주면 <split> 자리가 <split>_n<n> 으로 바뀜)
"""
import argparse
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import CKPT_DIR, build_turns, ksr_pool, load_split  # noqa: E402
from aac.ksr import ksr_sim  # noqa: E402
from aac.model import CharPredictor  # noqa: E402

RES_DIR = os.environ.get("AAC_RESULTS_DIR", "results")


def run(pred, m, pool, use_ctx, name, split, chunk=250):
    os.makedirs(RES_DIR, exist_ok=True)
    path = os.path.join(RES_DIR, f"ksr_{split}_{name}.pkl")
    res = pickle.load(open(path, "rb")) if os.path.exists(path) else []
    print(f"[{name}] 저장된 문장 {len(res)}개에서 시작")
    t0 = time.time()
    for i in range(len(res), len(pool)):
        r = pool.iloc[i]
        res.append(ksr_sim(pred, m, r["SENTENCE"], r["PREVIOUS_CONTEXT"], use_ctx))
        if (i + 1) % chunk == 0:
            pickle.dump(res, open(path, "wb"))
            print(f"{name}: {i + 1}/{len(pool)} | 누적 KSR {np.mean(res):.2f}% | {(time.time() - t0) / 60:.1f}분")
    pickle.dump(res, open(path, "wb"))
    return np.array(res)


def paired(a, b, B=2000, seed=0):
    d = a - b
    rng = np.random.default_rng(seed)
    bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(B)]
    return f"{d.mean():+.2f}%p  95% CI {np.percentile(bs, [2.5, 97.5]).round(2).tolist()}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["valid", "test"], default="test")
    ap.add_argument("--n", type=int, default=None, help="문장 수 제한(표본). test 전체는 생략")
    ap.add_argument("--with_base", action="store_true", help="원본 KoGPT2 조건도 평가(valid 비교용)")
    args = ap.parse_args()

    pred = CharPredictor()
    pred.load_lora("lora_prefix", os.path.join(CKPT_DIR, "lora_prefix"))
    pred.load_lora("lora_ctx", os.path.join(CKPT_DIR, "lora_context"))
    if args.with_base:
        pred.load_base("base")

    df = load_split(args.split)
    if args.split == "test":
        pool = ksr_pool(df)
        print("Test 문장 수:", len(pool), "(논문: 5,480)")
    else:
        t = build_turns(df)
        pool = t[t["SENTENCE"].astype(str).str.len() >= 3].reset_index(drop=True)
    if args.n:
        pool = pool.sample(args.n, random_state=42).reset_index(drop=True)
    # 표본 크기가 다르면 다른 문장 집합이므로 저장 파일을 나눈다 (이어하기가 섞이지 않게)
    tag = f"{args.split}_n{args.n}" if args.n else args.split

    K = {
        "lora_prefix": run(pred, pred.models["lora_prefix"], pool, False, "lora_prefix", tag),
        "lora_ctx": run(pred, pred.models["lora_ctx"], pool, True, "lora_ctx", tag),
    }
    if args.with_base:
        K["base_prefix"] = run(pred, pred.models["base"], pool, False, "base_prefix", tag)
        K["base_ctx"] = run(pred, pred.models["base"], pool, True, "base_ctx", tag)

    out = pool[["TARGET_KEY"]].copy()
    for k, v in K.items():
        out[f"KSR_{k.upper()}"] = v
    out.to_csv(os.path.join(RES_DIR, f"ksr_{tag}_by_sentence.csv"), index=False, encoding="utf-8-sig")

    print()
    for k, v in K.items():
        print(f"{args.split} KSR {k}: {v.mean():.2f}%")
    print("LoRA ctx - LoRA prefix:", paired(K["lora_ctx"], K["lora_prefix"]))


if __name__ == "__main__":
    main()
