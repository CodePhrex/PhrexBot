import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from standalone_client_cloud_config import parse_cloud_configuration, configuration_observation
from standalone_client_cloud_credentials import issue
from standalone_client_cloud_preflight import assess_cloud_package, SERVICE_MODULES, CLIENT_MODULES


class CloudPreflightTests(unittest.TestCase):
    def setUp(self):
        self.delivery=Mock()
        self.descriptor=issue(deliver=self.delivery,clock=lambda:1000,lifetime=300)
        self.env={"PHREX_STANDALONE_CLOUD_ENABLED":"true","PHREX_CLOUD_ENABLED":"true",
                  "PHREX_STANDALONE_CLOUD_PORT":"18790",
                  "PHREX_STANDALONE_CLOUD_DESCRIPTOR":json.dumps(self.descriptor)}

    def test_valid_settings_only_not_readiness(self):
        self.assertEqual(configuration_observation(self.env,clock=lambda:1000),
                         {"configuration":"valid static settings","credential_remaining_seconds":300})
        settings=parse_cloud_configuration(self.env,clock=lambda:1000)
        self.assertNotIn(self.descriptor["digest"],repr(settings))

    def test_invalid_expired_and_disabled(self):
        self.assertEqual(configuration_observation({},clock=lambda:1000)["configuration"],"disabled")
        self.assertEqual(configuration_observation(self.env,clock=lambda:1300)["configuration"],"invalid or expired")
        for port in ("0","65536","invalid"):
            self.env["PHREX_STANDALONE_CLOUD_PORT"]=port
            self.assertEqual(configuration_observation(self.env,clock=lambda:1000)["configuration"],"invalid or expired")

    def test_no_secrets_in_report_and_missing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            report=assess_cloud_package(service_root=Path(folder).resolve(),env=self.env,clock=lambda:1000)
        self.assertEqual(report["service_package"]["state"],"incomplete")
        self.assertEqual(report["client_package"]["state"],"not assessed")
        self.assertEqual(report["live_inference"],"not assessed")
        self.assertFalse(report["installation_authorized"])
        self.assertNotIn(self.descriptor["digest"],repr(report))
        self.assertNotIn(self.delivery.call_args.args[0],repr(report))

    def test_package_roles_and_file_presence(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            service,client=root/"service",root/"client"
            service.mkdir()
            client.mkdir()
            for name in SERVICE_MODULES:
                (service/name).touch()
            for name in CLIENT_MODULES:
                (client/name).touch()
            report=assess_cloud_package(service_root=service,client_root=client)
            self.assertEqual(report["service_package"]["state"],"required files present")
            self.assertEqual(report["client_package"]["state"],"required files present")
            self.assertEqual(report["package_integrity"],"not assessed")
            self.assertEqual(report["runtime_registration"],"not assessed")
            self.assertFalse(report["installation_authorized"])
            (client/"standalone_client_cloud_client.py").unlink()
            self.assertEqual(assess_cloud_package(service_root=service,client_root=client)["client_package"]["missing"],
                             ["standalone_client_cloud_client.py"])

    def test_relative_path_rejected(self):
        with self.assertRaises(ValueError):
            assess_cloud_package(service_root="relative")

    def test_service_dotenv_preserves_typed_descriptor(self):
        from service_config import REQUIRED
        from service_entry import prepare_environment
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            settings=dict.fromkeys(REQUIRED,"fixture") | self.env
            (root/".env").write_text("\n".join(f"{k}={v}" for k,v in settings.items())+"\n",encoding="utf-8")
            env=prepare_environment({"PHREX_DATA_ROOT":str(root)})
            self.assertEqual(configuration_observation(env,clock=lambda:1000)["configuration"],
                             "valid static settings")

    def test_windows_inventory_matches_service_cloud_subset(self):
        script=(Path(__file__).resolve().parents[1]/"deploy"/"windows"/"Test-PhrexServiceDeployment.ps1").read_text()
        for name in SERVICE_MODULES:
            self.assertIn("'app\\"+name+"'",script)
        self.assertIn("InstallationAuthorized = $false",script)

    def test_cli_package_only_never_claims_readiness(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from standalone_client_cloud_preflight import main
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()) as sink:
            self.assertEqual(main(["--service-root",str(Path(folder).resolve())]),1)
            report=json.loads(sink.getvalue())
        self.assertEqual(report["configuration"],"not assessed")
        self.assertEqual(report["live_inference"],"not assessed")
        self.assertFalse(report["installation_authorized"])
