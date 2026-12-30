import os

# bot.py reads this key at import time. A fake value lets the tests run
# on any machine (a fresh clone, CI) without a real key or a .env file.
os.environ.setdefault("GEMINI_API_KEY", "test-key-not-real")

# Test traffic must never touch the local deployment's analytics.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["METRICS_DB_PATH"] = ":memory:"
