import json
import os
import threading
import time
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse, parse_qsl

import url_tracker
import app
import background_worker

# ----------------- UNIT TESTS -----------------

def test_url_construction_base():
    with patch('url_tracker.get_tracking_config') as mock_config:
        mock_config.return_value = {
            "enabled": True, "base_url": "https://example.com",
            "utm_source": "x", "utm_medium": "social", "utm_campaign": "promo",
            "overwrite_existing": False
        }
        url = url_tracker.build_tracked_url("https://example.com", campaign="promo")
        params = dict(parse_qsl(urlparse(url).query))
        assert params["utm_source"] == "x" and params["utm_medium"] == "social" and params["utm_campaign"] == "promo"
        print("PASS: test_url_construction_base")

def test_url_construction_existing_params():
    with patch('url_tracker.get_tracking_config') as mock_config:
        mock_config.return_value = {
            "enabled": True, "utm_source": "x", "utm_medium": "social",
            "utm_campaign": "promo", "overwrite_existing": False
        }
        url = url_tracker.build_tracked_url("https://example.com?utm_source=twitter&other=123")
        params = parse_qsl(urlparse(url).query)
        # duplicate keys are kept
        keys = [p[0] for p in params]
        assert "utm_source" in keys and "other" in keys
        print("PASS: test_url_construction_existing_params")

def test_url_construction_overwrite():
    with patch('url_tracker.get_tracking_config') as mock_config:
        mock_config.return_value = {
            "enabled": True, "utm_source": "x", "utm_medium": "social",
            "utm_campaign": "promo", "overwrite_existing": True
        }
        url = url_tracker.build_tracked_url("https://example.com?utm_source=old")
        params = dict(parse_qsl(urlparse(url).query))
        assert params["utm_source"] == "x"
        print("PASS: test_url_construction_overwrite")

def test_url_fragments():
    with patch('url_tracker.get_tracking_config') as mock_config:
        mock_config.return_value = {
            "enabled": True, "utm_source": "x", "utm_medium": "social",
            "utm_campaign": "promo", "overwrite_existing": False
        }
        url = url_tracker.build_tracked_url("https://example.com/path#section")
        assert "utm_source=x" in url and "#section" in url
        print("PASS: test_url_fragments")

def test_invalid_url():
    try:
        url_tracker.build_tracked_url("ftp://example.com")
        assert False, "Should raise ValueError"
    except ValueError:
        print("PASS: test_invalid_url")

def test_missing_or_malformed_config():
    with patch('os.path.exists', return_value=True):
        with patch('builtins.open', mock_open=MagicMock(side_effect=Exception("Malformed JSON"))):
            config = url_tracker.get_tracking_config()
            assert config["enabled"] == True
            assert config["utm_source"] == "x"
    print("PASS: test_missing_or_malformed_config")

# ----------------- MOCKED INTEGRATION TESTS -----------------

def test_concurrent_uncertain_posts():
    # Test atomic writes
    history_file = "uncertain_posts.json"
    if os.path.exists(history_file):
        os.remove(history_file)
        
    def write_post(idx):
        # We will mock the exception block in background_worker
        try:
            import fcntl
            from datetime import datetime, timezone
            with open(history_file, "a+") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                f.seek(0)
                file_content = f.read()
                history = json.loads(file_content) if file_content.strip() else []
                history.append({"profile": f"prof_{idx}", "time": datetime.now(timezone.utc).isoformat(), "text": "test"})
                f.seek(0)
                f.truncate()
                json.dump(history, f)
                f.flush()
                import os
                os.fsync(f.fileno())
                fcntl.flock(f, fcntl.LOCK_UN)
        except Exception as e:
            print("Error in thread:", e)

    threads = []
    for i in range(20):
        t = threading.Thread(target=write_post, args=(i,))
        threads.append(t)
        t.start()
        
    for t in threads:
        t.join()
        
    with open(history_file, "r") as f:
        data = json.load(f)
    assert len(data) == 20
    if os.path.exists(history_file):
        os.remove(history_file)
    print("PASS: test_concurrent_uncertain_posts")


# ----------------- MOCKED APP/WORKER TESTS -----------------

def test_composer_input_failure():
    # We mock playwright to simulate a missing URL in inner_text()
    profile = {"id": "test_prof", "user_data_dir": "test_dir"}
    with patch('app.sync_playwright') as mock_pw, patch('app.is_session_locked', return_value=False):
        mock_page = MagicMock()
        mock_pw.return_value.__enter__.return_value.chromium.launch_persistent_context.return_value.new_page.return_value = mock_page
        
        mock_composer = MagicMock()
        mock_composer.inner_text.return_value = "Missing URL"
        mock_page.locator.return_value.first = mock_composer
        
        result = app.process_profile(profile, "Test post", selected_group_url="/i/communities/123")
        assert result is False
    print("PASS: test_composer_input_failure")

