import os
import logging
import requests

logger = logging.getLogger(__name__)

TELEMED_API_URL = os.getenv("TELEMED_API_URL")
TELEMED_API_KEY = os.getenv("TELEMED_API_KEY")

def find_nearby_doctors_stub(user_location=None, specialty='general', radius_km=15):
    return [
        {"name": "Dr. A. Sharma", "specialty": specialty, "consultation_url": "https://telemed.example.com/consult/sha1", "distance_km": 2.3},
        {"name": "Dr. R. Gupta", "specialty": specialty, "consultation_url": "https://telemed.example.com/consult/sha2", "distance_km": 4.1},
    ]

def route_to_doctors(prescription, user_location=None, reason=""):
    payload = {"prescription": prescription, "reason": reason, "location": user_location}
    if TELEMED_API_URL and TELEMED_API_KEY:
        try:
            headers = {"Authorization": f"Bearer {TELEMED_API_KEY}", "Content-Type": "application/json"}
            resp = requests.post(TELEMED_API_URL, json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            return {"source": "telemed_api", "data": resp.json()}
        except Exception as e:
            logger.exception("Telemed API failed, using stub: %s", e)
            return {"source": "stub", "data": find_nearby_doctors_stub(user_location)}
    return {"source": "stub", "data": find_nearby_doctors_stub(user_location)}
