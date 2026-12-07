import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "../../../.env"))

DATABASE_URL = os.getenv(
    "FASTAPI_DATABASE_URL",
    f"postgresql+psycopg://{os.getenv('POSTGRES_USER', 'secureshield')}:{os.getenv('POSTGRES_PASSWORD', 'change_me_in_local_env')}@localhost:{os.getenv('POSTGRES_PORT', '5432')}/{os.getenv('POSTGRES_DB', 'secureshield')}",
)
JWT_SECRET = os.getenv("JWT_SECRET", "change_me_to_a_long_random_256_bit_secret_key_for_local_dev_only")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = 1440
