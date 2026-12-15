# Build a lifestats skill for your user

**To Claude, reading this:** your user has an account on **lifestats**, a personal food &
fitness tracker at `https://lifestats-pi.vercel.app`. The app has a remote JSON API for
assistants. Your job is to turn this document into a skill, so that from now on you can log
meals and workouts for them, look up nutrition, manage their custom foods, and answer
questions like "what did I eat yesterday" or "how's my weight trending".

Work through the steps below in order. Everything you need is in this file. Nothing here
asks you to install packages or run code beyond plain HTTPS requests.

---

## Step 1 — Ask your user two things (once, ever)

This is the only time you ask. Their answers get written into the skill file itself in Step 3,
so every future conversation already knows them and never asks again.

1. **Their lifestats user id.** This is the "User ID" they entered in the app (the app's
   prompt reads "Enter your User ID"). It's case-sensitive. Don't guess it.
2. **Their timezone**, as an IANA name (e.g. `America/New_York`, `Europe/London`). If they
   tell you a city, convert it yourself.

## Step 2 — Check the id is real

```bash
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/schema?userId=THEIR_ID&tz=THEIR_TZ"
```

A 200 confirms the id and shows everything they track. A 404 (`Unknown user`) means
the app has no data under that exact id yet. Check the spelling and capitalization with them,
or ask them to open the app and log one thing, then try again. **Never invent an id or try
variations on your own**: other people's real accounts live on the same server, and writing to
the wrong id puts your user's data on someone else's account.

And check which endpoints the deployed server has:

```bash
curl -s -H "X-API-Key: foodtrack" "https://lifestats-pi.vercel.app/api/agent"
```

