from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider, require_admin
from app.feishu.base import FeishuProvider
from app.models import Document, SyncFolder, User
from app.schemas.admin import FolderIn, FolderOut, VisibleDeptsIn
from app.services.sync_service import sync_folder_docs

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/folders", response_model=FolderOut)
def add_folder(
    body: FolderIn,
    db: Session = Depends(get_db),
    provider: FeishuProvider = Depends(get_provider),
    _: User = Depends(require_admin),
):
    row = SyncFolder(feishu_folder_token=body.feishu_folder_token, name=body.name)
    db.add(row)
    db.commit()
    db.refresh(row)
    # 绑定后立即同步一次，无需等待 30 分钟定时任务。
    sync_folder_docs(db, provider, row.feishu_folder_token)
    return FolderOut(id=row.id, feishu_folder_token=row.feishu_folder_token,
                     name=row.name, enabled=row.enabled)


@router.get("/folders", response_model=list[FolderOut])
def list_folders(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return [FolderOut(id=f.id, feishu_folder_token=f.feishu_folder_token,
                      name=f.name, enabled=f.enabled) for f in db.query(SyncFolder).all()]


@router.put("/documents/{doc_id}/visible")
def set_visible(
    doc_id: int,
    body: VisibleDeptsIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    doc = db.query(Document).get(doc_id)
    if doc is None:
        from fastapi import HTTPException, status
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    doc.visible_dept_ids = body.visible_dept_ids
    db.commit()
    return {"ok": True}
