"""Valid 세트 Top-1/3/5 정확도 + 쌍체 bootstrap 신뢰구간 (4개 조건).

    python scripts/eval_topk.py --n 2000

주의: 설정 선택용이므로 Valid만 사용. Test는 최종 평가(eval_ksr.py)에서만.
prefix 단위 샘플은 같은 문장에서 나와 독립이 아니므로 신뢰구간이 다소 좁게 나올 수 있다.
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import CKPT_DIR, load_split  # noqa: E402
from aac.model import CharPredictor  # noqa: E402


def hits(pred, m, df, col, n, seed):
    d = df.sample(n, random_state=seed)      # 같은 seed -> 네 조건이 같은 샘플 사용
    out = {1: [], 3: [], 5: []}
    for x, gold in zip(d[col], d["NEXT_CHAR"]):
        cands = [c for c, _ in pred.next_char_dist(m, str(x), topk=5)]
        for k in out:
            out[k].append(int(gold in cands[:k]))
    return {k: np.array(v) for k, v in out.items()}


def ci(a, b=None, B=2000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (B, len(a)))
    v = a[idx].mean(1) * 100 if b is None else (a[idx].mean(1) - b[idx].mean(1)) * 100
    return np.percentile(v, [2.5, 97.5]).round(1).tolist()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    pred = CharPredictor()
    pred.load_base("base")
    pred.load_lora("lora_prefix", os.path.join(CKPT_DIR, "lora_prefix"))
    pred.load_lora("lora_ctx", os.path.join(CKPT_DIR, "lora_context"))
    valid = load_split("valid")

    H = {
        "base_prefix": hits(pred, pred.models["base"], valid, "PREFIX", args.n, args.seed),
        "base_ctx": hits(pred, pred.models["base"], valid, "CONTEXT", args.n, args.seed),
        "lora_prefix": hits(pred, pred.models["lora_prefix"], valid, "PREFIX", args.n, args.seed),
        "lora_ctx": hits(pred, pred.models["lora_ctx"], valid, "CONTEXT", args.n, args.seed),
    }
    print("[정확도 + 95% CI]")
    for name, h in H.items():
        print(name, {f"Top-{k}": f"{h[k].mean() * 100:.1f} {ci(h[k])}" for k in h})
    print("\n[쌍체 차이(%p) + 95% CI]  구간이 0을 포함하지 않으면 유의")
    for a, b in [("lora_ctx", "lora_prefix"), ("lora_prefix", "base_prefix"), ("lora_ctx", "base_ctx")]:
        print(f"{a} - {b}:", {f"Top-{k}": f"{(H[a][k] - H[b][k]).mean() * 100:+.1f} {ci(H[a][k], H[b][k])}"
                              for k in (1, 3, 5)})


if __name__ == "__main__":
    main()
