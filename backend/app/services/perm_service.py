from app.models import Document


def can_view(doc: Document, user_dept_id: int | None) -> bool:
    """空 visible_dept_ids = 全员可见；否则用户部门须在列表内。"""
    if not doc.visible_dept_ids:
        return True
    if user_dept_id is None:
        return False
    return user_dept_id in doc.visible_dept_ids
