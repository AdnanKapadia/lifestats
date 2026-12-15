import os
import json
from supabase import create_client, Client

# Initialize Supabase Client
url: str = os.environ.get("FOOD_CACHE_SUPABASE_URL", "")
key: str = os.environ.get("FOOD_CACHE_SUPABASE_SERVICE_ROLE_KEY", "")

supabase: Client = None

if url and key:
    try:
        supabase = create_client(url, key)
    except Exception as e:
        print(f"Failed to initialize Supabase client: {e}")

def get_cached_results(query: str):
    """
    Retrieve cached search results from Supabase.
    """
    if not supabase:
        return None

    try:
        response = supabase.table("search_cache").select("results").eq("query", query).execute()
        if response.data and len(response.data) > 0:
            return response.data[0]["results"]
    except Exception as e:
        print(f"Error fetching from Supabase cache: {e}")
    
    return None

def cache_results(query: str, results: dict):
    """
    Save search results to Supabase cache.
    """
    if not supabase:
        return

    try:
        data = {
            "query": query,
            "results": results,
            # created_at is automatic if default is set, otherwise we might need it
        }
        # Upsert allows overwriting if query already exists
        supabase.table("search_cache").upsert(data).execute()
    except Exception as e:
        print(f"Error saving to Supabase cache: {e}")

def _row_to_food(row: dict) -> dict:
    """Map a food_cache row (snake_case columns) to the frontend food dict."""
    food_data = row.get('food_data') or {}
    return {
        'fdcId': row['food_id'],
        'description': row['food_name'],
        'brandName': row.get('brand'),
        'source': row.get('source'),
        'servingSize': row['serving_size'],
        'servingUnit': row['serving_unit'],
        'preCalculated': True,
        'calories': row['calories'],
        'protein': row['protein'],
        'carbs': row['carbs'],
        'fat': row['fat'],
        'cholesterol': row.get('cholesterol'),
        'sodium': row.get('sodium'),
        'fiber': row.get('fiber'),
        'sugar': row.get('sugar'),
        'saturatedFat': row.get('saturated_fat'),
        'transFat': row.get('trans_fat'),
        'polyunsaturatedFat': row.get('polyunsaturated_fat'),
        'monounsaturatedFat': row.get('monounsaturated_fat'),
        'addedSugar': row.get('added_sugar'),
        'vitaminD': row.get('vitamin_d'),
        'calcium': row.get('calcium'),
        'iron': row.get('iron'),
        'potassium': row.get('potassium'),
        'vitaminC': row.get('vitamin_c'),
        'ingredients': food_data.get('ingredients'),
        'isMeal': bool(food_data.get('isMeal')),
        # Every serving FatSecret offers for this food (see get_food_details).
        # Missing on rows cached before servings were stored.
        'servings': food_data.get('servings'),
    }


def get_cached_food(food_id: str):
    """Retrieve detailed food data from Supabase cache by food_id."""
    if not supabase:
        return None
    try:
        response = supabase.table("food_cache").select("*").eq("food_id", food_id).execute()
        if response.data and len(response.data) > 0:
            return _row_to_food(response.data[0])
    except Exception as e:
        print(f"Error fetching cached food from Supabase: {e}")
    return None


def get_cached_foods(food_ids) -> dict:
    """Batch version of get_cached_food: {food_id: food} for ids that are cached.

    One round trip instead of one per search result.
    """
    ids = [str(i) for i in food_ids if i]
    if not supabase or not ids:
        return {}
    try:
        response = supabase.table("food_cache").select("*").in_("food_id", ids).execute()
        return {row['food_id']: _row_to_food(row) for row in (response.data or [])}
    except Exception as e:
        print(f"Error batch-fetching cached foods from Supabase: {e}")
        return {}

def cache_food(food_id: str, food_data: dict, brand: str = None, source: str = None):
    """Save detailed food data to Supabase cache."""
    if not supabase:
        return
    try:
        data = {
            'food_id': food_id,
            'source': source,
            'brand': brand or food_data.get('brandName'),
            'food_name': food_data.get('description', ''),
            'calories': food_data.get('calories'),
            'protein': food_data.get('protein'),
            'carbs': food_data.get('carbs'),
            'fat': food_data.get('fat'),
            'cholesterol': food_data.get('cholesterol'),
            'sodium': food_data.get('sodium'),
            'fiber': food_data.get('fiber'),
            'sugar': food_data.get('sugar'),
            'saturated_fat': food_data.get('saturatedFat'),
            'trans_fat': food_data.get('transFat'),
            'polyunsaturated_fat': food_data.get('polyunsaturatedFat'),
            'monounsaturated_fat': food_data.get('monounsaturatedFat'),
            'added_sugar': food_data.get('addedSugar'),
            'vitamin_d': food_data.get('vitaminD'),
            'calcium': food_data.get('calcium'),
            'iron': food_data.get('iron'),
            'potassium': food_data.get('potassium'),
            'vitamin_c': food_data.get('vitaminC'),
            'serving_size': food_data.get('servingSize', 1.0),
            'serving_unit': food_data.get('servingUnit', 'serving'),
            # Retain raw JSON structure for compatibility/backup
            'food_data': food_data
        }
        supabase.table("food_cache").upsert(data).execute()

    except Exception as e:
        print(f"Error saving food to Supabase cache: {e}")

