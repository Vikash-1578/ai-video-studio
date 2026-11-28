#!/usr/bin/env python3
"""1-click CLI script to sync assets and render Remotion videos."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys

COMPOSITION_BY_MODE: dict[str, str] = {
    "shorts": "ShortsVideo",
    "doc": "DocumentaryVideo",
}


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
    return parser.parse_args()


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

    return [*required_files, *scene_files]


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

    asset_files = collect_assets(assets_dir)
    copy_assets(asset_files, public_dir)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{args.mode}_{timestamp}.mp4"
    render_video(args.mode, studio_dir, output_file)
    print(f"Done! Video saved to {output_file}")


if __name__ == "__main__":
    main()
