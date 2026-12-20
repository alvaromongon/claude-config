"""A stand-in for `gh api`: answers each REST endpoint from a table, so tests never reach GitHub."""
import json
import subprocess


class FakeGh:
    """Callable with the signature of subprocess.run. `routes` maps an endpoint (e.g.
    "repos/o/r/pulls/7") to its JSON, or "search/issues" to a list of (query fragment, items) pairs.
    With --slurp the answer is wrapped in one page, as `gh api --paginate --slurp` prints it."""

    def __init__(self, routes: dict):
        self.routes = routes
        self.calls: list[list[str]] = []

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        endpoint = command[2]  # gh api <endpoint> [flags]
        query = next((a[2:] for a in command if a.startswith("q=")), "")
        if endpoint == "search/issues":
            items = next((found for fragment, found in self.routes[endpoint] if fragment in query), [])
            body = {"total_count": len(items), "items": items}
        else:
            body = self.routes.get(endpoint, [])
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps([body] if "--slurp" in command else body),
                                           stderr="")
