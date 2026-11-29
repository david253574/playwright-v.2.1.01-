import re

sample_response = """
{"data":{"create_tweet":{"tweet_results":{"result":{"rest_id":"123456789","core":{"user_results":{"result":{"rest_id":"987654321"}}}}}}}}
"""

match1 = re.search(r'"rest_id":"(\d+)"', sample_response)
print(f"Simple regex: {match1.group(1) if match1 else 'None'}")

match2 = re.search(r'"tweet_results"\s*:\s*\{.*?"rest_id"\s*:\s*"(\d+)"', sample_response)
print(f"Strict regex: {match2.group(1) if match2 else 'None'}")