def add_custom_food(food_data: dict):
    """
    Save a user-defined custom food to the food_cache table.
    Generates a unique ID and maps fields to the DB schema.
    """
    if not supabase:
        print("Supabase client not initialized")
        return None

    import uuid
    # Generate a unique custom ID
    # Generate a unique custom ID
    custom_id = f"custom_{uuid.uuid4().hex[:12]}"
    
    # helper to get user id safely
    user_id = food_data.get('userId')
    source = f"custom_{user_id}" if user_id else 'custom_user'

    try:
        data = {
            'food_id': custom_id,
            'source': source,
            'brand': food_data.get('brandName'),
            'food_name': food_data.get('foodName', 'Custom Food'),
            'calories': food_data.get('calories', 0),
            'protein': food_data.get('protein', 0),
            'carbs': food_data.get('carbs', 0),
            'fat': food_data.get('fat', 0),
            'cholesterol': food_data.get('cholesterol'),
            'sodium': food_data.get('sodium'),
            'fiber': food_data.get('fiber'),
            'sugar': food_data.get('sugar'),
            'saturated_fat': food_data.get('saturatedFat'),
            'trans_fat': food_data.get('transFat'),
            'polyunsaturated_fat': food_data.get('polyunsaturatedFat'),
            'monounsaturated_fat': food_data.get('monounsaturatedFat'),
            'added_sugar': food_data.get('addedSugar'),
            'vitamin_d': food_data.get('vitaminD'),
            'calcium': food_data.get('calcium'),
            'iron': food_data.get('iron'),
            'potassium': food_data.get('potassium'),
            'vitamin_c': food_data.get('vitaminC'),
            'serving_size': food_data.get('servingSize', 1.0),
            'serving_unit': food_data.get('servingUnit', 'serving'),
            # Retain raw JSON for reference
            'food_data': food_data
        }
        
        result = supabase.table("food_cache").insert(data).execute()
        
        # Return the simplified object that front-end expects, including the new ID
        return {
            'fdcId': custom_id,
            'description': data['food_name'],
            'brandName': data['brand'],
            'servingSize': data['serving_size'],
            'servingUnit': data['serving_unit'],
            'preCalculated': True,
            'source': source,
            'calories': data['calories'],
            'protein': data['protein'],
            'carbs': data['carbs'],
            'fat': data['fat']
            # We can return other fields if needed, but this is enough for the log card
        }
    except Exception as e:
        print(f"Error adding custom food: {e}")
        raise e

def list_custom_foods(user_id: str):
    """
    List all custom foods/meals created by a given user.
    """
    if not supabase:
        return []

    try:
        response = supabase.table("food_cache") \
            .select("*") \
            .eq("source", f"custom_{user_id}") \
            .order("food_name") \
            .execute()

        results = []
        if response.data:
            for row in response.data:
                food_data = row.get('food_data') or {}
                results.append({
                    'fdcId': row['food_id'],
                    'description': row['food_name'],
                    'brandName': row.get('brand'),
                    'servingSize': row['serving_size'],
                    'servingUnit': row['serving_unit'],
                    'calories': row['calories'],
                    'protein': row['protein'],
                    'carbs': row['carbs'],
                    'fat': row['fat'],
                    'cholesterol': row.get('cholesterol'),
                    'sodium': row.get('sodium'),
                    'fiber': row.get('fiber'),
                    'sugar': row.get('sugar'),
                    'saturatedFat': row.get('saturated_fat'),
                    'transFat': row.get('trans_fat'),
                    'polyunsaturatedFat': row.get('polyunsaturated_fat'),
                    'monounsaturatedFat': row.get('monounsaturated_fat'),
                    'addedSugar': row.get('added_sugar'),
                    'vitaminD': row.get('vitamin_d'),
                    'calcium': row.get('calcium'),
                    'iron': row.get('iron'),
                    'potassium': row.get('potassium'),
                    'vitaminC': row.get('vitamin_c'),
                    'isMeal': bool(food_data.get('isMeal')),
                    'ingredients': food_data.get('ingredients', [])
                })
        return results
    except Exception as e:
        print(f"Error listing custom foods: {e}")
        return []

