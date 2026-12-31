"""Import session write route contracts (upload/local/create/enqueue/process/metadata/retry)."""

from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest import mock

from flask import Flask

from routes.imports import build_imports_blueprint
from services.imports.queue import QueueError
from services.imports.session import ImportSessionError
from services.imports.upload import UploadError


class ImportWriteRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_imports_blueprint())
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = "user_1"

    def _patches(self):
        return (
            mock.patch("routes.imports.auth_required", return_value=False),
            mock.patch("routes.imports.current", return_value=None),
            mock.patch(
                "routes.imports.context_from_env",
                return_value=SimpleNamespace(tenant_id="default"),
            ),
        )

    def test_upload_route_returns_201_and_maps_error_to_400(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.save_uploaded_files",
            return_value={"import_id": "imp_1", "status": "queued"},
        ) as save:
            response = self.client.post(
                "/api/imports/upload",
                data={},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["import_id"], "imp_1")
        save.assert_called_once()
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.save_uploaded_files", side_effect=UploadError("bad file")
        ):
            error = self.client.post(
                "/api/imports/upload",
                data={},
                content_type="multipart/form-data",
            )
        self.assertEqual(error.status_code, 400)

    def test_local_route_returns_201_and_maps_error_to_400(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.save_local_paths",
            return_value={"import_id": "imp_1", "status": "queued"},
        ) as save:
            response = self.client.post(
                "/api/imports/local",
                json={"paths": ["/tmp/a.html"], "library_id": "lib"},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers.get("Deprecation"), "true")
        self.assertIn("/api/imports/upload", response.headers.get("Link", ""))
        save.assert_called_once()
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.save_local_paths", side_effect=UploadError("missing")
        ):
            error = self.client.post(
                "/api/imports/local",
                json={"paths": ["/tmp/missing.html"], "library_id": "lib"},
            )
        self.assertEqual(error.status_code, 400)

    def test_create_import_returns_201_deprecated_and_maps_session_error(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.create_import",
            return_value={"import_id": "imp_1", "items": []},
        ) as create:
            response = self.client.post(
                "/api/imports",
                json={"library_id": "lib", "items": [{"source": "a.pdf"}]},
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers.get("Deprecation"), "true")
        self.assertIn("/api/imports/upload", response.headers.get("Link", ""))
        create.assert_called_once()
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.create_import",
            side_effect=ImportSessionError("items are required"),
        ):
            error = self.client.post("/api/imports", json={"items": []})
        self.assertEqual(error.status_code, 400)

    def test_enqueue_requeues_own_import_and_rejects_other_tenant(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.requeue", return_value={"import_id": "imp_1", "status": "queued"}
        ) as requeue:
            response = self.client.post("/api/imports/imp_1/enqueue")
        self.assertEqual(response.status_code, 200)
        requeue.assert_called_once_with("imp_1")
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "other"},
        ), mock.patch("routes.imports.requeue") as requeue:
            denied = self.client.post("/api/imports/imp_1/enqueue")
        self.assertEqual(denied.status_code, 404)
        requeue.assert_not_called()

    def test_enqueue_maps_queue_error_to_409(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.requeue", side_effect=QueueError("not requeueable")
        ):
            response = self.client.post("/api/imports/imp_1/enqueue")
        self.assertEqual(response.status_code, 409)

    def test_process_runs_own_import_and_rejects_other_tenant(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch("routes.imports.PaperLaneAdapter"), mock.patch(
            "routes.imports.CodeLaneAdapter"
        ), mock.patch(
            "routes.imports.process_import",
            return_value={"import_id": "imp_1", "status": "processed"},
        ) as process:
            response = self.client.post("/api/imports/imp_1/process")
        self.assertEqual(response.status_code, 200)
        process.assert_called_once()
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "other"},
        ), mock.patch("routes.imports.process_import") as process:
            denied = self.client.post("/api/imports/imp_1/process")
        self.assertEqual(denied.status_code, 404)
        process.assert_not_called()

    def test_metadata_rejects_other_tenant_before_update(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "other"},
        ), mock.patch("routes.imports.import_session.update_item_metadata") as update:
            response = self.client.patch(
                "/api/imports/imp_1/items/item_0001/metadata",
                json={"doi": "10.1/x"},
            )
        self.assertEqual(response.status_code, 404)
        update.assert_not_called()

    def test_retry_requeues_own_import_and_maps_missing(self) -> None:
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.import_session.retry_items",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ) as retry:
            response = self.client.post("/api/imports/imp_1/retry")
        self.assertEqual(response.status_code, 200)
        retry.assert_called_once_with("imp_1")
        p1, p2, p3 = self._patches()
        with p1, p2, p3, mock.patch(
            "routes.imports.import_session.get_import",
            return_value={"import_id": "imp_1", "tenant_id": "default"},
        ), mock.patch(
            "routes.imports.import_session.retry_items",
            side_effect=ImportSessionError("import not found"),
        ):
            missing = self.client.post("/api/imports/imp_1/retry")
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
