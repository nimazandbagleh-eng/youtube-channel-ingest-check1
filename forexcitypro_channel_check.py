import importlib
import json
import subprocess
import sys


DEFAULT_CHANNEL_URL = "https://www.youtube.com/@Forexcitypro"


def ensure_yt_dlp():
    try:
        return importlib.import_module("yt_dlp")
    except ModuleNotFoundError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp"])
        importlib.invalidate_caches()
        return importlib.import_module("yt_dlp")


def format_date(raw_date: str | None) -> str | None:
    if raw_date and len(raw_date) == 8 and raw_date.isdigit():
        return f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
    return raw_date


def extract_info_safe(
    yt_dlp,
    target_url: str,
    extract_flat: bool = False,
    skip_download: bool = True,
) -> list[dict]:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": skip_download,
        "extract_flat": extract_flat,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target_url, download=not skip_download)

    if not info:
        return []
    if isinstance(info, dict) and "entries" in info:
        entries = info.get("entries") or []
        return [e for e in entries if isinstance(e, dict)]
    if isinstance(info, dict):
        return [info]
    return []


def get_recent_videos(yt_dlp, channel_url: str, limit: int = 5) -> list[dict]:
    videos_tab = channel_url.rstrip("/") + "/videos"
    entries = extract_info_safe(yt_dlp, videos_tab, extract_flat=True, skip_download=True)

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
            }
        )
    return results


def inspect_video(yt_dlp, video_url: str, download_media: bool = False) -> dict:
    try:
        items = extract_info_safe(
            yt_dlp,
            video_url,
            extract_flat=False,
            skip_download=not download_media,
        )
        if not items:
            return {
                "stream_reachable": False,
                "direct_download_possible": False,
                "transcript_track_available": False,
                "has_manual_captions": False,
                "has_auto_captions": False,
                "has_persian_caption": False,
                "has_english_caption": False,
                "publish_date": None,
                "error": "No video metadata returned",
            }

        info = items[0]
        manual_subs = info.get("subtitles") or {}
        auto_subs = info.get("automatic_captions") or {}
        langs = set(manual_subs.keys()) | set(auto_subs.keys())

        return {
            "stream_reachable": True,
            "direct_download_possible": True,
            "transcript_track_available": len(langs) > 0,
            "has_manual_captions": len(manual_subs) > 0,
            "has_auto_captions": len(auto_subs) > 0,
            "has_persian_caption": ("fa" in langs) or ("fa-orig" in langs),
            "has_english_caption": ("en" in langs) or ("en-orig" in langs),
            "publish_date": format_date(info.get("upload_date")),
            "error": None,
        }
    except Exception as exc:
        return {
            "stream_reachable": False,
            "direct_download_possible": False,
            "transcript_track_available": False,
            "has_manual_captions": False,
            "has_auto_captions": False,
            "has_persian_caption": False,
            "has_english_caption": False,
            "publish_date": None,
            "error": str(exc)[:250],
        }


def run_channel_audit(
    channel_url: str = DEFAULT_CHANNEL_URL,
    sample_size: int = 5,
    download_media: bool = False,
) -> dict:
    yt_dlp = ensure_yt_dlp()
    videos = get_recent_videos(yt_dlp, channel_url, limit=sample_size)
    records = []

    for v in videos:
        details = inspect_video(yt_dlp, v["url"], download_media=download_media)
        records.append({**v, **details})

    publish_dates = [r["publish_date"] for r in records if r.get("publish_date")]

    return {
        "channel_url": channel_url,
        "uses_youtube_data_api_key": False,
        "ready_for_custom_http_api_wrapper": True,
        "direct_download_possible_for_all": all(r.get("direct_download_possible") for r in records) if records else False,
        "downloaded_files_in_this_run": download_media,
        "transcript_track_possible_for_all": all(r.get("transcript_track_available") for r in records) if records else False,
        "publish_dates": publish_dates,
        "items": records,
    }


if __name__ == "__main__":
    report = run_channel_audit(channel_url=DEFAULT_CHANNEL_URL, sample_size=5, download_media=False)
    print(json.dumps(report, ensure_ascii=False, indent=2))
