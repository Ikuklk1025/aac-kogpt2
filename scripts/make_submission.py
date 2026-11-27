"""제출용 코드 묶음(zip) 만들기.

    python scripts/make_submission.py --name 학번_이름_code

넣는 것: 실행 코드(src, scripts, demo), 학습된 LoRA 어댑터(checkpoints, 약 13MB), 테스트, 노트북, 문서, README, requirements
빼는 것: 데이터 pkl(약 220MB, AI-Hub 원본에서 만든 것), 가상환경, 결과·캐시, AI 도우미용 지침 파일, 발표 대본 초안
노트북은 Colab 실행 기록(사용자 이름·계정 ID)만 지우고 넣는다 (원본 파일은 그대로)
결과: dist/<name>.zip
"""
import argparse
import json
import os
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INCLUDE = ["README.md", "requirements.txt", "src", "scripts", "demo", "tests", "notebooks", "docs",
           "checkpoints/lora_prefix", "checkpoints/lora_context"]
EXCLUDE_FILES = {"docs/PROJECT_INSTRUCTIONS.md", "docs/PRESENTATION.md"}
SKIP_DIRS = {"__pycache__", ".ipynb_checkpoints", ".pytest_cache"}


def files():
    for item in INCLUDE:
        path = os.path.join(ROOT, item)
        if os.path.isfile(path):
            yield item
            continue
        for d, dirs, fs in os.walk(path):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
            for f in sorted(fs):
                rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
                if rel not in EXCLUDE_FILES and not f.endswith(".pyc"):
                    yield rel


def clean_notebook(path):
    """Colab이 셀마다 남기는 실행 기록(사용자 이름·계정 ID)을 지운 노트북 내용. 코드와 출력은 그대로."""
    nb = json.load(open(path, encoding="utf-8"))
    for c in nb.get("cells", []):
        c.get("metadata", {}).pop("executionInfo", None)
    return json.dumps(nb, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="aac_kogpt2_code")
    args = ap.parse_args()
    for need in ["checkpoints/lora_prefix/adapter_model.safetensors", "checkpoints/lora_context/adapter_model.safetensors"]:
        if not os.path.exists(os.path.join(ROOT, need)):
            raise SystemExit(f"어댑터가 없음: {need} (Drive aac_kogpt2/ 에서 내려받기)")
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", f"{args.name}.zip")
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files():
            if rel.endswith(".ipynb"):
                z.writestr(f"{args.name}/{rel}", clean_notebook(os.path.join(ROOT, rel)))
            else:
                z.write(os.path.join(ROOT, rel), f"{args.name}/{rel}")
            n += 1
        z.writestr(f"{args.name}/data/README.txt",
                   "여기에 train_context.pkl, valid_context.pkl, test_context.pkl 을 넣으면 평가 스크립트가 동작합니다.\n"
                   "데모(demo/server.py)와 테스트 대부분은 데이터 없이도 동작합니다. 만드는 방법: docs/DATA_PREP.md\n")
    print(f"{out} ({n}개 파일, {os.path.getsize(out) / 1e6:.1f}MB)")


if __name__ == "__main__":
    main()
