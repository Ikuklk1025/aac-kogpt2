"""화면 표시용 추천 문장 다듬기 테스트 (실제 CPU 실행에서 나온 문장들)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from aac.model import tidy_sentence  # noqa: E402


def test_cut_after_sentence_end():
    assert tidy_sentence("사이즈는 어떻게 되세요? 사", 1) == "사이즈는 어떻게 되세요?"


def test_cut_at_repetition():
    assert tidy_sentence("네 봉투에 담아주세요 네 봉", 1) == "네 봉투에 담아주세요"
    assert tidy_sentence("포장해드릴게요 포장해드릴게요", 1) == "포장해드릴게요"
    assert tidy_sentence("네, 결제 도와드릴게요 네,", 1) == "네, 결제 도와드릴게요"
    assert tidy_sentence("아니요 봉투에 담아 드릴게요 봉투에 담아 드릴게요", 1) == "아니요 봉투에 담아 드릴게요"
    assert tidy_sentence("어깨가 아프고 어깨가 아파요", 1) == "어깨가 아프고"
    assert tidy_sentence("카카오페이로 결제 가능합니다 카카오페이", 2) == "카카오페이로 결제 가능합니다"


def test_normal_sentences_untouched():
    for s in ["네 봉투에 담아주세요", "카운터에서 결제하시면 됩니다", "현금영수증 해주세요", "아이스 아메리카노 한 잔이요"]:
        assert tidy_sentence(s, 1) == s


def test_drop_unfinished_word_only_when_truncated():
    assert tidy_sentence("아침 7시 반에 예약 가능합", 1, truncated=True) == "아침 7시 반에 예약"
    assert tidy_sentence("아침 7시 반에 예약 가능합", 1) == "아침 7시 반에 예약 가능합"


def test_typed_part_is_kept():
    # 사용자가 이미 친 "네 네" 는 반복이어도 자르지 않음
    assert tidy_sentence("네 네 알겠어요", 4) == "네 네 알겠어요"
    assert tidy_sentence("감사합니다", 3) == "감사합니다"
