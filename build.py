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


def _build_topic_prompt(topic: str, mode: str) -> str:
    word_range = "40-60" if mode == "shorts" else "90-120"
    format_label = "YouTube Shorts (vertical)" if mode == "shorts" else "YouTube Documentary (16:9)"
    return (
        f"Create content for a {format_label} video about: {topic}\n\n"
        "Return ONLY a valid JSON object with these exact 7 keys:\n"
        f'- "script": engaging Hindi/Hinglish narration ({word_range} words).\n'
        '- "prompts": array of exactly 3 cinematic English visual image prompts matching the script scenes.\n'
        '- "youtube_title": catchy SEO-optimized YouTube title.\n'
        '- "youtube_description": concise SEO-optimized YouTube description.\n'
        '- "youtube_tags": array of exactly 10 relevant YouTube tags.\n'
        '- "thumbnail_prompt": dramatic 16:9 English visual background prompt for the YouTube thumbnail.\n'
        '- "thumbnail_text": 2-4 word short catchy Hinglish hook text for the thumbnail.'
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
    if not isinstance(data["prompts"], list) or len(data["prompts"]) < 3:
        raise ValueError("LLM JSON 'prompts' must be a list of at least 3 strings.")

    data["prompts"] = [str(p).strip() for p in data["prompts"][:3]]
    data["youtube_title"] = str(data["youtube_title"]).strip()
    data["youtube_description"] = str(data["youtube_description"]).strip()
    data["youtube_tags"] = [str(t).strip() for t in list(data["youtube_tags"])[:10]]
    data["thumbnail_prompt"] = str(data["thumbnail_prompt"]).strip() or DEFAULT_THUMBNAIL_PROMPT
    data["thumbnail_text"] = str(data["thumbnail_text"]).strip() or DEFAULT_THUMBNAIL_TEXT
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
) -> dict[str, Any]:
    """Generate script, prompts, and YouTube SEO via Gemini with Groq fallback."""
    prompt = _build_topic_prompt(topic, mode)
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


def fetch_kaggle_bundle(
    kaggle_url: str,
    script: str,
    prompts: list[str],
    thumbnail_prompt: str,
    assets_dir: Path,
) -> None:
    """Request bundle.zip from Kaggle worker and extract it into assets/."""
    endpoint = f"{kaggle_url.rstrip('/')}/generate"
    payload = json.dumps(
        {
            "script": script,
            "prompts": prompts,
            "thumbnail_prompt": thumbnail_prompt,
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
    """Validate required assets exist and return all files to copy."""
    if not assets_dir.is_dir():
        print(f"Error: Assets directory not found: {assets_dir}", file=sys.stderr)
        sys.exit(1)

    missing: list[str] = []
    required_files = [assets_dir / "voiceover.mp3", assets_dir / "subtitles.json"]
    for file_path in required_files:
        if not file_path.is_file():
            missing.append(file_path.name)

    scene_files = sorted(p for p in assets_dir.glob("scene_*.png") if p.is_file())
    if not scene_files:
        missing.append("scene_*.png (at least one)")

    if missing:
        print(
            f"Error: Missing required asset(s) in '{assets_dir}': {', '.join(missing)}",
            file=sys.stderr,
        )
        sys.exit(1)

    optional_files: list[Path] = []
    for opt_name in ("bg_music.mp3", "thumbnail_bg.png"):
        opt_path = assets_dir / opt_name
        if opt_path.is_file():
            optional_files.append(opt_path)

    return [*required_files, *scene_files, *optional_files]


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

    if not studio_dir.is_dir():
        print(f"Error: Remotion studio directory not found: {studio_dir}", file=sys.stderr)
        sys.exit(1)

    seo_data: dict[str, Any] | None = None
    script = args.script if args.script is not None else DEFAULT_SCRIPT
    prompts = args.prompts if args.prompts is not None else DEFAULT_PROMPTS
    thumbnail_prompt = DEFAULT_THUMBNAIL_PROMPT
    thumbnail_text = DEFAULT_THUMBNAIL_TEXT

    if args.topic and args.script is None:
        env_vars = load_env(root_dir / ".env")
        generated = generate_topic_content(args.topic, args.mode, env_vars)
        script = generated["script"]
        if args.prompts is None:
            prompts = generated["prompts"]
        thumbnail_prompt = generated["thumbnail_prompt"]
        thumbnail_text = generated["thumbnail_text"]
        seo_data = {
            "youtube_title": generated["youtube_title"],
            "youtube_description": generated["youtube_description"],
            "youtube_tags": generated["youtube_tags"],
            "script": script,
        }

    if not args.local:
        fetch_kaggle_bundle(args.kaggle_url, script, prompts, thumbnail_prompt, assets_dir)

    asset_files = collect_assets(assets_dir)
    copy_assets(asset_files, public_dir)

    thumbnail_json = public_dir / "thumbnail.json"
    thumbnail_json.write_text(
        json.dumps({"hookText": thumbnail_text}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote thumbnail hook -> {thumbnail_json}")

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
