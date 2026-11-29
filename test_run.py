import test_posting_feature
try:
    test_posting_feature.test_timeout_ambiguous()
except AssertionError:
    import traceback
    traceback.print_exc()
