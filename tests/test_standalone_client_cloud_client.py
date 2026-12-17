import unittest
from queue import Queue
from unittest.mock import Mock, patch
from gateway_auth import credential_digest, new_credential
from standalone_client_cloud_credentials import issue, parse_descriptor, TARGET, save, load, forget
from standalone_runtime_credentials import issue as issue_diagnostics, parse_descriptor as parse_diagnostics, TARGET as DIAG_TARGET
from standalone_client_cloud_policy import AUTHORITY
from standalone_client_cloud_client import CloudClient
from standalone_commands import CommandResult
from standalone_cloud_presentation import cloud_notice, cloud_action, cloud_verification_rows, cloud_verification_worker


def result(state, provider="unavailable", elapsed="unavailable"):
    return CommandResult("ok","PHREX | Cloud verification","neutral",
        f"Cloud verification: {state}\nProvider: {provider}\nObservation elapsed: {elapsed}")


class CloudClientTests(unittest.TestCase):
    def test_independent_descriptor_and_scope(self):
        deliver=Mock()
        descriptor=issue(deliver=deliver,clock=lambda:1000,lifetime=300)
        secret=deliver.call_args.args[0]
        self.assertEqual(descriptor["digest"],credential_digest(secret))
        self.assertNotIn(secret,repr(descriptor))
        self.assertEqual(parse_descriptor(descriptor,clock=lambda:1000).principal.authority,AUTHORITY)
        with self.assertRaises(ValueError):
            parse_diagnostics(descriptor,clock=lambda:1000)
        diag=issue_diagnostics(deliver=Mock(),clock=lambda:1000)
        with self.assertRaises(ValueError):
            parse_descriptor(diag,clock=lambda:1000)
        with self.assertRaises(ValueError):
            parse_descriptor(descriptor,clock=lambda:1300)

    def test_separate_storage_target(self):
        self.assertNotEqual(TARGET,DIAG_TARGET)
        secret=new_credential()
        with patch("standalone_client_cloud_credentials._save") as sink:
            save(secret)
            self.assertEqual(sink.call_args.args[:2],(TARGET,secret))
        with patch("standalone_client_cloud_credentials._load",return_value=secret) as source:
            self.assertEqual(load(),secret)
            self.assertEqual(source.call_args.args[0],TARGET)
        with patch("standalone_client_cloud_credentials._forget",return_value=True) as delete:
            self.assertTrue(forget())
            delete.assert_called_once_with(TARGET)

    def test_client_routes_only_fixed_commands(self):
        secret=new_credential()
        loader=Mock(return_value=secret)
        dispatch=Mock(return_value=result("running"))
        client=CloudClient(18790,loader,dispatch)
        self.assertEqual(client("verify").status,"ok")
        dispatch.assert_called_once_with("cloud-verify",18790,secret)
        self.assertEqual(client("result").status,"ok")
        dispatch.assert_called_with("cloud-result",18790,secret)
        self.assertEqual(client("verify private prompt").status,"unavailable")
        self.assertEqual(loader.call_count,2)
        self.assertEqual(dispatch.call_count,2)

    def test_missing_credential_no_dispatch_or_raw_text(self):
        dispatch=Mock()
        self.assertEqual(CloudClient(18790,Mock(return_value=None),dispatch)("verify").status,"unavailable")
        self.assertNotIn("private",repr(CloudClient(18790,Mock(side_effect=RuntimeError("private")),dispatch)("result")))
        dispatch.assert_not_called()

    def test_routes_require_independent_connection(self):
        self.assertEqual(cloud_action("/cloud result"),"result")
        self.assertEqual(cloud_action("/cloud result more"),"invalid")
        for a in ("verify","result"):
            self.assertIsNotNone(cloud_notice(a,connected=True))
            self.assertIsNone(cloud_notice(a,connected=False,verification_connected=True))
        self.assertIsNotNone(cloud_notice("status",connected=False,verification_connected=True))

    def test_render_verified_observation(self):
        rows=cloud_verification_rows(result("inference verified","Groq","125ms"))
        self.assertIn(("SUCCESS","│ Cloud verification: inference verified"),rows)
        self.assertIn(("SYSTEM","│ Provider: Groq"),rows)
        self.assertIn(("TELEMETRY","│ Observation elapsed: 125ms"),rows)
        self.assertIn(("SYSTEM","One configured provider only; not end-to-end readiness."),rows)

    def test_reject_misleading_and_malformed_results(self):
        for item in (result("inference verified"),result("inference verified","Groq","46000ms"),
                     result("inference verified","private","12ms"),result("running","Groq","5ms"),
                     CommandResult("denied","Cloud","warning","private"),
                     CommandResult("ok","Cloud","neutral","private")):
            rows=cloud_verification_rows(item)
            self.assertFalse(any(role=="SUCCESS" for role,_ in rows))
            self.assertNotIn("private",repr(rows))

    def test_worker_and_running_state(self):
        client=Mock(return_value=result("running"))
        events=Queue()
        cloud_verification_worker(client,"verify",events)
        client.assert_called_once_with("verify")
        kind,item=events.get_nowait()
        self.assertEqual(kind,"cloud_verification_result")
        self.assertIn(("PROCESSING","│ Cloud verification: running"),cloud_verification_rows(item))
        self.assertTrue(any("/cloud result" in line for _,line in cloud_verification_rows(item)))

    def test_cli_opt_in_and_separate_ports(self):
        from standalone_cli import main
        for args in (["--cloud-port","18790"],
                     ["--neural","--cloud-port","18790"],
                     ["--neural","--live","--cloud-port","80"],
                     ["--neural","--live","--cloud-port","18790","--runtime-port","18790"],
                     ["--forget-token","--cloud-port","18790"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                main(args)
        with patch("standalone_live.run_live",return_value=0) as run:
            self.assertEqual(main(["--neural","--live","--cloud-port","18790","--runtime-port","18782"]),0)
            kwargs=run.call_args.kwargs
            self.assertIsInstance(kwargs["cloud_dispatch"],CloudClient)
            self.assertIsNotNone(kwargs["runtime_dispatch"])
        with patch("standalone_live.run_live",return_value=0) as run:
            self.assertEqual(main(["--neural","--live"]),0)
            self.assertNotIn("cloud_dispatch",run.call_args.kwargs)

    def test_client_loopback_integration_with_simulated_observation(self):
        from standalone_cli import connected
        from standalone_client_cloud_transport import cloud_transport
        from standalone_cloud_verification import CloudVerifier, CloudObservation
        from time import monotonic, sleep
        delivery=Mock()
        desc=issue(deliver=delivery,clock=lambda:1000)
        secret=delivery.call_args.args[0]
        credential=parse_descriptor(desc,clock=lambda:1000)
        verifier=CloudVerifier(None)
        with patch.object(verifier,"verify_client",return_value=CloudObservation("inference verified",125,"Groq")) as probe:
            with cloud_transport(credential=credential,verifier=verifier,clock=lambda:1000) as port:
                client=CloudClient(port,lambda:secret,connected)
                self.assertIn("running",client("verify").text)
                deadline=monotonic()+2
                while monotonic()<deadline:
                    observed=client("result")
                    if "inference verified" in observed.text:
                        break
                    sleep(.025)
                self.assertIn(("SUCCESS","│ Cloud verification: inference verified"),cloud_verification_rows(observed))
                probe.assert_called_once()
