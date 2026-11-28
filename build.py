#!/usr/bin/env python3
"""1-click CLI script to sync assets and render Remotion videos."""

from __future__ import annotations

import argparse
from datetime import datetime
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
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
        "--script",
        default=DEFAULT_SCRIPT,
        help="Narration script text sent to Kaggle worker when --kaggle-url is set.",
    )
    parser.add_argument(
        "--prompts",
        nargs="+",
        default=None,
        help="Scene image prompts sent to Kaggle worker (defaults to 3 cinematic prompts).",
    )
    return parser.parse_args()


def clear_existing_assets(assets_dir: Path) -> None:
    """Remove previous voiceover, subtitles, and scene images before extracting a new bundle."""
    for name in ("voiceover.mp3", "subtitles.json"):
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
    assets_dir: Path,
) -> None:
    """Request bundle.zip from Kaggle worker and extract it into assets/."""
    endpoint = f"{kaggle_url.rstrip('/')}/generate"
    payload = json.dumps({"script": script, "prompts": prompts}).encode("utf-8")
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
    bg_music = assets_dir / "bg_music.mp3"
    if bg_music.is_file():
        optional_files.append(bg_music)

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

    if not args.local:
        prompts = args.prompts if args.prompts is not None else DEFAULT_PROMPTS
        fetch_kaggle_bundle(args.kaggle_url, args.script, prompts, assets_dir)

    asset_files = collect_assets(assets_dir)
    copy_assets(asset_files, public_dir)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{args.mode}_{timestamp}.mp4"
    render_video(args.mode, studio_dir, output_file)
    print(f"Done! Video saved to {output_file}")


if __name__ == "__main__":
    main()
