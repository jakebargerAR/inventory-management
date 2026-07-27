"""
Tests for tasks API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_tasks():
    """Clear created tasks so each test starts from a clean slate."""
    main.created_tasks.clear()
    yield
    main.created_tasks.clear()


@pytest.fixture
def sample_task():
    """Sample task creation payload."""
    return {
        "title": "Review Q4 inventory levels",
        "priority": "high",
        "dueDate": "2025-10-08"
    }


class TestTasksEndpoints:
    """Test suite for task creation, listing, toggling and deletion."""

    def test_get_tasks_empty(self, client):
        """Test that no tasks exist before any are created."""
        response = client.get("/api/tasks")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0

    def test_create_task(self, client, sample_task):
        """Test creating a task."""
        response = client.post("/api/tasks", json=sample_task)
        assert response.status_code == 201

        task = response.json()
        assert "id" in task
        assert task["title"] == sample_task["title"]
        assert task["priority"] == sample_task["priority"]
        assert task["dueDate"] == sample_task["dueDate"]
        assert task["status"] == "pending"

    def test_create_task_defaults_to_medium_priority(self, client):
        """Test that priority defaults to medium when omitted."""
        response = client.post("/api/tasks", json={
            "title": "Unprioritised task",
            "dueDate": "2025-10-08"
        })
        assert response.status_code == 201
        assert response.json()["priority"] == "medium"

    def test_create_task_trims_title(self, client, sample_task):
        """Test that surrounding whitespace is stripped from the title."""
        sample_task["title"] = "   Padded title   "

        response = client.post("/api/tasks", json=sample_task)
        assert response.status_code == 201
        assert response.json()["title"] == "Padded title"

    def test_task_ids_are_strings_not_client_mock_ids(self, client, sample_task):
        """Test that ids can't collide with the integer ids of client-side mock tasks."""
        task = client.post("/api/tasks", json=sample_task).json()

        assert isinstance(task["id"], str)
        assert task["id"].startswith("task-")

    def test_created_task_appears_in_listing(self, client, sample_task):
        """Test that a created task is retrievable."""
        created = client.post("/api/tasks", json=sample_task).json()

        data = client.get("/api/tasks").json()
        assert len(data) == 1
        assert data[0]["id"] == created["id"]
        assert data[0]["title"] == created["title"]

    def test_get_tasks_returns_newest_first(self, client, sample_task):
        """Test that tasks are listed newest first."""
        first = client.post("/api/tasks", json=sample_task).json()
        second = client.post("/api/tasks", json={
            "title": "Second task",
            "priority": "low",
            "dueDate": "2025-10-09"
        }).json()

        data = client.get("/api/tasks").json()
        assert [t["id"] for t in data] == [second["id"], first["id"]]

    def test_toggle_task(self, client, sample_task):
        """Test that toggling flips a task between pending and completed."""
        created = client.post("/api/tasks", json=sample_task).json()

        toggled = client.patch(f"/api/tasks/{created['id']}")
        assert toggled.status_code == 200
        assert toggled.json()["status"] == "completed"

        toggled_back = client.patch(f"/api/tasks/{created['id']}")
        assert toggled_back.status_code == 200
        assert toggled_back.json()["status"] == "pending"

    def test_toggle_persists_in_listing(self, client, sample_task):
        """Test that a toggled status survives into the listing."""
        created = client.post("/api/tasks", json=sample_task).json()
        client.patch(f"/api/tasks/{created['id']}")

        data = client.get("/api/tasks").json()
        assert data[0]["status"] == "completed"

    def test_delete_task(self, client, sample_task):
        """Test deleting a task."""
        created = client.post("/api/tasks", json=sample_task).json()

        response = client.delete(f"/api/tasks/{created['id']}")
        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

        assert client.get("/api/tasks").json() == []

    def test_delete_leaves_other_tasks_intact(self, client, sample_task):
        """Test that deleting one task doesn't disturb the others."""
        first = client.post("/api/tasks", json=sample_task).json()
        second = client.post("/api/tasks", json={
            "title": "Second task",
            "priority": "low",
            "dueDate": "2025-10-09"
        }).json()

        client.delete(f"/api/tasks/{first['id']}")

        data = client.get("/api/tasks").json()
        assert len(data) == 1
        assert data[0]["id"] == second["id"]

    def test_task_ids_are_not_recycled_after_delete(self, client, sample_task):
        """Test that a deleted task's id is never handed to a later task."""
        first = client.post("/api/tasks", json=sample_task).json()
        second = client.post("/api/tasks", json=sample_task).json()
        client.delete(f"/api/tasks/{first['id']}")

        third = client.post("/api/tasks", json=sample_task).json()

        assert third["id"] != second["id"]
        assert third["id"] != first["id"]


class TestTaskValidation:
    """Test suite for task validation rules."""

    def test_create_task_with_empty_title(self, client):
        """Test that a blank title is rejected."""
        response = client.post("/api/tasks", json={
            "title": "   ",
            "priority": "high",
            "dueDate": "2025-10-08"
        })
        assert response.status_code == 400
        assert "title" in response.json()["detail"].lower()

    def test_create_task_with_invalid_priority(self, client):
        """Test that an unknown priority is rejected."""
        response = client.post("/api/tasks", json={
            "title": "Task",
            "priority": "urgent",
            "dueDate": "2025-10-08"
        })
        assert response.status_code == 400
        assert "priority" in response.json()["detail"].lower()

    def test_create_task_with_invalid_due_date(self, client):
        """Test that a malformed due date is rejected."""
        response = client.post("/api/tasks", json={
            "title": "Task",
            "priority": "high",
            "dueDate": "08/10/2025"
        })
        assert response.status_code == 400
        assert "due date" in response.json()["detail"].lower()

    def test_create_task_missing_required_field(self, client):
        """Test that a payload without a due date fails validation."""
        response = client.post("/api/tasks", json={"title": "Task"})
        assert response.status_code == 422

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_rejected_task_is_not_stored(self, client):
        """Test that a rejected creation leaves no task behind."""
        client.post("/api/tasks", json={
            "title": "",
            "priority": "high",
            "dueDate": "2025-10-08"
        })

        assert client.get("/api/tasks").json() == []
