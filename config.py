import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv('BOT_TOKEN')

# Supabase Configuration
SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')

# Media folder path
MEDIA_FOLDER = 'media'

# Database table names
POSTS_TABLE = 'posts'
RATINGS_TABLE = 'ratings'

# Optional: override rating counters per post_id.
# Example to set counts for a specific post:
# RATING_OVERRIDES = {
#     123: {'🍌': 23842, '🤑': 14800, '🤮': 5938}
# }
# Leave empty if no overrides are needed.
RATING_OVERRIDES = {
   6: {'🍌': 23842, '🤑': 14800, '🤮': 5938}
}