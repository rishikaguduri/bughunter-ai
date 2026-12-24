from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./bughunter.db"
    redis_url: str = "redis://localhost:6379/0"
    task_mode: str = "local"
    admin_token: str = ""
    allowed_hosts: str = ""
    allowed_repositories: str = ""
    github_token: str = ""
    ai_provider: str = "off"
    ai_api_key: str = ""
    ai_model: str = ""
    chromium_path: str = ""
    public_demo: bool = True

    @property
    def hosts(self):
        return {x.strip().lower() for x in self.allowed_hosts.split(",") if x.strip()}

    @property
    def repositories(self):
        return {
            x.strip().lower() for x in self.allowed_repositories.split(",") if x.strip()
        }


settings = Settings()
