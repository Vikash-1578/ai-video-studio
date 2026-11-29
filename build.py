#!/usr/bin/env python3
"""1-click CLI script to sync assets and render Remotion videos."""

from __future__ import annotations

import argparse
from datetime import datetime
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request
import zipfile

COMPOSITION_BY_MODE: dict[str, str] = {
    "shorts": "ShortsVideo",
    "doc": "DocumentaryVideo",
}

DEFAULT_KAGGLE_URL = "https://reshoot-dairy-pointed.ngrok-free.dev"

DEFAULT_SCRIPT = (
    "ब्रह्मांड के सबसे बड़े रहस्यों में से एक ब्लैक होल है, "
    "जहां समय और प्रकाश भी अपनी गति खो देते हैं। "
    "आइए जानते हैं कि विज्ञान ने इस अनंत अंधकार के बारे में क्या खोजा है।"
)

DEFAULT_PROMPTS: list[str] = [
    "Cinematic wide shot of a glowing supermassive black hole in deep space, volumetric accretion disk, dramatic lighting, 8k",
    "Futuristic space telescope orbiting a distant nebula, golden hour starlight, photorealistic sci-fi documentary style, 8k",
    "Abstract cosmic wormhole bending starlight and galaxies, moody dark blue and amber tones, ultra detailed, 8k",
]

DEFAULT_THUMBNAIL_PROMPT = (
    "Dramatic 16:9 YouTube documentary thumbnail background of a glowing supermassive black hole "
    "pulling in a vibrant nebula, high contrast, cinematic space lighting, ultra detailed, 8k"
)
DEFAULT_THUMBNAIL_TEXT = "BLACK HOLE MYSTERY"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Sync assets and render a Remotion video composition.",
    )
    parser.add_argument(
        "--mode",
        choices=tuple(COMPOSITION_BY_MODE),
        default="shorts",
        help="Render mode: 'shorts' (ShortsVideo) or 'doc' (DocumentaryVideo). Default: shorts.",
    )
    parser.add_argument(
        "--language",
        choices=("hindi", "english", "hinglish"),
        default="hinglish",
        help="Video narration language ('hindi', 'english', 'hinglish'). Default: hinglish.",
    )
    parser.add_argument(
        "--kaggle-url",
        default=DEFAULT_KAGGLE_URL,
        help=f"Kaggle worker base URL to generate bundle.zip. Default: {DEFAULT_KAGGLE_URL}",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Skip Kaggle API and render directly from existing files in assets/.",
    )
    parser.add_argument(
        "--topic",
        default=None,
        help="Topic to auto-generate script, 3 scene prompts, and YouTube SEO JSON via Gemini/Groq.",
    )
    parser.add_argument(
        "--script",
        default=None,
        help="Narration script text sent to Kaggle worker (overrides --topic script generation).",
    )
    parser.add_argument(
        "--prompts",
        nargs="+",
        default=None,
        help="Scene image prompts sent to Kaggle worker (defaults to 3 cinematic prompts).",
    )
    parser.add_argument(
        "--voice-engine",
        choices=("xtts", "edge"),
        default="xtts",
        help="TTS engine for Kaggle worker ('xtts' or 'edge'). Default: xtts.",
    )
    parser.add_argument(
        "--voice-name",
        default="male_deep",
        help="Voice preset name for Kaggle worker. Default: male_deep.",
    )
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="Fetch and print available voices from Kaggle GET /voices and exit.",
    )
    parser.add_argument(
        "--check-voice",
        action="store_true",
        help="Preview voice via Kaggle POST /voice before generating full bundle.",
    )
    return parser.parse_args()


def load_env(env_path: Path) -> dict[str, str]:
    """Load key=value pairs from .env file without external dependencies."""
    env_vars: dict[str, str] = {}
    if not env_path.is_file():
        return env_vars

    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key:
            env_vars[key] = value
    return env_vars


def kaggle_lang_code(language: str) -> str:
    """Map UI/CLI language name to Kaggle TTS language code."""
    return "en" if language == "english" else "hi"


