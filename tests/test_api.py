"""Automated API tests for project, story, scene and approval workflows."""
from fastapi.testclient import TestClient

from app import main


def test_story_versions_and_scene_planning_are_lossless(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "studio.sqlite3")
    with TestClient(main.app) as client:
        project_response = client.post(
            "/api/projects",
            json={"title": "Hindi devotional film", "description": "Test project"},
        )
        assert project_response.status_code == 201
        project_id = project_response.json()["id"]

        original_story = "पहला अनुच्छेद।\n\nदूसरा अनुच्छेद।\nतीसरी पंक्ति।"
        saved = client.put(
            f"/api/projects/{project_id}/story",
            json={"title": "मूल हिंदी कथा", "language": "hi", "full_text": original_story},
        )
        assert saved.status_code == 200
        assert saved.json()["version"] == 1
        assert client.get(f"/api/projects/{project_id}/story").json()["full_text"] == original_story

        planned = client.post(f"/api/projects/{project_id}/scenes/plan")
        assert planned.status_code == 201
        result = planned.json()
        assert result["scene_count"] == 2
        assert result["source_text_preserved"] is True
        assert [scene["source_text"] for scene in result["scenes"]] == [
            "पहला अनुच्छेद।", "दूसरा अनुच्छेद।\nतीसरी पंक्ति।"
        ]

        second_save = client.put(
            f"/api/projects/{project_id}/story",
            json={"title": "संशोधित कथा", "language": "hi", "full_text": original_story + "\n\nअंतिम अनुच्छेद।"},
        )
        assert second_save.json()["version"] == 2
        versions = client.get(f"/api/projects/{project_id}/story/versions").json()
        assert [item["version"] for item in versions] == [2, 1]

        # Replanning never silently overwrites the existing scene plan.
        assert client.post(f"/api/projects/{project_id}/scenes/plan").status_code == 409

        scene_id = result["scenes"][0]["id"]
        edited = client.patch(
            f"/api/scenes/{scene_id}",
            json={"title": "आरंभ", "visual_prompt": "Devotional cinematic opening", "duration_seconds": 12},
        )
        assert edited.status_code == 200
        assert edited.json()["source_text"] == "पहला अनुच्छेद।"
        assert edited.json()["duration_seconds"] == 12


def test_story_requires_existing_project(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "studio.sqlite3")
    with TestClient(main.app) as client:
        response = client.put(
            "/api/projects/not-a-project/story",
            json={"title": "कथा", "language": "hi", "full_text": "कथा का पाठ"},
        )
        assert response.status_code == 404
