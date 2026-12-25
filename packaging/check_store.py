"""What only the Store's package does differently, once it is installed on Windows:

    python packaging/check_store.py

It runs apart from the other programs, so what matters is what they see: the settings it writes for Claude
Desktop, and the command it leaves there for Claude to start. Everything else is check_installed.py.
"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from helpers import notes_folder  # noqa: E402

CLI = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "brainplug-cli.exe"


async def ask(command: str, args: list[str]) -> str:
    async with stdio_client(StdioServerParameters(command=command, args=args, env=dict(os.environ))) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return (await session.call_tool("overview", {})).content[0].text


def main() -> None:
    vault = Path(tempfile.mkdtemp()).resolve() / "Mis notas ñ"
    notes_folder(vault, 30)
    settings = Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"
    assert not settings.exists(), "this check is for a computer without Claude"
    settings.parent.mkdir(parents=True, exist_ok=True)

    def connect() -> str:
        done = subprocess.run([CLI, "connect", str(vault), "--only", "claude-desktop"], capture_output=True, encoding="utf-8")
        print(done.stdout, done.stderr)
        assert done.returncode == 0
        return done.stdout

    assert "no settings file yet" in connect() and not settings.exists()
    print("Claude without a settings file: it says what to do, instead of writing one Claude would not see")
    settings.write_text('{"theme": "dark"}', encoding="utf-8")
    assert "added" in connect()
    data = json.loads(settings.read_text(encoding="utf-8"))  # read from outside the package, as Claude does
    entry = data["mcpServers"]["brainplug"]
    assert data["theme"] == "dark" and entry["command"] == str(CLI), entry
    print("with one: the entry is there for every program")
    said = asyncio.run(asyncio.wait_for(ask(entry["command"], entry["args"]), 120))
    print(said[:300])
    assert "30" in said
    settings.unlink()


if __name__ == "__main__":
    main()
