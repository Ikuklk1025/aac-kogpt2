"""한글 자모 유틸 + 데모 화면(demo/index.html)의 두벌식 조합기를 파이썬으로 옮긴 것.

조합기는 화면과 똑같이 동작해야 시뮬레이션이 의미가 있다 → tests/test_hangul.py 가
node 로 index.html 의 조합 코드와 무작위 키 입력 결과를 한 단계씩 대조한다.
"""
CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
JUNG = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
JONG = [""] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
VOW_COMBO = {"ㅗㅏ": "ㅘ", "ㅗㅐ": "ㅙ", "ㅗㅣ": "ㅚ", "ㅜㅓ": "ㅝ", "ㅜㅔ": "ㅞ", "ㅜㅣ": "ㅟ", "ㅡㅣ": "ㅢ"}
JONG_COMBO = {"ㄱㅅ": "ㄳ", "ㄴㅈ": "ㄵ", "ㄴㅎ": "ㄶ", "ㄹㄱ": "ㄺ", "ㄹㅁ": "ㄻ", "ㄹㅂ": "ㄼ", "ㄹㅅ": "ㄽ",
              "ㄹㅌ": "ㄾ", "ㄹㅍ": "ㄿ", "ㄹㅎ": "ㅀ", "ㅂㅅ": "ㅄ"}
VOW_SPLIT = {v: (k[0], k[1]) for k, v in VOW_COMBO.items()}
JONG_SPLIT = {v: (k[0], k[1]) for k, v in JONG_COMBO.items()}


def decompose(ch):
    """음절 -> (초성, 중성, 종성). 한글 음절이 아니면 None."""
    if not ("가" <= ch <= "힣"):
        return None
    c = ord(ch) - 0xAC00
    return CHO[c // 588], JUNG[(c % 588) // 28], JONG[c % 28]


def can_complete(ch, pending):
    """조합 중인 자모(초성, 또는 초성+중성)에 키를 더 눌러 ch 가 될 수 있는지.
    예) pending 'ㄱ' -> 감/고/꽃(X, ㄲ은 다른 키) / 'ㄱㅗ' -> 고/곤/과/괜 (ㅗ+ㅏ=ㅘ)"""
    d = decompose(ch)
    if d is None or not pending or d[0] != pending[0]:
        return False
    if len(pending) == 1:
        return True
    j = pending[1]
    return d[1] == j or VOW_SPLIT.get(d[1], ("",))[0] == j


class Composer:
    """index.html 의 jamo / backspace / setText / addText 와 같은 동작."""

    def __init__(self):
        self.value = ""
        self.cho = self.jung = self.jong = ""

    def empty(self):
        return not (self.cho or self.jung or self.jong)

    def comp(self):
        if self.cho and self.jung:
            return chr(0xAC00 + (CHO.index(self.cho) * 21 + JUNG.index(self.jung)) * 28 + JONG.index(self.jong))
        return self.cho or self.jung

    def base(self):
        return self.value if self.empty() else self.value[:-1]

    def _reset(self):
        self.cho = self.jung = self.jong = ""

    def jamo(self, j):
        base = self.base()

        def commit():
            nonlocal base
            base += self.comp()
            self._reset()

        if j in JUNG:
            if self.jong:
                first, second = "", self.jong
                if self.jong in JONG_SPLIT:
                    first, second = JONG_SPLIT[self.jong]
                self.jong = first
                commit()
                self.cho, self.jung = second, j
            elif self.jung:
                c = VOW_COMBO.get(self.jung + j)
                if c:
                    self.jung = c
                else:
                    commit()
                    self.jung = j
            elif self.cho:
                self.jung = j
            else:
                self.jung = j
        else:
            if self.jong:
                c = JONG_COMBO.get(self.jong + j)
                if c:
                    self.jong = c
                else:
                    commit()
                    self.cho = j
            elif self.cho and self.jung:
                if j in JONG:
                    self.jong = j
                else:
                    commit()
                    self.cho = j
            elif self.cho or self.jung:
                commit()
                self.cho = j
            else:
                self.cho = j
        self.value = base + self.comp()

    def backspace(self):
        if not self.empty():
            base = self.base()
            if self.jong:
                self.jong = JONG_SPLIT[self.jong][0] if self.jong in JONG_SPLIT else ""
            elif self.jung:
                self.jung = VOW_SPLIT[self.jung][0] if self.jung in VOW_SPLIT else ""
            else:
                self.cho = ""
            self.value = base + self.comp()
        else:
            self.value = self.value[:-1]

    def set_text(self, t):
        self._reset()
        self.value = t

    def add_text(self, t):
        base = self.base() + self.comp()
        self._reset()
        self.value = base + t

    def pending(self):
        """화면이 '조합 중 음절 완성' 추천을 요청하는 상태면 그 자모('ㄱ' / 'ㄱㅏ'), 아니면 ''.
        종성까지 들어간 상태(예: 감)는 다음 자모에 따라 갈라질 수 있어서 완성된 글자로 본다."""
        if self.cho and not self.jong:
            return self.cho + self.jung
        return ""


def initials(s):
    """음절을 초성으로 바꾼다 (나머지 글자는 그대로). '네 봉투?' -> 'ㄴ ㅂㅌ?'"""
    return "".join(CHO[(ord(c) - 0xAC00) // 588] if "가" <= c <= "힣" else c for c in s)


def is_initials_input(s):
    """초성 약어 입력으로 볼지: 초성(자음)이 2개 이상이고 한글 음절·모음이 없음. 예) 'ㄴ ㅂㅌㅇ'"""
    t = s.strip()
    return sum(c in CHO for c in t) >= 2 and not any("가" <= c <= "힣" or c in JUNG for c in t)
