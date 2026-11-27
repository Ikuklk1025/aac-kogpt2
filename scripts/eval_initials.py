"""초성 약어 입력 평가: 문장의 초성만 치면(ㄴ ㅂㅌㅇ ㄷㅇㅈㅅㅇ) 모델이 정답 문장을 펼쳐 내는지.

    python scripts/eval_initials.py --split valid --n 200        # 설정 확인용 (Test는 마지막에 한 번만)

지표
  - 맞힘@1 / 맞힘@3 / 맞힘@5: 펼친 후보 1·3·5개 안에 정답 문장이 그대로 있는 비율 (화면은 3개 보여줌)
  - 선택 횟수 절감: 키보드만 치는 경우 대비. 사용자 가정(화면 기준, 후보 3개):
      맞힘@3 이면  초성 입력 + 문장 1번 선택
      못 맞히면    초성 입력 + 전체 지우기 1번 + 키보드로 전부 입력  (초성 입력이 헛수고가 되는 최악의 경우)
초성은 음절마다 친다고 본다(띄어쓰기·기호·숫자는 그대로). 비교 대상은 같은 화면에서 키보드만 쓰는 경우(src/aac/uisim.py).
결과: results/initials_<split>[_n<n>]_<조건>.pkl, initials_<split>[_n<n>]_by_sentence.csv
"""
import argparse
import os
import pickle
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import CKPT_DIR, build_turns, ksr_pool, load_split  # noqa: E402
from aac.hangul import initials  # noqa: E402
from aac.model import CharPredictor  # noqa: E402
from aac.uisim import simulate  # noqa: E402
from eval_ksr import paired  # noqa: E402

RES_DIR = os.environ.get("AAC_RESULTS_DIR", "results")
MODELS = {"prefix": ("lora_prefix", "lora_prefix", False), "ctx": ("lora_ctx", "lora_context", True)}


def norm(s):
    return " ".join(str(s).replace("\xa0", " ").split())


def run(pred, m, pool, use_ctx, name, tag, chunk=50):
    os.makedirs(RES_DIR, exist_ok=True)
    path = os.path.join(RES_DIR, f"initials_{tag}_{name}.pkl")
    res = pickle.load(open(path, "rb")) if os.path.exists(path) else []
    print(f"[{name}] 저장된 문장 {len(res)}개에서 시작")
    t0 = time.time()
    for i in range(len(res), len(pool)):
        r = pool.iloc[i]
        gold = norm(r["SENTENCE"])
        prev = [str(p) for p in r["PREVIOUS_CONTEXT"] if str(p).strip()][-3:]
        outs = pred.expand_initials(m, " ".join(prev) if use_ctx else "", initials(gold), n=5)
        res.append(outs.index(gold) + 1 if gold in outs else 0)        # 정답 순위 (0 = 없음)
        if (i + 1) % chunk == 0:
            pickle.dump(res, open(path, "wb"))
            print(f"{name}: {i + 1}/{len(pool)} | {(time.time() - t0) / 60:.1f}분")
    pickle.dump(res, open(path, "wb"))
    return np.array(res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["valid", "test"], default="valid")
    ap.add_argument("--n", type=int, default=None, help="문장 수 제한(표본)")
    ap.add_argument("--models", nargs="+", choices=list(MODELS), default=["prefix", "ctx"])
    args = ap.parse_args()

    df = load_split(args.split)
    if args.split == "test":
        pool = ksr_pool(df)
    else:
        t = build_turns(df)
        pool = t[t["SENTENCE"].astype(str).str.len() >= 3].reset_index(drop=True)
    if args.n:
        pool = pool.sample(args.n, random_state=42).reset_index(drop=True)
    tag = f"{args.split}_n{args.n}" if args.n else args.split
    print(f"{args.split} 문장 수: {len(pool)}")

    golds = [norm(s) for s in pool["SENTENCE"]]
    kb = np.array([simulate(g).sel for g in golds])                   # 키보드만
    pat = np.array([simulate(initials(g)).sel for g in golds])        # 초성만 치는 데 드는 선택
    print(f"키보드만 평균 {kb.mean():.1f}번 | 초성만 치기 평균 {pat.mean():.1f}번")

    pred = CharPredictor()
    out = pool[["TARGET_KEY"]].copy()
    out["SEL_KEYBOARD"], out["SEL_INITIALS_ONLY"] = kb, pat
    red = {}
    for key in args.models:
        model_key, ckpt, use_ctx = MODELS[key]
        pred.load_lora(model_key, os.path.join(CKPT_DIR, ckpt))
        rank = run(pred, pred.models[model_key], pool, use_ctx, model_key, tag)
        hit3 = (rank >= 1) & (rank <= 3)
        cost = np.where(hit3, pat + 1, pat + 1 + kb)
        red[key] = (1 - cost / kb) * 100
        out[f"RANK_{model_key.upper()}"], out[f"SEL_{model_key.upper()}"] = rank, cost
        print(f"{model_key}: 맞힘@1 {np.mean(rank == 1) * 100:.1f}% | 맞힘@3 {hit3.mean() * 100:.1f}% | "
              f"맞힘@5 {np.mean(rank >= 1) * 100:.1f}% | 선택 횟수 절감 {red[key].mean():.2f}% "
              f"(맞힌 문장만 {red[key][hit3].mean() if hit3.any() else float('nan'):.2f}%)")
    out.to_csv(os.path.join(RES_DIR, f"initials_{tag}_by_sentence.csv"), index=False, encoding="utf-8-sig")
    if "ctx" in red and "prefix" in red:
        print("선택 절감 ctx - prefix:", paired(red["ctx"], red["prefix"]))


if __name__ == "__main__":
    main()
