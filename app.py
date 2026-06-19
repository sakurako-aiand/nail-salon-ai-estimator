import os
import base64
import json
import re
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any
from pathlib import Path

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Configure logging for analytics
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('estimates.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

with open('prices.json', 'r', encoding='utf-8') as f:
    PRICE_LIST = json.load(f)

SETTINGS = PRICE_LIST['settings']

OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
USE_MOCK_AI = not OPENAI_API_KEY

if not USE_MOCK_AI:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)
    except ImportError:
        USE_MOCK_AI = True
        logger.warning("openai package not installed, using mock AI")

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@dataclass
class EstimateResult:
    success: bool
    estimate_low: float
    estimate_high: float
    complexity_level: str
    nail_count: int
    service_type: str
    base_price: float
    design_details: list
    addon_details: list
    notes: list
    disclaimer: str
    confidence: float
    error_message: Optional[str] = None


def build_analysis_prompt() -> str:
    design_opts = "\n".join([
        f"  - {k}: {v['description']} (¥{v['price']} per finger)"
        for k, v in PRICE_LIST['design'].items()
    ])

    three_d_opts = "\n".join([
        f"  - {k}: {v['description']} (¥{v['price']} per finger)"
        for k, v in PRICE_LIST['three_d_art'].items()
    ])

    return f"""You are an expert nail art analyst for a salon. Analyze the uploaded image of nail art and provide a structured assessment.

Return ONLY a valid JSON object. No markdown, no code blocks. The JSON must match this exact schema:

{{
  "is_nail_image": boolean,
  "image_quality": "clear" | "blurry" | "too_dark" | "unclear",
  "confidence": number (0.0 to 1.0),
  "nail_count": integer (number of nails visible/desired, default 10),
  "service_type": "manicure" | "pedicure" | "both",
  "base_type": "natural" | "overlay" | "extension" | "unknown",
  "extension_finger_count": integer (if extension, how many fingers),
  "nail_shape": "round" | "square" | "oval" | "almond" | "stiletto" | "coffin" | "ballerina" | "unknown",
  "nail_length": "short" | "medium" | "long" | "extra_long",
  "has_accent_nails": boolean,
  "accent_nail_count": integer (how many nails are accent/feature nails),
  "design_per_nail": array of objects, each with {{
    "finger_index": integer,
    "design_type": string (one of: one_color, cat_eye_chrome, french_dots_ombre, 2d_art_level1, 2d_art_level2),
    "has_3d": boolean,
    "three_d_type": string (simple, complicated, or null if no 3D),
    "charm_s_count": integer,
    "charm_m_count": integer,
    "charm_l_count": integer,
    "has_piercing": boolean,
    "piercing_ring_count": integer,
    "notes": string (any observations about this nail)
  }},
  "overall_notes": string (general observations),
  "complexity_assessment": "Level 1 - Simple" | "Level 2 - Medium" | "Level 3 - Complex" | "Custom",
  "cannot_estimate_reason": string (empty if estimate is possible)
}}

DESIGN OPTIONS (match to closest):
{design_opts}

3D ART OPTIONS:
{three_d_opts}

RULES:
1. If the image is NOT nail art (e.g., eye makeup, food, landscape), set is_nail_image=false.
2. If the image is blurry or unclear, set confidence < 0.5 and provide cannot_estimate_reason.
3. For Level 1: solid color, French tip, single glitter stripe, simple one-color designs.
4. For Level 2: two+ colors, patterns (checks, stripes), ombre, basic stamping, detailed motifs.
5. For Level 3: multi-color gradients, detailed hand-painting (florals, characters), chrome/mirror finish, intricate geometric patterns.
6. For Custom: 10+ different designs per hand, extreme detail, or avant-garde art.
7. If 3D elements are visible (sculpted flowers, gems sticking out, raised designs), mark has_3d=true.
8. Count charms visible per nail if identifiable.
9. If confidence < {SETTINGS['confidence_threshold']}, set cannot_estimate_reason explaining what is unclear.
10. If you see multiple hands, analyze all visible nails and sum the nail_count.
11. For base_type: if nails look very long/shaped, they likely have extensions. If they look natural but strong, likely overlay. If short/unclear, natural or unknown.
12. For nail_shape: identify the overall shape of the nails. Round = curved tip, Square = flat tip with straight sides, Oval = elongated round, Almond = tapered with rounded tip, Stiletto = sharp pointed tip, Coffin/Ballerina = square tip with tapered sides.
13. For nail_length: short = fingertip or barely past, medium = extends noticeably past fingertip, long = significantly past fingertip, extra_long = extremely long.
14. For has_accent_nails: if some nails have distinctly different/detailed designs while others are simpler, mark true and count them.
"""


