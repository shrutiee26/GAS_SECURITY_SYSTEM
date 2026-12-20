import os
from pydantic import BaseModel

class Settings(BaseModel):
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEFAULT_PIN: str = "1234"
    UNLOCK_DURATION_SECONDS: float = 2.0
    
    # Pre-registered authorized fingerprint users
    AUTHORIZED_FINGERPRINTS: dict = {
        "fp_01": {"name": "Admin (Primary)", "role": "Administrator", "finger_index": 1},
        "fp_02": {"name": "Alice Smith", "role": "Supervisor", "finger_index": 2},
        "fp_03": {"name": "Security Team", "role": "Security Officer", "finger_index": 3},
    }

settings = Settings()

