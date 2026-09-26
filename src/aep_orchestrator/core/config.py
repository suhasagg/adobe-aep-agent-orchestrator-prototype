from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    env: str = 'dev'
    database_url: str = 'sqlite+aiosqlite:///./orchestrator.db'
    llm_provider: str = 'mock'
    llm_endpoint: str = ''
    llm_api_key: str = ''
    aep_base_url: str = 'https://platform.adobe.io'
    aep_access_token: str = ''
    aep_api_key: str = ''
    aep_org_id: str = ''
    aep_sandbox_name: str = 'prod'
    require_approval_for_writes: bool = True
    max_plan_steps: int = 12
    max_parallel_steps: int = 4
    request_timeout_seconds: int = 30

settings = Settings()
