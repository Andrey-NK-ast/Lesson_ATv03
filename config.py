import os
from dotenv import load_dotenv

load_dotenv()

# Токен Telegram бота (получите у @BotFather)
BOT_TOKEN = os.getenv('BOT_TOKEN', '')

# База данных
DATABASE_NAME = 'recipes_bot.db'

# TheMealDB API (бесплатный, не требует ключа)
MEALDB_API_BASE = 'https://www.themealdb.com/api/json/v1/1'
