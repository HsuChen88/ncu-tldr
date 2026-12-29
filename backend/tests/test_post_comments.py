import uuid

import pytest

from app.core.security import create_access_token
from app.models.user import User


async def make_user(db, name: str) -> User:
    user = User(email=f"forum-comment-{uuid.uuid4()}@example.invalid", hashed_password="synthetic", display_name=name)
    db.add(user)
    await db.commit()
    return user


def login(client, user: User) -> None:
    client.cookies.set("access_token", create_access_token(str(user.id)))


@pytest.mark.usefixtures("enabled_forum_routes")
@pytest.mark.asyncio
async def test_post_comments_roundtrip_and_ownership(client, db):
    author = await make_user(db, "Author")
    other = await make_user(db, "Other")
    login(client, author)
    first_post = (await client.post("/api/v1/posts", json={"board": "瞎聊", "title": "First", "content": "Body"})).json()["id"]
    second_post = (await client.post("/api/v1/posts", json={"board": "瞎聊", "title": "Second", "content": "Body"})).json()["id"]
    base = f"/api/v1/posts/{first_post}/comments"
    root_response = await client.post(base, json={"content": "  Root  "})
    assert root_response.status_code == 201
    root = root_response.json()
    assert root["content"] == "Root" and root["canDelete"] is True
    reply_response = await client.post(base, json={"content": "Reply", "parentId": root["id"]})
    assert reply_response.status_code == 201
    reply = reply_response.json()
    assert reply["parentId"] == root["id"]
    assert (await client.post(f"/api/v1/posts/{second_post}/comments", json={"content": "Bad", "parentId": root["id"]})).status_code == 404
    assert (await client.get(f"/api/v1/posts/{second_post}/comments")).json() == []
    assert (await client.post(base, json={"content": "  "})).status_code == 422
    assert (await client.post(base, json={"content": "x" * 2001})).status_code == 422
    assert (await client.post(base, json={"content": "bad", "parentId": 999999})).status_code == 404

    like = await client.post(f"{base}/{root['id']}/react", json={"reaction": "like"})
    assert like.json() == {"likes": 1, "dislikes": 0, "user_reaction": "like"}
    assert (await client.get(base)).json()[0]["userReaction"] == "like"
    unlike = await client.post(f"{base}/{root['id']}/react", json={"reaction": "like"})
    assert unlike.json() == {"likes": 0, "dislikes": 0, "user_reaction": None}
    dislike = await client.post(f"{base}/{root['id']}/react", json={"reaction": "dislike"})
    assert dislike.json()["dislikes"] == 1
    switched = await client.post(f"{base}/{root['id']}/react", json={"reaction": "like"})
    assert switched.json()["likes"] == 1 and switched.json()["dislikes"] == 0
    assert (await client.post(f"/api/v1/posts/{second_post}/comments/{root['id']}/react", json={"reaction": "like"})).status_code == 404

    login(client, other)
    assert (await client.get(base)).json()[0]["canDelete"] is False
    assert (await client.delete(f"{base}/{root['id']}")).status_code == 404
    login(client, author)
    assert (await client.delete(f"{base}/{root['id']}")).status_code == 204
    rows = (await client.get(base)).json()
    assert rows[0]["content"] == "此留言已刪除"
    assert rows[0]["user"] == "Anonymous" and rows[0]["likes"] == 0
    assert rows[1]["content"] == "Reply" and rows[1]["parentId"] == root["id"]
    assert (await client.post(base, json={"content": "Bad", "parentId": root["id"]})).status_code == 404
    assert (await client.post(f"{base}/{root['id']}/react", json={"reaction": "like"})).status_code == 404

    client.cookies.clear()
    assert (await client.get(base)).status_code == 200
    assert (await client.post(base, json={"content": "Guest"})).status_code == 401
    assert (await client.post(f"{base}/{reply['id']}/react", json={"reaction": "like"})).status_code == 401
    assert (await client.delete(f"{base}/{reply['id']}")).status_code == 401
    assert (await client.get("/api/v1/posts/2147483647/comments")).status_code == 404
