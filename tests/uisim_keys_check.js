// uisim.jamo_keys 가 만든 키 순서를 demo/index.html 의 실제 한글 조합 코드에 넣어 같은 문장이 나오는지 확인.
// 사용: node tests/uisim_keys_check.js <cases.json>   ([[키 목록, 기대 문장], ...]) — tests/test_uisim.py 가 호출
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "demo", "index.html"), "utf8");
const START = "/* ---------- 한글 조합 (두벌식) ---------- */", END = "/* ---------- 화면 키보드 ---------- */";
const a = html.indexOf(START), b = html.indexOf(END);
if (a < 0 || b < a) { console.error("index.html 에서 한글 조합 구간 표시를 못 찾음"); process.exit(1); }

const inp = {value: ""};
function onChange(){}
eval(html.slice(a, b));
const SHIFT = {"ㅂ":"ㅃ","ㅈ":"ㅉ","ㄷ":"ㄸ","ㄱ":"ㄲ","ㅅ":"ㅆ","ㅐ":"ㅒ","ㅔ":"ㅖ"};

const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let bad = 0;
for (const [keys, exp] of cases) {
  setText("");
  let shift = false;
  for (const k of keys) {
    if (k === "⇧") { shift = true; continue; }
    const lab = shift && SHIFT[k] ? SHIFT[k] : k; shift = false;
    if (/^[ㄱ-ㅣ]$/.test(lab)) jamo(lab); else addText(lab);   // 화면 키보드와 같은 분기 (eval 안의 CHO/JUNG는 밖에서 안 보임)
  }
  if (inp.value !== exp) { bad++; if (bad <= 10) console.log("불일치:", JSON.stringify(exp), "->", JSON.stringify(inp.value)); }
}
console.log(`${cases.length}문장 중 불일치 ${bad}`);
process.exit(bad ? 1 : 0);