If that index has no `/api/agent/custom-foods` entries, leave the "Custom foods" section out
of the skill you write (that feature isn't deployed yet).

## Step 3 — Create the skill

Create a skill named `lifestats` in the place your environment keeps skills:

- **Claude Code:** `~/.claude/skills/lifestats/SKILL.md`
- **Claude.ai / Claude desktop:** make a folder `lifestats/` containing `SKILL.md`, zip it,
  and have the user upload it under Settings → Capabilities → Skills. (If you can't write
  files, give the user the full SKILL.md text to save.) Skills there run in a sandbox whose
  network access may be restricted. If requests to `lifestats-pi.vercel.app` fail, have
  the user check their network/allowed-domains setting.

Use the template in Step 5. Replace every `USER_ID` with their real id and every
`USER_TZ` with their timezone. Write the actual values into the file; don't leave
placeholders, and don't make the skill ask for them at runtime. The saved file is what makes
the id permanent. Keep the rest as written; each rule in it prevents a real failure.

If they later change their id or move timezones, edit those two lines of the installed
SKILL.md (or re-upload it). Don't keep it anywhere else.

## Step 4 — Test it

Do a read-only check with the finished skill: fetch today's summary for the user and tell them
what it says. Don't write a test meal or event unless they say you may. Every write lands in
their real log.

---

## Step 5 — SKILL.md template

Everything between the two `=====` lines is the file. Fill in USER_ID and USER_TZ.

=====

````markdown
---
name: lifestats
description: Read and write my lifestats food & fitness tracker (meals, weight, workouts, steps, custom foods, and any custom event types I track). Use when I want to log something I ate or did, look up a food's nutrition, save or edit a custom food, ask what I ate or logged on a given day, ask about calories/macros/weight/steps trends, or ask what I'm currently tracking. Also use for correcting or deleting a previously logged entry.
---

# lifestats

Remote access to my tracking app at `https://lifestats-pi.vercel.app`, through the
`/api/agent/*` JSON API.

- **My user id:** `USER_ID` (exact, case-sensitive). Use it on every request.
- **My timezone:** `USER_TZ`. Pass it as `tz` on every request.

These are already set. Don't ask me for my id or timezone. Just use them. If I tell you
my id or timezone changed, update these two lines in this SKILL.md so the change sticks.

## Auth

Send the shared phrase on every `/api/agent/*` request:

```
X-API-Key: foodtrack
```

`Authorization: Bearer foodtrack` and a `?key=foodtrack` query param also work. Prefer the
header (query strings end up in server logs). If there's no `curl`, make the same requests with
Python `urllib.request`/`requests`. The URLs, headers and JSON bodies are identical.

## The two rules that matter

1. **Call `GET /api/agent/schema` before your first write in a session.** It gives the exact
   field names each event type accepts. Guessed field names are rejected, and a wrong key
   would write a row that never shows up in my charts.
2. **Only ever use my user id, `USER_ID`.** The API refuses unknown ids and can't create
   users. Other people's accounts exist on the same server. Never write to any other id. If a
   request 404s on the user id, stop and tell me; don't try a different one. Only change the
   saved id when I explicitly give you a new one.

## Orientation

```bash
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/schema?userId=USER_ID&tz=USER_TZ"
```

Returns my categories, every event type with its `fieldSchema` (field names, types, units,
required flags), my goals, my profile, the date range of my data, and the accepted meal fields.
`GET /api/agent` returns the full endpoint index if you need to check a parameter.

## Time

- Stored timestamps are **epoch milliseconds, UTC**.
- `tz` (IANA name) decides how local dates are read *and* echoed back. Always pass `USER_TZ`;
  the server default is `America/Los_Angeles`, which may not be mine.
- Writing a time (`when`): `"now"`, epoch ms, an ISO 8601 datetime (`2026-08-19T19:30:00`,
  read as local unless it has its own offset), or a bare `"2026-08-19"` (local noon). Omit it
  to mean now.
- Reading a window: `?date=YYYY-MM-DD` for one local day, `?start=&end=` for a span (a bare end
  date means through the end of that day), or `?days=N` for the last N days including today.
  Default is the last 7 days. Windows are half-open, so adjacent days never double-count.
  `?limit=` caps rows (default 200, max 1000).
- Every returned record has raw `timestamp` plus `localTime` and `localDate`. Quote local
  dates back to me, not milliseconds.

## Meals vs events

Meals have their own table with full nutrition. Log them via `/api/agent/meals`. Everything
else (weight, steps, workouts, any custom type I made) is an event via `/api/agent/events`,
with a `data` object matching that type's `fieldSchema`. Posting `eventTypeId: "meal"` to
`/events` is rejected on purpose.

## Looking up nutrition (do this before logging food; don't invent numbers)

```bash
curl -s "https://lifestats-pi.vercel.app/api/search-food?q=greek%20yogurt&userId=USER_ID"
```

No key needed on this route. **Always pass `userId`**: without it the search can't see my
custom foods or my past logs. Results come in this order; prefer the earliest match that fits:

1. **My custom foods/meals** (`source` is `custom_USER_ID`). My own recipes and labels. Custom
   meals are often a whole batch (e.g. "1 loaf", "5 serving"), so scale to what I actually ate.
2. **Recent log matches** (`fromHistory: true`): what I logged before, with that portion.
3. **FatSecret** results. Nutrition is for the row's `servingSize` + `servingUnit` (often
   "100 g" or "1 medium"). For other servings of a FatSecret food:

   ```bash
   curl -s "https://lifestats-pi.vercel.app/api/get-food-details?food_id=FDC_ID"
   ```

   `servings` lists every serving FatSecret has ("1 cup", "1 oz", "100 g"...), each with full
   nutrition. Pick the one matching how I described the amount and scale from it.

Ignore any `custom_<someone-else>` results. Those are another user's foods.
If the response has `"degraded": true`, FatSecret is down and only stored foods were searched.
Say so rather than claiming the food doesn't exist.

## Meals

```bash
# Read: one day (or start/end, or days=N)
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/meals?userId=USER_ID&tz=USER_TZ&date=2026-08-18"

# Log: nutrition scaled to the serving I actually ate
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/meals" \
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
  -d '{
    "userId": "USER_ID",
    "tz": "USER_TZ",
    "foodName": "Greek Yogurt, plain nonfat",
    "brandName": "Fage",
    "mealType": "breakfast",
    "servingSize": 170,
    "servingUnit": "g",
    "when": "now",
    "nutrition": {"calories": 100, "protein": 18, "carbs": 6, "fat": 0}
  }'

# Edit: send only what changes
curl -s -X PATCH "https://lifestats-pi.vercel.app/api/agent/meals/MEAL_ID?userId=USER_ID" \
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
  -d '{"nutrition": {"calories": 240}, "tz": "USER_TZ"}'

# Delete
curl -s -X DELETE "https://lifestats-pi.vercel.app/api/agent/meals/MEAL_ID?userId=USER_ID" \
  -H "X-API-Key: foodtrack"
```

