import os
import sys
import yt_dlp
from pydub import AudioSegment

# List of YouTube clip URLs
urls = [
    "https://youtube.com/clip/UgkxKb18uis9gzGlYg7ogQExwKA7oahRGoXe?si=lLz5voBp4oU_bTMm",
    "https://youtube.com/clip/UgkxfzGPijKfuxfRhjxqln8Facn9FL3RwOvg?si=acuZOzWo1i6Z7Ips",
    "https://youtube.com/clip/UgkxfFOsQuf0_4BxIMQ56KK-TptgohzlAc1_?si=ihsUlQG-GzM4NqlY",
    "https://youtube.com/clip/Ugkxr4twzINqoYeBwfSlMXfckkDf_UVSdQMh?si=avJnixi0xPbueJzK",
    "https://youtube.com/clip/UgkxcXW1yz4QXQqMn6oL7RQMbm_aRWCy-ErE?si=M8yptethZ4EgJuki",
    "https://youtube.com/clip/Ugkxu4vUTrFapWI0IGSQkHe1Su0-tdyNttDx?si=Pooc2WpY6MItfTF6",
    "https://youtube.com/clip/Ugkx6dM8Pqeq2AmqEiWpPy77puDkkW9LsHZF?si=_OaovcjU_z0T3X8p",
    "https://youtube.com/clip/UgkxMHBglicBCxvSh2Yc2OKssIOo6f7eLksJ?si=JBWJrxpQW2mGksED",
    "https://youtube.com/clip/UgkxPm_rq4kCGF4ocdXdlmvd41t6HEjEHzzi?si=47ozjrXZ9v2tt1cV",
    "https://youtube.com/clip/UgkxNujG7H9eLLoftSPKwYtu4Cem__YqQEYZ?si=JPex7AQ_nz940JtL",
    "https://youtube.com/clip/UgkxVLWp17Pa9oGfqyEf3eDiH2i0FYis6hC4?si=qq-gGxI-GSJjHCuf",
    "https://youtube.com/clip/UgkxbNrti1TGaT1CT_zZudcQ8U5eQhAAUxI?si=AJpuCm8dJDmeVFm_"
]
import argparse
import glob
import os
import sys
import time

import yt_dlp
from pydub import AudioSegment


# Defaults
TEMP_DIR = "temp_audios"
DEFAULT_OUTPUT = "combined_audio.mp3"


def ensure_ffmpeg():
    from pydub.utils import which
    if which("ffmpeg") is None and which("ffmpeg.exe") is None:
        print("ERROR: FFmpeg not found in PATH. Install it from https://ffmpeg.org/ and ensure it's on your PATH.")
        return False
    return True


def find_downloaded_for(i):
    # return list of matching files for clip index i (exclude .part)
    pattern = os.path.join(TEMP_DIR, f"clip_{i}.*")
    files = [f for f in glob.glob(pattern) if not f.endswith('.part')]
    return sorted(files)


def clean_partial_files(i):
    # remove leftover .part files for this clip
    for p in glob.glob(os.path.join(TEMP_DIR, f"clip_{i}.*.part")) + glob.glob(os.path.join(TEMP_DIR, f"clip_{i}.*.part")):
        try:
            os.remove(p)
        except Exception:
            pass


def download_clip(idx, url, max_retries=3, wait=2):
    os.makedirs(TEMP_DIR, exist_ok=True)
    attempt = 0
    ydl_opts = {
        'format': 'bestaudio[ext=webm]/bestaudio/best',
        'outtmpl': os.path.join(TEMP_DIR, f'clip_{idx}.%(ext)s'),
        'ignoreerrors': True,
        'quiet': True,
        'no_warnings': True,
    }
    while attempt < max_retries:
        attempt += 1
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as e:
            print(f"Attempt {attempt}: download error for clip {idx}: {e}")
        # Give ffmpeg a moment and clean half-downloaded parts
        time.sleep(0.5)
        clean_partial_files(idx)
        found = find_downloaded_for(idx)
        if found:
            return found
        else:
            if attempt < max_retries:
                time.sleep(wait)
    return []


def convert_to_mp3(src, dst):
    try:
        audio = AudioSegment.from_file(src)
        audio.export(dst, format="mp3", bitrate="192k")
        return True
    except Exception as e:
        print(f"Conversion failed for {src}: {e}")
        return False


