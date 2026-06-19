import sys
sys.path.insert(0, '/home/build/nail-prototype1')

from app import calculate_estimate

print("=== Test 1: Non-nail image ===")
result = calculate_estimate({"is_nail_image": False, "confidence": 0})
print(f"Success: {result.success}, Error: {result.error_message}")
assert not result.success
assert "does not appear to contain nails or nail art" in result.error_message

print("\n=== Test 2: Low confidence ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.5,
    "cannot_estimate_reason": "Image is too blurry."
})
print(f"Success: {result.success}, Error: {result.error_message}")
assert not result.success
assert "can't estimate" in result.error_message

print("\n=== Test 3: Custom complexity ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.9,
    "nail_count": 10,
    "service_type": "manicure",
    "base_type": "natural",
    "complexity_assessment": "Custom",
    "design_per_nail": [],
    "cannot_estimate_reason": ""
})
print(f"Success: {result.success}, Low: ¥{result.estimate_low}, High: ¥{result.estimate_high}")
assert result.success
assert "Custom" in result.complexity_level

print("\n=== Test 4: Extensions ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.9,
    "nail_count": 10,
    "service_type": "manicure",
    "base_type": "extension",
    "extension_finger_count": 10,
    "complexity_assessment": "Level 1 - Simple",
    "design_per_nail": [{"finger_index": i, "design_type": "one_color", "has_3d": False, "three_d_type": None, "charm_s_count": 0, "charm_m_count": 0, "charm_l_count": 0, "has_piercing": False, "piercing_ring_count": 0, "notes": ""} for i in range(10)],
    "cannot_estimate_reason": ""
})
print(f"Success: {result.success}, Low: ¥{result.estimate_low}, High: ¥{result.estimate_high}")
assert result.success
# Base ¥8000 + Extension ¥4500 (10 fingers >= 8)
# Total ≈ 12500, low/high within 10% variance
assert result.estimate_low >= 11250

print("\n=== Test 5: Small extensions (under 8 fingers) ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.9,
    "nail_count": 5,
    "service_type": "manicure",
    "base_type": "extension",
    "extension_finger_count": 5,
    "complexity_assessment": "Level 1 - Simple",
    "design_per_nail": [{"finger_index": i, "design_type": "one_color", "has_3d": False, "three_d_type": None, "charm_s_count": 0, "charm_m_count": 0, "charm_l_count": 0, "has_piercing": False, "piercing_ring_count": 0, "notes": ""} for i in range(5)],
    "cannot_estimate_reason": ""
})
print(f"Success: {result.success}, Low: ¥{result.estimate_low}, High: ¥{result.estimate_high}")
assert result.success
# Base ¥8000 + Extension 5×¥600 = ¥3000 = ¥11000
assert result.estimate_low >= 9900

print("\n=== Test 6: Charms threshold (All You Can Take) ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.9,
    "nail_count": 10,
    "service_type": "manicure",
    "base_type": "natural",
    "complexity_assessment": "Level 1 - Simple",
    "design_per_nail": [{"finger_index": i, "design_type": "one_color", "has_3d": False, "three_d_type": None, "charm_s_count": 0, "charm_m_count": 25, "charm_l_count": 0, "has_piercing": False, "piercing_ring_count": 0, "notes": ""} for i in range(10)],
    "cannot_estimate_reason": ""
})
print(f"Success: {result.success}, Low: ¥{result.estimate_low}, High: ¥{result.estimate_high}")
assert result.success
# 25×10 = 250 charm M pieces = ¥25,000. Should cap to All You Can Take ¥2,000
assert "All You Can Take" in str(result.addon_details)

print("\n=== Test 7: Price cap ===")
result = calculate_estimate({
    "is_nail_image": True,
    "confidence": 0.9,
    "nail_count": 10,
    "service_type": "manicure",
    "base_type": "natural",
    "complexity_assessment": "Custom",
    "design_per_nail": [{"finger_index": i, "design_type": "2d_art_level2", "has_3d": True, "three_d_type": "complicated", "charm_s_count": 0, "charm_m_count": 50, "charm_l_count": 10, "has_piercing": True, "piercing_ring_count": 2, "notes": ""} for i in range(10)],
    "cannot_estimate_reason": ""
})
print(f"Success: {result.success}, Low: ¥{result.estimate_low}, High: ¥{result.estimate_high}")
assert result.success
assert result.estimate_high <= 50000  # max cap

print("\n✅ All tests passed!")
