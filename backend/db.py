import os
import json
import uuid
import psycopg2
from psycopg2.extras import RealDictCursor
from urllib.parse import urlparse

# Get DB URL from environment
DATABASE_URL = os.getenv('POSTGRES_URL')

def get_db_connection():
    if not DATABASE_URL:
        raise Exception("POSTGRES_URL environment variable not set")
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    return conn

def init_db():
    """Initialize the database tables."""
    if not DATABASE_URL:
        print("Skipping DB init: POSTGRES_URL not set")
        return

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        # Create meals table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS meals (
                id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50) NOT NULL,
                food_name TEXT NOT NULL,
                brand_name TEXT,
                meal_type VARCHAR(20) NOT NULL,
                calories INTEGER DEFAULT 0,
                protein FLOAT DEFAULT 0,
                carbs FLOAT DEFAULT 0,
                fat FLOAT DEFAULT 0,
                serving_size FLOAT DEFAULT 1.0,
                serving_unit VARCHAR(50) DEFAULT '',
                cholesterol FLOAT DEFAULT 0,
                sodium FLOAT DEFAULT 0,
                fiber FLOAT DEFAULT 0,
                sugar FLOAT DEFAULT 0,
                saturated_fat FLOAT DEFAULT 0,
                trans_fat FLOAT DEFAULT 0,
                polyunsaturated_fat FLOAT DEFAULT 0,
                monounsaturated_fat FLOAT DEFAULT 0,
                added_sugar FLOAT DEFAULT 0,
                vitamin_d FLOAT DEFAULT 0,
                calcium FLOAT DEFAULT 0,
                iron FLOAT DEFAULT 0,
                potassium FLOAT DEFAULT 0,
                vitamin_c FLOAT DEFAULT 0,
                timestamp BIGINT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS search_cache (
                query TEXT PRIMARY KEY,
                results JSONB,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            
            -- Event Types Table: Defines what event types exist and their schemas
            CREATE TABLE IF NOT EXISTS event_types (
                id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50),
                category VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                icon VARCHAR(50),
                color VARCHAR(20),
                field_schema JSONB NOT NULL,
                aggregation_type VARCHAR(20) DEFAULT 'sum',
                primary_unit VARCHAR(50),
                tracking_type VARCHAR(20) DEFAULT 'count',
                is_active BOOLEAN DEFAULT true,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- User Favorites Table: Linking users to their favorite event types (system or custom)
            CREATE TABLE IF NOT EXISTS favorite_event_types (
                user_id VARCHAR(50) NOT NULL,
                event_type_id VARCHAR(50) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, event_type_id)
            );
            
            -- Events Table: Unified storage for all event types
            CREATE TABLE IF NOT EXISTS events (
                id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50) NOT NULL,
                event_type_id VARCHAR(50) NOT NULL,
                timestamp BIGINT NOT NULL,
                category VARCHAR(50) NOT NULL,
                data JSONB NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- User Profiles Table: Stores user profile information
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id VARCHAR(50) PRIMARY KEY,
                sex VARCHAR(10),
                birthdate DATE,
                height_inches FLOAT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            -- Goals Table: User defined goals for event types
            CREATE TABLE IF NOT EXISTS goals (
                id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50) NOT NULL,
                event_type_id VARCHAR(50) NOT NULL,
                target_value FLOAT NOT NULL,
                period VARCHAR(20) DEFAULT 'daily',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            -- User Categories Table: dedicated table for custom categories
            CREATE TABLE IF NOT EXISTS user_categories (
                id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50) NOT NULL,
                name VARCHAR(50) NOT NULL,
                icon VARCHAR(10),
                is_active BOOLEAN DEFAULT true,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, name)
            );
        """)
        
        # Schema Migration: Add columns if they don't exist
        cur.execute("""
            DO $$ 
            BEGIN 
                -- Meals Table Columns and Defaults
                BEGIN
                    ALTER TABLE meals ADD COLUMN serving_size FLOAT DEFAULT 1.0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN serving_unit VARCHAR(50) DEFAULT '';
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN cholesterol FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN sodium FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN fiber FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN sugar FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN saturated_fat FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN trans_fat FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN polyunsaturated_fat FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN monounsaturated_fat FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN added_sugar FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN vitamin_d FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN calcium FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN iron FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN potassium FLOAT DEFAULT 0;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE meals ADD COLUMN vitamin_c FLOAT DEFAULT NULL;
                    -- Update existing defaults to NULL for all extended nutrients
                    ALTER TABLE meals ALTER COLUMN cholesterol DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN sodium DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN fiber DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN sugar DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN saturated_fat DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN trans_fat DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN polyunsaturated_fat DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN monounsaturated_fat DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN added_sugar DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN vitamin_d DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN calcium DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN iron DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN potassium DROP DEFAULT;
                    ALTER TABLE meals ALTER COLUMN vitamin_c DROP DEFAULT;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;

                BEGIN
                    ALTER TABLE meals ADD COLUMN brand_name TEXT;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;

                -- Event Types Schema Updates
                BEGIN
                    ALTER TABLE event_types ADD COLUMN tracking_type VARCHAR(20) DEFAULT 'count';
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
                BEGIN
                    ALTER TABLE event_types ADD COLUMN is_favorite BOOLEAN DEFAULT false;
                EXCEPTION
                    WHEN duplicate_column THEN NULL;
                END;
            END $$;
        """)
        
        # Create indexes for event_types and events tables
        cur.execute("""
            -- Indexes for event_types
            CREATE INDEX IF NOT EXISTS idx_event_types_user_category 
                ON event_types(user_id, category);
            CREATE INDEX IF NOT EXISTS idx_event_types_active 
                ON event_types(is_active);
            
            -- Indexes for events
            CREATE INDEX IF NOT EXISTS idx_events_user_timestamp 
                ON events(user_id, timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_events_user_category 
                ON events(user_id, category);
            CREATE INDEX IF NOT EXISTS idx_events_type 
                ON events(event_type_id);
            CREATE INDEX IF NOT EXISTS idx_events_data_gin 
                ON events USING GIN (data);
        """)
        
        conn.commit()
        
        # Seed system-defined event types
        seed_event_types()
        
    except Exception as e:
        print(f"Error initializing DB: {e}")
        conn.rollback()
    finally:
        conn.close()

def seed_event_types():
    """Seed system-defined event types if they don't exist."""
    if not DATABASE_URL:
        return
    
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # System-defined event types
        system_event_types = [
            {
                'id': 'meal',
                'user_id': None,  # System-defined
                'category': 'Nutrition',
                'name': 'Meal',
                'icon': '🍽️',
                'color': '#4CAF50',
                'aggregation_type': 'sum',
                'primary_unit': 'serving',
                'field_schema': {
                    'fields': [
                        {'name': 'food_name', 'type': 'string', 'required': True, 'label': 'Food Name'},
                        {'name': 'meal_type', 'type': 'enum', 'values': ['breakfast', 'lunch', 'dinner', 'snack'], 'required': True, 'label': 'Meal Type'},
                        {'name': 'serving_size', 'type': 'number', 'required': True, 'label': 'Serving Size'},
                        {'name': 'serving_unit', 'type': 'string', 'required': True, 'label': 'Serving Unit'},
                        {'name': 'calories', 'type': 'number', 'unit': 'kcal', 'label': 'Calories'},
                        {'name': 'protein', 'type': 'number', 'unit': 'g', 'label': 'Protein'},
                        {'name': 'carbs', 'type': 'number', 'unit': 'g', 'label': 'Carbohydrates'},
                        {'name': 'fat', 'type': 'number', 'unit': 'g', 'label': 'Fat'},
                        {'name': 'cholesterol', 'type': 'number', 'unit': 'mg', 'label': 'Cholesterol'},
                        {'name': 'sodium', 'type': 'number', 'unit': 'mg', 'label': 'Sodium'},
                        {'name': 'fiber', 'type': 'number', 'unit': 'g', 'label': 'Fiber'},
                        {'name': 'sugar', 'type': 'number', 'unit': 'g', 'label': 'Sugar'},
                        {'name': 'saturated_fat', 'type': 'number', 'unit': 'g', 'label': 'Saturated Fat'},
                        {'name': 'trans_fat', 'type': 'number', 'unit': 'g', 'label': 'Trans Fat'},
                        {'name': 'polyunsaturated_fat', 'type': 'number', 'unit': 'g', 'label': 'Polyunsaturated Fat'},
                        {'name': 'monounsaturated_fat', 'type': 'number', 'unit': 'g', 'label': 'Monounsaturated Fat'},
                        {'name': 'added_sugar', 'type': 'number', 'unit': 'g', 'label': 'Added Sugar'},
                        {'name': 'vitamin_d', 'type': 'number', 'unit': 'mcg', 'label': 'Vitamin D'},
                        {'name': 'calcium', 'type': 'number', 'unit': 'mg', 'label': 'Calcium'},
                        {'name': 'iron', 'type': 'number', 'unit': 'mg', 'label': 'Iron'},
                        {'name': 'potassium', 'type': 'number', 'unit': 'mg', 'label': 'Potassium'},
                        {'name': 'vitamin_c', 'type': 'number', 'unit': 'mg', 'label': 'Vitamin C'}
                    ]
                }
            },

            {
                'id': 'weight',
                'user_id': None,
                'category': 'Health',
                'name': 'Body Weight',
                'icon': '⚖️',
                'color': '#2196F3',
                'aggregation_type': 'last',
                'primary_unit': 'lbs',
                'tracking_type': 'number',
                'field_schema': {
                    'fields': [
                        {'name': 'weight', 'type': 'number', 'required': True, 'unit': 'lbs', 'label': 'Weight'},
                        {'name': 'body_fat_pct', 'type': 'number', 'unit': '%', 'label': 'Body Fat %'}
                    ]
                }
            },

            {
                'id': 'steps',
                'user_id': None,
                'category': 'Fitness',
                'name': 'Steps',
                'icon': '👣',
                'color': '#FF5722',
                'aggregation_type': 'max',  # We want the highest value to represent the day (accumulating)
                'primary_unit': 'steps',
                'tracking_type': 'number',
                'field_schema': {
                    'fields': [
                        {'name': 'count', 'type': 'number', 'required': True, 'unit': 'steps', 'label': 'Count'}
                    ]
                }
            }
        ]
        
        # Insert each event type (upsert to avoid duplicates)
        for event_type in system_event_types:
            cur.execute("""
                INSERT INTO event_types (id, user_id, category, name, icon, color, field_schema, aggregation_type, primary_unit, tracking_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    tracking_type = EXCLUDED.tracking_type
            """, (
                event_type['id'],
                event_type['user_id'],
                event_type['category'],
                event_type['name'],
                event_type['icon'],
                event_type['color'],
                json.dumps(event_type['field_schema']),
                event_type['aggregation_type'],
                event_type['primary_unit'],
                event_type.get('tracking_type', 'count')
            ))
            
        # Cleanup deprecated event types
        deprecated_types = ['pushups', 'cardio', 'water']
        if deprecated_types:
            cur.execute("DELETE FROM events WHERE event_type_id = ANY(%s)", (deprecated_types,))
            cur.execute("DELETE FROM favorite_event_types WHERE event_type_id = ANY(%s)", (deprecated_types,))
            cur.execute("DELETE FROM goals WHERE event_type_id = ANY(%s)", (deprecated_types,))
            cur.execute("DELETE FROM event_types WHERE id = ANY(%s)", (deprecated_types,))
            print(f"Cleaned up deprecated types: {deprecated_types}")
        
        conn.commit()
        print("System event types seeded successfully")
    except Exception as e:
        print(f"Error seeding event types: {e}")
        conn.rollback()
    finally:
        conn.close()

def _meal_record(m):
    """Map a meals row into the JSON shape the frontend and API expect."""
    return {
        'id': m['id'],
        'userId': m['user_id'],
        'foodName': m['food_name'],
        'brandName': m.get('brand_name'),
        'mealType': m['meal_type'],
        'nutrition': {
            'calories': m['calories'],
            'protein': m['protein'],
            'carbs': m['carbs'],
            'fat': m['fat'],
            'cholesterol': m.get('cholesterol'),
            'sodium': m.get('sodium'),
            'fiber': m.get('fiber'),
            'sugar': m.get('sugar'),
            'saturatedFat': m.get('saturated_fat'),
            'transFat': m.get('trans_fat'),
            'polyunsaturatedFat': m.get('polyunsaturated_fat'),
            'monounsaturatedFat': m.get('monounsaturated_fat'),
            'addedSugar': m.get('added_sugar'),
            'vitaminD': m.get('vitamin_d'),
            'calcium': m.get('calcium'),
            'iron': m.get('iron'),
            'potassium': m.get('potassium'),
            'vitaminC': m.get('vitamin_c')
        },
        'servingSize': m.get('serving_size', 1.0),
        'servingUnit': m.get('serving_unit', ''),
        'timestamp': m['timestamp']
    }

def get_user_meals(user_id):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM meals WHERE user_id = %s ORDER BY timestamp DESC", (user_id,))
        meals = cur.fetchall()
        return [_meal_record(m) for m in meals]
    finally:
        conn.close()

def get_recent_meal_matches(user_id, query, limit=3):
    """
    Return the user's most recent logged meals (within the last 30 days) whose
    food_name or brand_name matches query (case-insensitive substring),
    deduplicated by food_name, most recent first.
    """
    import time
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cutoff_timestamp = int(time.time() * 1000) - (30 * 24 * 60 * 60 * 1000)
        # DISTINCT ON collapses each distinct food name to its most recent entry
        cur.execute("""
            SELECT DISTINCT ON (LOWER(food_name)) *,
                COALESCE(serving_size, 1.0) AS serving_size,
                COALESCE(serving_unit, '') AS serving_unit
            FROM meals
            WHERE user_id = %s AND timestamp >= %s AND (LOWER(food_name) LIKE %s OR LOWER(brand_name) LIKE %s)
            ORDER BY LOWER(food_name), timestamp DESC
        """, (user_id, cutoff_timestamp, f'%{query}%', f'%{query}%'))
        rows = cur.fetchall()

        rows.sort(key=lambda r: r['timestamp'], reverse=True)
        rows = rows[:limit]

        results = []
        for m in rows:
            results.append({
                'fdcId': None,
                'description': m['food_name'],
                'brandName': m.get('brand_name'),
                'servingSize': m.get('serving_size', 1.0),
                'servingUnit': m.get('serving_unit', ''),
                'preCalculated': True,
                'calories': m['calories'],
                'protein': m['protein'],
                'carbs': m['carbs'],
                'fat': m['fat'],
                'cholesterol': m.get('cholesterol'),
                'sodium': m.get('sodium'),
                'fiber': m.get('fiber'),
                'sugar': m.get('sugar'),
                'saturatedFat': m.get('saturated_fat'),
                'transFat': m.get('trans_fat'),
                'polyunsaturatedFat': m.get('polyunsaturated_fat'),
                'monounsaturatedFat': m.get('monounsaturated_fat'),
                'addedSugar': m.get('added_sugar'),
                'vitaminD': m.get('vitamin_d'),
                'calcium': m.get('calcium'),
                'iron': m.get('iron'),
                'potassium': m.get('potassium'),
                'vitaminC': m.get('vitamin_c'),
                'fromHistory': True
            })
        return results
    finally:
        conn.close()

def get_food_index_recents(user_id, days=120, limit=200, half_life_days=14):
    """
    The user's distinct logged foods, for the client-side search index.

    One entry per food name (case-insensitive), carrying the nutrition of the
    most recent log of it, ranked by a usage score: each log counts
    0.5 ** (age_days / half_life_days), so a food eaten daily outranks one eaten
    once yesterday, and old habits fade out.
    """
    import time
    now_ms = int(time.time() * 1000)
    cutoff = now_ms - days * 24 * 60 * 60 * 1000
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT food_name, brand_name, timestamp,
                COALESCE(serving_size, 1.0) AS serving_size,
                COALESCE(serving_unit, '') AS serving_unit,
                calories, protein, carbs, fat, cholesterol, sodium, fiber, sugar,
                saturated_fat, trans_fat, polyunsaturated_fat, monounsaturated_fat,
                added_sugar, vitamin_d, calcium, iron, potassium, vitamin_c
            FROM meals
            WHERE user_id = %s AND timestamp >= %s
            ORDER BY timestamp DESC
        """, (user_id, cutoff))
        rows = cur.fetchall()
    finally:
        conn.close()

    day_ms = 24 * 60 * 60 * 1000
    by_name = {}
    for m in rows:  # newest first, so the first row seen per name is the latest
        name = (m['food_name'] or '').strip()
        if not name:
            continue
        key = name.lower()
        weight = 0.5 ** (max(0, now_ms - m['timestamp']) / day_ms / half_life_days)
        entry = by_name.get(key)
        if entry:
            entry['useScore'] += weight
            entry['logCount'] += 1
            continue
        by_name[key] = {
            'fdcId': None,
            'description': name,
            'brandName': m.get('brand_name'),
            'servingSize': m['serving_size'],
            'servingUnit': m['serving_unit'],
            'preCalculated': True,
            'calories': m['calories'],
            'protein': m['protein'],
            'carbs': m['carbs'],
            'fat': m['fat'],
            'cholesterol': m.get('cholesterol'),
            'sodium': m.get('sodium'),
            'fiber': m.get('fiber'),
            'sugar': m.get('sugar'),
            'saturatedFat': m.get('saturated_fat'),
            'transFat': m.get('trans_fat'),
            'polyunsaturatedFat': m.get('polyunsaturated_fat'),
            'monounsaturatedFat': m.get('monounsaturated_fat'),
            'addedSugar': m.get('added_sugar'),
            'vitaminD': m.get('vitamin_d'),
            'calcium': m.get('calcium'),
            'iron': m.get('iron'),
            'potassium': m.get('potassium'),
            'vitaminC': m.get('vitamin_c'),
            'fromHistory': True,
            'lastLogged': m['timestamp'],
            'logCount': 1,
            'useScore': weight,
        }

    ranked = sorted(by_name.values(), key=lambda f: f['useScore'], reverse=True)
    for f in ranked:
        f['useScore'] = round(f['useScore'], 4)
    return ranked[:limit]


def add_meal(meal_data):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Handle optional fields safely
        serving_size = meal_data.get('servingSize', 1.0)
        serving_unit = meal_data.get('servingUnit', '')
        nutrition = meal_data.get('nutrition', {})
        
        cur.execute("""
            INSERT INTO meals (id, user_id, food_name, brand_name, meal_type, calories, protein, carbs, fat,
                             cholesterol, sodium, fiber, sugar, saturated_fat, trans_fat,
                             polyunsaturated_fat, monounsaturated_fat, added_sugar,
                             vitamin_d, calcium, iron, potassium, vitamin_c,
                             serving_size, serving_unit, timestamp)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            meal_data['id'],
            meal_data['userId'],
            meal_data['foodName'],
            meal_data.get('brandName'),
            meal_data['mealType'],
            nutrition.get('calories', 0),
            nutrition.get('protein', 0),
            nutrition.get('carbs', 0),
            nutrition.get('fat', 0),
            nutrition.get('cholesterol'),
            nutrition.get('sodium'),
            nutrition.get('fiber'),
            nutrition.get('sugar'),
            nutrition.get('saturatedFat'),
            nutrition.get('transFat'),
            nutrition.get('polyunsaturatedFat'),
            nutrition.get('monounsaturatedFat'),
            nutrition.get('addedSugar'),
            nutrition.get('vitaminD'),
            nutrition.get('calcium'),
            nutrition.get('iron'),
            nutrition.get('potassium'),
            nutrition.get('vitaminC'),
            serving_size,
            serving_unit,
            meal_data['timestamp']
        ))
        conn.commit()
        return meal_data
    finally:
        conn.close()

