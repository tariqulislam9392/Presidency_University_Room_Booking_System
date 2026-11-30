import getpass
import httpx

BASE = "http://127.0.0.1:8000"

token = getpass.getpass("Admin JWT Token: ").strip()
headers = {"Authorization": f"Bearer {token}"}

with httpx.Client(timeout=30) as client:
    print("\n=== PROFILE UPDATE TESTS ===")

    # Get current profile
    r = client.get(f"{BASE}/auth/me", headers=headers)
    print("\nCurrent profile:", r.status_code, r.text)

    if r.status_code != 200:
        raise SystemExit("Login token/profile check failed.")

    # Test profile update with current name/email
    profile = r.json()
    r = client.patch(
        f"{BASE}/auth/me",
        headers=headers,
        json={
            "full_name": profile["full_name"],
            "email": profile["email"]
        }
    )
    print("\nProfile update:", r.status_code, r.text)

    # Test invalid current password (should return 400)
    r = client.patch(
        f"{BASE}/auth/me/password",
        headers=headers,
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewPassword123!"
        }
    )
    print("\nWrong current password:", r.status_code, r.text)

    print("\n=== TEST FINISHED ===")