def update_custom_food(food_id: str, user_id: str, food_data: dict):
    """
    Update a user-owned custom food/meal. Only allows updating rows the user owns.
    """
    if not supabase:
        return None

    source = f"custom_{user_id}"

    try:
        data = {
            'brand': food_data.get('brandName'),
            'food_name': food_data.get('foodName', 'Custom Food'),
            'calories': food_data.get('calories', 0),
            'protein': food_data.get('protein', 0),
            'carbs': food_data.get('carbs', 0),
            'fat': food_data.get('fat', 0),
            'cholesterol': food_data.get('cholesterol'),
            'sodium': food_data.get('sodium'),
            'fiber': food_data.get('fiber'),
            'sugar': food_data.get('sugar'),
            'saturated_fat': food_data.get('saturatedFat'),
            'trans_fat': food_data.get('transFat'),
            'polyunsaturated_fat': food_data.get('polyunsaturatedFat'),
            'monounsaturated_fat': food_data.get('monounsaturatedFat'),
            'added_sugar': food_data.get('addedSugar'),
            'vitamin_d': food_data.get('vitaminD'),
            'calcium': food_data.get('calcium'),
            'iron': food_data.get('iron'),
            'potassium': food_data.get('potassium'),
            'vitamin_c': food_data.get('vitaminC'),
            'serving_size': food_data.get('servingSize', 1.0),
            'serving_unit': food_data.get('servingUnit', 'serving'),
            'food_data': food_data
        }

        result = supabase.table("food_cache") \
            .update(data) \
            .eq("food_id", food_id) \
            .eq("source", source) \
            .execute()

        if not result.data:
            return None

        return {
            'fdcId': food_id,
            'description': data['food_name'],
            'brandName': data['brand'],
            'servingSize': data['serving_size'],
            'servingUnit': data['serving_unit'],
            'preCalculated': True,
            'source': source,
            'calories': data['calories'],
            'protein': data['protein'],
            'carbs': data['carbs'],
            'fat': data['fat']
        }
    except Exception as e:
        print(f"Error updating custom food: {e}")
        raise e

def delete_custom_food(food_id: str, user_id: str):
    """
    Delete a user-owned custom food/meal. Only allows deleting rows the user owns.
    """
    if not supabase:
        return False

    try:
        result = supabase.table("food_cache") \
            .delete() \
            .eq("food_id", food_id) \
            .eq("source", f"custom_{user_id}") \
            .execute()
        return bool(result.data)
    except Exception as e:
        print(f"Error deleting custom food: {e}")
        raise e

def search_food_in_db(query: str, limit: int = 5):
    """
    Search the food_cache table for previously cached (non-custom) foods.

    Custom foods are excluded: they belong to one user each and are searched
    separately by search_custom_foods, so without this filter every user's
    custom foods leaked into everyone's results. Each word of the query must
    appear somewhere in the name, so "chicken grilled" finds "Grilled Chicken".
    """
    if not supabase:
        return []

    tokens = [t for t in query.lower().split() if t]
    if not tokens:
        return []

    try:
        # Older FatSecret rows may have a NULL source, and NOT LIKE drops NULLs.
        q = supabase.table("food_cache").select("*") \
            .or_("source.is.null,source.not.like.custom*")
        for token in tokens:
            q = q.ilike("food_name", f"%{token}%")
        response = q.order("food_name").limit(limit).execute()

        results = []
        if response.data:
            for row in response.data:
                # Map to standard food object
                results.append({
                    'fdcId': row['food_id'],
                    'description': row['food_name'],
                    'brandName': row.get('brand'),
                    'source': row.get('source'),
                    'servingSize': row['serving_size'],
                    'servingUnit': row['serving_unit'],
                    'preCalculated': True,
                    'calories': row['calories'],
                    'protein': row['protein'],
                    'carbs': row['carbs'],
                    'fat': row['fat']
                })
        return results
    except Exception as e:
        print(f"Error searching food in DB: {e}")
        return []

def search_custom_foods(user_id: str, query: str, limit: int = 10):
    """
    Search only the given user's custom foods/meals. These always reflect the
    current definition of the food, so the search route surfaces them ahead of
    frozen entries from the user's meal log.
    """
    if not supabase or not user_id:
        return []

    source = f"custom_{user_id}"
    tokens = [t for t in query.lower().split() if t]
    try:
        q = supabase.table("food_cache").select("*").eq("source", source)
        for token in tokens:
            q = q.ilike("food_name", f"%{token}%")
        response = q.order("food_name").limit(limit).execute()

        results = []
        for row in (response.data or []):
            food_data = row.get('food_data') or {}
            results.append({
                'fdcId': row['food_id'],
                'description': row['food_name'],
                'brandName': row.get('brand'),
                'source': row.get('source'),
                'servingSize': row['serving_size'],
                'servingUnit': row['serving_unit'],
                'preCalculated': True,
                'calories': row['calories'],
                'protein': row['protein'],
                'carbs': row['carbs'],
                'fat': row['fat'],
                'cholesterol': row.get('cholesterol'),
                'sodium': row.get('sodium'),
                'fiber': row.get('fiber'),
                'sugar': row.get('sugar'),
                'saturatedFat': row.get('saturated_fat'),
                'transFat': row.get('trans_fat'),
                'polyunsaturatedFat': row.get('polyunsaturated_fat'),
                'monounsaturatedFat': row.get('monounsaturated_fat'),
                'addedSugar': row.get('added_sugar'),
                'vitaminD': row.get('vitamin_d'),
                'calcium': row.get('calcium'),
                'iron': row.get('iron'),
                'potassium': row.get('potassium'),
                'vitaminC': row.get('vitamin_c'),
                'isMeal': bool(food_data.get('isMeal')),
                'ingredients': food_data.get('ingredients', [])
            })
        return results
    except Exception as e:
        print(f"Error searching custom foods: {e}")
        return []
