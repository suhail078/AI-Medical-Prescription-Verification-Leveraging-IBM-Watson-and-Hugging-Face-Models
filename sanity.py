import logging
from typing import List, Dict, Any, Optional
from .kb import check_dose_within_range, check_contraindications, compute_overall_efficacy
from .routing import route_to_doctors

logger = logging.getLogger(__name__)

def verify_structural_and_clinical(ocr_text: str, normalized_meds: List[Dict[str, Any]], user_location: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    issues = []
    critical = False

    for med in normalized_meds:
        drug = med.get("drug", "(unknown)")
        strength = med.get("strength")
        freq = med.get("frequency")
        ok, msg = check_dose_within_range(drug, strength, freq)
        if not ok:
            issues.append(f"{drug}: dose-check -> {msg}")
            if msg in ("out-of-range-strength", "unit-mismatch", "unknown-strength"):
                critical = True

    contra_issues = check_contraindications(normalized_meds)
    if contra_issues:
        issues.extend(contra_issues)
        critical = True

    efficacy = compute_overall_efficacy(normalized_meds)

    if critical:
        verdict = "FAIL"
    elif efficacy < 0.8:
        verdict = "WARN"
    else:
        verdict = "PASS"

    referral = None
    if efficacy <= 0.8 or critical:
        reason = "efficacy-low" if efficacy <= 0.8 else "critical-issues"
        referral = route_to_doctors({"medicines": normalized_meds, "ocr": ocr_text}, user_location=user_location, reason=reason)

    return {
        "verdict": verdict,
        "issues": issues,
        "normalized": normalized_meds,
        "efficacy": efficacy,
        "referral": referral
    }

# simple Pydantic-like schema for tests
def VerificationResultSchema():
    return {}
