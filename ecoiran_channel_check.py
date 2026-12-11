import json
import os
import subprocess
from googleapiclient.discovery import build


DEFAULT_CHANNEL_URL = "http://www.youtube.com/channel/UCPFskIzFclgXhmLWbwSL5uA"


def get_client(api_key: str):
    return build("youtube", "v3", developerKey=api_key)


def get_uploads_playlist(yt, channel_id: str) -> tuple[str | None, str | None]:
    res = yt.channels().list(part="snippet,contentDetails", id=channel_id).execute()
    items = res.get("items", [])
    if not items:
        return None, None
    title = items[0]["snippet"]["title"]
    uploads_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    return title, uploads_id


def get_recent_videos(yt, playlist_id: str, limit: int = 10) -> list[dict]:
    res = (
        yt.playlistItems()
        .list(part="snippet,contentDetails", playlistId=playlist_id, maxResults=limit)
        .execute()
    )
    videos = []
    for item in res.get("items", []):
        vid = item["contentDetails"]["videoId"]
        videos.append(
            {
                "video_id": vid,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "title": item["snippet"]["title"],
                "published_at": item["snippet"]["publishedAt"],
            }
        )
    return videos


def has_caption_tracks(yt, video_id: str) -> bool:
    res = yt.captions().list(part="snippet", videoId=video_id).execute()
    return len(res.get("items", [])) > 0


def check_media_stream(video_url: str) -> dict:
    # Check technical stream accessibility without downloading media
    try:
        proc = subprocess.run(
            ["yt-dlp", "--skip-download", "--no-warnings", "-J", video_url],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout)
            return {
                "stream_reachable": True,
                "duration_sec": data.get("duration"),
                "ext": data.get("ext"),
                "error": None,
            }
        return {
            "stream_reachable": False,
            "duration_sec": None,
            "ext": None,
            "error": proc.stderr.strip()[:200],
        }
    except Exception as exc:
        return {
            "stream_reachable": False,
            "duration_sec": None,
            "ext": None,
            "error": str(exc),
        }


def run_channel_audit(
    channel_id: str = "UCPFskIzFclgXhmLWbwSL5uA",
    channel_url: str = DEFAULT_CHANNEL_URL,
    sample_size: int = 5,
    api_key: str | None = None,
) -> dict:
    key = api_key or os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("Missing YOUTUBE_API_KEY environment variable")

    yt = get_client(key)
    title, uploads_id = get_uploads_playlist(yt, channel_id)
    videos = get_recent_videos(yt, uploads_id, limit=sample_size) if uploads_id else []

    records = []
    for v in videos:
        captions_found = has_caption_tracks(yt, v["video_id"])
        stream_info = check_media_stream(v["url"])
        records.append(
            {
                **v,
                "has_captions": captions_found,
                **stream_info,
            }
        )

    return {
        "channel_name": title or "اکوایران - ECOIRAN",
        "channel_id": channel_id,
        "channel_url": channel_url,
        "sampled_count": len(records),
        "videos_with_captions": sum(1 for r in records if r["has_captions"]),
        "streams_reachable": sum(1 for r in records if r["stream_reachable"]),
        "items": records,
    }


if __name__ == "__main__":
    report = run_channel_audit(sample_size=5)
    print(json.dumps(report, ensure_ascii=False, indent=2))
