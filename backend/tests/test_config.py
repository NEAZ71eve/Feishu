from app.config import get_settings


def test_default_feishu_mode_is_mock():
    s = get_settings()
    assert s.feishu_mode == "mock"


def test_super_admin_ids_parses_csv():
    s = get_settings()
    # default empty -> []
    assert s.super_admin_ids == []


def test_cors_origin_list_parses_comma_separated():
    from app.config import Settings
    s = Settings(cors_origins="http://a.local, http://b.local ,")
    assert s.cors_origin_list == ["http://a.local", "http://b.local"]


def test_cors_origin_list_default_is_frontend():
    from app.config import Settings
    s = Settings()
    assert s.cors_origin_list == ["http://localhost:5173"]
