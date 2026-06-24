from pydantic import BaseModel


class FolderIn(BaseModel):
    feishu_folder_token: str
    name: str = ""


class VisibleDeptsIn(BaseModel):
    visible_dept_ids: list[int]


class FolderOut(BaseModel):
    id: int
    feishu_folder_token: str
    name: str
    enabled: bool
