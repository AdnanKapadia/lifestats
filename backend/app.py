from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import requests
import os
import re
from dotenv import load_dotenv
import supabase_client

load_dotenv()

app = Flask(__name__, static_folder='../frontend', static_url_path='')
CORS(app)

# Remote read/write API (/api/agent/*), key-protected. Routes live in agent_api.py.
from agent_api import agent_api as agent_api_blueprint
app.register_blueprint(agent_api_blueprint)

# USDA API Configuration
# NOTE: these two are currently unused — nothing calls FoodData Central. All
# food lookup goes through FatSecret below. Kept because /api/debug reports
# USDA_KEY_SET.
USDA_API_KEY = os.getenv('USDA_API_KEY', 'DEMO_KEY')
USDA_BASE_URL = 'https://api.nal.usda.gov/fdc/v1'

# FatSecret is reached through a proxy on a host with a stable IP, because
# FatSecret IP-checks *method calls* and Vercel's outbound address varies per
# invocation. (Their OAuth docs claim the allowlist covers token requests
# instead. It is the other way round: a token mints fine from any IP, then
# foods.search fails with error 21. See fatsecret-proxy/README.md.)
#
# Default is the self-hosted proxy on the mac mini; source in fatsecret-proxy/.
# FATSECRET_PROXY_URL overrides it, which is how you point at a laptop or a
# replacement host without a deploy.
FATSECRET_BASE_URL = os.getenv(
    'FATSECRET_PROXY_URL',
    'https://fatsecret.adnankapadia.org',
).rstrip('/')

# The self-hosted proxy fails closed without this: no secret means every call
# comes back 403 and search degrades to locally cached foods.
FATSECRET_PROXY_SECRET = os.getenv('FATSECRET_PROXY_SECRET', '')


def _fatsecret_headers():
    """Shared-secret auth header for the proxy."""
    if FATSECRET_PROXY_SECRET:
        return {'X-Proxy-Secret': FATSECRET_PROXY_SECRET}
    return {}


@app.route('/')
def index():
    """Serve the frontend"""
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def static_files(path):
    """Serve static files"""
    return send_from_directory(app.static_folder, path)

def parse_fatsecret_food(description):
    """
    Parse nutrition info from FatSecret description string.
    Example: "Per 100g - Calories: 89kcal | Fat: 0.33g | Carbs: 22.84g | Protein: 1.09g"
    """
    nutrients = {
        'calories': 0,
        'protein': 0,
        'carbs': 0,
        'fat': 0
    }
    
    # Regex patterns
    cal_match = re.search(r'Calories:\s*([\d\.]+)\s*kcal', description)
    fat_match = re.search(r'Fat:\s*([\d\.]+)\s*g', description)
    carb_match = re.search(r'Carbs:\s*([\d\.]+)\s*g', description)
    prot_match = re.search(r'Protein:\s*([\d\.]+)\s*g', description)
    
    if cal_match:
        nutrients['calories'] = int(float(cal_match.group(1)))
    if fat_match:
        nutrients['fat'] = float(fat_match.group(1))
    if carb_match:
        nutrients['carbs'] = float(carb_match.group(1))
    if prot_match:
        nutrients['protein'] = float(prot_match.group(1))
        
    return nutrients

def parse_serving_size(serving_text):
    """
    Parse text like "101g", "1 medium", "1/2 cup" into size and unit.
    Returns (size_float, unit_string)
    """
    # Try Fraction first: "1/2 cup"
    fraction_match = re.match(r'(\d+)/(\d+)\s+(.*)', serving_text)
    if fraction_match:
        num, den, unit = fraction_match.groups()
        return float(num)/float(den), unit

    # Try standard number: "101g", "1.5 oz", "1 medium"
    # Matches starting number, optional space, then rest
    match = re.match(r'([\d\.]+)\s*(.*)', serving_text)
    if match:
        size_str, unit = match.groups()
        # If unit is empty (e.g. "100"), it might be just count
        if not unit: 
            unit = "amount"
        return float(size_str), unit
        
    # Fallback
    return 1.0, 'serving'

