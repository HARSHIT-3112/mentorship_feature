# app/utils/common.py
import uuid

def generate_uuid() -> str:
    """Generate a unique UUID string."""
    return str(uuid.uuid4())
