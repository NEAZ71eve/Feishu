from app.feishu.mock import MockProvider
from app.models import SyncFolder
from app.services.auth_service import login_with_code, make_token
from app.services.bot_service import handle_message
from app.services.search_service import search
from app.services.sync_service import sync_contacts, sync_folder_docs
from app.config import get_settings


def test_happy_path(db_session):
    provider = MockProvider()
    settings = get_settings()

    # 1. 通讯录同步
    sync_contacts(db_session, provider)
    # 2. 绑定文件夹并同步文档
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, provider, "root")
    # 3. 登录
    user = login_with_code(db_session, provider, "code")
    token = make_token(user, settings)
    assert token
    # 4. 检索
    hits = search(db_session, "请假", user.dept_id)
    assert any("请假" in h.title for h in hits)
    # 5. 机器人问答
    card = handle_message(db_session, provider, "u1", "请假")
    assert "请假流程" in str(card)