def call_ai_vision(image_path: str) -> Optional[Dict[str, Any]]:
    if USE_MOCK_AI:
        return mock_ai_analysis(image_path)

    try:
        with open(image_path, 'rb') as img_file:
            base64_image = base64.b64encode(img_file.read()).decode('utf-8')

        ext = Path(image_path).suffix.lower().replace('.', '')
        if ext == 'jpg':
            ext = 'jpeg'

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": build_analysis_prompt()
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Analyze this nail art image and return the structured JSON assessment."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/{ext};base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=2000,
            temperature=0.2
        )

        content = response.choices[0].message.content
        content = content.strip()
        if content.startswith('```json'):
            content = content[7:]
        elif content.startswith('```'):
            content = content[3:]
        if content.endswith('```'):
            content = content[:-3]
        content = content.strip()

        return json.loads(content)
    except Exception as e:
        logger.error(f"AI vision API error: {e}")
        return None


def mock_ai_analysis(image_path: str) -> Optional[Dict[str, Any]]:
    logger.info(f"Using mock AI analysis for {image_path}")

    return {
        "is_nail_image": True,
        "image_quality": "clear",
        "confidence": 0.85,
        "nail_count": 10,
        "service_type": "manicure",
        "base_type": "natural",
        "extension_finger_count": 0,
        "nail_shape": "almond",
        "nail_length": "medium",
        "has_accent_nails": True,
        "accent_nail_count": 2,
        "design_per_nail": [
            {
                "finger_index": i,
                "design_type": "2d_art_level2" if i in [3, 7] else "french_dots_ombre" if i in [1, 5, 9] else "one_color",
                "has_3d": False,
                "three_d_type": None,
                "charm_s_count": 0,
                "charm_m_count": 0,
                "charm_l_count": 0,
                "has_piercing": False,
                "piercing_ring_count": 0,
                "notes": "Hand-painted floral detail" if i in [3, 7] else "French tip variation" if i in [1, 5, 9] else "Solid pink base"
            }
            for i in range(10)
        ],
        "overall_notes": "Elegant medium-complexity design with hand-painted florals on two accent nails. Remaining nails feature French tip variations and solid color.",
        "complexity_assessment": "Level 2 - Medium",
        "cannot_estimate_reason": ""
    }


