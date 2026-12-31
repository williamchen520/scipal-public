"""Watch run: window -> search -> dedup -> score -> select -> ingest -> digest."""

from __future__ import annotations

from services.security.path_guard import PathGuardError, validate_pmcid

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from services.watch import discovery, pg_store, repo, source_bridge
from services.watch.import_session import enabled as watch_import_sessions_enabled
from services.watch.pg_writes import enabled as watch_pg_enabled, delete_paper_best_effort

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+|[\u4e00-\u9fff]")
_STOP = {
    "the", "and", "for", "with", "from", "that", "this", "are", "was", "were",
    "into", "their", "have", "has", "not", "but", "use", "using", "study",
}


def _pg_mode() -> bool:
    return True


def _interval_days(profile: Dict[str, Any]) -> int:
    value = profile.get("interval_days")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int):
        return 3
    return value if 1 <= value <= 365 else 3


def _profile_int(profile: Dict[str, Any], field: str, default: int, minimum: int, maximum: int) -> int:
    return pg_store.profile_int(profile, field, default, minimum, maximum)


def _store():
    return pg_store


def _tokens(text: str) -> List[str]:
    return [
        t.lower()
        for t in _TOKEN_RE.findall(text or "")
        if len(t) > 2 and t.lower() not in _STOP
    ]


def _overlap(a: List[str], b: List[str]) -> float:
    if not a or not b:
        return 0.0
    return len(set(a) & set(b)) / max(len(set(a)), 1)


def _recency(published: str, now: datetime) -> float:
    if not published:
        return 0.0
    try:
        date = datetime.fromisoformat(published[:10])
    except ValueError:
        return 0.0
    days = max((now.date() - date.date()).days, 0)
    return max(0.0, 1.0 - days / 30.0)


def _metric_score(metric: Optional[float], values: List[float]) -> float:
    if not values or metric is None:
        return 0.0
    hi = max(values) or 1.0
    return max(0.0, min(1.0, metric / hi))


def _paper_id(doi: str, title: str, workspace_id: str = "ws_default") -> str:
    seed = doi or title
    if workspace_id and workspace_id != "ws_default":
        seed = f"{workspace_id}\x00{seed}"
    return "paper_watch_" + hashlib.sha1(seed.encode()).hexdigest()[:12]


def _full_paper_id(pmcid: str, workspace_id: str = "ws_default") -> str:
    pmcid = pmcid.lower()
    if workspace_id and workspace_id != "ws_default":
        prefix = hashlib.sha1(workspace_id.encode()).hexdigest()[:8]
        return f"paper_watch_{prefix}_{pmcid}"
    return f"paper_watch_{pmcid}"


def _set_paper_workspace(paper_id: str, workspace_id: str, db_path) -> bool:
    if not workspace_id or workspace_id == "ws_default":
        return True
    from services.papers.pg_writes import update_workspace

    return update_workspace(paper_id, workspace_id, db_path=db_path)


