from main import app


def test_forum_routes_are_not_registered():
    assert not any(getattr(route, "path", "").startswith("/api/v1/posts") for route in app.routes)
