from app.signing import sign_payload, verify_signature

test_secret = "this-test-secret"

def test_valid_signature_passes() -> None:
    raw_body = b'{"event_id": "123", "status": "in_progress"}'
    sig = sign_payload(test_secret, "1735544000", raw_body)
    assert verify_signature(test_secret, "1735544000", raw_body, sig) is True


def test_tampered_body_fails() -> None:
    sig = sign_payload(
        test_secret,
        "1735544000",
        b'{"event_id": "123", "status": "in_progress"}'
    )
    tampered_body = b'{"event_id": "123", "status": "completed"}'
    assert verify_signature(test_secret, "1735544000", tampered_body, sig) is False


def test_wrong_secret_fails() -> None:
    raw_body = b'{"event_id": "123", "status": "in_progress"}'
    sig = sign_payload(test_secret, "1735544000", raw_body)
    assert verify_signature("wrong-secret", "1735544000", raw_body, sig) is False


def test_changed_timestamp_fails() -> None:
    raw_body = b'{"event_id": "123", "status": "in_progress"}'
    sig = sign_payload(test_secret, "1735544000", raw_body)
    assert verify_signature(test_secret, "1735544001", raw_body, sig) is False