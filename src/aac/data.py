"""데이터 유틸: pkl 로드, 발화 단위 변환, LoRA 학습 샘플 생성."""
import os

import pandas as pd

# 기본 경로는 실행 위치(cwd)가 아니라 프로젝트 루트 기준
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.environ.get("AAC_DATA_DIR", os.path.join(ROOT, "data"))
CKPT_DIR = os.environ.get("AAC_CKPT_DIR", os.path.join(ROOT, "checkpoints"))
MAX_CTX_TOK = 200


def load_split(name):
    """name: 'train' | 'valid' | 'test' -> prefix 단위 DataFrame"""
    return pd.read_pickle(os.path.join(DATA_DIR, f"{name}_context.pkl"))


def build_turns(df):
    """prefix 단위 행 -> 발화 단위 (TARGET_KEY, SENTENCE, PREVIOUS_CONTEXT)"""
    return (df.drop_duplicates("TARGET_KEY")
              [["TARGET_KEY", "SENTENCE", "PREVIOUS_CONTEXT"]]
              .reset_index(drop=True))


def ksr_pool(test_context):
    """KSR 평가 대상: 길이 >= 3 인 문장 (논문과 같은 5,480문장이 나와야 정상)"""
    turns = build_turns(test_context)
    return turns[turns["SENTENCE"].astype(str).str.len() >= 3].reset_index(drop=True)


def make_example(tok, bos, eos, prev, sent, use_context, max_ctx_tok=MAX_CTX_TOK):
    """학습 샘플: [BOS] + (이전 발화) + 문장 + [EOS]. loss는 현재 발화에만."""
    ctx = tok(" ".join(prev))["input_ids"] if (use_context and len(prev) > 0) else []
    ctx = ctx[-max_ctx_tok:]
    s = tok(str(sent))["input_ids"] + [eos]
    ids = [bos] + ctx + s
    labels = [-100] * (1 + len(ctx)) + s
    return ids, labels
