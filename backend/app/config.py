"""
App settings, loaded from environment variables / the .env file.

LEARN: Never hard-code secrets (API keys, passwords) in code.
Code goes to GitHub; secrets stay in .env on your machine, which .gitignore
blocks from being committed. pydantic-settings reads them for us and
checks the types.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"
    frontend_url: str = "http://localhost:3000"

    # Filled from .env - empty default so the app still starts on Day 1
    gemini_api_key: str = ""
    admin_key: str = ""  # the shop owner's secret key for uploading documents. Empty = uploads OFF.
    chat_model: str = "gemini-3.8-flash"  # the main model that WRITES answers
    backup_chat_model: str = "gemini-3.5-flash-lite"  # used when the main model is busy or down
    database_url: str = "postgresql://assistant:assistant@localhost:5445/assistant"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
