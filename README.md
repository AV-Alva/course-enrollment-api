# Course Enrollment API — FastAPI + NeonDB (PostgreSQL)

A beginner-friendly Course Enrollment REST API using **FastAPI, SQLAlchemy ORM, Psycopg 3, NeonDB PostgreSQL**, and Pydantic. The API prevents duplicate enrollments and returns useful HTTP error responses.

## APIs

| Method | Endpoint | Success | Purpose |
|---|---|---|---|
| POST | `/students` | 201 | Create a student (extra for demo) |
| POST | `/courses` | 201 | Add a course |
| GET | `/courses` | 200 | List courses |
| POST | `/enroll` | 201 | Enroll a student |
| GET | `/students/{student_id}/courses` | 200 | Show student's courses |
| DELETE | `/enroll/{enrollment_id}` | 200 | Cancel enrollment |
| GET | `/health` | 200 | Test database connectivity (extra) |

## Create your Neon PostgreSQL database

1. Sign in at https://console.neon.tech and create a project (or select an existing one).
2. Open **Connect**, select the database and copy the PostgreSQL connection string. The pooled URL (host with `-pooler`) is suitable for this small web application.
3. Create `.env` by copying `.env.example`, and replace its `DATABASE_URL` placeholder with your **actual** Neon connection string. Preserve the `sslmode=require` option provided by Neon.
4. **Never publish or screen-record your real `.env`**. `.gitignore` excludes this file. If you accidentally expose credentials, rotate the password in Neon immediately.

Example (FAKE values; not a working connection):

```env
DATABASE_URL=postgresql://example_user:REPLACE_ME@ep-example-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require
```

The code automatically changes `postgresql://` to `postgresql+psycopg://` for the Psycopg 3 SQLAlchemy driver. Keep the rest of the Neon URL unchanged.

## Windows / VS Code setup

Requires Python 3.10+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Now edit .env with your connection string, keeping it secret.
python -m uvicorn main:app --reload
```

If activation is blocked in PowerShell, run `.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.venv\Scripts\python.exe -m uvicorn main:app --reload` directly.

On startup, the application calls `Base.metadata.create_all` to create missing tables in Neon (safe for demos, not a replacement for production schema migrations). Go to http://127.0.0.1:8000/docs to use Swagger UI. Visit `/health` to verify the database connection.

## Swagger UI demo (use returned IDs, not assumed 1s)

1. **POST `/students`** with `{"name":"Asha"}`; save the returned student ID.
2. **POST `/courses`** with `{"title":"Python Basics","description":"Learn Python from scratch"}`; save its course ID.
3. **GET `/courses`**; verify the new course appears.
4. **POST `/enroll`** with `{"student_id":1,"course_id":1}` — replace sample IDs with real ones; save `enrollment_id`.
5. Repeat step 4; expect **409 Conflict** (duplicate enrollment).
6. **GET `/students/{student_id}/courses`**; confirm the enrolled course appears.
7. **DELETE `/enroll/{enrollment_id}`**; use the returned enrollment ID.
8. GET the student's courses again; the list should be empty.
9. Try a nonexistent student or course to see **404**; try a negative ID to see **422**.

## How the data is stored

- `students`: `id`, `name`
- `courses`: `id`, `title`, `description`
- `enrollments`: `id`, `student_id`, `course_id`
- A database `UNIQUE(student_id, course_id)` constraint prevents duplicate records, including concurrent insert attempts.
- SQLAlchemy sessions commit successful changes and roll back an unsuccessful duplicate insert.

Use Neon Console **Tables** or **SQL Editor** to show the data:

```sql
SELECT * FROM students;
SELECT * FROM courses;
SELECT * FROM enrollments;
```

## Run tests

```powershell
python -m pytest -v
```

**Note:** Automated tests use a temporary SQLite database for speed, isolation and zero dependency on your Neon account. The running API uses **Neon PostgreSQL**. For production projects, add PostgreSQL integration tests to cover driver/database-specific behaviors.

## Submit to GitHub

```powershell
git init
git add .
git commit -m "Build Course Enrollment API with Neon PostgreSQL"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/http://127.0.0.1:8000.git
git push -u origin main
```

Create the empty GitHub repository first and change `YOUR_USERNAME`. Check that `.env` was **not** included: `git status --ignored`.

For YouTube, show the diagram **Swagger UI → FastAPI → SQLAlchemy → NeonDB**, then demonstrate each endpoint and optionally show the new records in the Neon Table Editor. Hide credentials, passwords, connection details and account identifiers before recording.
