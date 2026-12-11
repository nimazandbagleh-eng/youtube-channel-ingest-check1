import json
import subprocess


DEFAULT_CHANNEL_URL = "https://www.youtube.com/@ecoiran"


def run_yt_dlp_json(target_url: str, flat_playlist: bool = False, timeout: int = 40) -> list[dict]:
    cmd = ["yt-dlp", "--skip-download", "--no-warnings", "-J"]
    if flat_playlist:
        cmd.append("--flat-playlist")
    cmd.append(target_url)

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0 or not proc.stdout.strip():
        err = proc.stderr.strip()[:250] if proc.stderr else "yt-dlp failed"
        raise RuntimeError(f"yt-dlp error: {err}")

    data = json.loads(proc.stdout)
    if isinstance(data, dict) and "entries" in data:
        return [e for e in (data.get("entries") or []) if isinstance(e, dict)]
    if isinstance(data, dict):
        return [data]
    return []


def get_recent_videos(channel_url: str, limit: int = 5) -> list[dict]:
    videos_tab = channel_url.rstrip("/") + "/videos"
    entries = run_yt_dlp_json(videos_tab, flat_playlist=True, timeout=45)

    results = []
    for item in entries[:limit]:
        vid = item.get("id")
        url = item.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else None)
        if not url:
            continue
        results.append(
            {
                "video_id": vid,
                "url": url,
                "title": item.get("title"),
                "duration_sec": item.get("duration"),
            }
        )
    return results


def inspect_video(video_url: str) -> dict:
    try:
        items = run_yt_dlp_json(video_url, flat_playlist=False, timeout=35)
        if not items:
            return {
                "stream_reachable": False,
                "has_manual_captions": False,
                "has_auto_captions": False,
                "has_any_captions": False,
                "caption_languages": [],
                "ext": None,
                "error": "No video metadata returned",
            }

        info = items[0]
        manual_subs = info.get("subtitles") or {}
        auto_subs = info.get("automatic_captions") or {}
        langs = sorted(set(manual_subs.keys()) | set(auto_subs.keys()))

        return {
            "stream_reachable": True,
            "title": info.get("title"),
            "upload_date": info.get("upload_date"),
            "duration_sec": info.get("duration"),
            "ext": info.get("ext"),
            "has_manual_captions": len(manual_subs) > 0,
            "has_auto_captions": len(auto_subs) > 0,
            "has_any_captions": len(langs) > 0,
            "caption_languages": langs,
            "error": None,
        }
    except Exception as exc:
        return {
            "stream_reachable": False,
            "has_manual_captions": False,
            "has_auto_captions": False,
            "has_any_captions": False,
            "caption_languages": [],
            "ext": None,
            "error": str(exc)[:250],
        }


def run_channel_audit(
    channel_url: str = DEFAULT_CHANNEL_URL,
    sample_size: int = 5,
) -> dict:
    videos = get_recent_videos(channel_url, limit=sample_size)
    records = []

    for v in videos:
        details = inspect_video(v["url"])
        merged = {**v, **details}
        records.append(merged)

    return {
        "channel_url": channel_url,
        "sampled_count": len(records),
        "videos_with_captions": sum(1 for r in records if r.get("has_any_captions")),
        "streams_reachable": sum(1 for r in records if r.get("stream_reachable")),
        "items": records,
    }


if __name__ == "__main__":
    report = run_channel_audit(channel_url=DEFAULT_CHANNEL_URL, sample_size=5)
    print(json.dumps(report, ensure_ascii=False, indent=2))