def normalize_food_data(food_id, food_name, brand_name, serving):
    """Convert FatSecret serving object into normalized frontend dictionary."""
    
    # 1. Try to parse from detailed serving_description first "1 bag", "1/2 cup"
    # This is usually the most accurate human-readable string
    serving_desc = serving.get('serving_description', '')
    parsed_size, parsed_unit = parse_serving_size(serving_desc)
    
    # Check if we got a generic fallback "serving" but the API has a better measurement unit
    # e.g. measurement_description="g", serving_description="1 serving (30g)" -> we might want "serving"
    # But if serving_description="1 bag", we definitely want "bag"
    
    # If parse_serving_size returned default "serving" unit, check for explicit measurement description
    if parsed_unit == 'serving':
        # See if API has a specific unit like "g" or "oz"
        api_unit = serving.get('measurement_description', 'serving')
        if api_unit != 'serving':
            # However, usually serving_description is better. 
            # If serving_description was "100g", parsed would be 100, "g".
            # If serving_description was "1 serving", parsed is 1, "serving".
            # If API explicitly says "g", it might be 100g.
            
            # Let's trust serving_description IF it has content.
            # If it's empty, use API fields.
            if not serving_desc:
                parsed_size = float(serving.get('number_of_units', 1.0))
                parsed_unit = api_unit
    
    return {
        'fdcId': food_id,
        'description': food_name,
        'brandName': brand_name or 'Generic',
        'servingSize': parsed_size,
        'servingUnit': parsed_unit,
        'preCalculated': True,
        'calories': int(float(serving.get('calories', 0))),
        'protein': float(serving.get('protein', 0)),
        'carbs': float(serving.get('carbohydrate', 0)),
        'fat': float(serving.get('fat', 0)),
        # Helper to get float or None
        'cholesterol': float(serving.get('cholesterol')) if serving.get('cholesterol') is not None else None,
        'sodium': float(serving.get('sodium')) if serving.get('sodium') is not None else None,
        'fiber': float(serving.get('fiber')) if serving.get('fiber') is not None else None,
        'sugar': float(serving.get('sugar')) if serving.get('sugar') is not None else None,
        'saturatedFat': float(serving.get('saturated_fat')) if serving.get('saturated_fat') is not None else None,
        'transFat': float(serving.get('trans_fat')) if serving.get('trans_fat') is not None else None,
        'polyunsaturatedFat': float(serving.get('polyunsaturated_fat')) if serving.get('polyunsaturated_fat') is not None else None,
        'monounsaturatedFat': float(serving.get('monounsaturated_fat')) if serving.get('monounsaturated_fat') is not None else None,
        'addedSugar': float(serving.get('added_sugars')) if serving.get('added_sugars') is not None else None,
        'vitaminD': float(serving.get('vitamin_d')) if serving.get('vitamin_d') is not None else None,
        'calcium': float(serving.get('calcium')) if serving.get('calcium') is not None else None,
        'iron': float(serving.get('iron')) if serving.get('iron') is not None else None,
        'potassium': float(serving.get('potassium')) if serving.get('potassium') is not None else None,
        'vitaminC': float(serving.get('vitamin_c')) if serving.get('vitamin_c') is not None else None
    }


# FatSecret serving fields that hold an amount of a nutrient, so scale with size.
_FS_NUTRIENT_KEYS = (
    'calories', 'carbohydrate', 'protein', 'fat', 'saturated_fat',
    'polyunsaturated_fat', 'monounsaturated_fat', 'trans_fat', 'cholesterol',
    'sodium', 'potassium', 'fiber', 'sugar', 'added_sugars', 'vitamin_d',
    'vitamin_a', 'vitamin_c', 'calcium', 'iron',
)


def build_servings(food_id, food_name, brand_name, raw_servings):
    """Every serving FatSecret offers for a food, normalized, plus "100 g".

    FatSecret returns servings as a list, or as a bare dict when there is only
    one. Most generic foods include a "100 g" serving, but many don't, and the
    search summary is often "Per 100g", so if a serving has a gram (or ml)
    weight we add a scaled 100 g/ml option. That keeps the unit shown in the
    search list available in the picker.
    """
    if isinstance(raw_servings, dict):
        raw_servings = [raw_servings]
    raw_servings = [s for s in (raw_servings or []) if isinstance(s, dict)]

    servings = [normalize_food_data(food_id, food_name, brand_name, s) for s in raw_servings]

    def has(size, unit):
        return any(abs(float(s['servingSize']) - size) < 1e-6
                   and str(s['servingUnit']).strip().lower() == unit for s in servings)

    for metric in ('g', 'ml'):
        if has(100.0, metric):
            continue
        base = None
        for s in raw_servings:
            try:
                amount = float(s.get('metric_serving_amount') or 0)
            except (TypeError, ValueError):
                continue
            if str(s.get('metric_serving_unit', '')).strip().lower() == metric and amount > 0:
                base = (s, amount)
                break
        if not base:
            continue
        s, amount = base
        factor = 100.0 / amount
        scaled = {'serving_description': f'100 {metric}'}
        for key in _FS_NUTRIENT_KEYS:
            try:
                if s.get(key) is not None:
                    scaled[key] = float(s[key]) * factor
            except (TypeError, ValueError):
                pass
        servings.append(normalize_food_data(food_id, food_name, brand_name, scaled))

    return servings


@app.route('/api/food-search-index', methods=['GET'])
def food_search_index():
    """Everything the client needs to search the user's own foods offline.

    The frontend keeps this in memory (and localStorage) and filters it on
    every keystroke, so custom foods and recently logged foods appear with no
    network round trip; only FatSecret goes over the network. It refreshes on
    load, when the app returns to the foreground, periodically, and after any
    change to meals or custom foods.
    """
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400

    from supabase_client import list_custom_foods
    from db import get_food_index_recents

    try:
        custom_foods = list_custom_foods(user_id)
        for f in custom_foods:
            f['preCalculated'] = True
            f['source'] = f'custom_{user_id}'
        recent_foods = get_food_index_recents(user_id)
    except Exception as e:
        print(f"Error building food search index: {e!r}")
        return jsonify({'error': 'Failed to build search index'}), 500

    # Drop null nutrients: the client treats missing as null, and this payload
    # is stored in localStorage, so it is worth keeping small.
    def compact(foods):
        return [{k: v for k, v in f.items() if v is not None} for f in foods]

    return jsonify({'customFoods': compact(custom_foods), 'recentFoods': compact(recent_foods)})