def calculate_estimate(analysis: Dict[str, Any]) -> EstimateResult:
    if not analysis.get('is_nail_image', False):
        return EstimateResult(
            success=False, estimate_low=0, estimate_high=0,
            complexity_level="Unknown", nail_count=0, service_type="unknown",
            base_price=0, design_details=[], addon_details=[], notes=[],
            disclaimer="", confidence=0,
            error_message="The uploaded image does not appear to contain nails or nail art. Please upload a clear photo of the nail design you'd like."
        )

    confidence = analysis.get('confidence', 0)
    if confidence < SETTINGS['confidence_threshold']:
        reason = analysis.get('cannot_estimate_reason', 'Image quality or design is unclear.')
        return EstimateResult(
            success=False, estimate_low=0, estimate_high=0,
            complexity_level="Unknown", nail_count=0, service_type="unknown",
            base_price=0, design_details=[], addon_details=[],
            notes=[reason], disclaimer="", confidence=confidence,
            error_message=f"I can't estimate this design accurately. {reason} Could you please upload a clearer photo or describe the desired style (e.g., simple, medium, complex)?"
        )

    nail_count = analysis.get('nail_count', SETTINGS['default_nail_count'])
    service_type = analysis.get('service_type', 'manicure')
    base_type = analysis.get('base_type', 'natural')
    extension_finger_count = analysis.get('extension_finger_count', 0)
    complexity = analysis.get('complexity_assessment', 'Level 2 - Medium')
    designs = analysis.get('design_per_nail', [])
    nail_shape = analysis.get('nail_shape', 'unknown')
    nail_length = analysis.get('nail_length', 'medium')
    accent_count = analysis.get('accent_nail_count', 0)

    if service_type == 'pedicure':
        base_price = PRICE_LIST['base_services']['pedicure']['price']
        service_name = 'Pedicure'
    elif service_type == 'both':
        base_price = (PRICE_LIST['base_services']['manicure']['price'] +
                     PRICE_LIST['base_services']['pedicure']['price'])
        service_name = 'Manicure + Pedicure'
    else:
        base_price = PRICE_LIST['base_services']['manicure']['price']
        service_name = 'Manicure'

    design_cost = 0
    design_details = []

    for nail in designs:
        if not isinstance(nail, dict):
            continue
        d_type = nail.get('design_type', 'one_color')
        if d_type not in PRICE_LIST['design']:
            d_type = 'one_color'
        d_info = PRICE_LIST['design'][d_type]
        d_price = d_info['price']
        design_cost += d_price
        if d_price > 0:
            design_details.append(f"{d_info['name']}: ¥{d_price}")
        if nail.get('has_3d', False):
            td_type = nail.get('three_d_type', 'simple')
            if td_type not in PRICE_LIST['three_d_art']:
                td_type = 'simple'
            td_info = PRICE_LIST['three_d_art'][td_type]
            td_price = td_info['price']
            design_cost += td_price
            design_details.append(f"{td_info['name']}: ¥{td_price}")

    if not designs and nail_count > 0:
        if 'Level 1' in complexity or 'Simple' in complexity:
            avg_per_nail = 50
        elif 'Level 2' in complexity or 'Medium' in complexity:
            avg_per_nail = 200
        elif 'Level 3' in complexity or 'Complex' in complexity:
            avg_per_nail = 300
        else:
            avg_per_nail = 400
        design_cost = avg_per_nail * nail_count
        design_details.append(f"Estimated average design cost per nail: ¥{avg_per_nail}")

    designed_count = len(designs)
    if designed_count < nail_count:
        design_details.append(f"Remaining {nail_count - designed_count} nails: one color included")

    addon_details = []
    addon_cost = 0

    if base_type == 'overlay':
        overlay_price = PRICE_LIST['overlay_extension']['overlay']['price'] * nail_count
        addon_cost += overlay_price
        addon_details.append(f"Overlay ({nail_count} fingers): ¥{overlay_price}")
    elif base_type == 'extension':
        ext_count = extension_finger_count if extension_finger_count > 0 else nail_count
        if ext_count >= SETTINGS['extension_threshold']:
            ext_price = PRICE_LIST['overlay_extension']['extension_bulk']['price']
        else:
            ext_price = PRICE_LIST['overlay_extension']['extension_per_finger']['price'] * ext_count
        addon_cost += ext_price
        addon_details.append(f"Extension ({ext_count} fingers): ¥{ext_price}")

    total_charm_s = sum(n.get('charm_s_count', 0) for n in designs)
    total_charm_m = sum(n.get('charm_m_count', 0) for n in designs)
    total_charm_l = sum(n.get('charm_l_count', 0) for n in designs)

    charm_cost = 0
    if total_charm_s > 0:
        charm_s_sets = (total_charm_s + 2) // 3
        charm_s_cost = charm_s_sets * PRICE_LIST['charms']['charm_s']['price']
        charm_cost += charm_s_cost
        addon_details.append(f"Charm S ({total_charm_s} pcs, {charm_s_sets} sets): ¥{charm_s_cost}")
    if total_charm_m > 0:
        charm_m_cost = total_charm_m * PRICE_LIST['charms']['charm_m']['price']
        charm_cost += charm_m_cost
        addon_details.append(f"Charm M ({total_charm_m} pcs): ¥{charm_m_cost}")
    if total_charm_l > 0:
        charm_l_cost = total_charm_l * PRICE_LIST['charms']['charm_l']['price']
        charm_cost += charm_l_cost
        addon_details.append(f"Charm L ({total_charm_l} pcs): ¥{charm_l_cost}")

    if charm_cost > SETTINGS['all_you_can_take_threshold']:
        charm_cost = PRICE_LIST['charms']['all_you_can_take']['price']
        addon_details = [d for d in addon_details if not d.startswith('Charm')]
        addon_details.append(f"All You Can Take (unlimited charms): ¥{charm_cost}")

    addon_cost += charm_cost

    total_piercing = sum(n.get('piercing_ring_count', 0) for n in designs if n.get('has_piercing', False))
    total_holes = total_piercing
    piercing_cost = 0
    if total_holes > 0:
        holes_cost = total_holes * PRICE_LIST['piercing']['hole']['price']
        rings_cost = total_piercing * PRICE_LIST['piercing']['ring']['price']
        piercing_cost = holes_cost + rings_cost
        addon_cost += piercing_cost
        addon_details.append(f"Piercing ({total_holes} holes + {total_piercing} rings): ¥{piercing_cost}")

    total_low = base_price + design_cost + addon_cost

    if 'Custom' in complexity:
        variance = 0.4
    elif 'Level 3' in complexity or 'Complex' in complexity:
        variance = 0.25
    elif 'Level 2' in complexity or 'Medium' in complexity:
        variance = 0.15
    else:
        variance = 0.1

    total_high = int(total_low * (1 + variance))
    total_low = int(total_low * (1 - variance * 0.3))

    capped_note = None
    if total_high > SETTINGS['max_estimate_cap']:
        capped_note = "Estimate capped at maximum listed price. This appears to be a custom design. Final price will be determined by your artist."
        total_high = SETTINGS['max_estimate_cap']
        total_low = min(total_low, SETTINGS['max_estimate_cap'])

    notes = []
    notes.append(f"Base service: {service_name} (¥{base_price})")
    if design_details:
        notes.append(f"Design: {'; '.join(set(design_details))}")
    if addon_details:
        notes.append(f"Add-ons: {'; '.join(addon_details)}")
    if capped_note:
        notes.append(capped_note)
    if any(n.get('has_3d', False) for n in designs):
        notes.append("3D elements detected. Complexity and execution time may vary.")
    if nail_shape and nail_shape != 'unknown':
        notes.append(f"Nail shape detected: {nail_shape.capitalize()}")
    if nail_length and nail_length != 'medium':
        notes.append(f"Nail length detected: {nail_length.replace('_', ' ').title()}")

    disclaimer = ("This is an AI estimate. Final price will be confirmed in person "
                 "to account for nail length, shape, and hand condition.")

    if 'Custom' in complexity:
        return EstimateResult(
            success=True, estimate_low=total_low, estimate_high=total_high,
            complexity_level=complexity, nail_count=nail_count,
            service_type=service_name.lower(), base_price=base_price,
            design_details=list(set(design_details)), addon_details=addon_details,
            notes=notes + ["This appears to be a custom design. Final price will be determined by your artist."],
            disclaimer=disclaimer, confidence=confidence
        )

    return EstimateResult(
        success=True, estimate_low=total_low, estimate_high=total_high,
        complexity_level=complexity, nail_count=nail_count,
        service_type=service_name.lower(), base_price=base_price,
        design_details=list(set(design_details)), addon_details=addon_details,
        notes=notes, disclaimer=disclaimer, confidence=confidence
    )


