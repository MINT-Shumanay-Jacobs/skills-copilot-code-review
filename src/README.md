# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign up for activities
- Read current school announcements. Signed-in teachers can create, edit, and delete announcements from **Manage announcements** in the page header.

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Run the application:

   ```
   python app.py
   ```

3. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                             |
| POST   | `/auth/login` | Sign in with JSON `{"username": "...", "password": "..."}` and receive an HTTP-only, 8-hour session cookie. |
| GET    | `/auth/check-session` | Return the profile for the session cookie, or `401` if not signed in. |
| POST   | `/auth/logout` | Revoke the session and clear the cookie. |
| GET    | `/announcements` | List currently visible announcements (public). |
| GET    | `/announcements/manage` | List all announcements, including scheduled and expired ones (signed in). |
| POST   | `/announcements` | Create an announcement (signed in). |
| PUT    | `/announcements/{id}` | Replace an announcement's message and dates (signed in). |
| DELETE | `/announcements/{id}` | Permanently delete an announcement (signed in). |

Announcement requests to `POST` and `PUT` take JSON with a non-blank `message`
(up to 500 characters), a required `expiration_date`, and an optional
`start_date` (omit it or use `null` to publish immediately). Dates are
`YYYY-MM-DD` in UTC. Both boundaries are inclusive, and expiration cannot be
before the start. Responses include the announcement `id` and `status`
(`Active`, `Scheduled`, or `Expired`).

Auth clients must now send credentials in the JSON body, not in the URL, and
send the issued cookie when checking the session. Existing browser users need
to sign in again once after the upgrade.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

3. **Announcements** - Stores the message, optional start date, and required expiration date.

Activities, teacher accounts, and announcements are stored in MongoDB.
Initialization adds one example announcement with a 30-day expiration. Deleting
the example does not recreate it on restart.
