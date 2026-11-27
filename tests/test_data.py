"""전처리 pkl 검사: 분할 겹침, 누출, prefix 정합성. pkl이 없으면 건너뜀."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import DATA_DIR, build_turns, ksr_pool, load_split  # noqa: E402

pytestmark = pytest.mark.skipif(
    not all(os.path.exists(os.path.join(DATA_DIR, f"{s}_context.pkl")) for s in ("train", "valid", "test")),
    reason="data/*.pkl 없음")


@pytest.fixture(scope="module")
def splits():
    return {s: load_split(s) for s in ("train", "valid", "test")}


def test_row_counts(splits):
    assert {s: len(d) for s, d in splits.items()} == {"train": 699235, "valid": 91039, "test": 79750}


def test_dialogues_do_not_cross_splits(splits):
    ids = {s: set(d["DIALOGUE_ID"]) for s, d in splits.items()}
    assert not ids["train"] & ids["valid"]
    assert not ids["train"] & ids["test"]
    assert not ids["valid"] & ids["test"]


@pytest.mark.parametrize("name", ["valid", "test"])
def test_prefix_and_next_char_match_sentence(splits, name):
    d = splits[name]
    sent, pre, nxt = d["SENTENCE"].astype(str), d["PREFIX"].astype(str), d["NEXT_CHAR"].astype(str)
    assert (pre.str.len() >= 2).all()
    ok = [s.startswith(p + n) for s, p, n in zip(sent, pre, nxt)]
    assert all(ok)


@pytest.mark.parametrize("name", ["valid", "test"])
def test_context_has_no_leak(splits, name):
    """모델 입력 CONTEXT 는 이전 발화 + 현재 prefix 로 끝나야 하고, 정답 글자 이후가 붙으면 안 된다."""
    d = splits[name]
    assert all(c.endswith(p) for c, p in zip(d["CONTEXT"].astype(str), d["PREFIX"].astype(str)))
    expect = [" ".join(list(prev)[-3:] + [p]) for prev, p in zip(d["PREVIOUS_CONTEXT"], d["PREFIX"])]
    assert list(d["CONTEXT"]) == expect


def test_ksr_pool_size(splits):
    assert len(ksr_pool(splits["test"])) == 5480


def test_one_sentence_per_target_key(splits):
    t = build_turns(splits["test"])
    assert t["TARGET_KEY"].is_unique
