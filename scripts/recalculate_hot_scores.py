from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import init_database
from app.repositories import videos as video_repository


def main() -> None:
    init_database()
    count = video_repository.recalculate_all_hot_scores()
    print(f"Recalculated hot_score for {count} videos.")


if __name__ == "__main__":
    main()