- Required: `foodName`, `mealType` (one of `breakfast`, `lunch`, `dinner`, `snack`).
- Optional: `brandName`, `servingSize` (number, default 1), `servingUnit` (default
  `serving`), `when`.
- `nutrition` keys: `calories, protein, carbs, fat, cholesterol, sodium, fiber, sugar,
  saturatedFat, transFat, polyunsaturatedFat, monounsaturatedFat, addedSugar, vitaminD,
  calcium, iron, potassium, vitaminC`.
- PATCH accepts `foodName, brandName, mealType, servingSize, servingUnit, when, nutrition`.

## Events (weight, steps, workouts, custom types)

```bash
# Read: filter by eventTypeId or category, plus a window
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/events?userId=USER_ID&tz=USER_TZ&eventTypeId=weight&days=30"

# Log: data keys must come from /schema's fieldSchema for that type
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/events" \
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
  -d '{
    "userId": "USER_ID",
    "tz": "USER_TZ",
    "eventTypeId": "weight",
    "when": "2026-08-19T07:15:00",
    "data": {"weight": 171.2},
    "notes": ""
  }'

# Edit: data MERGES into what's stored, so send only the changed field
curl -s -X PATCH "https://lifestats-pi.vercel.app/api/agent/events/EVENT_ID?userId=USER_ID" \
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
  -d '{"data": {"weight": 170.8}, "tz": "USER_TZ"}'

# Delete
curl -s -X DELETE "https://lifestats-pi.vercel.app/api/agent/events/EVENT_ID?userId=USER_ID" \
  -H "X-API-Key: foodtrack"
```

The category is derived from the event type, so don't send it. If `data` doesn't match the
schema, the 400 response includes that type's `fieldSchema`. Read it and retry with the right
names rather than guessing again. PATCH accepts `data`, `notes`, `when`.

## Summaries and trends

```bash
# One day
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/summary?userId=USER_ID&tz=USER_TZ&date=2026-08-18"

# Last two weeks
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/summary?userId=USER_ID&tz=USER_TZ&days=14"
```

Per-day totals with goal progress (`goal`, `goalPeriod`) attached. In `totals`, the `meal`
entry is **calories**, with `protein`/`carbs`/`fat` alongside; other keys are event type ids.
Max 92 days per request. For longer spans, use `/events` raw rows or split the range.

## Custom foods

My own saved foods (recipes, labels I typed in). They show up first in search, in the app and
for you. Create one when I ask to save a food, or when I log something FatSecret doesn't have
that I'll eat again. Ask first rather than saving every one-off.

```bash
# List (optional ?q= filter)
curl -s -H "X-API-Key: foodtrack" \
  "https://lifestats-pi.vercel.app/api/agent/custom-foods?userId=USER_ID&q=protein%20bar"

# Create: nutrition is for exactly servingSize servingUnit; calories required
curl -s -X POST "https://lifestats-pi.vercel.app/api/agent/custom-foods" \
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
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
  -H "X-API-Key: foodtrack" -H "Content-Type: application/json" \
  -d '{"nutrition": {"calories": 400, "protein": 38}}'
```

Editing a custom food doesn't change meals already logged from it (those are snapshots), so
fix them separately with a meal PATCH if I want. Custom *meals* (`isMeal: true`) are built from
ingredients in the app; editing their nutrition here overrides the ingredient totals, so
mention that. Deleting custom foods is app-only.

## What this API deliberately can't do

Creating users, defining new event types, adding categories, setting goals, and deleting custom
foods happen only in the app UI. If I want to track something new, tell me to create the event
type in the app first; then you can log to it.

## Behavior

- Confirm with me before any DELETE or any PATCH that overwrites data, and quote what you're
  about to change. Find the entry's id with a GET first.
- When logging food, state the nutrition numbers you used and where they came from, so I can
  correct them.
- Errors come back as `{"error": "...", "hint": "..."}`. Read the hint before retrying.
  A 401 means the key header is missing or wrong.
````

=====