def _build_topic_prompt(topic: str, mode: str, language: str = "hinglish") -> str:
    word_range = "40-60" if mode == "shorts" else "90-120"
    format_label = "YouTube Shorts (vertical)" if mode == "shorts" else "YouTube Documentary (16:9)"
    lang_instructions = {
        "hindi": "pure Devanagari Hindi (strictly Hindi in Devanagari script, avoid English words)",
        "english": "natural, engaging English",
        "hinglish": "natural Hindi+English mix (Hinglish)",
    }
    lang_desc = lang_instructions.get(language, lang_instructions["hinglish"])
    return (
        f"Create content for a {format_label} video about: {topic}\n\n"
        "Return ONLY a valid JSON object with these exact 9 keys:\n"
        f'- "script": engaging narration in {lang_desc} ({word_range} words).\n'
        '- "prompts": array of cinematic English visual image prompts matching the script scenes (3+ prompts).\n'
        '- "youtube_title": catchy SEO-optimized YouTube title.\n'
        '- "youtube_description": concise SEO-optimized YouTube description.\n'
        '- "youtube_tags": array of exactly 10 relevant YouTube tags.\n'
        '- "thumbnail_prompt": dramatic 16:9 English visual background prompt for the YouTube thumbnail.\n'
        '- "thumbnail_text": 2-4 word short catchy hook text for the thumbnail.\n'
        '- "hook_title": 3-5 word punchy Hinglish/English kinetic hook title (e.g. "TIME RUK JATA HAI?!").\n'
        '- "callouts": array of 2-3 key stat/fact objects like [{"label": "GRAVITY", "value": "UNLIMITED"}].'
    )


