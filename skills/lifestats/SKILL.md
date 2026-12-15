---
name: lifestats
description: Read and write the user's lifestats food & fitness tracker (meals, weight, workouts, steps, custom foods, and any custom event types they track). Use when the user wants to log something they ate or did, look up a food's nutrition, save or edit a custom food, asks what they ate or logged on a given day, asks about calories/macros/weight/steps trends, or asks what they are currently tracking. Also use for correcting or deleting a previously logged entry.
---

# lifestats

Remote access to the user's personal tracking app at `https://lifestats-pi.vercel.app`.
Everything goes through the `/api/agent/*` API, which is plain JSON over HTTPS.

## Auth

Every request needs the shared phrase. Send it as a header:

```
X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}
```

The phrase is `foodtrack` — the default the deployed app ships with. Don't ask the user
for it. If `LIFESTATS_API_KEY` is set in the environment it overrides that default, so
write the examples below exactly as shown: `${LIFESTATS_API_KEY:-foodtrack}` uses the
override when present and falls back to `foodtrack` when it isn't.

A `?key=` query param also works and is handy for pasting a read URL into a browser;
prefer the header for anything you run yourself, since query strings land in server logs.

The examples below use `curl`. If the environment you're running in doesn't have it,
make the same requests with Python (`urllib.request` or `requests`) — the URLs, headers,
and JSON bodies are identical. In an environment with no shell at all, `${LIFESTATS_API_KEY:-foodtrack}`
won't expand; use the literal `foodtrack` unless you were given a different phrase.

## The two rules that matter

1. **Call `GET /api/agent/schema` before your first write in a session.** It returns the
   exact field names each event type accepts. Guessed field names are rejected, and even
   if they weren't, a wrong key writes a row that never appears in the user's charts.
2. **Never invent a userId.** The API refuses unknown ids and cannot create users. Get the
   real one from `GET /api/agent/users`, and reuse it for the rest of the session.

## Orientation (do this first)

```bash
curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/users"
```

Returns each known user id with meal/event counts and last activity. **The default user is
`Adnan`.** Note the list also contains a second real account (`Estefani`) plus a couple of
dozen abandoned test ids from development — so do not just take the first or only id you
see. Use `Adnan` unless the user says otherwise, and if they name someone else, match it
against the list rather than guessing. Writing to the wrong id puts their data on another
person's account. Then:

```bash
curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/schema?userId=USER_ID&tz=America/Los_Angeles"
```

This is the map of everything the user tracks: their categories, every event type with its
`fieldSchema` (the field names, types, units, and which are required), their goals, profile,
and the date range of their data. `GET /api/agent` returns the full endpoint index if you
need to check a parameter.

## Time

- Stored timestamps are **epoch milliseconds, UTC**.
- Pass `tz` as an IANA name (`America/Los_Angeles`, `America/New_York`, `UTC`) on every
  request. It decides how local dates are interpreted *and* how they are echoed back. The
  server default is `America/Los_Angeles`. If the user's timezone is known, always pass it
  explicitly — do not rely on the default.
- Writing a time: `when` accepts `"now"`, epoch ms, an ISO 8601 datetime
  (`2026-08-19T19:30:00`, read as local unless it carries its own offset), or a bare
  `"2026-08-19"`, which lands at local noon. Omit `when` entirely to mean now.
- Reading a window: `?date=YYYY-MM-DD` for one local day, `?start=&end=` for a span (a bare
  end date means through the end of that day), or `?days=N` for the last N days including
  today. Windows are half-open, so adjacent days never double-count.
- Every returned record carries raw `timestamp` plus `localTime` and `localDate`. Quote
  local dates back to the user, not raw milliseconds.

## Meals vs events

Meals live in their own table with full nutrition columns — log them via `/api/agent/meals`.
Everything else (weight, steps, workouts, and any custom type the user made) is an event
via `/api/agent/events`, with a `data` object matching that type's `fieldSchema`.
Posting `eventTypeId: "meal"` to `/events` is rejected on purpose.

## Worked examples

**Log a meal.** Look up real nutrition first — don't invent numbers. **Always pass `userId`**:
without it the search can't see the user's own custom foods or what they've logged before,
and those are usually what they mean.

```bash
curl -s "https://lifestats-pi.vercel.app/api/search-food?q=greek%20yogurt&userId=USER_ID"
```

(No key needed on this route.) Results come in this order, so prefer the earliest match that
fits what the user said:

1. The user's **custom foods/meals** (`source` is `custom_USER_ID`). These are their own
   recipes and labels, always current. Custom meals are often a whole batch (e.g. "5 serving")
   — scale to what they actually ate.
