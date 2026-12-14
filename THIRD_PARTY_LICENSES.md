# Third-Party Licenses

Generated inventory for SciPal. Versions follow `requirements.txt` and
`requirements-contract.txt`; see `NOTICE` for obligations that need action.

## Python runtime

| Component | Version | License | Source |
|---|---|---|---|
| Flask | 3.1.3 | BSD-3-Clause | https://pypi.org/project/Flask/ |
| Werkzeug | 3.1.9 | BSD-3-Clause | https://pypi.org/project/Werkzeug/ |
| flask-cors | removed | — | — |
| requests | 2.34.2 | Apache-2.0 | https://pypi.org/project/requests/ |
| pydantic | 2.13.5 | MIT | https://pypi.org/project/pydantic/ |
| PyYAML | 6.0.3 | MIT | https://pypi.org/project/PyYAML/ |
| lxml | 6.2.1 | BSD-3-Clause | https://pypi.org/project/lxml/ |
| pandas | 3.1.2 | BSD-3-Clause | https://pypi.org/project/pandas/ |
| numpy | 2.5.5 | BSD-3-Clause | https://pypi.org/project/numpy/ |
| scikit-learn | 1.9.1 | BSD-3-Clause | https://pypi.org/project/scikit-learn/ |
| sentence-transformers | 6.1.0 | Apache-2.0 | https://pypi.org/project/sentence-transformers/ |
| torch | 2.15.0 | BSD-3-Clause | https://pypi.org/project/torch/ |
| transformers | 5.17.0 | Apache-2.0 | https://pypi.org/project/transformers/ |
| docling | 2.157.0 | MIT | https://pypi.org/project/docling/ |
| docling-core | 2.110.0 | MIT | https://pypi.org/project/docling-core/ |
| PyMuPDF | 1.24.10 | AGPL-3.0 OR Artifex commercial | https://pypi.org/project/PyMuPDF/ |
| pypdf | 7.3.1 | BSD-3-Clause | https://pypi.org/project/pypdf/ |
| pdfplumber | 0.11.11 | MIT | https://pypi.org/project/pdfplumber/ |
| Pillow | 13.0.0 | MIT-CMU | https://pypi.org/project/Pillow/ |
| pyarrow | 26.0.1 | Apache-2.0 | https://pypi.org/project/pyarrow/ |
| python-dotenv | 1.2.4 | BSD-3-Clause | https://pypi.org/project/python-dotenv/ |
| tqdm | 4.70.1 | MPL-2.0 AND MIT | https://pypi.org/project/tqdm/ |
| rich | 13.8.0 | MIT | https://pypi.org/project/rich/ |
| typer | 0.27.3 | MIT | https://pypi.org/project/typer/ |
| gunicorn | 27.0.1 | MIT | https://pypi.org/project/gunicorn/ |
| reportlab | 5.1.0 | BSD-3-Clause | https://pypi.org/project/reportlab/ |
| networkx | 3.3 | BSD-3-Clause | https://pypi.org/project/networkx/ |
| psycopg | 3.3.10 | LGPL-3.0-only | https://pypi.org/project/psycopg/ |
| psycopg-pool | 3.3.4 | LGPL-3.0-only | https://pypi.org/project/psycopg-pool/ |
| defusedxml | 0.7.1 | PSF-2.0 | https://pypi.org/project/defusedxml/ |

## Build-only

| Component | Version | License | Source |
|---|---|---|---|
| MinerU | 2.5.0 | LicenseRef-MinerU-Open-Source-License | https://pypi.org/project/mineru/ |
| grobid-client | 0.8.8 | Unknown (no PyPI metadata) | https://pypi.org/project/grobid-client/ |
| tree-sitter | 0.26.1 | MIT | https://pypi.org/project/tree-sitter/ |
| tree-sitter-python | 0.25.0 | MIT | https://pypi.org/project/tree-sitter-python/ |

## Vendored frontend

| Asset | Version | License | Author |
|---|---|---|---|
| pdf.min.js | 3.11.174 | Apache-2.0 | Mozilla Foundation |
| pdf.worker.min.js | 3.11.174 | Apache-2.0 | Mozilla Foundation |
| csl_styles/apa.csl | — | CC-BY-SA-3.0 | Citation Style Language contributors |
| csl_styles/nature.csl | — | CC-BY-SA-3.0 | Citation Style Language contributors |
| csl_styles/vancouver.csl | — | CC-BY-SA-3.0 | Citation Style Language contributors |

## Documentation

| Asset | License | Source |
|---|---|---|
| docs/DSH官方参考/ | MIT | https://github.com/deepseek-ai/deepseek-harness |
| images/ (376 PNG) | Project AGPL-3.0-only | SciPal |

## Unresolved

- `grobid-client`: upstream LICENSE must be confirmed before redistribution.
- `MinerU`: custom license; legal review required before commercial use.
- PyMuPDF and psycopg obligations are described in `NOTICE`.
