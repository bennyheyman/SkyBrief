"""AI features with your own API keys: Claude (Anthropic) for the assistant and reading ATC calls.
Speech recognition runs free on your PC (local_stt); an OpenAI key is optional, for the natural voice
or as a fallback while the free speech model is still downloading. Requests go straight from your PC to those
companies; SkyBrief's server never sees them. You pay them directly, usually a few cents per flight.

Get keys at console.anthropic.com and platform.openai.com, and set a monthly spend limit there.
"""
import requests

import local_stt

keys = {"anthropic": "", "openai": ""}
models = {"chat": "claude-haiku-5-5", "stt": "whisper-1", "tts": "tts-1"}
usage = {"chat_in": 0, "chat_out": 0, "stt_seconds": 0.0, "tts_chars": 0}


def ready():
    """Which AI features can run with the keys you've entered."""
    a, o = bool(keys["anthropic"]), bool(keys["openai"])
    hear = o or local_stt.installed()          # free on-PC recognition counts
    return {"assistant": a, "listener": a and hear, "voice": o, "speech": hear, "any": a or o, "all": a and hear}


def _err(r, who):
    try:
        msg = r.json().get("error", {})
        msg = msg.get("message") if isinstance(msg, dict) else msg
    except ValueError:
        msg = r.text[:200]
    if r.status_code in (401, 403):
        return RuntimeError(f"{who} rejected your API key. Check it in Settings → AI features.")
    if r.status_code == 429:
        return RuntimeError(f"{who} says you've hit a rate or spend limit.")
    return RuntimeError(f"{who} error: {msg}")


def chat(system, messages, max_tokens=600):
    if not keys["anthropic"]:
        raise RuntimeError("Add your Anthropic API key in Settings → AI features to use the assistant.")
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=45, headers={
        "x-api-key": keys["anthropic"], "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": models["chat"], "max_tokens": min(int(max_tokens), 1500), "system": system, "messages": messages})
    if not r.ok:
        raise _err(r, "Anthropic")
    d = r.json()
    u = d.get("usage") or {}
    usage["chat_in"] += u.get("input_tokens", 0)
    usage["chat_out"] += u.get("output_tokens", 0)
    return "".join(c.get("text", "") for c in d.get("content", []) if c.get("type") == "text")


def transcribe(wav_bytes, seconds, prompt=""):
    """Free on-PC Whisper first; your OpenAI key only if that isn't available yet."""
    if local_stt.ready():
        return local_stt.transcribe(wav_bytes, prompt)
    if not keys["openai"]:
        if local_stt.installed():
            failed = local_stt.status() == "error"
            local_stt.load_in_background()          # (re)try
            raise RuntimeError("Couldn't download the free speech model; check your internet. Trying again now." if failed else
                               "The free speech model is still downloading (one time, about 140 MB). Try again in a minute.")
        raise RuntimeError("Speech recognition needs the free offline package (run start.bat again) or an OpenAI key.")
    r = requests.post("https://api.openai.com/v1/audio/transcriptions", timeout=45,
                      headers={"authorization": f"Bearer {keys['openai']}"},
                      files={"file": ("audio.wav", wav_bytes, "audio/wav")},
                      data={"model": models["stt"], "language": "en", "prompt": prompt[:800]})
    if not r.ok:
        raise _err(r, "OpenAI")
    usage["stt_seconds"] += seconds
    return r.json().get("text", "")


def speak(text, voice="onyx"):
    if not keys["openai"]:
        raise RuntimeError("Add your OpenAI API key for the natural voice.")
    t = text[:500]
    r = requests.post("https://api.openai.com/v1/audio/speech", timeout=30,
                      headers={"authorization": f"Bearer {keys['openai']}", "content-type": "application/json"},
                      json={"model": models["tts"], "voice": voice, "input": t, "response_format": "mp3"})
    if not r.ok:
        raise _err(r, "OpenAI")
    usage["tts_chars"] += len(t)
    return r.content


def test_keys():
    """Small, cheap calls to check both keys. Returns {"anthropic": msg, "openai": msg}."""
    out = {}
    if keys["anthropic"]:
        try:
            chat("Reply with OK.", [{"role": "user", "content": "ping"}], max_tokens=5)
            out["anthropic"] = "Working"
        except Exception as e:
            out["anthropic"] = str(e)
    if keys["openai"]:
        try:
            r = requests.get("https://api.openai.com/v1/models", timeout=15, headers={"authorization": f"Bearer {keys['openai']}"})
            out["openai"] = "Working" if r.ok else str(_err(r, "OpenAI"))
        except Exception as e:
            out["openai"] = str(e)
    return out