def download_clips(urls_list, silence_between_ms=0):
    os.makedirs(TEMP_DIR, exist_ok=True)
    mp3_files = []
    skipped = []
    for i, url in enumerate(urls_list, 1):
        print(f"Downloading clip {i}/{len(urls_list)}")
        found = download_clip(i, url)
        # found is list of files matching clip_i.* (prefer webm/opus/mp3)
        if not found:
            print(f" - Skipped clip {i}: no downloadable file found.")
            skipped.append(i)
            continue

        # pick best candidate (prefer webm/opus, then m4a, then mp3)
        pref = ['.webm', '.opus', '.mp3', '.m4a', '.mp4', '.aac', '.wav', '.ogg']
        picked = None
        for ext in pref:
            for f in found:
                if f.lower().endswith(ext):
                    picked = f
                    break
            if picked:
                break
        if not picked:
            picked = found[0]

        # target mp3 path
        target_mp3 = os.path.join(TEMP_DIR, f"clip_{i}.mp3")

        # If already mp3 and valid, keep it. Otherwise convert.
        if picked.lower().endswith('.mp3'):
            mp3_files.append(picked)
        else:
            ok = convert_to_mp3(picked, target_mp3)
            if ok:
                mp3_files.append(target_mp3)
            else:
                print(f" - Failed to produce mp3 for clip {i} from {picked}")
                skipped.append(i)

        # remove other duplicate formats for this clip to avoid double-counting
        for f in found:
            try:
                if not f.lower().endswith('.mp3'):
                    os.remove(f)
            except Exception:
                pass

        # optional silence insertion handled in combine step
    return mp3_files, skipped


def combine_audios(files, output_path, silence_between_ms=0):
    print("Combining audios...")
    combined = AudioSegment.empty()
    for f in files:
        try:
            audio = AudioSegment.from_file(f)
            combined += audio
            if silence_between_ms > 0:
                combined += AudioSegment.silent(duration=silence_between_ms)
        except Exception as e:
            print(f"Warning: failed to load {f}: {e}")

    if len(combined) == 0:
        print("No audio to export. Exiting.")
        return False

    combined.export(output_path, format="mp3")
    print(f"Combined audio saved as {output_path}")
    return True


def parse_args():
    p = argparse.ArgumentParser(description='Download and combine YouTube clip audios')
    p.add_argument('--urls-file', '-u', help='Text file with one URL per line', default=None)
    p.add_argument('--output', '-o', help='Output filename', default=DEFAULT_OUTPUT)
    p.add_argument('--silence', '-s', type=int, help='ms silence between clips', default=0)
    return p.parse_args()


def main():
    if not ensure_ffmpeg():
        sys.exit(1)

    args = parse_args()
    # default list (fallback)
    urls = [
        "https://youtube.com/clip/UgkxKb18uis9gzGlYg7ogQExwKA7oahRGoXe?si=lLz5voBp4oU_bTMm",
        "https://youtube.com/clip/UgkxfzGPijKfuxfRhjxqln8Facn9FL3RwOvg?si=acuZOzWo1i6Z7Ips",
        "https://youtube.com/clip/UgkxfFOsQuf0_4BxIMQ56KK-TptgohzlAc1_?si=ihsUlQG-GzM4NqlY",
        "https://youtube.com/clip/Ugkxr4twzINqoYeBwfSlMXfckkDf_UVSdQMh?si=avJnixi0xPbueJzK",
        "https://youtube.com/clip/UgkxcXW1yz4QXQqMn6oL7RQMbm_aRWCy-ErE?si=M8yptethZ4EgJuki",
        "https://youtube.com/clip/Ugkxu4vUTrFapWI0IGSQkHe1Su0-tdyNttDx?si=Pooc2WpY6MItfTF6",
        "https://youtube.com/clip/Ugkx6dM8Pqeq2AmqEiWpPy77puDkkW9LsHZF?si=_OaovcjU_z0T3X8p",
        "https://youtube.com/clip/UgkxMHBglicBCxvSh2Yc2OKssIOo6f7eLksJ?si=JBWJrxpQW2mGksED",
        "https://youtube.com/clip/UgkxPm_rq4kCGF4ocdXdlmvd41t6HEjEHzzi?si=47ozjrXZ9v2tt1cV",
        "https://youtube.com/clip/UgkxNujG7H9eLLoftSPKwYtu4Cem__YqQEYZ?si=JPex7AQ_nz940JtL",
        "https://youtube.com/clip/UgkxVLWp17Pa9oGfqyEf3eDiH2i0FYis6hC4?si=qq-gGxI-GSJjHCuf",
        "https://www.youtube.com/clip/UgkxTM9RCTsYTNvvenSO-7i8VsLnAOR6Az4g"
    ]

    if args.urls_file:
        if os.path.exists(args.urls_file):
            with open(args.urls_file, 'r') as fh:
                urls = [l.strip() for l in fh if l.strip()]
        else:
            print(f"URLs file {args.urls_file} not found; using built-in list.")

    mp3_files, skipped = download_clips(urls, silence_between_ms=args.silence)
    if not mp3_files:
        print("No clips downloaded/converted successfully. Exiting.")
        sys.exit(1)

    success = combine_audios(mp3_files, args.output, silence_between_ms=args.silence)
    print("Summary:")
    print(f" - Clips requested: {len(urls)}")
    print(f" - Clips combined: {len(mp3_files)}")
    if skipped:
        print(f" - Skipped clips: {skipped}")


if __name__ == '__main__':
    main()
