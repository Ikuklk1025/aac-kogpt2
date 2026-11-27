"""파이썬 조합기(aac.hangul.Composer)가 화면 조합 코드와 똑같이 동작하는지 + 음절 완성 판정."""
import json
import os
import random
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from aac.hangul import CHO, JUNG, Composer, can_complete  # noqa: E402


def test_can_complete():
    assert can_complete("감", "ㄱ") and can_complete("고", "ㄱ")
    assert not can_complete("꽃", "ㄱ")                    # ㄲ 은 ⇧+ㄱ, 다른 초성
    assert can_complete("감", "ㄱㅏ") and not can_complete("거", "ㄱㅏ")
    assert can_complete("과", "ㄱㅗ") and can_complete("괜", "ㄱㅗ")   # ㅗ+ㅏ, ㅗ+ㅐ
    assert can_complete("의", "ㅇㅡ") and not can_complete("이", "ㅇㅡ")
    assert not can_complete("?", "ㄱ") and not can_complete("감", "")


def test_pending_states():
    c = Composer()
    for j, (val, pend) in zip("ㄱㅏㅁㅅㅏ", [("ㄱ", "ㄱ"), ("가", "ㄱㅏ"), ("감", ""), ("감ㅅ", "ㅅ"), ("감사", "ㅅㅏ")]):
        c.jamo(j)
        assert (c.value, c.pending()) == (val, pend)
    c.add_text(" ")
    assert (c.value, c.pending()) == ("감사 ", "")


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_same_as_screen_composer(tmp_path):
    rng = random.Random(0)
    keys = CHO + JUNG + ["<BS>", "<TXT> ", "<TXT>?"]
    weights = [3] * len(CHO) + [3] * len(JUNG) + [2, 2, 1]
    cases = [rng.choices(keys, weights, k=rng.randint(1, 25)) for _ in range(3000)]

    py = []
    for acts in cases:
        c, tr = Composer(), []
        for x in acts:
            if x == "<BS>":
                c.backspace()
            elif x.startswith("<TXT>"):
                c.add_text(x[5:])
            else:
                c.jamo(x)
            tr.append([c.value, f"{c.cho}|{c.jung}|{c.jong}"])
        py.append(tr)

    f = tmp_path / "cases.json"
    f.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", os.path.join(HERE, "composer_trace.js"), str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    bad = [(cases[i], py[i], js[i]) for i in range(len(cases)) if py[i] != js[i]]
    assert not bad, bad[:3]


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_can_complete_same_as_screen(tmp_path):
    rng = random.Random(1)
    sylls = [chr(0xAC00 + rng.randrange(11172)) for _ in range(3000)] + list("?a 1ㄱ")
    pends = CHO + [c + j for c in CHO for j in JUNG]
    cases = [[s, rng.choice(pends)] for s in sylls]
    cases += [["과", "ㄱㅗ"], ["괜", "ㄱㅗ"], ["의", "ㅇㅡ"], ["감", "ㄱ"]]
    f = tmp_path / "cases.json"
    f.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", os.path.join(HERE, "cancomplete_check.js"), str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [can_complete(s, p) for s, p in cases]


def test_initials():
    from aac.hangul import initials, is_initials_input
    assert initials("네 봉투에 담아주세요?") == "ㄴ ㅂㅌㅇ ㄷㅇㅈㅅㅇ?"
    assert is_initials_input("ㄴ ㅂㅌㅇ") and is_initials_input("ㄱㅅㅎㄴㄷ")
    assert not is_initials_input("ㄱ")            # 초성 하나는 그냥 치는 중
    assert not is_initials_input("감ㅅ")          # 음절이 섞이면 일반 입력
    assert not is_initials_input("ㄱㅏ")          # 모음이 있으면 일반 입력


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_initials_same_as_screen(tmp_path):
    from aac.hangul import initials, is_initials_input
    strs = ["네 봉투에 담아주세요?", "ㄴ ㅂㅌㅇ", "ㄱ", "감ㅅ", "ㄱㅏ", "ㅋㅋ", "  ㄱ ㄴ ", "7시 ㄱㄴ", "a b", ""]
    rng = random.Random(2)
    pool = CHO + JUNG + list(" ?1가나다힣")
    strs += ["".join(rng.choices(pool, k=rng.randint(1, 8))) for _ in range(500)]
    cases = [["initialsOf", s] for s in strs] + [["isInitialsInput", s] for s in strs]
    f = tmp_path / "cases.json"
    f.write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", os.path.join(HERE, "jsfn_check.js"), str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [initials(s) for s in strs] + [is_initials_input(s) for s in strs]
