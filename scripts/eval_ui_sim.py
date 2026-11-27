"""데모 화면 기준 입력 비용 시뮬레이션 (선택 횟수 / 스위치 스캔 단계). 설명은 src/aac/uisim.py.

    python scripts/eval_ui_sim.py --split valid --n 300      # 설정 확인용 (글자 경계 방식, 2026-11-03 결과)
    python scripts/eval_ui_sim.py --split valid --n 200 --modes screen jamo --models ctx   # 음절 완성 비교
    python scripts/eval_ui_sim.py --split test               # 최종 (한 번만. 설정은 Valid로 정할 것)

--modes
  boundary : 글자 경계에서만 추천 (처음 만든 방식, 기본값. 이전 결과와 같은 파일 이름)
  screen   : 지금 화면 그대로 키를 하나씩 재생 (답장 추천·문장 다듬기 포함, 조합 중 음절 완성 끔)
  jamo     : screen + 조합 중 음절 완성 (ㄱ만 쳐도 감·고… 후보)
KSR과 달리 첫 글자부터 센다. 비교 기준은 같은 화면에서 추천 없이 키보드만 쓴 경우. GPU 권장.
screen/jamo 의 답장 추천은 이전 발화가 있으면 켠다고 가정(화면은 마지막 말이 상대방일 때만).
결과: results/uisim_<split>[_n<n>]_<조건>.pkl, uisim_<split>[_n<n>]_by_sentence.csv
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
from aac.model import CharPredictor, context_text, demo_suggest  # noqa: E402
from aac.uisim import simulate, simulate_typing  # noqa: E402
from eval_ksr import paired  # noqa: E402

RES_DIR = os.environ.get("AAC_RESULTS_DIR", "results")
MODELS = {"prefix": ("lora_prefix", False), "ctx": ("lora_ctx", True)}


def run(pred, m, pool, use_ctx, name, tag, mode, chunk=250):
    os.makedirs(RES_DIR, exist_ok=True)
    path = os.path.join(RES_DIR, f"uisim_{tag}_{name}.pkl")
    res = pickle.load(open(path, "rb")) if os.path.exists(path) else []
    print(f"[{name}] 저장된 문장 {len(res)}개에서 시작")
    t0 = time.time()
    for i in range(len(res), len(pool)):
        r = pool.iloc[i]
        prev = list(r["PREVIOUS_CONTEXT"])

        if mode == "boundary":
            def sug(cur):
                cands, sents = pred.suggest(m, context_text(prev, cur, use_ctx), cur)
                return [c for c, _ in cands], sents

            c = simulate(r["SENTENCE"], sug)
        else:
            cache = {}

            def sug(cur, pending):
                cands, sents = demo_suggest(pred, m, prev, cur, pending, use_ctx, cache=cache)
                return [c for c, _ in cands], sents

            c, _ = simulate_typing(r["SENTENCE"], sug, jamo=(mode == "jamo"))
        res.append((c.sel, c.scan, c.picks["sent"], c.picks["cand"], c.picks["key"]))
        if (i + 1) % chunk == 0:
            pickle.dump(res, open(path, "wb"))
            print(f"{name}: {i + 1}/{len(pool)} | {(time.time() - t0) / 60:.1f}분")
    pickle.dump(res, open(path, "wb"))
    return np.array(res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["valid", "test"], default="valid")
    ap.add_argument("--n", type=int, default=None, help="문장 수 제한(표본)")
    ap.add_argument("--modes", nargs="+", choices=["boundary", "screen", "jamo"], default=["boundary"])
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

    base = [simulate(s) for s in pool["SENTENCE"]]          # 추천 없이 키보드만
    out = pool[["TARGET_KEY"]].copy()
    out["CHARS"] = pool["SENTENCE"].astype(str).str.len()
    out["SEL_KEYBOARD"] = [c.sel for c in base]
    out["SCAN_KEYBOARD"] = [c.scan for c in base]
    print(f"키보드만: 글자당 선택 {out.SEL_KEYBOARD.sum() / out.CHARS.sum():.2f}번, "
          f"스캔 {out.SCAN_KEYBOARD.sum() / out.CHARS.sum():.1f}단계 | 키보드에 없는 글자 {sum(c.untyped for c in base)}개")

    pred = CharPredictor()
    for key in args.models:
        model_key, _ = MODELS[key]
        pred.load_lora(model_key, os.path.join(CKPT_DIR, "lora_context" if key == "ctx" else "lora_prefix"))
    red = {}
    for mode in args.modes:
        for key in args.models:
            model_key, use_ctx = MODELS[key]
            name = model_key if mode == "boundary" else f"{model_key}_{mode}"   # boundary 는 이전 파일 이름 유지
            r = run(pred, pred.models[model_key], pool, use_ctx, name, tag, mode)
            out[f"SEL_{name.upper()}"], out[f"SCAN_{name.upper()}"] = r[:, 0], r[:, 1]
            sel_red = (1 - r[:, 0] / out.SEL_KEYBOARD.values) * 100
            scan_red = (1 - r[:, 1] / out.SCAN_KEYBOARD.values) * 100
            red[(mode, key)] = (sel_red, scan_red)
            picks = r[:, 2:].sum(0)
            print(f"{name}: 선택 횟수 절감 {sel_red.mean():.2f}% | 스캔 단계 절감 {scan_red.mean():.2f}% "
                  f"| 고른 것: 문장 {picks[0]} / 후보 글자 {picks[1]} / 키보드 {picks[2]}")
    suffix = "" if args.modes == ["boundary"] else "_" + "_".join(args.modes)
    out.to_csv(os.path.join(RES_DIR, f"uisim_{tag}{suffix}_by_sentence.csv"), index=False, encoding="utf-8-sig")

    for mode in args.modes:                                   # 문맥 효과
        if (mode, "ctx") in red and (mode, "prefix") in red:
            print(f"[{mode}] 선택 절감 ctx - prefix:", paired(red[(mode, "ctx")][0], red[(mode, "prefix")][0]))
            print(f"[{mode}] 스캔 절감 ctx - prefix:", paired(red[(mode, "ctx")][1], red[(mode, "prefix")][1]))
    for key in args.models:                                   # 음절 완성 효과
        if ("jamo", key) in red and ("screen", key) in red:
            print(f"[{key}] 선택 절감 jamo - screen:", paired(red[("jamo", key)][0], red[("screen", key)][0]))
            print(f"[{key}] 스캔 절감 jamo - screen:", paired(red[("jamo", key)][1], red[("screen", key)][1]))


if __name__ == "__main__":
    main()
