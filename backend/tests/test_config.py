from kubeopt.config import Settings, get_settings


def test_defaults_when_nothing_is_set(monkeypatch):
    monkeypatch.delenv("KUBEOPT_LOG_LEVEL", raising=False)
    settings = Settings(_env_file=None)
    assert settings.app_name == "KubeOpt"
    assert settings.log_level == "INFO"


def test_env_var_overrides_default(monkeypatch):
    monkeypatch.setenv("KUBEOPT_LOG_LEVEL", "DEBUG")
    assert Settings().log_level == "DEBUG"


def test_database_url_uses_psycopg_driver():
    assert get_settings().database_url.startswith("postgresql+psycopg://")