def update_meal(meal_id, user_id, updates):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Build dynamic update query
        fields = []
        values = []
        
        if 'foodName' in updates:
            fields.append("food_name = %s")
            values.append(updates['foodName'])

        if 'brandName' in updates:
            fields.append("brand_name = %s")
            values.append(updates['brandName'])

        if 'mealType' in updates:
            fields.append("meal_type = %s")
            values.append(updates['mealType'])

        if 'timestamp' in updates:
            fields.append("timestamp = %s")
            values.append(updates['timestamp'])

        if 'nutrition' in updates:
            nut = updates['nutrition']
            if 'calories' in nut:
                fields.append("calories = %s")
                values.append(nut['calories'])
            if 'protein' in nut:
                fields.append("protein = %s")
                values.append(nut['protein'])
            if 'carbs' in nut:
                fields.append("carbs = %s")
                values.append(nut['carbs'])
            if 'fat' in nut:
                fields.append("fat = %s")
                values.append(nut['fat'])
            if 'cholesterol' in nut:
                fields.append("cholesterol = %s")
                values.append(nut['cholesterol'])
            if 'sodium' in nut:
                fields.append("sodium = %s")
                values.append(nut['sodium'])
            if 'fiber' in nut:
                fields.append("fiber = %s")
                values.append(nut['fiber'])
            if 'sugar' in nut:
                fields.append("sugar = %s")
                values.append(nut['sugar'])
            if 'saturatedFat' in nut:
                fields.append("saturated_fat = %s")
                values.append(nut['saturatedFat'])
            if 'transFat' in nut:
                fields.append("trans_fat = %s")
                values.append(nut['transFat'])
            if 'polyunsaturatedFat' in nut:
                fields.append("polyunsaturated_fat = %s")
                values.append(nut['polyunsaturatedFat'])
            if 'monounsaturatedFat' in nut:
                fields.append("monounsaturated_fat = %s")
                values.append(nut['monounsaturatedFat'])
            if 'addedSugar' in nut:
                fields.append("added_sugar = %s")
                values.append(nut['addedSugar'])
            if 'vitaminD' in nut:
                fields.append("vitamin_d = %s")
                values.append(nut['vitaminD'])
            if 'calcium' in nut:
                fields.append("calcium = %s")
                values.append(nut['calcium'])
            if 'iron' in nut:
                fields.append("iron = %s")
                values.append(nut['iron'])
            if 'potassium' in nut:
                fields.append("potassium = %s")
                values.append(nut['potassium'])
            if 'vitaminC' in nut:
                fields.append("vitamin_c = %s")
                values.append(nut['vitaminC'])
                
        if 'servingSize' in updates:
            fields.append("serving_size = %s")
            values.append(updates['servingSize'])
            
        if 'servingUnit' in updates:
            fields.append("serving_unit = %s")
            values.append(updates['servingUnit'])

        if not fields:
            return False

        query = f"UPDATE meals SET {', '.join(fields)} WHERE id = %s AND user_id = %s"
        values.extend([meal_id, user_id])
        
        cur.execute(query, tuple(values))
        updated = cur.rowcount > 0
        conn.commit()
        return updated
    finally:
        conn.close()

