"""E11 data contracts for external execution inputs.

Contracts are JSON Schema objects for BAM, VCF, AnnData and Seurat references.
File-header validation is deliberately lightweight and runs before execution.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

try:
    import jsonschema
except ImportError:  # pragma: no cover - runtime dependency is installed in CI
    jsonschema = None  # type: ignore[assignment]

SCHEMA_VERSION = "1.1"
SUPPORTED_MAJOR = 1
FORMATS = ("bam", "vcf", "anndata", "seurat")
HDF5_MAGIC = b"\x89HDF\r\n\x1a\n"
GZIP_MAGIC = b"\x1f\x8b"

DATA_CONTRACT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["contract_version", "format", "uri", "checksum"],
    "properties": {
        "contract_version": {"type": "string", "pattern": r"^[0-9]+\.[0-9]+$"},
        "format": {"type": "string", "enum": list(FORMATS)},
        "uri": {"type": "string", "minLength": 1},
        "checksum": {"type": "string", "pattern": r"^sha256:[0-9a-f]{64}$"},
        "media_type": {"type": "string"},
        "size_bytes": {"type": "integer", "minimum": 0},
        "metadata": {"type": "object"},
        "artifact_id": {"type": "string"},
    },
}

FORMAT_METADATA_SCHEMAS: dict[str, dict[str, Any]] = {
    "bam": {
        "type": "object",
        "properties": {
            "reference": {"type": "string"},
            "sort_order": {"type": "string", "enum": ["coordinate", "queryname", "unsorted"]},
        },
    },
    "vcf": {
        "type": "object",
        "properties": {
            "genome_build": {"type": "string"},
            "sample_count": {"type": "integer", "minimum": 0},
        },
    },
    "anndata": {
        "type": "object",
        "properties": {
            "n_obs": {"type": "integer", "minimum": 0},
            "n_vars": {"type": "integer", "minimum": 0},
        },
    },
    "seurat": {
        "type": "object",
        "properties": {
            "assay": {"type": "string"},
            "n_cells": {"type": "integer", "minimum": 0},
        },
    },
}


class DataContractError(ValueError):
    def __init__(self, message: str, code: str = "invalid_data_contract") -> None:
        super().__init__(message)
        self.code = code


def _validate_schema(instance: dict[str, Any], schema: dict[str, Any], code: str) -> None:
    if jsonschema is None:
        raise DataContractError("jsonschema is unavailable", "jsonschema_unavailable")
    try:
        jsonschema.validate(instance=instance, schema=schema)
    except jsonschema.ValidationError as exc:
        raise DataContractError(str(exc.message)[:500], code) from exc


def _major(version: str) -> int:
    try:
        return int(str(version).split(".", 1)[0])
    except (TypeError, ValueError) as exc:
        raise DataContractError(f"invalid contract_version: {version!r}", "invalid_contract_version") from exc


def version_supported(version: str) -> bool:
    try:
        return _major(version) == SUPPORTED_MAJOR
    except DataContractError:
        return False


def validate_contract(contract: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(contract, dict):
        raise DataContractError("data contract must be an object")
    _validate_schema(contract, DATA_CONTRACT_SCHEMA, "invalid_data_contract")
    if not version_supported(str(contract.get("contract_version") or "")):
        raise DataContractError("unsupported data contract version", "unsupported_contract_version")
    fmt = str(contract.get("format") or "")
    metadata = contract.get("metadata")
    if isinstance(metadata, dict):
        _validate_schema(metadata, FORMAT_METADATA_SCHEMAS[fmt], "invalid_data_metadata")
    return dict(contract)


def migrate_contract(contract: dict[str, Any]) -> dict[str, Any]:
    """Normalize a compatible major-1 contract to the current minor version."""
    if not isinstance(contract, dict):
        raise DataContractError("data contract must be an object")
    value = dict(contract)
    version = str(value.get("contract_version") or "")
    if not version_supported(version):
        raise DataContractError("unsupported data contract version", "unsupported_contract_version")
    if version != SCHEMA_VERSION:
        value["contract_version"] = SCHEMA_VERSION
    return validate_contract(value)


def _file_path(uri: str, root: str | None = None) -> Path:
    raw = str(uri or "")
    if raw.startswith("file://"):
        raw = raw[7:]
    path = Path(raw)
    if root is not None and not path.is_absolute():
        path = Path(root) / path
    return path


def inspect_format(path: str | Path, format: str) -> None:
    fmt = str(format or "").strip().lower()
    target = Path(path)
    if not target.is_file():
        raise DataContractError(f"data file not found: {target}", "data_file_not_found")
    try:
        if fmt == "bam":
            with gzip.open(target, "rb") as handle:
                if handle.read(4) != b"BAM\x01":
                    raise DataContractError("file is not a BAM stream", "invalid_data_file")
            return
        if fmt == "vcf":
            opener = gzip.open if target.suffix == ".gz" else open
            with opener(target, "rt", encoding="utf-8", errors="replace") as handle:
                if not handle.readline().startswith("##fileformat=VCF"):
                    raise DataContractError("file is not a VCF stream", "invalid_data_file")
            return
        if fmt == "anndata":
            if target.suffix.lower() != ".h5ad":
                raise DataContractError("AnnData contract requires .h5ad", "invalid_data_file")
            with target.open("rb") as handle:
                if handle.read(8) != HDF5_MAGIC:
                    raise DataContractError("file is not an HDF5 AnnData file", "invalid_data_file")
            return
        if fmt == "seurat":
            with target.open("rb") as handle:
                head = handle.read(8)
            if target.suffix.lower() == ".h5seurat":
                if head != HDF5_MAGIC:
                    raise DataContractError("file is not an HDF5 Seurat file", "invalid_data_file")
            elif target.suffix.lower() == ".rds" and head.startswith(GZIP_MAGIC):
                return
            else:
                raise DataContractError("Seurat contract requires .rds or .h5seurat", "invalid_data_file")
            return
        raise DataContractError(f"unsupported data format: {fmt}", "unsupported_data_format")
    except OSError as exc:
        raise DataContractError(str(exc)[:500], "data_file_unreadable") from exc


def validate_file_contract(
    contract: dict[str, Any], *, root: str | None = None,
) -> dict[str, Any]:
    normalized = validate_contract(contract)
    inspect_format(_file_path(str(normalized["uri"]), root), str(normalized["format"]))
    return normalized


def canonical_contract(contract: dict[str, Any]) -> str:
    return json.dumps(validate_contract(contract), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