def log_estimate(analysis: Dict[str, Any], result: EstimateResult):
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'complexity': result.complexity_level,
        'nail_count': result.nail_count,
        'service_type': result.service_type,
        'estimate_low': result.estimate_low,
        'estimate_high': result.estimate_high,
        'confidence': result.confidence,
        'success': result.success,
        'nail_shape': analysis.get('nail_shape', 'unknown'),
        'nail_length': analysis.get('nail_length', 'medium'),
        'overall_notes': analysis.get('overall_notes', ''),
        'ai_analysis': analysis
    }
    logger.info(json.dumps(log_entry, ensure_ascii=False))


def generate_text_estimate(result: EstimateResult) -> str:
    currency = SETTINGS['currency']
    lines = []
    lines.append(f"Subject: Your AI Price Estimate")
    lines.append(f"")
    lines.append(f"Estimated Price: {currency}{result.estimate_low:,} – {currency}{result.estimate_high:,}")
    lines.append(f"Complexity: {result.complexity_level}")
    lines.append(f"Nails: {result.nail_count} ({result.service_type})")
    lines.append(f"")

    if result.design_details:
        lines.append(f"Included Design Elements:")
        for d in sorted(set(result.design_details)):
            lines.append(f"  - {d}")
        lines.append(f"")

    if result.addon_details:
        lines.append(f"Add-ons Detected:")
        for a in result.addon_details:
            lines.append(f"  - {a}")
        lines.append(f"")

    lines.append(f"Note: This estimate assumes standard nail length (short/medium)")
    lines.append(f"and no 3D elements unless detected above. Additional charges apply for:")
    lines.append(f"- Extra length / Extensions: varies")
    lines.append(f"- Rhinestones or charms: ¥100 – ¥200 per piece")
    lines.append(f"- 3D Art (Complex): +¥600 per finger")
    lines.append(f"- Repairs or damaged nails: assessed in person")
    lines.append(f"")

    lines.append(f"Disclaimer: {result.disclaimer}")
    lines.append(f"")
    lines.append(f"We look forward to seeing you! Please schedule an appointment for final pricing.")
    return "\n".join(lines)


