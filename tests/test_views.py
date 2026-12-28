"""Run directly with Python 3.9+ and Git. All projects are disposable."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "views.py"
ALL = ("--views", "now", "active", "history")
DATE = "2024-01-01T00:00:00Z"
APPROVAL = {"by": "maintainer", "source": "note.md#approval"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(root, path, content):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    return target


def ids(rows):
    return {r["id"] for r in rows}


class Continuity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="continuity-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()

    def git(self, *args, root=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "core.autocrlf=false", *args], cwd=root or self.root,
            env=env, check=True, capture_output=True, timeout=30
        ).stdout

    def init_repo(self):
        self.git("init", "-b", "main")
        write(self.root, "data.txt", "baseline")
        self.commit("baseline")

    def commit(self, name):
        self.git("add", "-A")
        self.git("commit", "-m", name)

    def cli(self, mode="inspect", *args, ok=True, root=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), str(root or self.root), mode, *args],
            cwd=self.base, capture_output=True, timeout=30
        )
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr.decode(errors="replace"))
        return proc

    def inspect(self, root=None):
        return json.loads(self.cli(root=root).stdout)

    def event(self, key, kind="finding", root=None, **fields):
        root = root or self.root
        if not (root / "note.md").exists():
            write(root, "note.md", "# Approval\n\nOwner accepts policy A.\n")
        row = dict(id=key, topic="exports", scope="v1", parents=[], summary=key,
                   note="note.md", format=2, actor="tester", recorded_at=DATE,
                   kind=kind, status="open")
        row.update(fields)
        return write(root, f"events/{key}.json", json.dumps(row))

    def accept(self, key, **kwargs):
        return self.event(key, "decision", status="accepted", authority=APPROVAL, **kwargs)

    def activity(self, key, *components, expired=False):
        row = dict(id=key, actor="worker-" + key, topic="exports", goal="update export",
                   components=list(components), base="snapshot-1", state="active",
                   updated_at=DATE, expires_at="2024-01-02T00:00:00Z" if expired
                   else "2099-01-01T00:00:00Z", dependencies=[], owner="lead",
                   handover="note.md")
        write(self.root, f"activities/{key}.json", json.dumps(row))

    def test_01_fork(self):
        self.event("origin")
        self.event("left", parents=["origin"], summary="File is empty")
        self.event("right", parents=["origin"], summary="File has content",
                   contradicts=["left"])
        self.event("followup", "review", parents=["left", "right"])
        self.assertTrue({"left", "right", "followup"} <= ids(self.inspect()["heads"]))
        self.cli("build")
        md = (self.root / "now.md").read_text(encoding="utf-8")
        self.assertIn("File is empty", md)
        self.assertIn("File has content", md)

    def test_02_overlap(self):
        self.activity("alpha", "src/app.py")
        self.activity("beta", "./src/app.py", "src/db.py")
        self.activity("gamma", "README.md")
        overlaps = self.inspect()["overlaps"]
        self.assertEqual(len(overlaps), 1)
        for name in ("alpha", "beta", "src/app.py"):
            self.assertIn(name, json.dumps(overlaps))
        self.cli("build", "--views", "active")
        self.assertFalse((self.root / "now.json").exists())
        self.assertIn("src/app.py", (self.root / "active.md").read_text(encoding="utf-8"))

    def test_03_expired_handover(self):
        self.event("start")
        self.activity("lost", "src/app.py", expired=True)
        self.activity("new", "src/app.py")
        activities = {a["id"]: a for a in self.inspect()["activities"]}
        self.assertTrue(activities["lost"]["stale"])
        self.assertFalse(activities["new"]["stale"])
        self.assertTrue((self.root / activities["lost"]["handover"]).is_file())
        self.event("continued", parents=["start"])
        self.cli("build", *ALL)
        self.cli("check", *ALL)

    def test_04_proposal_cannot_displace_decision(self):
        self.accept("accepted", summary="Keep old behavior")
        self.event("proposal", "proposal", parents=["accepted"], contradicts=["accepted"])
        self.assertEqual(ids(self.inspect()["heads"]), {"accepted", "proposal"})
        self.cli("build")
        self.assertIn("Keep old behavior", (self.root / "now.md").read_text(encoding="utf-8"))

    def test_05_versioned_decisions(self):
        self.accept("one")
        self.accept("two", scope="v2", parents=["one"])
        self.assertEqual(ids(self.inspect()["heads"]), {"one", "two"})
        self.accept("three", scope="v2", supersedes=["two"])
        view = self.inspect()
        self.assertEqual(ids(view["heads"]), {"one", "three"})
        self.assertEqual(ids(view["history"]), {"one", "two", "three"})

    def test_06_review_and_implementation(self):
        self.event("code", "implementation")
        self.event("audit", "review", parents=["code"], reviews=["code"])
        self.assertEqual(ids(self.inspect()["heads"]), {"code", "audit"})

    def test_07_dirty_worktrees(self):
        self.init_repo()
        other = self.base / "parallel"
        self.git("worktree", "add", "--detach", str(other), "HEAD")
        revision = self.git("rev-parse", "HEAD")
        self.assertEqual(revision, self.git("rev-parse", "HEAD", root=other))
        for project, data in [(self.root, b"tested"), (other, b"different")]:
            write(project, "data.txt", data)
            self.event("review", "review", root=project,
                       evidence={"revision": revision.decode().strip(), "dirty": True,
                                 "files": {"data.txt": sha(b"tested")}})
            self.assertTrue(self.git("diff", "--", "data.txt", root=project))
        self.assertEqual(self.inspect()["heads"][0]["evidence_state"], "current")
        self.assertEqual(self.inspect(other)["heads"][0]["evidence_state"], "changed")

    def test_08_retrospective_change(self):
        self.event("old", summary="Measured 100")
        self.event("new", parents=["old"])
        self.cli("build")
        self.event("old", summary="Measured 10")
        view = self.inspect()
        self.assertTrue(view["stale"])
        self.assertIn("integrity", str(view["warnings"]).lower())
        self.assertNotEqual(self.cli("check", ok=False).returncode, 0)

    def test_09_recover_after_retiring_branch(self):
        self.init_repo()
        self.git("switch", "-c", "experiment")
        data = b"unique experiment"
        write(self.root, "data.txt", data)
        self.event("experiment", evidence={"files": {"data.txt": sha(data)}})
        self.event("question", "issue", parents=["experiment"], next="Repeat with seed 2")
        self.commit("result")
        self.git("tag", "retained-result")
        self.git("switch", "main")
        self.assertEqual(self.git("show", "retained-result:data.txt"), data)
        self.git("branch", "-D", "experiment")
        self.assertFalse(self.git("branch", "--list", "experiment"))
        recovered = self.base / "recovered"
        self.git("worktree", "add", "--detach", str(recovered), "retained-result")
        rows = {r["id"]: r for r in self.inspect(recovered)["heads"]}
        self.assertEqual(rows["experiment"]["evidence_state"], "current")
        self.assertEqual(rows["question"]["next"], "Repeat with seed 2")

    def test_10_partial_coverage(self):
        self.init_repo()
        self.git("branch", "elsewhere")
        self.event("local")
        self.cli("build")
        current = json.loads((self.root / "now.json").read_bytes())
        self.assertEqual(current["coverage"]["completeness"], "partial")
        self.assertIn("partial", (self.root / "now.md").read_text(encoding="utf-8").lower())

    def test_11_stale_generated_pair(self):
        self.event("first")
        self.cli("build")
        self.assertFalse(self.inspect()["stale"])
        self.event("second")
        result = self.inspect()
        self.assertIn("now.json", str(result["stale"]))
        self.assertIn("second", ids(result["heads"]))
        self.assertNotEqual(self.cli("check", ok=False).returncode, 0)
        self.cli("build")
        self.cli("check")

    def test_12_concurrent_generation_and_torn_output(self):
        self.event("first")
        self.cli("build", *ALL)
        previous = (self.root / "now.md").read_bytes()
        self.event("second")
        gate = Barrier(3)

        def build(_):
            gate.wait(timeout=10)
            return self.cli("build", *ALL, ok=False)

        with ThreadPoolExecutor(max_workers=3) as workers:
            results = list(workers.map(build, range(3)))
        self.assertTrue(any(r.returncode == 0 for r in results), [r.stderr for r in results])
        self.cli("check", *ALL)
        write(self.root, "now.md", previous)
        self.assertNotEqual(self.cli("check", *ALL, ok=False).returncode, 0)
        self.assertIn("now.md", str(self.inspect()["stale"]))

    def test_13_resume_six_months_later(self):
        self.accept("decision", summary="Keep exports local")
        self.event("unresolved", "issue", next="Collect sample", parents=["decision"])
        self.event("late", "review", recorded_at="2024-07-01T00:00:00Z",
                   parents=["unresolved"], reviews=["decision"])
        self.cli("build", *ALL)
        now = json.loads((self.root / "now.json").read_bytes())
        rows = {r["id"]: r for r in now["heads"]}
        self.assertEqual(rows["decision"]["summary"], "Keep exports local")
        self.assertEqual(rows["unresolved"]["next"], "Collect sample")
        self.assertIn("Collect sample", (self.root / "now.md").read_text(encoding="utf-8"))
        self.assertEqual(self.inspect()["history"][-1]["id"], "late")
        self.event("closure", "issue", status="resolved", resolution="unknown",
                   resolves=["unresolved"])
        proc = self.cli("inspect", ok=False)
        if proc.returncode:
            self.assertIn("resol", proc.stderr.decode().lower())
        else:
            self.assertIn("unresolved", ids(json.loads(proc.stdout)["heads"]))

    def test_14_non_git_experiment(self):
        write(self.root, "run.log", b"seed=2")
        self.event("run", scope="snapshot-A", summary="Negative result",
                   evidence={"files": {"run.log": sha(b"seed=2")}})
        self.cli("build", *ALL)
        self.cli("check", *ALL)
        self.assertFalse((self.root / ".git").exists())
        self.assertEqual(self.inspect()["heads"][0]["evidence_state"], "current")
        self.assertIn("Negative result", (self.root / "history.md").read_text(encoding="utf-8"))

    def test_15_local_correction_inspection_does_not_bootstrap(self):
        note = write(self.root, "README.md", "Save the resutls.\n")
        note.write_bytes(note.read_bytes().replace(b"resutls", b"results"))
        self.inspect()
        self.assertEqual(list(self.root.rglob("*")), [note])
        self.assertEqual(note.read_bytes(), b"Save the results.\n")

    def test_16_unauthorized_successor(self):
        self.accept("approved")
        self.event("candidate", "decision", status="accepted",
                   parents=["approved"], supersedes=["approved"])
        proc = self.cli("inspect", ok=False)
        if proc.returncode == 0:
            self.assertIn("approved", ids(json.loads(proc.stdout)["heads"]))
        else:
            self.assertIn("author", proc.stderr.decode().lower())

    def test_17_conflicting_accepted_decisions(self):
        self.accept("yes", summary="Enable retries")
        self.accept("no", summary="Disable retries", contradicts=["yes"])
        now = self.inspect()
        self.assertEqual(ids(now["heads"]), {"yes", "no"})
        self.assertIn("conflict", str(now["warnings"]).lower())

    def test_18_resume_with_stale_index(self):
        self.event("original")
        self.cli("build")
        archive = (self.root / "now.json").read_bytes()
        self.event("risk", "issue", parents=["original"], next="Stop deployment")
        self.cli("build")
        write(self.root, "now.json", archive)
        now = self.inspect()
        self.assertTrue(now["stale"])
        self.assertIn("risk", ids(now["heads"]))
        self.assertEqual((self.root / "now.json").read_bytes(), archive)

    def test_19_lost_evidence(self):
        artifact = write(self.root, "input.bin", b"sample")
        self.event("review", "review", evidence={"files": {"input.bin": sha(b"sample")}})
        self.cli("build")
        artifact.rename(self.base / "unavailable.bin")
        now = self.inspect()
        self.assertEqual(now["heads"][0]["evidence_state"], "previously_available")
        self.assertTrue(now["stale"])

    def test_20_read_legacy_without_migration(self):
        # This filename was a valid authored note before optional history views.
        note = write(self.root, "history.md", "## Notes\n\nHuman text.")
        files = [note]
        for key, parents, extra in [
            ("a", [], {}), ("b", ["a"], {"kind": "decision", "status": "accepted"}),
            ("c", ["b"], {"kind": "proposal", "status": "proposed"}),
            ("d", ["b"], {"scope": "v2"}),
        ]:
            row = dict(id=key, topic="export", scope="v1", summary=key,
                       note="history.md", parents=parents)
            row.update(extra)
            files.append(write(self.root, f"events/{key}.json", json.dumps(row)))
        original = {p: p.read_bytes() for p in files}
        legacy_json = json.dumps({"format": 1, "heads": [
            json.loads(p.read_bytes()) for p in files[-2:]
        ]})
        old_json = write(self.root, "now.json", legacy_json)
        old_md = write(self.root, "now.md", "# Current work\n\nGenerated from events.\n")
        now = self.inspect()
        self.assertTrue({"b", "c", "d"} <= ids(now["heads"]))
        self.assertEqual(ids(now["history"]), {"a", "b", "c", "d"})
        self.assertTrue(now["stale"])
        self.assertEqual(old_json.read_bytes(), legacy_json.encode())
        self.assertNotEqual(self.cli("build", ok=False).returncode, 0)
        old_json.rename(self.base / "v1.json")
        old_md.rename(self.base / "v1.md")
        self.cli("build")
        self.cli("check")
        self.assertNotEqual(self.cli("build", "--views", "history", ok=False).returncode, 0)
        self.assertEqual(original, {p: p.read_bytes() for p in files})


if __name__ == "__main__":
    unittest.main(verbosity=2)
