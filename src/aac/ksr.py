"""KSR(키 입력 절감률) 시뮬레이션. 논문 노트북의 simulate_lstm_ksr_final 과 같은 로직.

처음 init_len 글자는 직접 입력 -> 모델이 최대 max_gen 글자 생성 ->
정답과 앞에서부터 일치하는 만큼 한 번에 수락(1 동작), 하나도 안 맞으면 1글자 직접 입력(1 동작).
KSR = (직접 입력 글자 수 - 동작 수) / 직접 입력 글자 수 * 100
"""

def ksr_sim(predictor, m, sentence, prev, use_context, max_gen=15, init_len=2):
    sentence = str(sentence)
    cur = sentence[:init_len]
    direct = len(sentence)
    actions = init_len
    while len(cur) < len(sentence):
        gold = sentence[len(cur):]
        # 실험 때와 동일: 이전 발화(최대 3개)를 그대로 공백으로 연결
        text = " ".join(list(prev) + [cur]) if use_context else cur
        pred = predictor.gen_continuation(m, text, max_gen)
        k = 0
        for a, b in zip(pred, gold):
            if a != b:
                break
            k += 1
        cur += gold[:k] if k > 0 else gold[0]
        actions += 1
    return (direct - actions) / direct * 100
