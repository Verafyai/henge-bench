from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "benchmark" / "results"
LEADERBOARD_HTML = ROOT / "benchmark" / "index.html"
LEADERBOARD_JSON = ROOT / "benchmark" / "leaderboard.json"
PAPER_DIR = ROOT / "paper"
TASKS_DIR = ROOT / "eval" / "tasks"
SPLITS_DIR = ROOT / "eval" / "splits"
SCHEMAS_DIR = TASKS_DIR / "schemas"
CONTAMINATION_DIR = ROOT / "eval" / "contamination"
BLOCKED_DOMAINS = CONTAMINATION_DIR / "blocked-domains.txt"
GENERIC_CORPUS = ROOT / "strategies" / "generic-context-equal-length" / "corpus.txt"
