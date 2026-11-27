// index.html 의 자모 함수(initialsOf, isInitialsInput)를 실행해 결과를 JSON 으로 출력. tests/test_hangul.py 가 파이썬과 비교
// 사용: node tests/jsfn_check.js <cases.json>   ([[함수 이름, 인자], ...])
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "demo", "index.html"), "utf8");
const START = "/* ---------- 한글 조합 (두벌식) ---------- */", END = "/* ---------- 화면 키보드 ---------- */";
const a = html.indexOf(START), b = html.indexOf(END);
if (a < 0 || b < a) { console.error("index.html 에서 구간 표시를 못 찾음"); process.exit(1); }

const inp = {value: ""};
function onChange(){}
eval(html.slice(a, b) + "\n;globalThis.__fns = {initialsOf, isInitialsInput};");
const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify(cases.map(([f, x]) => __fns[f](x))));
