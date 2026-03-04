#!/usr/bin/env python3
"""
Clara AI - Whisper Audio Transcription Script

Transcribes audio files to text using OpenAI's Whisper model locally.
This script provides the audio-to-transcript path for the pipeline.

Usage:
    python scripts/transcribe_whisper.py --input audio/ --output data/transcripts/
    python scripts/transcribe_whisper.py --input call.mp3 --output data/transcripts/demo/

Requirements:
    pip install openai-whisper
    # Or for faster inference:
    pip install faster-whisper
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Supported audio formats
AUDIO_EXTENSIONS = {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.webm', '.mp4'}


def check_whisper_available() -> tuple[bool, str]:
    """Check if Whisper is available and return the backend type."""
    try:
        import faster_whisper
        return True, "faster-whisper"
    except ImportError:
        pass

    try:
        import whisper
        return True, "openai-whisper"
    except ImportError:
        pass

    return False, "none"


def transcribe_with_faster_whisper(
    audio_path: Path,
    model_size: str = "base",
    language: str = "en"
) -> str:
    """Transcribe using faster-whisper (recommended for speed)."""
    from faster_whisper import WhisperModel

    logger.info(f"Loading faster-whisper model: {model_size}")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    logger.info(f"Transcribing: {audio_path}")
    segments, info = model.transcribe(str(audio_path), language=language)

    # Combine all segments
    transcript_parts = []
    for segment in segments:
        transcript_parts.append(segment.text.strip())

    return " ".join(transcript_parts)


def transcribe_with_openai_whisper(
    audio_path: Path,
    model_size: str = "base",
    language: str = "en"
) -> str:
    """Transcribe using openai-whisper."""
    import whisper

    logger.info(f"Loading openai-whisper model: {model_size}")
    model = whisper.load_model(model_size)

    logger.info(f"Transcribing: {audio_path}")
    result = model.transcribe(str(audio_path), language=language)

    return result["text"].strip()


def transcribe_audio(
    audio_path: Path,
    model_size: str = "base",
    language: str = "en",
    backend: Optional[str] = None
) -> str:
    """
    Transcribe an audio file to text.

    Args:
        audio_path: Path to audio file
        model_size: Whisper model size (tiny, base, small, medium, large)
        language: Language code (e.g., 'en' for English)
        backend: Force specific backend ('faster-whisper' or 'openai-whisper')

    Returns:
        Transcribed text
    """
    available, detected_backend = check_whisper_available()

    if not available:
        raise RuntimeError(
            "Whisper is not installed. Install with:\n"
            "  pip install faster-whisper  (recommended)\n"
            "  pip install openai-whisper"
        )

    use_backend = backend or detected_backend

    if use_backend == "faster-whisper":
        return transcribe_with_faster_whisper(audio_path, model_size, language)
    else:
        return transcribe_with_openai_whisper(audio_path, model_size, language)


def find_audio_files(input_path: Path) -> List[Path]:
    """Find all audio files in a directory or return single file."""
    if input_path.is_file():
        if input_path.suffix.lower() in AUDIO_EXTENSIONS:
            return [input_path]
        else:
            logger.warning(f"Not a supported audio format: {input_path}")
            return []

    if input_path.is_dir():
        audio_files = []
        for ext in AUDIO_EXTENSIONS:
            audio_files.extend(input_path.glob(f"*{ext}"))
            audio_files.extend(input_path.glob(f"*{ext.upper()}"))
        return sorted(audio_files)

    return []


def process_batch(
    input_path: Path,
    output_dir: Path,
    model_size: str = "base",
    language: str = "en",
    backend: Optional[str] = None
) -> dict:
    """
    Process a batch of audio files.

    Returns:
        Summary dict with results
    """
    audio_files = find_audio_files(input_path)

    if not audio_files:
        logger.error(f"No audio files found in: {input_path}")
        return {"success": False, "error": "No audio files found"}

    output_dir.mkdir(parents=True, exist_ok=True)

    results = {
        "processed": [],
        "failed": [],
        "total": len(audio_files),
        "started_at": datetime.utcnow().isoformat()
    }

    for audio_file in audio_files:
        output_file = output_dir / f"{audio_file.stem}.txt"

        try:
            logger.info(f"Processing: {audio_file.name}")
            transcript = transcribe_audio(audio_file, model_size, language, backend)

            # Write transcript
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(transcript)

            results["processed"].append({
                "input": str(audio_file),
                "output": str(output_file),
                "length": len(transcript)
            })

            logger.info(f"  -> Saved: {output_file.name} ({len(transcript)} chars)")

        except Exception as e:
            logger.error(f"  -> Failed: {e}")
            results["failed"].append({
                "input": str(audio_file),
                "error": str(e)
            })

    results["completed_at"] = datetime.utcnow().isoformat()
    results["success"] = len(results["failed"]) == 0

    # Write summary
    summary_file = output_dir / "_transcription_summary.json"
    with open(summary_file, 'w') as f:
        json.dump(results, f, indent=2)

    return results


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Transcribe audio files using Whisper",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Transcribe a single file
  python scripts/transcribe_whisper.py -i call.mp3 -o data/transcripts/demo/

  # Transcribe all audio in a directory
  python scripts/transcribe_whisper.py -i audio/ -o data/transcripts/

  # Use a larger model for better accuracy
  python scripts/transcribe_whisper.py -i audio/ -o transcripts/ --model medium

Model sizes (accuracy vs speed tradeoff):
  tiny   - Fastest, lowest accuracy (~1GB VRAM)
  base   - Good balance (default) (~1GB VRAM)
  small  - Better accuracy (~2GB VRAM)
  medium - High accuracy (~5GB VRAM)
  large  - Best accuracy (~10GB VRAM)
        """
    )

    parser.add_argument(
        '-i', '--input',
        type=Path,
        required=True,
        help='Input audio file or directory'
    )

    parser.add_argument(
        '-o', '--output',
        type=Path,
        required=True,
        help='Output directory for transcripts'
    )

    parser.add_argument(
        '--model',
        type=str,
        default='base',
        choices=['tiny', 'base', 'small', 'medium', 'large'],
        help='Whisper model size (default: base)'
    )

    parser.add_argument(
        '--language',
        type=str,
        default='en',
        help='Language code (default: en)'
    )

    parser.add_argument(
        '--backend',
        type=str,
        choices=['faster-whisper', 'openai-whisper'],
        help='Force specific backend'
    )

    parser.add_argument(
        '--check',
        action='store_true',
        help='Check if Whisper is available and exit'
    )

    args = parser.parse_args()

    # Check mode
    if args.check:
        available, backend = check_whisper_available()
        if available:
            print(f"Whisper is available (backend: {backend})")
            sys.exit(0)
        else:
            print("Whisper is NOT available")
            print("Install with: pip install faster-whisper")
            sys.exit(1)

    # Validate input
    if not args.input.exists():
        logger.error(f"Input path does not exist: {args.input}")
        sys.exit(1)

    # Check Whisper availability
    available, backend = check_whisper_available()
    if not available:
        logger.error("Whisper is not installed!")
        logger.error("Install with: pip install faster-whisper")
        sys.exit(1)

    logger.info(f"Using Whisper backend: {backend}")
    logger.info(f"Model: {args.model}")

    # Process
    results = process_batch(
        args.input,
        args.output,
        args.model,
        args.language,
        args.backend
    )

    # Summary
    print("\n" + "=" * 50)
    print("TRANSCRIPTION COMPLETE")
    print("=" * 50)
    print(f"Total files:  {results['total']}")
    print(f"Processed:    {len(results['processed'])}")
    print(f"Failed:       {len(results['failed'])}")

    if results['failed']:
        print("\nFailed files:")
        for f in results['failed']:
            print(f"  - {f['input']}: {f['error']}")

    sys.exit(0 if results['success'] else 1)


if __name__ == "__main__":
    main()
