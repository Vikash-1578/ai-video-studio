import asyncio
import json
import os
import sys
import torch
import edge_tts
from faster_whisper import WhisperModel

VOICE = "hi-IN-MadhurNeural"  # Male Hindi/Hinglish (Female ke liye: hi-IN-SwaraNeural)

async def make_voiceover(text: str, out_audio: str):
    if not text.strip():
        raise ValueError("Script text khali hai!")
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(out_audio)
    print(f"[OK] Voiceover saved: {out_audio}")

def make_subtitles(audio_path: str, out_json: str):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    compute_type = "float16" if device == "cuda" else "int8"
    print(f"[INFO] Running Faster-Whisper on {device} ({compute_type})...")

    model = WhisperModel("medium", device=device, compute_type=compute_type)
    segments, _ = model.transcribe(audio_path, word_timestamps=True)

    words = []
    for seg in segments:
        if seg.words:
            for w in seg.words:
                words.append({
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3)
                })

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False, indent=2)
    print(f"[OK] Subtitles saved ({len(words)} words): {out_json}")

async def main():
    os.makedirs("kaggle_output", exist_ok=True)
    script_text = sys.argv[1] if len(sys.argv) > 1 else (
        "Kya aapko pata hai ki AI aur code ki madad se aap apna khud ka video studio bana sakte hain?"
    )
    audio_file = "kaggle_output/voiceover.mp3"
    subs_file = "kaggle_output/subtitles.json"

    await make_voiceover(script_text, audio_file)
    make_subtitles(audio_file, subs_file)

if __name__ == "__main__":
    asyncio.run(main())
