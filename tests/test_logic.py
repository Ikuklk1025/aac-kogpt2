"""모델 없이 도는 로직 테스트: 학습 라벨, 문맥 구성, KSR 계산."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.data import make_example  # noqa: E402
from aac.ksr import ksr_sim  # noqa: E402
from aac.model import context_text  # noqa: E402


class FakeTok:
    """글자 하나 = 토큰 하나"""

    def __call__(self, s):
        return {"input_ids": [ord(c) for c in s]}


class Oracle:
    """정답 문장을 알고 남은 부분을 그대로 이어 쓰는 예측기"""

    def __init__(self, sent):
        self.sent = sent

    def gen_continuation(self, m, text, max_chars=15):
        assert self.sent.startswith(text)      # use_context=False 이면 text == 현재 입력
        return self.sent[len(text):][:max_chars]


class Silent:
    def gen_continuation(self, m, text, max_chars=15):
        return ""


# ---------- make_example ----------
def test_loss_only_on_current_sentence():
    ids, labels = make_example(FakeTok(), 0, 1, ["안녕", "네"], "감사", use_context=True)
    ctx = [ord(c) for c in "안녕 네"]
    assert ids == [0] + ctx + [ord("감"), ord("사"), 1]
    assert labels == [-100] * (1 + len(ctx)) + [ord("감"), ord("사"), 1]


def test_prefix_mode_ignores_context():
    ids, labels = make_example(FakeTok(), 0, 1, ["안녕"], "감사", use_context=False)
    assert ids == [0, ord("감"), ord("사"), 1]
    assert labels == [-100, ord("감"), ord("사"), 1]


def test_context_truncated_from_left():
    ids, labels = make_example(FakeTok(), 0, 1, ["가나다라"], "마", use_context=True, max_ctx_tok=2)
    assert ids == [0, ord("다"), ord("라"), ord("마"), 1]
    assert labels[:3] == [-100] * 3


# ---------- context_text ----------
def test_context_text_keeps_last_three_and_drops_empty():
    prev = ["a", "", "b", "c", "  ", "d"]
    assert context_text(prev, "x", True) == "b c d x"
    assert context_text(prev, "x", False) == "x"


# ---------- ksr_sim ----------
def test_ksr_perfect_predictor():
    # 처음 2글자 직접 입력(2동작) + 나머지 한 번에 수락(1동작)
    s = "감사합니다"
    assert ksr_sim(Oracle(s), None, s, [], use_context=False) == (5 - 3) / 5 * 100


def test_ksr_perfect_predictor_long_sentence_needs_two_accepts():
    s = "가" * 20                       # 2 + 15 + 3 -> 수락 2번
    assert ksr_sim(Oracle(s), None, s, [], use_context=False) == (20 - 4) / 20 * 100


def test_ksr_useless_predictor_is_zero():
    assert ksr_sim(Silent(), None, "감사합니다", [], use_context=False) == 0
