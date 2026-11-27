# AAC 입력 도우미 — KoGPT2 + LoRA 한국어 다음 글자 예측

ALS 등으로 말하기 어려워 문자판(AAC)으로 대화하는 사람을 위해, **상대방이 한 말(대화 문맥)과 입력 중인 글자**를 보고
**다음 글자 후보와 문장**을 추천해 누르는 횟수를 줄이는 시스템. 사전학습 언어모델 `skt/kogpt2-base-v2`를 LoRA로 파인튜닝했다.

## 빠르게 실행 (GPU 없어도 됨, Windows · Python 3.12에서 확인)
```bash
python -m venv .venv
.venv\Scripts\activate                      # macOS/Linux: source .venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
python demo/server.py                       # 처음 실행 때 KoGPT2(약 500MB)를 내려받음
```
모델을 불러온 뒤 브라우저에서 **http://localhost:8000** 을 연다. 화면 오른쪽 위 **❓ 사용법** 에 기능 설명이 있다.
- 학습된 LoRA 어댑터는 `checkpoints/`에 들어 있어 학습 없이 바로 동작한다.
- CPU에서는 추천이 몇 초~수십 초 걸릴 수 있다 (발표 시연은 Colab GPU: `notebooks/03_demo_server.ipynb`).
- 음성 입력(Whisper)은 ffmpeg가 있어야 켜진다. 없으면 음성 입력만 꺼지고 나머지는 동작. 끄고 빨리 켜려면 `AAC_STT=0`.
- `peft` import에서 torchao 오류가 나면 `pip uninstall -y torchao`.

## 주요 기능 (`demo/index.html` + `demo/server.py`)
- 다음 글자 후보 5개(확률 막대), 자동완성 문장 3개, 상대방 말만 넣어도 답장 추천
- **조합 중 음절 완성**: 초성만 쳐도(ㄱ) 감·고… 처럼 그 음절이 될 글자 후보
- **초성 약어 입력**: `ㅋㄷㄹ ㅎㄱㅇ` → "카드로 할게요" (Google SpeakFaster의 '첫 글자만 치기'를 한국어 초성으로)
- 두벌식 화면 키보드(기호·숫자), 머무르면 선택, 스위치 스캔, 고대비·글자 크기, 내 문구, 되돌리기, 도움 요청(화면 경보)
- 말할 때마다 "키보드만이면 몇 번 눌렀을지" 대비 절약 표시

## 결과 요약 (시뮬레이션 기준, 상세는 `docs/RESULTS.md`)
| 평가 | 결과 |
|---|---|
| Test 5,480문장 KSR | N-gram 19.41~21.25%, LSTM 22.70~23.43% (졸업논문) / **KoGPT2+LoRA prefix 24.18%, context 28.49%** |
| 문맥 효과 (KSR) | LoRA +4.31%p [4.0, 4.63] / LSTM +0.73%p |
| 화면 기준 선택 횟수 절감 (Valid 300) | LoRA context 46.24% (키보드만 대비) |
| 조합 중 음절 완성 (Valid 200) | 선택 +1.62%p, 스캔 단계 +4.14%p |
| 초성 약어 입력 (Valid 200) | context 후보 3개 안에 정답 55.0% (prefix 44.5%) |

한계: 모두 시뮬레이션이며 실제 AAC 사용자 검증은 하지 않았다. LSTM과는 디코딩 방식·모델 크기가 달라 원인을 나눠 말할 수 없다.

## 폴더 구조
```
src/aac/        model.py(글자 Top-k·자동완성·초성 펼치기) data.py ksr.py uisim.py(화면 시뮬레이션) hangul.py(한글 조합기)
scripts/        train_lora.py eval_topk.py eval_ksr.py eval_ui_sim.py eval_initials.py make_submission.py
demo/           server.py(FastAPI) index.html(화면)
checkpoints/    lora_prefix/ lora_context/  (학습된 어댑터)
tests/          pytest + node 테스트 (화면 JS 코드와 파이썬 구현을 서로 대조)
notebooks/      01 데이터 준비(전처리) · 02 Test KSR 평가 · 03 시연 서버 (Colab)
docs/           RESULTS(결과) DATA_PREP(전처리) AAC_COMPARISON(실제 AAC 앱 비교) DEMO_SCENARIOS TODO
data/           pkl 넣는 곳 (용량 때문에 제출본에는 없음)
```

## 학습·평가 (데이터 pkl과 GPU 필요)
`data/`에 `train_context.pkl`, `valid_context.pkl`, `test_context.pkl` 을 넣는다 (만드는 방법: `docs/DATA_PREP.md`).
```bash
python scripts/train_lora.py --mode context        # 이미 어댑터가 있으면 멈춤 (--out 다른 경로 / --overwrite)
python scripts/eval_topk.py --n 2000               # Valid Top-k + 신뢰구간
python scripts/eval_ksr.py --split test            # Test KSR (모델당 약 100분, 이어하기 지원)
python scripts/eval_ui_sim.py --split valid --n 300                                    # 화면 기준 입력 비용
python scripts/eval_ui_sim.py --split valid --n 200 --modes screen jamo --models ctx   # 음절 완성 켬/끔
python scripts/eval_initials.py --split valid --n 200                                  # 초성 약어 입력
```
Test는 최종 평가에만 쓰고 설정은 Valid로 정했다. 경로는 프로젝트 루트 기준이며 `AAC_DATA_DIR`, `AAC_CKPT_DIR`, `AAC_RESULTS_DIR` 로 바꿀 수 있다.

## 테스트
```bash
python -m pytest tests -q              # 데이터 pkl이 없으면 데이터 검사는 건너뜀
node tests/hangul_composer.test.js     # node 가 있을 때
```
