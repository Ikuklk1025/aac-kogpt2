"""KoGPT2(+LoRA) 글자 단위 다음 글자 예측.

KoGPT2는 서브워드 토큰 단위라서 token healing 방식으로 글자 후보를 만든다.
Colab 노트북에서 실행했던 함수들을 모듈로 옮긴 것.
"""
import re
from collections import defaultdict
from functools import lru_cache

import torch
from transformers import (GPT2Config, GPT2LMHeadModel, LogitsProcessor,
                          LogitsProcessorList, PreTrainedTokenizerFast)

MODEL_ID = "skt/kogpt2-base-v2"


class _FirstStepMask(LogitsProcessor):
    """생성 첫 스텝에서 허용된 토큰(마지막 토큰 글자로 시작하는 토큰)만 남긴다."""

    def __init__(self, allowed, start_len):
        self.allowed, self.start_len = allowed, start_len

    def __call__(self, input_ids, scores):
        if input_ids.shape[1] == self.start_len:
            mask = torch.full_like(scores, float("-inf"))
            mask[:, self.allowed] = 0
            return scores + mask
        return scores


class CharPredictor:
    def __init__(self, device=None, model_id=MODEL_ID):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model_id = model_id
        self.tok = PreTrainedTokenizerFast.from_pretrained(
            model_id, bos_token="</s>", eos_token="</s>",
            unk_token="<unk>", pad_token="<pad>", mask_token="<mask>")
        self.bos, self.eos = self.tok.bos_token_id, self.tok.eos_token_id
        self.models = {}               # {"base": ..., "lora_prefix": ..., "lora_ctx": ...}
        self._build_vocab_tables()
        self.match_info = lru_cache(maxsize=50000)(self._match_info)

    # ---------- 모델 로드 ----------
    def load_base(self, key="base"):
        m = GPT2LMHeadModel.from_pretrained(self.model_id).to(self.device).eval()
        self.models[key] = m
        return m

    def load_lora(self, key, adapter_dir):
        # peft import 시 torchao 버전 충돌이 나면: pip uninstall -y torchao
        from peft import PeftModel
        base = GPT2LMHeadModel.from_pretrained(self.model_id).to(self.device)
        m = PeftModel.from_pretrained(base, adapter_dir).to(self.device).eval()
        self.models[key] = m
        return m

    # ---------- 어휘 테이블 ----------
    def _build_vocab_tables(self):
        V = GPT2Config.from_pretrained(self.model_id).vocab_size
        self.vocab_tokens = self.tok.convert_ids_to_tokens(list(range(V)))
        self.vocab_text = [t.replace("▁", " ") for t in self.vocab_tokens]
        special = set(self.tok.all_special_ids)
        self.valid = [i for i, t in enumerate(self.vocab_tokens)
                      if i not in special and not re.fullmatch(r"<.*>", t)]
        self.first_chars = sorted({self.vocab_text[i][0] for i in self.valid})
        c2i = {c: k for k, c in enumerate(self.first_chars)}
        self.tok_idx = torch.tensor(self.valid, device=self.device)
        self.char_idx = torch.tensor(
            [c2i[self.vocab_text[i][0]] for i in self.valid], device=self.device)

    def _match_info(self, s):
        longer, exact = [], None
        for i in self.valid:
            t = self.vocab_text[i]
            if t.startswith(s):
                if len(t) > len(s):
                    longer.append((i, t[len(s)]))
                else:
                    exact = i
        return longer, exact

    # ---------- 글자 Top-k ----------
    @torch.no_grad()
    def _next_token_probs(self, m, ids):
        x = torch.tensor([ids], device=self.device)
        return torch.softmax(m(x).logits[0, -1].float(), -1)

    @torch.no_grad()
    def next_char_dist(self, m, text, topk=5):
        """text 뒤에 올 다음 글자 분포 상위 topk: [(글자, 확률), ...]. topk=None 이면 전체."""
        ids = self.tok(text)["input_ids"]
        if ids:
            s_last = self.tok.convert_ids_to_tokens(ids[-1]).replace("▁", " ")
            base_ids = [self.bos] + ids[:-1]
        else:                                      # 빈 입력: 문장 첫 토큰은 '▁'로 시작 -> 공백 뒤 글자로 계산
            s_last, base_ids = " ", [self.bos]
        p = self._next_token_probs(m, base_ids)
        longer, exact = self.match_info(s_last)

        dist = defaultdict(float)
        if longer:
            idx = torch.tensor([i for i, _ in longer], device=self.device)
            for (_, ch), pv in zip(longer, p[idx].tolist()):
                dist[ch] += pv
        if exact is not None:                      # 마지막 토큰이 그대로 끝난 경우
            pe = p[exact].item()
            p2 = self._next_token_probs(m, base_ids + [exact])
            acc = torch.zeros(len(self.first_chars), device=self.device)
            acc.index_add_(0, self.char_idx, p2[self.tok_idx])
            for c, v in zip(self.first_chars, acc.tolist()):
                if v > 0:
                    dist[c] += pe * v

        z = sum(dist.values()) or 1.0
        out = sorted(((c, v / z) for c, v in dist.items()), key=lambda x: -x[1])
        return out[:topk] if topk else out

    # ---------- 자동완성(이어쓰기) ----------
    @torch.no_grad()
    def gen_continuation(self, m, text, max_chars=15):
        """text 뒤를 greedy로 이어 써서 최대 max_chars 글자를 반환."""
        ids = self.tok(text)["input_ids"]
        last = self.tok.convert_ids_to_tokens(ids[-1]).replace("▁", " ")
        base_ids = [self.bos] + ids[:-1]

        longer, exact = self.match_info(last)
        allowed = [i for i, _ in longer] + ([exact] if exact is not None else [])
        if not allowed:
            return ""
        allowed = torch.tensor(allowed, device=self.device)

        x = torch.tensor([base_ids], device=self.device)
        out = m.generate(
            input_ids=x, attention_mask=torch.ones_like(x),
            max_new_tokens=20, do_sample=False, num_beams=1,
            logits_processor=LogitsProcessorList([_FirstStepMask(allowed, x.shape[1])]),
            pad_token_id=self.tok.pad_token_id, eos_token_id=self.eos)
        toks = []
        for i in out[0, x.shape[1]:].tolist():
            if i == self.eos:
                break
            toks.append(self.vocab_text[i])
        return "".join(toks)[len(last):][:max_chars]

    def suggest(self, m, text, cur, topk=5, n_sent=3, max_chars=14, cands=None, tidy=False):
        """데모 화면과 같은 추천: 다음 글자 Top-k + 상위 n_sent 글자로 시작하는 이어쓰기 문장.
        cands 를 넘기면 다음 글자 계산을 건너뛴다. tidy=True 는 화면 표시용 다듬기(평가에는 안 씀)."""
        if cands is None:
            cands = self.next_char_dist(m, text, topk)
        sents = []
        for c, _ in cands[:n_sent]:
            g = self.gen_continuation(m, text + c, max_chars)
            s = cur + c + g
            sents.append(tidy_sentence(s, len(cur) + 1, len(g) >= max_chars) if tidy else s)
        return cands, sents

    # ---------- 초성으로 문장 펼치기 (SpeakFaster 의 '첫 글자만 치기'를 한국어 초성으로) ----------
    def _initials_index(self):
        """토큰을 '초성 모양'으로 묶은 표. ' 봉투' -> ' ㅂㅌ'"""
        if getattr(self, "_sig", None) is None:
            from .hangul import initials
            sig = defaultdict(list)
            for i in self.valid:
                sig[initials(self.vocab_text[i])].append(i)
            self._sig = {k: torch.tensor(v, device=self.device) for k, v in sig.items()}
            self._sig_max = max(len(k) for k in sig)
        return self._sig, self._sig_max

    @torch.no_grad()
    def expand_initials(self, m, prev_text, pattern, beams=8, n=5):
        """초성(+띄어쓰기·기호)만 친 pattern 을 문장 후보 n 개로 펼친다.
        prev_text: 앞 대화(문맥 모델) 또는 ''(입력만 보는 모델)
        예) '봉투 필요하세요?' + 'ㄴ ㅂㅌㅇ ㄷㅇㅈㅅㅇ' -> ['네 봉투에 담아주세요', ...]
        초성이 맞는 토큰만 허용하는 빔 탐색. 같은 패턴 위치끼리만 비교해서 짧게 끊은 후보가 유리하지 않게 한다."""
        sig, L = self._initials_index()
        P = " " + " ".join(pattern.split())            # 문장 첫 토큰은 '▁'(공백)으로 시작
        ctx = [self.bos] + (self.tok(prev_text.strip())["input_ids"] if prev_text.strip() else [])
        states = {0: [([], 0.0)]}                       # 패턴 위치 -> [(토큰들, 로그확률)]
        done = []
        for pos in range(len(P) + 1):
            live = sorted(states.pop(pos, []), key=lambda x: -x[1])[:beams]
            if not live:
                continue
            for (ids, lp), logp in zip(live, self._last_logprobs(m, [ctx + ids for ids, _ in live])):
                if pos == len(P):                       # 다 맞췄으면 문장 끝(EOS) 확률까지 더해 마감
                    done.append((ids, lp + logp[self.eos].item()))
                    continue
                for k in range(1, min(L, len(P) - pos) + 1):
                    toks = sig.get(P[pos:pos + k])
                    if toks is None:
                        continue
                    v, j = logp[toks].topk(min(beams, len(toks)))   # 같은 초성 모양 토큰 중 상위 몇 개만
                    for t, s in zip(toks[j].tolist(), v.tolist()):
                        states.setdefault(pos + k, []).append((ids + [t], lp + s))
        outs = []
        for ids, _ in sorted(done, key=lambda x: -x[1]):
            s = "".join(self.vocab_text[i] for i in ids).strip()
            # 끝 단어만 살짝 다른 후보(주세요/주셔요)는 빼서 화면 후보를 다양하게
            if s and not any(o == s or o.rsplit(" ", 1)[0] == s.rsplit(" ", 1)[0] and " " in s for o in outs):
                outs.append(s)
        return outs[:n]

    @torch.no_grad()
    def _last_logprobs(self, m, seqs):
        """길이가 다른 여러 입력을 한 번에(오른쪽 패딩) 돌려 각자 마지막 위치의 로그확률을 돌려준다."""
        T = max(len(s) for s in seqs)
        x = torch.full((len(seqs), T), self.tok.pad_token_id, device=self.device)
        att = torch.zeros((len(seqs), T), dtype=torch.long, device=self.device)
        for i, s in enumerate(seqs):
            x[i, :len(s)] = torch.tensor(s, device=self.device)
            att[i, :len(s)] = 1
        logits = m(input_ids=x, attention_mask=att).logits.float()
        last = torch.tensor([len(s) - 1 for s in seqs], device=self.device)
        return torch.log_softmax(logits[torch.arange(len(seqs), device=self.device), last], -1)


