"""DaFeiYu voice HTTP API (IndexTTS-2.5 speak + Applio/RVC sing).

Run inside the index-tts uv venv:
    cd /d F:\\AAA_git项目\\plugins\\index-tts
    uv run --no-sync python F:\\AAA_git项目\\packages\\dafeiyu-voice-api\\server.py
"""
import asyncio
import os
import secrets
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX_TTS_DIR = Path(os.environ.get("DAFEIYU_INDEX_TTS_DIR", "F:/dafeiyu-voice/index-tts"))
MODEL_DIR = Path(os.environ.get("DAFEIYU_MODEL_DIR", "F:/dafeiyu-voice-models"))
APPLIO_DIR = Path(os.environ.get("DAFEIYU_APPLIO_DIR", "F:/dafeiyu-voice/applio"))
APPLIO_PY = APPLIO_DIR / "env/Scripts/python.exe"
OUT_DIR = Path(os.environ.get("DAFEIYU_OUT_DIR", "F:/dafeiyu-voice/api-outputs"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(INDEX_TTS_DIR))

from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

KEY_FILE = ROOT / "api_key.txt"
if os.environ.get("DAFEIYU_API_KEY"):
    API_KEY = os.environ["DAFEIYU_API_KEY"]
elif KEY_FILE.exists():
    API_KEY = KEY_FILE.read_text(encoding="utf-8").strip()
else:
    API_KEY = secrets.token_urlsafe(24)
    KEY_FILE.write_text(API_KEY + "\n", encoding="utf-8")
    try:
        KEY_FILE.chmod(0o600)
    except OSError:
        pass

SPK_WAV = MODEL_DIR / "dafeiyu_ref_merged.wav"
EMO_WAV = MODEL_DIR / "dafeiyu_emo_lively.wav"
RVC_PTH = MODEL_DIR / "my_dafeiyu_v8_pure_balanced_50e_2050s.pth"
RVC_INDEX = MODEL_DIR / "my_dafeiyu_v8_pure_balanced.index"

_tts = None
_tts_error = None
gpu_lock = asyncio.Lock()


def get_tts():
    global _tts, _tts_error
    if _tts is None:
        # ponytail: retry after failure (weights may appear later); _tts_error is only the last error
        _tts_error = None
        try:
            import torch
            from indextts.infer_v2_5 import IndexTTS2

            print("[dafeiyu] loading IndexTTS-2.5 ...", flush=True)
            t0 = time.time()
            _tts = IndexTTS2(
                cfg_path=str(INDEX_TTS_DIR / "checkpoints/config.yaml"),
                model_dir=str(INDEX_TTS_DIR / "checkpoints"),
                use_bf16=torch.cuda.is_available(),
                use_cuda_kernel=False,
                use_deepspeed=False,
                use_qwen_emo=False,
            )
            print("[dafeiyu] TTS ready in %.1fs" % (time.time() - t0), flush=True)
        except Exception as exc:
            _tts_error = "%s: %s" % (type(exc).__name__, exc)
            raise RuntimeError(_tts_error) from exc
    return _tts


def check_auth(x_api_key, authorization):
    key = x_api_key
    if not key and authorization and authorization.lower().startswith("bearer "):
        key = authorization[7:].strip()
    if not key or not secrets.compare_digest(key, API_KEY):
        raise HTTPException(401, "Invalid or missing API key (X-API-Key or Authorization: Bearer)")


class TTSReq(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    lang: str = "ZH"
    emo_alpha: float = Field(0.65, ge=0.0, le=1.0)
    use_emo: bool = True
    duration_factor: float = Field(1.0, ge=0.5, le=2.0)
    use_emo_text: bool = False
    emo_text: str | None = None
    verbose: bool = False


app = FastAPI(title="DaFeiYu Voice API", version="1.0.0")


@app.get("/v1/health")
async def health():
    return {
        "ok": True,
        "tts_loaded": _tts is not None,
        "tts_error": _tts_error,
        "rvc_runtime": APPLIO_PY.exists(),
        "models": all(p.exists() for p in (SPK_WAV, EMO_WAV, RVC_PTH, RVC_INDEX)),
    }


@app.get("/v1/models")
async def models(x_api_key: str | None = Header(None),
                 authorization: str | None = Header(None)):
    check_auth(x_api_key, authorization)
    # OpenAI-compatible list (clients read data[].id) plus human-readable extras.
    return {
        "object": "list",
        "data": [
            {"id": "dafeiyu", "object": "model", "owned_by": "dafeiyu",
             "description": "IndexTTS-2.5 speaking voice"},
            {"id": "dafeiyu-sing", "object": "model", "owned_by": "dafeiyu",
             "description": "RVC v2 singing voice (/v1/sing)"},
        ],
        "speaking": "IndexTTS-2.5 (dafeiyu_ref_merged + dafeiyu_emo_lively)",
        "singing": "RVC v2 girl v8 50e (40k/ContentVec/RMVPE)",
    }


def public_url(name):
    return "/audio/" + name


async def _synth(req: TTSReq) -> Path:
    async with gpu_lock:
        engine = await asyncio.to_thread(get_tts)
        name = uuid.uuid4().hex + ".wav"
        out = OUT_DIR / name
        kwargs = {}
        if req.use_emo_text:
            kwargs["use_emo_text"] = True
            if req.emo_text:
                kwargs["emo_text"] = req.emo_text
        await asyncio.to_thread(
            engine.infer,
            spk_audio_prompt=str(SPK_WAV), text=req.text, output_path=str(out),
            lang=req.lang,
            emo_audio_prompt=(str(EMO_WAV) if (req.use_emo and not req.use_emo_text) else None),
            emo_alpha=req.emo_alpha, duration_factor=req.duration_factor,
            verbose=req.verbose, **kwargs,
        )
    return out


@app.post("/v1/tts")
async def tts(req: TTSReq, raw: bool = Query(False),
              x_api_key: str | None = Header(None),
              authorization: str | None = Header(None)):
    check_auth(x_api_key, authorization)
    out = await _synth(req)
    if raw:
        return FileResponse(out, media_type="audio/wav", filename=out.name)
    return {"audio_url": public_url(out.name), "format": "wav", "text": req.text}


class SpeechReq(BaseModel):
    """OpenAI /v1/audio/speech body (subset)."""
    model: str = "dafeiyu"
    input: str = Field("", max_length=2000)
    text: str | None = None
    voice: str = "dafeiyu"
    response_format: str = "wav"
    speed: float = 1.0
    lang: str = "ZH"
    emo_alpha: float = 0.65


@app.post("/v1/audio/speech")
async def audio_speech(req: SpeechReq,
                       x_api_key: str | None = Header(None),
                       authorization: str | None = Header(None)):
    """OpenAI-compatible TTS: returns raw audio bytes."""
    check_auth(x_api_key, authorization)
    text = (req.input or req.text or "").strip()
    if not text:
        raise HTTPException(422, "input is required")
    speed = req.speed if req.speed and req.speed > 0 else 1.0
    tr = TTSReq(text=text, lang=req.lang, emo_alpha=req.emo_alpha,
                duration_factor=1.0 / speed)
    out = await _synth(tr)
    return FileResponse(out, media_type="audio/wav", filename=out.name)


@app.post("/v1/sing")
async def sing(
    vocal: UploadFile = File(..., description="dry vocal, no backing track"),
    pitch: int = Form(0), index_rate: float = Form(0.60),
    volume_envelope: float = Form(0.50), protect: float = Form(0.45),
    f0_method: str = Form("rmvpe"),
    x_api_key: str | None = Header(None),
    authorization: str | None = Header(None),
):
    check_auth(x_api_key, authorization)
    if not APPLIO_PY.exists():
        raise HTTPException(503, "Applio runtime not installed")
    if f0_method not in ("rmvpe", "crepe", "fcpe"):
        raise HTTPException(422, "f0_method must be rmvpe/crepe/fcpe")
    uid = uuid.uuid4().hex
    suffix = Path(vocal.filename or "vocal.wav").suffix.lower() or ".wav"
    if suffix not in (".wav", ".mp3", ".flac", ".ogg", ".m4a"):
        suffix = ".wav"
    src = OUT_DIR / (uid + "_in" + suffix)
    dst = OUT_DIR / (uid + "_out.wav")
    src.write_bytes(await vocal.read())
    cmd = [str(APPLIO_PY), "core.py", "infer",
           "--input-path", str(src), "--output-path", str(dst),
           "--pth-path", str(RVC_PTH), "--index-path", str(RVC_INDEX),
           "--pitch", str(pitch), "--index-rate", str(index_rate),
           "--volume-envelope", str(volume_envelope), "--protect", str(protect),
           "--f0-method", f0_method, "--export-format", "WAV"]
    async with gpu_lock:
        proc = await asyncio.to_thread(
            subprocess.run, cmd, cwd=str(APPLIO_DIR),
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=1800,
        )
    src.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise HTTPException(500, "RVC failed: " + (proc.stderr or proc.stdout)[-1500:])
    return {"audio_url": public_url(dst.name), "format": "wav"}


app.mount("/audio", StaticFiles(directory=str(OUT_DIR)), name="audio")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("DAFEIYU_HOST", "127.0.0.1"),
        port=int(os.environ.get("DAFEIYU_PORT", "8000")),
        log_level="info",
    )
