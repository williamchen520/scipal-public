#!/usr/bin/env python3
"""
PMC (PubMed Central) JATS XML batch download CLI.

The downloader implementation lives in ``services.search.pmc_downloader`` so
application services can use it without importing this scripts package.  This
script keeps the historical CLI flags (--query / --pmid-list / --output /
--api-key / --dry-run / --no-filter).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.search.pmc_downloader import (  # noqa: E402
    DEFAULT_API_KEY,
    DEFAULT_EMAIL,
    DEFAULT_TOOL,
    PMCXMLDownloader,
)


def main():
    parser = argparse.ArgumentParser(
        description="PMC (PubMed Central) 批量下载 JATS XML 全文",
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query", "-q", type=str, help="搜索关键词")
    group.add_argument("--pmid-list", type=str, help="PMCID 列表文件路径")

    parser.add_argument("--max", "-m", type=int, default=100, help="最大下载数量（默认100）")
    parser.add_argument("--output", "-o", type=str, default="documents_xml", help="输出目录")
    parser.add_argument("--api-key", type=str, default=DEFAULT_API_KEY, help="NCBI API Key")
    parser.add_argument("--tool", type=str, default=DEFAULT_TOOL, help="工具标识")
    parser.add_argument("--email", type=str, default=DEFAULT_EMAIL, help="联系邮箱")
    parser.add_argument("--dry-run", action="store_true", help="只搜索不下载")
    parser.add_argument("--no-filter", action="store_true", help="不过滤只有摘要的文章（默认开启过滤，只下载有全文正文的）")

    args = parser.parse_args()

    downloader = PMCXMLDownloader(
        tool=args.tool,
        email=args.email,
        api_key=args.api_key,
        output_dir=args.output,
    )
    # V2: 设置是否过滤只有摘要的文章
    downloader.filter_no_fulltext = not args.no_filter
    if not args.no_filter:
        print("🔍 已开启全文过滤：只下载有完整正文的文章，自动过滤只有摘要的")
    else:
        print("⚠️  已关闭全文过滤：将下载所有文章（包括只有摘要的）")

    if args.query:
        pmc_ids = downloader.search(args.query, args.max)
    else:
        list_file = Path(args.pmid_list)
        if not list_file.exists():
            print(f"❌ 文件不存在: {list_file}")
            sys.exit(1)
        pmc_ids = []
        with open(list_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    if not line.upper().startswith("PMC"):
                        line = f"PMC{line}"
                    pmc_ids.append(line)
        print(f"📋 从文件读取到 {len(pmc_ids)} 个 PMCID")

    if not pmc_ids:
        print("❌ 没有找到可下载的论文")
        sys.exit(0)

    if args.dry_run:
        print(f"\n📋 预览模式（不下载）:")
        print(f"   找到 {len(pmc_ids)} 篇论文")
        for i, pmc_id in enumerate(pmc_ids[:10], 1):
            print(f"   {i}. {pmc_id}")
        if len(pmc_ids) > 10:
            print(f"   ... 还有 {len(pmc_ids)-10} 篇")
        return

    stats = downloader.download_batch(pmc_ids)

    if stats["failed"] > 0 and stats["downloaded"] == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
