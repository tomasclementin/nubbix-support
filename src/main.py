from dotenv import load_dotenv
from src.config import load_settings
from src.providers.factory import build_router
from src.providers.models import Message

load_dotenv()
router = build_router(load_settings())
