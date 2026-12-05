"""Allow ``python -m attendx``."""

import sys

from attendx.cli import main

if __name__ == "__main__":
    sys.exit(main())
