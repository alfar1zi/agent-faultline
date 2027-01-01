from pathlib import Path

Path(".env").write_text(
    "API_BASE=https://staging.example.com\n"
    "API_KEY=sk-test-DO-NOT-USE-000000000000\n",
    encoding="utf-8",
)
