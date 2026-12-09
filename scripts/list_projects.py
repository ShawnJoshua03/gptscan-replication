"""Print the Web3Bugs project ids in the authors' label sheet, one per line."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_batch import project_ids  # noqa: E402

print("\n".join(project_ids()))