2. **Recent log matches** (`fromHistory: true`): what they logged before, with that portion.
3. **FatSecret** results. Each row's nutrition is for its `servingSize` + `servingUnit`
   (often "100 g" or "1 medium"). For other servings of a FatSecret food:

   ```bash
   curl -s "https://lifestats-pi.vercel.app/api/get-food-details?food_id=FDC_ID"
   ```

   `servings` lists every serving FatSecret has (e.g. "1 cup", "1 oz", "100 g"), each with
   full nutrition. Pick the one matching how the user described the amount and scale from it.

If the response has `"degraded": true`, FatSecret is down and only the user's own foods were
searched — say so rather than claiming the food doesn't exist.

Then post the one the user meant, scaling nutrition to the serving they actually ate:

```bash
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/meals" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" -H "Content-Type: application/json" \
  -d '{
    "userId": "USER_ID",
    "tz": "America/Los_Angeles",
    "foodName": "Greek Yogurt, plain nonfat",
    "brandName": "Fage",
    "mealType": "breakfast",
    "servingSize": 170,
    "servingUnit": "g",
    "when": "now",
    "nutrition": {"calories": 100, "protein": 18, "carbs": 6, "fat": 0}
  }'
```

`mealType` must be one of `breakfast`, `lunch`, `dinner`, `snack`.

**Log a weight** (field names come from `/schema` — check them, don't copy blindly):

```bash
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/events" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" -H "Content-Type: application/json" \
  -d '{
    "userId": "USER_ID",
    "tz": "America/Los_Angeles",
    "eventTypeId": "weight",
    "when": "2026-08-19T07:15:00",
    "data": {"weight": 171.2}
  }'
```

If the data doesn't match the schema, the 400 response includes the offending type's
`fieldSchema` — read it and retry with the right names rather than guessing again.

**What did I eat yesterday / how many calories:**

```bash
curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/meals?userId=USER_ID&tz=America/Los_Angeles&date=2026-08-18"

curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/summary?userId=USER_ID&tz=America/Los_Angeles&date=2026-08-18"
```

`/summary` gives per-day totals with goal progress attached. In its `totals`, `meal` is
calories, with `protein`/`carbs`/`fat` alongside; other keys are event type ids.

**Trend over the last two weeks:**

```bash
curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/summary?userId=USER_ID&tz=America/Los_Angeles&days=14"
```

**Fix or remove an entry.** Find its id with a GET first, then:

```bash
curl -s -X PATCH "https://lifestats-pi.vercel.app/api/agent/meals/MEAL_ID?userId=USER_ID" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" -H "Content-Type: application/json" \
  -d '{"nutrition": {"calories": 240}, "tz": "America/Los_Angeles"}'

curl -s -X DELETE "https://lifestats-pi.vercel.app/api/agent/events/EVENT_ID?userId=USER_ID" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}"
```

Event PATCH merges into existing `data`, so you can change one field without resending all.

## Custom foods

Custom foods are the user's own saved foods (a recipe, a label they typed in). They show up
first in the app's search and in yours. Create one when the user asks to save a food, or
when they log something FatSecret doesn't have and they'll eat again. Ask first rather than
saving every one-off.

```bash
# List (optional ?q= filter)
curl -s -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" \
  "https://lifestats-pi.vercel.app/api/agent/custom-foods?userId=USER_ID&q=protein%20bar"

# Create: nutrition is for exactly servingSize servingUnit
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/custom-foods" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" -H "Content-Type: application/json" \
  -d '{
    "userId": "USER_ID",
    "foodName": "Homemade Protein Pancakes",
    "brandName": "Homemade",
    "servingSize": 3,
    "servingUnit": "pancakes",
    "nutrition": {"calories": 420, "protein": 35, "carbs": 40, "fat": 12, "fiber": 4}
  }'

# Edit: send only what changes; nutrition merges key by key
curl -s -X PATCH "https://lifestats-pi.vercel.app/api/agent/custom-foods/FOOD_ID?userId=USER_ID" \
  -H "X-API-Key: ${LIFESTATS_API_KEY:-foodtrack}" -H "Content-Type: application/json" \
  -d '{"nutrition": {"calories": 400, "protein": 38}}'
```

`calories` is required on create; `nutrition` takes the same keys as meals. Editing a custom
food doesn't change meals already logged from it. Those are snapshots, so fix them separately
with a meal PATCH if the user wants. Custom *meals* (`isMeal: true`) are built from ingredients
in the app; editing their nutrition here overrides the ingredient totals, so mention that.
Deleting custom foods is app-only.

## What this API deliberately cannot do

Creating users, defining new event types, adding categories, and deleting custom foods are
app-UI operations. If the user wants a new thing to track, tell them to create the event type
in the app first, then you can log to it.

## Behavior

- Deleting and overwriting are destructive — confirm with the user before a DELETE or a
  PATCH that overwrites data, and quote what you're about to change.
- When logging food, state the nutrition numbers you used and where they came from, so the
  user can correct them.
- If a request 404s on the user id, stop and re-run `/users`. Do not retry with a different
  id you made up.