@app.route('/api/search-food', methods=['GET'])
def search_food():
    """Search the user's foods and FatSecret.

    scope=remote returns FatSecret results only (the app searches custom and
    recent foods on the device). Without it, results are the merged list the
    remote API / skill expects: custom foods, recent log matches, cached foods,
    then FatSecret.
    """
    # 'query' is accepted too: the skill and README document ?query=.
    query = request.args.get('q') or request.args.get('query') or ''

    if not query or len(query) < 2:
        return jsonify({'foods': []})

    if request.args.get('scope') == 'remote':
        return _search_fatsecret_only(query)

    # Check Cache
    normalized_query = query.lower().strip()

    user_id = request.args.get('userId')

    # 0. The user's own custom foods/meals. These always reflect the food's
    # current definition, so they come ahead of the frozen copies in the log.
    from supabase_client import search_custom_foods, search_food_in_db
    custom_results = search_custom_foods(user_id, normalized_query) if user_id else []
    custom_ids = {f['fdcId'] for f in custom_results}
    custom_names = {f['description'].strip().lower() for f in custom_results}

    # 0b. Search Local DB (food_cache) for other cached items
    local_results = [f for f in search_food_in_db(normalized_query) if f['fdcId'] not in custom_ids]

    # 0c. Search the user's own recent food log (most recent match wins per name, capped at 3)
    recent_matches = []
    if user_id:
        from db import get_recent_meal_matches
        recent_matches = get_recent_meal_matches(user_id, normalized_query, limit=3)
    # A logged meal is a snapshot taken at log time; don't let it shadow the
    # custom food it came from, or edits to that food look like they were lost.
    recent_matches = [f for f in recent_matches
                      if f['description'].strip().lower() not in custom_names]
    recent_names = {f['description'].strip().lower() for f in recent_matches}

    def prepend_recent(other_foods):
        # Custom foods first, then recent log matches, then everything else
        # with duplicate names/ids removed
        deduped = [f for f in other_foods
                   if f.get('description', '').strip().lower() not in recent_names
                   and f.get('description', '').strip().lower() not in custom_names
                   and f.get('fdcId') not in custom_ids]
        return custom_results + recent_matches + deduped

    local_only = request.args.get('local_only', 'false').lower() == 'true'

    def merged(api_foods):
        local_ids = {f['fdcId'] for f in local_results}
        return prepend_recent(local_results + [f for f in api_foods if f.get('fdcId') not in local_ids])

    if local_only:
        # Instant pass from app builds that predate the on-device index: what
        # we have locally plus any cached FatSecret results, no upstream call.
        cached_data = supabase_client.get_cached_results(normalized_query)
        return jsonify({'foods': merged(cached_data.get('foods', []) if cached_data else [])})

    api_foods, error = fetch_fatsecret_foods(query)
    if error:
        # Serve what we have locally rather than a 500, and flag it so the UI
        # can say the lookup service is down rather than "no such food".
        return jsonify({'foods': prepend_recent(local_results), 'degraded': True})
    return jsonify({'foods': merged(api_foods)})