def demo_suggest(pred, m, prev, cur, pending="", use_ctx=True, want_sents=True, cache=None):
    """데모 화면의 추천 한 번 (서버와 화면 시뮬레이션이 같이 씀).

    cur: 확정된 입력, pending: 조합 중인 자모('ㄱ' / 'ㄱㅏ', 없으면 '')
      - pending 이 있으면 다음 글자 후보를 그 자모로 완성될 수 있는 음절로만 거른다 (예: ㄱ -> 감/고/괜)
      - 입력도 pending 도 없고 문맥이 있으면 답장 추천 (빈칸·문장부호로 시작하는 후보는 뺌)
    cache: dict 를 넘기면 같은 입력의 다음 글자 분포를 재사용 (후보 요청 -> 문장 요청 순서로 오므로)
    반환: ([(글자, 확률)] 최대 5개, [추천 문장] 최대 3개)
    """
    from .hangul import can_complete, is_initials_input
    if is_initials_input(cur + pending):               # 초성만 쳤으면: 다음 글자 대신 문장으로 펼치기
        prev_text = " ".join([str(p) for p in prev if str(p).strip()][-3:]) if use_ctx else ""
        return [], (pred.expand_initials(m, prev_text, cur + pending, n=3) if want_sents else [])
    reply = not cur.strip() and not pending and use_ctx and any(str(p).strip() for p in prev)
    if not cur.strip() and not pending and not reply:
        return [], []
    text = context_text(prev, cur, use_ctx)
    key = (id(m), text)
    if cache is not None and cache.get("key") == key:
        dist = cache["dist"]
    else:
        dist = pred.next_char_dist(m, text, topk=None)
        if cache is not None:
            cache.update(key=key, dist=dist)
    if pending:
        cands = [(c, p) for c, p in dist if can_complete(c, pending)][:5]
    elif reply:
        cands = [(c, p) for c, p in dist if c.strip() and c not in "?.!,"][:5]
    else:
        cands = dist[:5]
    sents = pred.suggest(m, text, cur, max_chars=30, cands=cands, tidy=True)[1] if (want_sents and cands) else []
    return cands, sents


