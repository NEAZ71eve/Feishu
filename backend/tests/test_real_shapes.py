from datetime import datetime
from unittest.mock import patch

from app.feishu.real import RealProvider
from app.config import Settings


def _settings():
    return Settings(feishu_mode="real", feishu_app_id="ai", feishu_app_secret="as",
                    jwt_secret="strong-secret")


def test_real_list_folder_docs_converts_epoch_to_iso():
    p = RealProvider(_settings())
    p._tenant_token = "fake-tenant-token"  # bypass incidental auth POST; test only patches httpx.get
    fake = {
        "data": {
            "files": [
                {"token": "tokA", "type": "docx", "name": "A",
                 "modified_time": "1717200000"},
                {"token": "tokB", "type": "sheet", "name": "B",
                 "modified_time": "1717300000000"},  # 毫秒
            ]
        }
    }
    with patch("app.feishu.real.httpx.get") as g:
        g.return_value.json.return_value = fake
        g.return_value.raise_for_status.return_value = None
        metas = p.list_folder_docs("fld")
    assert metas[0].updated_at == datetime.utcfromtimestamp(1717200000).isoformat()
    assert metas[1].updated_at == datetime.utcfromtimestamp(1717300000).isoformat()
    # ingest_service 能 fromisoformat 解析（不抛）
    parsed = datetime.fromisoformat(metas[0].updated_at)
    assert parsed.year == 2024
