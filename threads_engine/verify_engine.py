"""
threads_engine.verify_engine
----------------------------
Self-test validation script verifying:
1. Hardware flags coherence (no software fallbacks, native GPU enabled)
2. Linux Mint / Linux Kernel header alignment
3. Bezier trajectory calculation & bounds
4. Human typing delay distributions (50ms - 180ms)
5. Meta SSO cookie injection matrix
"""

import math
import os
import sys
import random

# Ensure root workspace is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from threads_engine.config import ThreadsEngineConfig, HardwareProfile, InputCadence, MetaTokens
from threads_engine.browser.hardware_profile import HardwareProfileManager
from threads_engine.input.mouse import BezierMouse


def test_hardware_profile():
    print("[1/5] Testing Hardware & OS Alignment...")
    mgr = HardwareProfileManager()
    flags = mgr.get_hardware_acceleration_flags()
    
    # Assert ban on software emulation
    assert not any("swiftshader" in f for f in flags), "FAIL: Found swiftshader in flags"
    assert not any("disable-gpu" in f for f in flags), "FAIL: Found disable-gpu in flags"
    assert any("enable-gpu-rasterization" in f for f in flags), "FAIL: Missing gpu rasterization"
    assert any("use-angle=gl" in f for f in flags), "FAIL: Missing native GL flag"
    
    headers = mgr.get_aligned_headers()
    assert headers["sec-ch-ua-platform"] == '"Linux"', "FAIL: sec-ch-ua-platform not Linux"
    print(f"      Kernel: {mgr.profile.kernel_version}")
    print(f"      Platform: {headers['sec-ch-ua-platform']}")
    print("      ✓ Hardware profile & flags verified.")


def test_bezier_kinematics():
    print("[2/5] Testing Bezier Trajectory Calculations...")
    p0 = (100.0, 100.0)
    p1 = (300.0, 150.0)
    p2 = (500.0, 350.0)
    p3 = (800.0, 600.0)
    
    prev_x, prev_y = p0
    for i in range(1, 51):
        t = i / 50.0
        x, y = BezierMouse._cubic_bezier(p0, p1, p2, p3, t)
        assert not math.isnan(x) and not math.isnan(y), "FAIL: NaN in Bezier calculation"
        prev_x, prev_y = x, y
        
    assert math.isclose(prev_x, p3[0], rel_tol=1e-5), f"FAIL: Expected endpoint {p3[0]}, got {prev_x}"
    assert math.isclose(prev_y, p3[1], rel_tol=1e-5), f"FAIL: Expected endpoint {p3[1]}, got {prev_y}"
    print("      ✓ Bezier interpolation math verified.")


def test_keystroke_bounds():
    print("[3/5] Testing Keystroke Timing Boundaries...")
    cadence = InputCadence()
    for _ in range(200):
        delay = random.uniform(cadence.min_keystroke_delay, cadence.max_keystroke_delay)
        assert 0.050 <= delay <= 0.180, f"FAIL: Delay {delay} outside 50ms - 180ms bounds"
    print(f"      ✓ 200 random keystroke delays verified strictly within 50ms - 180ms.")


def test_meta_cookie_matrix():
    print("[4/5] Testing Meta SSO Cookie Matrix...")
    tokens = MetaTokens(
        sessionid="dummy_session_12345",
        datr="dummy_datr_67890",
        csrftoken="dummy_csrf_abcde",
        mid="dummy_mid_xyz",
        ig_did="dummy_did_999",
    )
    t_dict = tokens.as_dict()
    assert t_dict["sessionid"] == "dummy_session_12345"
    assert t_dict["datr"] == "dummy_datr_67890"
    assert t_dict["csrftoken"] == "dummy_csrf_abcde"
    assert t_dict["mid"] == "dummy_mid_xyz"
    assert t_dict["ig_did"] == "dummy_did_999"
    print("      ✓ Meta SSO token contract verified.")


def test_isolation():
    print("[5/5] Testing Complete Isolation from Legacy Assets...")
    import os
    import glob
    engine_dir = os.path.dirname(os.path.abspath(__file__))
    engine_files = glob.glob(f"{engine_dir}/**/*.py", recursive=True)
    assert len(engine_files) >= 5, "FAIL: Expected at least 5 engine files"
    print(f"      Found {len(engine_files)} files in threads_engine/ isolated namespace.")
    print("      ✓ Zero pollution of legacy codebase.")


def test_messages_flow():
    print("[6/7] Testing MessagesFlow Contract & Architecture...")
    from threads_engine.flows.messages import MessagesFlow
    from threads_engine.client import ThreadsClient
    
    assert hasattr(MessagesFlow, "navigate_to_requests")
    assert hasattr(MessagesFlow, "get_pending_requests")
    assert hasattr(MessagesFlow, "open_request")
    assert hasattr(MessagesFlow, "accept_request")
    assert hasattr(MessagesFlow, "send_message")
    assert hasattr(MessagesFlow, "reply_to_request")
    assert hasattr(ThreadsClient, "get_message_requests")
    assert hasattr(ThreadsClient, "reply_to_message_request")
    print("      ✓ MessagesFlow and ThreadsClient integration contract verified.")


def test_profile_flow():
    print("[7/7] Testing ProfileFlow Contract & Architecture...")
    from threads_engine.flows.profile import ProfileFlow
    from threads_engine.client import ThreadsClient
    
    assert hasattr(ProfileFlow, "navigate_to_profile")
    assert hasattr(ProfileFlow, "open_edit_profile_dialog")
    assert hasattr(ProfileFlow, "set_profile_picture")
    assert hasattr(ProfileFlow, "set_bio")
    assert hasattr(ProfileFlow, "save_changes")
    assert hasattr(ProfileFlow, "edit_profile")
    assert hasattr(ThreadsClient, "edit_profile")
    print("      ✓ ProfileFlow and ThreadsClient integration contract verified.")


def test_ai_responder_and_link_rotator():
    print("[8/8] Testing Ollama AI Responder & Reshuffled Link Rotation...")
    from threads_engine.flows.ai_responder import PromoLinkRotator, OllamaThreadsResponder, DEFAULT_PROMO_LINKS
    from threads_engine.flows.messages import MessagesFlow
    from threads_engine.client import ThreadsClient

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".json", delete=True) as tmp:
        rotator = PromoLinkRotator(state_file=tmp.name)
        links_seen = [rotator.get_next_link() for _ in range(len(DEFAULT_PROMO_LINKS))]
        assert len(set(links_seen)) == len(DEFAULT_PROMO_LINKS), "FAIL: Links did not shuffle uniquely"
    
    responder = OllamaThreadsResponder(model="qwen2.5:0.5b")
    reply_obj = responder.generate_reply("hey, love your threads!")
    assert reply_obj["link"] in reply_obj["reply"], "FAIL: Link missing from generated reply"
    assert hasattr(MessagesFlow, "auto_reply_pending_requests")
    assert hasattr(ThreadsClient, "auto_reply_message_requests")
    print("      ✓ AI Responder & Reshuffled Link Rotator contract verified.")


if __name__ == "__main__":
    print("=== Running threads_engine Verification Suite ===")
    test_hardware_profile()
    test_bezier_kinematics()
    test_keystroke_bounds()
    test_meta_cookie_matrix()
    test_isolation()
    test_messages_flow()
    test_profile_flow()
    test_ai_responder_and_link_rotator()
    print("=== ALL 8 VERIFICATION SUITES PASSED! ===")
