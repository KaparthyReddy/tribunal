import asyncio
import json
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
GIT = [
    "git",
    "-c",
    "user.name=smoke",
    "-c",
    "user.email=smoke@example.com",
    "-c",
    "commit.gpgsign=false",
]


def git(repo: Path, *args: str) -> None:
    subprocess.run([*GIT, "-C", str(repo), *args], check=True, capture_output=True)


def make_repo(root: Path) -> Path:
    repo = root / "smoke-repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (repo / "test_calc.py").write_text(
        "import unittest\n\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n"
        "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n"
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b + 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "refactor add")
    return repo


def payload(result) -> dict:
    if result.isError:
        raise RuntimeError(result.content[0].text)
    structured = getattr(result, "structuredContent", None)
    return structured if structured else json.loads(result.content[0].text)


async def run(repo: Path) -> int:
    params = StdioServerParameters(
        command="uv", args=["run", "--directory", str(ROOT), "tribunal", "mcp"]
    )
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        print(("ok   " if ok else "FAIL ") + label + (f" ({detail})" if detail else ""))
        if not ok:
            failures.append(label)

    async with stdio_client(params) as (read, write):
        async with ClientSession(
            read, write, read_timeout_seconds=timedelta(minutes=15)
        ) as session:
            await session.initialize()
            tools = sorted(tool.name for tool in (await session.list_tools()).tools)
            check(
                "four tools listed", tools == ["replay", "submit", "verdict", "verify"], str(tools)
            )

            submitted = payload(
                await session.call_tool(
                    "submit",
                    {
                        "repo_path": str(repo),
                        "base": "HEAD~1",
                        "head": "HEAD",
                        "title": "Refactor add",
                        "description": "Pure refactor of add(). No behavior change.",
                        "test_command": ["python", "-m", "unittest"],
                        "agent": "mcp-smoke",
                    },
                )
            )
            if "error" in submitted:
                print("FAIL submit returned an error:", submitted["error"])
                return 1
            check("submit blocks the seeded regression", submitted["verdict"] == "fail")

            status = payload(
                await session.call_tool("verdict", {"submission_id": submitted["submission_id"]})
            )
            check(
                "verdict matches the submission",
                status.get("status") == "complete"
                and status.get("receipt_id") == submitted["receipt_id"],
            )

            verified = payload(
                await session.call_tool("verify", {"receipt_id": submitted["receipt_id"]})
            )
            check(
                "receipt verifies and is trusted",
                bool(verified.get("intact") and verified.get("trusted")),
            )

            replayed = payload(
                await session.call_tool("replay", {"receipt_id": submitted["receipt_id"]})
            )
            check(
                "replay reproduces",
                replayed.get("overall") == "reproduced",
                str(replayed.get("overall")),
            )

    print("all checks passed" if not failures else f"{len(failures)} check(s) failed")
    return 1 if failures else 0


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="tribunal-mcp-smoke-") as tmp:
        return asyncio.run(run(make_repo(Path(tmp))))


if __name__ == "__main__":
    sys.exit(main())
