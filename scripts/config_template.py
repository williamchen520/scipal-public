"""P0.2: validate the env template and generate a local .env safely."""
from __future__ import annotations

import argparse
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / ".env.example"
REQUIRED_KEYS = {
    "SCIPAL_SECRET_KEY", "SCIPAL_URL_SECRET",
    "SCIPAL_AUDIT_HMAC_KEY",
    "SCIPAL_LLM_PROVIDER", "SCIPAL_LLM_HOST", "SCIPAL_LLM_MODEL",
    "SCIPAL_DATA_DIR", "SCIPAL_DOCUMENTS_DIR", "SCIPAL_XML_DIR",
    "SCIPAL_LOGS_DIR", "SCIPAL_MODELS_DIR", "SCIPAL_DB_PATH",
    "SCIPAL_CHROMA_PATH", "SCIPAL_RAG_SIGNING_KEY",
    "SCIPAL_MODEL_GATEWAY_LOCAL_ONLY", "SCIPAL_MODEL_DATA_CLASS",
    "SCIPAL_PSEUDONYM_KEY", "SCIPAL_PSEUDONYM_KEY_VERSION",
}
SECRET_KEYS = {
    "SCIPAL_SECRET_KEY", "SCIPAL_URL_SECRET", "SCIPAL_LLM_API_KEY",
    "SCIPAL_PROTOCOLS_IO_TOKEN", "SCIPAL_CODE_READ_DSN",
    "SCIPAL_HPC_TES_TOKEN", "SCIPAL_PSEUDONYM_KEY", "SCIPAL_AUDIT_HMAC_KEY",
}
PLACEHOLDER_PREFIXES = (
    "replace-with", "sk-your", "your-", "change-me",
)
ENV_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
GENERATED_KEYS = {
    "SCIPAL_SECRET_KEY", "SCIPAL_URL_SECRET", "SCIPAL_PSEUDONYM_KEY",
    "SCIPAL_AUDIT_HMAC_KEY",
}


def parse_template(path: Path = TEMPLATE) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ENV_LINE.match(line.strip())
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def check_template(path: Path = TEMPLATE) -> list[str]:
    values = parse_template(path)
    errors = [f"missing required env: {key}" for key in sorted(REQUIRED_KEYS - set(values))]
    for key in sorted(SECRET_KEYS & set(values)):
        value = values[key]
        if value and not value.startswith(PLACEHOLDER_PREFIXES):
            errors.append(f"secret-like value must be placeholder/empty: {key}")
    return errors


def write_env(
    output: Path,
    *,
    source: Path = TEMPLATE,
    force: bool = False,
) -> Path:
    if output.exists() and not force:
        raise FileExistsError(f"refusing to overwrite existing env: {output}")
    lines = source.read_text(encoding="utf-8").splitlines()
    rendered: list[str] = []
    for line in lines:
        match = ENV_LINE.match(line.strip())
        if match and match.group(1) in GENERATED_KEYS:
            key, value = match.group(1), match.group(2).strip()
            if not value or value.startswith(PLACEHOLDER_PREFIXES):
                value = secrets.token_hex(32)
            rendered.append(f"{key}={value}")
        else:
            rendered.append(line)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(rendered) + "\n", encoding="utf-8")
    return output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", default="", help="write a local .env from .env.example")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.write:
        out = write_env(Path(args.write), force=args.force)
        print(f"wrote {out}")
        return 0
    errors = check_template()
    for error in errors:
        print(f"ERROR {error}")
    print("CONFIG_TEMPLATE_OK" if not errors else "CONFIG_TEMPLATE_FAILED")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
