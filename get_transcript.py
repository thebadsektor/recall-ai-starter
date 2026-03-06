import os
import sys
import json
import shutil
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("RECALL_API_KEY")
BASE_URL = "https://us-west-2.recall.ai/api/v1"

def download_with_progress(url, label="Downloading"):
    response = requests.get(url, stream=True)
    response.raise_for_status()
    total = int(response.headers.get("content-length", 0))
    data = bytearray()
    downloaded = 0
    bar_width = shutil.get_terminal_size().columns - 40

    for chunk in response.iter_content(chunk_size=8192):
        data.extend(chunk)
        downloaded += len(chunk)
        if total > 0:
            pct = downloaded / total
            filled = int(bar_width * pct)
            bar = "█" * filled + "░" * (bar_width - filled)
            mb = downloaded / (1024 * 1024)
            total_mb = total / (1024 * 1024)
            sys.stdout.write(f"\r{label}: [{bar}] {mb:.1f}/{total_mb:.1f} MB")
        else:
            mb = downloaded / (1024 * 1024)
            sys.stdout.write(f"\r{label}: {mb:.1f} MB downloaded")
        sys.stdout.flush()

    print()  # newline after progress bar
    return bytes(data)


def fetch_transcript_from_bot(bot_id: str):
    headers = {
        "accept": "application/json",
        "Authorization": API_KEY,
    }

    # Step 1: Get bot info
    print(f"Fetching bot info for Bot ID: {bot_id}...")
    bot_url = f"{BASE_URL}/bot/{bot_id}/"
    bot_response = requests.get(bot_url, headers=headers)
    bot_response.raise_for_status()
    bot_data = bot_response.json()

    # Step 2: Get transcript ID from recordings
    recordings = bot_data.get("recordings", [])
    if not recordings:
        raise ValueError("❌ No recordings found for this bot.")

    transcript_id = None
    video_download_url = None
    for rec in recordings:
        shortcuts = rec.get("media_shortcuts", {})
        transcript_info = shortcuts.get("transcript")
        if transcript_info and "id" in transcript_info:
            transcript_id = transcript_info["id"]
        video_info = shortcuts.get("video_mixed")
        if video_info:
            video_download_url = video_info.get("data", {}).get("download_url")
        if transcript_id:
            break

    if not transcript_id:
        raise ValueError("❌ No transcript found in bot recordings.")

    print(f"✅ Found Transcript ID: {transcript_id}")
    if video_download_url:
        print("✅ Video recording found")
    else:
        print("⚠️ No video recording found for this bot.")

    # Step 3: Check if folder exists before downloading
    folder = os.path.join("data", bot_id)
    if os.path.exists(folder):
        overwrite = input(f"⚠️ Folder '{folder}' already exists. Overwrite? (y/n): ").strip().lower()
        if overwrite != "y":
            print("❌ Cancelled. No files were overwritten.")
            return

    # Step 4: Fetch transcript metadata
    transcript_url = f"{BASE_URL}/transcript/{transcript_id}/"
    transcript_response = requests.get(transcript_url, headers=headers)
    transcript_response.raise_for_status()
    transcript_meta = transcript_response.json()

    download_url = transcript_meta.get("data", {}).get("download_url")
    if not download_url:
        raise ValueError("❌ No download URL found — transcript may not be ready yet.")

    # Step 5: Download transcript and video
    transcript_raw = download_with_progress(download_url, "Transcript")
    transcript_data = json.loads(transcript_raw)

    video_data = None
    if video_download_url:
        video_data = download_with_progress(video_download_url, "Video")

    # Step 6: Save files locally
    os.makedirs(folder, exist_ok=True)
    filepath = os.path.join(folder, "transcript.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(transcript_data, f, ensure_ascii=False, indent=2)
    print(f"✅ Transcript saved to {filepath}")

    if video_data:
        video_path = os.path.join(folder, "recording.mp4")
        with open(video_path, "wb") as f:
            f.write(video_data)
        print(f"✅ Video saved to {video_path}")


if __name__ == "__main__":
    bot_id = input("Enter Bot ID: ").strip()
    fetch_transcript_from_bot(bot_id)