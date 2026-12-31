"""YouTube Data API v3 OAuth2 integration, resumable upload, and stats sync."""
import json
import re
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

_PENDING_AUTH = {}


def packages_available():
    try:
        import googleapiclient.discovery  # noqa: F401
        import google_auth_oauthlib.flow  # noqa: F401
        import google.oauth2.credentials  # noqa: F401
        return True
    except ImportError:
        return False


def client_secret_path(data_dir):
    return Path(data_dir) / "youtube_client_secret.json"


def token_path(data_dir):
    return Path(data_dir) / "youtube_token.json"


def save_client_secret(data_dir, raw_bytes):
    """Validate and save Google OAuth client_secret.json into local data directory."""
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("File JSON tidak valid. Unggah file client_secret.json asli dari Google Cloud Console.") from exc
    if not isinstance(payload, dict):
        raise ValueError("Format client_secret.json tidak sesuai.")
    section = payload.get("installed") or payload.get("web")
    if not isinstance(section, dict) or not section.get("client_id") or not section.get("client_secret"):
        raise ValueError(
            "File JSON tidak berisi OAuth Client ID (installed/web). "
            "Pastikan Anda memilih tipe 'Desktop app' atau 'Web application' di Google Cloud Console."
        )
    target = client_secret_path(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def _load_token_data(data_dir):
    tp = token_path(data_dir)
    if not tp.is_file():
        return None
    try:
        return json.loads(tp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def status(data_dir):
    """Return safe connection status without exposing any secret or token value."""
    pkg_ok = packages_available()
    has_secret = client_secret_path(data_dir).is_file()
    token_data = _load_token_data(data_dir)
    connected = bool(token_data and (token_data.get("token") or token_data.get("refresh_token")))
    return {
        "packages_ok": pkg_ok,
        "has_client_secret": has_secret,
        "connected": connected,
        "channel_title": (token_data or {}).get("channel_title", ""),
        "channel_id": (token_data or {}).get("channel_id", ""),
        "scopes": (token_data or {}).get("scopes", []),
        "error": "",
    }


def _save_token(data_dir, creds, channel_title="", channel_id=""):
    payload = json.loads(creds.to_json())
    payload["channel_title"] = channel_title
    payload["channel_id"] = channel_id
    tp = token_path(data_dir)
    tp.parent.mkdir(parents=True, exist_ok=True)
    tp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _build_credentials(data_dir):
    if not packages_available():
        raise ValueError("Paket Google API belum terpasang. Jalankan Siapkan Studio.cmd.")
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    data = _load_token_data(data_dir)
    if not data:
        raise ValueError("YouTube belum terhubung. Hubungkan akun di menu Pengaturan.")
    channel_title = data.get("channel_title", "")
    channel_id = data.get("channel_id", "")
    creds_json = {k: v for k, v in data.items() if k not in ("channel_title", "channel_id")}
    creds = Credentials.from_authorized_user_info(creds_json, SCOPES)
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(data_dir, creds, channel_title=channel_title, channel_id=channel_id)
        except Exception as exc:
            raise ValueError(
                "Sesi Google Anda berakhir dan gagal diperbarui. Klik 'Hubungkan Akun YouTube' lagi di Pengaturan."
            ) from exc
    if not creds.valid:
        raise ValueError("Sesi YouTube tidak aktif. Hubungkan ulang akun di menu Pengaturan.")
    return creds


def build_service(data_dir):
    from googleapiclient.discovery import build
    creds = _build_credentials(data_dir)
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def build_auth_url(data_dir, redirect_uri):
    """Create a Google OAuth2 authorization URL and store CSRF state + PKCE verifier."""
    if not packages_available():
        raise ValueError("Paket Google API belum terpasang. Jalankan Siapkan Studio.cmd.")
    secret = client_secret_path(data_dir)
    if not secret.is_file():
        raise ValueError("Unggah file client_secret.json terlebih dahulu di menu Pengaturan.")
    from google_auth_oauthlib.flow import Flow

    state = secrets.token_urlsafe(24)
    flow = Flow.from_client_secrets_file(str(secret), scopes=SCOPES, state=state)
    flow.redirect_uri = redirect_uri
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _PENDING_AUTH[state] = {
        "redirect_uri": redirect_uri,
        "code_verifier": getattr(flow, "code_verifier", None),
    }
    return auth_url, state


def finish_auth(data_dir, code, state, redirect_uri=None, service=None):
    """Verify OAuth callback state, exchange code for tokens, and record channel info."""
    if not state or state not in _PENDING_AUTH:
        raise ValueError("Sesi login Google tidak valid atau sudah dipakai. Coba hubungkan ulang.")
    pending = _PENDING_AUTH.pop(state)
    if not code:
        raise ValueError("Kode otorisasi Google tidak diterima.")
    if not packages_available():
        raise ValueError("Paket Google API belum terpasang.")

    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build

    secret = client_secret_path(data_dir)
    flow = Flow.from_client_secrets_file(str(secret), scopes=SCOPES, state=state)
    flow.redirect_uri = redirect_uri or pending["redirect_uri"]
    if pending.get("code_verifier"):
        flow.code_verifier = pending["code_verifier"]
    flow.fetch_token(code=code)
    creds = flow.credentials

    channel_title = ""
    channel_id = ""
    try:
        yt = service or build("youtube", "v3", credentials=creds, cache_discovery=False)
        resp = yt.channels().list(part="snippet", mine=True).execute()
        items = resp.get("items") or []
        if items:
            channel_id = items[0].get("id", "")
            channel_title = items[0].get("snippet", {}).get("title", "")
    except Exception:
        pass

    _save_token(data_dir, creds, channel_title=channel_title, channel_id=channel_id)
    return {"connected": True, "channel_title": channel_title, "channel_id": channel_id}


def disconnect(data_dir):
    tp = token_path(data_dir)
    if tp.exists():
        tp.unlink()
    return True


def extract_video_id(url_or_id):
    """Extract an 11-character YouTube video ID from common URL formats or bare ID."""
    text = str(url_or_id or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
        return text
    try:
        parsed = urlsplit(text)
    except ValueError:
        return ""
    host = (parsed.hostname or "").lower()
    if host.endswith("youtu.be"):
        candidate = parsed.path.strip("/").split("/")[0]
        return candidate if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate) else ""
    if "youtube.com" in host:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("shorts", "embed", "live"):
            candidate = parts[1]
            return candidate if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate) else ""
        qs = parse_qs(parsed.query)
        if qs.get("v"):
            candidate = qs["v"][0]
            return candidate if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate) else ""
    return ""


