import re

def track_urls_in_text(text):
    import url_tracker
    
    # regex to find urls
    url_pattern = r'https?://[^\s]+'
    
    def replacer(match):
        url = match.group(0)
        try:
            return url_tracker.build_tracked_url(url)
        except Exception:
            return url
            
    new_text = re.sub(url_pattern, replacer, text)
    return new_text

print(track_urls_in_text("Check out https://example.com/promo1 and http://bad.com"))
