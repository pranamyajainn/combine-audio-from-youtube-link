# Combine YouTube Clip Audios

This small Python utility downloads audio from a list of YouTube clips (using `yt-dlp`) and concatenates them into a single `combined_audio.mp3` using `pydub`.

Prerequisites
- Python 3.8+
- FFmpeg installed and available on your PATH: https://ffmpeg.org/download.html

Install Python dependencies
```bash
pip install -r requirements.txt
```

Run
```bash
python "combine_youtube_audios.py"
```

Output
- `combined_audio.mp3` in the same folder.
- Individual downloaded/converted files are in the `temp_audios/` folder.

Notes
- If a clip is private or region-locked, it will be skipped and a warning will be printed.
- To add a pause between clips, modify the script and insert `combined += AudioSegment.silent(duration=1000)` between files.
