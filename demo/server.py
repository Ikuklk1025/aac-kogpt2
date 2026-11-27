"""AAC 입력 도우미 데모 서버 (FastAPI).

    python demo/server.py            # http://localhost:8000
    AAC_STT=0 python demo/server.py  # 음성인식(Whisper) 끄기

- GPU가 없으면 추천이 많이 느릴 수 있음. 발표용은 Colab T4에서 실행하는 걸 권장.
- 마이크는 localhost 또는 https 주소에서만 브라우저가 허용한다.
- Colab에서 공개 링크가 필요하면 cloudflared 터널을 따로 연결(README 참고).
"""
import os
import shutil
import sys
import threading

import torch
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from aac.data import CKPT_DIR  # noqa: E402
from aac.model import CharPredictor, context_text, demo_suggest  # noqa: E402

PORT = int(os.environ.get("AAC_PORT", "8000"))
USE_STT = os.environ.get("AAC_STT", "1") == "1"

pred = CharPredictor()
pred.load_base("base")
pred.load_lora("lora_prefix", os.path.join(CKPT_DIR, "lora_prefix"))
pred.load_lora("lora_ctx", os.path.join(CKPT_DIR, "lora_context"))

asr = None
if USE_STT and shutil.which("ffmpeg") is None:
    # pipeline은 브라우저 녹음(webm) 바이트를 ffmpeg로 디코딩한다 -> 없으면 Whisper를 불러와도 인식 실패
    print("ffmpeg 없음 -> 음성 입력 비활성화 (ffmpeg 설치 후 다시 실행)", flush=True)
elif USE_STT:
    try:
        from transformers import pipeline
        asr = pipeline("automatic-speech-recognition", model="openai/whisper-small",
                       device=0 if torch.cuda.is_available() else -1)
    except Exception as e:  # 마이크만 빠지고 나머지는 동작
        print("Whisper 로드 실패(음성 입력 비활성화):", e)

with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
    HTML = f.read()

LOCK = threading.Lock()      # 모델 접근 직렬화
LAST = {}                    # 마지막 다음 글자 분포 {key, dist}
NEWEST = {"req": 0.0}        # 지금까지 받은 가장 새 추천 요청 시각 (창 하나 기준)
app = FastAPI()


class SuggestIn(BaseModel):
    prev: list[str] = []
    cur: str = ""
    use_ctx: bool = True
    part: str = "all"          # "cands": 다음 글자만(빠름) / "sents": 문장만 / "all"
    pending: str = ""          # 조합 중인 자모 ('ㄱ' / 'ㄱㅏ'). cur 는 그 앞까지 확정된 글자
    req: float = 0             # 화면이 요청을 만든 시각(ms). 더 새 요청이 오면 기다리던 옛 요청은 계산 없이 버림


class CmpIn(BaseModel):
    prev: list[str] = []
    cur: str = ""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML


@app.get("/api/health")
def api_health():
    return {"ok": True, "stt": asr is not None}


@app.post("/api/suggest")
def api_suggest(b: SuggestIn):
    # 답장 추천(빈 입력 + 문맥), 조합 중 음절 완성(pending)은 demo_suggest 설명 참고
    m = pred.models["lora_ctx"] if b.use_ctx else pred.models["lora_prefix"]
    NEWEST["req"] = max(NEWEST["req"], b.req)
    with LOCK:                                     # 후보 요청 직후 문장 요청이 오므로 마지막 분포 재사용
        if b.req and b.req < NEWEST["req"]:       # 키를 빨리 누르면 지난 요청이 쌓임 -> 화면은 어차피 안 씀
            return {"stale": True, "cands": [], "sents": []}
        cands, sents = demo_suggest(pred, m, b.prev, b.cur, b.pending, b.use_ctx,
                                    want_sents=b.part != "cands", cache=LAST)
    out = {"sents": sents}
    if b.part != "sents":
        out["cands"] = [{"c": c, "p": round(p, 3)} for c, p in cands]
    return out


@app.post("/api/compare")
def api_compare(b: CmpIn):
    if not b.cur.strip():
        return {"rows": []}
    rows = []
    with LOCK:
        for name, key, ctx in [("원본 KoGPT2 (입력 글자만)", "base", False),
                               ("LoRA prefix (입력 글자만)", "lora_prefix", False),
                               ("원본 KoGPT2 (대화 문맥)", "base", True),
                               ("LoRA context (대화 문맥)", "lora_ctx", True)]:
            t = context_text(b.prev, b.cur, ctx)
            rows.append([name] + [("␣" if c == " " else c)
                                  for c, _ in pred.next_char_dist(pred.models[key], t, 5)])
    return {"rows": rows}


@app.post("/api/stt")
async def api_stt(req: Request):
    data = await req.body()
    if asr is None:
        return JSONResponse({"error": "음성인식 모델이 없어요"}, status_code=503)

    def run():
        with LOCK:
            return asr(data, generate_kwargs={"language": "korean", "task": "transcribe"})["text"].strip()

    try:
        return {"text": await run_in_threadpool(run)}
    except Exception as e:
        return JSONResponse({"error": f"{type(e).__name__}: {e}"}, status_code=500)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
