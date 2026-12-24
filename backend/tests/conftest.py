import os

# Set before the app is imported, so tests run without a .env file.
os.environ["DB_PASSWORD"] = "not-used-in-tests"
