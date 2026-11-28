"""macOS Vision 的文字识别（可选依赖 pyobjc-framework-Vision）。"""

from __future__ import annotations

import os
from typing import List, Optional

DEFAULT_LANGUAGES = ("zh-Hans", "zh-Hant", "en-US")


class OcrError(RuntimeError):
    """OCR 不可用或识别失败。"""


def available() -> bool:
    try:
        import Vision  # noqa: F401
        import Foundation  # noqa: F401
    except Exception:
        return False
    return True


def extract_text(path: str, languages: Optional[List[str]] = None) -> Optional[str]:
    """识别图片里的文字；OCR 不可用时返回 None。"""
    if os.environ.get("SHOTFIND_FAKE_OCR") is not None:
        return os.environ["SHOTFIND_FAKE_OCR"] or None
    if not available():
        return None
    try:
        import Foundation
        import Vision
    except Exception:
        return None
    url = Foundation.NSURL.fileURLWithPath_(os.path.abspath(path))
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(0)  # accurate
    request.setRecognitionLanguages_(list(languages or DEFAULT_LANGUAGES))
    request.setUsesLanguageCorrection_(True)
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise OcrError("识别失败：%s" % (error,))
    lines: List[str] = []
    for observation in request.results() or []:
        candidates = observation.topCandidates_(1)
        if candidates and len(candidates) > 0:
            lines.append(str(candidates[0].string()))
    return "\n".join(lines)
