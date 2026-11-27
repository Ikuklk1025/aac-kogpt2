# 데이터 전처리 (pkl 만드는 과정)

전처리 코드: **`notebooks/01_데이터준비_KoGPT2.ipynb`** (Colab, 졸업논문 노트북에서 필요한 STEP만 추출).
실행 순서 `0 → 22-2 → 22-3 → 23 → 24 → 29 → 30 → 저장`, 원본 ZIP `한국어대화_new_260226.zip` 필요.
Test KSR 평가는 `notebooks/02_KoGPT2_Test평가.ipynb` (같은 로직을 정리한 것이 `scripts/eval_ksr.py`).
아래 "검증"의 항목은 `tests/test_data.py`가 실제 pkl로 확인한다.

| 노트북 STEP | 하는 일 |
|---|---|
| 22-2 | 원본 ZIP → 연구 대상 5개 영역 재구축 |
| 22-3 | SENTENCEID 정리, DIALOGUE_ID 생성 |
| 23 | 대화 단위 Train / Valid / Test 분할 |
| 24 | 다음 글자 예측용 prefix 데이터 (첫 발화 제외) |
| 29 | 대화 문맥 (이전 최대 3발화) |
| 30 | 문맥 + prefix 연결 → 최종 입력 |

## 원본
- AI-Hub 한국어 대화, 5개 영역: A 음식점, B 의류, D 소매점, E 생활서비스, F 카페 (원본 ZIP은 용량·이용 조건 때문에 저장소에 넣지 않음)
- 대화 4,229개 / 65,447행

## 처리 순서
1. **대화 단위 분할**: 80/10/10, `DOMAINID` 기준 층화, `random_state=42`
   → 대화 수 Train 3,383 / Valid 423 / Test 423, 발화 수 Train 52,553 / Valid 6,834 / Test 6,060
2. **발화마다 prefix 행 만들기**: 각 발화(첫 발화 제외)를 앞에서부터 잘라 `PREFIX`(최소 2글자)와 그다음 글자 `NEXT_CHAR`를 만든다
3. **문맥 붙이기**: `PREVIOUS_CONTEXT` = 같은 대화의 이전 발화 최대 3개(화자 태그 없음), `CONTEXT` = 이전 발화 + 현재 `PREFIX`를 공백으로 연결
4. 결과 행 수: Train 699,235 / Valid 91,039 / Test 79,750

## 컬럼
`DIALOGUE_ID, DOMAINID, SPEAKER, SENTENCEID, SENTENCE, PREFIX, NEXT_CHAR, TARGET_KEY, PREVIOUS_CONTEXT, CONTEXT_FULL, CONTEXT`
- **`CONTEXT_FULL`은 현재 문장 전체가 들어 있어 모델 입력으로 쓰면 정답이 샌다 → 쓰지 않음.** 입력은 `PREFIX` 또는 `CONTEXT`만
- 문장 단위로 쓸 때는 `TARGET_KEY` 기준 중복 제거 (`src/aac/data.py:build_turns`)

## 검증 (`python -m pytest tests/test_data.py`)
- 행 수가 위와 같음
- Train / Valid / Test 사이에 겹치는 대화 없음
- `PREFIX`는 2글자 이상이고 `PREFIX + NEXT_CHAR`가 문장 앞부분과 일치
- `CONTEXT` = 이전 최대 3발화 + `PREFIX` (정답 누출 없음)
- KSR 평가 대상(길이 3 이상 문장, Test) 5,480개
