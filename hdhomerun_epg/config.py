from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HDHOMERUN_", env_file=".env")

    host: str = "hdhomerun.local"
    epg_days: int = 4
    epg_hours: int = 2
    output_filename: str = "epg.xml"
    debug_mode: str = "on"
    cache_db_path: str = "epg_cache.db"
    cache_ttl_seconds: int = 86400  # 24 Hours
    cache_enabled: bool = True
    # Synthesize an onscreen <episode-num> for Sports airings that have none, so
    # Plex stops typing them as title-keyed movies. Off by default.
    sports_episode_inject: bool = False
    # Comma-separated titles treated as Sports even without a Sports category.
    sports_episode_titles: str = "NFL Football,College Football"


settings = Settings()