def fetch_fatsecret_foods(query):
    """FatSecret search results for query, via search_cache when possible.

    Returns (foods, error). error is None on success (foods may legitimately
    be empty) or a short reason string when FatSecret could not be reached.
    """
    normalized_query = query.lower().strip()

    cached_data = supabase_client.get_cached_results(normalized_query)
    if cached_data:
        print(f"Cache hit for: {normalized_query}")
        return cached_data.get('foods', []), None

    try:
        print(f"Cache miss for: {normalized_query}. Calling FatSecret API...")
        response = requests.get(
            f'{FATSECRET_BASE_URL}/search',
            params={'query': query},
            headers=_fatsecret_headers(),
            timeout=5
        )

        if response.status_code != 200:
            print(f"FatSecret API Error: {response.status_code} - {response.text}")
            return [], f'http {response.status_code}'

        data = response.json()

        # FatSecret reports failures as {"error": {...}} inside an HTTP 200, so
        # the status check above is not enough. Without this, a rejected call
        # (e.g. error 21, the proxy host's IP off the allowlist) parses to zero
        # foods and gets cached as an empty result for this query forever.
        if isinstance(data, dict) and 'error' in data:
            print(f"FatSecret API Error body: {data['error']}")
            return [], f"upstream error {data['error']}"

        fs_foods = (data.get('foods') or {}).get('food', [])
        # Handle case where single result is a dict, not list
        if isinstance(fs_foods, dict):
            fs_foods = [fs_foods]

        # Foods already fetched in detail are in food_cache; one batched lookup
        # instead of one round trip per result.
        cached_foods = supabase_client.get_cached_foods(
            [f.get('food_id') for f in fs_foods])

        foods = []
        for food in fs_foods:
            food_id = food.get('food_id')
            cached_food = cached_foods.get(str(food_id)) if food_id else None
            if cached_food:
                # The servings list is fetched again on select; keep the
                # cached search payload small.
                cached_food = {k: v for k, v in cached_food.items() if k != 'servings'}
                foods.append(cached_food)
                continue

            # Not cached: parse the summary line ("Per 100g - Calories: ...").
            # Selecting the food fetches full details; the app then defaults
            # to the serving matching this row, so the numbers agree.
            description = food.get('food_description', '')
            nutrients = parse_fatsecret_food(description)
            serving_text = description.split(' - ')[0].replace('Per ', '')
            parsed_size, parsed_unit = parse_serving_size(serving_text)

            foods.append({
                'fdcId': food_id,
                'description': food.get('food_name', ''),
                'brandName': food.get('brand_name') or 'Generic',
                'servingSize': parsed_size,
                'servingUnit': parsed_unit,
                'preCalculated': True,
                'calories': nutrients.get('calories', 0),
                'protein': nutrients.get('protein', 0),
                'carbs': nutrients.get('carbs', 0),
                'fat': nutrients.get('fat', 0),
                'cholesterol': None,
                'sodium': None,
                'fiber': None,
                'sugar': None,
                'saturatedFat': None,
                'transFat': None,
                'polyunsaturatedFat': None,
                'monounsaturatedFat': None,
                'addedSugar': None,
                'vitaminD': None,
                'calcium': None,
                'iron': None,
                'potassium': None,
                'vitaminC': None
            })

        # Never cache an empty list: a genuine no-results query is cheap to
        # repeat, whereas caching the empty result of a silently failed call
        # would hide that food from search permanently.
        if foods:
            supabase_client.cache_results(normalized_query, {'foods': foods})

        return foods, None

    except requests.RequestException as e:
        # Connection refused, DNS failure, or the 5s timeout above — the usual
        # shape of "the proxy host is down or unreachable".
        print(f"FatSecret request failed: {e}")
        return [], f'request failed: {e}'

    except Exception as e:
        # A parsing or caching bug rather than an outage. Log it as distinct
        # from the above so a real bug isn't mistaken for the proxy being down.
        print(f"Unexpected error fetching FatSecret results: {e!r}")
        return [], f'unexpected error: {e!r}'


def _search_fatsecret_only(query):
    """scope=remote: FatSecret results only, for the app's on-device search.

    When FatSecret is down, previously cached (non-custom) foods matching the
    query are returned with degraded=True so logging keeps working through an
    outage and the UI can say FatSecret is unavailable.
    """
    foods, error = fetch_fatsecret_foods(query)
    if error:
        from supabase_client import search_food_in_db
        print(f"FatSecret unavailable ({error}); serving cached foods only")
        return jsonify({'foods': search_food_in_db(query.lower().strip(), limit=10),
                        'degraded': True})
    return jsonify({'foods': foods})


def _fetch_fatsecret_details(food_id):
    """food.get via the proxy, normalized: (food dict with servings, None) or (None, error)."""
    try:
        response = requests.get(
            f'{FATSECRET_BASE_URL}/food',
            params={'food_id': food_id},
            headers=_fatsecret_headers(),
            timeout=5
        )
        if response.status_code != 200:
            return None, f'http {response.status_code}'
        data = response.json()
        if isinstance(data, dict) and 'error' in data:
            return None, f"upstream error {data['error']}"

        food = data.get('food') or {}
        food_name = food.get('food_name', '')
        brand_name = food.get('brand_name')
        servings = build_servings(food_id, food_name, brand_name,
                                  (food.get('servings') or {}).get('serving'))
        if not servings:
            return None, 'no serving data'

        # Top-level fields stay the first serving, as before, for any caller
        # that ignores 'servings'.
        normalized = dict(servings[0])
        normalized['servings'] = servings
        return normalized, None
    except requests.RequestException as e:
        return None, f'request failed: {e}'


