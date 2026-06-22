from app.config import get_settings


def test_default_feishu_mode_is_mock():
    s = get_settings()
    assert s.feishu_mode == "mock"


def test_super_admin_ids_parses_csv():
    s = get_settings()
    # default empty -> []
    assert s.super_admin_ids == []