def delete_meal(meal_id, user_id):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM meals WHERE id = %s AND user_id = %s", (meal_id, user_id))
        deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    finally:
        conn.close()


# ============================================================================
# EVENT TYPE FUNCTIONS
# ============================================================================

def get_event_types(user_id=None, category=None, include_inactive=False):
    """Get event types. If user_id is provided, includes both system and user-defined types."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Modified query to include favorite status via JOIN
        query = """
            SELECT et.*, 
                   CASE WHEN fet.user_id IS NOT NULL THEN true ELSE false END as is_user_favorite
            FROM event_types et
            LEFT JOIN favorite_event_types fet ON et.id = fet.event_type_id AND fet.user_id = %s
            WHERE 1=1
        """
        params = [user_id]
        
        # Filter by user (system types have NULL user_id)
        if user_id is not None:
            query += " AND (et.user_id IS NULL OR et.user_id = %s)"
            params.append(user_id)
        else:
            query += " AND et.user_id IS NULL"  # Only system types
        
        # Filter by category
        if category:
            query += " AND et.category = %s"
            params.append(category)
        
        # Filter by active status
        if not include_inactive:
            query += " AND et.is_active = true"
        
        query += " ORDER BY et.category, et.name"
        
        cur.execute(query, tuple(params))
        event_types = cur.fetchall()
        
        # Determine last used timestamp for each event type
        # 1. Get max timestamp from events table grouped by event_type_id
        et_last_used = {}
        if user_id:
            cur.execute("""
                SELECT event_type_id, MAX(timestamp) as last_ts
                FROM events
                WHERE user_id = %s
                GROUP BY event_type_id
            """, (user_id,))
            for row in cur.fetchall():
                et_last_used[row['event_type_id']] = row['last_ts']
            
            # 2. Get max timestamp for meals
            cur.execute("""
                SELECT MAX(timestamp) as last_ts
                FROM meals
                WHERE user_id = %s
            """, (user_id,))
            meal_last = cur.fetchone()
            if meal_last and meal_last['last_ts']:
                 et_last_used['meal'] = meal_last['last_ts']

        # Convert to list of dicts with parsed field_schema
        results = []
        for et in event_types:
            last_used = et_last_used.get(et['id'], 0)
            
            results.append({
                'id': et['id'],
                'userId': et['user_id'],
                'category': et['category'],
                'name': et['name'],
                'icon': et['icon'],
                'color': et['color'],
                'fieldSchema': et['field_schema'],  # Already parsed by RealDictCursor
                'aggregationType': et['aggregation_type'],
                'primaryUnit': et['primary_unit'],
                'trackingType': et.get('tracking_type', 'count'),
                'isFavorite': et.get('is_user_favorite', False), # Use the computed column
                'isActive': et['is_active'],
                'lastUsed': last_used,
                'createdAt': et['created_at'].isoformat() if et['created_at'] else None,
                'updatedAt': et['updated_at'].isoformat() if et['updated_at'] else None
            })
        
        return results
    finally:
        conn.close()

def get_event_type(event_type_id):
    """Get a specific event type by ID."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM event_types WHERE id = %s", (event_type_id,))
        et = cur.fetchone()
        
        if not et:
            return None
        
        return {
            'id': et['id'],
            'userId': et['user_id'],
            'category': et['category'],
            'name': et['name'],
            'icon': et['icon'],
            'color': et['color'],
            'fieldSchema': et['field_schema'],
            'aggregationType': et['aggregation_type'],
            'primaryUnit': et['primary_unit'],
            'primaryUnit': et['primary_unit'],
            'trackingType': et.get('tracking_type', 'count'),
            'isFavorite': et.get('is_favorite', False),
            'isActive': et['is_active'],
            'createdAt': et['created_at'].isoformat() if et['created_at'] else None,
            'updatedAt': et['updated_at'].isoformat() if et['updated_at'] else None
        }
    finally:
        conn.close()

def create_event_type(user_id, event_type_data):
    """Create a custom event type."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Generate ID from name (lowercase, replace spaces with underscores)
        import re
        event_type_id = re.sub(r'[^a-z0-9_]', '', event_type_data['name'].lower().replace(' ', '_'))
        event_type_id = f"custom_{user_id[:8]}_{event_type_id}"
        
        cur.execute("""
            INSERT INTO event_types (id, user_id, category, name, icon, color, field_schema, aggregation_type, primary_unit, tracking_type, is_favorite)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING *
        """, (
            event_type_id,
            user_id,
            event_type_data.get('category', 'Custom'),
            event_type_data['name'],
            event_type_data.get('icon', '📊'),
            event_type_data.get('color', '#9C27B0'),
            json.dumps(event_type_data['fieldSchema']),
            event_type_data.get('aggregationType', 'sum'),
            event_type_data.get('primaryUnit', ''),
            event_type_data.get('trackingType', 'count'),
            event_type_data.get('isFavorite', False)
        ))
        
        result = cur.fetchone()
        conn.commit()
        
        return {
            'id': result['id'],
            'userId': result['user_id'],
            'category': result['category'],
            'name': result['name'],
            'icon': result['icon'],
            'color': result['color'],
            'fieldSchema': result['field_schema'],
            'aggregationType': result['aggregation_type'],
            'primaryUnit': result['primary_unit'],
            'isFavorite': result.get('is_favorite', False),
            'isActive': result['is_active']
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def update_event_type(event_type_id, user_id, updates):
    """Update a custom event type (only user-defined types can be updated)."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Build dynamic update query
        fields = []
        values = []
        
        if 'name' in updates:
            fields.append("name = %s")
            values.append(updates['name'])
        if 'icon' in updates:
            fields.append("icon = %s")
            values.append(updates['icon'])
        if 'color' in updates:
            fields.append("color = %s")
            values.append(updates['color'])
        if 'aggregationType' in updates:
            fields.append("aggregation_type = %s")
            values.append(updates['aggregationType'])
        if 'trackingType' in updates:
            fields.append("tracking_type = %s")
            values.append(updates['trackingType'])
        if 'primaryUnit' in updates:
            fields.append("primary_unit = %s")
            values.append(updates['primaryUnit'])
        
        # fieldSchema update is more complex, usually replacement
        if 'fieldSchema' in updates:
            fields.append("field_schema = %s")
            values.append(json.dumps(updates['fieldSchema']))
            
        if not fields:
            return False
            
        fields.append("updated_at = CURRENT_TIMESTAMP")
        
        query = f"UPDATE event_types SET {', '.join(fields)} WHERE id = %s AND user_id = %s"
        values.extend([event_type_id, user_id])
        
        cur.execute(query, tuple(values))
        updated = cur.rowcount > 0
        conn.commit()
        return updated
    finally:
        conn.close()