@app.route('/api/get-food-details', methods=['GET'])
def get_food_details():
    """Fetch detailed food data on demand, including every available serving."""
    food_id = request.args.get('food_id')
    if not food_id:
        return jsonify({'error': 'food_id required'}), 400

    try:
        from supabase_client import get_cached_food, cache_food

        cached_food = get_cached_food(food_id)
        # Custom foods have exactly one serving, their own. FatSecret rows
        # cached before servings were stored are refetched once to upgrade them.
        is_custom = str(food_id).startswith('custom_') or \
            str((cached_food or {}).get('source') or '').startswith('custom')
        if cached_food and (cached_food.get('servings') or is_custom):
            return jsonify(cached_food)
        if is_custom:
            return jsonify({'error': 'Food not found'}), 404

        normalized_food, error = _fetch_fatsecret_details(food_id)
        if error:
            print(f"Failed to fetch details for {food_id}: {error}")
            if cached_food:
                return jsonify(cached_food)  # single serving, but better than nothing
            return jsonify({'error': 'Failed to fetch details'}), 502

        cache_food(food_id, normalized_food, source='fatsecret')
        return jsonify(normalized_food)

    except Exception as e:
        print(f"Error fetching details for {food_id}: {e!r}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/add-custom-food', methods=['POST'])
def add_custom_food_route():
    """Create a new custom food."""
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
        
    # Basic Validation
    required_fields = ['foodName', 'servingSize', 'servingUnit', 'calories']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Missing required field: {field}'}), 400
            
    try:
        from supabase_client import add_custom_food
        
        result = add_custom_food(data)
        if result:
            return jsonify(result)
        else:
            return jsonify({'error': 'Failed to save custom food'}), 500
            
    except Exception as e:
        print(f"Error adding custom food: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/custom-foods', methods=['GET'])
def list_custom_foods_route():
    """List the current user's custom foods/meals."""
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400

    try:
        from supabase_client import list_custom_foods
        return jsonify(list_custom_foods(user_id))
    except Exception as e:
        print(f"Error listing custom foods: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/custom-foods/<food_id>', methods=['PUT'])
def update_custom_food_route(food_id):
    """Update a custom food/meal owned by the current user."""
    data = request.json
    if not data or 'userId' not in data:
        return jsonify({'error': 'userId required'}), 400

    required_fields = ['foodName', 'servingSize', 'servingUnit', 'calories']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'Missing required field: {field}'}), 400

    try:
        from supabase_client import update_custom_food
        result = update_custom_food(food_id, data['userId'], data)
        if result:
            return jsonify(result)
        else:
            return jsonify({'error': 'Custom food not found'}), 404
    except Exception as e:
        print(f"Error updating custom food: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/custom-foods/<food_id>', methods=['DELETE'])
def delete_custom_food_route(food_id):
    """Delete a custom food/meal owned by the current user."""
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400

    try:
        from supabase_client import delete_custom_food
        deleted = delete_custom_food(food_id, user_id)
        if deleted:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Custom food not found'}), 404
    except Exception as e:
        print(f"Error deleting custom food: {e}")
        return jsonify({'error': str(e)}), 500

from db import init_db, get_user_meals, add_meal, delete_meal, update_meal, get_db_connection
# Initialize DB on startup (safely fails if no URL)
init_db()

@app.route('/api/meals', methods=['GET'])
def get_meals_route():
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        meals = get_user_meals(user_id)
        return jsonify(meals)
    except Exception as e:
        print(f"DB Error: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/meals', methods=['POST'])
def save_meal_route():
    data = request.json
    if not data or 'userId' not in data:
        return jsonify({'error': 'Invalid data'}), 400
        
    try:
        saved_meal = add_meal(data)
        return jsonify(saved_meal)
    except Exception as e:
        print(f"DB Error: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/meals/<meal_id>', methods=['DELETE'])
def delete_meal_route(meal_id):
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
        
    try:
        success = delete_meal(meal_id, user_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Meal not found or unauthorized'}), 404
    except Exception as e:
        print(f"DB Error: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/meals/<meal_id>', methods=['PUT'])
def update_meal_route(meal_id):
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    data = request.json
    if not data:
        return jsonify({'error': 'No update data provided'}), 400
        
    try:
        success = update_meal(meal_id, user_id, data)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Meal not found or unauthorized'}), 404
    except Exception as e:
        print(f"DB Error: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint with DB diagnostics"""
    db_status = "unknown"
    db_error = None
    
    # Check Env Vars
    postgres_url = os.getenv('POSTGRES_URL')
    env_vars = {
        'POSTGRES_URL_SET': bool(postgres_url),
        'USDA_KEY_SET': USDA_API_KEY != 'DEMO_KEY'
    }

    # Check DB Connection
    try:
        conn = get_db_connection()
        # Simple query to ensure table exists
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM meals")
        count = cur.fetchone()['count']
        cur.close()
        conn.close()
        db_status = "connected"
        db_details = f"Table 'meals' exists with {count} rows"
    except Exception as e:
        db_status = "error"
        db_error = str(e)
        db_details = "Connection failed"

    return jsonify({
        'status': 'ok',
        'database': {
            'status': db_status,
            'error': db_error,
            'details': db_details
        },
        'environment': env_vars
    })


# ============================================================================
# INTEGRATION API ROUTES
# ============================================================================

@app.route('/api/integrations/ios-health', methods=['POST'])
def ios_health_webhook():
    """
    Webhook for iOS Shortcuts to push daily steps.
    Upserts a 'steps' event for the given date.
    Body: { "steps": 1234, "date": "2023-10-27", "userId": "..." }
    """

    try:
        data = request.get_json(force=True)
    except Exception:
        # Try form data or arguments if JSON fails
        data = request.form.to_dict() if request.form else request.args.to_dict()
    
    if not data:
         # Debug: Return what we actually got
         raw_body = request.data.decode('utf-8', errors='ignore')
         return jsonify({
             'error': 'No data received', 
             'details': 'Request body was empty or not JSON',
             'raw_body_received': raw_body
         }), 400

    required = ['userId', 'steps', 'date']
    missing = [k for k in required if k not in data]
    
    if missing:
        return jsonify({
            'error': 'Missing fields', 
            'missing': missing,
            'received_keys': list(data.keys()),
            'received_data': data
        }), 400
        
    try:
        from db import upsert_daily_event
        
        user_id = data['userId']
        date_str = data['date'] # YYYY-MM-DD
        steps = int(data['steps'])
        
        event_data = {
            'count': steps
        }
        
        # Optional: Add distance if provided
        if 'distance' in data:
            event_data['distance'] = float(data['distance'])
            
        result = upsert_daily_event(
            user_id=user_id,
            event_type_id='steps',
            date_str=date_str, 
            data=event_data,
            category='Fitness'
        )
        
        return jsonify(result)
        
    except Exception as e:
        print(f"Error processing iOS health webhook: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# EVENT TYPE API ROUTES
# ============================================================================

@app.route('/api/event-types', methods=['GET'])
def get_event_types_route():
    """Get all event types (system + user-defined)."""
    user_id = request.args.get('userId')
    category = request.args.get('category')
    
    try:
        from db import get_event_types
        event_types = get_event_types(user_id=user_id, category=category)
        return jsonify(event_types)
    except Exception as e:
        print(f"Error fetching event types: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/event-types/<event_type_id>', methods=['GET'])
def get_event_type_route(event_type_id):
    """Get a specific event type."""
    try:
        from db import get_event_type
        event_type = get_event_type(event_type_id)
        if event_type:
            return jsonify(event_type)
        else:
            return jsonify({'error': 'Event type not found'}), 404
    except Exception as e:
        print(f"Error fetching event type: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/event-types', methods=['POST'])
def create_event_type_route():
    """Create a custom event type."""
    data = request.json
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    if not data or 'name' not in data or 'fieldSchema' not in data:
        return jsonify({'error': 'name and fieldSchema required'}), 400
    
    try:
        from db import create_event_type
        event_type = create_event_type(user_id, data)
        return jsonify(event_type), 201
    except Exception as e:
        print(f"Error creating event type: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/event-types/<event_type_id>', methods=['PUT'])
def update_event_type_route(event_type_id):
    """Update a custom event type."""
    user_id = request.args.get('userId')
    data = request.json
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    if not data:
        return jsonify({'error': 'No update data provided'}), 400
    
    try:
        from db import update_event_type
        success = update_event_type(event_type_id, user_id, data)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Event type not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error updating event type: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/event-types/<event_type_id>', methods=['DELETE'])
def delete_event_type_route(event_type_id):
    """Delete (soft delete) a custom event type."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import delete_event_type
        success = delete_event_type(event_type_id, user_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Event type not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error deleting event type: {e}")
        return jsonify({'error': 'Database error'}), 500

# ============================================================================
# CATEGORY API ROUTES
# ============================================================================

@app.route('/api/categories', methods=['GET'])
def get_categories_route():
    """Get all user categories."""
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_user_categories
        categories = get_user_categories(user_id)
        return jsonify(categories)
    except Exception as e:
        print(f"Error fetching categories: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/categories', methods=['POST'])
def create_category_route():
    """Create a new user category."""
    user_id = request.args.get('userId')
    data = request.json
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    if not data or 'name' not in data:
        return jsonify({'error': 'name required'}), 400

    try:
        from db import create_user_category
        icon = data.get('icon', '🏷️')
        category = create_user_category(user_id, data['name'], icon)
        
        if category:
            return jsonify(category), 201
        else:
            return jsonify({'error': 'Category already exists'}), 409
    except Exception as e:
        print(f"Error creating category: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/categories/<category_name>', methods=['PUT'])
def update_category_route(category_name):
    """Update a user category."""
    user_id = request.args.get('userId')
    data = request.json
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    if not data or 'name' not in data:
        return jsonify({'error': 'name required'}), 400

    try:
        from db import update_user_category
        icon = data.get('icon', '🏷️')
        success = update_user_category(user_id, category_name, data['name'], icon)
        
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Category not found or name collision'}), 404
    except Exception as e:
        print(f"Error updating category: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/categories/<category_name>', methods=['DELETE'])
def delete_category_route(category_name):
    """Delete a user category."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400

    try:
        from db import delete_user_category
        success = delete_user_category(user_id, category_name)
        
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Category not found'}), 404
    except Exception as e:
        print(f"Error deleting category: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/event-types/<event_type_id>/favorite', methods=['POST'])
def toggle_event_type_favorite_route(event_type_id):
    """Toggle favorite status for an event type."""
    user_id = request.args.get('userId')
    data = request.json
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    if not data or 'isFavorite' not in data:
        return jsonify({'error': 'isFavorite boolean required'}), 400
        
    try:
        from db import toggle_event_type_favorite
        success = toggle_event_type_favorite(user_id, event_type_id, data['isFavorite'])
        return jsonify({'success': success})
    except Exception as e:
        print(f"Error toggling favorite: {e}")
        return jsonify({'error': 'Database error'}), 500


# ============================================================================
# EVENT API ROUTES
# ============================================================================

@app.route('/api/events', methods=['POST'])
def log_event_route():
    """Log a new event."""
    data = request.json
    
    if not data or 'userId' not in data or 'eventTypeId' not in data:
        return jsonify({'error': 'userId and eventTypeId required'}), 400
    
    try:
        from db import log_event
        event = log_event(data)
        return jsonify(event), 201
    except Exception as e:
        print(f"Error logging event: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/events', methods=['GET'])
def get_events_route():
    """Get events with optional filtering."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    # Build filters from query params
    filters = {}
    if request.args.get('category'):
        filters['category'] = request.args.get('category')
    if request.args.get('eventTypeId'):
        filters['eventTypeId'] = request.args.get('eventTypeId')
    if request.args.get('startDate'):
        filters['startDate'] = int(request.args.get('startDate'))
    if request.args.get('endDate'):
        filters['endDate'] = int(request.args.get('endDate'))
    if request.args.get('limit'):
        filters['limit'] = int(request.args.get('limit'))
    
    try:
        from db import get_events
        events = get_events(user_id, filters if filters else None)
        return jsonify(events)
    except Exception as e:
        print(f"Error fetching events: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/events/<event_id>', methods=['GET'])
def get_event_route(event_id):
    """Get a specific event."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_event
        event = get_event(event_id, user_id)
        if event:
            return jsonify(event)
        else:
            return jsonify({'error': 'Event not found'}), 404
    except Exception as e:
        print(f"Error fetching event: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/events/<event_id>', methods=['PUT'])
def update_event_route(event_id):
    """Update an event."""
    user_id = request.args.get('userId')
    data = request.json
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    if not data:
        return jsonify({'error': 'No update data provided'}), 400
    
    try:
        from db import update_event
        success = update_event(event_id, user_id, data)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Event not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error updating event: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/events/<event_id>', methods=['DELETE'])
def delete_event_route(event_id):
    """Delete an event."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import delete_event
        success = delete_event(event_id, user_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Event not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error deleting event: {e}")
        return jsonify({'error': 'Database error'}), 500



# ============================================================================
# GOALS API ROUTES
# ============================================================================

@app.route('/api/goals', methods=['POST'])
def set_goal_route():
    """Set or update a goal."""
    data = request.json
    
    if not data or 'userId' not in data or 'eventTypeId' not in data or 'targetValue' not in data:
        return jsonify({'error': 'userId, eventTypeId and targetValue required'}), 400
    
    try:
        from db import set_goal
        result = set_goal(
            data['userId'],
            data['eventTypeId'],
            float(data['targetValue']),
            data.get('period', 'daily')
        )
        return jsonify(result), 200
    except Exception as e:
        print(f"Error setting goal: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/goals', methods=['GET'])
def get_goals_route():
    """Get all goals for a user."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_user_goals
        goals = get_user_goals(user_id)
        return jsonify(goals)
    except Exception as e:
        print(f"Error fetching goals: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/goals/<goal_id>', methods=['DELETE'])
def delete_goal_route(goal_id):
    """Delete a goal."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import delete_goal
        success = delete_goal(goal_id, user_id)
        if success:
            return jsonify({'success': True})
        else:
            return jsonify({'error': 'Goal not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error deleting goal: {e}")
        return jsonify({'error': 'Database error'}), 500


# ============================================================================
# STATS API ROUTES
# ============================================================================

@app.route('/api/stats/summary', methods=['GET'])
def get_stats_summary_route():
    """Get overall stats summary across all categories."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')
    
    try:
        from db import get_stats_summary
        stats = get_stats_summary(
            user_id,
            int(start_date) if start_date else None,
            int(end_date) if end_date else None
        )
        return jsonify(stats)
    except Exception as e:
        print(f"Error fetching stats summary: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/stats/category/<category>', methods=['GET'])
def get_category_stats_route(category):
    """Get detailed stats for a specific category."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')
    
    try:
        from db import get_category_stats
        stats = get_category_stats(
            user_id,
            category,
            int(start_date) if start_date else None,
            int(end_date) if end_date else None
        )
        return jsonify(stats)
    except Exception as e:
        print(f"Error fetching category stats: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/stats/event-type/<event_type_id>', methods=['GET'])
def get_event_type_stats_route(event_type_id):
    """Get detailed stats for a specific event type."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')
    
    try:
        from db import get_event_type_stats
        stats = get_event_type_stats(
            user_id,
            event_type_id,
            int(start_date) if start_date else None,
            int(end_date) if end_date else None
        )
        return jsonify(stats)
    except Exception as e:
        print(f"Error fetching event type stats: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/stats/today', methods=['GET'])
def get_todays_stats_route():
    """Get aggregated stats for today."""
    user_id = request.args.get('userId')
    start_of_day = request.args.get('startOfDay')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_todays_stats
        # Parse startOfDay if provided
        start_timestamp = int(start_of_day) if start_of_day else None
        stats = get_todays_stats(user_id, start_timestamp)
        return jsonify(stats)
    except Exception as e:
        print(f"Error fetching today's stats: {e}")
        return jsonify({'error': 'Database error'}), 500


# ============================================================================
# CHART DATA API ROUTES
# ============================================================================

@app.route('/api/chart-data', methods=['GET'])
def get_chart_data_route():
    """
    Get chart data for multiple event types, aggregated by day.
    
    Query params:
        userId: Required
        eventTypeIds: Comma-separated list of event type IDs
        startDate: Start timestamp in milliseconds
        endDate: End timestamp in milliseconds
        aggregations: Optional JSON object of {eventTypeId: aggregationType} overrides
    """
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    event_type_ids_str = request.args.get('eventTypeIds', '')
    if not event_type_ids_str:
        return jsonify({'error': 'eventTypeIds required'}), 400
    
    event_type_ids = [et_id.strip() for et_id in event_type_ids_str.split(',') if et_id.strip()]
    
    if not event_type_ids:
        return jsonify({'error': 'At least one eventTypeId required'}), 400
    
    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')
    
    if not start_date or not end_date:
        return jsonify({'error': 'startDate and endDate required'}), 400
    
    try:
        start_date_int = int(start_date)
        end_date_int = int(end_date)
    except ValueError:
        return jsonify({'error': 'startDate and endDate must be integers (milliseconds)'}), 400
    
    # Parse optional aggregation overrides
    aggregation_overrides = {}
    aggregations_str = request.args.get('aggregations')
    if aggregations_str:
        try:
            import json
            aggregation_overrides = json.loads(aggregations_str)
        except json.JSONDecodeError:
            return jsonify({'error': 'aggregations must be valid JSON object'}), 400
    
    # Parse optional field overrides (which field to extract per event type)
    field_overrides = {}
    fields_str = request.args.get('fields')
    if fields_str:
        try:
            import json
            field_overrides = json.loads(fields_str)
        except json.JSONDecodeError:
            return jsonify({'error': 'fields must be valid JSON object'}), 400
    
    # Granularity
    granularity = request.args.get('granularity', 'day')
    if granularity not in ['day', 'hour']:
        return jsonify({'error': "granularity must be 'day' or 'hour'"}), 400
    
    # Timezone Offset (minutes)
    try:
        timezone_offset = int(request.args.get('timezoneOffset', 0))
    except ValueError:
        timezone_offset = 0

    try:
        from db import get_chart_data
        chart_data = get_chart_data(
            user_id,
            event_type_ids,
            start_date_int,
            end_date_int,
            aggregation_overrides,
            field_overrides,
            granularity,
            timezone_offset
        )
        return jsonify(chart_data)
    except Exception as e:
        print(f"Error fetching chart data: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': 'Database error'}), 500


@app.route('/api/maintenance-calories', methods=['GET'])
def get_maintenance_calories_route():
    """
    Estimate true maintenance calories from logged weight + calorie data over a date range.

    Query params:
        userId: Required
        startDate: Start timestamp in milliseconds
        endDate: End timestamp in milliseconds
        timezoneOffset: Optional minutes offset from UTC (JS getTimezoneOffset() convention)
    """
    user_id = request.args.get('userId')
    if not user_id:
        return jsonify({'error': 'userId required'}), 400

    start_date = request.args.get('startDate')
    end_date = request.args.get('endDate')
    if not start_date or not end_date:
        return jsonify({'error': 'startDate and endDate required'}), 400

    try:
        start_date_int = int(start_date)
        end_date_int = int(end_date)
        timezone_offset = int(request.args.get('timezoneOffset', 0))
    except ValueError:
        return jsonify({'error': 'startDate, endDate, timezoneOffset must be integers'}), 400

    try:
        from db import get_maintenance_calories
        result = get_maintenance_calories(user_id, start_date_int, end_date_int, timezone_offset)
        return jsonify(result)
    except Exception as e:
        print(f"Error computing maintenance calories: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': 'Database error'}), 500


# ============================================================================
# USER PROFILE API ROUTES
# ============================================================================

@app.route('/api/profile', methods=['GET'])
def get_profile_route():
    """Get user profile."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_user_profile
        profile = get_user_profile(user_id)
        if profile:
            return jsonify(profile)
        else:
            return jsonify(None)  # No profile exists yet
    except Exception as e:
        print(f"Error fetching profile: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/profile', methods=['POST'])
def save_profile_route():
    """Create or update user profile."""
    data = request.json
    
    if not data or 'userId' not in data:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import create_or_update_user_profile
        profile = create_or_update_user_profile(data['userId'], data)
        return jsonify(profile)
    except Exception as e:
        print(f"Error saving profile: {e}")
        return jsonify({'error': 'Database error'}), 500

@app.route('/api/profile/weight', methods=['GET'])
def get_latest_weight_route():
    """Get latest body weight from events."""
    user_id = request.args.get('userId')
    
    if not user_id:
        return jsonify({'error': 'userId required'}), 400
    
    try:
        from db import get_latest_body_weight
        weight = get_latest_body_weight(user_id)
        if weight:
            return jsonify(weight)
        else:
            return jsonify(None)  # No weight recorded yet
    except Exception as e:
        print(f"Error fetching latest weight: {e}")
        return jsonify({'error': 'Database error'}), 500


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    app.run(debug=True, host='0.0.0.0', port=port)
