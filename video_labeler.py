#!/usr/bin/env python3
"""
video_labeler.py - Rename video files based on their content using Claude AI.

Usage:
    python video_labeler.py <folder>
    python video_labeler.py <folder> --extensions mp4 mov avi
    python video_labeler.py <folder> --frames 5

Requires: pip install anthropic
          ffmpeg + ffprobe installed and on PATH
          ANTHROPIC_API_KEY environment variable set
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import anthropic

DEFAULT_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm", "m4v", "flv", "wmv"}
DEFAULT_FRAMES = 4
DEFAULT_MODEL = "claude-opus-4-6"


def check_ffmpeg() -> None:
    """Verify ffmpeg and ffprobe are available on PATH."""
    for tool in ("ffmpeg", "ffprobe"):
        result = subprocess.run(
            [tool, "-version"],
            capture_output=True,
        )
        if result.returncode != 0:
            print(
                f"Error: '{tool}' not found. Install ffmpeg and ensure it is on your PATH.",
                file=sys.stderr,
            )
            sys.exit(1)


def get_duration(video_path: Path) -> float:
    """Return video duration in seconds via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(result.stdout)
    return float(info["format"]["duration"])


def extract_frames(video_path: Path, num_frames: int) -> list[str]:
    """
    Extract num_frames evenly-spaced frames from a video.
    Returns a list of base64-encoded JPEG strings.
    """
    duration = get_duration(video_path)

    frames = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for i in range(num_frames):
            # Space frames evenly, avoiding the very start/end (often black)
            t = duration * (i + 1) / (num_frames + 1)
            frame_path = os.path.join(tmpdir, f"frame_{i}.jpg")
            subprocess.run(
                [
                    "ffmpeg",
                    "-ss", str(t),
                    "-i", str(video_path),
                    "-vframes", "1",
                    "-q:v", "3",          # JPEG quality (2=best, 31=worst)
                    "-vf", "scale=640:-1", # Resize width to 640, keep aspect ratio
                    frame_path,
                    "-y",                 # Overwrite without asking
                ],
                capture_output=True,
                check=True,
            )
            with open(frame_path, "rb") as f:
                frames.append(base64.standard_b64encode(f.read()).decode("utf-8"))

    return frames


def get_video_filename(
    client: anthropic.Anthropic,
    video_path: Path,
    frames: list[str],
    model: str,
) -> str:
    """
    Send frames to Claude and get back a descriptive filename stem.
    Returns a sanitized snake_case string.
    """
    content: list[dict] = []

    for frame in frames:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": frame,
            },
        })

    content.append({
        "type": "text",
        "text": (
            f"These are {len(frames)} evenly-spaced frames from a video file "
            f"currently named '{video_path.name}'.\n\n"
            "Generate a concise, descriptive filename for this video that:\n"
            "- Captures the main subject, action, and/or setting\n"
            "- Is 3–6 words long\n"
            "- Uses only lowercase letters, digits, and underscores (snake_case)\n"
            "- Is specific enough that an AI could pick this exact video from a library\n"
            "- Does NOT include a file extension\n\n"
            "Respond with ONLY the filename, nothing else. Examples:\n"
            "  golden_retriever_playing_fetch_beach\n"
            "  timelapse_city_traffic_night\n"
            "  cooking_tutorial_pasta_carbonara\n"
            "  toddler_first_steps_living_room\n"
        ),
    })

    with client.messages.stream(
        model=model,
        max_tokens=64,
        messages=[{"role": "user", "content": content}],
    ) as stream:
        final = stream.get_final_message()

    raw = final.content[0].text.strip()

    # Sanitize: lowercase, spaces/hyphens → underscores, remove anything else
    name = raw.lower()
    name = re.sub(r"[\s\-]+", "_", name)
    name = re.sub(r"[^a-z0-9_]", "", name)
    name = re.sub(r"_+", "_", name).strip("_")

    return name or "unlabeled_video"


def unique_path(path: Path) -> Path:
    """If path already exists, append _2, _3, … until it doesn't."""
    if not path.exists():
        return path
    stem, suffix, parent = path.stem, path.suffix, path.parent
    i = 2
    while True:
        candidate = parent / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1


def find_videos(folder: Path, extensions: set[str]) -> list[Path]:
    """Return sorted list of video files in folder (non-recursive)."""
    return sorted(
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lstrip(".").lower() in extensions
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rename video files based on their content using Claude AI.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  ANTHROPIC_API_KEY  Your Anthropic API key (required)\n\n"
            "System requirements:\n"
            "  ffmpeg + ffprobe must be installed and on PATH"
        ),
    )
    parser.add_argument(
        "folder",
        type=Path,
        help="Folder containing videos to label",
    )
    parser.add_argument(
        "--extensions",
        nargs="+",
        default=list(DEFAULT_EXTENSIONS),
        metavar="EXT",
        help=(
            "Video file extensions to process "
            f"(default: {' '.join(sorted(DEFAULT_EXTENSIONS))})"
        ),
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=DEFAULT_FRAMES,
        metavar="N",
        help=f"Number of frames to extract per video (default: {DEFAULT_FRAMES})",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Claude model to use (default: {DEFAULT_MODEL})",
    )
    args = parser.parse_args()

    folder = args.folder.resolve()
    if not folder.is_dir():
        print(f"Error: '{folder}' is not a directory.", file=sys.stderr)
        sys.exit(1)

    check_ffmpeg()

    extensions = {e.lstrip(".").lower() for e in args.extensions}
    videos = find_videos(folder, extensions)

    if not videos:
        print(f"No video files found in '{folder}'.")
        return

    print(f"Found {len(videos)} video(s) in '{folder}'.")
    print(f"Model: {args.model}  |  Frames per video: {args.frames}\n")

    client = anthropic.Anthropic()

    renamed = 0
    skipped = 0

    for i, video in enumerate(videos, 1):
        print(f"[{i}/{len(videos)}] {video.name}")

        try:
            print("  Extracting frames ...", end=" ", flush=True)
            frames = extract_frames(video, args.frames)
            print(f"done ({len(frames)} frames)")

            print("  Asking Claude    ...", end=" ", flush=True)
            new_stem = get_video_filename(client, video, frames, args.model)
            print(f"done → '{new_stem}'")

            new_path = unique_path(folder / f"{new_stem}{video.suffix.lower()}")

            if new_path == video:
                print("  (name unchanged)\n")
            else:
                video.rename(new_path)
                print(f"  {video.name}  →  {new_path.name}\n")
                renamed += 1

        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode(errors="replace").strip() if e.stderr else str(e)
            print(f"\n  ffmpeg error: {stderr[:200]}", file=sys.stderr)
            print(f"  Skipping '{video.name}'.\n", file=sys.stderr)
            skipped += 1

        except anthropic.APIError as e:
            print(f"\n  Claude API error: {e}", file=sys.stderr)
            print(f"  Skipping '{video.name}'.\n", file=sys.stderr)
            skipped += 1

        except Exception as e:
            print(f"\n  Unexpected error: {e}", file=sys.stderr)
            print(f"  Skipping '{video.name}'.\n", file=sys.stderr)
            skipped += 1

    print(f"Done.  Renamed: {renamed}  |  Skipped: {skipped}")


if __name__ == "__main__":
    main()
