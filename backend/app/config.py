from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    demo_mode: bool = True
    enable_annual_plan: bool = False  # Feature flag: OFF in demo
    enable_real_payments: bool = False
    dev_show_otp: bool = True
    campus_name: str = "Amrita Vishwa Vidyapeetham, Amritapuri"
    campus_lat: float = 9.0938
    campus_lon: float = 76.4919
    timezone: str = "Asia/Kolkata"
    cutoff_hour_ist: int = 21
    prep_buffer_multiplier: float = 1.05
    session_secret: str = "dev-only-change-in-production"

    # 1. PostgreSQL (source of truth) — defaults to local SQLite file when Docker Postgres is absent
    database_url: str = "sqlite:///./campus_meal_pass.db"

    # 2. MongoDB
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "campus_meal_pass"

    # 3. Redis
    redis_url: str = "redis://localhost:6379/0"

    # 4. Elasticsearch
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_index_kitchens: str = "cmp_kitchens"
    elasticsearch_index_dishes: str = "cmp_dishes"

    # 5. Cassandra
    cassandra_hosts: str = "localhost"
    cassandra_port: int = 9042
    cassandra_keyspace: str = "campus_meal_pass"

    # 6. Qdrant + FastEmbed
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "cmp_dishes_v1"
    fastembed_model: str = "BAAI/bge-small-en-v1.5"
    enable_fastembed: bool = False

    # Swiggy Food MCP
    mcp_provider: str = "mock"  # "mock" | "swiggy"
    swiggy_mcp_food_url: str = "https://mcp.swiggy.com/food"
    swiggy_mcp_bearer_token: str = ""
    mcp_allow_real_orders: bool = False

    # Optional external API key slots (NEVER commit real secrets; mock active when empty)
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    sms_provider: str = "mock"
    msg91_auth_key: str = ""
    twilio_account_sid: str = ""
    email_provider: str = "mock"
    resend_api_key: str = ""
    google_maps_api_key: str = ""
    cloudinary_cloud_name: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""

    # Outbox worker
    outbox_poll_interval_seconds: float = 1.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
