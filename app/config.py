from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AMO Aviation Ops API"
    app_version: str = "0.1.0"
    host: str = "0.0.0.0"
    port: int = 8090

    # Upstream: 항공기상청 항공날씨 (global.amo.go.kr)
    amo_base_url: str = "https://global.amo.go.kr"
    amo_timeout_seconds: float = 30.0
    amo_user_agent: str = (
        "Mozilla/5.0 (compatible; amo-aviation-ops-api/0.1; +https://github.com/)"
    )
    amo_referer: str = "https://global.amo.go.kr/index.do"

    # PDF 본문 추출 시 페이지 상한
    pdf_max_pages: int = 8


settings = Settings()
