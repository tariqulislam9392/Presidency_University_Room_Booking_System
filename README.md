(https://github.com/tariqulislam9392/Presidency-University-Room-Booking-System-Frontend)


# Presidency University Room Booking System

A secure web-based room booking system developed for Presidency University.

Frontend repository: [Presidency University Room Booking System — Frontend](https://github.com/tariqulislam9392/Presidency-University-Room-Booking-System-Frontend)

## Live Demo

- Frontend: [Open the room booking application](https://presidency-university-room-booking.vercel.app/login)
- Backend API documentation: [Open Swagger UI](https://presidency-university-room-booking-system.onrender.com/docs)
- Demo credentials: **Not provided.** Use an account registered through the application or contact the project team for authorized access.

## Project Overview

The system allows university users to browse available rooms, check booking schedules, and submit room booking requests. Administrators can manage rooms and approve or reject booking requests.

## Key Features

- User and Admin authentication
- Role-based access control
- Secure password hashing with Argon2
- JWT-based authentication
- Rate limiting for login and chatbot requests
- Room listing and filtering
- Room cover images and image gallery
- User profile and profile image management
- Password and profile updates
- Room booking and cancellation
- Booking approval and rejection by Admin
- Prevention of overlapping bookings
- Admin user listing and protected account deletion
- Authenticated AI guidance in English and Bangla through the Google Gemini API
- PostgreSQL database
- Supabase Storage integration

## Security Features

- Passwords are hashed with Argon2; plaintext passwords are not stored.
- JWT authentication and backend role checks protect user and Admin endpoints.
- Request schemas validate passwords, profile fields, chatbot messages, and booking data.
- The backend rejects overlapping pending or approved bookings.
- User deletion is restricted to Admins, blocks self-deletion and other Admin deletion, and refuses accounts with booking records.
- Login and chatbot endpoints use SlowAPI rate limits.
- CORS allows only configured development and production frontend origins.
- Uploads validate image type, file size, and file signature.
- Environment files and common private-key files are excluded from Git. Secrets belong in backend environment configuration, never frontend variables.

## Bonus Features

- Room cover images and multi-image galleries.
- Accessible, responsive user and Admin dashboards.
- English and Bangla AI help for using the booking application. The assistant does not perform booking or account actions.
- Admin tools for managing room availability, bookings, and eligible user accounts.

## AI Tools Used

- **GitHub Copilot** was used as a coding assistant during development; suggestions were reviewed and validated by the project team.
- **Google Gemini API** powers the optional in-app chatbot. Live chatbot availability depends on the deployed API key, selected model, and provider quota; a successful live chatbot response has not been independently verified.


## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- Alembic
- PostgreSQL (Supabase)
- Supabase Storage
- JWT Authentication
- Argon2 Password Hashing
- SlowAPI Rate Limiting
- Official Google Gen AI Python SDK
- Pytest

## Testing

Run the automated backend suite with `pytest -q tests`.


## Installation and Setup

### 1. Clone the Repository

git clone https://github.com/tariqulislam9392/Presidency_University_Room_Booking_System.git

### 2. Navigate to Backend

cd Presidency_University_Room_Booking_System

### 3. Create a Virtual Environment

python -m venv .venv

### 4. Activate Virtual Environment

Mac/Linux:

source .venv/bin/activate

### 5. Install Dependencies

pip install -r requirements.txt

### 6. Configure Environment Variables

Create a .env file using .env.example as a reference.

Add your PostgreSQL database URL, JWT secret, and Supabase credentials.

Never commit your actual .env file.

### AI assistant setup

The chat widget calls the authenticated backend endpoint
`POST /chatbot/messages`. The backend uses the official `google-genai` SDK and
Gemini `models.generate_content` API. Set `GEMINI_API_KEY` in the Backend
`.env` file and optionally set `GEMINI_MODEL` to a model available to your
Google AI account. The default model is `gemini-3.5-flash-lite`, which has
Free Tier pricing. Actual quotas depend on your Google AI project.

Keep the Gemini API key in the Backend `.env` file only. Never add it to
frontend environment variables, source code, logs, or client requests. If the
key or model is missing, the endpoint returns a 503 configuration error; if
the Gemini service is unavailable, the widget shows a retry message. Requests
require a valid user or admin JWT and are limited to 10 per minute per client
IP. The assistant explains workflows but cannot modify bookings, rooms, or
profiles.

### 7. Run Database Migrations

alembic upgrade head

### 8. Start the Backend

python -m uvicorn app.main:app --reload


## API Documentation

After starting the backend, open:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## Main API Endpoints

### Authentication
- POST /auth/register
- POST /auth/login
- GET /auth/me
- PATCH /auth/me
- PATCH /auth/me/password

### Rooms
- GET /rooms/
- GET /rooms/{room_id}
- GET /rooms/{room_id}/booked-times
- GET /rooms/{room_id}/gallery

### Bookings
- POST /bookings/
- GET /bookings/my
- PATCH /bookings/{booking_id}/cancel

### Admin
- POST /rooms/
- PATCH /rooms/{room_id}
- POST /rooms/{room_id}/cover-image
- POST /rooms/{room_id}/gallery
- GET /bookings/admin
- PATCH /bookings/{booking_id}/status

Admin endpoints require Admin authentication.

### Admin user management
- GET /admin/users
- DELETE /admin/users/{user_id}

Other Admin accounts and accounts with booking records cannot be deleted.

### Chatbot
- POST /chatbot/messages

Requires a valid user or admin JWT.


## Running Tests

Run the automated test suite:

pytest -q

## Project Status

The frontend and backend are deployed. Use the Live Demo links above. The chatbot requires valid Gemini configuration and available provider quota; its live availability is not guaranteed.

## Repository

Backend: https://github.com/tariqulislam9392/Presidency_University_Room_Booking_System

Frontend: https://github.com/tariqulislam9392/Presidency-University-Room-Booking-System-Frontend
