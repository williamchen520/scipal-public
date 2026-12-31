"""P0.17 Model Gateway policy wrapper.

The gateway is the single place that decides whether model input may leave the
local/controlled environment. The default is local-only: cloud providers are
disabled unless SCIPAL_MODEL_GATEWAY_LOCAL_ONLY=0, and cloud calls additionally
require data_class=public plus an exportable license/source decision.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from services.llm.export_policy import is_cloud, require_exportable
from services.security.prompt_guard import assess_prompt_injection, redact_secrets
from services.security.pseudonymization import IDENTIFIER_FIELDS, Pseudonymizer

DATA_CLASSES = {"public", "internal", "sensitive", "raw", "phi", "unknown"}
CLOUD_DATA_CLASSES = {"public"}
FORBIDDEN_MODEL_DATA_CLASSES = {"raw", "sensitive", "phi"}
IDENTIFIER_FIELD_RE = re.compile(
    r"(?i)[\"']?(?:"
    + "|".join(sorted(IDENTIFIER_FIELDS))
    + r")[\"']?\s*[:=]"
)


class ModelGatewayError(PermissionError):
    def __init__(self, message: str, code: str = "egress_denied") -> None:
        super().__init__(message)
        self.code = code


class ModelGateway:
    def __init__(
        self,
        client: Any,
        *,
        data_class: str = "unknown",
        local_only: bool | None = None,
        pseudonymizer: Any = None,
        study_id: str = "",
    ) -> None:
        if data_class not in DATA_CLASSES:
            raise ModelGatewayError(f"invalid data_class: {data_class!r}", "invalid_data_class")
        self.client = client
        self.data_class = data_class
        if local_only is None:
            local_only = os.environ.get("SCIPAL_MODEL_GATEWAY_LOCAL_ONLY", "1") != "0"
        self.local_only = bool(local_only)
        if pseudonymizer is None and os.environ.get("SCIPAL_PSEUDONYM_KEY"):
            pseudonymizer = Pseudonymizer()
        self.pseudonymizer = pseudonymizer
        self.pseudonym_study_id = (
            study_id
            or os.environ.get("SCIPAL_PSEUDONYM_STUDY_ID", "")
            or "default"
        )
        raw_pattern = os.environ.get("SCIPAL_PSEUDONYM_TEXT_PATTERN", "").strip()
        try:
            self.pseudonym_extra_pattern = (
                re.compile(raw_pattern) if raw_pattern else None
            )
        except re.error as exc:
            raise ModelGatewayError(
                f"invalid SCIPAL_PSEUDONYM_TEXT_PATTERN: {exc}",
                "invalid_pseudonym_pattern",
            ) from exc
        raw_known = os.environ.get("SCIPAL_PSEUDONYM_KNOWN_IDS", "").strip()
        self.pseudonym_known_ids: tuple[str, ...] = ()
        if raw_known:
            try:
                parsed_known = json.loads(raw_known)
            except ValueError as exc:
                raise ModelGatewayError(
                    "SCIPAL_PSEUDONYM_KNOWN_IDS must be a JSON array",
                    "invalid_pseudonym_known_ids",
                ) from exc
            if not isinstance(parsed_known, list):
                raise ModelGatewayError(
                    "SCIPAL_PSEUDONYM_KNOWN_IDS must be a JSON array",
                    "invalid_pseudonym_known_ids",
                )
            self.pseudonym_known_ids = tuple(
                str(item) for item in parsed_known if str(item).strip()
            )

    @property
    def provider(self) -> str:
        return str(getattr(self.client, "provider", "") or "")

    @property
    def model(self) -> str:
        return str(getattr(self.client, "model", "") or "")

    @property
    def host(self) -> str:
        return str(getattr(self.client, "host", "") or "")

    def is_available(self) -> bool:
        return bool(self.client.is_available())

    def list_models(self) -> list[str]:
        return list(self.client.list_models())

    def __getattr__(self, name: str) -> Any:
        return getattr(self.client, name)

    def _check_egress(
        self,
        data_class: str,
        license_value: str,
        source: str,
        confirmed: bool,
    ) -> None:
        if data_class not in DATA_CLASSES:
            raise ModelGatewayError(f"invalid data_class: {data_class!r}", "invalid_data_class")
        if data_class in FORBIDDEN_MODEL_DATA_CLASSES:
            raise ModelGatewayError(
                f"model input denied for data_class={data_class}",
                "data_class_denied",
            )
        cloud = is_cloud(self.provider, self.host)
        if cloud and self.local_only:
            raise ModelGatewayError(
                "cloud model provider is disabled in local-only mode",
                "local_only",
            )
        if not cloud:
            return
        if data_class not in CLOUD_DATA_CLASSES:
            raise ModelGatewayError(
                f"cloud model egress denied for data_class={data_class}",
                "data_class_denied",
            )
        try:
            require_exportable(license_value, source=source, confirmed=confirmed)
        except PermissionError as exc:
            raise ModelGatewayError(str(exc), "license_not_exportable") from exc

    @staticmethod
    def _check_model_input(
        system_prompt: str,
        user_prompt: str,
        *,
        deidentified: bool,
    ) -> None:
        if deidentified:
            return
        if IDENTIFIER_FIELD_RE.search(system_prompt or "") or IDENTIFIER_FIELD_RE.search(
            user_prompt or ""
        ):
            raise ModelGatewayError(
                "raw identifier field in model input; use chat_record/allowlist",
                "raw_identifier_in_model_input",
            )

    @staticmethod
    def _guard_prompts(
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[str, str]:
        """Redact secrets and block high-risk prompt injection at the LLM boundary."""
        system_prompt = redact_secrets(system_prompt)
        user_prompt = redact_secrets(user_prompt)
        risk = assess_prompt_injection(system_prompt + "\n" + user_prompt)
        if risk["blocked"]:
            raise ModelGatewayError(
                "prompt injection signal detected: " + ", ".join(risk["reasons"]),
                "prompt_injection_blocked",
            )
        return system_prompt, user_prompt

    def _pseudonymize_prompts(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[str, str]:
        if self.pseudonymizer is None:
            return system_prompt, user_prompt
        return (
            self.pseudonymizer.pseudonymize_text(
                system_prompt,
                study_id=self.pseudonym_study_id,
                extra_pattern=self.pseudonym_extra_pattern,
                known_identifiers=self.pseudonym_known_ids,
            ),
            self.pseudonymizer.pseudonymize_text(
                user_prompt,
                study_id=self.pseudonym_study_id,
                extra_pattern=self.pseudonym_extra_pattern,
                known_identifiers=self.pseudonym_known_ids,
            ),
        )

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        data_class: str = "",
        license_value: str = "",
        source: str = "",
        confirmed: bool = False,
        deidentified: bool = False,
        temperature: float | None = None,
    ) -> str:
        value = data_class or self.data_class
        self._check_egress(value, license_value, source, confirmed)
        system_prompt, user_prompt = self._pseudonymize_prompts(
            system_prompt, user_prompt
        )
        self._check_model_input(
            system_prompt, user_prompt, deidentified=deidentified
        )
        system_prompt, user_prompt = self._guard_prompts(
            system_prompt, user_prompt
        )
        return self.client.chat(
            system_prompt,
            user_prompt,
            license_value=license_value,
            source=source,
            temperature=temperature,
        )

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        data_class: str = "",
        license_value: str = "",
        source: str = "",
        confirmed: bool = False,
        deidentified: bool = False,
        temperature: float | None = None,
    ) -> Any:
        value = data_class or self.data_class
        self._check_egress(value, license_value, source, confirmed)
        system_prompt, user_prompt = self._pseudonymize_prompts(
            system_prompt, user_prompt
        )
        self._check_model_input(
            system_prompt, user_prompt, deidentified=deidentified
        )
        system_prompt, user_prompt = self._guard_prompts(
            system_prompt, user_prompt
        )
        return self.client.chat_json(system_prompt, user_prompt, temperature=temperature)

    def chat_record(
        self,
        system_prompt: str,
        record: dict[str, Any],
        *,
        study_id: str,
        allowed_fields: list[str] | tuple[str, ...],
        pseudonymizer: Any,
        data_class: str = "internal",
        license_value: str = "",
        source: str = "",
        confirmed: bool = False,
        temperature: float | None = None,
    ) -> str:
        """Deidentify a structured record, then send only the allowlist view."""
        if pseudonymizer is None:
            raise ModelGatewayError(
                "pseudonymizer is required for structured model input",
                "pseudonymizer_required",
            )
        payload = pseudonymizer.deidentify_record(
            record, study_id=study_id, allowed_fields=allowed_fields,
        )
        return self.chat(
            system_prompt,
            json.dumps(payload, ensure_ascii=False, sort_keys=True),
            data_class=data_class,
            license_value=license_value,
            source=source,
            confirmed=confirmed,
            deidentified=True,
            temperature=temperature,
        )

    def audit_metadata(
        self,
        *,
        run_id: str = "",
        plugin_id: str = "",
        data_class: str = "",
        status: str = "",
        token_count: int | None = None,
        pseudonym_key_version: str = "",
    ) -> dict[str, Any]:
        """Safe metadata for INV-P6; never includes prompt, key, or raw IDs."""
        return {
            "provider": self.provider,
            "model": self.model,
            "local_only": self.local_only,
            "data_class": data_class or self.data_class,
            "run_id": run_id,
            "plugin_id": plugin_id,
            "pseudonym_key_version": pseudonym_key_version,
            "status": status,
            "token_count": token_count,
        }
