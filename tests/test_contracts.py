"""Unit tests for the response contracts (no database, no models)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from contracts import (
    AppError,
    Conflict,
    ErrorKind,
    InternalError,
    InvalidInput,
    NotFound,
    UpstreamTimeout,
    fail,
    from_exception,
    is_ok,
    ok,
)
from contracts.envelope import SCHEMA_VERSION
from services.runtime.data_contracts import (
    DataContractError,
    inspect_format,
    migrate_contract,
    validate_contract,
    validate_file_contract,
)
from services.runtime.execution_api_contract import (
    ExecutionApiError,
    migrate_request,
    negotiate_api_version,
    validate_request,
    validate_response,
)
from services.runtime.external_execution import adapt_execution_request


class EnvelopeTests(unittest.TestCase):
    def test_ok_shape(self) -> None:
        env = ok({"count": 3})
        self.assertEqual(
            set(env), {"schema_version", "ok", "data", "error", "context"}
        )
        self.assertEqual(env["schema_version"], SCHEMA_VERSION)
        self.assertTrue(env["ok"])
        self.assertEqual(env["data"], {"count": 3})
        self.assertIsNone(env["error"])
        self.assertTrue(is_ok(env))

    def test_ok_context_drops_none(self) -> None:
        env = ok(None, run_id="r1", elapsed_ms=None)
        self.assertEqual(env["context"], {"run_id": "r1"})

    def test_fail_from_app_error(self) -> None:
        env = fail(NotFound("paper not found", source="research.db"))
        self.assertFalse(env["ok"])
        self.assertIsNone(env["data"])
        self.assertEqual(env["error"]["kind"], "not_found")
        self.assertEqual(env["error"]["source"], "research.db")
        self.assertFalse(env["error"]["retryable"])

    def test_fail_accepts_mapping(self) -> None:
        env = fail({"kind": "conflict", "message": "duplicate"})
        self.assertEqual(env["error"]["kind"], "conflict")

    def test_fail_rejects_unknown_kind(self) -> None:
        with self.assertRaises(ValueError):
            fail({"kind": "boom", "message": "x"})

    def test_envelope_is_json_serializable(self) -> None:
        json.dumps(ok({"a": 1}, run_id="r1"))


class ErrorTests(unittest.TestCase):
    def test_status_mapping(self) -> None:
        self.assertEqual(NotFound("x").status, 404)
        self.assertEqual(InvalidInput("x").status, 400)
        self.assertEqual(Conflict("x").status, 409)
        self.assertEqual(UpstreamTimeout("x").status, 504)
        self.assertEqual(InternalError().status, 500)

    def test_retryable_defaults(self) -> None:
        self.assertTrue(UpstreamTimeout("x").retryable)
        self.assertFalse(NotFound("x").retryable)
        self.assertFalse(UpstreamTimeout("x", retryable=False).retryable)

    def test_from_exception_passthrough(self) -> None:
        original = NotFound("x")
        self.assertIs(from_exception(original), original)

    def test_from_exception_mapping(self) -> None:
        self.assertEqual(from_exception(ValueError("bad")).kind, ErrorKind.INVALID_INPUT)
        self.assertEqual(from_exception(TimeoutError()).kind, ErrorKind.TIMEOUT)
        self.assertEqual(from_exception(RuntimeError("boom")).kind, ErrorKind.INTERNAL)

    def test_generic_exception_hides_message(self) -> None:
        err = from_exception(RuntimeError("secret path C:/x"))
        self.assertNotIn("secret", err.message)
        self.assertIsInstance(err.__cause__, RuntimeError)

    def test_payload_has_no_cause(self) -> None:
        payload = AppError(ErrorKind.INTERNAL, "boom", cause=RuntimeError("x")).to_payload()
        self.assertNotIn("cause", payload)


class ExternalExecutionContractTests(unittest.TestCase):
    def _contract(self, **overrides):
        value = {
            "contract_version": "1.0",
            "format": "vcf",
            "uri": "sample.vcf",
            "checksum": "sha256:" + "a" * 64,
            "metadata": {"genome_build": "GRCh38", "sample_count": 2},
        }
        value.update(overrides)
        return value

    def test_data_contract_validation_and_migration(self):
        contract = validate_contract(self._contract())
        self.assertEqual(contract["format"], "vcf")
        migrated = migrate_contract(self._contract())
        self.assertEqual(migrated["contract_version"], "1.1")
        with self.assertRaises(DataContractError):
            validate_contract(self._contract(checksum="md5:bad"))
        with self.assertRaises(DataContractError):
            migrate_contract(self._contract(contract_version="2.0"))

    def test_execution_request_validates_inputs_and_version(self):
        request = {
            "api_version": "v1",
            "workspace_id": "ws_1",
            "run_id": "run_1",
            "idempotency_key": "idem_1",
            "inputs": [self._contract(artifact_id="a1")],
        }
        validated = validate_request(request)
        self.assertEqual(validated["api_version"], "execution-api/v1")
        self.assertEqual(negotiate_api_version("1"), "execution-api/v1")
        with self.assertRaises(ExecutionApiError) as ctx:
            validate_request({**request, "api_version": "execution-api/v2"})
        self.assertEqual(ctx.exception.code, "unsupported_api_version")
        with self.assertRaises(ExecutionApiError) as ctx:
            validate_request({**request, "inputs": [self._contract(checksum="bad")]})
        self.assertEqual(ctx.exception.code, "invalid_data_contract")

    def test_execution_response_and_legacy_request_migration(self):
        response = validate_response({
            "api_version": "v1",
            "run_id": "run_1",
            "status": "completed",
            "receipt": {"runner_job_id": "job_1"},
        })
        self.assertEqual(response["api_version"], "execution-api/v1")
        legacy = migrate_request({
            "workspace_id": "ws_1",
            "run_id": "run_1",
            "idempotency_key": "idem_1",
            "inputs": [self._contract(artifact_id="a1")],
        })
        self.assertEqual(legacy["api_version"], "execution-api/v1")

    def test_file_contract_rejects_bad_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "sample.vcf"
            good.write_text("##fileformat=VCFv4.2\n#CHROM\tPOS\n", encoding="utf-8")
            bad = root / "bad.vcf"
            bad.write_text("not a vcf", encoding="utf-8")
            contract = self._contract(uri="sample.vcf")
            self.assertEqual(validate_file_contract(contract, root=tmp)["format"], "vcf")
            with self.assertRaises(DataContractError) as ctx:
                validate_file_contract({**contract, "uri": "bad.vcf"}, root=tmp)
            self.assertEqual(ctx.exception.code, "invalid_data_file")
            with self.assertRaises(DataContractError):
                inspect_format(good, "bam")

    def test_external_execution_adapter_maps_to_bio_run_payload(self):
        adapted = adapt_execution_request({
            "api_version": "v1",
            "workspace_id": "ws_1",
            "run_id": "external_run_1",
            "idempotency_key": "idem_ext_1",
            "tool": {"tool_id": "t1", "tool_version": "1.0.0"},
            "parameters": {"min_genes": 10},
            "inputs": [self._contract(artifact_id="a1")],
        }, workspace_id="ws_1")
        payload = adapted["bio_run_payload"]
        self.assertEqual(payload["tool_id"], "t1")
        self.assertEqual(payload["tool_version"], "1.0.0")
        self.assertEqual(payload["input_artifact_refs"][0]["artifact_id"], "a1")
        self.assertEqual(payload["input_artifact_refs"][0]["sha256"], "a" * 64)
        self.assertEqual(payload["correlation_id"], "external_run_1")

    def test_external_execution_adapter_rejects_reserved_fields(self):
        base = {
            "api_version": "v1",
            "workspace_id": "ws_1",
            "run_id": "external_run_reserved",
            "idempotency_key": "idem_reserved",
            "tool": {"tool_id": "t1", "tool_version": "1.0.0"},
            "inputs": [self._contract(artifact_id="a1")],
        }
        for field, value in (
            ("priority", 0),
            ("output_contract", {"format": "vcf"}),
        ):
            with self.assertRaises(ExecutionApiError) as ctx:
                adapt_execution_request({**base, field: value}, workspace_id="ws_1")
            self.assertEqual(ctx.exception.code, "unsupported_execution_field")


class FlaskBindingTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from flask import Flask
        except ImportError:  # pragma: no cover
            self.skipTest("flask not installed")
        from contracts.flask_binding import register_error_handlers

        self.app = Flask(__name__)
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        register_error_handlers(self.app)

        @self.app.get("/missing")
        def missing():
            raise NotFound("paper not found")

        @self.app.get("/bad")
        def bad():
            raise ValueError("bad parameter")

        @self.app.get("/crash")
        def crash():
            raise RuntimeError("secret internals")

        @self.app.get("/boom")
        def boom():
            raise Conflict("duplicate")

        self.client = self.app.test_client()

    def test_not_found(self) -> None:
        resp = self.client.get("/missing")
        self.assertEqual(resp.status_code, 404)
        body = resp.get_json()
        self.assertFalse(body["ok"])
        self.assertEqual(body["error"]["kind"], "not_found")

    def test_invalid_value(self) -> None:
        resp = self.client.get("/bad")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"]["kind"], "invalid_input")

    def test_unexpected_hides_details(self) -> None:
        resp = self.client.get("/crash")
        self.assertEqual(resp.status_code, 500)
        body = resp.get_json()
        self.assertEqual(body["error"]["message"], "Internal error")
        self.assertNotIn("secret", json.dumps(body))

    def test_conflict(self) -> None:
        resp = self.client.get("/boom")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.get_json()["error"]["kind"], "conflict")

    def test_unknown_route_uses_http_mapping(self) -> None:
        resp = self.client.get("/nope")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["error"]["kind"], "not_found")


if __name__ == "__main__":
    unittest.main()
