# AI Video Studio - Architecture Rules
- **Hybrid Split:** Heavy AI/GPU tasks (XTTS-v2 voice, Whisper, AI image/video gen) run ONLY in kaggle-worker/.
- **Local Tasks:** local-studio/ handles Remotion (React/TypeScript) motion graphics and FFmpeg final assembly on Windows (16 GB RAM, RTX 5050).
- **Keep it lightweight:** Never run heavy local diffusion/LLM models simultaneously with Remotion renders.
