from supabase import create_client, Client
from config import SUPABASE_URL, SUPABASE_KEY, POSTS_TABLE, RATINGS_TABLE, RATING_OVERRIDES
import os
from datetime import datetime
from typing import Optional, List, Dict

class DatabaseManager:
    def __init__(self):
        self.supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    async def create_post(self, title: str, text: str, media_path: str, user_id: int) -> Optional[Dict]:
        """Создать новый пост в базе данных"""
        try:
            result = self.supabase.table(POSTS_TABLE).insert({
                'title': title,
                'text': text,
                'media_path': media_path,
                'user_id': user_id,
                'created_at': datetime.now().isoformat()
            }).execute()
            
            if result.data:
                return result.data[0]
            return None
        except Exception as e:
            print(f"Error creating post: {e}")
            return None
    
    async def get_random_post(self) -> Optional[Dict]:
        """Получить случайный пост из базы данных"""
        try:
            result = self.supabase.table(POSTS_TABLE).select('*').execute()
            
            if result.data:
                import random
                return random.choice(result.data)
            return None
        except Exception as e:
            print(f"Error getting random post: {e}")
            return None
    
    async def get_post_by_id(self, post_id: int) -> Optional[Dict]:
        """Получить пост по ID"""
        try:
            result = self.supabase.table(POSTS_TABLE).select('*').eq('id', post_id).execute()
            
            if result.data:
                return result.data[0]
            return None
        except Exception as e:
            print(f"Error getting post by ID: {e}")
            return None
    
    async def add_rating(self, post_id: int, user_id: int, rating: str) -> bool:
        """Добавить или обновить оценку пользователя"""
        try:
            # Сначала проверим, есть ли уже оценка от этого пользователя
            existing_rating = self.supabase.table(RATINGS_TABLE).select('*').eq('post_id', post_id).eq('user_id', user_id).execute()
            
            if existing_rating.data:
                # Обновляем существующую оценку
                result = self.supabase.table(RATINGS_TABLE).update({
                    'rating': rating,
                    'updated_at': datetime.now().isoformat()
                }).eq('post_id', post_id).eq('user_id', user_id).execute()
            else:
                # Создаем новую оценку
                result = self.supabase.table(RATINGS_TABLE).insert({
                    'post_id': post_id,
                    'user_id': user_id,
                    'rating': rating,
                    'created_at': datetime.now().isoformat()
                }).execute()
            
            return bool(result.data)
        except Exception as e:
            print(f"Error adding rating: {e}")
            return False
    
    async def get_post_ratings(self, post_id: int) -> Dict[str, int]:
        """Получить статистику оценок для поста"""
        try:
            # Admin override: if configured, return fixed counters for this post
            if isinstance(RATING_OVERRIDES, dict) and post_id in RATING_OVERRIDES:
                override = RATING_OVERRIDES[post_id]
                # Normalize to include all expected keys
                return {
                    '🍌': int(override.get('🍌', 0)),
                    '🤑': int(override.get('🤑', 0)),
                    '🤮': int(override.get('🤮', 0)),
                }

            result = self.supabase.table(RATINGS_TABLE).select('rating').eq('post_id', post_id).execute()
            
            ratings = {'🍌': 0, '🤑': 0, '🤮': 0}
            
            if result.data:
                for rating_data in result.data:
                    rating = rating_data['rating']
                    if rating in ratings:
                        ratings[rating] += 1
            
            return ratings
        except Exception as e:
            print(f"Error getting post ratings: {e}")
            return {'🍌': 0, '🤑': 0, '🤮': 0}
    
    async def get_user_rating_for_post(self, post_id: int, user_id: int) -> Optional[str]:
        """Получить оценку пользователя для конкретного поста"""
        try:
            result = self.supabase.table(RATINGS_TABLE).select('rating').eq('post_id', post_id).eq('user_id', user_id).execute()
            
            if result.data:
                return result.data[0]['rating']
            return None
        except Exception as e:
            print(f"Error getting user rating: {e}")
            return None
