import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ContextTypes
)
from config import BOT_TOKEN, DATABASE_NAME, MEALDB_API_BASE
from database import Database
from api_client import MealDBClient

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Инициализация
db = Database(DATABASE_NAME)
api_client = MealDBClient(MEALDB_API_BASE)


def format_recipe_text(meal: dict, ingredients: list = None) -> str:
    """Форматирование текста рецепта"""
    if ingredients is None:
        ingredients = api_client.parse_ingredients(meal)
    
    text = f"🍽 <b>{meal['strMeal']}</b>\n\n"
    
    # Ингредиенты
    if ingredients:
        text += "📋 <b>Ингредиенты:</b>\n"
        for ing in ingredients:
            if ing['ingredient']:
                measure = ing['measure'] if ing['measure'] else ''
                text += f"• {ing['ingredient']} {measure}\n"
        text += "\n"
    
    # Инструкции
    if meal.get('strInstructions'):
        instructions = meal['strInstructions'][:1000]  # Ограничение длины
        if len(meal.get('strInstructions', '')) > 1000:
            instructions += "..."
        text += f"📝 <b>Инструкции:</b>\n{instructions}\n"
    
    # Видеорецепт
    if meal.get('strYoutube'):
        text += f"\n🎥 <b>Видеорецепт:</b> {meal['strYoutube']}"
    
    return text


def create_main_menu() -> InlineKeyboardMarkup:
    """Создать главное меню"""
    keyboard = [
        [InlineKeyboardButton("🔍 Поиск рецептов", callback_data='search')],
        [InlineKeyboardButton("⭐ Мои рецепты", callback_data='favorites')]
    ]
    return InlineKeyboardMarkup(keyboard)


def create_recipe_keyboard(meal_id: str, user_id: int, is_favorite: bool = False) -> InlineKeyboardMarkup:
    """Создать клавиатуру для рецепта"""
    keyboard = []
    
    if is_favorite:
        keyboard.append([InlineKeyboardButton("❌ Удалить из избранного", callback_data=f'remove_{meal_id}')])
    else:
        keyboard.append([InlineKeyboardButton("⭐ Добавить в избранное", callback_data=f'add_{meal_id}')])
    
    # Кнопки рейтинга (только для избранных)
    if is_favorite:
        rating_row = []
        for i in range(1, 6):
            rating_row.append(InlineKeyboardButton(f"{i}⭐", callback_data=f'rate_{meal_id}_{i}'))
        keyboard.append(rating_row)
    
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_menu')])
    
    return InlineKeyboardMarkup(keyboard)