def tidy_sentence(s, keep, truncated=False):
    """추천 문장을 화면에 보이기 좋게 자른다 (앞 keep 글자는 그대로).
    모델이 문장 끝(EOS)을 못 내고 다음 문장으로 넘어가는 경우가 있어서
    문장부호(? . !) 뒤, 또는 앞에 나온 단어가 다시 나오는 곳(반복)에서 자른다
    (첫 단어는 한 글자여도, 나머지는 두 글자 이상만 반복으로 본다. 조사만 다른 경우도 반복:
    "카카오페이로 … 카카오페이").
    글자 수 제한에 걸려 잘린 경우에는 마지막 덜 쓴 단어를 뺀다."""
    for i in range(keep, len(s)):
        if s[i] in "?.!":
            return s[:i + 1]

    def again(w, seen):
        return w in seen or (len(w) >= 2 and any(len(x) >= 2 and (x.startswith(w) or w.startswith(x)) for x in seen))

    seen, pos = set(), 0
    for k, w in enumerate(s.split(" ")):
        if pos >= keep and k > 0 and again(w, seen):
            return s[:pos - 1].rstrip(" ,")
        if w and (k == 0 or len(w) >= 2):
            seen.add(w)
        pos += len(w) + 1
    if truncated:
        j = s.rfind(" ")
        if j >= keep:
            return s[:j].rstrip(" ,")
    return s


def context_text(prev, cur, use_ctx, max_prev=3):
    """모델 입력 문자열. 이전 발화 최대 3개 + 현재 입력을 공백으로 연결 (화자 태그 없음)."""
    prev = [p for p in prev if str(p).strip()][-max_prev:]
    return " ".join(list(prev) + [cur]) if use_ctx else cur
