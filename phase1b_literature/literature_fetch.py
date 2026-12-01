"""Phase I-B literature acquisition CLI, reusing its existing local catalog."""
import argparse
from pathlib import Path
import sys

from fetch_v2 import local_workflow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="UTF-8 DOI list; defaults to all still unresolved")
    parser.add_argument("--mode", choices=("auto", "openalex", "metadata", "intake"), default="auto")
    parser.add_argument("--inbox", nargs="*", type=Path, default=[])
    parser.add_argument("--inbox-channel", choices=("EDGE_BROWSER", "ZOTERO", "INSTSCI_BROWSER", "LOCAL_INBOX"),
                        default="LOCAL_INBOX")
    parser.add_argument("--refresh-metadata", action="store_true")
    parser.add_argument("--openalex-content-limit", type=int, choices=range(11), default=10)
    args = parser.parse_args()
    local_workflow.run(args, Path(__file__).resolve().parent)


if __name__ == "__main__":
    sys.exit(main())
