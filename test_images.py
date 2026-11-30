import base64
import getpass
import httpx

BASE = "http://127.0.0.1:8000"
ROOM_ID = 1

token = getpass.getpass("Admin JWT Token: ").strip()
headers = {"Authorization": f"Bearer {token}"}

# A tiny valid PNG image for testing
image = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX2cAAAAASUVORK5CYII="
)

def show(name, response):
    print(f"\n{name}: HTTP {response.status_code}")
    try:
        print(response.json())
    except Exception:
        print(response.text[:500])
    return response.is_success

def find_id(data):
    if isinstance(data, dict):
        if "id" in data and isinstance(data["id"], int):
            return data["id"]
        for value in data.values():
            found = find_id(value)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in reversed(data):
            found = find_id(item)
            if found is not None:
                return found
    return None

with httpx.Client(timeout=90) as client:
    print("\n=== ROOM IMAGE AUTOMATED TEST ===")

    # 1. Upload cover image
    r = client.post(
        f"{BASE}/rooms/{ROOM_ID}/cover-image",
        headers=headers,
        files={"file": ("test-cover.png", image, "image/png")}
    )
    show("Cover upload", r)

    # 2. Replace cover image
    r = client.post(
        f"{BASE}/rooms/{ROOM_ID}/cover-image",
        headers=headers,
        files={"file": ("test-cover-replace.png", image, "image/png")}
    )
    show("Cover replace", r)

    # 3. Check gallery before upload
    r = client.get(f"{BASE}/rooms/{ROOM_ID}/gallery")
    show("Gallery before upload", r)

    # 4. Upload gallery image
    r = client.post(
        f"{BASE}/rooms/{ROOM_ID}/gallery",
        headers=headers,
        files={"file": ("test-gallery.png", image, "image/png")}
    )
    show("Gallery upload", r)

    # 5. List gallery and find uploaded image ID
    r = client.get(f"{BASE}/rooms/{ROOM_ID}/gallery")
    show("Gallery after upload", r)

    image_id = None
    try:
        image_id = find_id(r.json())
    except Exception:
        pass

    # 6. Delete uploaded gallery image
    if image_id is not None:
        r = client.delete(
            f"{BASE}/rooms/{ROOM_ID}/gallery/{image_id}",
            headers=headers
        )
        show("Gallery image delete", r)
    else:
        print("\nGallery delete: SKIPPED (could not find image ID)")

    print("\n=== TEST FINISHED ===")