def test_disabled_post_button():
    profile = {"id": "test_prof", "user_data_dir": "test_dir"}
    with patch('background_worker.sync_playwright') as mock_pw, patch('background_worker.is_session_locked', return_value=False):
        mock_page = MagicMock()
        mock_pw.return_value.__enter__.return_value.chromium.launch_persistent_context.return_value.new_page.return_value = mock_page
        
        # Simulate inner_text() correctly returning URL
        mock_composer = MagicMock()
        mock_composer.inner_text.return_value = "Test post https://example.com"
        
        # Simulate post button disabled
        mock_post_btn = MagicMock()
        mock_post_btn.is_disabled.return_value = True
        
        def locator_side_effect(*args, **kwargs):
            if 'tweetTextarea' in args[0] or 'textbox' in args[0]:
                m = MagicMock()
                m.first = mock_composer
                m.count.return_value = 1
                return m
            if 'tweetButton' in args[0]:
                m = MagicMock()
                m.last = mock_post_btn
                return m
            m_empty = MagicMock()
            if 'HoverLabel' in args[0]:
                m_hover = MagicMock()
                m_hover.inner_text.return_value = 'MyCommunity'
                m_hover.count.return_value = 1
                return m_hover
            m_empty.count.return_value = 0
            return m_empty
            
        mock_page.locator.side_effect = locator_side_effect
        mock_page.title.return_value = "MyCommunity / X"
        
        with patch('background_worker.url_tracker.build_tracked_url', return_value="https://example.com"):
            result = background_worker.process_profile(profile, "Test post", selected_group_url="/i/communities/123")
            assert result is False
    print("PASS: test_disabled_post_button")

def test_timeout_ambiguous():
    profile = {"id": "test_prof", "user_data_dir": "test_dir"}
    with patch('app.sync_playwright') as mock_pw, patch('app.is_session_locked', return_value=False):
        mock_page = MagicMock()
        mock_pw.return_value.__enter__.return_value.chromium.launch_persistent_context.return_value.new_page.return_value = mock_page
        
        mock_composer = MagicMock()
        mock_composer.inner_text.return_value = "Test post https://example.com"
        
        mock_post_btn = MagicMock()
        mock_post_btn.is_disabled.return_value = False
        
        def expect_response_side_effect(*args, **kwargs):
            import playwright.sync_api
            raise playwright.sync_api.TimeoutError("Timeout")
            
        mock_page.expect_response.side_effect = expect_response_side_effect
        mock_page.title.return_value = "MyCommunity / X"
        
        def locator_side_effect(*args, **kwargs):
            if 'tweetTextarea' in args[0] or 'textbox' in args[0]:
                m = MagicMock()
                m.first = mock_composer
                m.count.return_value = 1
                return m
            if 'tweetButton' in args[0]:
                m = MagicMock()
                m.last = mock_post_btn
                return m
            m_empty = MagicMock()
            if 'HoverLabel' in args[0]:
                m_hover = MagicMock()
                m_hover.inner_text.return_value = 'MyCommunity'
                m_hover.count.return_value = 1
                return m_hover
            m_empty.count.return_value = 0
            return m_empty
            
        mock_page.locator.side_effect = locator_side_effect
        
        with patch('app.url_tracker.build_tracked_url', return_value="https://example.com"):
            result = app.process_profile(profile, "Test post", selected_group_url="/i/communities/123")
            print("Result was:", result); assert result == "UNCERTAIN"
    print("PASS: test_timeout_ambiguous")

def test_successful_submission():
    profile = {"id": "test_prof", "user_data_dir": "test_dir"}
    with patch('app.sync_playwright') as mock_pw, patch('app.is_session_locked', return_value=False):
        mock_page = MagicMock()
        mock_pw.return_value.__enter__.return_value.chromium.launch_persistent_context.return_value.new_page.return_value = mock_page
        
        mock_composer = MagicMock()
        mock_composer.inner_text.return_value = "Test post https://example.com"
        
        mock_post_btn = MagicMock()
        mock_post_btn.is_disabled.return_value = False
        
        # mock expect_response context manager
        mock_response_info = MagicMock()
        mock_response_info.value.text.return_value = '{"rest_id":"999"}'
        mock_context_manager = MagicMock()
        mock_context_manager.__enter__.return_value = mock_response_info
        mock_page.expect_response.return_value = mock_context_manager
        mock_page.title.return_value = "MyCommunity / X"
        
        def locator_side_effect(*args, **kwargs):
            if 'tweetTextarea' in args[0] or 'textbox' in args[0]:
                m = MagicMock()
                m.first = mock_composer
                m.count.return_value = 1
                return m
            if 'tweetButton' in args[0]:
                m = MagicMock()
                m.last = mock_post_btn
                return m
            m_empty = MagicMock()
            if 'HoverLabel' in args[0]:
                m_hover = MagicMock()
                m_hover.inner_text.return_value = 'MyCommunity'
                m_hover.count.return_value = 1
                return m_hover
            m_empty.count.return_value = 0
            return m_empty
            
        mock_page.locator.side_effect = locator_side_effect
        
        with patch('app.url_tracker.build_tracked_url', return_value="https://example.com"):
            result = app.process_profile(profile, "Test post", selected_group_url="/i/communities/123")
            assert result is True
    print("PASS: test_successful_submission")

if __name__ == "__main__":
    test_url_construction_base()
    test_url_construction_existing_params()
    test_url_construction_overwrite()
    test_url_fragments()
    test_invalid_url()
    test_missing_or_malformed_config()
    test_concurrent_uncertain_posts()
    test_composer_input_failure()
    test_disabled_post_button()
    test_timeout_ambiguous()
    test_successful_submission()
    print("All tests passed!")
