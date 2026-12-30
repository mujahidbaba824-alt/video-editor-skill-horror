# video-editor-skill-horror

Claude Code skill: turns a horror voiceover into a finished 2D cartoon video, in the language of the voice.

## Restore on a computer
1. Copy this folder to `~/.claude/skills/video-editor-skill-horror` (`README.md` and `.gitignore` are not needed there).
2. Needs Windows, an NVIDIA card with 8 GB, Python 3.12, and FFmpeg in `C:\Tools\ffmpeg\bin`.
3. Run `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1`. It downloads the models, music, fonts and sound effects (about 25 GB) and continues after an interruption.

The downloads and finished videos are not stored here.
