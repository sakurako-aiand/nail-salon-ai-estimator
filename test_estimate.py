import sys
sys.path.insert(0, '/home/build/nail-prototype1')

from app import mock_ai_analysis, calculate_estimate

# Mock analysis doesn't actually need a real image
analysis = mock_ai_analysis("dummy.jpg")

print("=== AI Analysis ===")
print(f"Nail count: {analysis['nail_count']}")
print(f"Complexity: {analysis['complexity_assessment']}")
print(f"Confidence: {analysis['confidence']}")
print(f"Service type: {analysis['service_type']}")
print(f"Base type: {analysis['base_type']}")

print("\n=== Design Breakdown ===")
for nail in analysis['design_per_nail']:
    print(f"  Finger {nail['finger_index']}: {nail['design_type']} | 3D: {nail['has_3d']} | charms: S={nail['charm_s_count']} M={nail['charm_m_count']} L={nail['charm_l_count']}")

result = calculate_estimate(analysis)

print("\n=== Price Estimate ===")
print(f"Success: {result.success}")
print(f"Low:  ¥{result.estimate_low:,}")
print(f"High: ¥{result.estimate_high:,}")
print(f"Complexity: {result.complexity_level}")
print(f"Nail count: {result.nail_count}")
print(f"Base price: ¥{result.base_price:,}")
print(f"Design details: {result.design_details}")
print(f"Add-ons: {result.addon_details}")
print(f"Notes: {result.notes}")
print(f"Disclaimer: {result.disclaimer}")
