from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "API Consulta Facturas Alcanos"
    app_version: str = "1.0.0"

    # http | browser | auto
    alcanos_engine: str = "auto"
    alcanos_base_url: str = "https://pagosvirtuales.alcanosesp.com/"
    alcanos_list_url: str = "https://pagosvirtuales.alcanosesp.com/list.php"
    alcanos_timeout_seconds: float = 180.0
    consulta_timeout_seconds: float = 180.0

    api_key: str = ""
    cors_origins: str = "*"

    recaptcha_site_key: str = "6LfODKUhAAAAAAb2NGE9t6sggMoqJnnbHAfLDEPQ"
    recaptcha_action: str = "list"

    captcha_solver: str = "capsolver"
    captcha_api_key: str = (
        "CAP-9C9E0955D64BF5962F13F349B6E31EFB5CF059E21CDBE8C9D507F246E33245B8"
    )
    captcha_fallback: str = "capsolver"
    captcha_min_score: float = 0.9
    captcha_task_type: str = "ReCaptchaV3M1TaskProxyLess"


settings = Settings()
