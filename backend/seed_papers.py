"""
CLI helper to seed reference white papers & build the FAISS vector indexes.
Usage:
    python seed_papers.py
    python seed_papers.py --openalex "retrieval augmented generation" --limit 25
    python seed_papers.py --arxiv "machine learning healthcare" --limit 20
"""
import argparse

from app.services.paper_ingestion_service import (
    fetch_arxiv_papers,
    fetch_openalex_papers,
    ingest_papers,
    rebuild_all_faiss_indexes,
    seed_default_papers_if_empty,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed reference papers & rebuild FAISS indexes")
    parser.add_argument("--openalex", type=str, default=None, help="Search query to ingest from OpenAlex")
    parser.add_argument("--arxiv", type=str, default=None, help="Search query to ingest from arXiv")
    parser.add_argument("--domain", type=str, default=None, help="Optional domain label override")
    parser.add_argument("--limit", type=int, default=20, help="Number of papers to fetch (1-50)")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild all FAISS indexes from MongoDB")
    args = parser.parse_args()

    seed_stats = seed_default_papers_if_empty()
    print("Baseline seed check:", seed_stats)

    if args.openalex:
        papers = fetch_openalex_papers(query=args.openalex, domain=args.domain, limit=args.limit)
        res = ingest_papers(papers)
        print("OpenAlex ingestion:", res)

    if args.arxiv:
        papers = fetch_arxiv_papers(query=args.arxiv, domain=args.domain, limit=args.limit)
        res = ingest_papers(papers)
        print("arXiv ingestion:", res)

    if args.rebuild:
        idx_stats = rebuild_all_faiss_indexes()
        print("FAISS rebuild stats:", idx_stats)


if __name__ == "__main__":
    main()