def create_favorites_keyboard(favorites: list) -> InlineKeyboardMarkup:
    """Создать клавиатуру для списка избранных"""
    keyboard = []
    
    for fav in favorites:
        rating_stars = "⭐" * fav.get('rating', 0)
        button_text = f"{fav['strMeal']} {rating_stars}"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f'fav_{fav["idMeal"]}')])
    
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_menu')])
    
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    welcome_text = (
        f"Привет, {user.first_name}! 👋\n\n"
        "Я помогу тебе найти рецепты блюд с помощью TheMealDB API.\n\n"
        "Выбери действие:"
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=create_main_menu(),
        parse_mode='HTML'
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    data = query.data
    
    if data == 'search':
        await query.edit_message_text(
            "🔍 Введите название блюда для поиска:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_menu')]])
        )
        context.user_data['state'] = 'searching'
        return
    
    elif data == 'favorites':
        favorites = db.get_favorites(user_id)
        
        if not favorites:
            await query.edit_message_text(
                "⭐ У вас пока нет избранных рецептов.\n\n"
                "Добавьте рецепты в избранное, чтобы они здесь появились!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_menu')]])
            )
            return
        
        keyboard = create_favorites_keyboard(favorites)
        text = f"⭐ <b>Мои избранные рецепты</b> ({len(favorites)}):\n\n"
        text += "Рецепты отсортированы по рейтингу (5⭐ сверху).\n"
        text += "Выберите рецепт для просмотра:"
        
        await query.edit_message_text(
            text,
            reply_markup=keyboard,
            parse_mode='HTML'
        )
        return
    
    elif data.startswith('fav_'):
        meal_id = data.replace('fav_', '')
        favorites = db.get_favorites(user_id)
        meal_data = next((m for m in favorites if m['idMeal'] == meal_id), None)
        
        if not meal_data:
            # Если не найдено в избранном, получаем из API
            meal_data = api_client.get_meal_by_id(meal_id)
            if meal_data:
                ingredients = api_client.parse_ingredients(meal_data)
                meal_data['ingredients'] = ingredients
        else:
            # Данные из БД - парсим ingredients из строки
            if isinstance(meal_data.get('ingredients'), str):
                ingredients_text = meal_data['ingredients']
                ingredients = []
                for line in ingredients_text.split('\n'):
                    if line.strip():
                        if ':' in line:
                            parts = line.split(':', 1)
                            ingredients.append({
                                'ingredient': parts[0].strip(),
                                'measure': parts[1].strip()
                            })
                        else:
                            ingredients.append({
                                'ingredient': line.strip(),
                                'measure': ''
                            })
                meal_data['ingredients'] = ingredients
            elif not meal_data.get('ingredients'):
                ingredients = []
                meal_data['ingredients'] = ingredients
        
        if meal_data:
            ingredients = meal_data.get('ingredients', [])
            
            # Формируем объект для format_recipe_text
            display_meal = {
                'strMeal': meal_data.get('strMeal', ''),
                'strInstructions': meal_data.get('strInstructions', ''),
                'strYoutube': meal_data.get('strYoutube', '')
            }
            
            text = format_recipe_text(display_meal, ingredients)
            
            # Проверяем, есть ли рейтинг
            rating = meal_data.get('rating', 0)
            if rating > 0:
                text += f"\n\n⭐ Рейтинг: {'⭐' * rating}"
            
            is_favorite = db.is_favorite(user_id, meal_id)
            keyboard = create_recipe_keyboard(meal_id, user_id, is_favorite)
            
            image_url = meal_data.get('strMealThumb', '')
            
            if image_url:
                await query.edit_message_media(
                    media=InputMediaPhoto(
                        media=image_url,
                        caption=text,
                        parse_mode='HTML'
                    ),
                    reply_markup=keyboard
                )
            else:
                await query.edit_message_text(
                    text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
        return
    
    elif data.startswith('add_'):
        meal_id = data.replace('add_', '')
        meal = api_client.get_meal_by_id(meal_id)
        
        if meal:
            ingredients = api_client.parse_ingredients(meal)
            meal['ingredients'] = ingredients
            db.add_favorite(user_id, meal)
            
            await query.answer("✅ Рецепт добавлен в избранное!")
            
            # Обновляем клавиатуру
            keyboard = create_recipe_keyboard(meal_id, user_id, True)
            text = format_recipe_text(meal, ingredients)
            
            image_url = meal.get('strMealThumb', '')
            if image_url:
                await query.edit_message_caption(
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
            else:
                await query.edit_message_text(
                    text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
        return
    
    elif data.startswith('remove_'):
        meal_id = data.replace('remove_', '')
        db.remove_favorite(user_id, meal_id)
        
        await query.answer("❌ Рецепт удалён из избранного")
        
        # Обновляем клавиатуру
        keyboard = create_recipe_keyboard(meal_id, user_id, False)
        
        # Получаем рецепт из API для отображения
        meal = api_client.get_meal_by_id(meal_id)
        if meal:
            ingredients = api_client.parse_ingredients(meal)
            text = format_recipe_text(meal, ingredients)
            
            image_url = meal.get('strMealThumb', '')
            if image_url:
                await query.edit_message_caption(
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
            else:
                await query.edit_message_text(
                    text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
        return
    
    elif data.startswith('rate_'):
        parts = data.split('_')
        meal_id = parts[1]
        rating = int(parts[2])
        
        # Сначала проверяем БД
        favorites = db.get_favorites(user_id)
        meal = next((m for m in favorites if m['idMeal'] == meal_id), None)
        
        # Если не в БД, получаем из API
        if not meal:
            meal = api_client.get_meal_by_id(meal_id)
            if meal:
                ingredients = api_client.parse_ingredients(meal)
                meal['ingredients'] = ingredients
                # Добавляем в избранное с рейтингом
                db.add_favorite(user_id, meal, rating)
        else:
            # Парсим ingredients из строки, если нужно
            if isinstance(meal.get('ingredients'), str):
                ingredients_text = meal['ingredients']
                ingredients = []
                for line in ingredients_text.split('\n'):
                    if line.strip():
                        if ':' in line:
                            parts_ing = line.split(':', 1)
                            ingredients.append({
                                'ingredient': parts_ing[0].strip(),
                                'measure': parts_ing[1].strip()
                            })
                        else:
                            ingredients.append({
                                'ingredient': line.strip(),
                                'measure': ''
                            })
                meal['ingredients'] = ingredients
        
        if meal:
            # Обновляем рейтинг в БД
            db.update_rating(user_id, meal_id, rating)
            
            await query.answer(f"✅ Рейтинг {rating}⭐ установлен!")
            
            # Обновляем отображение
            ingredients = meal.get('ingredients', [])
            display_meal = {
                'strMeal': meal.get('strMeal', ''),
                'strInstructions': meal.get('strInstructions', ''),
                'strYoutube': meal.get('strYoutube', '')
            }
            text = format_recipe_text(display_meal, ingredients)
            text += f"\n\n⭐ Рейтинг: {'⭐' * rating}"
            
            keyboard = create_recipe_keyboard(meal_id, user_id, True)
            
            image_url = meal.get('strMealThumb', '')
            if image_url:
                await query.edit_message_caption(
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
            else:
                await query.edit_message_text(
                    text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
        return
    
    elif data == 'back_to_menu':
        await query.edit_message_text(
            "Выбери действие:",
            reply_markup=create_main_menu()
        )
        context.user_data['state'] = None
        return


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    user_id = update.effective_user.id
    text = update.message.text.strip() if update.message.text else ""
    
    # Если пользователь в режиме поиска или просто вводит текст - ищем рецепты
    # Игнорируем команды
    if text and not text.startswith('/'):
        # Всегда ищем рецепты при вводе текста
        if text.lower() in ['отмена', 'cancel', '/start']:
            await update.message.reply_text(
                "Поиск отменён.",
                reply_markup=create_main_menu()
            )
            context.user_data['state'] = None
            return
        
        # Поиск рецептов
        search_msg = await update.message.reply_text("🔍 Ищу рецепты...")
        logger.info(f"Поиск рецептов по запросу: {text}")
        meals = api_client.search_meals(text)
        logger.info(f"Найдено рецептов: {len(meals) if meals else 0}")
        
        # Удаляем сообщение "Ищу рецепты..."
        try:
            await search_msg.delete()
        except:
            pass
        
        if not meals:
            await update.message.reply_text(
                f"😔 Рецепты по запросу '{text}' не найдены.\n\n"
                "Попробуйте другой запрос или вернитесь в меню.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_menu')]])
            )
            context.user_data['state'] = None
            return
        
        # Показываем первый результат (можно расширить для показа списка)
        meal = meals[0]
        logger.info(f"Обрабатываю рецепт: {meal.get('strMeal', 'Unknown')}")
        
        ingredients = api_client.parse_ingredients(meal)
        meal['ingredients'] = ingredients
        
        recipe_text = format_recipe_text(meal, ingredients)
        is_favorite = db.is_favorite(user_id, meal['idMeal'])
        keyboard = create_recipe_keyboard(meal['idMeal'], user_id, is_favorite)
        
        image_url = meal.get('strMealThumb', '')
        logger.info(f"URL изображения: {image_url}")
        
        if image_url:
            try:
                logger.info("Пытаюсь отправить фото...")
                await update.message.reply_photo(
                    photo=image_url,
                    caption=recipe_text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
                logger.info("Фото отправлено успешно")
            except Exception as e:
                logger.error(f"Ошибка при отправке фото: {e}")
                import traceback
                traceback.print_exc()
                # Если не удалось отправить фото, отправляем текст
                await update.message.reply_text(
                    recipe_text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
        else:
            logger.warning("URL изображения пустой, отправляю только текст")
            await update.message.reply_text(
                recipe_text,
                reply_markup=keyboard,
                parse_mode='HTML'
            )
        
        context.user_data['state'] = None
    else:
        # Если не в режиме поиска, показываем меню
        await update.message.reply_text(
            "Выбери действие из меню:",
            reply_markup=create_main_menu()
        )


def main():
    """Запуск бота"""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не установлен! Создайте файл .env и добавьте BOT_TOKEN=ваш_токен")
        return
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Регистрация обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    # Запуск бота
    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
