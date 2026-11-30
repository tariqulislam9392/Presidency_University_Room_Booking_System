
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from google.genai import errors
import pytest
from pydantic import ValidationError

from app.models.user import User
from app.models.room import Room
from app.core.config import Settings
from app.core.security import hash_password, create_access_token
from app.core.limiter import limiter
from app.models.booking import Booking
from app.schemas.chatbot import ChatRequest


def test_chatbot_settings_leave_gemini_key_optional():
    settings = Settings(
        _env_file=None,
        DATABASE_URL="sqlite://",
        SECRET_KEY="test-secret",
        SUPABASE_URL="https://example.test",
        SUPABASE_SERVICE_ROLE_KEY="test-service-key",
    )

    assert settings.GEMINI_API_KEY is None
    assert settings.GEMINI_MODEL == "gemini-3.5-flash-lite"


def test_gemini_settings_can_be_configured_from_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "environment-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "environment-test-model")
    settings = Settings(
        _env_file=None,
        DATABASE_URL="sqlite://",
        SECRET_KEY="test-secret",
        SUPABASE_URL="https://example.test",
        SUPABASE_SERVICE_ROLE_KEY="test-service-key",
    )

    assert settings.GEMINI_API_KEY == "environment-test-key"
    assert settings.GEMINI_MODEL == "environment-test-model"


def test_chat_request_accepts_maximum_valid_message_and_history():
    request = ChatRequest(
        message="x" * 1000,
        history=[
            {"role": "user", "content": " question "},
            {"role": "assistant", "content": " answer "},
        ]
        * 4,
    )

    assert len(request.message) == 1000
    assert len(request.history) == 8
    assert request.history[0].content == "question"


@pytest.mark.parametrize(
    "payload",
    [
        {"message": " "},
        {"message": "x" * 1001},
        {"message": "valid", "history": [{"role": "system", "content": "no"}]},
        {
            "message": "valid",
            "history": [{"role": "user", "content": "x" * 1001}],
        },
        {
            "message": "valid",
            "history": [{"role": "assistant", "content": " \t "}],
        },
        {
            "message": "valid",
            "history": [
                {"role": "user", "content": "question"},
                {"role": "assistant", "content": "answer"},
            ]
            * 5,
        },
    ],
)
def test_chat_request_rejects_invalid_message_or_history(payload):
    with pytest.raises(ValidationError):
        ChatRequest.model_validate(payload)


