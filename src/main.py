from dotenv import load_dotenv
from src.providers.models import Message
from src.bootstrap import build_provider

load_dotenv()
router = build_provider()
print(router.complete([Message("user", "Decí hola en una palabra.")]))
