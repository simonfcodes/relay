import hashlib
import hmac


def sign_payload(secret: str, timestamp: str, raw_body: bytes) -> str:
    """Compute hex HMAC-SHA256 signature over '<timestamp>.<raw_body>'."""
    message = f"{timestamp}.".encode() + raw_body
    return hmac.new(
        secret.encode(),
        message,
        hashlib.sha256,
    ).hexdigest()

def verify_signature(
        secret: str,
        timestamp: str,
        raw_body: bytes,
        provided_signature: str
) -> bool:
    expected = sign_payload(secret, timestamp, raw_body)
    return hmac.compare_digest(expected, provided_signature)