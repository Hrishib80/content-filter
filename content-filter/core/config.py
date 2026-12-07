import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = BASE_DIR / "browser_profile"
DB_PATH = str(BASE_DIR / "data" / "posts.db")


def _load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


_load_env()

API_URL = "https://freellm-rho.vercel.app/v1/chat/completions"
API_KEY = os.environ.get("FREELLM_API_KEY", "")
MODEL = "free-router"

HEADLESS = os.environ.get("CF_HEADLESS", "0") == "1"

SCORE_THRESHOLD = 9

INTERESTS = [
    "LLM inference",
    "AI agents",
    "AI infrastructure",
    "vLLM",
    "inference optimization",
    "GPUs",
    "AWS / Bedrock",
    "real-time voice AI",
    "open-source AI projects",
    "startup launches",
    "YC startups",
    "technically novel products",
    "papers with practical implications",
]

NOT_INTERESTED = [
    "generic AI news",
    "marketing posts",
    "engagement bait",
    "crypto",
    "celebrity content",
    "political arguments",
    "vague hype about AI changing everything",
]

BLOCK_KEYWORDS = ["giveaway", "crypto", "nft", "airdrop"]
MIN_TEXT_LEN = 15
