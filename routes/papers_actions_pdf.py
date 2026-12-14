"""Paper PDF serving routes."""

from __future__ import annotations

import os

from flask import Blueprint, jsonify, request, send_from_directory

from routes.papers_actions_context import PaperActionsContext
from services.security.principal import current
from services.papers.access_policy import allow_restricted_pdf, can_delete_paper, can_read_pdf


def register(bp: Blueprint, ctx: PaperActionsContext) -> None:
    @bp.route("/api/papers/<paper_id>/pdf", methods=["GET"])
    def serve_pdf(paper_id):
        """Serve the original PDF file for a paper (for built-in PDF reader)."""
        import sqlite3
        from services.security.signed_url import verify_path

        path = f"/api/papers/{paper_id}/pdf"
        token = request.args.get("token")
        if token:
            if not verify_path(path, token, request.args.get("expires")):
                return jsonify({"error": "invalid or expired token"}), 403
        elif os.environ.get("SCIPAL_REQUIRE_SIGNED_PDF", "1") != "0":
            return jsonify({"error": "signed URL required"}), 403

        row = ctx.paper_filename(paper_id)
        if not row or not row["filename"]:
            return jsonify({"error": "PDF not found"}), 404

        license_value = ""
        uploaded_by = ""
        try:
            license_value = str(row["license"] or "")
            uploaded_by = str(row["uploaded_by"] or "")
        except (KeyError, IndexError, TypeError):
            pass
        principal = current()
        if not can_read_pdf(license_value, uploaded_by, principal.user_id if principal else ""):
            return jsonify({"error": "only the uploader may read this PDF"}), 403
        owner_ok = bool(uploaded_by) and bool(principal) and str(principal.user_id) == uploaded_by
        if not allow_restricted_pdf(license_value) and not owner_ok:
            return jsonify({"error": "license does not permit redistribution"}), 403

        pdf_path = ctx.documents_dir / row["filename"]
        if not pdf_path.exists():
            return jsonify({"error": f"PDF file missing: {row['filename']}"}), 404

        response = send_from_directory(
            str(ctx.documents_dir), row["filename"],
            mimetype="application/pdf", conditional=True)
        if license_value:
            response.headers["X-SciPal-License"] = license_value
        return response


    @bp.route("/api/papers/<paper_id>", methods=["DELETE"])
    def delete_paper(paper_id):
        """Delete a paper, its parsed rows and its cached PDF/XML files."""
        owner_row = ctx.paper_filename(paper_id)
        if not owner_row:
            return jsonify({"error": "Paper not found"}), 404
        try:
            uploaded_by = str(owner_row["uploaded_by"] or "")
        except (KeyError, IndexError, TypeError):
            uploaded_by = ""
        principal = current()
        if not can_delete_paper(uploaded_by, principal.user_id if principal else ""):
            return jsonify({"error": "only the uploader may delete this paper"}), 403
        row = ctx.store.delete(
            paper_id,
            actor_id=principal.user_id if principal else "",
            workspace_id=principal.workspace_id if principal else "",
        )
        if not row:
            return jsonify({"error": "Paper not found"}), 404
        filename = row if isinstance(row, str) else row.get("filename", "")
        removed = []
        if filename:
            pdf_path = ctx.documents_dir / filename
            if pdf_path.exists():
                pdf_path.unlink()
                removed.append(str(pdf_path))
            xml_path = ctx.project_root / "documents_xml" / (pdf_path.stem + ".xml")
            if xml_path.exists():
                xml_path.unlink()
                removed.append(str(xml_path))
        return jsonify({"deleted": paper_id, "files_removed": removed})
