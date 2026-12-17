"""P0.17 Model Gateway policy wrapper.

The gateway is the single place that decides whether model input may leave the
local/controlled environment. The default is local-only: cloud providers are
disabled unless SCIPAL_MODEL_GATEWAY_LOCAL_ONLY=0, and cloud calls additionally
require data_class=public plus an exportable license/source decision.
"""
from __future__ import annotations

import os
from typing import Any

from services.llm.export_policy import is_cloud, require_exportable

DATA_CLASSES = {"public", "internal", "sensitive", "raw", "phi", "unknown"}
CLOUD_DATA_CLASSES = {"public"}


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
    ) -> None:
        if data_class not in DATA_CLASSES:
            raise ModelGatewayError(f"invalid data_class: {data_class!r}", "invalid_data_class")
        self.client = client
        self.data_class = data_class
        if local_only is None:
            local_only = os.environ.get("SCIPAL_MODEL_GATEWAY_LOCAL_ONLY", "1") != "0"
        self.local_only = bool(local_only)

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
        cloud = is_cloud(self.provider)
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

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        data_class: str = "",
        license_value: str = "",
        source: str = "",
        confirmed: bool = False,
        temperature: float | None = None,
    ) -> str:
        value = data_class or self.data_class
        self._check_egress(value, license_value, source, confirmed)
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
        temperature: float | None = None,
    ) -> Any:
        value = data_class or self.data_class
        self._check_egress(value, license_value, source, confirmed)
        return self.client.chat_json(system_prompt, user_prompt, temperature=temperature)
