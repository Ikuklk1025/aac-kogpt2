"""데모 화면(demo/index.html) 기준 입력 비용 시뮬레이션.

KSR은 '글자 1개 = 키 1번'으로 세고, 후보를 훑어보는 비용은 0으로 본다. 실제 화면에서는
  - 한글 한 글자를 자모 키 2~4번(쌍자음·ㅒ·ㅖ는 ⇧ 포함)으로 입력하고
  - 스위치 스캔이면 원하는 버튼까지 줄/버튼을 하나씩 넘겨야 한다.
그래서 화면 배치를 그대로 옮겨 두 가지를 센다.
  - 선택 횟수: 버튼을 누른 횟수 (터치/머무르면 선택 기준)
  - 스캔 단계: 줄 스캔 칸 수 + 버튼 스캔 칸 수 (스위치 1개 행-열 스캔 기준, 선택마다 처음 줄부터 다시)

사용자 모델(가정): 정답 문장을 알고 있고, 매 글자 경계에서
  1) 추천 문장 중 정답의 앞부분과 일치하고 2글자 이상 나아가는 가장 긴 것을 고른다
  2) 아니면 다음 글자 후보 / 화면 키보드 중 더 싼 쪽으로 한 글자를 입력한다
추천은 글자 경계에서만 받는다고 가정한다(실제 화면은 초성+중성 상태에서도 요청함).
키보드에 없는 글자(영문, # 등)는 1번 선택으로 친다고 가정하고 개수를 따로 센다.
화면 배치를 바꾸면 여기도 같이 고칠 것.
"""
from dataclasses import dataclass, field

from .hangul import CHO, JONG, JUNG, Composer

# index.html 의 ROWS / ROWS_NUM / SHIFT 와 같은 배치
KO_ROWS = [list("ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ"), list("ㅁㄴㅇㄹㅎㅗㅓㅏㅣ"), ["⇧"] + list("ㅋㅌㅊㅍㅠㅜㅡ"), ["?", ".", ",", "!", "123"]]
NUM_ROWS = [list("12345"), list("67890"), list("%~-/"), ["?", ".", ",", "!", "가"]]
SHIFTED = {"ㅃ": "ㅂ", "ㅉ": "ㅈ", "ㄸ": "ㄷ", "ㄲ": "ㄱ", "ㅆ": "ㅅ", "ㅒ": "ㅐ", "ㅖ": "ㅔ"}
SPLIT = {"ㅘ": "ㅗㅏ", "ㅙ": "ㅗㅐ", "ㅚ": "ㅗㅣ", "ㅝ": "ㅜㅓ", "ㅞ": "ㅜㅔ", "ㅟ": "ㅜㅣ", "ㅢ": "ㅡㅣ",
         "ㄳ": "ㄱㅅ", "ㄵ": "ㄴㅈ", "ㄶ": "ㄴㅎ", "ㄺ": "ㄹㄱ", "ㄻ": "ㄹㅁ", "ㄼ": "ㄹㅂ", "ㄽ": "ㄹㅅ",
         "ㄾ": "ㄹㅌ", "ㄿ": "ㄹㅍ", "ㅀ": "ㄹㅎ", "ㅄ": "ㅂㅅ"}
N_QUICK = 6        # '자주 쓰는 말' 기본 버튼 수 (내 문구 없음)


def _pos(rows):
    return {k: (r, i) for r, row in enumerate(rows) for i, k in enumerate(row)}


KO_POS, NUM_POS = _pos(KO_ROWS), _pos(NUM_ROWS)


