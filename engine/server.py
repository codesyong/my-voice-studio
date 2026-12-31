"""내 목소리 스튜디오: 이 컴퓨터에서만 열리는 작은 웹앱 (127.0.0.1).
원고 → 제미나이 음성 → 등록한 목소리로 변환 → 합치기."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import warnings
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:  # 회사 보안 프로그램이 넣은 인증서도 맥 설정대로 믿는다
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass
import voice_core as core  # noqa: E402

PORT = int(os.environ.get("STUDIO_PORT", "17600"))
ROOT = Path(os.environ.get("STUDIO_HOME", "~/내목소리")).expanduser()
PROJ, REFS, SAMPLES = ROOT / "작업", ROOT / "등록한 목소리", ROOT / ".미리듣기"
DICT = ROOT / "발음표.md"
KEYCHAIN = os.environ.get("STUDIO_KEYCHAIN", "voice-studio")
MODEL = "gemini-3.8-flash-tts"
IDLE_EXIT = 20 * 60
PARENT = int(os.environ.get("STUDIO_PARENT", "0"))  # 맥 앱이 켰으면 앱과 함께 꺼진다
VOICES = [  # 이름, 성별, 느낌
    ("Puck", "남", "경쾌한"), ("Charon", "남", "차분하게 설명하는"), ("Algenib", "남", "묵직하고 거친"),
    ("Fenrir", "남", "들뜬"), ("Orus", "남", "단단한"), ("Enceladus", "남", "숨소리 섞인"), ("Iapetus", "남", "또렷한"),
    ("Umbriel", "남", "느긋한"), ("Algieba", "남", "부드러운"), ("Rasalgethi", "남", "정보를 전하는"),
    ("Alnilam", "남", "힘 있는"), ("Schedar", "남", "고른"), ("Achird", "남", "친근한"), ("Zubenelgenubi", "남", "편안한"),
    ("Sadachbia", "남", "생기 있는"), ("Sadaltager", "남", "박식한"),
    ("Zephyr", "여", "밝은"), ("Kore", "여", "단단한"), ("Leda", "여", "앳된"), ("Aoede", "여", "산뜻한"),
    ("Callirrhoe", "여", "느긋한"), ("Autonoe", "여", "밝은"), ("Despina", "여", "부드러운"), ("Erinome", "여", "또렷한"),
    ("Laomedeia", "여", "경쾌한"), ("Achernar", "여", "여린"), ("Gacrux", "여", "성숙한"), ("Pulcherrima", "여", "적극적인"),
    ("Vindemiatrix", "여", "온화한"), ("Sulafat", "여", "따뜻한")]
SAMPLE_TEXT = "안녕하세요. 이 목소리로 원고를 읽으면 이런 느낌이에요. 오늘 이야기, 지금부터 시작해 볼까요?"

for d in (PROJ, REFS, SAMPLES):
    d.mkdir(parents=True, exist_ok=True)
if not DICT.exists():
    shutil.copyfile(HERE / "dict.md", DICT)


class Bad(Exception):
    pass


class Cancelled(Exception):
    pass


def nfc(s):
    return unicodedata.normalize("NFC", s)


def write(path, data):
    tmp = path.with_name(f".{uuid.uuid4().hex}.tmp")
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode())
    tmp.replace(path)


found = {}


def find_key():
    """환경변수 → 키체인 → ~/.zshrc 순서로 한 번만 찾는다."""
    if "key" not in found:
        k = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
        if not k:
            r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", KEYCHAIN, "-a", "gemini", "-w"], capture_output=True, text=True)
            k = r.stdout.strip() if r.returncode == 0 else ""
        if not k:
            try:
                r = subprocess.run(["/bin/zsh", "-c", 'source ~/.zshrc >/dev/null 2>&1; print -r -- "${GEMINI_API_KEY:-$GOOGLE_API_KEY}"'],
                                   capture_output=True, text=True, timeout=6, stdin=subprocess.DEVNULL)
                k = r.stdout.strip()
            except subprocess.TimeoutExpired:
                pass
        found["key"] = k
    return found["key"]


def key():
    return find_key() or _no_key()


def _no_key():
    raise Bad("제미나이 API 키가 없어요. 오른쪽 위 'API 키'에서 넣어 주세요.")


def set_key(k):
    k = k.strip()
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,200}", k):
        raise Bad("키 모양이 맞지 않아요. 앞뒤 글자가 빠지지 않았는지 확인해 주세요.")
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1", headers={"x-goog-api-key": k})
        urllib.request.urlopen(req, timeout=15).read()
    except urllib.error.HTTPError as e:
        raise Bad("구글이 이 키를 받아 주지 않아요. 키를 다시 확인해 주세요." if e.code in (400, 401, 403) else f"구글 서버 오류({e.code})예요. 잠시 뒤 다시 해 주세요.") from None
    except OSError as e:
        raise Bad(f"구글에 연결하지 못했어요. 회사 망에서 막혔을 수 있어요. ({getattr(e, 'reason', e)})"[:250]) from None
    # 키가 프로세스 목록에 보이지 않도록 표준 입력으로 넘긴다
    r = subprocess.run(["/usr/bin/security", "-i"], input=f'add-generic-password -U -s {KEYCHAIN} -a gemini -w "{k}"\n', capture_output=True, text=True)
    found["key"] = k
    if r.returncode or "error" in r.stderr.lower():
        raise Bad("키는 지금 쓸 수 있지만 키체인에 저장하지 못했어요. 앱을 다시 열면 또 넣어야 해요.")


def child(base, name):
    """목록에 실제로 있는 이름만 허용 (경로 조작 방지)."""
    for p in base.iterdir():
        if nfc(p.name) == nfc(name) and not p.name.startswith("."):
            return p
    raise Bad("찾을 수 없어요.")


# ---------- 등록한 목소리 ----------
def refs():
    out = []
    for p in sorted(REFS.glob("*.json"), key=lambda p: p.stat().st_mtime):
        out.append(json.loads(p.read_text()))
    return out


def ref_get(rid):
    for r in refs():
        if r["id"] == rid:
            return r
    raise Bad("등록한 목소리를 찾을 수 없어요.")


def ref_add(name, data):
    name = nfc(name).strip()[:40]
    if not name:
        raise Bad("목소리 이름을 적어 주세요.")
    if any(r["name"] == name for r in refs()):
        raise Bad("같은 이름의 목소리가 이미 있어요.")
    rid = uuid.uuid4().hex[:8]
    src, dst = REFS / f".{rid}.src", REFS / f"{rid}.wav"
    src.write_bytes(data)
    try:
        import librosa
        import soundfile as sf
        raw = REFS / f".{rid}.wav"
        r = subprocess.run(["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@24000", "-c", "1", str(src), str(raw)], capture_output=True)
        try:
            if r.returncode:
                raise Bad("소리 파일을 읽지 못했어요. wav, m4a, mp3로 다시 해 주세요.")
            y, sr = librosa.load(raw, sr=None, duration=70)
        finally:
            raw.unlink(missing_ok=True)
        iv = librosa.effects.split(y, top_db=40)
        y = y[max(0, iv[0][0] - sr // 10):][:60 * sr] if len(iv) else y[:0]
        sf.write(dst, y, sr)
        sec = len(y) / sr
        if sec < 5:
            dst.unlink()
            raise Bad(f"녹음이 너무 짧아요({sec:.0f}초). 10초 이상 녹음해 주세요.")
    finally:
        src.unlink(missing_ok=True)
    info = {"id": rid, "name": name, "seconds": round(sec, 1)}
    write(REFS / f"{rid}.json", json.dumps(info, ensure_ascii=False))
    return info


def ref_delete(rid):
    ref_get(rid)
    bin_ = REFS / "지운 목소리"
    bin_.mkdir(exist_ok=True)
    for ext in ("wav", "json"):
        shutil.move(REFS / f"{rid}.{ext}", bin_ / f"{rid}.{ext}")


# ---------- 작업 ----------
def load(pid):
    return json.loads((child(PROJ, pid) / "작업.json").read_text())


def store(p):
    write(PROJ / p["id"] / "작업.json", json.dumps(p, ensure_ascii=False, indent=1))


def projects():
    out = []
    for d in PROJ.iterdir():
        f = d / "작업.json"
        if f.exists():
            p = json.loads(f.read_text())
            out.append({"id": p["id"], "title": p["title"], "updated": p["updated"]})
    return sorted(out, key=lambda p: -p["updated"])


def pieces(script, chars, keep):
    pairs = core.load_dict(DICT)
    return [{"text": c, "spoken": core.speak(core.apply_dict(c, pairs))} for c in core.make_chunks(script, chars, keep)] if script.strip() else []


job = {"running": False, "step": "", "done": 0, "total": 0, "error": "", "project": "", "started": 0}
job_lock, stop, model = threading.Lock(), threading.Event(), {}
worker = ThreadPoolExecutor(1)  # 변환 모델은 늘 같은 스레드에서 쓴다


def step(name, total):
    job.update(step=name, done=0, total=total)


def tick():
    job["done"] += 1


def start(pid, fn):
    with job_lock:
        if job["running"]:
            raise Bad("지금 하는 작업이 끝난 뒤에 해 주세요.")
        stop.clear()
        job.update(running=True, step="준비", done=0, total=0, error="", project=pid, started=time.time())

    def run():
        try:
            fn()
        except Cancelled:
            job["error"] = "멈췄어요. 만들어 둔 조각은 남아 있어서 다시 누르면 이어서 해요."
        except BaseException as e:  # noqa: BLE001
            print("작업 오류:", repr(e)[:500], flush=True)
            job["error"] = str(e)[:300] or type(e).__name__
        finally:
            job["running"] = False
    worker.submit(run)


def do_gemini(p, only=None):
    d, k = PROJ / p["id"], key()
    args = SimpleNamespace(model=MODEL, style=p["style"], voice=p["voice"])
    todo = [it for i, it in enumerate(p["items"]) if (only is None and not it.get("gemini")) or only == i]
    step("제미나이 음성 만들기", len(todo))
    check = core.voicebox_on()

    def one(it):
        if stop.is_set():
            return
        name = f"g_{uuid.uuid4().hex[:10]}.wav"
        write(d / name, core.gemini(it["spoken"], args, k))
        old = [it.get("gemini"), *it.get("mine", {}).values()]
        it.update(gemini=name, mine={}, score=None, heard="")
        for o in old:
            if o:
                (d / o).unlink(missing_ok=True)
        tick()
    try:
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(one, todo))
    finally:
        store(p)
    if stop.is_set():
        raise Cancelled
    if check:
        step("대본대로 읽었는지 확인", len(todo))
        for it in todo:
            if stop.is_set():
                raise Cancelled
            try:
                it["heard"] = core.transcribe(d / it["gemini"])
                it["score"] = round(core.similarity(it["heard"], it["text"], it["spoken"]), 3)
            except Exception as e:  # noqa: BLE001  검사는 실패해도 음성은 살린다
                print("받아쓰기 실패:", str(e)[:200], flush=True)
            tick()
        store(p)
    join(p, None)


def do_convert(p, rid):
    import soundfile as sf
    d, r = PROJ / p["id"], ref_get(rid)
    todo = [it for it in p["items"] if it.get("gemini") and rid not in it.setdefault("mine", {})]
    if todo:
        step("변환 준비", 0)
        if "m" not in model:
            import torch
            from chatterbox.vc import ChatterboxVC
            dev, local = "mps" if torch.backends.mps.is_available() else "cpu", HERE / "models"
            model["m"] = ChatterboxVC.from_local(local, dev) if local.exists() else ChatterboxVC.from_pretrained(dev)
        if model.get("ref") != rid:
            model["m"].set_target_voice(str(REFS / f"{rid}.wav"))
            model["ref"] = rid
        step(f"'{r['name']}' 목소리로 변환", len(todo))
        for it in todo:
            if stop.is_set():
                raise Cancelled
            y = model["m"].generate(str(d / it["gemini"])).squeeze(0).numpy()
            name = f"m_{uuid.uuid4().hex[:10]}.wav"
            sf.write(d / name, y, model["m"].sr)
            it["mine"][rid] = name
            store(p)
            tick()
    join(p, rid)


def join(p, rid):
    import librosa
    import numpy as np
    import soundfile as sf
    d, sr, full = PROJ / p["id"], 24000, []
    names = [(it.get("mine", {}).get(rid) if rid else it.get("gemini")) for it in p["items"]]
    if not names or not all(names):
        return
    step("하나로 합치기", 0)
    for i, n in enumerate(names):
        y, _ = librosa.load(d / n, sr=sr)
        loud = y[np.abs(y) > 0.01]
        if not len(loud):
            raise Bad(f"{i + 1}번 조각이 무음이에요. 그 조각만 다시 뽑아 주세요.")
        full += [y * min(0.1 / np.sqrt((loud ** 2).mean()), 0.95 / np.abs(y).max()), np.zeros(sr * 2 // 5)]
    full = np.concatenate(full[:-1])
    label = re.sub(r"[^\w가-힣 .-]", "_", ref_get(rid)["name"] if rid else "제미나이 원본")
    f = f"전체 - {label}.wav"
    tmp = d / f".{uuid.uuid4().hex}.wav"
    sf.write(tmp, full, sr)
    tmp.replace(d / f)
    p.setdefault("full", {})[rid or "gemini"] = {"file": f, "seconds": round(len(full) / sr, 1), "at": time.time()}
    p["updated"] = time.time()
    store(p)


def api_generate(b):
    key()
    script, title = b.get("script", ""), nfc(b.get("title", "")).strip()[:60]
    voice, rid = b.get("voice"), b.get("ref") or ""
    if voice not in [v[0] for v in VOICES]:
        raise Bad("제미나이 목소리를 골라 주세요.")
    if rid:
        ref_get(rid)
    if job["running"]:
        raise Bad("지금 하는 작업이 끝난 뒤에 해 주세요.")
    new = pieces(script, min(400, max(80, int(b.get("chars", 170)))), bool(b.get("keep")))
    if not new:
        raise Bad("원고를 먼저 넣어 주세요.")
    title = title or re.sub(r"\s+", " ", script.strip())[:20]
    if b.get("id"):
        p = load(b["id"])
    else:
        pid = time.strftime("%Y%m%d-%H%M%S ") + re.sub(r"[^\w가-힣 -]", "", title).strip()
        (PROJ / pid).mkdir()
        p = {"id": pid, "items": []}
    same = p.get("voice") == voice and p.get("style") == b.get("style", "").strip()
    pool = {}
    for it in p["items"] if same else []:
        pool.setdefault(it["spoken"], []).append(it)
    items = []
    for n in new:  # 바뀌지 않은 조각은 만들어 둔 음성을 그대로 쓴다
        old = pool.get(n["spoken"])
        items.append({**(old.pop(0) if old else {"mine": {}}), **n})
    used = {f for it in items for f in [it.get("gemini"), *it.get("mine", {}).values()] if f}
    for it in p["items"]:
        for f in [it.get("gemini"), *it.get("mine", {}).values()]:
            if f and f not in used:
                (PROJ / p["id"] / f).unlink(missing_ok=True)
    p.update(title=title, script=script, voice=voice, style=b.get("style", "").strip(), ref=rid, items=items,
             chars=int(b.get("chars", 170)), keep=bool(b.get("keep")), full={}, updated=time.time())
    store(p)

    def fn():
        do_gemini(p)
        if rid:
            do_convert(p, rid)
    start(p["id"], fn)
    return {"id": p["id"]}


def api_convert(b):
    p = load(b["id"])
    ref_get(b["ref"])
    p["ref"] = b["ref"]
    start(p["id"], lambda: do_convert(p, b["ref"]))


def api_redo(b):
    p, i, rid = load(b["id"]), int(b["index"]), b.get("ref") or ""
    key()
    if not 0 <= i < len(p["items"]):
        raise Bad("조각 번호가 맞지 않아요.")
    p["full"] = {}

    def fn():
        do_gemini(p, only=i)
        if rid:
            do_convert(p, rid)
    start(p["id"], fn)


sample_lock = threading.Lock()


def sample(voice):
    if voice not in [v[0] for v in VOICES]:
        raise Bad("없는 목소리예요.")
    f = SAMPLES / f"{voice}.wav"
    with sample_lock:
        if not f.exists():
            write(f, core.gemini(SAMPLE_TEXT, SimpleNamespace(model=MODEL, voice=voice, style="자연스럽고 편안하게"), key()))
    return f


last_seen = [time.time()]


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def file(self, path, ctype="audio/wav", download=None):
        size = path.stat().st_size
        a, b, code = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
        if m and (m[1] or m[2]):
            a = int(m[1]) if m[1] else max(0, size - int(m[2]))
            b = min(b, int(m[2])) if m[1] and m[2] else b
            code = 206
            if a > b:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                return self.end_headers()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        self.send_header("Cache-Control", "no-cache")
        if code == 206:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        if download:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(download))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(a)
            self.wfile.write(f.read(b - a + 1))

    def guard(self, post):
        # 다른 웹사이트가 이 서버를 몰래 부르지 못하게 한다
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            raise PermissionError
        if post and self.headers.get("X-Studio") != "1":
            raise PermissionError
        last_seen[0] = time.time()

    def handle_any(self, post):
        try:
            self.guard(post)
            u = urllib.parse.urlsplit(self.path)
            seg = [urllib.parse.unquote(s) for s in u.path.strip("/").split("/")]
            qs = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
            if post:
                n = int(self.headers.get("Content-Length", 0))
                if n > 200 * 1024 * 1024:
                    self.close_connection = True
                    raise Bad("파일이 너무 커요.")
                body = self.rfile.read(n)
                return self.post(seg, qs, body)
            return self.get(seg, qs)
        except PermissionError:
            self.close_connection = True
            self.reply({"error": "허용되지 않은 요청"}, 403)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (Bad, KeyError, ValueError, FileNotFoundError) as e:
            self.reply({"error": str(e) if isinstance(e, Bad) else "요청을 처리하지 못했어요."}, 400)
        except Exception as e:  # noqa: BLE001
            print("오류:", repr(e)[:500], flush=True)
            self.reply({"error": str(e)[:300]}, 500)

    def do_GET(self):
        self.handle_any(False)

    def do_POST(self):
        self.handle_any(True)

    def get(self, seg, qs):
        if seg == [""]:
            return self.file(HERE / "index.html", "text/html; charset=utf-8")
        if seg == ["api", "state"]:
            return self.reply({"key": bool(find_key()), "check": core.voicebox_on(),
                               "voices": VOICES, "refs": refs(), "projects": projects(), "job": job, "style": core.STYLE})
        if seg == ["api", "job"]:
            return self.reply(job)
        if seg == ["api", "dict"]:
            return self.reply({"text": DICT.read_text() if DICT.exists() else ""})
        if seg[:2] == ["api", "project"]:
            return self.reply(load(seg[2]))
        if seg[0] == "sample":
            return self.file(sample(seg[1]))
        if seg[0] == "ref":
            ref_get(seg[1])
            return self.file(REFS / f"{seg[1]}.wav")
        if seg[0] == "media":
            f = child(child(PROJ, seg[1]), seg[2])
            if f.suffix != ".wav":
                raise Bad("찾을 수 없어요.")
            return self.file(f, download=f"{load(seg[1])['title']} - {f.stem.removeprefix('전체 - ')}.wav" if "download" in qs else None)
        self.reply({"error": "없는 주소"}, 404)

    def post(self, seg, qs, body):
        if seg == ["api", "refs"]:
            return self.reply(ref_add(qs.get("name", ""), body))
        b = json.loads(body or b"{}")
        act = seg[1] if len(seg) == 2 and seg[0] == "api" else ""
        if act == "preview":
            return self.reply(pieces(b.get("script", ""), min(400, max(80, int(b.get("chars", 170)))), bool(b.get("keep"))))
        if act == "generate":
            return self.reply(api_generate(b))
        if act == "convert":
            api_convert(b)
        elif act == "redo":
            api_redo(b)
        elif act == "cancel":
            stop.set()
        elif act == "dict":
            write(DICT, b["text"])
        elif act == "refdelete":
            if job["running"]:
                raise Bad("작업이 끝난 뒤에 지워 주세요.")
            ref_delete(b["id"])
        elif act == "key":
            set_key(b["key"])
        elif act == "quit":
            if job["running"]:
                raise Bad("작업 중이에요.")
            self.reply({"ok": True})
            threading.Timer(0.2, os._exit, (0,)).start()
            return None
        elif act == "reveal":
            subprocess.run(["/usr/bin/open", str(child(PROJ, b["id"]))])
        else:
            return self.reply({"error": "없는 주소"}, 404)
        self.reply({"ok": True})


def idle():
    while PARENT:
        time.sleep(1)
        if os.getppid() != PARENT:
            os._exit(0)
    while True:
        time.sleep(30)
        if not job["running"] and time.time() - last_seen[0] > IDLE_EXIT:
            os._exit(0)  # 창을 닫고 20분 지나면 스스로 꺼져 메모리를 비운다


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    threading.Thread(target=idle, daemon=True).start()
    print("열림", PORT, flush=True)
    srv.serve_forever()
