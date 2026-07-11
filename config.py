"""
Central configuration for the Bantay Basura backend.
Values are pulled from environment variables (see .env.example).
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Supabase
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")

    # Flask
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-key-change-me")
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

    # Optional: external LLM used to broaden the chatbot beyond its
    # rule-based knowledge base. The chatbot works fully offline without this.
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
    CHATBOT_MODEL = os.environ.get("CHATBOT_MODEL", "claude-sonnet-4-6")

    # LGU identity — change these to match the deploying municipality/city
    LGU_NAME = os.environ.get("LGU_NAME", "Municipality of San Isidro")
    LGU_PROVINCE = os.environ.get("LGU_PROVINCE", "Nueva Ecija")
    LGU_REGION = os.environ.get("LGU_REGION", "Region III – Central Luzon")
    # Used to pin this LGU on the "Philippines — National IWM Context" map.
    # Defaults are San Isidro, Nueva Ecija's approximate coordinates.
    LGU_LAT = float(os.environ.get("LGU_LAT", "15.4864"))
    LGU_LNG = float(os.environ.get("LGU_LNG", "120.9982"))
