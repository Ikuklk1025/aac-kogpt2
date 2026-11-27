// index.html 의 한글 조합 코드로 키 입력을 재생하고, 매 단계 [화면 글자, 조합 상태]를 JSON 으로 출력.
// 사용: node tests/composer_trace.js <cases.json>   (cases: [[동작, ...], ...], 동작 = 자모 | "<BS>" | "<TXT>문자")
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "demo", "index.html"), "utf8");
const START = "/* ---------- 한글 조합 (두벌식) ---------- */", END = "/* ---------- 입력 비용 (키보드만 기준) ---------- */";
const a = html.indexOf(START), b = html.indexOf(END);
if (a < 0 || b < a) { console.error("index.html 에서 구간 표시를 못 찾음"); process.exit(1); }

const inp = {value: ""};
function onChange(){}
eval(html.slice(a, b) + "\n;globalThis.__st = () => st;");

const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const out = cases.map(acts => {
  setText("");
  return acts.map(x => {
    if (x === "<BS>") backspace();
    else if (x.startsWith("<TXT>")) addText(x.slice(5));
    else jamo(x);
    const s = __st();
    return [inp.value, s.cho + "|" + s.jung + "|" + s.jong];
  });
});
process.stdout.write(JSON.stringify(out));