def test_cors_preflight_allows_configured_frontend_origins(client):
    allowed_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://presidency-university-room-booking.vercel.app",
    ]

    for origin in allowed_origins:
        response = client.options(
            "/auth/register",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["access-control-allow-credentials"] == "true"


def create_test_user(db, email="user@example.com", role="user"):
    user = User(
        full_name="Test User",
        email=email,
        hashed_password=hash_password("TestPass123!"),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_auth_headers(user):
    token = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}


def test_user_registration(client):
    response = client.post(
        "/auth/register",
        json={
            "full_name": "Test User",
            "email": "newuser@example.com",
            "password": "TestPass123!",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "newuser@example.com"
    assert response.json()["role"] == "user"


def test_user_login(client, db):
    create_test_user(db)

    response = client.post(
        "/auth/login",
        data={
            "username": "user@example.com",
            "password": "TestPass123!",
        },
    )

    assert response.status_code == 200
    assert "access_token" in response.json()


def test_user_cannot_create_room(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    response = client.post(
        "/rooms/",
        headers=headers,
        json={
            "name": "Test Room",
            "room_number": "T101",
            "room_type": "classroom",
            "capacity": 50,
            "location": "First Floor",
        },
    )

    assert response.status_code == 403


def test_admin_can_create_room(client, db):
    admin = create_test_user(
        db,
        email="admin@example.com",
        role="admin",
    )
    headers = get_auth_headers(admin)

    response = client.post(
        "/rooms/",
        headers=headers,
        json={
            "name": "Admin Test Room",
            "room_number": "A101",
            "room_type": "classroom",
            "capacity": 60,
            "location": "Second Floor",
        },
    )

    assert response.status_code == 201


def test_booking_creation(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(
            create_test_user(
                db,
                email="admin2@example.com",
                role="admin",
            )
        ),
        json={
            "name": "Booking Test Room",
            "room_number": "B101",
            "room_type": "classroom",
            "capacity": 50,
            "location": "Third Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=2)
    end = start + timedelta(hours=1)

    response = client.post(
        "/bookings/",
        headers=headers,
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "purpose": "Automated booking test",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "pending"


def test_booking_conflict(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    admin = create_test_user(
        db,
        email="admin3@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Conflict Test Room",
            "room_number": "C101",
            "room_type": "classroom",
            "capacity": 40,
            "location": "Fourth Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=3)
    end = start + timedelta(hours=1)

    first_booking = client.post(
        "/bookings/",
        headers=headers,
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "purpose": "First booking test",
        },
    )

    second_booking = client.post(
        "/bookings/",
        headers=headers,
        json={
            "room_id": room_id,
            "start_time": (start + timedelta(minutes=30)).isoformat(),
            "end_time": (end + timedelta(minutes=30)).isoformat(),
            "purpose": "Conflict booking test",
        },
    )

    assert first_booking.status_code == 201
    assert second_booking.status_code == 409


def test_room_booked_times(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    admin = create_test_user(
        db,
        email="admin4@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Schedule Test Room",
            "room_number": "D101",
            "room_type": "seminar",
            "capacity": 80,
            "location": "Fifth Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=4)
    end = start + timedelta(hours=1)

    client.post(
        "/bookings/",
        headers=headers,
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "purpose": "Schedule test booking",
        },
    )

    response = client.get(f"/rooms/{room_id}/booked-times")

    assert response.status_code == 200
    assert len(response.json()["booked_times"]) == 1
    assert response.json()["booked_times"][0]["status"] == "pending"


def test_user_cannot_view_admin_bookings(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    response = client.get(
        "/bookings/admin",
        headers=headers,
    )

    assert response.status_code == 403


def test_admin_can_approve_booking(client, db):
    user = create_test_user(db)

    admin = create_test_user(
        db,
        email="approval_admin@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Approval Test Room",
            "room_number": "E101",
            "room_type": "classroom",
            "capacity": 50,
            "location": "Sixth Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=5)
    end = start + timedelta(hours=1)

    booking_response = client.post(
        "/bookings/",
        headers=get_auth_headers(user),
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "purpose": "Admin approval automated test",
        },
    )

    booking_id = booking_response.json()["id"]

    response = client.patch(
        f"/bookings/{booking_id}/status",
        headers=get_auth_headers(admin),
        json={
            "status": "approved",
            "admin_note": "Approved in automated test",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"

def test_user_can_cancel_own_booking(client, db):
    user = create_test_user(db)

    admin = create_test_user(
        db,
        email="cancel_admin@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Cancel Test Room",
            "room_number": "F101",
            "room_type": "classroom",
            "capacity": 50,
            "location": "Seventh Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=6)
    end = start + timedelta(hours=1)

    booking_response = client.post(
        "/bookings/",
        headers=get_auth_headers(user),
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "purpose": "Booking cancellation test",
        },
    )

    booking_id = booking_response.json()["id"]

    response = client.patch(
        f"/bookings/{booking_id}/cancel",
        headers=get_auth_headers(user),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_booking_rejects_past_time(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    past_start = datetime.now(timezone.utc) - timedelta(days=1)
    past_end = past_start + timedelta(hours=1)

    response = client.post(
        "/bookings/",
        headers=headers,
        json={
            "room_id": 1,
            "start_time": past_start.isoformat(),
            "end_time": past_end.isoformat(),
            "purpose": "Past booking test",
        },
    )

    assert response.status_code == 422

def test_login_rate_limit(client, db):
    user = create_test_user(db)

    limiter.reset()

    for _ in range(5):
        response = client.post(
            "/auth/login",
            data={
                "username": user.email,
                "password": "WrongPassword123!",
            },
        )
        assert response.status_code == 401

    response = client.post(
        "/auth/login",
        data={
            "username": user.email,
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 429

    limiter.reset()


def test_admin_cannot_approve_overlapping_booking(client, db):
    user = create_test_user(db)

    admin = create_test_user(
        db,
        email="overlap_admin@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Overlap Test Room",
            "room_number": "OVER101",
            "room_type": "classroom",
            "capacity": 40,
            "location": "First Floor",
        },
    )

    assert room_response.status_code == 201
    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=7)
    end = start + timedelta(hours=2)

    # Create two overlapping pending bookings directly in test DB
    first_booking = Booking(
        user_id=user.id,
        room_id=room_id,
        start_time=start,
        end_time=end,
        purpose="First overlapping booking",
        status="pending",
    )

    second_booking = Booking(
        user_id=user.id,
        room_id=room_id,
        start_time=start + timedelta(minutes=30),
        end_time=end + timedelta(minutes=30),
        purpose="Second overlapping booking",
        status="pending",
    )

    db.add_all([first_booking, second_booking])
    db.commit()
    db.refresh(second_booking)

    response = client.patch(
        f"/bookings/{second_booking.id}/status",
        headers=get_auth_headers(admin),
        json={
            "status": "approved",
            "admin_note": "Approval conflict test",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Room is already booked for this time"


def test_admin_can_reject_booking(client, db):
    user = create_test_user(db)

    admin = create_test_user(
        db,
        email="reject_admin@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Rejection Test Room",
            "room_number": "REJ101",
            "room_type": "classroom",
            "capacity": 40,
            "location": "Second Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=8)

    booking_response = client.post(
        "/bookings/",
        headers=get_auth_headers(user),
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=1)).isoformat(),
            "purpose": "Booking rejection test",
        },
    )

    booking_id = booking_response.json()["id"]

    response = client.patch(
        f"/bookings/{booking_id}/status",
        headers=get_auth_headers(admin),
        json={
            "status": "rejected",
            "admin_note": "Rejected in automated test",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


def test_user_cannot_update_booking_status(client, db):
    user = create_test_user(db)

    response = client.patch(
        "/bookings/1/status",
        headers=get_auth_headers(user),
        json={
            "status": "approved",
            "admin_note": "Unauthorized approval",
        },
    )

    assert response.status_code == 403


def test_user_cannot_cancel_another_users_booking(client, db):
    booking_owner = create_test_user(
        db,
        email="booking_owner@example.com",
    )

    another_user = create_test_user(
        db,
        email="another_user@example.com",
    )

    admin = create_test_user(
        db,
        email="ownership_admin@example.com",
        role="admin",
    )

    room_response = client.post(
        "/rooms/",
        headers=get_auth_headers(admin),
        json={
            "name": "Ownership Test Room",
            "room_number": "OWN101",
            "room_type": "classroom",
            "capacity": 40,
            "location": "Third Floor",
        },
    )

    room_id = room_response.json()["id"]

    start = datetime.now(timezone.utc) + timedelta(days=9)

    booking_response = client.post(
        "/bookings/",
        headers=get_auth_headers(booking_owner),
        json={
            "room_id": room_id,
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=1)).isoformat(),
            "purpose": "Booking ownership test",
        },
    )

    booking_id = booking_response.json()["id"]

    response = client.patch(
        f"/bookings/{booking_id}/cancel",
        headers=get_auth_headers(another_user),
    )

    assert response.status_code == 404


def test_admin_can_list_available_and_unavailable_rooms(client, db):
    admin = create_test_user(
        db,
        email="room_list_admin@example.com",
        role="admin",
    )
    available_room = Room(
        name="Admin List Available Room",
        room_number="ADM101",
        room_type="classroom",
        capacity=30,
        location="First Floor",
        is_available=True,
    )
    unavailable_room = Room(
        name="Admin List Unavailable Room",
        room_number="ADM102",
        room_type="lab",
        capacity=20,
        location="Second Floor",
        is_available=False,
    )
    db.add_all([available_room, unavailable_room])
    db.commit()
    db.refresh(available_room)
    db.refresh(unavailable_room)

    admin_response = client.get(
        "/rooms/admin/all",
        headers=get_auth_headers(admin),
    )
    public_response = client.get("/rooms/")

    assert admin_response.status_code == 200
    assert {
        room["id"]: room["is_available"]
        for room in admin_response.json()
    } == {
        available_room.id: True,
        unavailable_room.id: False,
    }
    assert public_response.status_code == 200
    assert [room["id"] for room in public_response.json()] == [
        available_room.id,
    ]


def test_regular_user_cannot_list_all_rooms(client, db):
    user = create_test_user(db)

    response = client.get(
        "/rooms/admin/all",
        headers=get_auth_headers(user),
    )

    assert response.status_code == 403


def test_admin_can_reactivate_unavailable_room(client, db):
    admin = create_test_user(
        db,
        email="room_reactivation_admin@example.com",
        role="admin",
    )
    unavailable_room = Room(
        name="Room Reactivation Test",
        room_number="REACT101",
        room_type="seminar",
        capacity=25,
        location="Third Floor",
        is_available=False,
    )
    db.add(unavailable_room)
    db.commit()
    db.refresh(unavailable_room)

    admin_headers = get_auth_headers(admin)
    all_rooms_response = client.get(
        "/rooms/admin/all",
        headers=admin_headers,
    )
    update_response = client.patch(
        f"/rooms/{unavailable_room.id}",
        headers=admin_headers,
        json={"is_available": True},
    )
    public_rooms_response = client.get("/rooms/")

    assert all_rooms_response.status_code == 200
    assert any(
        room["id"] == unavailable_room.id
        and room["is_available"] is False
        for room in all_rooms_response.json()
    )
    assert update_response.status_code == 200
    assert update_response.json()["is_available"] is True
    assert any(
        room["id"] == unavailable_room.id
        for room in public_rooms_response.json()
    )


def test_chatbot_requires_authentication(client):
    response = client.post(
        "/chatbot/messages",
        json={"message": "How do I book a room?"},
    )

    assert response.status_code == 401


def test_chatbot_rejects_empty_or_oversized_messages(client, db):
    user = create_test_user(db)
    headers = get_auth_headers(user)

    empty_response = client.post(
        "/chatbot/messages",
        headers=headers,
        json={"message": "   "},
    )
    oversized_response = client.post(
        "/chatbot/messages",
        headers=headers,
        json={"message": "a" * 1001},
    )

    assert empty_response.status_code == 422
    assert oversized_response.status_code == 422


def test_chatbot_reports_missing_gemini_configuration(client, db, monkeypatch):
    user = create_test_user(db)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        None,
    )
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_MODEL",
        "unit-test-model",
    )

    response = client.post(
        "/chatbot/messages",
        headers=get_auth_headers(user),
        json={"message": "How do I check a booking status?"},
    )

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_chatbot_reports_missing_gemini_model(client, db, monkeypatch):
    user = create_test_user(db)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        "unit-test-placeholder",
    )
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_MODEL",
        None,
    )

    response = client.post(
        "/chatbot/messages",
        headers=get_auth_headers(user),
        json={"message": "How do I check a booking?"},
    )

    assert response.status_code == 503
    assert "GEMINI_MODEL" in response.json()["detail"]


def test_chatbot_uses_gemini_generate_content_without_app_mutations(
    client,
    db,
    monkeypatch,
):
    user = create_test_user(db)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        "unit-test-gemini-placeholder",
    )
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_MODEL",
        "unit-test-gemini-model",
    )
    captured_request = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            captured_request.update(kwargs)
            return SimpleNamespace(
                text="I can explain the steps, but cannot submit it.",
            )

    class FakeGeminiClient:
        def __init__(self, *, api_key, http_options):
            assert api_key == "unit-test-gemini-placeholder"
            assert http_options.timeout == 20_000
            self.models = FakeModels()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("app.routers.chatbot.genai.Client", FakeGeminiClient)

    response = client.post(
        "/chatbot/messages",
        headers=get_auth_headers(user),
        json={
            "message": "Can you book a room for me?",
            "history": [
                {"role": "user", "content": "I need a room"},
                {"role": "assistant", "content": "I can explain how to request one."},
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["reply"] == (
        "I can explain the steps, but cannot submit it."
    )
    assert captured_request["model"] == "unit-test-gemini-model"
    assert [item.role for item in captured_request["contents"]] == [
        "user",
        "model",
        "user",
    ]
    assert [item.parts[0].text for item in captured_request["contents"]] == [
        "I need a room",
        "I can explain how to request one.",
        "Can you book a room for me?",
    ]
    assert "cannot" in captured_request["config"].system_instruction.lower()
    assert captured_request["config"].max_output_tokens == 500


def test_chatbot_returns_service_error_on_gemini_failure_without_leaking_details(
    client,
    db,
    monkeypatch,
    caplog,
):
    user = create_test_user(db)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        "unit-test-gemini-placeholder",
    )
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_MODEL",
        "unit-test-gemini-model",
    )

    class FailedModels:
        def generate_content(self, **_kwargs):
            raise errors.APIError(
                404,
                {
                    "error": {
                        "message": (
                            "Model not found; key=unit-test-gemini-placeholder"
                        ),
                        "type": "invalid_request_error",
                        "code": "model_not_found",
                    },
                    "debug": "must-not-be-logged",
                    "headers": {"authorization": "must-not-be-logged"},
                },
            )

    class FailedGeminiClient:
        def __init__(self, **_kwargs):
            self.models = FailedModels()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("app.routers.chatbot.genai.Client", FailedGeminiClient)

    response = client.post(
        "/chatbot/messages",
        headers=get_auth_headers(user),
        json={"message": "What does pending mean?"},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The AI assistant is temporarily unavailable. Please try again."
    )
    assert "HTTP 404" in caplog.text
    assert "must-not-be-logged" not in caplog.text
    assert "Model not found; key=[REDACTED]" in caplog.text
    assert "unit-test-gemini-placeholder" not in caplog.text
    assert "unit-test-gemini-placeholder" not in response.text


def test_chatbot_logs_empty_gemini_response(client, db, monkeypatch, caplog):
    user = create_test_user(db)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        "unit-test-gemini-placeholder",
    )
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_MODEL",
        "unit-test-gemini-model",
    )

    class EmptyModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(text=None)

    class EmptyGeminiClient:
        def __init__(self, **_kwargs):
            self.models = EmptyModels()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("app.routers.chatbot.genai.Client", EmptyGeminiClient)

    response = client.post(
        "/chatbot/messages",
        headers=get_auth_headers(user),
        json={"message": "How do I book a room?"},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "The AI assistant returned an empty response. Please try again."
    )
    assert "Gemini chatbot returned an empty response" in caplog.text


def test_chatbot_rate_limits_requests(client, db, monkeypatch):
    user = create_test_user(db)
    headers = get_auth_headers(user)
    monkeypatch.setattr(
        "app.routers.chatbot.settings.GEMINI_API_KEY",
        None,
    )
    limiter.reset()

    try:
        responses = [
            client.post(
                "/chatbot/messages",
                headers=headers,
                json={"message": "How do I cancel a booking?"},
            )
            for _ in range(11)
        ]
    finally:
        limiter.reset()

    assert all(response.status_code == 503 for response in responses[:10])
    assert responses[10].status_code == 429


def test_admin_can_list_users_without_exposing_password_hash(client, db):
    admin = create_test_user(
        db,
        email="users_admin@example.com",
        role="admin",
    )
    user = create_test_user(db, email="listed_user@example.com")

    response = client.get(
        "/admin/users",
        headers=get_auth_headers(admin),
    )

    assert response.status_code == 200
    listed_user = next(
        item for item in response.json() if item["id"] == user.id
    )
    assert listed_user["full_name"] == user.full_name
    assert listed_user["email"] == user.email
    assert listed_user["role"] == "user"
    assert listed_user["created_at"]
    assert "hashed_password" not in listed_user


def test_non_admin_cannot_access_user_management(client, db):
    user = create_test_user(db)

    list_response = client.get(
        "/admin/users",
        headers=get_auth_headers(user),
    )
    delete_response = client.delete(
        f"/admin/users/{user.id}",
        headers=get_auth_headers(user),
    )

    assert list_response.status_code == 403
    assert delete_response.status_code == 403
    assert db.query(User).filter(User.id == user.id).first() is not None


def test_admin_cannot_delete_self_or_another_admin(client, db):
    admin = create_test_user(
        db,
        email="self_delete_admin@example.com",
        role="admin",
    )
    other_admin = create_test_user(
        db,
        email="protected_admin@example.com",
        role="admin",
    )
    headers = get_auth_headers(admin)

    self_response = client.delete(
        f"/admin/users/{admin.id}",
        headers=headers,
    )
    other_admin_response = client.delete(
        f"/admin/users/{other_admin.id}",
        headers=headers,
    )

    assert self_response.status_code == 409
    assert other_admin_response.status_code == 403
    assert db.query(User).filter(User.id == admin.id).first() is not None
    assert db.query(User).filter(User.id == other_admin.id).first() is not None


def test_admin_can_delete_user_without_bookings(client, db):
    admin = create_test_user(
        db,
        email="delete_user_admin@example.com",
        role="admin",
    )
    user = create_test_user(db, email="delete_me@example.com")

    response = client.delete(
        f"/admin/users/{user.id}",
        headers=get_auth_headers(admin),
    )

    assert response.status_code == 204
    assert db.query(User).filter(User.id == user.id).first() is None


def test_admin_cannot_delete_user_with_bookings(client, db):
    admin = create_test_user(
        db,
        email="booking_user_admin@example.com",
        role="admin",
    )
    user = create_test_user(db, email="booked_user@example.com")
    room = Room(
        name="User Management Booking Room",
        room_number="UM101",
        room_type="classroom",
        capacity=30,
        location="First Floor",
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    booking = Booking(
        user_id=user.id,
        room_id=room.id,
        start_time=datetime.now(timezone.utc) + timedelta(days=1),
        end_time=datetime.now(timezone.utc) + timedelta(days=1, hours=1),
        purpose="Retain this booking",
        status="pending",
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    response = client.delete(
        f"/admin/users/{user.id}",
        headers=get_auth_headers(admin),
    )

    assert response.status_code == 409
    assert "No bookings were deleted" in response.json()["detail"]
    assert db.query(User).filter(User.id == user.id).first() is not None
    assert db.query(Booking).filter(Booking.id == booking.id).first() is not None
