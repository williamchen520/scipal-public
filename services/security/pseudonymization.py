"""P0.18 per-study pseudonymization and controlled mapping vault.

The mapping vault stores real IDs only in a dedicated table and is never
exposed through HTTP, logs, audit envelopes, or model inputs. Pseudonyms are
keyed HMAC-SHA256 values derived per study, never a keyless hash.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Any, Callable, Iterable, Mapping

from services.db.pg_pool import core_connection

IDENTIFIER_FIELDS = {
    "sample_id", "sample_name", "subject_id", "group_id", "group_name",
}
IDENTIFIER_TOKEN_RE = re.compile(
    r"(?i)\b(?:sample|subject|patient|participant|pat|subj)[-_]"
    r"(?!(?:id|name|group)\b)[A-Za-z0-9][A-Za-z0-9_-]{0,40}\b"
)


class PseudonymizationError(ValueError):
    def __init__(self, message: str, code: str = "pseudonymization_error") -> None:
        super().__init__(message)
        self.code = code


class Pseudonymizer:
    def __init__(self, master_key: str | bytes | None = None, *, key_version: str = "") -> None:
        value = os.environ.get("SCIPAL_PSEUDONYM_KEY", "") if master_key is None else master_key
        if not value:
            raise PseudonymizationError(
                "SCIPAL_PSEUDONYM_KEY is required; refusing keyless pseudonymization",
                "missing_key",
            )
        self._key = value.encode("utf-8") if isinstance(value, str) else value
        self.key_version = key_version or os.environ.get("SCIPAL_PSEUDONYM_KEY_VERSION", "v1")

    def _study_key(self, study_id: str) -> bytes:
        return hmac.new(
            self._key, f"study:{study_id}".encode("utf-8"), hashlib.sha256
        ).digest()

    def pseudonymize(self, study_id: str, sample_id: str) -> str:
        study = str(study_id or "").strip()
        sample = str(sample_id or "").strip()
        if not study or not sample:
            raise PseudonymizationError("study_id and sample_id are required", "invalid_identifier")
        digest = hmac.new(
            self._study_key(study), sample.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return "psn_" + digest[:32]

    def deidentify_record(
        self,
        record: Mapping[str, Any],
        *,
        study_id: str,
        allowed_fields: Iterable[str],
        identifier_fields: Iterable[str] | None = None,
    ) -> dict[str, Any]:
        """Return a flat model-input allowlist projection with pseudonyms."""
        identifiers = set(identifier_fields or IDENTIFIER_FIELDS)
        output: dict[str, Any] = {}
        for field in sorted(set(allowed_fields)):
            if field not in record:
                continue
            value = record[field]
            if field in identifiers:
                if isinstance(value, (list, tuple)):
                    output[field] = [
                        self.pseudonymize(study_id, str(item)) for item in value
                    ]
                else:
                    output[field] = self.pseudonymize(study_id, str(value))
            else:
                output[field] = value
        return output

    def pseudonymize_text(
        self,
        text: str,
        *,
        study_id: str,
        pattern: re.Pattern[str] | None = None,
        extra_pattern: re.Pattern[str] | str | None = None,
        known_identifiers: Iterable[str] | None = None,
    ) -> str:
        """Replace identifier-like tokens in free text with keyed pseudonyms."""
        patterns = [pattern or IDENTIFIER_TOKEN_RE]
        if extra_pattern:
            patterns.append(
                extra_pattern
                if isinstance(extra_pattern, re.Pattern)
                else re.compile(extra_pattern)
            )
        value = str(text or "")
        known = sorted(
            {str(item) for item in (known_identifiers or ()) if str(item)},
            key=len,
            reverse=True,
        )
        for identifier in known:
            token = re.compile(
                rf"(?<![A-Za-z0-9_.-]){re.escape(identifier)}(?![A-Za-z0-9_.-])"
            )
            value = token.sub(
                self.pseudonymize(study_id, identifier), value
            )
        for regex in patterns:
            value = regex.sub(
                lambda match: self.pseudonymize(study_id, match.group(0)),
                value,
            )
        return value


class MappingVault:
    """Controlled real-ID <-> pseudonym mapping store.

    No route, audit payload, or model input should import or expose this table.
    """

    def __init__(self, connection_factory: Callable[[], Any] | None = None) -> None:
        self.connection_factory = connection_factory

    def _connection(self) -> Any:
        return (self.connection_factory or core_connection)()

    def record(
        self,
        workspace_id: str,
        study_id: str,
        sample_id: str,
        pseudonym_id: str,
    ) -> None:
        connection = self._connection()
        try:
            connection.execute(
                """
                INSERT INTO security.sample_pseudonym_vault
                  (workspace_id,study_id,pseudonym_id,sample_id)
                VALUES (%s,%s,%s,%s)
                ON CONFLICT (workspace_id, study_id, pseudonym_id) DO NOTHING
                """,
                (workspace_id, study_id, pseudonym_id, sample_id),
            )
            connection.commit()
        finally:
            connection.close()

    def resolve(
        self,
        workspace_id: str,
        study_id: str,
        pseudonym_id: str,
    ) -> str:
        connection = self._connection()
        try:
            row = connection.execute(
                "SELECT sample_id FROM security.sample_pseudonym_vault "
                "WHERE workspace_id=%s AND study_id=%s AND pseudonym_id=%s",
                (workspace_id, study_id, pseudonym_id),
            ).fetchone()
            return str(row["sample_id"]) if row else ""
        finally:
            connection.close()
