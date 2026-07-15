from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    AZURE_OPENAI_API_KEY: str
    AZURE_OPENAI_ENDPOINT: str
    AZURE_OPENAI_DEPLOYMENT: str = "gpt-4.1"
    AZURE_OPENAI_VERSION: str = "2025-04-01-preview"
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/investment_advisor"
    SERPER_API_KEY: str = ""

    # Fallback LLM (Anthropic Claude) — used when Azure OpenAI fails. Optional.
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-4-6"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
