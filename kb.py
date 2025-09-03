from typing import Dict, Tuple, Optional, List
import logging
import re

logger = logging.getLogger(__name__)

KB: Dict[str, Dict] = {
    "atorvastatin": {
        "typical_strengths": [(10, 80)], "unit": "mg", "typical_frequency": 1,
        "baseline_efficacy": 0.82, "contraindications": ["clarithromycin", "erythromycin", "macrolide"]
    },
    "clarithromycin": {
        "typical_strengths": [(250, 500)], "unit": "mg", "typical_frequency": 2,
        "baseline_efficacy": 0.75, "contraindications": ["atorvastatin", "simvastatin"]
    },
    "amoxicillin": {
        "typical_strengths": [(250, 1000)], "unit": "mg", "typical_frequency": 3,
        "baseline_efficacy": 0.88, "contraindications": []
    },
    "ibuprofen": {
        "typical_strengths": [(200, 800)], "unit": "mg", "typical_frequency": 3,
        "baseline_efficacy": 0.78, "contraindications": []
    },
    "paracetamol": {
        "typical_strengths": [(325, 1000)], "unit": "mg", "typical_frequency": 4,
        "baseline_efficacy": 0.80, "contraindications": []
    },
}

CLASS_INTERACTIONS: List[Tuple[str, str, str]] = [
    ("clarithromycin", "atorvastatin", "macrolide may increase statin levels -> increased myopathy risk"),
    ("erythromycin", "simvastatin", "macrolide increases statin exposure"),
    ("warfarin", "ciprofloxacin", "antibiotics can increase bleeding risk"),
]

MG_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?)(?:/day)?", re.IGNORECASE)

def lookup_drug(drug_name: str):
    return KB.get((drug_name or "").lower())

def parse_strength_text(str_text: str):
    if not str_text:
        return None
    m = MG_PATTERN.search(str_text)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    return val, unit

def check_dose_within_range(drug_name: str, strength_text: str, frequency_text: str):
    kb = lookup_drug(drug_name)
    if not kb:
        return False, "unknown-drug"
    parsed = parse_strength_text(strength_text or "")
    if not parsed:
        return False, "unknown-strength"
    val, unit = parsed
    expected_unit = kb.get("unit", "mg")
    if unit != expected_unit:
        if unit == "g" and expected_unit == "mg":
            val = val * 1000
        else:
            return False, f"unit-mismatch (expected {expected_unit})"
    for lo, hi in kb.get("typical_strengths", []):
        if lo <= val <= hi:
            m = re.search(r"(\d+)", str(frequency_text) or "")
            freq_parsed = int(m.group(1)) if m else None
            expected_freq = kb.get("typical_frequency")
            if freq_parsed is None or expected_freq is None:
                return True, "ok"
            if abs(freq_parsed - expected_freq) <= 1:
                return True, "ok"
            else:
                return False, f"unusual-frequency (expected ~{expected_freq}/day)"
    return False, "out-of-range-strength"
