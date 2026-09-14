from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Board = Literal["課業討論", "考古專區", "心情抒發", "瞎聊", "求職", "留學"]
BOARDS: tuple[Board, ...] = ("課業討論", "考古專區", "心情抒發", "瞎聊", "求職", "留學")


class PostCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    board: Board
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=10000)


class PostOut(BaseModel):
    id: int
    board: Board
    title: str
    content: str
    author: str
    is_demo: bool
    created_at: datetime
