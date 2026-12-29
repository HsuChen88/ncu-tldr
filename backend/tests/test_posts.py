import uuid

import pytest
from pydantic import ValidationError

from app.core.security import create_access_token
from app.models.user import User
from app.schemas.post import PostCreate


@pytest.mark.parametrize(
    "change", [{"title": "  "}, {"content": "\n "}, {"board": "unknown"}, {"title": "x" * 121}, {"content": "x" * 10001}, {"is_demo": True}]
)
def test_invalid_post_input(change):
    with pytest.raises(ValidationError):
        PostCreate(**({"board": "瞎聊", "title": "Title", "content": "Content"} | change))


@pytest.mark.usefixtures("enabled_forum_routes")
@pytest.mark.asyncio
async def test_create_requires_auth(client):
    response = await client.post("/api/v1/posts", json={"board": "瞎聊", "title": "Title", "content": "Content"})
    assert response.status_code == 401


@pytest.mark.usefixtures("enabled_forum_routes")
@pytest.mark.asyncio
async def test_post_roundtrip_filter_pagination_and_validation(client, db):
    user = User(email=f"forum-{uuid.uuid4()}@example.invalid", hashed_password="not-a-real-password", display_name="Forum tester")
    db.add(user)
    await db.commit()
    client.cookies.set("access_token", create_access_token(str(user.id)))
    created = []
    for board in ("課業討論", "瞎聊", "瞎聊"):
        response = await client.post(
            "/api/v1/posts", json={"board": board, "title": " Hello ", "content": "<script>alert(1)</script>\n第二段"}
        )
        assert response.status_code == 201
        post = response.json()
        assert post["author"] == "Forum tester"
        assert post["title"] == "Hello"
        assert post["is_demo"] is False
        assert "user_id" not in post and "email" not in post
        created.append(post)
    client.cookies.clear()
    response = await client.get(f"/api/v1/posts/{created[0]['id']}")
    assert response.status_code == 200
    assert response.json() == created[0]
    response = await client.get("/api/v1/posts", params={"board": "瞎聊", "limit": 1})
    assert response.json()[0]["id"] == created[2]["id"]
    response = await client.get("/api/v1/posts", params={"board": "瞎聊", "limit": 1, "offset": 1})
    assert response.json()[0]["id"] == created[1]["id"]
    response = await client.get("/api/v1/posts", params={"q": " 第二段 "})
    assert {post["id"] for post in response.json()} == {post["id"] for post in created}
    response = await client.get("/api/v1/posts", params={"board": "瞎聊", "q": "hell"})
    assert [post["id"] for post in response.json()] == [created[2]["id"], created[1]["id"]]
    assert (await client.get("/api/v1/posts", params={"q": "%"})).json() == []
    assert (await client.get("/api/v1/posts", params={"q": "x" * 101})).status_code == 422
    assert (await client.get("/api/v1/posts/2147483647")).status_code == 404
    assert (await client.get("/api/v1/posts", params={"limit": 100})).status_code == 422
    assert (await client.get("/api/v1/posts", params={"board": "unknown"})).status_code == 422
    assert (await client.get("/api/v1/posts/boards")).json() == ["課業討論", "考古專區", "心情抒發", "瞎聊", "求職", "留學"]
