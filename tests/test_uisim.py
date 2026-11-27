"""화면 기준 입력 비용 시뮬레이션 테스트 (모델 없이)."""
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from aac.data import DATA_DIR, build_turns, load_split  # noqa: E402
from aac.uisim import jamo_keys, screen_rows, simulate, ticks  # noqa: E402


def test_jamo_keys():
    assert jamo_keys("가") == ["ㄱ", "ㅏ"]
    assert jamo_keys("닭") == ["ㄷ", "ㅏ", "ㄹ", "ㄱ"]
    assert jamo_keys("꽃") == ["⇧", "ㄱ", "ㅗ", "ㅊ"]
    assert jamo_keys("왜") == ["ㅇ", "ㅗ", "ㅐ"]
    assert jamo_keys("값") == ["ㄱ", "ㅏ", "ㅂ", "ㅅ"]
    assert jamo_keys("있") == ["ㅇ", "ㅣ", "⇧", "ㅅ"]
    assert jamo_keys("예") == ["ㅇ", "⇧", "ㅔ"]
    assert jamo_keys("의") == ["ㅇ", "ㅡ", "ㅣ"]
    assert jamo_keys("ㅋ") == ["ㅋ"]
    assert jamo_keys("?") is None


def test_keyboard_only_cost():
    # 네(2) + 띄어쓰기(1) + 감(3) + 사(2) + ?(1)
    c = simulate("네 감사?")
    assert c.sel == 9 and c.untyped == 0
    assert c.picks == {"sent": 0, "cand": 0, "key": 5}


def test_digits_need_mode_switch():
    # 7: 123(1) + 7(1) / 시: 가(1) + ㅅㅣ(2)
    assert simulate("7시").sel == 5


def test_scan_ticks_follow_row_order():
    rows = screen_rows(False, False)
    assert rows[:3] == ["sos", "partner", "quick"]
    assert ticks(rows, "k0", 0) == 4 + 1          # 키보드 첫 줄은 4번째 줄, 첫 버튼
    assert simulate("가").scan == ticks(rows, "k0", 3) + ticks(rows, "k1", 7)


def test_sentence_suggestion_is_taken():
    gold = "감사합니다"

    def sug(cur):
        return [], [gold]            # 문장 추천만, 항상 정답
    c = simulate(gold, sug)
    # 첫 글자 '감'은 키보드(3번), 그다음 문장 선택 1번
    assert c.sel == 4 and c.picks["sent"] == 1


def test_wrong_suggestions_cost_nothing_extra_in_selections():
    def sug(cur):
        return ["x"], [cur + "틀림"]
    assert simulate("감사합니다", sug).sel == simulate("감사합니다").sel


def test_next_char_candidate_used_when_cheaper():
    def sug(cur):
        return ["합"], []
    c = simulate("감사합니다", sug)
    assert c.picks["cand"] == 1
    assert c.sel == simulate("감사합니다").sel - 3 + 1     # '합'(ㅎㅏㅂ 3번) -> 후보 1번


needs_node_and_data = [
    pytest.mark.skipif(shutil.which("node") is None, reason="node 없음"),
    pytest.mark.skipif(not os.path.exists(os.path.join(DATA_DIR, "valid_context.pkl")), reason="valid pkl 없음"),
]


def _run_node(script, cases, tmp_path):
    f = tmp_path / "cases.json"
    f.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    return subprocess.run(["node", os.path.join(HERE, script), str(f)],
                          capture_output=True, text=True, encoding="utf-8")


@needs_node_and_data[0]
@needs_node_and_data[1]
def test_screen_counter_matches_simulation(tmp_path):
    """화면의 '키보드만이면 N번' 표시가 시뮬레이션의 키보드만 선택 횟수와 같은지 (Valid 문장 전체)."""
    sents = build_turns(load_split("valid"))["SENTENCE"].astype(str)
    r = _run_node("kbcost_check.js", [[s, simulate(s).sel] for s in sents], tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr


@needs_node_and_data[0]
@needs_node_and_data[1]
def test_keys_reproduce_sentences_in_real_composer(tmp_path):
    """시뮬레이션이 세는 키 순서가 실제 화면 한글 조합에서 같은 문장을 만드는지 (Valid 문장 전체)."""
    sents = build_turns(load_split("valid"))["SENTENCE"].astype(str)
    cases = []
    for s in sents:
        s = s.replace("\xa0", " ")
        keys = []
        for ch in s:
            k = jamo_keys(ch)
            keys += k if k is not None else [ch]
        cases.append([keys, s])
    r = _run_node("uisim_keys_check.js", cases, tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr


# ---------- 키 하나씩 재생하는 시뮬레이션 ----------
from aac.uisim import simulate_typing  # noqa: E402


@pytest.mark.skipif(not os.path.exists(os.path.join(DATA_DIR, "valid_context.pkl")), reason="valid pkl 없음")
def test_typing_keyboard_only_matches_simulate():
    """추천 없이 키만 누르면: 화면 글자가 정답과 같고, 비용이 글자 경계 시뮬레이션과 똑같아야 한다 (Valid 전체)."""
    for s in build_turns(load_split("valid"))["SENTENCE"].astype(str):
        c, text = simulate_typing(s)
        b = simulate(s)
        assert text == s.replace("\xa0", " ")
        assert (c.sel, c.scan, c.untyped) == (b.sel, b.scan, b.untyped), s


def test_syllable_completion_saves_keys():
    def sug(cur, pending):
        return (["감", "고"], []) if pending == "ㄱ" else ([], [])
    # ㄱ(1) + 후보 '감'(1) + ㅅㅏ(2) = 4  vs  키보드만 ㄱㅏㅁㅅㅏ = 5
    c, text = simulate_typing("감사", sug, jamo=True)
    assert (c.sel, text, c.picks["cand"]) == (4, "감사", 1)
    c, _ = simulate_typing("감사", sug, jamo=False)       # 기존 화면: 초성만으로는 추천 요청 안 함
    assert c.sel == 5


def test_old_screen_treats_open_syllable_as_done():
    # 기존 화면: ㄱㅏ 를 치면 '가' 를 완성된 글자로 보고 다음 글자를 추천
    def sug(cur, pending):
        return (["방"], []) if (cur, pending) == ("가", "") else ([], [])
    c, _ = simulate_typing("가방", sug, jamo=False)
    assert c.sel == 3                                     # ㄱㅏ + 후보 '방'
    c, _ = simulate_typing("가방", sug, jamo=True)        # 새 방식은 ㄱㅏ 상태를 조합 중으로 봐서 이 후보를 못 받음
    assert c.sel == 5


def test_wrong_intermediate_display_is_handled():
    # '가나' 를 치는 중 ㄱㅏㄴ 은 화면에 '간' 으로 보임 -> '간' 기준 후보는 쓸 수 없음
    def sug(cur, pending):
        return (["다"], ["간다"]) if cur == "간" else ([], [])
    c, text = simulate_typing("가나", sug, jamo=True)
    assert text == "가나" and c.sel == 4 and c.picks["cand"] == 0
