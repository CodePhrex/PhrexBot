import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_codex import prepare

REPO="CodePhrex/PhrexBot"
SHA="a"*40
E={"repository":REPO,"head_sha":SHA,"run_id":123,"attempt":1,"state":"diagnosed","failed_jobs":[{"classification":"test_failure"}]}
KEY=f"{REPO}:123:1:{SHA}"

class AdapterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.clone=self.root/"clone"
        self.clone.mkdir()
        self.work=self.root/"work"
        self.codex=str(self.root/"codex.exe")
        self.git=str(self.root/"git.exe")
        self.run=Mock()
        def execute(args,**kwargs):
            result=Mock()
            result.stdout="https://github.com/"+REPO if "get-url" in args else SHA if "rev-parse" in args else "calculator.py" if args[-2:]==["diff","--name-only"] else ""
            return result
        self.run.side_effect=execute

    def invoke(self,e=E,key=KEY):
        return prepare(e,key,self.work,{REPO:self.clone},self.codex,self.git,self.run)

    def test_authorized_candidate(self):
        result=self.invoke()
        self.assertEqual(result["status"],"accepted")
        calls=[c.args[0] for c in self.run.call_args_list]
        agent=next(c for c in calls if c[0]==self.codex)
        self.assertIn("workspace-write",agent)
        self.assertIn('windows.sandbox="elevated"',agent)
        self.assertNotIn("danger-full-access",agent)
        self.assertTrue(all("push" not in c and "merge" not in c for c in calls))
        self.assertEqual(next(c.kwargs["timeout"] for c in self.run.call_args_list if c.args[0][0]==self.codex),180)

    def test_candidate_rejections(self):
        original=self.run.side_effect
        for command,output in [
            (["diff","--name-only"],""),
            (["diff","--name-only"],".github/workflows/ci.yml"),
            (["diff","--name-only"],"tests/test_calculator.py"),
            (["diff","--cached","--name-only"],"calculator.py"),
            (["ls-files","--others","--exclude-standard"],"unexpected.py"),
        ]:
            with self.subTest(command=command,output=output):
                def execute(args,**kwargs):
                    result=original(args,**kwargs)
                    if args[1:]==command:
                        result.stdout=output
                    return result
                self.run.side_effect=execute
                self.assertEqual(self.invoke()["status"],"unknown")

    def test_sanitized_agent_failure(self):
        original=self.run.side_effect
        for error,label in [
            (subprocess.CalledProcessError(1,[self.codex],stderr="sensitive-fixture"),"agent_execution_nonzero_exit"),
            (subprocess.TimeoutExpired([self.codex],180,stderr="sensitive-fixture"),"agent_execution_timeout"),
        ]:
            with self.subTest(label=label):
                def execute(args,**kwargs):
                    if args[0]==self.codex:
                        raise error
                    return original(args,**kwargs)
                self.run.side_effect=execute
                with self.assertLogs("ci_sentinel_codex",level="WARNING") as logs:
                    self.assertEqual(self.invoke()["status"],"unknown")
                self.assertIn(label," ".join(logs.output))
                self.assertNotIn("sensitive-fixture"," ".join(logs.output))

    def test_empty_patch_diagnostic(self):
        original=self.run.side_effect
        def execute(args,**kwargs):
            result=original(args,**kwargs)
            if args[1:]==["diff","--name-only"]:
                result.stdout=""
            return result
        self.run.side_effect=execute
        with self.assertLogs("ci_sentinel_codex",level="WARNING") as log:
            self.assertEqual(self.invoke()["status"],"unknown")
        self.assertEqual(log.output,["WARNING:ci_sentinel_codex:Sentinel candidate quarantined: empty_patch"])

    def test_missing_commit_refresh(self):
        original=self.run.side_effect
        checks=0
        def execute(args,**kwargs):
            nonlocal checks
            if "cat-file" in args:
                checks+=1
                if checks==1:
                    raise subprocess.CalledProcessError(1,args)
            return original(args,**kwargs)
        self.run.side_effect=execute
        self.assertEqual(self.invoke()["status"],"accepted")
        fetch=next(c for c in self.run.call_args_list if "fetch" in c.args[0])
        self.assertEqual(fetch.args[0][-2:],["origin",SHA])
        self.assertIn("--no-recurse-submodules",fetch.args[0])
        self.assertEqual(fetch.kwargs["timeout"],45)
        self.assertEqual(checks,2)

    def test_refresh_failure_quarantines(self):
        original=self.run.side_effect
        def execute(args,**kwargs):
            if "cat-file" in args or "fetch" in args:
                raise subprocess.CalledProcessError(1,args)
            return original(args,**kwargs)
        self.run.side_effect=execute
        with self.assertLogs("ci_sentinel_codex",level="WARNING") as logs:
            self.assertEqual(self.invoke()["status"],"unknown")
        self.assertIn("exact_head_fetch_nonzero_exit"," ".join(logs.output))
        self.assertFalse(any(c.args[0][0]==self.codex for c in self.run.call_args_list))

    def test_wrong_scope(self):
        self.assertEqual(self.invoke(dict(E,repository="Other/Repo"))["status"],"not_started")
        self.run.assert_not_called()

    def test_wrong_key(self):
        self.assertEqual(self.invoke(key="wrong")["status"],"not_started")
        self.run.assert_not_called()

    def test_unknown_class(self):
        self.assertEqual(self.invoke(dict(E,failed_jobs=[{"classification":"unknown"}]))["status"],"not_started")
        self.run.assert_not_called()

    def test_wrong_remote(self):
        self.run.side_effect=None
        self.run.return_value.stdout="https://github.com/Other/Repo"
        self.assertEqual(self.invoke()["status"],"not_started")
        self.assertEqual(self.run.call_count,1)

if __name__=="__main__":
    unittest.main()
