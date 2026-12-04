"""
Test configuration. Runs before any test module imports the app, so the settings
object sees these values.

- Razorpay secrets: throwaway values used only to sign test payloads.
- Database: a temporary SQLite file, so tests never write to the developer's database.
"""
import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="pista_tests_")

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp_dir, "test.db").replace("\\", "/")
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_unit_tests_only"
os.environ["RAZORPAY_KEY_SECRET"] = "unit-test-key-secret"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "unit-test-webhook-secret"
os.environ["RAZORPAY_ALLOW_CLIENT_OVERRIDES"] = "false"
os.environ["PISTA_API_KEY"] = ""
