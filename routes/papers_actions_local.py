"""Paper local/parse/PDF/supplementary/import/trace routes.

Extracted from papers_actions.py; endpoint names and URLs must stay stable.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from flask import Blueprint, Response, jsonify, request, send_from_directory

from services.papers import annotations as paper_annotations
from routes.papers_actions_context import PaperActionsContext


def register(bp: Blueprint, ctx: PaperActionsContext) -> None:
    from routes.papers_actions_parse import register as register_parse_routes

    register_parse_routes(bp, ctx)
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
        elif os.environ.get("SCIPAL_REQUIRE_SIGNED_PDF") == "1":
            return jsonify({"error": "signed URL required"}), 403

        row = ctx.paper_filename(paper_id)
        if not row or not row["filename"]:
            return jsonify({"error": "PDF not found"}), 404

        pdf_path = ctx.documents_dir / row["filename"]
        if not pdf_path.exists():
            return jsonify({"error": f"PDF file missing: {row['filename']}"}), 404

        return send_from_directory(
            str(ctx.documents_dir), row["filename"],
            mimetype="application/pdf", conditional=True)


    # ============================================================
    # V26.4: Abstract API - æ ¹æ® PMID æŸ¥è¯¢æ‘˜è¦
    # ============================================================

    # ============================================================
    # V25.17: Supplementary files API
    # ============================================================

    @bp.route("/api/papers/<paper_id>/supplementary", methods=["GET"])
    def list_supplementary_files(paper_id):
        """List all supplementary files for a paper."""
        from build_db.db_writer import DatabaseWriter
        writer = DatabaseWriter()
        files = writer.get_supplementary_files(paper_id)
        return jsonify({"supplementary_files": files})


    @bp.route("/api/papers/<paper_id>/supplementary", methods=["POST"])
    def upload_supplementary_file(paper_id):
        """Upload a supplementary file and associate it with a paper.
    
        Request: multipart/form-data with 'file' field and optional 'description'
        """
        import uuid
        from build_db.db_writer import DatabaseWriter

        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        uploaded = request.files['file']
        if not uploaded.filename:
            return jsonify({"error": "Empty filename"}), 400

        # Verify paper exists
        if not ctx.paper_exists(paper_id):
            return jsonify({"error": f"Paper {paper_id} not found"}), 404

        # Save file to documents directory
        original_filename = uploaded.filename
        # Handle duplicate filenames
        save_name = original_filename
        base, ext = os.path.splitext(original_filename)
        counter = 1
        while (ctx.documents_dir / save_name).exists():
            save_name = f"{base}_{counter}{ext}"
            counter += 1

        save_path = ctx.documents_dir / save_name
        uploaded.save(str(save_path))
        file_size = save_path.stat().st_size

        # Determine file type
        file_type = ext.lower().lstrip('.') or 'unknown'

        # Generate supp_id
        supp_id = f"supp_{paper_id}_{uuid.uuid4().hex[:8]}"

        # Get description from form
        description = request.form.get('description', '')

        # Save to database
        writer = DatabaseWriter()
        success = writer.insert_supplementary_file({
            "supp_id": supp_id,
            "paper_id": paper_id,
            "filename": save_name,
            "file_type": file_type,
            "file_path": str(save_path),
            "file_size": file_size,
            "description": description,
        })

        if not success:
            # Clean up file if DB insert failed
            save_path.unlink(missing_ok=True)
            return jsonify({"error": "Failed to save supplementary file record"}), 500

        print(f"ðŸ“Ž Supplementary file added: {save_name} -> {paper_id}")
        return jsonify({
            "success": True,
            "supp_id": supp_id,
            "filename": save_name,
            "file_type": file_type,
            "file_size": file_size,
        })


    @bp.route("/api/papers/<paper_id>/supplementary/<supp_id>/download", methods=["GET"])
    def download_supplementary_file(paper_id, supp_id):
        """Download/serve a supplementary file."""
        from build_db.db_writer import DatabaseWriter
        writer = DatabaseWriter()
        files = writer.get_supplementary_files(paper_id)
        target = next((f for f in files if f["supp_id"] == supp_id), None)
        if not target:
            return jsonify({"error": "Supplementary file not found"}), 404

        file_path = Path(target["file_path"])
        if not file_path.exists():
            return jsonify({"error": f"File missing: {target['filename']}"}), 404

        return send_from_directory(
            str(file_path.parent), file_path.name,
            as_attachment=False)


    @bp.route("/api/papers/<paper_id>/supplementary/<supp_id>", methods=["DELETE"])
    def delete_supplementary_file(paper_id, supp_id):
        """Delete a supplementary file record and optionally the file itself.
    
        Query param: delete_file=1 to also delete the actual file
        """
        from build_db.db_writer import DatabaseWriter
        writer = DatabaseWriter()
        files = writer.get_supplementary_files(paper_id)
        target = next((f for f in files if f["supp_id"] == supp_id), None)
        if not target:
            return jsonify({"error": "Supplementary file not found"}), 404

        # Delete DB record
        success = writer.delete_supplementary_file(supp_id)
        if not success:
            return jsonify({"error": "Failed to delete record"}), 500

        # Optionally delete actual file
        delete_file = request.args.get('delete_file', '0') == '1'
        if delete_file:
            file_path = Path(target["file_path"])
            if file_path.exists():
                file_path.unlink()
                print(f"ðŸ—‘ï¸  Supplementary file deleted: {target['filename']}")

        return jsonify({"success": True, "supp_id": supp_id})


    # ============================================================
    # V25.17: å¯¼å…¥æ–‡çŒ®ï¼ˆæ­£æ–‡ + å¯é€‰è¡¥å……ææ–™ï¼Œä¸€æ¬¡ä¸Šä¼ ï¼‰
    # ============================================================

    @bp.route("/api/papers/import", methods=["POST"])
    def import_paper():
        """å¯¼å…¥ä¸€ç¯‡æ–‡çŒ®ï¼šæ­£æ–‡PDFï¼ˆå¿…é€‰ï¼‰+ è¡¥å……ææ–™ï¼ˆå¯é€‰ï¼Œå¤šé€‰ï¼‰ã€‚

        åªè´Ÿè´£ä¿å­˜æ–‡ä»¶åˆ° documents ç›®å½•ï¼Œä¸è§¦å‘è§£æžã€‚
        å‰ç«¯æ‹¿åˆ° filename åŽå†è°ƒç”¨ /api/papers/parse è§¦å‘è§£æžï¼Œ
        è§£æžå®ŒæˆåŽç”¨ paper_id æŠŠè¡¥å……ææ–™é€ä¸ªå…³è”ã€‚

        Request: multipart/form-data
          - paper: æ­£æ–‡ PDF æ–‡ä»¶ï¼ˆå¿…é€‰ï¼‰
          - supplementary: è¡¥å……ææ–™æ–‡ä»¶ï¼ˆå¯é€‰ï¼Œå¯å¤šä¸ªåŒåå­—æ®µï¼‰
        """
        import uuid

        # æ­£æ–‡ PDFï¼ˆå¿…é€‰ï¼‰
        if 'paper' not in request.files:
            return jsonify({"error": "ç¼ºå°‘æ­£æ–‡ PDF æ–‡ä»¶ï¼ˆpaper å­—æ®µï¼‰"}), 400

        paper_file = request.files['paper']
        if not paper_file.filename:
            return jsonify({"error": "æ­£æ–‡æ–‡ä»¶åä¸ºç©º"}), 400

        # ä¿å­˜æ­£æ–‡ PDFï¼ˆå¤„ç†é‡åï¼‰
        paper_filename = paper_file.filename
        base, ext = os.path.splitext(paper_filename)
        counter = 1
        while (ctx.documents_dir / paper_filename).exists():
            paper_filename = f"{base}_{counter}{ext}"
            counter += 1
        paper_file.save(str(ctx.documents_dir / paper_filename))
        paper_size = (ctx.documents_dir / paper_filename).stat().st_size
        print(f"ðŸ“¥ å¯¼å…¥æ­£æ–‡: {paper_filename} ({paper_size / 1024:.0f} KB)")

        # è¡¥å……ææ–™ï¼ˆå¯é€‰ï¼Œå¤šé€‰ï¼‰
        supp_files = request.files.getlist('supplementary')
        saved_supp = []
        for supp_file in supp_files:
            if not supp_file.filename:
                continue
            # ä¿å­˜è¡¥å……ææ–™ï¼ˆå¤„ç†é‡åï¼‰
            supp_filename = supp_file.filename
            s_base, s_ext = os.path.splitext(supp_filename)
            s_counter = 1
            while (ctx.documents_dir / supp_filename).exists():
                supp_filename = f"{s_base}_{s_counter}{s_ext}"
                s_counter += 1
            supp_file.save(str(ctx.documents_dir / supp_filename))
            supp_size = (ctx.documents_dir / supp_filename).stat().st_size
            file_type = s_ext.lower().lstrip('.') or 'unknown'
            saved_supp.append({
                "filename": supp_filename,
                "original_name": supp_file.filename,
                "file_type": file_type,
                "file_size": supp_size,
            })
            print(f"ðŸ“Ž å¯¼å…¥è¡¥å……ææ–™: {supp_filename} ({supp_size / 1024:.0f} KB)")

        return jsonify({
            "success": True,
            "paper_filename": paper_filename,
            "paper_size": paper_size,
            "supplementary_files": saved_supp,
            "supplementary_count": len(saved_supp),
        })


    @bp.route("/api/papers/<paper_id>/supplementary/link", methods=["POST"])
    def link_supplementary_file(paper_id):
        """å°† documents ç›®å½•ä¸­å·²å­˜åœ¨çš„æ–‡ä»¶å…³è”ä¸ºæŸç¯‡è®ºæ–‡çš„è¡¥å……ææ–™ã€‚
        ç”¨äºŽå¯¼å…¥æµç¨‹ï¼šæ–‡ä»¶å·²é€šè¿‡ /api/papers/import ä¸Šä¼ ï¼Œè§£æžå¾—åˆ° paper_id åŽï¼Œ
        æŒ‰æ–‡ä»¶åç›´æŽ¥å…³è”ï¼Œä¸éœ€è¦é‡æ–°ä¸Šä¼ æ–‡ä»¶å†…å®¹ã€‚

        Request body: {"filename": "xxx.pdf", "description": "..."}
        """
        import uuid
        from build_db.db_writer import DatabaseWriter

        data = request.get_json(force=True)
        filename = data.get('filename', '')
        description = data.get('description', '')

        if not filename:
            return jsonify({"error": "ç¼ºå°‘ filename"}), 400

        # éªŒè¯è®ºæ–‡å­˜åœ¨
        if not ctx.paper_exists(paper_id):
            return jsonify({"error": f"Paper {paper_id} not found"}), 404

        # éªŒè¯æ–‡ä»¶å­˜åœ¨
        file_path = ctx.documents_dir / filename
        if not file_path.exists():
            return jsonify({"error": f"æ–‡ä»¶ä¸å­˜åœ¨: {filename}"}), 404

        file_size = file_path.stat().st_size
        file_type = file_path.suffix.lower().lstrip('.') or 'unknown'
        supp_id = f"supp_{paper_id}_{uuid.uuid4().hex[:8]}"

        writer = DatabaseWriter()
        success = writer.insert_supplementary_file({
            "supp_id": supp_id,
            "paper_id": paper_id,
            "filename": filename,
            "file_type": file_type,
            "file_path": str(file_path),
            "file_size": file_size,
            "description": description,
        })

        if not success:
            return jsonify({"error": "æ•°æ®åº“å†™å…¥å¤±è´¥"}), 500

        print(f"ðŸ”— è¡¥å……ææ–™å…³è”: {filename} -> {paper_id}")
        return jsonify({
            "success": True,
            "supp_id": supp_id,
            "filename": filename,
            "file_type": file_type,
            "file_size": file_size,
        })


    # V25.10: PDF æ ‡æ³¨ï¼ˆæ·»åŠ /åˆ é™¤æ³¨é‡Šï¼Œå†™å…¥ PDF æ–‡ä»¶æŒä¹…åŒ–ï¼‰
    @bp.route("/api/papers/<paper_id>/annotate", methods=["POST"])
    def annotate_pdf(paper_id):
        """æ·»åŠ æˆ–åˆ é™¤ PDF æ³¨é‡Šã€‚æ³¨é‡Šç›´æŽ¥å†™å…¥ PDF æ–‡ä»¶ã€‚

        Request body:
          action: "add" | "delete"
          page: é¡µç ï¼ˆä»Ž1å¼€å§‹ï¼‰
          type: "highlight" | "underline" | "text"
          rect: [x0, y0, x1, y1] PDFæ ‡å‡†åæ ‡ï¼ˆå·¦ä¸‹åŽŸç‚¹ï¼‰
          color: [r, g, b] å¯é€‰ï¼Œ0-1
          text: æ³¨é‡Šæ–‡æœ¬ å¯é€‰
        """
        from services.pdf.annotator import PdfAnnotator

        data = request.get_json(silent=True) or {}
        action = data.get("action", "add")
        page = data.get("page")
        annot_type = data.get("type")
        rect = data.get("rect")
        color = data.get("color")
        text = data.get("text", "")

        if not page or not annot_type or not rect:
            return jsonify({"error": "ç¼ºå°‘å¿…è¦å‚æ•°: page, type, rect"}), 400

        if not ctx.paper_exists(paper_id):
            return jsonify({"error": "paper not found"}), 404

        annotator = PdfAnnotator(str(ctx.db_path), str(ctx.documents_dir))

        if action == "delete":
            result = annotator.delete_annotation(paper_id, page, annot_type, rect, text)
        else:
            result = annotator.add_annotation(paper_id, page, annot_type, rect, color, text)

        if not result.get("success"):
            return jsonify({"error": result.get("error", "æ ‡æ³¨æ“ä½œå¤±è´¥")}), 500

        return jsonify(result)


    # V25.10: åˆ—å‡º PDF ä¸­çš„æ ‡æ³¨
    @bp.route("/api/papers/<paper_id>/annotations", methods=["GET"])
    def list_pdf_annotations(paper_id):
        """åˆ—å‡º PDF ä¸­çš„æ‰€æœ‰æ ‡æ³¨ï¼ˆç”¨äºŽå‰ç«¯æ¸²æŸ“å¯ç‚¹å‡»çš„åˆ é™¤è¦†ç›–å±‚ï¼‰ã€‚

        Query params:
          page: é¡µç ï¼ˆå¯é€‰ï¼Œä¸å¡«åˆ™åˆ—å‡ºæ‰€æœ‰é¡µï¼‰
        """
        if str(request.args.get("scope") or "") == "paper":
            try:
                limit = int(request.args.get("limit") or 200)
            except ValueError:
                limit = 200
            rows = paper_annotations.list_annotations(
                paper_id,
                kind=str(request.args.get("kind") or ""),
                color=str(request.args.get("color") or ""),
                tag=str(request.args.get("tag") or ""),
                limit=limit,
            )
            return jsonify({"annotations": rows, "total": len(rows), "scope": "paper"})

        from services.pdf.annotator import PdfAnnotator

        page = request.args.get("page", type=int)

        if not ctx.paper_exists(paper_id):
            return jsonify({"error": "paper not found"}), 404

        annotator = PdfAnnotator(str(ctx.db_path), str(ctx.documents_dir))
        result = annotator.list_annotations(paper_id, page)

        if not result.get("success"):
            return jsonify({"error": result.get("error", "èŽ·å–æ ‡æ³¨åˆ—è¡¨å¤±è´¥")}), 500

        return jsonify(result)


    # ---------------------------------------------------------------------------
    # Trace: sentence -> page/bbox -> citation/figure/table (for highlighting)
    # ---------------------------------------------------------------------------

    def _trace_payload_pg(paper_id: str, sentence_id: str):
        from services.security.signed_url import sign_path
        from services.db.pg_pool import main_read_connection

        pg = main_read_connection()
        try:
            row = pg.execute(
                "SELECT s.sentence_id, s.text, s.page, s.bbox, s.section_id, "
                "       p.filename, p.title "
                "FROM sentences s JOIN papers p ON p.paper_id = s.paper_id "
                "WHERE s.paper_id = %s AND s.sentence_id = %s",
                (paper_id, sentence_id),
            ).fetchone()
            if not row:
                return None
            section_path = []
            current = row["section_id"]
            seen = set()
            while current and current not in seen:
                seen.add(current)
                section = pg.execute(
                    "SELECT title, parent_id FROM sections WHERE section_id = %s",
                    (current,),
                ).fetchone()
                if not section:
                    break
                section_path.append(section["title"])
                current = section["parent_id"]
            section_path.reverse()

            links = []
            for link in pg.execute(
                "SELECT target_type, target_id, relation, source, confidence, page, bbox "
                "FROM sentence_links WHERE sentence_id = %s",
                (sentence_id,),
            ):
                item = dict(link)
                if item["target_type"] == "citation":
                    detail = pg.execute(
                        "SELECT raw_text, doi, title FROM citations WHERE citation_id = %s",
                        (item["target_id"],),
                    ).fetchone()
                elif item["target_type"] == "figure":
                    detail = pg.execute(
                        "SELECT fig_number, caption, page, bbox FROM figures WHERE fig_id = %s",
                        (item["target_id"],),
                    ).fetchone()
                else:
                    detail = pg.execute(
                        "SELECT table_number, caption FROM tables WHERE table_id = %s",
                        (item["target_id"],),
                    ).fetchone()
                item["detail"] = dict(detail) if detail else {}
                links.append(item)

            return {
                "paper_id": paper_id,
                "title": row["title"],
                "sentence_id": sentence_id,
                "sentence": row["text"],
                "page": row["page"],
                "bbox": row["bbox"],
                "section_path": section_path,
                "links": links,
                "pdf_url": sign_path(f"/api/papers/{paper_id}/pdf"),
                "pdf_url_unsigned": f"/api/papers/{paper_id}/pdf",
                "image_url": f"/api/papers/{paper_id}/trace.png?sentence_id={sentence_id}",
            }
        finally:
            pg.close()

    def _trace_payload(paper_id: str, sentence_id: str):
        if ctx.trace_payload is not None:
            return ctx.trace_payload(paper_id, sentence_id)
        return _trace_payload_pg(paper_id, sentence_id)

    @bp.route("/api/papers/<paper_id>/trace", methods=["GET"])
    def sentence_trace(paper_id):
        sentence_id = request.args.get("sentence_id", "")
        if not sentence_id:
            return jsonify({"error": "缺少 sentence_id 参数"}), 400
        payload = _trace_payload(paper_id, sentence_id)
        if payload is None:
            return jsonify({"error": "sentence not found"}), 404
        return jsonify(payload)

    @bp.route("/api/papers/<paper_id>/trace.png", methods=["GET"])
    def sentence_trace_image(paper_id):
        sentence_id = request.args.get("sentence_id", "")
        if not sentence_id:
            return jsonify({"error": "缺少 sentence_id 参数"}), 400
        payload = _trace_payload(paper_id, sentence_id)
        if payload is None:
            return jsonify({"error": "sentence not found"}), 404
        if not payload.get("bbox") or not payload.get("page"):
            return jsonify({"error": "该句子没有 bbox（XML 或扫描件）"}), 404
        filename_row = ctx.paper_filename(paper_id)
        pdf_path = ctx.documents_dir / (filename_row["filename"] if filename_row else "")
        if not pdf_path.exists():
            return jsonify({"error": "PDF not found"}), 404
        try:
            import fitz

            with fitz.open(str(pdf_path)) as doc:
                page = doc[int(payload["page"]) - 1]
                x0, y0, x1, y1 = [
                    float(v) for v in str(payload["bbox"]).split(",")
                ]
                pad = 6
                clip = fitz.Rect(x0 - pad, y0 - pad, x1 + pad, y1 + pad)
                clip &= page.rect
                pixmap = page.get_pixmap(clip=clip, dpi=200)
                return Response(pixmap.tobytes("png"), mimetype="image/png")
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": f"渲染失败: {str(exc)[:120]}"}), 500
