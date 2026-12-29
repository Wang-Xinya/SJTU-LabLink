import os
import re
import subprocess
import sys
from pathlib import Path

from django.core.exceptions import ValidationError

from .models import ApplicationPDF

MAX_PDF_BYTES = 2 * 1024 * 1024


def saved_pdf(app):
    if not app:
        return None
    return ApplicationPDF.objects.filter(answer__application=app).select_related("answer").defer("content").first()


def validate_upload(upload):
    if upload.size > MAX_PDF_BYTES:
        raise ValidationError("PDF 不能超过 2 MiB。")
    if Path(upload.name).suffix.lower() != ".pdf" or upload.content_type not in (
        "application/pdf", "application/octet-stream",
    ):
        raise ValidationError("仅支持 PDF 文件。")
    data = upload.read(MAX_PDF_BYTES + 1)
    if (len(data) > MAX_PDF_BYTES or not re.match(rb"%PDF-(1\.[0-7]|2\.0)\s", data)
            or not data.rstrip().endswith(b"%%EOF")):
        raise ValidationError("文件不是有效的 PDF。")
    # Parse outside the application transaction, with a short-lived interpreter.
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("pdf_check.py"))],
            input=data, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={key: os.environ[key] for key in ("SYSTEMROOT", "TEMP", "TMP") if key in os.environ},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ValidationError("附件检查未完成，请稍后重试。") from exc
    if result.returncode:
        raise ValidationError("请上传 1 至 10 页、未加密且不含脚本或嵌入文件的 PDF。")
    return data
