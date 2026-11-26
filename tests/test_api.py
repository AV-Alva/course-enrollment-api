"""Tests use an isolated SQLite file; production runs against Neon PostgreSQL."""
import os
import tempfile
from pathlib import Path

# Ensure importing main never tries to open the user's live Neon database.
os.environ["DATABASE_URL"] = "sqlite://"
from fastapi.testclient import TestClient
from main import create_app


def make_client():
    temp = tempfile.TemporaryDirectory()
    url = f"sqlite:///{Path(temp.name) / 'test.db'}"
    client = TestClient(create_app(url))
    return temp, client


def test_enrollment_lifecycle():
    temp, client = make_client()
    with temp, client:
        student = client.post("/students", json={"name": "Asha"})
        assert student.status_code == 201
        sid = student.json()["id"]
        course = client.post("/courses", json={"title": "Python Basics"})
        assert course.status_code == 201
        cid = course.json()["id"]
        assert any(item["id"] == cid for item in client.get("/courses").json())
        enrollment = client.post("/enroll", json={"student_id": sid, "course_id": cid})
        assert enrollment.status_code == 201
        eid = enrollment.json()["enrollment_id"]
        assert client.post("/enroll", json={"student_id": sid, "course_id": cid}).status_code == 409
        courses = client.get(f"/students/{sid}/courses")
        assert courses.status_code == 200 and len(courses.json()["courses"]) == 1
        assert client.delete(f"/enroll/{eid}").status_code == 200
        assert client.get(f"/students/{sid}/courses").json()["courses"] == []


def test_missing_records():
    temp, client = make_client()
    with temp, client:
        assert client.get("/students/999999/courses").status_code == 404
        assert client.delete("/enroll/999999").status_code == 404
        cid = client.post("/courses", json={"title": "Python"}).json()["id"]
        assert client.post("/enroll", json={"student_id": 999999, "course_id": cid}).status_code == 404
        sid = client.post("/students", json={"name": "Asha"}).json()["id"]
        assert client.post("/enroll", json={"student_id": sid, "course_id": 999999}).status_code == 404


def test_validation_and_health():
    temp, client = make_client()
    with temp, client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.post("/enroll", json={"student_id": -1, "course_id": 1}).status_code == 422
        assert client.post("/courses", json={"title": ""}).status_code == 422
