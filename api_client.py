import requests
from typing import List, Dict, Optional

class MealDBClient:
    def __init__(self, api_base: str):
        self.api_base = api_base
    
    def search_meals(self, query: str) -> List[Dict]:
        """Поиск рецептов по названию"""
        try:
            # Нормализуем запрос
            query = query.strip().lower()
            
            # Маппинг русских названий на английские для популярных блюд
            russian_to_english = {
                'паста': ['pasta', 'spaghetti'],  # Пробуем оба варианта
                'пицца': 'pizza',
                'курица': 'chicken',
                'цыпленок': 'chicken',
                'суп': 'soup',
                'салат': 'salad',
                'торт': 'cake',
                'хлеб': 'bread',
                'рыба': 'fish',
                'мясо': 'beef',
                'говядина': 'beef',
                'свинина': 'pork',
                'рис': 'rice',
                'лапша': 'noodle',
                'макароны': ['pasta', 'spaghetti'],
                'спагетти': 'spaghetti'
            }
            
            # Если запрос на русском, переводим
            search_queries = [query]  # Начинаем с оригинального запроса
            if query in russian_to_english:
                translation = russian_to_english[query]
                if isinstance(translation, list):
                    search_queries = translation
                else:
                    search_queries = [translation]
            
            meals = []
            # Пробуем все варианты поиска
            for search_query in search_queries:
                url = f"{self.api_base}/search.php"
                params = {'s': search_query}
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                # TheMealDB возвращает None вместо пустого списка, если ничего не найдено
                if data.get('meals') and data['meals'] is not None:
                    meals.extend(data['meals'])
                    # Если нашли достаточно результатов, останавливаемся
                    if len(meals) >= 5:
                        break
            
            # Убираем дубликаты по idMeal
            seen_ids = set()
            unique_meals = []
            for meal in meals:
                meal_id = meal.get('idMeal')
                if meal_id and meal_id not in seen_ids:
                    seen_ids.add(meal_id)
                    unique_meals.append(meal)
            meals = unique_meals
            
            return meals
        except Exception as e:
            print(f"Ошибка при поиске рецептов: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def get_meal_by_id(self, meal_id: str) -> Optional[Dict]:
        """Получить рецепт по ID"""
        try:
            url = f"{self.api_base}/lookup.php"
            params = {'i': meal_id}
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('meals') and len(data['meals']) > 0:
                return data['meals'][0]
            return None
        except Exception as e:
            print(f"Ошибка при получении рецепта: {e}")
            return None
    
    def get_random_meal(self) -> Optional[Dict]:
        """Получить случайный рецепт"""
        try:
            url = f"{self.api_base}/random.php"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('meals') and len(data['meals']) > 0:
                return data['meals'][0]
            return None
        except Exception as e:
            print(f"Ошибка при получении случайного рецепта: {e}")
            return None
    
    def parse_ingredients(self, meal: Dict) -> List[Dict]:
        """Парсинг ингредиентов из рецепта"""
        ingredients = []
        for i in range(1, 21):  # TheMealDB использует до 20 ингредиентов
            ingredient = meal.get(f'strIngredient{i}', '').strip()
            measure = meal.get(f'strMeasure{i}', '').strip()
            
            if ingredient:
                ingredients.append({
                    'ingredient': ingredient,
                    'measure': measure
                })
        
        return ingredients