def ingest_abstract(
    conn,
    candidate: Dict[str, Any],
    workspace_id: str = "ws_default",
) -> str:
    """Store metadata + abstract only (acquisition='abstract')."""
    from services.papers.article_types import canonical_article_type

    paper_id = _paper_id(
        candidate.get("doi") or "",
        candidate.get("title") or "",
        workspace_id,
    )
    paper_type = canonical_article_type(candidate.get("article_type") or "other")
    if _pg_mode():
        from services.db.pg_pool import pg_connection

        pg = pg_connection()
        try:
            pg.execute(
                "INSERT INTO papers "
                "(paper_id, filename, title, authors, abstract, journal, year, doi, paper_type, parse_status, "
                "parse_engine, acquisition, created_at, updated_at, workspace_id) "
                "VALUES (%s, '', %s, %s, %s, %s, %s, %s, %s, 'abstract', 'watch', 'abstract', %s, %s, %s) "
                "ON CONFLICT (paper_id) DO NOTHING",
                (
                    paper_id, candidate.get("title"),
                    json.dumps(candidate.get("authors") or [], ensure_ascii=False),
                    candidate.get("abstract") or "", candidate.get("journal"),
                    (candidate.get("published") or "")[:4] or None, candidate.get("doi"),
                    paper_type, repo.now_iso(), repo.now_iso(), workspace_id,
                ),
            )
            pg.commit()
        finally:
            pg.close()
        return paper_id
    conn.execute(
        "INSERT OR IGNORE INTO papers "
        "(paper_id, filename, title, authors, abstract, journal, year, doi, paper_type, parse_status, "
        "parse_engine, acquisition, created_at, updated_at, workspace_id) "
        "VALUES (?, '', ?, ?, ?, ?, ?, ?, ?, 'abstract', 'watch', 'abstract', ?, ?, ?)",
        (
            paper_id,
            candidate.get("title"),
            json.dumps(candidate.get("authors") or [], ensure_ascii=False),
            candidate.get("abstract") or "",
            candidate.get("journal"),
            (candidate.get("published") or "")[:4] or None,
            candidate.get("doi"),
            paper_type,
            repo.now_iso(),
            repo.now_iso(),
            workspace_id,
        ),
    )
    conn.commit()
    return paper_id


def _digest(profile: Dict[str, Any], run: Dict[str, Any], items: List[Dict[str, Any]]) -> str:
    lines = [
        f"【文献监测】{profile['name']} · {run['window_end'][:10]}",
        f"候选 {run['found']}，入选 {run['selected']}"
        f"（同刊限 {_profile_int(profile, 'same_journal_limit', 2, 1, 5)}），"
        f"新增全文 {run['imported_full']} / 摘要 {run['imported_abstract']}",
        "",
    ]
    for index, item in enumerate(items, 1):
        tag = "全文" if item.get("acquisition") == "fulltext" else "仅摘要"
        lines.append(
            f"{index}. {item['title']}｜{item.get('journal') or ''}｜"
            f"{item.get('published') or ''}｜{tag}"
        )
        if item.get("reason"):
            lines.append(f"   为什么选：{item['reason']}")
        abstract = item.get("abstract") or ""
        if abstract:
            lines.append(f"   摘要：{abstract[:280]}")
        if item.get("doi"):
            lines.append(f"   DOI: {item['doi']}")
        lines.append("")
    lines.append(f"全部：/watch.html?profile={profile['id']}&run={run['id']}")
    return "\n".join(lines)