def _parse_and_validate_llm_json(raw_text: str) -> dict[str, Any]:
    """Parse LLM text into JSON and validate required fields."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("LLM response JSON must be an object.")

    required = (
        "script",
        "prompts",
        "youtube_title",
        "youtube_description",
        "youtube_tags",
        "thumbnail_prompt",
        "thumbnail_text",
    )
    missing = [k for k in required if k not in data]
    if missing:
        raise ValueError(f"LLM JSON missing required keys: {', '.join(missing)}")

    if not isinstance(data["script"], str) or not data["script"].strip():
        raise ValueError("LLM JSON 'script' must be a non-empty string.")
    if not isinstance(data["prompts"], list) or len(data["prompts"]) < 1:
        raise ValueError("LLM JSON 'prompts' must be a non-empty list of strings.")

    data["prompts"] = [str(p).strip() for p in data["prompts"] if str(p).strip()]
    data["youtube_title"] = str(data["youtube_title"]).strip()
    data["youtube_description"] = str(data["youtube_description"]).strip()
    data["youtube_tags"] = [str(t).strip() for t in list(data["youtube_tags"])[:10]]
    data["thumbnail_prompt"] = str(data["thumbnail_prompt"]).strip() or DEFAULT_THUMBNAIL_PROMPT
    data["thumbnail_text"] = str(data["thumbnail_text"]).strip() or DEFAULT_THUMBNAIL_TEXT
    data["hook_title"] = str(data.get("hook_title") or "").strip()

    raw_callouts = data.get("callouts")
    clean_callouts: list[dict[str, str]] = []
    if isinstance(raw_callouts, list):
        for item in raw_callouts[:3]:
            if isinstance(item, dict):
                lbl = str(item.get("label") or "").strip()
                val = str(item.get("value") or "").strip()
                if lbl and val:
                    clean_callouts.append({"label": lbl, "value": val})
    data["callouts"] = clean_callouts
    return data


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    """Send a JSON POST request and return parsed JSON, surfacing exact HTTP error bodies."""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": "ai-video-studio/1.0",
            **headers,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url.split('?')[0]}: {body}") from exc


GEMINI_MODELS: tuple[str, ...] = ("gemini-3.5-flash-lite", "gemini-2.5-flash-lite")
GROQ_MODELS: tuple[str, ...] = ("llama-3.1-8b-instant", "openai/gpt-oss-120b")


def _call_gemini(prompt: str, api_key: str, model: str) -> dict[str, Any]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    body = _post_json(
        url,
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.7,
            },
        },
        headers={},
    )
    raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
    return _parse_and_validate_llm_json(raw_text)


def _call_groq(prompt: str, api_key: str, model: str) -> dict[str, Any]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    body = _post_json(
        url,
        {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You output only valid JSON matching the requested schema.",
                },
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.7,
        },
        headers={"Authorization": f"Bearer {api_key}"},
    )
    raw_text = body["choices"][0]["message"]["content"]
    return _parse_and_validate_llm_json(raw_text)


def generate_topic_content(
    topic: str,
    mode: str,
    env_vars: dict[str, str],
    language: str = "hinglish",
) -> dict[str, Any]:
    """Generate script, prompts, and YouTube SEO via Gemini with Groq fallback."""
    prompt = _build_topic_prompt(topic, mode, language)
    gemini_key = env_vars.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    groq_key = env_vars.get("GROQ_API_KEY") or os.environ.get("GROQ_API_KEY")

    if gemini_key:
        for model in GEMINI_MODELS:
            print(f"Generating script & SEO for '{topic}' via Gemini ({model})...")
            try:
                return _call_gemini(prompt, gemini_key, model)
            except Exception as exc:
                print(
                    f"Warning: Gemini model '{model}' failed ({exc}).",
                    file=sys.stderr,
                )
    else:
        print(
            "Warning: GEMINI_API_KEY not found. Trying Groq fallback...",
            file=sys.stderr,
        )

    if groq_key:
        for model in GROQ_MODELS:
            print(f"Generating script & SEO for '{topic}' via Groq ({model})...")
            try:
                return _call_groq(prompt, groq_key, model)
            except Exception as exc:
                print(
                    f"Warning: Groq model '{model}' failed ({exc}).",
                    file=sys.stderr,
                )

    print(
        "Error: All configured Gemini/Groq models failed or API keys were missing in .env.",
        file=sys.stderr,
    )
    sys.exit(1)


def clear_existing_assets(assets_dir: Path) -> None:
    """Remove previous voiceover, subtitles, thumbnail bg, and scene images before extracting a new bundle."""
    for name in ("voiceover.mp3", "subtitles.json", "thumbnail_bg.png"):
        target = assets_dir / name
        if target.is_file():
            target.unlink()
    for scene_file in assets_dir.glob("scene_*.png"):
        if scene_file.is_file():
            scene_file.unlink()


def list_kaggle_voices(kaggle_url: str) -> None:
    """Fetch and display available voices from Kaggle GET /voices."""
    endpoint = f"{kaggle_url.rstrip('/')}/voices"
    req = urllib.request.Request(
        endpoint,
        method="GET",
        headers={
            "ngrok-skip-browser-warning": "true",
            "User-Agent": "ai-video-studio/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        print("Available voices from Kaggle worker:")
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"Error: GET /voices returned HTTP {exc.code}: {body}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as exc:
        print(f"Error: Failed to reach '{endpoint}': {exc.reason}", file=sys.stderr)
        sys.exit(1)


def preview_voice_gate(
    kaggle_url: str,
    script: str,
    voice_engine: str,
    voice_name: str,
    language: str,
    assets_dir: Path,
) -> bool:
    """Request POST /voice preview, play on Windows, and ask user approval."""
    endpoint = f"{kaggle_url.rstrip('/')}/voice"
    assets_dir.mkdir(parents=True, exist_ok=True)
    raw_voice_path = assets_dir / "voiceover_raw.wav"

    while True:
        payload = json.dumps(
            {
                "script": script,
                "engine": voice_engine,
                "voice_name": voice_name,
                "language": kaggle_lang_code(language),
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "ngrok-skip-browser-warning": "true",
                "User-Agent": "ai-video-studio/1.0",
            },
        )
        print(f"Requesting voice preview ({voice_engine}/{voice_name}) from {endpoint}...")
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw_voice_path.write_bytes(resp.read())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            print(f"Error: POST /voice returned HTTP {exc.code}: {body}", file=sys.stderr)
            sys.exit(1)
        except urllib.error.URLError as exc:
            print(f"Error: Failed to reach '{endpoint}': {exc.reason}", file=sys.stderr)
            sys.exit(1)

        print(f"Saved voice preview -> {raw_voice_path}")
        if sys.platform.startswith("win"):
            os.startfile(str(raw_voice_path))

        while True:
            choice = input("Voice sahi hai? [y=aage badho / r=dubara banao / n=cancel]: ").strip().lower()
            if choice == "y":
                return True
            if choice == "r":
                break
            if choice == "n":
                print("Cancelled by user.")
                sys.exit(0)
            print("Please enter 'y', 'r', or 'n'.")


def fetch_kaggle_bundle(
    kaggle_url: str,
    script: str,
    prompts: list[str],
    thumbnail_prompt: str,
    voice_engine: str,
    voice_name: str,
    language: str,
    reuse_last_voice: bool,
    assets_dir: Path,
) -> None:
    """Request bundle.zip from Kaggle worker and extract it into assets/."""
    endpoint = f"{kaggle_url.rstrip('/')}/generate"
    payload = json.dumps(
        {
            "script": script,
            "prompts": prompts,
            "thumbnail_prompt": thumbnail_prompt,
            "engine": voice_engine,
            "voice_name": voice_name,
            "language": kaggle_lang_code(language),
            "reuse_last_voice": reuse_last_voice,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "ngrok-skip-browser-warning": "true",
        },
    )

    print(f"Requesting AI bundle from {endpoint} (timeout: 300s)...")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            bundle_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(
            f"Error: Kaggle worker returned HTTP {exc.code}: {body}",
            file=sys.stderr,
        )
        sys.exit(1)
    except urllib.error.URLError as exc:
        print(
            f"Error: Failed to reach Kaggle worker at '{endpoint}': {exc.reason}",
            file=sys.stderr,
        )
        sys.exit(1)

    assets_dir.mkdir(parents=True, exist_ok=True)
    clear_existing_assets(assets_dir)

    try:
        with zipfile.ZipFile(io.BytesIO(bundle_bytes)) as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                filename = Path(member.filename).name
                if not filename:
                    continue
                dest = assets_dir / filename
                with zf.open(member) as src_f, dest.open("wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f)
                print(f"Extracted {filename} -> {dest}")
    except zipfile.BadZipFile:
        print(
            "Error: Response from Kaggle worker is not a valid ZIP archive.",
            file=sys.stderr,
        )
        sys.exit(1)


def collect_assets(assets_dir: Path) -> list[Path]:
    """Validate required assets exist and return non-audio files to copy."""
    if not assets_dir.is_dir():
        print(f"Error: Assets directory not found: {assets_dir}", file=sys.stderr)
        sys.exit(1)

    missing: list[str] = []
    has_voice = (assets_dir / "voiceover_raw.wav").is_file() or (assets_dir / "voiceover.mp3").is_file()
    if not has_voice:
        missing.append("voiceover_raw.wav or voiceover.mp3")

    subtitles_file = assets_dir / "subtitles.json"
    if not subtitles_file.is_file():
        missing.append(subtitles_file.name)

    scene_files = sorted(p for p in assets_dir.glob("scene_*.png") if p.is_file())
    if not scene_files:
        missing.append("scene_*.png (at least one)")

    if missing:
        print(
            f"Error: Missing required asset(s) in '{assets_dir}': {', '.join(missing)}",
            file=sys.stderr,
        )
        sys.exit(1)

    files_to_copy: list[Path] = [subtitles_file, *scene_files]
    thumbnail_bg = assets_dir / "thumbnail_bg.png"
    if thumbnail_bg.is_file():
        files_to_copy.append(thumbnail_bg)

    return files_to_copy


def master_audio(assets_dir: Path, public_dir: Path) -> None:
    """Apply pro YouTuber FFmpeg mastering and optional sidechaincompress bg_music ducking."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        print("Error: ffmpeg not found on PATH.", file=sys.stderr)
        sys.exit(1)

    raw_wav = assets_dir / "voiceover_raw.wav"
    mastered_mp3 = assets_dir / "voiceover.mp3"
    voice_input = raw_wav if raw_wav.is_file() else mastered_mp3

    temp_mastered = assets_dir / "voiceover_mastered_tmp.mp3"
    af_chain = (
        "highpass=f=80,"
        "equalizer=f=220:t=q:w=1.2:g=2,"
        "equalizer=f=3500:t=q:w=1.5:g=3,"
        "acompressor=threshold=-18dB:ratio=3:attack=10:release=120,"
        "loudnorm=I=-14:TP=-1.5:LRA=11"
    )
    print(f"Mastering voiceover ({voice_input.name}) with FFmpeg...")
    res = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-i",
            str(voice_input),
            "-af",
            af_chain,
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(temp_mastered),
        ],
        check=False,
    )
    if res.returncode != 0:
        print("Error: FFmpeg voiceover mastering failed.", file=sys.stderr)
        sys.exit(res.returncode)
    temp_mastered.replace(mastered_mp3)

    public_dir.mkdir(parents=True, exist_ok=True)
    public_voice = public_dir / "voiceover.mp3"
    public_bg = public_dir / "bg_music.mp3"
    if public_bg.is_file():
        public_bg.unlink()

    bg_music = assets_dir / "bg_music.mp3"
    if bg_music.is_file():
        print("Mixing bg_music.mp3 with sidechaincompress auto-ducking...")
        filter_complex = (
            "[1:a]volume=0.28[bg];"
            "[0:a]asplit=2[vo][vo_sc];"
            "[bg][vo_sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=250[bg_ducked];"
            "[vo][bg_ducked]amix=inputs=2:duration=first:dropout_transition=2[out]"
        )
        mix_res = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(mastered_mp3),
                "-stream_loop",
                "-1",
                "-i",
                str(bg_music),
                "-filter_complex",
                filter_complex,
                "-map",
                "[out]",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(public_voice),
            ],
            check=False,
        )
        if mix_res.returncode != 0:
            print("Error: FFmpeg sidechaincompress mix failed.", file=sys.stderr)
            sys.exit(mix_res.returncode)
        print(f"Saved ducked mix -> {public_voice}")
    else:
        shutil.copy2(mastered_mp3, public_voice)
        print(f"Copied mastered voiceover.mp3 -> {public_voice}")


