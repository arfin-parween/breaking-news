"""Delete old exports from the storage bucket.

  python cleanup.py --days 30 --dry-run
"""
import argparse
import logging
import os
import sys

__version__ = "1.2.1"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Delete exports older than N days.")
    ap.add_argument("--days", type=int, default=7, help="delete exports older than this")
    ap.add_argument("--dry-run", action="store_true", help="only list what would be deleted")
    ap.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING"])
    a = ap.parse_args(argv)
    logging.basicConfig(level=a.log_level)
    bucket = os.environ["BUCKET"]
    print(f"{'would delete' if a.dry_run else 'deleting'} exports older than {a.days} days in {bucket}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