def try_fulltext(
    db_path,
    conn,
    candidate: Dict[str, Any],
    abstract_paper_id: str,
    workspace_id: str = "ws_default",
):
    """Try Europe PMC OA JATS; on success replace the abstract-only record."""
    doi = candidate.get("doi")
    if _pg_mode():
        if not doi:
            return None
        try:
            from pathlib import Path as _Path

            from services.search.europe_pmc import EuropePMCClient
            from services.watch.pg_fulltext import import_jats

            client = EuropePMCClient(timeout=20)
            hits = client.search(f'DOI:"{doi}"', page_size=3)
            pmcid = next((h.get("pmcid") for h in hits if h.get("pmcid")), None)
            if not pmcid:
                return None
            try:
                pmcid = validate_pmcid(pmcid)
            except PathGuardError:
                return None
            xml = client.fetch_fulltext_xml(pmcid)
            if not xml:
                return None
            xml_dir = _Path(db_path).resolve().parent.parent / "documents_xml"
            xml_dir.mkdir(parents=True, exist_ok=True)
            target = xml_dir / f"{pmcid.upper()}.xml"
            target.write_text(xml, encoding="utf-8")
            if watch_import_sessions_enabled() and workspace_id == "ws_default":
                try:
                    from services.watch.import_session import stage_jats

                    staged = stage_jats(target, candidate)
                    if abstract_paper_id and abstract_paper_id != staged["paper_id"]:
                        from services.db.pg_pool import pg_connection

                        pg = pg_connection()
                        try:
                            pg.execute("DELETE FROM papers WHERE paper_id=%s", (abstract_paper_id,))
                            pg.commit()
                        finally:
                            pg.close()
                    return staged["paper_id"]
                except Exception:  # noqa: BLE001 - fall back to direct JATS import
                    pass
            full_id = _full_paper_id(pmcid, workspace_id)
            imported_id = import_jats(target, full_id, abstract_paper_id)
            if not _set_paper_workspace(imported_id, workspace_id, db_path):
                return None
            return imported_id
        except Exception:  # noqa: BLE001
            return None
    if not doi:
        return None
    try:
        from services.search.europe_pmc import EuropePMCClient

        client = EuropePMCClient(timeout=20)
        hits = client.search(f'DOI:"{doi}"', page_size=3)
        pmcid = next((h.get("pmcid") for h in hits if h.get("pmcid")), None)
        if not pmcid:
            return None
        try:
            pmcid = validate_pmcid(pmcid)
        except PathGuardError:
            return None
        full_id = _full_paper_id(pmcid, workspace_id)
        conn.execute(
            "INSERT OR IGNORE INTO papers "
            "(paper_id, filename, title, doi, parse_status, acquisition, workspace_id) "
            "VALUES (?, ?, ?, ?, 'pending', 'abstract', ?)",
            (full_id, f"{pmcid.upper()}.xml", candidate.get("title"), doi, workspace_id),
        )
        conn.commit()
        result = client.download_and_import(pmcid, db_path=db_path)
        if result.get("status") != "imported":
            return None
        if workspace_id != "ws_default":
            conn.execute(
                "UPDATE papers SET workspace_id = ? WHERE paper_id = ?",
                (workspace_id, full_id),
            )
            conn.commit()
        if watch_pg_enabled():
            delete_paper_best_effort(abstract_paper_id, db_path=db_path)
        else:
            conn.execute("DELETE FROM papers WHERE paper_id = ?", (abstract_paper_id,))
            conn.commit()
        return full_id
    except Exception:  # noqa: BLE001 - OA lookup must never break a watch run
        return None


def _heartbeat_digest(profile: Dict[str, Any], found: int, journals: int) -> str:
    return (
        f"【文献监测】{profile['name']} · 本月无新增\n"
        f"候选 {found}，期刊 {journals}；"
        f"下次 {_interval_days(profile)} 天后继续。"
    )


def try_oa_pdf(
    db_path,
    conn,
    candidate: Dict[str, Any],
    abstract_paper_id: str,
    workspace_id: str = "ws_default",
):
    """Unpaywall OA PDF fallback; requires SCIPAL_UNPAYWALL_EMAIL."""
    import json as _json
    import os
    import re as _re
    import urllib.parse
    import urllib.request

    doi = candidate.get("doi")
    email = os.environ.get("SCIPAL_UNPAYWALL_EMAIL")
    if not doi or not email:
        return None
    try:
        url = (
            f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?"
            + urllib.parse.urlencode({"email": email})
        )
        with urllib.request.urlopen(url, timeout=25) as response:
            data = _json.loads(response.read().decode())
        location = data.get("best_oa_location") or {}
        pdf_url = location.get("url_for_pdf") or location.get("url")
        if not pdf_url:
            return None
        from services.search.preprint_ingest import ingest_pdf

        filename = _re.sub(r"[^A-Za-z0-9]+", "_", doi)[:80] + ".pdf"
        if workspace_id and workspace_id != "ws_default":
            prefix = hashlib.sha1(workspace_id.encode()).hexdigest()[:8]
            filename = f"{prefix}_{filename}"
        result = ingest_pdf(
            pdf_url, filename, candidate, db_path=db_path, parse=True
        )
        paper_id = result.get("paper_id") or (result.get("stats") or {}).get("paper_id")
        if not paper_id:
            return None
        if not _set_paper_workspace(str(paper_id), workspace_id, db_path):
            return None
        if _pg_mode():
            from services.db.pg_pool import pg_connection

            pg = pg_connection()
            try:
                pg.execute("DELETE FROM papers WHERE paper_id = %s", (abstract_paper_id,))
                pg.commit()
            finally:
                pg.close()
        elif watch_pg_enabled():
            delete_paper_best_effort(abstract_paper_id, db_path=db_path)
        else:
            conn.execute("DELETE FROM papers WHERE paper_id = ?", (abstract_paper_id,))
            conn.commit()
        return paper_id
    except Exception:  # noqa: BLE001
        return None


