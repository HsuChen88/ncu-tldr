from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Board = Literal["校園生活", "選課討論", "課業交流", "閒聊"]
BOARDS: tuple[Board, ...] = ("校園生活", "選課討論", "課業交流", "閒聊")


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