def _parse_tags(raw_tags):
    if isinstance(raw_tags, list):
        items = [str(x).strip().lstrip("#") for x in raw_tags]
    else:
        items = [x.strip().lstrip("#") for x in str(raw_tags or "").split(",")]
    clean = []
    total_len = 0
    for item in items:
        if not item:
            continue
        item = item[:60]
        if total_len + len(item) + 1 > 450:
            break
        clean.append(item)
        total_len += len(item) + 1
    return clean


def _normalize_publish_at(raw_publish_at):
    import datetime as dt
    val = str(raw_publish_at or "").strip()
    if not val:
        return ""
    parsed = dt.datetime.fromisoformat(val.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        # Assume local system timezone
        local_tz = dt.datetime.now().astimezone().tzinfo
        parsed = parsed.replace(tzinfo=local_tz)
    now_utc = dt.datetime.now(dt.timezone.utc)
    if parsed.astimezone(dt.timezone.utc) <= now_utc + dt.timedelta(minutes=2):
        raise ValueError("Waktu jadwal tayang harus minimal beberapa menit ke depan.")
    return parsed.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def upload_video(
    data_dir,
    video_path,
    metadata,
    cover_path=None,
    srt_path=None,
    progress_cb=None,
    service=None,
):
    """Upload MP4 video to YouTube with resumable upload, optional thumbnail & captions."""
    vpath = Path(video_path)
    if not vpath.is_file():
        raise ValueError("File video MP4 tidak ditemukan. Render video terlebih dahulu.")

    title = str(metadata.get("title") or "Sin Studio 21 Short").strip()[:100]
    description = str(metadata.get("description") or "").strip()
    hashtags = str(metadata.get("hashtags") or "").strip()
    if hashtags and hashtags not in description:
        description = (description + "\n\n" + hashtags).strip()
    description = description[:5000]
    tags = _parse_tags(metadata.get("tags"))
    category_id = str(metadata.get("category_id") or "28")

    privacy = str(metadata.get("privacy") or "private").strip().lower()
    publish_at = ""
    if privacy == "scheduled":
        publish_at = _normalize_publish_at(metadata.get("publish_at"))
        if not publish_at:
            raise ValueError("Isi tanggal dan jam tayang untuk mode Terjadwal.")
        privacy_status = "private"
    elif privacy in ("private", "unlisted", "public"):
        privacy_status = privacy
    else:
        raise ValueError("Visibilitas harus Privat, Tidak publik, Publik, atau Terjadwal.")

    yt = service or build_service(data_dir)
    if progress_cb:
        progress_cb(10, "Menyiapkan unggahan ke YouTube…")

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "id",
            "defaultAudioLanguage": "id",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }
    if publish_at:
        body["status"]["publishAt"] = publish_at

    if service is None:
        from googleapiclient.http import MediaFileUpload
        media_body = MediaFileUpload(str(vpath), mimetype="video/mp4", resumable=True, chunksize=1024 * 1024)
    else:
        media_body = str(vpath)

    request = yt.videos().insert(part="snippet,status", body=body, media_body=media_body)
    response = None
    while response is None:
        chunk_status, response = request.next_chunk()
        if chunk_status and progress_cb:
            pct = 15 + int(chunk_status.progress() * 65)
            progress_cb(min(80, pct), f"Mengunggah video ke YouTube ({int(chunk_status.progress() * 100)}%)…")

    video_id = response.get("id", "")
    if not video_id:
        raise ValueError("YouTube tidak mengembalikan ID video. Periksa YouTube Studio.")

    warnings = []
    if cover_path and Path(cover_path).is_file() and metadata.get("upload_cover", True):
        if progress_cb:
            progress_cb(84, "Mengunggah gambar cover…")
        try:
            thumb_media = str(cover_path)
            if service is None:
                from googleapiclient.http import MediaFileUpload
                thumb_media = MediaFileUpload(str(cover_path), mimetype="image/png", resumable=False)
            yt.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
        except Exception as exc:
            warnings.append(f"Cover belum terpasang otomatis ({exc}). Anda bisa memasangnya di YouTube Studio.")

    if srt_path and Path(srt_path).is_file() and metadata.get("upload_captions", True):
        if progress_cb:
            progress_cb(92, "Mengunggah takarir SRT…")
        try:
            cap_media = str(srt_path)
            if service is None:
                from googleapiclient.http import MediaFileUpload
                cap_media = MediaFileUpload(str(srt_path), mimetype="application/octet-stream", resumable=False)
            yt.captions().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "language": "id",
                        "name": "Bahasa Indonesia",
                        "isDraft": False,
                    }
                },
                media_body=cap_media,
            ).execute()
        except Exception as exc:
            warnings.append(f"Takarir SRT belum terpasang otomatis ({exc}). Takarir sudah tertanam di video.")

    if progress_cb:
        progress_cb(100, "Video selesai diunggah ke YouTube.")

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/shorts/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "privacy": "scheduled" if publish_at else privacy_status,
        "publish_at": publish_at,
        "warnings": warnings,
    }


def fetch_video_stats(data_dir, url_or_id, service=None):
    """Fetch views, likes, comments, and privacy status for one YouTube video."""
    video_id = extract_video_id(url_or_id)
    if not video_id:
        raise ValueError("URL YouTube tidak dikenali. Gunakan tautan youtube.com/shorts/..., watch?v=..., atau youtu.be/...")
    yt = service or build_service(data_dir)
    resp = yt.videos().list(part="statistics,status,snippet", id=video_id).execute()
    items = resp.get("items") or []
    if not items:
        raise ValueError("Video tidak ditemukan di YouTube (mungkin dihapus atau berbeda akun).")
    item = items[0]
    stats = item.get("statistics") or {}
    return {
        "video_id": video_id,
        "title": (item.get("snippet") or {}).get("title", ""),
        "privacy_status": (item.get("status") or {}).get("privacyStatus", ""),
        "views": int(stats["viewCount"]) if "viewCount" in stats else None,
        "likes": int(stats["likeCount"]) if "likeCount" in stats else None,
        "comments": int(stats["commentCount"]) if "commentCount" in stats else None,
    }
