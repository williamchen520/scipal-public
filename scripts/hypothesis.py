#!/usr/bin/env python3
"""S7-A single-user hypothesis CLI. Writes only with --apply."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.hypothesis import candidates, registry


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create")
    create.add_argument("--title", required=True)
    create.add_argument("--statement", required=True)
    create.add_argument("--rationale", default="")
    create.add_argument("--owner", default="local")

    version = sub.add_parser("version")
    version.add_argument("--id", required=True)
    version.add_argument("--statement", required=True)
    version.add_argument("--rationale", default="")
    version.add_argument("--actor", default="local")

    attach = sub.add_parser("attach")
    attach.add_argument("--id", required=True)
    attach.add_argument("--claim", required=True)
    attach.add_argument("--relation", default="supports", choices=sorted(registry.RELATIONS))
    attach.add_argument("--note", default="")
    attach.add_argument("--actor", default="local")

    assess = sub.add_parser("assess")
    assess.add_argument("--id", required=True)
    assess.add_argument("--status", required=True, choices=sorted(registry.ASSESSMENT_STATUS))
    assess.add_argument("--rationale", default="")
    assess.add_argument("--assessor", default="local")

    archive = sub.add_parser("archive")
    archive.add_argument("--id", required=True)
    archive.add_argument("--actor", default="local")

    mechanism = sub.add_parser("mechanism")
    mechanism.add_argument("--id", required=True)
    mechanism.add_argument("--label", required=True)
    mechanism.add_argument("--description", default="")

    mechanisms = sub.add_parser("mechanisms")
    mechanisms.add_argument("--id", required=True)

    collect = sub.add_parser("collect")
    collect.add_argument("--id", required=True)
    collect.add_argument("--query", required=True)
    collect.add_argument("--limit", type=int, default=10)
    collect.add_argument("--mechanism", default="")

    candidates_list = sub.add_parser("candidates")
    candidates_list.add_argument("--id", required=True)
    candidates_list.add_argument("--status", default="")

    accept = sub.add_parser("accept")
    accept.add_argument("--candidate", required=True)
    accept.add_argument("--claim", required=True)
    accept.add_argument("--relation", default="", choices=["", "supports", "opposes", "neutral"])
    accept.add_argument("--rationale", default="")
    accept.add_argument("--actor", default="local")

    promote = sub.add_parser("promote")
    promote.add_argument("--candidate", required=True)
    promote.add_argument("--claim-text", required=True)
    promote.add_argument("--title", default="")
    promote.add_argument("--relation", default="neutral", choices=["supports", "opposes", "neutral"])
    promote.add_argument("--rationale", default="")
    promote.add_argument("--actor", default="local")

    coverage = sub.add_parser("coverage")
    coverage.add_argument("--id", required=True)

    reopen = sub.add_parser("reopen")
    reopen.add_argument("--candidate", required=True)
    reopen.add_argument("--actor", default="local")

    review = sub.add_parser("review")
    review.add_argument("--candidate", required=True)
    review.add_argument("--status", required=True, choices=sorted(candidates.CANDIDATE_STATUS))
    review.add_argument("--rationale", default="")
    review.add_argument("--actor", default="local")

    show = sub.add_parser("show")
    show.add_argument("--id", required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--limit", type=int, default=50)
    parser.add_argument("--apply", action="store_true")
    for item in (create, version, attach, assess, archive, collect, review, reopen, accept, promote, mechanism):
        item.add_argument("--apply", action="store_true", default=argparse.SUPPRESS)

    args = parser.parse_args()
    if args.command == "show":
        result = registry.get_hypothesis(args.id)
    elif args.command == "list":
        result = registry.list_hypotheses(args.limit)
    elif args.command == "candidates":
        result = candidates.list_candidates(args.id, args.status)
    elif args.command == "coverage":
        result = candidates.coverage(args.id)
    elif args.command == "mechanisms":
        result = candidates.list_mechanisms(args.id)
    else:
        if not args.apply:
            print(json.dumps({"dry_run": True, "command": args.command}, ensure_ascii=False))
            return 0
        if args.command == "create":
            result = registry.create_hypothesis(args.title, args.statement, rationale=args.rationale, owner_id=args.owner)
        elif args.command == "version":
            result = registry.add_version(args.id, args.statement, rationale=args.rationale, actor=args.actor)
        elif args.command == "attach":
            result = registry.attach_claim(args.id, args.claim, args.relation, note=args.note, actor=args.actor)
        elif args.command == "assess":
            result = registry.assess(args.id, args.status, rationale=args.rationale, assessor_id=args.assessor)
        elif args.command == "collect":
            result = candidates.collect(args.id, args.query, limit=args.limit, mechanism_id=args.mechanism)
        elif args.command == "mechanism":
            result = candidates.add_mechanism(args.id, args.label, args.description)
        elif args.command == "review":
            result = candidates.review(args.candidate, args.status, actor=args.actor, rationale=args.rationale)
        elif args.command == "reopen":
            result = candidates.reopen(args.candidate, actor=args.actor)
        elif args.command == "accept":
            result = candidates.accept_candidate(
                args.candidate, args.claim, relation=args.relation, actor=args.actor, rationale=args.rationale
            )
        elif args.command == "promote":
            result = candidates.promote_candidate(
                args.candidate, args.claim_text, title=args.title, relation=args.relation,
                actor=args.actor, rationale=args.rationale,
            )
        else:
            result = registry.archive(args.id, actor=args.actor)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
