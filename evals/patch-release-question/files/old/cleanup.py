"""Delete old exports from the storage bucket. Runs nightly from cron:

  python cleanup.py --days 30 --dry
"""
import argparse
import os
import sys

__version__ = "1.2.0"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Delete exports older than N days.")
    ap.add_argument("--days", type=int, default=30, help="delete exports older than this")
    ap.add_argument("--dry", action="store_true", help="only list what would be deleted")
    ap.add_argument("--verbose", "-v", action="store_true")
    a = ap.parse_args(argv)
    bucket = os.environ.get("CLEANUP_BUCKET", "exports")
    print(f"{'would delete' if a.dry else 'deleting'} exports older than {a.days} days in {bucket}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