def ensure_sfx(assets_dir: Path, public_dir: Path) -> None:
    """Generate missing whoosh/pop SFX with FFmpeg and copy to local-studio/public/sfx/."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        print("Error: ffmpeg not found on PATH.", file=sys.stderr)
        sys.exit(1)

    sfx_dir = assets_dir / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    public_sfx_dir = public_dir / "sfx"
    public_sfx_dir.mkdir(parents=True, exist_ok=True)

    sfx_specs = [
        (
            "whoosh.mp3",
            [
                "-f",
                "lavfi",
                "-i",
                "anoisesrc=d=0.35:c=pink:r=44100:a=0.4",
                "-af",
                "afade=t=in:ss=0:d=0.12,afade=t=out:st=0.15:d=0.2,bandpass=f=900:w=600",
            ],
        ),
        (
            "pop.mp3",
            [
                "-f",
                "lavfi",
                "-i",
                "sine=f=680:d=0.09",
                "-af",
                "afade=t=out:st=0.02:d=0.07,asetrate=44100*1.2,aresample=44100",
            ],
        ),
    ]

    for filename, ffmpeg_args in sfx_specs:
        src_sfx = sfx_dir / filename
        if not src_sfx.is_file():
            print(f"Generating SFX {filename} with FFmpeg...")
            res = subprocess.run(
                [ffmpeg_bin, "-y", *ffmpeg_args, "-c:a", "libmp3lame", "-b:a", "192k", str(src_sfx)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                print(f"Error: FFmpeg SFX generation failed for {filename}: {res.stderr}", file=sys.stderr)
                sys.exit(res.returncode)
        shutil.copy2(src_sfx, public_sfx_dir / filename)
        print(f"Copied {filename} -> {public_sfx_dir / filename}")


def copy_assets(files: list[Path], public_dir: Path) -> None:
    """Copy validated assets into local-studio/public/."""
    public_dir.mkdir(parents=True, exist_ok=True)
    for src in files:
        shutil.copy2(src, public_dir / src.name)
        print(f"Copied {src.name} -> {public_dir / src.name}")


def render_video(mode: str, studio_dir: Path, output_file: Path) -> None:
    """Invoke Remotion CLI to render the target composition."""
    composition = COMPOSITION_BY_MODE[mode]
    output_file.parent.mkdir(parents=True, exist_ok=True)

    npx_cmd = "npx.cmd" if sys.platform.startswith("win") else "npx"
    cmd = [npx_cmd, "remotion", "render", composition, str(output_file)]

    print(f"Rendering {composition} -> {output_file}")
    result = subprocess.run(cmd, cwd=studio_dir, check=False)
    if result.returncode != 0:
        print(
            f"Error: Remotion render failed with exit code {result.returncode}.",
            file=sys.stderr,
        )
        sys.exit(result.returncode)


def render_thumbnail(studio_dir: Path, thumbnail_file: Path) -> None:
    """Invoke Remotion CLI to render the 1280x720 Thumbnail still."""
    thumbnail_file.parent.mkdir(parents=True, exist_ok=True)
    npx_cmd = "npx.cmd" if sys.platform.startswith("win") else "npx"
    cmd = [npx_cmd, "remotion", "still", "Thumbnail", str(thumbnail_file)]

    print(f"Rendering Thumbnail -> {thumbnail_file}")
    result = subprocess.run(cmd, cwd=studio_dir, check=False)
    if result.returncode != 0:
        print(
            f"Error: Remotion thumbnail render failed with exit code {result.returncode}.",
            file=sys.stderr,
        )
        sys.exit(result.returncode)


def main() -> None:
    args = parse_args()
    root_dir = Path(__file__).resolve().parent
    assets_dir = root_dir / "assets"
    studio_dir = root_dir / "local-studio"
    public_dir = studio_dir / "public"
    output_dir = root_dir / "output"

    if args.list_voices:
        list_kaggle_voices(args.kaggle_url)
        return

    if not studio_dir.is_dir():
        print(f"Error: Remotion studio directory not found: {studio_dir}", file=sys.stderr)
        sys.exit(1)

    seo_data: dict[str, Any] | None = None
    script = args.script if args.script is not None else DEFAULT_SCRIPT
    prompts = args.prompts if args.prompts is not None else DEFAULT_PROMPTS
    thumbnail_prompt = DEFAULT_THUMBNAIL_PROMPT
    thumbnail_text = DEFAULT_THUMBNAIL_TEXT
    hook_title = ""
    callouts: list[dict[str, str]] = []

    if args.topic and args.script is None:
        env_vars = load_env(root_dir / ".env")
        generated = generate_topic_content(args.topic, args.mode, env_vars, args.language)
        script = generated["script"]
        if args.prompts is None:
            prompts = generated["prompts"]
        thumbnail_prompt = generated["thumbnail_prompt"]
        thumbnail_text = generated["thumbnail_text"]
        hook_title = generated.get("hook_title", "")
        callouts = generated.get("callouts", [])
        seo_data = {
            "youtube_title": generated["youtube_title"],
            "youtube_description": generated["youtube_description"],
            "youtube_tags": generated["youtube_tags"],
            "script": script,
        }

    if not args.local:
        reuse_last_voice = False
        if args.check_voice:
            reuse_last_voice = preview_voice_gate(
                args.kaggle_url,
                script,
                args.voice_engine,
                args.voice_name,
                args.language,
                assets_dir,
            )
        fetch_kaggle_bundle(
            args.kaggle_url,
            script,
            prompts,
            thumbnail_prompt,
            args.voice_engine,
            args.voice_name,
            args.language,
            reuse_last_voice,
            assets_dir,
        )

    asset_files = collect_assets(assets_dir)
    copy_assets(asset_files, public_dir)
    master_audio(assets_dir, public_dir)
    ensure_sfx(assets_dir, public_dir)

    thumbnail_json = public_dir / "thumbnail.json"
    thumbnail_json.write_text(
        json.dumps({"hookText": thumbnail_text}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote thumbnail hook -> {thumbnail_json}")

    story_meta_json = public_dir / "story_meta.json"
    story_meta_json.write_text(
        json.dumps({"hookTitle": hook_title, "callouts": callouts}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote story metadata -> {story_meta_json}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{args.mode}_{timestamp}.mp4"
    render_video(args.mode, studio_dir, output_file)
    print(f"Done! Video saved to {output_file}")

    thumbnail_file = output_file.with_suffix(".thumbnail.png")
    render_thumbnail(studio_dir, thumbnail_file)
    print(f"Thumbnail saved to {thumbnail_file}")

    if seo_data is not None:
        seo_file = output_file.with_suffix(".seo.json")
        seo_file.write_text(
            json.dumps(seo_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"SEO metadata saved to {seo_file}")


if __name__ == "__main__":
    main()