def jamo_keys(ch):
    """한 글자를 화면 키보드로 칠 때 누르는 키 목록. 한글 음절/자모가 아니면 None."""
    keys = []

    def add(j):
        for x in SPLIT.get(j, j):
            if x in SHIFTED:
                keys.extend(["⇧", SHIFTED[x]])
            else:
                keys.append(x)

    if "가" <= ch <= "힣":
        c = ord(ch) - 0xAC00
        add(CHO[c // 588])
        add(JUNG[(c % 588) // 28])
        if c % 28:
            add(JONG[c % 28])
        return keys
    if ch in CHO or ch in JUNG or ch in JONG[1:]:
        add(ch)
        return keys
    return None


def screen_rows(has_cands, has_sents):
    """스위치 스캔이 도는 줄 순서 (index.html 의 data-row 순서, 버튼 없는 줄은 건너뜀)."""
    rows = ["sos", "partner", "quick"]
    if has_cands:
        rows.append("cands")
    if has_sents:
        rows.append("sents")
    return rows + ["k0", "k1", "k2", "k3", "ctl"]


def ticks(rows, row, idx):
    return rows.index(row) + 1 + idx + 1


@dataclass
class Cost:
    sel: int = 0          # 선택 횟수
    scan: int = 0         # 스캔 단계
    untyped: int = 0      # 키보드에 없는 글자 수
    picks: dict = field(default_factory=lambda: {"sent": 0, "cand": 0, "key": 0})


def type_char(ch, mode, rows, cost):
    """화면 키보드로 한 글자 입력. 바뀐 키보드 모드(ko/num)를 돌려준다."""
    if ch == " ":
        cost.sel += 1
        cost.scan += ticks(rows, "ctl", 0)
        return mode
    keys = jamo_keys(ch)
    if keys is not None:
        want = "ko"
    elif ch in NUM_POS:
        keys, want = [ch], ("num" if ch not in KO_POS else mode)
    else:                                    # 영문·특수문자: 키 없음 -> 1번으로 가정
        cost.untyped += 1
        cost.sel += 1
        cost.scan += len(rows) + 2
        return mode
    if want != mode:                         # 123 / 가 키로 모드 전환
        toggle = (KO_POS if mode == "ko" else NUM_POS)["123" if mode == "ko" else "가"]
        cost.sel += 1
        cost.scan += ticks(rows, f"k{toggle[0]}", toggle[1])
        mode = want
    pos = KO_POS if mode == "ko" else NUM_POS
    for k in keys:
        r, i = pos[k]
        cost.sel += 1
        cost.scan += ticks(rows, f"k{r}", i)
    return mode


def simulate(sentence, suggest_fn=None):
    """suggest_fn(cur) -> (cands: [글자], sents: [문장]). None 이면 추천 없이 키보드만."""
    gold = str(sentence).replace("\xa0", " ")
    cur, mode, cost = "", "ko", Cost()
    while len(cur) < len(gold):
        cands, sents = suggest_fn(cur) if (suggest_fn and cur.strip()) else ([], [])
        sents = [s for s in sents if s.startswith(cur) and s != cur]       # 화면과 같은 필터
        rows = screen_rows(bool(cands), bool(sents))

        ok = [(len(s), i) for i, s in enumerate(sents) if gold.startswith(s)]
        if ok and max(ok)[0] - len(cur) >= 2:
            n, i = max(ok, key=lambda x: (x[0], -x[1]))
            cost.sel += 1
            cost.scan += ticks(rows, "sents", i)
            cost.picks["sent"] += 1
            cur = gold[:n]
            continue

        nxt = gold[len(cur)]
        key_cost = Cost()
        new_mode = type_char(nxt, mode, rows, key_cost)
        if nxt in cands and (1, ticks(rows, "cands", cands.index(nxt))) <= (key_cost.sel, key_cost.scan):
            cost.sel += 1
            cost.scan += ticks(rows, "cands", cands.index(nxt))
            cost.picks["cand"] += 1
        else:
            cost.sel += key_cost.sel
            cost.scan += key_cost.scan
            cost.untyped += key_cost.untyped
            cost.picks["key"] += 1
            mode = new_mode
        cur += nxt
    return cost


# ---------- 키 하나씩 재생하는 시뮬레이션 (조합 중 음절 완성 비교용) ----------
# simulate() 는 글자 경계에서만 추천을 받는다고 가정한다. 실제 화면은 키를 누를 때마다 조합 상태가 바뀌고
# 그 상태에 맞는 추천을 받으므로, 화면 조합기(Composer)로 키를 하나씩 재생하며 센다.

def char_steps(ch, mode):
    """한 글자를 키보드로 칠 때의 단계 [(줄, 칸, 조합기 동작, 누른 뒤 모드)], 키보드에 없는 글자면 untyped=True."""
    if ch == " ":
        return [("ctl", 0, ("text", " "), mode)], False
    keys = jamo_keys(ch)
    if keys is None and ch not in NUM_POS:
        return [None], True                              # 키 없음: 1번으로 가정 (simulate 와 같음)
    steps = []
    want = "ko" if keys is not None else ("num" if ch not in KO_POS else mode)
    if want != mode:
        r, i = (KO_POS if mode == "ko" else NUM_POS)["123" if mode == "ko" else "가"]
        steps.append((f"k{r}", i, None, want))
        mode = want
    pos = KO_POS if mode == "ko" else NUM_POS
    if keys is None:
        r, i = pos[ch]
        return steps + [(f"k{r}", i, ("text", ch), mode)], False
    shift = False
    for k in keys:
        r, i = pos[k]
        if k == "⇧":
            steps.append((f"k{r}", i, None, mode))
            shift = True
            continue
        j = next((s for s, b in SHIFTED.items() if b == k), k) if shift else k
        shift = False
        steps.append((f"k{r}", i, ("jamo", j), mode))
    return steps, False


def request_state(comp, jamo):
    """화면 sugState() 와 같음: (cur, pending) 또는 None(추천 요청 안 함)."""
    if jamo and comp.cho and not comp.jong:
        return comp.base(), comp.cho + comp.jung
    if not comp.empty() and not (comp.cho and comp.jung):
        return None
    return comp.value, ""


def simulate_typing(sentence, suggest_fn=None, jamo=True):
    """suggest_fn(cur, pending) -> (cands: [글자], sents: [문장]). None 이면 키보드만.
    jamo=False 는 지금까지의 화면(초성만 치면 추천 없음, 초성+중성은 완성된 글자로 봄).
    사용자 모델은 simulate() 와 같음: 2글자 이상 나아가는 추천 문장 > 맞는 후보 글자(남은 키보다 싸면) > 다음 키."""
    from .hangul import can_complete
    gold = str(sentence).replace("\xa0", " ")
    comp, cost, mode = Composer(), Cost(), "ko"
    i, steps, si, memo = 0, None, 0, {}
    while i < len(gold):
        q = request_state(comp, jamo)
        cands, sents = [], []
        if q is not None and suggest_fn is not None:
            if q not in memo:
                memo[q] = suggest_fn(*q)
            cands, sents = memo[q]
        cur, pend = q if q is not None else (comp.value, "")
        if pend:                                          # 화면 fits() 와 같은 필터
            sents = [s for s in sents if s.startswith(cur) and len(s) > len(cur) and can_complete(s[len(cur)], pend)]
        else:
            sents = [s for s in sents if s.startswith(comp.value) and s != comp.value]
        rows = screen_rows(bool(cands), bool(sents))

        ok = [(len(s), k) for k, s in enumerate(sents) if gold.startswith(s)]
        if ok and max(ok)[0] >= i + 2:
            n, k = max(ok, key=lambda x: (x[0], -x[1]))
            cost.sel += 1
            cost.scan += ticks(rows, "sents", k)
            cost.picks["sent"] += 1
            comp.set_text(gold[:n])
            i, steps = n, None
            continue

        if steps is None:
            steps, untyped = char_steps(gold[i], mode)
            si = 0
            if untyped:
                cost.untyped += 1
        left = steps[si:]
        left_cost = (len(left), sum(len(rows) + 2 if s is None else ticks(rows, s[0], s[1]) for s in left))
        base = cur if pend else comp.value
        hit = [k for k, c in enumerate(cands) if gold.startswith(base + c) and len(base + c) == i + 1]
        if hit and (1, ticks(rows, "cands", hit[0])) <= left_cost:
            cost.sel += 1
            cost.scan += ticks(rows, "cands", hit[0])
            cost.picks["cand"] += 1
            comp.set_text(gold[:i + 1])                   # 후보 선택 = 조합 상태를 비우고 글자 확정
            i, steps = i + 1, None
            continue

        s = steps[si]
        cost.sel += 1
        if s is None:
            cost.scan += len(rows) + 2
            comp.add_text(gold[i])
        else:
            cost.scan += ticks(rows, s[0], s[1])
            mode = s[3]
            if s[2] is not None:
                getattr(comp, "jamo" if s[2][0] == "jamo" else "add_text")(s[2][1])
        si += 1
        if si == len(steps):
            cost.picks["key"] += 1
            i, steps = i + 1, None
    return cost, comp.value
