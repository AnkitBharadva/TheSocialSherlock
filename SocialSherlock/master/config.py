"""
Dynamic Configuration Manager for Trinetra Master Orchestrator.
Supports hot-reloading, environment overrides, and JSON disk persistence.
"""

from __future__ import annotations
import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

from master.models import MasterConfigModel

load_dotenv()
logger = logging.getLogger("trinetra.master.config")

CONFIG_FILE_PATH = Path("D:/trinetra/data/master_config.json")


class MasterConfigManager:
    """Singleton configuration manager with persistence and runtime updates."""

    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or CONFIG_FILE_PATH
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config = self._load()

    def _load(self) -> MasterConfigModel:
        """Load configuration from disk or initialize with environment defaults."""
        data: Dict[str, Any] = {}
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read {self.config_path}, falling back to defaults: {e}")

        # Environment variable overrides
        env_mappings = {
            "NEWS_AGENT_URL": "news_agent_url",
            "OSAM_URL": "osam_url",
            "MASTER_PORT": "master_port",
            "GROQ_API_KEY": "groq_api_key",
            "NEWSAPI_KEY": "newsapi_key",
            "BRAVE_SEARCH_API_KEY": "brave_search_api_key",
            "LLM_PROVIDER": "llm_provider",
            "GROQ_MODEL": "groq_model",
            "OLLAMA_MODEL": "ollama_model",
            "OLLAMA_BASE_URL": "ollama_base_url",
        }
        for env_key, model_key in env_mappings.items():
            val = os.getenv(env_key)
            if val and model_key not in data:
                if model_key == "master_port":
                    try:
                        data[model_key] = int(val)
                    except ValueError:
                        pass
                else:
                    data[model_key] = val

        cfg = MasterConfigModel(**data)
        Path(cfg.manifest_dir).mkdir(parents=True, exist_ok=True)
        return cfg

    @property
    def current(self) -> MasterConfigModel:
        return self._config

    def save(self, updates: Dict[str, Any]) -> MasterConfigModel:
        """Update active configuration and persist to disk."""
        current_dict = self._config.model_dump()
        current_dict.update(updates)
        new_config = MasterConfigModel(**current_dict)
        
        # Save to disk
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(new_config.model_dump(), f, indent=2)
            
        self._config = new_config
        Path(self._config.manifest_dir).mkdir(parents=True, exist_ok=True)
        logger.info(f"Master configuration updated and persisted to {self.config_path}")
        return self._config

    def reset_defaults(self) -> MasterConfigModel:
        """Reset configuration to initial defaults."""
        default_cfg = MasterConfigModel()
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(default_cfg.model_dump(), f, indent=2)
        self._config = default_cfg
        return self._config


# Global configuration instance
master_config_mgr = MasterConfigManager()
