# Nail Salon AI Price Estimator

AI-powered nail art price estimation from customer-uploaded photos. Clients upload an "inspo" pic, and the AI returns an estimated price range based on your salon's official price list.

## Features

- **Image Upload & AI Analysis** — Upload nail art photos; GPT-4o Vision analyzes complexity, detects add-ons, counts charms/3D elements/nail shape
- **Instant Estimate** — Returns a price range (not a fixed price) within seconds
- **Confidence Threshold** — If AI confidence is below 70%, asks for a clearer image
- **Edge Case Handling** — Detects non-nail images, blurry photos, multiple hands
- **Price Capping** — Caps estimates at your configured maximum; flags custom designs for in-person pricing
- **Analytics Dashboard** — `/admin` shows total estimates, complexity distribution, hourly activity, and recent estimates
- **Text Estimate** — Copy or download the estimate as a formatted text document
- **Mock AI Mode** — Works without OpenAI API key for testing and development

## Quick Start

```bash
# 1. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. (Optional) Set your OpenAI API key
export OPENAI_API_KEY="sk-your-api-key-here"

# 4. Run the server
python app.py
```

Open http://127.0.0.1:5000 for the client upload page.
Open http://127.0.0.1:5000/admin for the analytics dashboard.

## Pricing Configuration

Edit `prices.json` to customize your pricing. Structure:

```json
{
  "base_services": { "manicure": { "price": 8000 }, "pedicure": { "price": 9000 } },
  "removal": { /* ...removal tiers */ },
  "overlay_extension": { "overlay": { "price": 450, "unit": "per_finger" } },
  "design": {
    "one_color": { "price": 0 },
    "cat_eye_chrome": { "price": 100 },
    "french_dots_ombre": { "price": 150 },
    "2d_art_level1": { "price": 200 },
    "2d_art_level2": { "price": 300 }
  },
  "three_d_art": { "simple": { "price": 300 }, "complicated": { "price": 600 } },
  "charms": { "charm_s": { "price": 100 }, /* ... */ },
  "settings": {
    "currency": "¥",
    "max_estimate_cap": 50000,
    "confidence_threshold": 0.7,
    "default_nail_count": 10
  }
}
```

Update `design` entries, `three_d_art`, `charms`, and `base_services` with your actual prices. The app uses these exact prices — never hallucinating.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Client upload page |
| `/admin` | GET | Analytics dashboard |
| `/api/analyze` | POST | Upload image, get estimate |
| `/api/text-estimate` | POST | Upload image, get plain text estimate |
| `/api/analytics` | GET | JSON analytics data |
| `/api/health` | GET | Health check |

## Deployment

```bash
# Production with gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app

# Or with environment variable
OPENAI_API_KEY="sk-..." gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

For production, set `debug=False` in the Flask run call at the bottom of `app.py`.

## Architecture

```
nail-prototype1/
  app.py              # Flask backend, AI vision, pricing engine, analytics
  prices.json         # Editable price list (JSON)
  requirements.txt    # Python dependencies
  estimates.log       # Analytics log (auto-generated)
  templates/
    index.html        # Client upload page
    admin.html        # Analytics dashboard
  static/
    css/style.css     # Client page styles
    js/app.js         # Client page logic
  uploads/            # Temporary image storage (auto-cleaned)
```

## How It Works

1. Client uploads a nail art photo
2. Image is sent to GPT-4o Vision with a structured prompt matching your price list
3. AI returns a JSON analysis: complexity level, design per nail, add-ons, nail shape
4. Pricing engine maps the analysis to your `prices.json` and calculates a range
5. Result is logged for analytics; image is deleted after processing
6. Client sees the price range, breakdown, disclaimers, and can copy/download a text version

## Requirements

- Python 3.10+
- Flask 3.0+
- OpenAI 1.0+ (optional — mock mode works without it)
- Gunicorn (for production)