def delete_event_type(event_type_id, user_id):
    """Soft delete an event type."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE event_types SET is_active = false WHERE id = %s AND user_id = %s", (event_type_id, user_id))
        deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    finally:
        conn.close()

def toggle_event_type_favorite(user_id, event_type_id, is_favorite):
    """Toggle favorite status for an event type."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        if is_favorite:
            # Add to favorites
            cur.execute("""
                INSERT INTO favorite_event_types (user_id, event_type_id)
                VALUES (%s, %s)
                ON CONFLICT (user_id, event_type_id) DO NOTHING
            """, (user_id, event_type_id))
        else:
            # Remove from favorites
            cur.execute("""
                DELETE FROM favorite_event_types 
                WHERE user_id = %s AND event_type_id = %s
            """, (user_id, event_type_id))
        conn.commit()
        return True
    finally:
        conn.close()


# ============================================================================
# GOALS FUNCTIONS
# ============================================================================

def set_goal(user_id, event_type_id, target_value, period='daily'):
    """Set or update a goal for an event type."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Check if goal exists to update or insert
        # We assume one goal per event_type per user for now (for 'daily' period)
        # Using a deterministic ID generation or just querying first
        
        # Let's check first
        cur.execute("""
            SELECT id FROM goals 
            WHERE user_id = %s AND event_type_id = %s AND period = %s
        """, (user_id, event_type_id, period))
        existing = cur.fetchone()
        
        goal_id = existing['id'] if existing else f"goal_{user_id[:8]}_{event_type_id}_{period}"
        
        if existing:
             cur.execute("""
                UPDATE goals 
                SET target_value = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (target_value, goal_id))
        else:
            cur.execute("""
                INSERT INTO goals (id, user_id, event_type_id, target_value, period)
                VALUES (%s, %s, %s, %s, %s)
            """, (goal_id, user_id, event_type_id, target_value, period))
            
        conn.commit()
        return {'id': goal_id, 'userId': user_id, 'eventTypeId': event_type_id, 'targetValue': target_value, 'period': period}
    finally:
        conn.close()

def get_user_goals(user_id):
    """Get all goals for a user."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT * FROM goals WHERE user_id = %s
        """, (user_id,))
        goals = cur.fetchall()
        
        return [{
            'id': g['id'],
            'userId': g['user_id'],
            'eventTypeId': g['event_type_id'],
            'targetValue': g['target_value'],
            'period': g['period'],
            'createdAt': g['created_at'].isoformat() if g['created_at'] else None
        } for g in goals]
    finally:
        conn.close()

def delete_goal(goal_id, user_id):
    """Delete a goal."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM goals WHERE id = %s AND user_id = %s", (goal_id, user_id))
        deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    finally:
        conn.close()

def log_event(event_data):
    """Log a new event."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO events (id, user_id, event_type_id, timestamp, category, data, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING *
        """, (
            event_data['id'],
            event_data['userId'],
            event_data['eventTypeId'],
            event_data['timestamp'],
            event_data['category'],
            json.dumps(event_data['data']),
            event_data.get('notes', '')
        ))
        
        result = cur.fetchone()
        conn.commit()
        
        # Trigger weight auto-fill if this is a weight event
        if event_data['eventTypeId'] == 'weight':
            try:
                fill_and_interpolate_weight_data(event_data['userId'], event_data['timestamp'])
            except Exception as e:
                print(f"Warning: Failed to auto-fill weight data: {e}")
        
        return {
            'id': result['id'],
            'userId': result['user_id'],
            'eventTypeId': result['event_type_id'],
            'timestamp': result['timestamp'],
            'category': result['category'],
            'data': result['data'],
            'notes': result['notes'],
            'createdAt': result['created_at'].isoformat() if result['created_at'] else None
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def upsert_daily_event(user_id, event_type_id, date_str, data, category):
    """
    Update or Insert an event for a specific day.
    Useful for synced data like steps where we want the 'latest' total for the day.
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Check for existing event of this type on this day
        # We assume timestamp is stored as milliseconds. 
        # We need to find the range for the given date (UTC? Local? Passed date_str should be handled).
        # Actually, for simplicity, let's assume the caller passes a timestamp or we construct one.
        # But 'date_str' implies ISO date "YYYY-MM-DD".
        # Let's rely on the caller passing a timestamp that falls into that day, 
        # OR better: The caller passes the EXACT timestamp of the sync.
        
        # Wait, if we 'upsert' for a DAY, we need to know the Day boundaries.
        # But user timezones make this hard on backend.
        # A simpler 'sync' approach:
        # Just find the MOST RECENT event of this type for this user.
        # IF it was today (based on server time? or provided date?), update it.
        # ELSE create new.
        
        # BETTER APPROACH asked by Prompt: "overwrite any existing step count for the current day"
        # We will require an 'identifier' for the day, or we blindly update the last one if it matches the date.
        
        # Let's try to match by exact date-string in 'data' or a specific tag? 
        # No, let's use a convention: The 'notes' field could store "Synced from iOS: YYYY-MM-DD"
        # Or just search for event in range.
        
        # Provided Plan says: "Checks for an existing event of event_type_id for the given date."
        # We will expect the caller to convert "YYYY-MM-DD" to a timestamp range or similar.
        # Let's stick to: We look for an event w/ timestamp roughly in the last 24h?
        # No, that's sloppy.
        
        # Re-reading Plan: "Accept JSON: { steps, date, userId }"
        # The 'date' is ISO string. 
        # We can store this 'date' string in the 'notes' or a new field to guarantee uniqueness per day?
        # Or just query: SELECT * FROM events WHERE ... AND notes = 'iOS Sync: <DATE>'
        
        search_note = f"iOS Sync: {date_str}"
        
        cur.execute("""
            SELECT id FROM events 
            WHERE user_id = %s 
            AND event_type_id = %s 
            AND notes = %s
            LIMIT 1
        """, (user_id, event_type_id, search_note))
        
        existing = cur.fetchone()
        
        import time
        from datetime import datetime
        # If we have a date string "2023-10-27", we can make a timestamp around noon that day?
        # Or just Current Time if it's "today".
        # Let's use Current Time for the timestamp if it's new, but keep the 'date' in notes for the unique constraint.
        # Actually, if we backfill, we want the timestamp to reflect that date.
        
        try:
            # Parse YYYY-MM-DD
            dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            # If it's just a date, fromisoformat might fail if not careful, but ISO 8601 usually OK.
            # If input is '2023-01-01', fromisoformat works in Py 3.7+.
            # We want a timestamp in MS.
            # Let's set it to Noon UTC on that day to be safe? 
            # Or simpler: The user script sends current time ISO.
            timestamp = int(dt.timestamp() * 1000)
        except:
             timestamp = int(time.time() * 1000)

        if existing:
            # Update
            event_id = existing['id']
            cur.execute("""
                UPDATE events 
                SET data = %s, timestamp = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (json.dumps(data), timestamp, event_id))
            action = 'updated'
            new_id = event_id
        else:
            # Insert
            import uuid
            new_id = f"evt_{uuid.uuid4().hex[:12]}"
            cur.execute("""
                INSERT INTO events (id, user_id, event_type_id, timestamp, category, data, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (new_id, user_id, event_type_id, timestamp, category, json.dumps(data), search_note))
            action = 'created'
            
        conn.commit()
        return {'id': new_id, 'action': action}
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_events(user_id, filters=None):
    """Get events with optional filtering."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        query = "SELECT * FROM events WHERE user_id = %s"
        params = [user_id]
        
        if filters:
            if 'category' in filters:
                query += " AND category = %s"
                params.append(filters['category'])
            
            if 'eventTypeId' in filters:
                query += " AND event_type_id = %s"
                params.append(filters['eventTypeId'])
            
            if 'startDate' in filters:
                query += " AND timestamp >= %s"
                params.append(filters['startDate'])
            
            if 'endDate' in filters:
                query += " AND timestamp <= %s"
                params.append(filters['endDate'])
        
        query += " ORDER BY timestamp DESC"
        
        if filters and 'limit' in filters:
            query += " LIMIT %s"
            params.append(filters['limit'])
        
        cur.execute(query, tuple(params))
        events = cur.fetchall()
        
        results = []
        for event in events:
            results.append({
                'id': event['id'],
                'userId': event['user_id'],
                'eventTypeId': event['event_type_id'],
                'timestamp': event['timestamp'],
                'category': event['category'],
                'data': event['data'],
                'notes': event['notes'],
                'createdAt': event['created_at'].isoformat() if event['created_at'] else None
            })
        
        return results
    finally:
        conn.close()

def get_event(event_id, user_id):
    """Get a specific event."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM events WHERE id = %s AND user_id = %s", (event_id, user_id))
        event = cur.fetchone()
        
        if not event:
            return None
        
        return {
            'id': event['id'],
            'userId': event['user_id'],
            'eventTypeId': event['event_type_id'],
            'timestamp': event['timestamp'],
            'category': event['category'],
            'data': event['data'],
            'notes': event['notes'],
            'createdAt': event['created_at'].isoformat() if event['created_at'] else None
        }
    finally:
        conn.close()

def update_event(event_id, user_id, updates):
    """Update an event."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        fields = []
        values = []
        
        if 'data' in updates:
            fields.append("data = %s")
            values.append(json.dumps(updates['data']))
        
        if 'notes' in updates:
            fields.append("notes = %s")
            values.append(updates['notes'])
        
        if 'timestamp' in updates:
            fields.append("timestamp = %s")
            values.append(updates['timestamp'])
        
        if not fields:
            return False
        
        fields.append("updated_at = CURRENT_TIMESTAMP")
        
        query = f"UPDATE events SET {', '.join(fields)} WHERE id = %s AND user_id = %s"
        values.extend([event_id, user_id])
        
        cur.execute(query, tuple(values))
        updated = cur.rowcount > 0
        conn.commit()
        
        # Trigger weight auto-fill if this is a weight event
        if updated:
            # Get the event type to check if it's a weight event
            cur.execute("SELECT event_type_id FROM events WHERE id = %s", (event_id,))
            event = cur.fetchone()
            if event and event['event_type_id'] == 'weight':
                try:
                    fill_and_interpolate_weight_data(user_id)
                except Exception as e:
                    print(f"Warning: Failed to auto-fill weight data: {e}")
        
        return updated
    finally:
        conn.close()

def delete_event(event_id, user_id):
    """Delete an event."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Check if this is a weight event before deleting
        cur.execute("SELECT event_type_id FROM events WHERE id = %s AND user_id = %s", (event_id, user_id))
        event = cur.fetchone()
        is_weight_event = event and event['event_type_id'] == 'weight'
        
        cur.execute("DELETE FROM events WHERE id = %s AND user_id = %s", (event_id, user_id))
        deleted = cur.rowcount > 0
        conn.commit()
        
        # Trigger weight auto-fill if this was a weight event
        if deleted and is_weight_event:
            try:
                fill_and_interpolate_weight_data(user_id)
            except Exception as e:
                print(f"Warning: Failed to auto-fill weight data: {e}")
        
        return deleted
    finally:
        conn.close()


