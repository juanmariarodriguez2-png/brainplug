"""brainplug-cli.exe: the command line, which is also what the assistants start (brainplug mcp)."""

import sys

from brainplug.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
