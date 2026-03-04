# Audio Transcription with Whisper

This document explains how to transcribe audio recordings to text using OpenAI's Whisper model locally. This provides the audio-to-transcript path for the Clara AI pipeline.

## Overview

The pipeline expects text transcripts in `data/transcripts/demo/` and `data/transcripts/onboarding/`. If you have audio recordings instead, use Whisper to convert them.

## Installation

### Option 1: faster-whisper (Recommended)

Faster-whisper is a reimplementation that's 4x faster with lower memory usage.

```bash
pip install faster-whisper
```

### Option 2: openai-whisper (Original)

The original OpenAI implementation.

```bash
pip install openai-whisper
```

**Note:** Both options are free and run entirely locally - no API calls required.

## Quick Start

### Check Installation

```bash
python scripts/transcribe_whisper.py --check
```

### Transcribe a Single File

```bash
python scripts/transcribe_whisper.py \
    --input path/to/call.mp3 \
    --output data/transcripts/demo/
```

### Transcribe All Files in a Directory

```bash
# Demo calls
python scripts/transcribe_whisper.py \
    --input audio/demo_calls/ \
    --output data/transcripts/demo/

# Onboarding calls
python scripts/transcribe_whisper.py \
    --input audio/onboarding_calls/ \
    --output data/transcripts/onboarding/
```

## Model Selection

| Model | Size | Speed | Accuracy | VRAM |
|-------|------|-------|----------|------|
| `tiny` | 39M | Fastest | Basic | ~1GB |
| `base` | 74M | Fast | Good | ~1GB |
| `small` | 244M | Medium | Better | ~2GB |
| `medium` | 769M | Slow | High | ~5GB |
| `large` | 1550M | Slowest | Best | ~10GB |

**Recommendation:** Start with `base` for a good balance of speed and accuracy.

```bash
# Use medium model for better accuracy
python scripts/transcribe_whisper.py \
    --input audio/ \
    --output transcripts/ \
    --model medium
```

## Supported Audio Formats

- MP3 (`.mp3`)
- WAV (`.wav`)
- M4A (`.m4a`)
- FLAC (`.flac`)
- OGG (`.ogg`)
- WebM (`.webm`)
- MP4 (`.mp4`)

## Example Workflow

### Complete Pipeline: Audio to Agent Config

```bash
# Step 1: Transcribe demo calls
python scripts/transcribe_whisper.py \
    --input raw_audio/demo/ \
    --output data/transcripts/demo/ \
    --model base

# Step 2: Transcribe onboarding calls
python scripts/transcribe_whisper.py \
    --input raw_audio/onboarding/ \
    --output data/transcripts/onboarding/ \
    --model base

# Step 3: Process transcripts through Clara pipeline
python scripts/main.py batch-process \
    --demo-dir data/transcripts/demo/ \
    --onboarding-dir data/transcripts/onboarding/
```

### Naming Convention

For automatic matching between demo and onboarding calls, use consistent naming:

```
raw_audio/
├── demo/
│   ├── acme_corp.mp3
│   ├── xyz_services.mp3
│   └── abc_fire.mp3
└── onboarding/
    ├── acme_corp.mp3
    ├── xyz_services.mp3
    └── abc_fire.mp3
```

This produces:
```
data/transcripts/
├── demo/
│   ├── acme_corp.txt
│   ├── xyz_services.txt
│   └── abc_fire.txt
└── onboarding/
    ├── acme_corp.txt
    ├── xyz_services.txt
    └── abc_fire.txt
```

## Output

Each transcription creates:
1. A `.txt` file with the transcript
2. A `_transcription_summary.json` with metadata

### Summary File Example

```json
{
  "processed": [
    {
      "input": "audio/call1.mp3",
      "output": "transcripts/call1.txt",
      "length": 5432
    }
  ],
  "failed": [],
  "total": 1,
  "started_at": "2024-01-15T10:30:00",
  "completed_at": "2024-01-15T10:32:15",
  "success": true
}
```

## Troubleshooting

### "Whisper is not installed"

```bash
pip install faster-whisper
# or
pip install openai-whisper
```

### Out of Memory

Use a smaller model:
```bash
python scripts/transcribe_whisper.py --model tiny ...
```

### Slow Transcription

1. Use `faster-whisper` backend
2. Use a smaller model (`tiny` or `base`)
3. Consider GPU acceleration if available

### Poor Accuracy

1. Use a larger model (`medium` or `large`)
2. Ensure audio quality is reasonable
3. Specify the correct language: `--language en`

## Language Support

Whisper supports 99+ languages. Specify with `--language`:

```bash
# Spanish
python scripts/transcribe_whisper.py --language es ...

# French
python scripts/transcribe_whisper.py --language fr ...
```

For English business calls, the default (`en`) works best.

## Integration with n8n

If using the n8n workflow:

1. Add a "Execute Command" node before the webhook
2. Configure it to run the transcription script
3. Pass the output path to the Clara processing endpoint

Example n8n configuration:
```json
{
  "command": "python scripts/transcribe_whisper.py -i {{ $json.audio_path }} -o data/transcripts/temp/"
}
```

## Zero-Cost Verification

| Component | Cost |
|-----------|------|
| faster-whisper | Free (MIT License) |
| openai-whisper | Free (MIT License) |
| Models | Free (downloaded once) |
| Compute | Local CPU/GPU |

**Total: $0**

## Resources

- [Whisper GitHub](https://github.com/openai/whisper)
- [faster-whisper GitHub](https://github.com/SYSTRAN/faster-whisper)
- [Whisper Model Card](https://github.com/openai/whisper/blob/main/model-card.md)
