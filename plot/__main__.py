"""Entry point for ``python3 -m plot <results.json> -o <out_dir>``."""

import sys

from .bench import main

if __name__ == "__main__":
    sys.exit(main())
