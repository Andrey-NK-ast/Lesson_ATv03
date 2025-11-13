import sqlite3
from typing import List, Dict, Optional

class Database:
    def __init__(self, db_name: str):
        self.db_name = db_name
        self.init_db()
    
    def get_connection(self):
        return sqlite3.connect(self.db_name)
    
    def init_db(self):
        """Создание таблицы для избранных рецептов"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS favorite_recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                meal_id TEXT NOT NULL,
                meal_name TEXT NOT NULL,
                meal_image TEXT,
                meal_instructions TEXT,
                meal_ingredients TEXT,
                meal_video TEXT,
                rating INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, meal_id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def add_favorite(self, user_id: int, meal_data: Dict, rating: int = 0):
        """Добавить рецепт в избранное"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Преобразуем ингредиенты в строку
        ingredients_str = '\n'.join([
            f"{ing['ingredient']}: {ing['measure']}" 
            for ing in meal_data.get('ingredients', [])
            if ing.get('ingredient')
        ])
        
        cursor.execute('''
            INSERT OR REPLACE INTO favorite_recipes 
            (user_id, meal_id, meal_name, meal_image, meal_instructions, 
             meal_ingredients, meal_video, rating)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            meal_data['idMeal'],
            meal_data['strMeal'],
            meal_data.get('strMealThumb', ''),
            meal_data.get('strInstructions', ''),
            ingredients_str,
            meal_data.get('strYoutube', ''),
            rating
        ))
        
        conn.commit()
        conn.close()
    
    def update_rating(self, user_id: int, meal_id: str, rating: int):
        """Обновить рейтинг рецепта"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE favorite_recipes 
            SET rating = ? 
            WHERE user_id = ? AND meal_id = ?
        ''', (rating, user_id, meal_id))
        
        conn.commit()
        conn.close()
    
    def get_favorites(self, user_id: int) -> List[Dict]:
        """Получить избранные рецепты пользователя, отсортированные по рейтингу"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT meal_id, meal_name, meal_image, meal_instructions, 
                   meal_ingredients, meal_video, rating
            FROM favorite_recipes
            WHERE user_id = ?
            ORDER BY rating DESC, created_at DESC
        ''', (user_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        favorites = []
        for row in rows:
            favorites.append({
                'idMeal': row[0],
                'strMeal': row[1],
                'strMealThumb': row[2],
                'strInstructions': row[3],
                'ingredients': row[4],
                'strYoutube': row[5],
                'rating': row[6]
            })
        
        return favorites
    
    def is_favorite(self, user_id: int, meal_id: str) -> bool:
        """Проверить, есть ли рецепт в избранном"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) FROM favorite_recipes
            WHERE user_id = ? AND meal_id = ?
        ''', (user_id, meal_id))
        
        count = cursor.fetchone()[0]
        conn.close()
        
        return count > 0
    
    def remove_favorite(self, user_id: int, meal_id: str):
        """Удалить рецепт из избранного"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            DELETE FROM favorite_recipes
            WHERE user_id = ? AND meal_id = ?
        ''', (user_id, meal_id))
        
        conn.commit()
        conn.close()
