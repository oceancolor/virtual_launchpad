"""Server configuration. Secrets come from environment / .env only."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent  # server/
REPO_ROOT = ROOT.parent                        # repository root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = ROOT / "data"
    workspace_dir: Path = REPO_ROOT
    shimokawa_ogg: Path | None = None  # VLP_SHIMOKAWA_OGG, optional local original audio
    host: str = "127.0.0.1"
    port: int = 8000

    hy_api_key: str = ""
    hy_base_url: str = ""
    hy_model: str = "hy4.1-flash"

    hunyuan_image_api_key: str = ""
    hunyuan_image_base_url: str = ""
    hunyuan_image_model: str = "hunyuan-image-3.5"

    api_token: str = ""

    # Optional stage cue outputs (disabled unless hosts are set)
    osc_host: str = ""
    osc_port: int = 9000
    dmx_host: str = ""
    dmx_port: int = 6454  # Art-Net default

    @property
    def projects_dir(self) -> Path:
        return self.data_dir / "projects"

    @property
    def stems_dir(self) -> Path:
        return self.data_dir / "stems"

    @property
    def themes_dir(self) -> Path:
        return self.data_dir / "themes"

    @property
    def bundles_dir(self) -> Path:
        return self.data_dir / "bundles"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"


settings = Settings()
for _d in (settings.projects_dir, settings.stems_dir, settings.themes_dir, settings.bundles_dir, settings.uploads_dir):
    _d.mkdir(parents=True, exist_ok=True)