def parse_estimates_log() -> list:
    entries = []
    log_path = Path('estimates.log')
    if not log_path.exists():
        return entries

    with open(log_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            match = re.search(r'\{.+\}$', line)
            if match:
                try:
                    entry = json.loads(match.group())
                    entries.append(entry)
                except json.JSONDecodeError:
                    continue
    return entries


def get_analytics() -> Dict[str, Any]:
    entries = parse_estimates_log()
    if not entries:
        return {
            'total_estimates': 0,
            'message': 'No estimates recorded yet. Upload some nail art images to start collecting data.'
        }

    successes = [e for e in entries if e.get('success', False)]
    failures = [e for e in entries if not e.get('success', False)]

    low_values = [e['estimate_low'] for e in successes]
    high_values = [e['estimate_high'] for e in successes]

    complexity_counts = {}
    service_counts = {}
    shape_counts = {}
    avg_confidences = []

    for e in entries:
        cx = e.get('complexity', 'Unknown')
        complexity_counts[cx] = complexity_counts.get(cx, 0) + 1

        sv = e.get('service_type', 'unknown')
        service_counts[sv] = service_counts.get(sv, 0) + 1

        shape = e.get('nail_shape', 'unknown')
        shape_counts[shape] = shape_counts.get(shape, 0) + 1

        if 'confidence' in e and e['confidence'] is not None:
            avg_confidences.append(e['confidence'])

    recent = sorted(entries, key=lambda e: e.get('timestamp', ''), reverse=True)[:20]

    hourly_data = {}
    for e in entries:
        ts = e.get('timestamp', '')
        if ts:
            try:
                hour = ts[:13]
                hourly_data[hour] = hourly_data.get(hour, 0) + 1
            except (IndexError, ValueError):
                pass

    return {
        'total_estimates': len(entries),
        'successful': len(successes),
        'failed': len(failures),
        'success_rate': round(len(successes) / len(entries) * 100, 1) if entries else 0,
        'average_low': int(sum(low_values) / len(low_values)) if low_values else 0,
        'average_high': int(sum(high_values) / len(high_values)) if high_values else 0,
        'min_estimate': min(low_values) if low_values else 0,
        'max_estimate': max(high_values) if high_values else 0,
        'average_confidence': round(sum(avg_confidences) / len(avg_confidences), 2) if avg_confidences else 0,
        'complexity_distribution': complexity_counts,
        'service_distribution': service_counts,
        'shape_distribution': shape_counts,
        'recent_estimates': recent,
        'hourly_activity': dict(sorted(hourly_data.items())[-24:])
    }


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/admin')
def admin():
    return render_template('admin.html')


@app.route('/api/analyze', methods=['POST'])
def analyze():
    if 'image' not in request.files:
        return jsonify({'success': False, 'error': 'No image file provided'}), 400

    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file type. Allowed: PNG, JPG, JPEG, WEBP, GIF'}), 400

    try:
        filename = secure_filename(f"{datetime.now().timestamp()}_{file.filename}")
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        analysis = call_ai_vision(filepath)
        if analysis is None:
            return jsonify({
                'success': False,
                'error': 'Unable to analyze image. Please try again or describe your desired style.'
            }), 500

        result = calculate_estimate(analysis)
        log_estimate(analysis, result)
        os.remove(filepath)

        if not result.success:
            return jsonify({
                'success': False,
                'error': result.error_message,
                'confidence': result.confidence
            })

        return jsonify({
            'success': True,
            'estimate_low': result.estimate_low,
            'estimate_high': result.estimate_high,
            'currency': SETTINGS['currency'],
            'complexity': result.complexity_level,
            'nail_count': result.nail_count,
            'service_type': result.service_type,
            'base_price': result.base_price,
            'design_details': result.design_details,
            'addon_details': result.addon_details,
            'notes': result.notes,
            'disclaimer': result.disclaimer,
            'confidence': result.confidence,
            'text_estimate': generate_text_estimate(result)
        })

    except Exception as e:
        logger.error(f"Server error: {e}")
        return jsonify({
            'success': False,
            'error': 'An unexpected error occurred. Please try again.'
        }), 500


@app.route('/api/text-estimate', methods=['POST'])
def text_estimate():
    if 'image' not in request.files:
        return jsonify({'success': False, 'error': 'No image file provided'}), 400

    file = request.files['image']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'success': False, 'error': 'Invalid file type'}), 400

    try:
        filename = secure_filename(f"{datetime.now().timestamp()}_{file.filename}")
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        analysis = call_ai_vision(filepath)
        if analysis is None:
            return jsonify({'success': False, 'error': 'Analysis failed'}), 500

        result = calculate_estimate(analysis)
        log_estimate(analysis, result)
        os.remove(filepath)

        if not result.success:
            return jsonify({'success': False, 'error': result.error_message})

        text = generate_text_estimate(result)
        return jsonify({'success': True, 'text_estimate': text})

    except Exception as e:
        logger.error(f"Text estimate error: {e}")
        return jsonify({'success': False, 'error': 'An unexpected error occurred.'}), 500


@app.route('/api/analytics', methods=['GET'])
def analytics():
    return jsonify(get_analytics())


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'ai_mode': 'mock' if USE_MOCK_AI else 'openai',
        'pricing_loaded': True,
        'max_cap': SETTINGS['max_estimate_cap']
    })


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