# ============================================================================
# STATS FUNCTIONS
# ============================================================================

def get_stats_summary(user_id, start_date=None, end_date=None):
    """Get overall stats summary across all categories."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        query = """
            SELECT 
                category,
                event_type_id,
                COUNT(*) as event_count
            FROM events
            WHERE user_id = %s
        """
        params = [user_id]
        
        if start_date:
            query += " AND timestamp >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND timestamp <= %s"
            params.append(end_date)
        
        query += " GROUP BY category, event_type_id ORDER BY category, event_type_id"
        
        cur.execute(query, tuple(params))
        results = cur.fetchall()
        
        # Group by category
        summary = {}
        for row in results:
            category = row['category']
            if category not in summary:
                summary[category] = {
                    'category': category,
                    'totalEvents': 0,
                    'eventTypes': {}
                }
            
            summary[category]['totalEvents'] += row['event_count']
            summary[category]['eventTypes'][row['event_type_id']] = row['event_count']
        
        return list(summary.values())
    finally:
        conn.close()

def get_category_stats(user_id, category, start_date=None, end_date=None):
    """Get detailed stats for a specific category."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        query = """
            SELECT 
                event_type_id,
                data,
                timestamp
            FROM events
            WHERE user_id = %s AND category = %s
        """
        params = [user_id, category]
        
        if start_date:
            query += " AND timestamp >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND timestamp <= %s"
            params.append(end_date)
        
        query += " ORDER BY timestamp DESC"
        
        cur.execute(query, tuple(params))
        events = cur.fetchall()
        
        # Aggregate by event type
        stats = {}
        for event in events:
            event_type_id = event['event_type_id']
            if event_type_id not in stats:
                stats[event_type_id] = {
                    'eventTypeId': event_type_id,
                    'count': 0,
                    'aggregatedData': {}
                }
            
            stats[event_type_id]['count'] += 1
            
            # Aggregate numeric fields
            data = event['data']
            for key, value in data.items():
                if isinstance(value, (int, float)):
                    if key not in stats[event_type_id]['aggregatedData']:
                        stats[event_type_id]['aggregatedData'][key] = 0
                    stats[event_type_id]['aggregatedData'][key] += value
        
        return list(stats.values())
    finally:
        conn.close()

def get_event_type_stats(user_id, event_type_id, start_date=None, end_date=None):
    """Get detailed stats for a specific event type."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        query = """
            SELECT data, timestamp
            FROM events
            WHERE user_id = %s AND event_type_id = %s
        """
        params = [user_id, event_type_id]
        
        if start_date:
            query += " AND timestamp >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND timestamp <= %s"
            params.append(end_date)
        
        query += " ORDER BY timestamp DESC"
        
        cur.execute(query, tuple(params))
        events = cur.fetchall()
        
        # Aggregate all numeric fields
        aggregated = {}
        count = len(events)
        
        for event in events:
            data = event['data']
            for key, value in data.items():
                if isinstance(value, (int, float)):
                    if key not in aggregated:
                        aggregated[key] = {'sum': 0, 'count': 0, 'values': []}
                    aggregated[key]['sum'] += value
                    aggregated[key]['count'] += 1
                    aggregated[key]['values'].append(value)
        
        # Calculate averages and other stats
        stats = {
            'eventTypeId': event_type_id,
            'totalEvents': count,
            'fields': {}
        }
        
        for key, data in aggregated.items():
            stats['fields'][key] = {
                'sum': data['sum'],
                'average': data['sum'] / data['count'] if data['count'] > 0 else 0,
                'min': min(data['values']) if data['values'] else 0,
                'max': max(data['values']) if data['values'] else 0
            }
        
        return stats
    finally:
        conn.close()

def get_todays_stats(user_id, start_timestamp=None, end_timestamp=None):
    """Get aggregated stats for today for all event types."""
    import time
    from datetime import datetime, timezone
    
    # Use provided timestamp or fallback to server UTC midnight
    if start_timestamp is None:
        now = datetime.now(timezone.utc)
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_timestamp = int(start_of_day.timestamp() * 1000) # milliseconds
    
    if end_timestamp is None:
        # Default to 24 hour window
        end_timestamp = start_timestamp + (24 * 60 * 60 * 1000)

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        results = {}
        
        # 1. Get Event Types to know aggregation rules
        cur.execute("SELECT id, aggregation_type, primary_unit FROM event_types WHERE user_id = %s OR user_id IS NULL", (user_id,))
        event_types = {et['id']: et for et in cur.fetchall()}
        
        # 2. Calculate MEAL calories (special case)
        # Only if 'meal' exists and is active (checked implicitly by inclusion in stats)
        cur.execute("""
            SELECT 
                SUM(calories) as total_calories,
                SUM(protein) as total_protein,
                SUM(carbs) as total_carbs,
                SUM(fat) as total_fat
            FROM meals 
            WHERE user_id = %s AND timestamp >= %s AND timestamp < %s
        """, (user_id, start_timestamp, end_timestamp))
        meal_stats = cur.fetchone()
        
        if 'meal' in event_types:
            results['meal'] = {
                'value': meal_stats['total_calories'] if meal_stats['total_calories'] else 0,
                'unit': 'kcal'
            }
            # Inject Virtual Macro Stats
            if meal_stats['total_protein'] is not None:
                results['protein'] = {'value': meal_stats['total_protein'], 'unit': 'g'}
            if meal_stats['total_carbs'] is not None:
                results['carbs'] = {'value': meal_stats['total_carbs'], 'unit': 'g'}
            if meal_stats['total_fat'] is not None:
                results['fat'] = {'value': meal_stats['total_fat'], 'unit': 'g'}
            
        # 3. Calculate OTHER Events based on aggr type
        cur.execute("""
            SELECT event_type_id, data, timestamp
            FROM events 
            WHERE user_id = %s AND timestamp >= %s AND timestamp < %s
            ORDER BY timestamp ASC
        """, (user_id, start_timestamp, end_timestamp))
        todays_events = cur.fetchall()
        
        # Processing in python to handle JSONB logic flexibly
        temp_aggregates = {}
        
        for event in todays_events:
            et_id = event['event_type_id']
            if et_id not in event_types:
                continue
                
            et = event_types[et_id]
            aggr_type = et.get('aggregation_type', 'sum')
            
            # Skip meals as handled separately
            if et_id == 'meal':
                continue
                
            if et_id not in temp_aggregates:
                temp_aggregates[et_id] = 0
                
            data = event['data']
            value = 0
            
            # Extract value based on tracking type logic or common convention
            # Usually { 'value': 5 } or { 'amount': 100 } or { 'duration': 30 }
            # We look for the first number value we find if 'value' key missing
            if 'value' in data:
                 value = float(data['value'])
            elif isinstance(data, dict):
                # fallback: sum first numeric field found (e.g. 'amount', 'duration')
                for k, v in data.items():
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        value = v
                        break
            
            if aggr_type == 'sum' or aggr_type == 'sum_today':
                temp_aggregates[et_id] += value
            elif aggr_type == 'count':
                temp_aggregates[et_id] += 1
            elif aggr_type == 'last':
                # Relying on order (implied by fetch, but better to be explicit if we did DB sort)
                # Here we just overwrite, so last processed is "last" (if sorted by time)
                temp_aggregates[et_id] = value
            elif aggr_type == 'max':
                if et_id not in temp_aggregates:
                     temp_aggregates[et_id] = value
                else:
                     temp_aggregates[et_id] = max(temp_aggregates[et_id], value)

        # Format results
        for et_id, val in temp_aggregates.items():
            results[et_id] = {
                'value': val,
                'unit': event_types[et_id].get('primary_unit', '')
            }
            
        return results
            
    finally:
        conn.close()

# ============================================================================
# CHART DATA FUNCTIONS
# ============================================================================

def get_chart_data(user_id, event_type_ids, start_date, end_date, aggregation_overrides=None, field_overrides=None, granularity='day', timezone_offset=0):
    """
    Get chart data for multiple event types, aggregated by day or hour.
    
    Args:
        user_id: User ID
        event_type_ids: List of event type IDs to chart
        start_date: Start timestamp in milliseconds (UTC timestamp of user's local start time)
        end_date: End timestamp in milliseconds (UTC timestamp of user's local end time)
        aggregation_overrides: Dict of {eventTypeId: aggregationType} for per-series overrides
        field_overrides: Dict of {eventTypeId: fieldName} for specifying which field to extract
        granularity: 'day' (default) or 'hour'
        timezone_offset: Client timezone offset in minutes (UTC - Local). e.g. PST is 480.
    
    Returns:
        {
            labels: ["2026-01-12", "2026-01-13", ...],
            datasets: [...]
        }
    """
    from datetime import datetime, timedelta
    
    if aggregation_overrides is None:
        aggregation_overrides = {}
    if field_overrides is None:
        field_overrides = {}
    
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # 1. Get event type metadata
        placeholders = ','.join(['%s'] * len(event_type_ids))
        cur.execute(f"""
            SELECT id, name, icon, color, aggregation_type, primary_unit, field_schema
            FROM event_types
            WHERE id IN ({placeholders})
        """, tuple(event_type_ids))
        
        event_types = {et['id']: et for et in cur.fetchall()}
        
        # 2. Generate labels from start to end (Adjusted to Local Time)
        # Shift timestamps to user's local time frame for iteration
        tz_offset_ms = timezone_offset * 60 * 1000
        adjusted_start_ms = start_date - tz_offset_ms
        adjusted_end_ms = end_date - tz_offset_ms
        
        start_dt = datetime.utcfromtimestamp(adjusted_start_ms / 1000)
        end_dt = datetime.utcfromtimestamp(adjusted_end_ms / 1000)
        
        labels = []
        
        if granularity == 'hour':
            # Hourly labels: YYYY-MM-DD HH:00
            current = start_dt.replace(minute=0, second=0, microsecond=0)
            # Ensure we cover until end_dt
            while current <= end_dt:
                labels.append(current.strftime('%Y-%m-%d %H:00'))
                current += timedelta(hours=1)
        else:
            # Daily labels: YYYY-MM-DD
            current = start_dt.replace(hour=0, minute=0, second=0, microsecond=0)
            end_day = end_dt.replace(hour=0, minute=0, second=0, microsecond=0)
            
            while current <= end_day:
                labels.append(current.strftime('%Y-%m-%d'))
                current += timedelta(days=1)
        
        # Separate meal type from other event types
        has_meal = 'meal' in event_type_ids
        other_event_type_ids = [et_id for et_id in event_type_ids if et_id != 'meal']
        
        # Structure: { eventTypeId: { 'LABEL': [values], ... } }
        grouped = {et_id: {label: [] for label in labels} for et_id in event_type_ids}
        
        # Helper to get label from timestamp (Adjusted to Local Time)
        def get_label_from_ts(ts):
            adjusted_ts = ts - tz_offset_ms
            dt = datetime.utcfromtimestamp(adjusted_ts / 1000)
            if granularity == 'hour':
                return dt.strftime('%Y-%m-%d %H:00')
            else:
                return dt.strftime('%Y-%m-%d')

        # 3a. Handle MEAL type specially (from meals table)
        if has_meal:
            meal_field = field_overrides.get('meal', 'calories')
            # Map frontend field names to DB column names
            meal_field_map = {
                'calories': 'calories',
                'protein': 'protein',
                'carbs': 'carbs',
                'fat': 'fat',
                'fiber': 'fiber',
                'sugar': 'sugar',
                'cholesterol': 'cholesterol',
                'sodium': 'sodium',
                'saturatedFat': 'saturated_fat',
                'transFat': 'trans_fat',
                'polyunsaturatedFat': 'polyunsaturated_fat',
                'monounsaturatedFat': 'monounsaturated_fat',
                'addedSugar': 'added_sugar',
                'vitaminD': 'vitamin_d',
                'calcium': 'calcium',
                'iron': 'iron',
                'potassium': 'potassium',
                'vitaminC': 'vitamin_c'
            }
            db_field = meal_field_map.get(meal_field, 'calories')
            
            # Fetch raw timestamp, no DATE conversion in SQL
            cur.execute(f"""
                SELECT 
                    {db_field} as value,
                    timestamp
                FROM meals
                WHERE user_id = %s 
                AND timestamp >= %s 
                AND timestamp <= %s
                ORDER BY timestamp ASC
            """, (user_id, start_date, end_date))
            
            meal_rows = cur.fetchall()
            for row in meal_rows:
                date_str = get_label_from_ts(row['timestamp'])
                
                if date_str and date_str in grouped['meal']:
                    val = row['value']
                    if val is not None:
                        grouped['meal'][date_str].append(float(val))
        
        # 3b. Query events for other event types
        if other_event_type_ids:
            other_placeholders = ','.join(['%s'] * len(other_event_type_ids))
            
            # Widen the search window by 24h to handle timezone offsets and edge cases
            # so we don't miss events that belong to the first/last day labels
            query_start = start_date - 86400000
            query_end = end_date + 86400000
            
            cur.execute(f"""
                SELECT 
                    event_type_id,
                    data,
                    timestamp
                FROM events
                WHERE user_id = %s 
                AND event_type_id IN ({other_placeholders})
                AND timestamp >= %s 
                AND timestamp <= %s
                ORDER BY timestamp ASC
            """, (user_id, *other_event_type_ids, query_start, query_end))
            
            events = cur.fetchall()
            
            for event in events:
                et_id = event['event_type_id']
                date_str = get_label_from_ts(event['timestamp'])
                
                if not date_str or date_str not in grouped[et_id]:
                    continue
                
                # Extract numeric value from data
                data = event['data']
                value = 0
                
                # Use field override if specified
                selected_field = field_overrides.get(et_id)
                if selected_field and selected_field in data:
                    val = data[selected_field]
                    if isinstance(val, (int, float)) and not isinstance(val, bool):
                        value = float(val)
                elif 'value' in data:
                    value = float(data['value'])
                elif 'count' in data:
                    value = float(data['count'])
                elif 'amount' in data:
                    value = float(data['amount'])
                elif 'duration' in data:
                    value = float(data['duration'])
                elif 'reps' in data:
                    value = float(data['reps'])
                elif 'rating' in data:
                    value = float(data['rating'])
                elif isinstance(data, dict):
                    # Fallback: take first numeric value
                    for k, v in data.items():
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            value = float(v)
                            break
                
                grouped[et_id][date_str].append(value)
        
        # 3c. Post-processing for Body Weight (Linear Interpolation)
        if 'weight' in event_type_ids and 'weight' in grouped:
             # Find the latest weight BEFORE the start date for forward filling initial gap
             cur.execute("""
                 SELECT data, timestamp
                 FROM events
                 WHERE user_id = %s
                 AND event_type_id = 'weight'
                 AND timestamp < %s
                 ORDER BY timestamp DESC
                 LIMIT 1
             """, (user_id, start_date))
             
             prev_weight_row = cur.fetchone()
             last_val = None
             if prev_weight_row:
                 data = prev_weight_row['data']
                 if 'weight' in data:
                     last_val = float(data['weight'])

             # Flatten the daily values to a single list (taking the last value if multiple exist for a day)
             daily_weights = []
             for label in labels:
                 vals = grouped['weight'][label]
                 if vals:
                     daily_weights.append(vals[-1]) # Use last value of the day
                 else:
                     daily_weights.append(None)
             
             # Perform Interpolation
             n = len(daily_weights)
             for i in range(n):
                 if daily_weights[i] is not None:
                     last_val = daily_weights[i]
                     continue
                
                 # Value is None, need to fill
                 if last_val is None:
                     # Start of chart and no history: leave as None
                     continue
                
                 # We have a last_val, look ahead for next value
                 next_val = None
                 
                 for j in range(i + 1, n):
                     if daily_weights[j] is not None:
                         next_val = daily_weights[j]
                         # Gap calculation
                         # i is the current empty slot index
                         # prev_index would be i - 1 (where last_val came from)
                         # gap width = j - (i - 1)
                         gap_width = j - (i - 1)
                         
                         slope = (next_val - last_val) / gap_width
                         interpolated_val = last_val + slope
                         
                         daily_weights[i] = interpolated_val
                         last_val = interpolated_val # Update for potential next iteration check
                         break
                 
                 if next_val is None:
                     # Forward Fill (no future value found)
                     daily_weights[i] = last_val
            
             # Update grouped['weight'] with filled values
             for idx, label in enumerate(labels):
                 val = daily_weights[idx]
                 if val is not None:
                     grouped['weight'][label] = [val]
                 else:
                     grouped['weight'][label] = [] # Keep empty if no start value

        # 4. Aggregate values by type's aggregation method
        datasets = []
        
        for et_id in event_type_ids:
            if et_id not in event_types:
                continue
                
            et = event_types[et_id]
            
            # Use override aggregation if provided, else use event type default
            agg_type = aggregation_overrides.get(et_id, et.get('aggregation_type', 'sum'))
            
            # Determine selected field and unit for display
            selected_field = field_overrides.get(et_id)
            unit = et.get('primary_unit', '')
            
            # For meal type, show the specific nutrient name
            if et_id == 'meal':
                if selected_field:
                    unit = selected_field
                else:
                    unit = 'kcal'  # Default for meal if no field selected
            
            data_points = []
            for label in labels:
                values = grouped[et_id][label]
                
                if not values:
                    # For cumulative metrics (sum/count), missing data implies 0.
                    # For state metrics (average/min/max/last), missing data is just missing (gap).
                    if agg_type in ['sum', 'sum_today', 'count']:
                         data_points.append(0)
                    else:
                         data_points.append(None)
                elif agg_type == 'sum' or agg_type == 'sum_today':
                    data_points.append(sum(values))
                elif agg_type == 'average':
                    data_points.append(sum(values) / len(values))
                elif agg_type == 'count':
                    data_points.append(len(values))
                elif agg_type == 'last':
                    data_points.append(values[-1])
                elif agg_type == 'max':
                    data_points.append(max(values))
                elif agg_type == 'min':
                    data_points.append(min(values))
                else:
                    data_points.append(sum(values))  # Default to sum
            
            datasets.append({
                'eventTypeId': et_id,
                'name': et.get('name', et_id),
                'icon': et.get('icon', '📊'),
                'unit': unit,
                'color': et.get('color', '#9C27B0'),
                'aggregationType': agg_type,
                'field': selected_field,
                'data': data_points
            })
        
        return {
            'labels': labels,
            'datasets': datasets
        }

    finally:
        conn.close()


def get_maintenance_calories(user_id, start_date, end_date, timezone_offset=0):
    """
    Estimate true maintenance calories from logged weight + calorie data over a date range.

    Uses a least-squares linear regression over REAL (non-auto-generated) weight
    entries to find the weight trend (lbs/day), converts that trend to a calorie
    surplus/deficit via 3500 kcal/lb, and combines it with the average daily
    calorie intake (averaged only over days that actually have logged meals).

    Args:
        user_id: User ID
        start_date: Start timestamp in milliseconds
        end_date: End timestamp in milliseconds
        timezone_offset: Minutes to offset from UTC (JS getTimezoneOffset() convention)

    Returns dict with estimate, mean_daily_intake, weight trend, coverage stats, and warnings.
    """
    from datetime import datetime

    tz_offset_ms = timezone_offset * 60 * 1000

    def local_day_label(ts):
        adjusted_ts = ts - tz_offset_ms
        return datetime.utcfromtimestamp(adjusted_ts / 1000).strftime('%Y-%m-%d')

    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Build the list of local-day labels covered by the range (for range_days / missing-day counts)
        start_label = local_day_label(start_date)
        end_label = local_day_label(end_date)
        start_dt = datetime.strptime(start_label, '%Y-%m-%d')
        end_dt = datetime.strptime(end_label, '%Y-%m-%d')
        range_days = (end_dt - start_dt).days + 1

        # 1. Weight events in range, split real vs auto-generated
        cur.execute("""
            SELECT data, timestamp
            FROM events
            WHERE user_id = %s
            AND event_type_id = 'weight'
            AND timestamp >= %s AND timestamp <= %s
            ORDER BY timestamp ASC
        """, (user_id, start_date, end_date))
        weight_rows = cur.fetchall()

        real_points_by_day = {}
        for row in weight_rows:
            weight_val = row['data'].get('weight')
            if weight_val is None:
                continue
            is_auto = row['data'].get('_auto_generated') in ('true', True)
            if is_auto:
                continue
            day_label = local_day_label(row['timestamp'])
            # If multiple real entries land on the same day, keep the latest
            real_points_by_day[day_label] = float(weight_val)

        real_weigh_in_count = len(real_points_by_day)

        # 2. Meal calories in range, grouped by local day
        cur.execute("""
            SELECT calories, timestamp
            FROM meals
            WHERE user_id = %s
            AND timestamp >= %s AND timestamp <= %s
            ORDER BY timestamp ASC
        """, (user_id, start_date, end_date))
        meal_rows = cur.fetchall()

        calories_by_day = {}
        for row in meal_rows:
            if row['calories'] is None:
                continue
            day_label = local_day_label(row['timestamp'])
            calories_by_day.setdefault(day_label, 0.0)
            calories_by_day[day_label] += float(row['calories'])

        days_with_meals = len(calories_by_day)
        days_missing_calories = range_days - days_with_meals

        warnings = []

        # 3. Mean daily intake (only over days with logged meals)
        mean_daily_intake = None
        if days_with_meals > 0:
            mean_daily_intake = sum(calories_by_day.values()) / days_with_meals

        if days_missing_calories > 0:
            warnings.append({
                'code': 'missing_calories',
                'message': f'{days_missing_calories} of {range_days} days have no calorie logs; the average is computed only from logged days.',
                'count': days_missing_calories
            })

        # 4. Weight trend via least-squares regression over real weigh-ins only
        estimate = None
        slope = None
        weight_trend_total = None

        if real_weigh_in_count < 2:
            warnings.append({
                'code': 'insufficient_weight_data',
                'message': f'Only {real_weigh_in_count} real weight entr{"y" if real_weigh_in_count == 1 else "ies"} in this range; at least 2 are needed to estimate a trend.',
                'count': real_weigh_in_count
            })
        else:
            xs = []
            ys = []
            for day_label, weight_val in real_points_by_day.items():
                day_dt = datetime.strptime(day_label, '%Y-%m-%d')
                xs.append((day_dt - start_dt).days)
                ys.append(weight_val)

            n = len(xs)
            sum_x = sum(xs)
            sum_y = sum(ys)
            sum_xy = sum(x * y for x, y in zip(xs, ys))
            sum_x2 = sum(x * x for x in xs)
            denom = n * sum_x2 - sum_x * sum_x

            if denom == 0:
                warnings.append({
                    'code': 'insufficient_weight_data',
                    'message': 'All real weight entries fall on the same day; cannot compute a trend.',
                    'count': real_weigh_in_count
                })
            else:
                slope = (n * sum_xy - sum_x * sum_y) / denom
                weight_trend_total = slope * (range_days - 1)
                if mean_daily_intake is not None:
                    estimate = mean_daily_intake - (slope * 3500)

        # 5. Staleness: no real weigh-in within 3 days of end_date
        if real_weigh_in_count > 0:
            last_real_day = max(
                datetime.strptime(d, '%Y-%m-%d') for d in real_points_by_day.keys()
            )
            days_since_last_real = (end_dt - last_real_day).days
            if days_since_last_real > 3:
                warnings.append({
                    'code': 'stale_weight',
                    'message': 'Your most recent weight is estimated/interpolated, not a fresh log — log a current weigh-in for an accurate result.',
                    'count': days_since_last_real
                })

        # 6. Range too short
        if range_days < 14:
            warnings.append({
                'code': 'too_short',
                'message': f'Range is only {range_days} days; short-term weight trends are noisy. Consider at least 2 weeks for a reliable estimate.',
                'count': range_days
            })

        return {
            'estimate': estimate,
            'mean_daily_intake': mean_daily_intake,
            'weight_trend_lbs_per_day': slope,
            'weight_trend_lbs_total': weight_trend_total,
            'range_days': range_days,
            'real_weigh_in_count': real_weigh_in_count,
            'days_with_meals': days_with_meals,
            'days_missing_calories': days_missing_calories,
            'warnings': warnings
        }

    finally:
        conn.close()


# ============================================================================
# USER PROFILE FUNCTIONS
# ============================================================================

def get_user_profile(user_id):
    """Get user profile by user ID."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM user_profiles WHERE user_id = %s", (user_id,))
        profile = cur.fetchone()
        
        if not profile:
            return None
        
        return {
            'userId': profile['user_id'],
            'sex': profile['sex'],
            'birthdate': profile['birthdate'].isoformat() if profile['birthdate'] else None,
            'heightInches': profile['height_inches'],
            'createdAt': profile['created_at'].isoformat() if profile['created_at'] else None,
            'updatedAt': profile['updated_at'].isoformat() if profile['updated_at'] else None
        }
    finally:
        conn.close()


def create_or_update_user_profile(user_id, profile_data):
    """Create or update user profile."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO user_profiles (user_id, sex, birthdate, height_inches, updated_at)
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (user_id) DO UPDATE SET
                sex = EXCLUDED.sex,
                birthdate = EXCLUDED.birthdate,
                height_inches = EXCLUDED.height_inches,
                updated_at = CURRENT_TIMESTAMP
            RETURNING *
        """, (
            user_id,
            profile_data.get('sex'),
            profile_data.get('birthdate'),
            profile_data.get('heightInches')
        ))
        
        result = cur.fetchone()
        conn.commit()
        
        return {
            'userId': result['user_id'],
            'sex': result['sex'],
            'birthdate': result['birthdate'].isoformat() if result['birthdate'] else None,
            'heightInches': result['height_inches'],
            'createdAt': result['created_at'].isoformat() if result['created_at'] else None,
            'updatedAt': result['updated_at'].isoformat() if result['updated_at'] else None
        }
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def get_latest_body_weight(user_id):
    """Get the most recent body weight from events table."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Get the latest weight event for this user
        cur.execute("""
            SELECT data, timestamp
            FROM events
            WHERE user_id = %s AND event_type_id = 'weight'
            ORDER BY timestamp DESC
            LIMIT 1
        """, (user_id,))
        
        result = cur.fetchone()
        
        if not result:
            return None
        
        return {
            'weight': result['data'].get('weight'),
            'timestamp': result['timestamp']
        }
    finally:
        conn.close()

def fill_and_interpolate_weight_data(user_id, trigger_timestamp=None):
    """
    Fill and interpolate weight and body fat % data.
    
    This function:
    1. Finds all user-entered weight events (not auto-generated)
    2. For gaps between user entries: performs linear interpolation
    3. For dates after the latest entry: forward-fills with the latest values
    4. Creates/updates events with auto-generated flag
    
    Args:
        user_id: User ID
        trigger_timestamp: Optional timestamp that triggered this (for optimization)
    """
    from datetime import datetime, timedelta, timezone
    
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # 1. Get all user-entered weight events (where _auto_generated is not true)
        cur.execute("""
            SELECT id, data, timestamp
            FROM events
            WHERE user_id = %s 
            AND event_type_id = 'weight'
            AND (data->>'_auto_generated' IS NULL OR data->>'_auto_generated' = 'false')
            ORDER BY timestamp ASC
        """, (user_id,))
        
        user_events = cur.fetchall()
        
        if not user_events:
            # No user data, nothing to fill
            return
        
        # 2. Determine the date range to fill
        first_event_ts = user_events[0]['timestamp']
        last_event_ts = user_events[-1]['timestamp']
        
        # Convert to dates (UTC)
        first_date = datetime.utcfromtimestamp(first_event_ts / 1000).replace(hour=0, minute=0, second=0, microsecond=0)
        last_date = datetime.utcfromtimestamp(last_event_ts / 1000).replace(hour=0, minute=0, second=0, microsecond=0)
        
        # Extend forward-fill to today
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        end_date = max(last_date, today)
        
        # 3. Build a map of user-entered data by date
        user_data_by_date = {}
        for event in user_events:
            event_date = datetime.utcfromtimestamp(event['timestamp'] / 1000).replace(hour=0, minute=0, second=0, microsecond=0)
            date_str = event_date.strftime('%Y-%m-%d')
            user_data_by_date[date_str] = {
                'weight': event['data'].get('weight'),
                'body_fat_pct': event['data'].get('body_fat_pct'),
                'timestamp': event['timestamp']
            }
        
        # 4. Generate all dates in range and fill/interpolate
        current_date = first_date
        dates_to_process = []
        
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            dates_to_process.append((date_str, current_date))
            current_date += timedelta(days=1)
        
        # 5. For each date, determine the value (user data, interpolated, or forward-filled)
        filled_data = {}
        
        for date_str, date_obj in dates_to_process:
            if date_str in user_data_by_date:
                # User has data for this date, skip
                continue
            
            # Find previous and next user data points
            prev_date = None
            prev_data = None
            next_date = None
            next_data = None
            
            # Look backwards for previous data
            check_date = date_obj - timedelta(days=1)
            while check_date >= first_date:
                check_str = check_date.strftime('%Y-%m-%d')
                if check_str in user_data_by_date:
                    prev_date = check_str
                    prev_data = user_data_by_date[check_str]
                    break
                check_date -= timedelta(days=1)
            
            # Look forwards for next data
            check_date = date_obj + timedelta(days=1)
            while check_date <= end_date:
                check_str = check_date.strftime('%Y-%m-%d')
                if check_str in user_data_by_date:
                    next_date = check_str
                    next_data = user_data_by_date[check_str]
                    break
                check_date += timedelta(days=1)
            
            if prev_data is None:
                # No previous data, skip (shouldn't happen since we start from first_date)
                continue
            
            # Calculate values for weight and body_fat_pct independently
            weight_val = None
            body_fat_val = None
            
            # Handle weight
            if prev_data.get('weight') is not None:
                if next_data and next_data.get('weight') is not None:
                    # Interpolate weight
                    prev_weight = float(prev_data['weight'])
                    next_weight = float(next_data['weight'])
                    
                    # Calculate days between
                    prev_dt = datetime.strptime(prev_date, '%Y-%m-%d')
                    next_dt = datetime.strptime(next_date, '%Y-%m-%d')
                    current_dt = date_obj
                    
                    total_days = (next_dt - prev_dt).days
                    days_from_prev = (current_dt - prev_dt).days
                    
                    if total_days > 0:
                        weight_val = prev_weight + (next_weight - prev_weight) * (days_from_prev / total_days)
                else:
                    # Forward-fill weight
                    weight_val = float(prev_data['weight'])
            
            # Handle body_fat_pct
            if prev_data.get('body_fat_pct') is not None:
                if next_data and next_data.get('body_fat_pct') is not None:
                    # Interpolate body fat
                    prev_bf = float(prev_data['body_fat_pct'])
                    next_bf = float(next_data['body_fat_pct'])
                    
                    prev_dt = datetime.strptime(prev_date, '%Y-%m-%d')
                    next_dt = datetime.strptime(next_date, '%Y-%m-%d')
                    current_dt = date_obj
                    
                    total_days = (next_dt - prev_dt).days
                    days_from_prev = (current_dt - prev_dt).days
                    
                    if total_days > 0:
                        body_fat_val = prev_bf + (next_bf - prev_bf) * (days_from_prev / total_days)
                else:
                    # Forward-fill body fat
                    body_fat_val = float(prev_data['body_fat_pct'])
            
            # Store the filled data if we have at least one value
            if weight_val is not None or body_fat_val is not None:
                filled_data[date_str] = {
                    'weight': weight_val,
                    'body_fat_pct': body_fat_val,
                    'date_obj': date_obj
                }
        
        
        # 6. Delete ALL existing auto-generated events in the full range
        # This ensures we don't have duplicates and can recreate them fresh
        cur.execute("""
            DELETE FROM events
            WHERE user_id = %s 
            AND event_type_id = 'weight'
            AND data->>'_auto_generated' = 'true'
            AND timestamp >= %s
            AND timestamp <= %s
        """, (user_id, int(first_date.timestamp() * 1000), int((end_date + timedelta(days=1)).timestamp() * 1000)))
        
        
        # 7. Create new auto-generated events (only for dates without user data)
        for date_str, data_info in filled_data.items():
            # Skip if user already has data for this date
            if date_str in user_data_by_date:
                continue
                
            # Create timestamp at noon UTC for this date
            date_obj = data_info['date_obj']
            timestamp = int(date_obj.replace(hour=12).timestamp() * 1000)
            
            # Build data object
            event_data = {
                '_auto_generated': True
            }
            if data_info['weight'] is not None:
                event_data['weight'] = round(data_info['weight'], 2)
            if data_info['body_fat_pct'] is not None:
                event_data['body_fat_pct'] = round(data_info['body_fat_pct'], 2)
            
            # Create event
            event_id = f"evt_{uuid.uuid4().hex[:12]}"
            cur.execute("""
                INSERT INTO events (id, user_id, event_type_id, timestamp, category, data, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (event_id, user_id, 'weight', timestamp, 'Health', json.dumps(event_data), 'Auto-generated'))
        
        conn.commit()
        
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def user_exists(user_id):
    """
    Return True if this user_id has any footprint in the database.

    There is no users table — identity is just a string that appears on rows.
    The remote API uses this to reject unknown user ids so that a typo can never
    quietly bring a new "user" into existence. Note that event_types with a NULL
    user_id are system-defined and deliberately do not count as a match.
    """
    if not user_id:
        return False

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT (
                EXISTS(SELECT 1 FROM meals WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM events WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM user_profiles WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM user_categories WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM event_types WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM goals WHERE user_id = %s)
                OR EXISTS(SELECT 1 FROM favorite_event_types WHERE user_id = %s)
            ) AS found
        """, (user_id,) * 7)
        row = cur.fetchone()
        return bool(row and row['found'])
    finally:
        conn.close()

def list_known_users():
    """
    List every user_id that appears anywhere in the database, with a row count
    and the most recent activity timestamp (ms) so a remote caller can identify
    which id is theirs. Read-only; never creates anything.
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT user_id,
                   SUM(meal_count) AS meal_count,
                   SUM(event_count) AS event_count,
                   MAX(last_ts) AS last_ts
            FROM (
                SELECT user_id, COUNT(*) AS meal_count, 0 AS event_count, MAX(timestamp) AS last_ts
                FROM meals GROUP BY user_id
                UNION ALL
                SELECT user_id, 0 AS meal_count, COUNT(*) AS event_count, MAX(timestamp) AS last_ts
                FROM events GROUP BY user_id
                UNION ALL
                SELECT user_id, 0, 0, NULL FROM user_profiles
                UNION ALL
                SELECT user_id, 0, 0, NULL FROM user_categories
                UNION ALL
                SELECT user_id, 0, 0, NULL FROM event_types WHERE user_id IS NOT NULL
                UNION ALL
                SELECT user_id, 0, 0, NULL FROM goals
            ) AS combined
            GROUP BY user_id
            ORDER BY last_ts DESC NULLS LAST
        """)
        return [{
            'userId': row['user_id'],
            'mealCount': int(row['meal_count'] or 0),
            'eventCount': int(row['event_count'] or 0),
            'lastActivity': int(row['last_ts']) if row['last_ts'] else None
        } for row in cur.fetchall()]
    finally:
        conn.close()

def get_meals_in_range(user_id, start_ms, end_ms, limit=None):
    """
    Meals for a user within a half-open [start_ms, end_ms) window, newest first.
    Same record shape as get_user_meals.
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        query = """
            SELECT * FROM meals
            WHERE user_id = %s AND timestamp >= %s AND timestamp < %s
            ORDER BY timestamp DESC
        """
        params = [user_id, start_ms, end_ms]
        if limit:
            query += " LIMIT %s"
            params.append(limit)

        cur.execute(query, tuple(params))
        return [_meal_record(m) for m in cur.fetchall()]
    finally:
        conn.close()

