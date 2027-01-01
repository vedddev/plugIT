"""/dashboard/ must serve the built frontend, not its source."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import server


@pytest.fixture
def build(tmp_path):
    """A folder for the build output and a client for an app serving it."""
    folder = tmp_path / "dist"
    app = FastAPI()
    app.mount("/dashboard", server.DashboardFiles(folder))
    return folder, TestClient(app)


def _write_build(folder):
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<script src='./assets/app.js'></script>", encoding="utf-8")
    (folder / "assets" / "app.js").write_text("run()", encoding="utf-8")


def test_serves_the_built_page_and_its_assets(build):
    folder, client = build
    _write_build(folder)
    # Relative asset paths only resolve under the trailing-slash URL.
    page = client.get("/dashboard")
    assert (page.status_code, page.url.path) == (200, "/dashboard/")
    assert "./assets/app.js" in page.text
    assert client.get("/dashboard/assets/app.js").text == "run()"


def test_explains_how_to_build_when_there_is_no_build(build):
    _, client = build
    page = client.get("/dashboard/")
    assert page.status_code == 503
    assert "npm run build" in page.text


def test_build_made_after_startup_is_picked_up(build):
    folder, client = build
    assert client.get("/dashboard/").status_code == 503
    _write_build(folder)
    assert client.get("/dashboard/").status_code == 200


def test_app_serves_dist_and_never_the_source(rig):
    assert server.FRONTEND_DIR.parts[-2:] == ("frontend", "dist")
    for path in ("src/main.tsx", "package.json", "vite.config.ts"):
        assert rig.client.get(f"/dashboard/{path}").status_code in (404, 503)
    assert rig.client.get("/dashboard/stats").status_code == 200
