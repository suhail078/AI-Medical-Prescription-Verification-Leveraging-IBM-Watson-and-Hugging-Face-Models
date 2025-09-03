import re
from typing import List, Dict, Any, Tuple
from pydantic import BaseModel

class NERSpan(BaseModel):
    text: str
    label: str
    start: int = None
    end: int = None

class MedicineItem(BaseModel):
    drug: str
    strength: str = None
    dosage: str = None
    frequency: str = None
    duration: str = None
    form: str = None

LABEL_MAP = {"B-DRUG":"DRUG","I-DRUG":"DRUG"}

def _norm_label(raw: str) -> str:
    up = (raw or "").upper()
    return LABEL_MAP.get(up, up)

def spans_to_items(entities: List[Dict[str, Any]], text: str) -> Tuple[List[NERSpan], List[MedicineItem]]:
    spans = []
    for e in entities:
        label = _norm_label(e.get("entity_group", e.get("entity", "")))
        word = (e.get("word", e.get("text", "")) or "").strip()
        if not word or label not in {"DRUG","STRENGTH","FREQUENCY","DURATION","DOSAGE","FORM"}:
            continue
        spans.append(NERSpan(text=word, label=label, start=e.get("start"), end=e.get("end")))

    items = []
    current = None
    for s in spans:
        if s.label == "DRUG":
            if current:
                items.append(current)
            current = MedicineItem(drug=s.text)
        else:
            if not current:
                if items:
                    current = items[-1]
                else:
                    current = MedicineItem(drug="(Unknown)")
            if s.label == "STRENGTH" and not current.strength:
                current.strength = s.text
            elif s.label == "DOSAGE" and not current.dosage:
                current.dosage = s.text
            elif s.label == "FREQUENCY" and not current.frequency:
                current.frequency = s.text
            elif s.label == "DURATION" and not current.duration:
                current.duration = s.text
            elif s.label == "FORM" and not current.form:
                current.form = s.text
    if current:
        items.append(current)

    # merge by drug name
    merged = {}
    for it in items:
        key = it.drug.lower()
        if key in merged:
            base = merged[key]
            base.strength = base.strength or it.strength
            base.dosage = base.dosage or it.dosage
            base.frequency = base.frequency or it.frequency
            base.duration = base.duration or it.duration
            base.form = base.form or it.form
        else:
            merged[key] = it
    result = [r for r in merged.values() if r.drug != "(Unknown)" or any([r.strength,r.dosage,r.frequency,r.duration,r.form])]
    return spans, result