def get_meal(meal_id, user_id):
    """Get a single meal scoped to its owner, or None."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM meals WHERE id = %s AND user_id = %s", (meal_id, user_id))
        row = cur.fetchone()
        return _meal_record(row) if row else None
    finally:
        conn.close()

def get_user_data_range(user_id):
    """Earliest and latest activity timestamps (ms) across meals and events."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT MIN(first_ts) AS first_ts, MAX(last_ts) AS last_ts
            FROM (
                SELECT MIN(timestamp) AS first_ts, MAX(timestamp) AS last_ts
                FROM meals WHERE user_id = %s
                UNION ALL
                SELECT MIN(timestamp) AS first_ts, MAX(timestamp) AS last_ts
                FROM events WHERE user_id = %s
            ) AS combined
        """, (user_id, user_id))
        row = cur.fetchone()
        return {
            'first': int(row['first_ts']) if row and row['first_ts'] else None,
            'last': int(row['last_ts']) if row and row['last_ts'] else None
        }
    finally:
        conn.close()

def create_user_category(user_id, name, icon):
    """Create a new user category."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        category_id = str(uuid.uuid4())
        
        cur.execute("""
            INSERT INTO user_categories (id, user_id, name, icon)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id, name) DO NOTHING
            RETURNING *
        """, (category_id, user_id, name, icon))
        
        result = cur.fetchone()
        conn.commit()
        
        if result:
            return {
                'id': result['id'],
                'userId': result['user_id'],
                'name': result['name'],
                'icon': result['icon']
            }
        return None  # Already exists
    finally:
        conn.close()

