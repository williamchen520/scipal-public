"""M-5: runtime images run as non-root and document bind-mount ownership."""

from __future__ import annotations

import unittest
from pathlib import Path


class ContainerNonRootTests(unittest.TestCase):
    def test_runtime_dockerfiles_create_and_use_scipal_user(self) -> None:
        for name in (
            "deploy/Dockerfile",
            "deploy/Dockerfile.app",
            "deploy/Dockerfile.base",
        ):
            text = Path(name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                if not name.endswith("Dockerfile.app"):
                    # The app layer inherits the scipal user from scipal-base.
                    self.assertIn("groupadd --system --gid 10001 scipal", text)
                    self.assertIn("useradd --system --uid 10001", text)
                self.assertIn("USER scipal", text)
                user_lines = [
                    line.strip()
                    for line in text.splitlines()
                    if line.strip().startswith("USER ")
                ]
                self.assertEqual(user_lines[-1], "USER scipal")
                self.assertIn("chown -R scipal:scipal /app", text)

    def test_app_build_can_run_as_root_then_drops_privileges(self) -> None:
        text = Path("deploy/Dockerfile.app").read_text(encoding="utf-8")
        self.assertIn("USER root", text)
        self.assertLess(text.index("USER root"), text.rindex("USER scipal"))

    def test_entrypoint_refuses_root_and_gives_chown_guidance(self) -> None:
        text = Path("deploy/entrypoint.sh").read_text(encoding="utf-8")
        self.assertIn('if [ "$(id -u)" = "0" ]', text)
        self.assertIn("refuses to run as root", text)
        self.assertIn("chown -R 10001:10001", text)
        self.assertIn('if [ ! -w "$dir" ]', text)

    def test_deploy_readme_documents_bind_mount_ownership(self) -> None:
        text = Path("deploy/README.md").read_text(encoding="utf-8")
        self.assertIn("10001:10001", text)
        self.assertIn("USER scipal", text)


if __name__ == "__main__":
    unittest.main()
