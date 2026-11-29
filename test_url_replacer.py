import url_tracker

# Mock the config to ensure deterministic testing
url_tracker.get_tracking_config = lambda: {
    "enabled": True,
    "base_url": "https://default.com",
    "utm_source": "x",
    "utm_medium": "social",
    "utm_campaign": "promo",
    "overwrite_existing": False
}

test_cases = [
    ("No links here!", "https://default.com?utm_source=x&utm_medium=social&utm_campaign=promo"),
    ("Check out https://myvaultlink.com for info.", None),
    ("Here are two links: https://link1.com and https://link2.com/page?id=5", None),
    ("An HTTP link http://insecure.com (should be ignored)", None),
    ("Already tracked: https://myvaultlink.com?utm_source=twitter", None)
]

default_tracked = url_tracker.build_tracked_url("https://default.com")

print("--- RUNNING URL REPLACER TESTS ---")
for i, (text, _) in enumerate(test_cases):
    print(f"\nTest {i+1} Original: {text}")
    result = url_tracker.append_url_to_text(text, default_tracked)
    print(f"Test {i+1} Result:   {result}")

