"""
Configuration module for Data Contract Agent.
Loads environment variables and provides config access.
"""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class DatabaseConfig:
    """Database connection configuration."""
    host: str = os.getenv("DATABASE_HOST", "localhost")
    port: int = int(os.getenv("DATABASE_PORT", "5432"))
    name: str = os.getenv("DATABASE_NAME", "hackdb")
    user: str = os.getenv("DATABASE_USER", "hack")
    password: str = os.getenv("DATABASE_PASSWORD", "pass")

    @property
    def connection_string(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"


@dataclass
class GeminiConfig:
    """Google Gemini API configuration."""
    api_key: str = os.getenv("GEMINI_API_KEY", "")
    model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


@dataclass
class AgentConfig:
    """Agent behavior configuration."""
    mode: str = os.getenv("AGENT_MODE", "manual")  # 'manual' or 'auto'
    check_interval: int = int(os.getenv("CHECK_INTERVAL_SECONDS", "30"))


# Global config instances
db_config = DatabaseConfig()
gemini_config = GeminiConfig()
agent_config = AgentConfig()
