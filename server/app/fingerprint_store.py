import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
FINGERPRINTS_FILE = os.path.join(DATA_DIR, "fingerprints.json")

DEFAULT_FINGERPRINTS = {
    "fp_admin": {
        "id": "fp_admin",
        "name": "Admin (Primary)",
        "role": "Administrator",
        "finger": "Right Thumb",
        "enrolled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "auth_mode": "biometric",
        "print_hash": "TEMPLATE_ADMIN_DEFAULT"
    },
    "fp_alice": {
        "id": "fp_alice",
        "name": "Alice Smith",
        "role": "Supervisor",
        "finger": "Right Index",
        "enrolled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "auth_mode": "biometric",
        "print_hash": "TEMPLATE_ALICE_DEFAULT"
    }
}

class FingerprintStore:
    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(FINGERPRINTS_FILE):
            self.save_all(DEFAULT_FINGERPRINTS)

    def get_all(self) -> Dict[str, Dict[str, Any]]:
        self._ensure_file()
        try:
            with open(FINGERPRINTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[FingerprintStore] Error loading {FINGERPRINTS_FILE}: {e}")
            return dict(DEFAULT_FINGERPRINTS)

    def save_all(self, data: Dict[str, Dict[str, Any]]):
        try:
            with open(FINGERPRINTS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[FingerprintStore] Error saving {FINGERPRINTS_FILE}: {e}")

    def register(self, name: str, role: str = "Member", finger: str = "Right Index", auth_mode: str = "biometric", credential_id: str = None) -> Dict[str, Any]:
        prints = self.get_all()
        # Generate clean human-readable and unique ID
        clean_name = "".join(c for c in name.lower() if c.isalnum())[:8] or "user"
        short_id = f"fp_{clean_name}_{uuid.uuid4().hex[:4]}"

        new_entry = {
            "id": short_id,
            "name": name.strip(),
            "role": role.strip(),
            "finger": finger.strip(),
            "enrolled_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "auth_mode": auth_mode,
            "credential_id": credential_id or f"BIO_{uuid.uuid4().hex[:16].upper()}",
            "print_hash": f"BIO_{uuid.uuid4().hex[:12].upper()}"
        }

        prints[short_id] = new_entry
        self.save_all(prints)
        return new_entry

    def find_by_credential_id(self, cred_id: str) -> Optional[Dict[str, Any]]:
        if not cred_id:
            return None
        prints = self.get_all()
        for p in prints.values():
            if p.get("credential_id") == cred_id or p.get("id") == cred_id:
                return p
        return None

    def find_by_id(self, fp_id: str) -> Optional[Dict[str, Any]]:
        if not fp_id:
            return None
        prints = self.get_all()
        # Direct lookup by ID
        if fp_id in prints:
            return prints[fp_id]
        # Lookup by credential_id
        for p in prints.values():
            if p.get("credential_id") == fp_id:
                return p
        return None

    def delete(self, fp_id: str) -> bool:
        prints = self.get_all()
        if fp_id in prints:
            del prints[fp_id]
            self.save_all(prints)
            return True
        return False

fingerprint_store = FingerprintStore()

