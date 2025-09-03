import os
import logging
import requests
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
HF_BASE = "https://api-inference.huggingface.co/models"
HF_OCR_MODEL = os.getenv("HF_OCR_MODEL", "microsoft/trocr-large-handwritten")
HF_CLINICAL_NER_MODEL = os.getenv("HF_CLINICAL_NER_MODEL", "Posos/ClinicalNER")

class HFError(RuntimeError):
    pass

def _headers(json=True):
    if not HUGGINGFACE_API_KEY:
        raise HFError("HUGGINGFACE_API_KEY not configured")
    h = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"}
    if json:
        h["Content-Type"] = "application/json"
    return h

def run_ocr(image_bytes: bytes, timeout: int = 45) -> str:
    url = f"{HF_BASE}/{HF_OCR_MODEL}"
    headers = _headers(json=False)
    try:
        resp = requests.post(url, headers=headers, data=image_bytes, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list) and data and "generated_text" in data[0]:
            return data[0]["generated_text"].strip()
        if isinstance(data, dict) and "generated_text" in data:
            return str(data["generated_text"]).strip()
        raise HFError(f"Unexpected OCR response: {data}")
    except requests.RequestException as e:
        raise HFError(f"OCR request failed: {e}") from e

def run_clinical_ner(text: str, timeout: int = 45) -> List[Dict[str, Any]]:
    url = f"{HF_BASE}/{HF_CLINICAL_NER_MODEL}"
    headers = _headers(json=True)
    payload = {"inputs": text, "options": {"wait_for_model": True, "use_cache": True}}
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "entities" in data:
            return data["entities"]
        return []
    except requests.RequestException as e:
        raise HFError(f"NER request failed: {e}") from e
