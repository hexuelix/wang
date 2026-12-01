"""文件存储。目前存本地磁盘，后续可替换为 OSS/COS，只需保持 save() 返回可访问 URL。"""
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException, UploadFile

from ..config import settings

ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


async def save(file: UploadFile, folder: str) -> str:
    ext = Path(file.filename or "").suffix.lower() or ".png"
    if ext not in ALLOWED:
        raise HTTPException(400, "仅支持图片文件")
    data = await file.read()
    if len(data) > settings.UPLOAD_MAX_MB * 1024 * 1024:
        raise HTTPException(400, f"图片不能超过 {settings.UPLOAD_MAX_MB}MB")
    rel = Path(folder) / datetime.now().strftime("%Y%m") / f"{uuid.uuid4().hex}{ext}"
    target = Path(settings.UPLOAD_DIR) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return f"{settings.PUBLIC_BASE_URL}/uploads/{rel.as_posix()}"