def get_user_categories(user_id):
    """Get all categories for a user."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT name, icon FROM user_categories
            WHERE user_id = %s AND is_active = true
            ORDER BY created_at ASC
        """, (user_id,))
        
        rows = cur.fetchall()
        return [{'name': row['name'], 'icon': row['icon']} for row in rows]
    finally:
        conn.close()

def update_user_category(user_id, category_name, new_name, new_icon):
    """Update a user category."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        
        # Check if new name already exists (if name changed)
        if new_name != category_name:
            cur.execute("SELECT id FROM user_categories WHERE user_id = %s AND name = %s", (user_id, new_name))
            if cur.fetchone():
                return False  # Name collision

        cur.execute("""
            UPDATE user_categories 
            SET name = %s, icon = %s
            WHERE user_id = %s AND name = %s
            RETURNING *
        """, (new_name, new_icon, user_id, category_name))
        
        result = cur.fetchone()
        
        # If renamed, we should probably update event_types and events that use this category string
        # BUT, that's a heavier operation. For now, let's assume the user handles the mismatch or we do it.
        # Let's do it for consistency.
        if result and new_name != category_name:
            cur.execute("UPDATE event_types SET category = %s WHERE user_id = %s AND category = %s", (new_name, user_id, category_name))
            cur.execute("UPDATE events SET category = %s WHERE user_id = %s AND category = %s", (new_name, user_id, category_name))

        conn.commit()
        return bool(result)
    finally:
        conn.close()

def delete_user_category(user_id, category_name):
    """Delete (soft delete) a user category."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE user_categories
            SET is_active = false
            WHERE user_id = %s AND name = %s
            RETURNING id
        """, (user_id, category_name))
        
        result = cur.fetchone()
        conn.commit()
        return bool(result)
    finally:
        conn.close()
