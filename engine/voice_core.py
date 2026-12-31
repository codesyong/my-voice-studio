"""원고 처리, 제미나이 요청, 받아쓰기 확인에 쓰는 함수 모음."""
import base64
import difflib
import json
import re
import time
import urllib.error
import urllib.request
import uuid

VOICEBOX = "http://127.0.0.1:17493"  # 선택 사항: Voicebox 앱이 켜져 있으면 받아쓰기로 확인한다

D = "영일이삼사오육칠팔구"
ONES = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"]
TENS = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]
NATIVE = r"(?:개(?!월)|명|시(?!간?대)|살|가지|마리|잔|곳|군데|건(?![가-힣]*물))"
ALPHA = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 지".split()))


def sino(n):
    if n == 0:
        return "영"
    out = []
    for i, big in enumerate(["", "만", "억", "조"]):
        part = n // 10 ** (4 * i) % 10000
        if not part:
            continue
        s = ""
        for p, u in ((1000, "천"), (100, "백"), (10, "십"), (1, "")):
            d = part // p % 10
            if d:
                s += ("" if d == 1 and u else D[d]) + u
        out.append(("" if s == "일" and big == "만" else s) + big)
    return "".join(reversed(out))


def native(n):
    return "스무" if n == 20 else TENS[n // 10] + ONES[n % 10]


def speak(text):
    """숫자와 대문자 약어를 한글 발음으로. 원고와 받아쓰기 양쪽에 똑같이 적용한다."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"(\d+)\.(\d+)", lambda m: sino(int(m[1])) + "점" + "".join(D[int(c)] for c in m[2]), text)
    text = re.sub(r"(?<!\d)(\d{1,2})(?=\s*" + NATIVE + ")",
                  lambda m: native(int(m[1])) if int(m[1]) else "영", text)
    text = re.sub(r"\d+", lambda m: sino(int(m[0])) if len(m[0]) <= 16 else m[0], text)
    text = text.replace("%", "퍼센트")
    return re.sub(r"(?<![A-Za-z])[A-Z]{2,6}(?![A-Za-z])", lambda m: "".join(ALPHA[c] for c in m[0]), text)


def load_dict(path):
    pairs = []
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*(?:[-*]\s*)?(.+?)\s*(?:→|->)\s*(.+?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                pairs.append((m[1], m[2]))
    return sorted(pairs, key=lambda p: -len(p[0]))


def apply_dict(text, pairs):
    for a, b in pairs:
        text = text.replace(a, b)
    return text


def norm(text):
    return re.sub(r"[^0-9a-z가-힣]", "", speak(text).lower())


def similarity(heard, *targets):
    h = norm(heard)
    return max(difflib.SequenceMatcher(None, h, norm(t), autojunk=False).ratio() for t in targets)


def transcribe(path):
    b = uuid.uuid4().hex
    parts = b""
    for k, v in (("language", "ko"), ("model", "turbo")):
        parts += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    parts += (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
              "Content-Type: audio/wav\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(VOICEBOX + "/transcribe", data=parts,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["text"]


def voicebox_on():
    try:
        with urllib.request.urlopen(VOICEBOX + "/health", timeout=2):
            return True
    except Exception:  # noqa: BLE001
        return False


def split_long(text, max_chars):
    if len(text) <= max_chars:
        return [text]
    sents = [s for s in re.split(r"(?<=[.!?。…])\s+|\n+", text) if s.strip()]
    out, cur = [], ""
    for s in sents:
        if cur and len(cur) + 1 + len(s) > max_chars:
            out.append(cur.strip())
            cur = s
        else:
            cur = f"{cur} {s}" if cur else s
    if cur.strip():
        out.append(cur.strip())
    return out


STYLE = ("30~40대 한국 남성 발표자. 밝고 자신감 있게, 너무 빠르지 않게 또박또박. 질문은 실제로 묻듯이 끝을 올리고, "
         "핵심 숫자는 힘주어. 문장 사이 짧게 쉰다. 처음부터 끝까지 같은 높이와 톤을 유지한다.")
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def make_chunks(raw, target, keep):
    """빈 줄 단락을 기준으로, 짧은 단락은 합치고 긴 단락은 문장 단위로 나눈다."""
    blocks = [re.sub(r"\s+", " ", b).strip() for b in re.split(r"\n\s*(?:-{3,}\s*)?\n|\n-{3,}\n", raw.strip())]
    parts = [p for b in blocks if b.strip("- ") for p in split_long(b, target)]
    if keep:
        return parts
    out = []
    for p in parts:
        if out and (len(out[-1]) + 1 + len(p) <= target or len(p) < 40):
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def gemini(text, args, key):
    body = json.dumps({
        "model": args.model, "store": False,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text, "annotations": [{"type": "speech_metadata", "style": args.style}]}]}],
        "response_format": {"type": "audio", "mime_type": "audio/wav"},
        "generation_config": {"speech_config": [{"voice": args.voice}]}}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
            audio = [c["data"] for s in d.get("steps", []) if s.get("type") == "model_output"
                     for c in s.get("content", []) if c.get("type") == "audio"]
            if d.get("status") != "completed" or not audio:
                raise RuntimeError(f"제미나이 응답에 음성이 없음 ({d.get('status')})")
            return base64.b64decode(audio[0])
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if e.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise RuntimeError(f"제미나이 오류 {e.code}: {detail}") from None
            wait = 65 if e.code == 429 else 5
            print(f"  제미나이 {e.code}, {wait}초 뒤 다시 시도", flush=True)
            time.sleep(wait)
        except (RuntimeError, OSError):
            if attempt == 4:
                raise
            time.sleep(5)
