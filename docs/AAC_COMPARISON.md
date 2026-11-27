# 실제 AAC 앱·연구와 비교 (2026-11-06 조사)

웹 검색으로 확인한 내용만 적음. 앱 기능은 대부분 **제조사·앱스토어 설명**이라 실제 성능이 아니라 "이런 기능이 있다" 수준. 가격·기능은 자주 바뀜.

## 1. 조사한 것
| 이름 | 종류 | 확인된 특징 | 출처 |
|---|---|---|---|
| **Proloquo4Text** (AssistiveWare) | 글자 기반 AAC 앱 (iOS·Mac) | 단어·문장 예측(입력한 내용으로 다음 단어 제안, 스스로 학습하는 PolyPredix), 한 화면 배치, 150개 넘는 음성 + Apple Personal Voice 지원, 스위치 제어·VoiceOver 지원, 18개 언어(한국어는 목록에 없음) | [제품 페이지](https://www.assistiveware.com/products/proloquo4text), [FAAST](https://faast.org/product/proloquo4text-text-based-aac-app/) |
| **Predictable** (Therapy Box) | 글자 기반 AAC 앱 | ALS/MND 등 대상, 사용 패턴을 배우는 단어 예측, 문구 은행(웹에서 편집, 범주, 영상·링크 연결), 키보드 배치·고대비·예측 글자 크기 조절 | [App Store](https://apps.apple.com/pt/app/predictable/id404445007), [assistivetech](https://www.assistivetech.com.au/products/predictable-app-for-ipad) |
| **Grid 3** (Smartbox) | AAC 소프트웨어 | 시선 추적·터치·스위치·포인팅 지원, 스캔 속도·방식·소리 피드백 설정, 전용 하드웨어로 조명·문·TV 등 **환경 제어** | [Inclusive TLC](https://www.inclusive.com/grid-3-from-smartbox.html), [SET-BC](https://www.setbc.org/resources/grid-3/) |
| **Look to Speak** (Google) | 실험용 안드로이드 앱 | 전면 카메라로 **시선 방향**(왼쪽/오른쪽/위)을 읽어 미리 써 둔 문구를 고름, 문구 편집, 데이터가 폰 밖으로 안 나감 | [Google 블로그](https://blog.google/outreach-initiatives/accessibility/look-to-speak/), [실험 페이지](https://experiments.withgoogle.com/looktospeak) |
| **Live Speech / Personal Voice** (Apple) | OS 접근성 기능 | 글로 쓴 말을 통화·대면 대화에서 읽어줌, 짧은 녹음으로 **내 목소리** 만들기(기기 안에서 처리), ALS 단체 Team Gleason과 개발 (2023 발표 기사 기준) | [9to5Mac](https://9to5mac.com/2023/06/10/apple-personal-voice-creation-feature-ios-17/), [gHacks](https://ghacks.net/2023/05/17/apple-previews-assistive-access-personal-voice-live-speech-and-other-accessibility-improvements) |
| **SpeakFaster** (Google 연구) | 연구 시제품 | ALS 시선 입력 사용자용. **단어 첫 글자만 치면 LLM이 문장 후보 5개로 펼침**, 안 맞으면 글자 더 치기·대체 단어 고르기. 시뮬레이션에서 기존 예측 키보드보다 동작 절감이 큼, ALS 사용자 2명 실험에서 입력 속도 향상 (참가자가 매우 적음) | [Nature Communications 논문(PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11530652), [Google 블로그](https://research.google/blog/speakfaster-revolutionizing-communication-for-people-with-severe-motor-impairments/) |
| **나의AAC** (엔씨문화재단) | 국내 그림상징 AAC 앱 | 2015년부터 무료, 개편으로 AI 음성·어휘 확대, 사진으로 상징 추가·공유 (기사에 글자 예측 언급 없음) | [아이뉴스24](https://www.inews24.com/view/1695688) |
| **마이토키스마트** 연구 | 국내 AAC 기기 사용성 평가 | 뇌병변장애인 10명 대상 글자판 **단어 예측** 사용성 평가. 국내 AAC 연구는 아동용 그림상징 중심이고 성인 글자판 연구는 적다는 지적 | [KoreaScience](https://koreascience.kr/article/JAKO201515139872147.page?lang=ko) |
| 국내 AAC 앱 12종 분석 연구 | 논문 | 같은 문장 '물 주세요'도 앱에 따라 최소 2단계 ~ 최대 23단계 | [교보 스콜라](https://scholar.kyobobook.co.kr/article/detail/4050068295157) |

## 2. 우리 프로젝트와 같은 점
- 글자 기반 + **단어/문장 예측**으로 누르는 횟수 줄이기 (Proloquo4Text, Predictable, 마이토키와 같은 방향)
- **개인 문구**(⭐ 내 문구) ≈ 문구 은행 / 빠른 문구
- **스위치 스캔**, 스캔 속도 조절, 고대비, 글자 크기 조절 (Grid 3, Predictable)
- **한 화면 배치** (Proloquo4Text도 한 화면 강조)

## 3. 우리만의 점 (조사한 범위에서)
- **상대방 말(음성인식)을 문맥으로 써서** 다음 글자·답장을 추천. 조사한 상용 앱의 예측 설명은 "사용자가 친 내용·사용 패턴" 기반이었음 (상대방 말 활용은 확인 못 함 — 없다는 뜻은 아님)
- **한국어 자모 단위**: 초성만 쳐도 음절 후보(조합 중 음절 완성). Proloquo4Text 지원 언어 목록에 한국어 없음, 국내 성인 글자판 연구가 적다는 지적
- **입력 절감을 숫자로 평가**: Test KSR + 화면 기준 시뮬레이션(선택 횟수·스캔 단계). 화면에 "키보드만이면 N번" 표시

## 4. 실제 앱에 있고 우리에겐 없는 것
| 없는 것 | 실제 앱 예 | 우리 상황 |
|---|---|---|
| **실제 사용자 검증** | SpeakFaster(ALS 2명), 마이토키(10명) | 없음 → 향후 과제 |
| **사용하면서 배우는 예측** | Proloquo4Text, Predictable | 모델은 고정, 내 문구만 저장 |
| **내 목소리 / 다양한 음성** | Personal Voice, 150+ 음성 | 브라우저 기본 음성 |
| **기기 안에서 동작(오프라인·개인정보)** | Look to Speak, Personal Voice | 서버(GPU) 필요, 대화가 서버로 감 |
| **시선 추적기 직접 연동 / 카메라 시선** | Grid 3, Look to Speak | '머무르면 선택'은 마우스처럼 움직이는 장치 가정 |
| **환경 제어**(조명·TV) | Grid 3 | 없음 (범위 밖) |
| **문구 범주·공유·웹 편집** | Predictable | 목록만 |
| **그림상징**(글을 못 읽는 사용자) | 나의AAC | 글자 기반 (ALS 등 글을 아는 성인 대상) |

## 5. 배울 점 → 해볼 만한 것
1. **초성 약어 입력** (SpeakFaster의 "첫 글자만 치기"를 한국어로): `ㄴ ㅂㅌㅇ ㄷㅇㅈㅅㅇ` → "네 봉투에 담아주세요". **11/6 구현 완료** (재학습 없이 초성 제약 빔 탐색). 정확도는 `scripts/eval_initials.py`로 Valid 측정 예정. SpeakFaster는 단어 첫 글자, 우리는 음절마다 초성 (한국어 초성 검색 습관에 맞춤)
2. **말한 문장으로 예측 개인화**: 지금은 문구 저장만 → 자주 쓴 문장·단어를 추천 순위에 반영
3. **발표 멘트**: "상용 앱은 사용자가 친 글만 보는데(조사 범위), 이 프로젝트는 상대방 말까지 본다" + "실제 앱들은 사용자 실험을 했고 우리는 아직 안 했다"를 같이 말하기
