// 한글 조합 로직 테스트. 실행: node tests/hangul_composer.test.js
// demo/index.html 의 "한글 조합" 구간을 그대로 읽어와 실행한다 (복사본 없음 -> html을 고치면 바로 반영).
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "demo", "index.html"), "utf8");
const START = "/* ---------- 한글 조합 (두벌식) ---------- */", END = "/* ---------- 화면 키보드 ---------- */";
const a = html.indexOf(START), b = html.indexOf(END);
if (a < 0 || b < a) { console.error("index.html 에서 한글 조합 구간 표시를 못 찾음"); process.exit(1); }

const inp = {value: ""};
function onChange(){}
eval(html.slice(a, b));   // jamo, backspace, setText ... 정의 (st 는 setText("") 로 초기화)

function type(seq){ setText(""); for(const j of seq) jamo(j); return inp.value; }
const cases=[
 ["ㄸㅏㄸㅡㅅ","따뜻"],["ㅁㅜㄹㅈㅗㅁㅁㅏ","물좀마"],["ㄱㅏㅂㅅㅇㅣ","값이"],["ㄱㅏㅂㅅㅣ","갑시"],
 ["ㅇㅣㄹㄱㅓ","일거"],["ㅇㅣㄹㄱㅅ","읽ㅅ"],["ㅇㅣㄹㄱㅅㅓ","읽서"],["ㄱㅗㅏ","과"],["ㅇㅚ","외"],["ㅇㅜㅓ","워"],
 ["ㅇㅡㅣ","의"],["ㅎㅏㄴㄱㅡㄹ","한글"],["ㅂㅏㅂ","밥"],["ㅂㅏㅂㅣ","바비"],["ㅂㅏㅂㅇㅣ","밥이"],["ㅇㅏㄴㅈㅏ","안자"],
 ["ㄷㅏㄹㄱ","닭"],["ㄷㅏㄹㄱㅣ","달기"],["ㄷㅏㄹㄱㅇㅣ","닭이"],["ㅇㅏㄴㅎㅏㅅㅔㅇㅛ","안하세요"],["ㄲㅗㅊ","꽃"],
 ["ㅇㅓㅂㅅㅇㅓ","없어"],["ㅈㅗㅎㅇㅏ","좋아"]
];
let bad=0;
for(const [seq,exp] of cases){ const got=type(seq); const ok=got===exp; if(!ok) bad++; console.log(ok?"OK ":"?? ", seq, "->", got, "(기대:",exp+")"); }
// 지우기 테스트
setText(""); for(const j of "ㄷㅏㄹㄱ") jamo(j);
let tr=[inp.value]; backspace(); tr.push(inp.value); backspace(); tr.push(inp.value); backspace(); tr.push(inp.value); backspace(); tr.push(inp.value);
console.log("닭 지우기:", tr.join(" | "));
if (tr.join("|") !== "닭|달|다|ㄷ|") bad++;
setText(""); for(const j of "ㅇㅗㅏ") jamo(j);
tr=[inp.value]; backspace(); tr.push(inp.value); backspace(); tr.push(inp.value); backspace(); tr.push(inp.value);
console.log("와 지우기:", tr.join(" | "));
if (tr.join("|") !== "와|오|ㅇ|") bad++;
console.log("불일치 수:", bad);
process.exit(bad ? 1 : 0);
