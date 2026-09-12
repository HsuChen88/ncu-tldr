from pydantic import BaseModel, ConfigDict, Field


class PostCommentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", populate_by_name=True)
    content: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = Field(alias="parentId", default=None, ge=1)
