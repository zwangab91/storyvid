"""Start a cloud-run.yml task on the current branch, and make sure it runs the commit you just pushed.

    python3 .claude/skills/paperwing-long-film/scripts/dispatch.py task=run manifest=paperwing/runs/pw_<name>_long_fix.json \
        area=experiments experiment=<name>-long from=experiments/<name>-long retake="3 8 12" \
        note="Round 4: tracking shots for 12-16" dry_run=false
    python3 .claude/skills/paperwing-long-film/scripts/dispatch.py task=take area=experiments experiment=<name>-long \
        retake="12@6 33@24" marked_by=claude
    python3 .claude/skills/paperwing-long-film/scripts/dispatch.py ... --print     # show the request, send nothing

Every key=value is a workflow input (cloud-run.yml); dry_run keeps the workflow's default (true) unless given, so a
paid run needs dry_run=false. Before sending it waits until origin has this branch at HEAD; after, it finds the new
run and checks its head_sha: a run that picked up the previous commit (it happens right after a push) is cancelled
before its start step, which spends nothing, and dispatched once more (a later commit that contains this one, pushed
while it waited, is kept). Prints the run's id and URL. Uses `gh api`.
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone

WORKFLOW = "cloud-run.yml"


def sh(*cmd, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True).stdout.strip()


def gh(path, *extra):
    return json.loads(sh("gh", "api", path, *extra) or "null")


def repo():
    url = sh("git", "remote", "get-url", "origin").rstrip("/")
    url = url[:-4] if url.endswith(".git") else url
    return "/".join(url.replace(":", "/").split("/")[-2:])  # owner/repo, from https, ssh or a proxy URL


def wait_pushed(branch, head):
    for _ in range(24):
        remote = sh("git", "ls-remote", "origin", f"refs/heads/{branch}", check=False).split()
        if remote and remote[0] == head:
            return
        time.sleep(5)
    sys.exit(f"origin/{branch} is not at HEAD {head[:7]}: push first (git push -u origin {branch})")


def find_run(rp, branch, since, inputs=None):
    """The run this dispatch started: the first new one whose title (the workflow's run-name) names this dispatch's
    manifest, experiment, film or folder, so two dispatches at once (a queue and a take) don't take each other's run."""
    keys = [inputs.get(k) for k in ("manifest", "experiment", "film", "folder")] if inputs else []
    keys = [k for k in keys if k]
    new = []
    for _ in range(30):
        runs = gh(f"repos/{rp}/actions/workflows/{WORKFLOW}/runs?branch={branch}&event=workflow_dispatch&per_page=10")
        new = [r for r in runs.get("workflow_runs") or [] if r["created_at"] >= since]
        mine = [r for r in new if not keys or all(k in (r.get("display_title") or "") for k in keys)]
        if mine:
            return min(mine, key=lambda r: r["created_at"])
        time.sleep(5)
    if new:  # a title this does not foresee: the old rule, the first new run
        return min(new, key=lambda r: r["created_at"])
    sys.exit("the dispatch was accepted but no new run appeared within 150 s; check the Actions page")


def dispatch(rp, branch, inputs):
    since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = json.dumps({"ref": branch, "inputs": inputs})
    subprocess.run(["gh", "api", "-X", "POST", f"repos/{rp}/actions/workflows/{WORKFLOW}/dispatches", "--input", "-"],
                   input=body, text=True, check=True, capture_output=True)
    return find_run(rp, branch, since, inputs)


def committed(inputs):
    """The run reads the manifest, and the text it names, from the pushed commit: refuse if either is not in HEAD or
    differs from the working tree (a new file never `git add`ed is the usual slip)."""
    m = inputs.get("manifest")
    if not m:
        return []
    paths = [m]
    try:
        man = json.loads(sh("git", "show", f"HEAD:{m}"))
    except (subprocess.CalledProcessError, ValueError):
        return [f"{m} is not committed (git add, commit and push it)"]
    base = m.rsplit("/", 1)[0]
    for t in (man.get("story"), (man.get("custom") or {}).get("source")):
        if t:
            paths.append(f"{base}/{t}")
    bad = []
    for p in paths:
        if subprocess.run(["git", "cat-file", "-e", f"HEAD:{p}"], capture_output=True).returncode:
            bad.append(f"{p} is not committed")
        elif subprocess.run(["git", "diff", "--quiet", "HEAD", "--", p]).returncode:
            bad.append(f"{p} has changes that are not committed")
    return bad


def newer(sha, head, branch):
    """True if `sha` is a later commit of the branch that contains `head` (a push landed while this waited): the run
    has everything this dispatch meant to run, so it is kept."""
    subprocess.run(["git", "fetch", "-q", "origin", branch], capture_output=True)
    return subprocess.run(["git", "merge-base", "--is-ancestor", head, sha], capture_output=True).returncode == 0


def main(argv):
    show = "--print" in argv
    inputs = dict(a.split("=", 1) for a in argv if a != "--print")
    if "task" not in inputs:
        sys.exit(__doc__)
    branch = sh("git", "rev-parse", "--abbrev-ref", "HEAD")
    head = sh("git", "rev-parse", "HEAD")
    rp = repo()
    bad = committed(inputs)
    if bad and not show:
        sys.exit("not dispatched: " + "; ".join(bad))
    for b in bad:
        print(f"warning: {b}", file=sys.stderr)
    if show:
        print(json.dumps({"repo": rp, "ref": branch, "head": head[:7], "inputs": inputs}, ensure_ascii=False, indent=1))
        return
    if sh("git", "status", "--porcelain", "--untracked-files=no"):
        print("note: uncommitted changes are not in the run (it uses the pushed commit)", file=sys.stderr)
    wait_pushed(branch, head)
    time.sleep(15)  # the dispatch API can still resolve the branch to the previous commit for a few seconds
    for attempt in (1, 2):
        run = dispatch(rp, branch, inputs)
        if run["head_sha"] == head or newer(run["head_sha"], head, branch):
            print(f"run {run['id']} on {run['head_sha'][:7]}: {run['html_url']}")
            return
        print(f"run {run['id']} picked up {run['head_sha'][:7]}, not {head[:7]}: cancelling it", file=sys.stderr)
        subprocess.run(["gh", "api", "-X", "POST", f"repos/{rp}/actions/runs/{run['id']}/cancel"], capture_output=True)
        time.sleep(20)
    sys.exit("the second dispatch also ran an older commit; check the branch and dispatch again by hand")


if __name__ == "__main__":
    main(sys.argv[1:])