def run_profile(
    db_path,
    profile_id: int,
    now: Optional[datetime] = None,
    candidate_fn=None,
    fulltext_fn=None,
    oa_pdf_fn=None,
    store=None,
) -> Dict[str, Any]:
    store = store or _store()
    conn = store.connect(db_path)
    profile = store.get_profile(conn, profile_id)
    if not profile:
        raise ValueError("profile not found")
    now = now or datetime.now(timezone.utc)
    window_days = max(
        _profile_int(profile, "window_days", 7, 1, 365), _interval_days(profile)
    )
    start = now - timedelta(days=window_days)
    owner = profile.get("owner") or "default"
    workspace_id = profile.get("workspace_id") or "ws_default"
    run_id = store.create_run(
        conn,
        profile_id,
        start.isoformat(),
        now.isoformat(),
        owner=owner,
        workspace_id=workspace_id,
    )
    stats = {"found": 0, "selected": 0, "imported_full": 0, "imported_abstract": 0, "skipped": 0, "quarantined": 0}
    try:
        all_journals = store.list_journals(conn, profile_id)
        if not all_journals and (profile.get("field_text") or profile.get("openalex_topic_ids")):
            all_journals = discovery.discover_journals(conn, profile)
        journals = discovery.active_journals(all_journals)
        issns = [row["issn_l"] for row in journals if row.get("issn_l")]
        metrics = store.journal_metrics(conn, issns)
        search = candidate_fn or source_bridge.candidates
        candidates = search(
            issns,
            start.date().isoformat(),
            now.date().isoformat(),
            query=" ".join(
                filter(None, [profile.get("field_text"), profile.get("keywords")])
            )[:300],
            rows=100,
        )
        stats["found"] = len(candidates)

        field_tokens = _tokens(" ".join(filter(None, [profile.get("field_text"), profile.get("keywords")])))
        keyword_tokens = _tokens(profile.get("keywords") or "")
        metric_values = [
            row.get("sjr") or 0.0 for row in metrics.values() if (row.get("sjr") or 0.0) > 0
        ]
        scored = []
        for candidate in candidates:
            key = store.dedup_key(candidate.get("doi"), candidate.get("title"))
            if store.seen(conn, profile_id, key) or store.paper_exists(
                conn, candidate.get("doi"), workspace_id
            ):
                stats["skipped"] += 1
                continue
            title_abstract = f"{candidate.get('title', '')} {candidate.get('abstract', '')}"
            overlap = _overlap(field_tokens, _tokens(title_abstract))
            keyword_hit = _overlap(keyword_tokens, _tokens(title_abstract))
            metric = (metrics.get(candidate.get("issn_l") or "") or {}).get("sjr") or 0.0
            score = (
                0.45 * overlap
                + 0.20 * keyword_hit
                + 0.15 * _metric_score(metric, metric_values)
                + 0.20 * _recency(candidate.get("published") or "", now)
            )
            scored.append((score, candidate))
        scored.sort(key=lambda pair: pair[0], reverse=True)

        selected: List[Dict[str, Any]] = []
        per_journal: Dict[str, int] = {}
        limit = _profile_int(profile, "max_items", 3, 1, 5)
        same_limit = _profile_int(profile, "same_journal_limit", 2, 1, 5)
        relaxed = False
        for position, (score, candidate) in enumerate(scored):
            if len(selected) >= limit:
                break
            journal = candidate.get("journal") or candidate.get("issn_l") or "?"
            if per_journal.get(journal, 0) >= same_limit:
                remaining = {
                    (c.get("journal") or c.get("issn_l") or "?")
                    for _, c in scored[position + 1:]
                }
                if len(scored) <= limit and len(selected) < limit:
                    relaxed = True
                else:
                    continue
            per_journal[journal] = per_journal.get(journal, 0) + 1
            selected.append({"score": score, **candidate})

        items = []
        fulltext_fn = fulltext_fn or try_fulltext
        from services.sources.gate import candidate_record, evaluate_watch

        for candidate in selected:
            gate = evaluate_watch(candidate_record(candidate))
            if gate.decision == "quarantine":
                stats["quarantined"] = stats.get("quarantined", 0) + 1
                continue
            if gate.decision == "reject":
                stats["skipped"] += 1
                continue
            candidate["gate_decision"] = gate.decision
            candidate["gate_reasons"] = gate.reasons
            paper_id = ingest_abstract(conn, candidate, workspace_id)
            acquisition = "abstract"
            full_paper_id = fulltext_fn(
                db_path, conn, candidate, paper_id, workspace_id
            )
            if not full_paper_id:
                oa_pdf_fn = oa_pdf_fn or try_oa_pdf
                full_paper_id = oa_pdf_fn(
                    db_path, conn, candidate, paper_id, workspace_id
                )
            if full_paper_id:
                paper_id = full_paper_id
                acquisition = "fulltext"
            key = store.dedup_key(candidate.get("doi"), candidate.get("title"))
            store.mark_seen(conn, profile_id, key, paper_id, workspace_id)
            reason = (
                f"领域匹配 {candidate['score']:.2f}；"
                f"{candidate.get('journal') or '未知期刊'}；{candidate.get('published') or '日期未知'}"
            )
            item = {
                "paper_id": paper_id,
                "doi": candidate.get("doi"),
                "title": candidate.get("title"),
                "journal": candidate.get("journal"),
                "published": candidate.get("published"),
                "score": candidate["score"],
                "reason": reason,
                "acquisition": acquisition,
                "owner": owner,
                "workspace_id": workspace_id,
                "abstract": candidate.get("abstract") or "",
            }
            store.add_item(conn, run_id, profile_id, item)
            items.append(item)
            if acquisition == "fulltext":
                stats["imported_full"] += 1
            else:
                stats["imported_abstract"] += 1
        stats["selected"] = len(items)

        run = store.get_run(conn, run_id)
        run = {**run, **stats}
        heartbeat = 0
        pushed = False
        if items:
            digest = _digest(profile, run, items)
            pushed = True
        else:
            stamps = [
                value
                for value in (profile.get("last_push_at"), profile.get("last_heartbeat_at"))
                if value
            ]
            last_push = max(stamps) if stamps else None
            due = True
            if last_push:
                try:
                    due = (now - datetime.fromisoformat(last_push)).days >= 30
                except ValueError:
                    due = True
            if due:
                digest = _heartbeat_digest(profile, stats["found"], len(journals))
                heartbeat = 1
                pushed = True
            else:
                digest = ""
        store.finish_run(
            conn,
            run_id,
            status="success" if items else "empty",
            digest_md=digest,
            heartbeat=heartbeat,
            **stats,
        )
        profile_updates = {
            "last_run_at": now.isoformat(),
            "next_run_at": (
                now + timedelta(days=_interval_days(profile))
            ).isoformat(),
        }
        if pushed:
            profile_updates["last_push_at"] = now.isoformat()
            if heartbeat:
                profile_updates["last_heartbeat_at"] = now.isoformat()
        store.update_profile(conn, profile_id, profile_updates)
        return {
            "run_id": run_id,
            "profile_id": profile_id,
            "digest": digest,
            "heartbeat": bool(heartbeat),
            **stats,
        }
    except Exception as exc:  # noqa: BLE001
        store.finish_run(conn, run_id, status="failed", error=str(exc)[:500], **stats)
        raise
    finally:
        if conn is not None:
            conn.close()
