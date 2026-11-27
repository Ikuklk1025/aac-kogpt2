// 화면의 kbCost(키보드만 누른 횟수)가 파이썬 uisim 과 같은지 확인. tests/test_uisim.py 가 호출
// 사용: node tests/kbcost_check.js <cases.json>   ([[문장, 파이썬 선택 횟수], ...])
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "demo", "index.html"), "utf8");
const START = "/* ---------- 한글 조합 (두벌식) ---------- */", END = "/* ---------- 화면 키보드 ---------- */";
const a = html.indexOf(START), b = html.indexOf(END);
if (a < 0 || b < a) { console.error("index.html 에서 구간 표시를 못 찾음"); process.exit(1); }

const inp = {value: ""};
function onChange(){}
eval(html.slice(a, b) + "\n;globalThis.kbCost = kbCost;");

const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let bad = 0;
for (const [s, exp] of cases) {
  const got = kbCost(s);
  if (got !== exp) { bad++; if (bad <= 10) console.log("불일치:", JSON.stringify(s), "js", got, "py", exp); }
}
console.log(`${cases.length}문장 중 불일치 ${bad}`);
process.exit(bad ? 1 : 0);
