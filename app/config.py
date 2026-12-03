from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AgentGate MCP Security & FinOps Gateway"
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    default_language: str = "en"

    database_url: str = "sqlite:///./agentgate.db"
    db_schema: str = "agentgate"

    master_admin_key: str = "ag_admin_secret_key_change_me"
    api_key_salt: str = "change_this_random_salt_in_production"
    default_daily_budget_usd: float = 10.0
    default_monthly_budget_usd: float = 200.0
    default_rate_limit_per_min: int = 60
    loop_detection_window_sec: int = 30
    loop_detection_max_repeats: int = 5

    input_token_cost_per_1k: float = 0.003
    output_token_cost_per_1k: float = 0.015
    sql_row_scan_cost_per_1k: float = 0.001

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
