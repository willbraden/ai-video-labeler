# video-labeler

Renames video files based on their content using Claude AI. Extracts frames from each video, sends them to Claude's vision model, and renames the file to a concise, descriptive snake_case name — making video libraries easy to browse and search by AI tools.

**Before:**
```
10365990-uhd_2160_4096_25fps.mp4
IMG_5821.mov
clip_003.mp4
```

**After:**
```
aerial_coastal_cliffs_sunset.mp4
dog_catching_frisbee_park.mov
cooking_tutorial_pasta_carbonara.mp4
```

## Requirements

- Python 3.9+
- [ffmpeg](https://ffmpeg.org/download.html) (must be on your PATH)
- An [Anthropic API key](https://console.anthropic.com)

## Installation

```bash
pip install git+https://github.com/willbraden/ai-video-labeler.git
```

Or clone and install locally:

```bash
git clone https://github.com/willbraden/ai-video-labeler.git
cd video-labeler
pip install -e .
```

## Setup

Set your Anthropic API key as an environment variable:

**macOS / Linux:**
```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

**Windows (CMD):**
```cmd
set ANTHROPIC_API_KEY=sk-ant-...
```

**Windows (PowerShell):**
```powershell
$env:ANTHROPIC_API_KEY="sk-ant-..."
```

To make it permanent, add the export line to your `~/.bashrc`, `~/.zshrc`, or set it in Windows System Environment Variables.

Get an API key at [console.anthropic.com](https://console.anthropic.com). Usage costs roughly **$0.007 per video** with the default model, or **$0.001** with `--model claude-haiku-4-5`.

## Usage

```bash
video-labeler <folder>
```

```bash
# Process a folder of videos
video-labeler ./my-videos

# Use a cheaper/faster model
video-labeler ./my-videos --model claude-haiku-4-5

# Extract more frames for better accuracy
video-labeler ./my-videos --frames 6

# Only process specific file types
video-labeler ./my-videos --extensions mp4 mov
```

## Options

| Option | Default | Description |
|---|---|---|
| `folder` | *(required)* | Folder containing videos to rename |
| `--model` | `claude-opus-4-6` | Claude model to use |
| `--frames` | `4` | Frames to extract per video |
| `--extensions` | mp4 mov avi mkv webm m4v flv wmv | File extensions to process |

## Installing ffmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
```powershell
winget install Gyan.FFmpeg
```

**Linux (Debian/Ubuntu):**
```bash
sudo apt install ffmpeg
```

## License

MIT
