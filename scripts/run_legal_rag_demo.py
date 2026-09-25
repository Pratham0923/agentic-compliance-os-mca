"""Offline demonstration of source-grounded legal explanation."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from legal_rag.evaluation import evaluate
from legal_rag.models import RetrievalQuery
from legal_rag.service import get_default_legal_rag_service


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    service = get_default_legal_rag_service()
    question = "What is the legal basis for AOC-4 filing timing?"
    explanation = service.explain(RetrievalQuery(
        question, compliance_id="AOC4", rule_id="AOC4-DATE-AGM-001", top_k=3))
    print(f"QUESTION:\n{question}\n")
    print(f"STATUS:\n{explanation.status.value}\n")
    print("RETRIEVED:")
    for citation in explanation.citations:
        print(f"- {citation.source_title} | {citation.section_or_rule} | page {citation.page}")
    print(f"\nEXPLANATION:\n{explanation.explanation}\n")
    metrics = evaluate(service)
    print("BENCHMARK:")
    print(f"- Questions: {metrics.questions}")
    print(f"- Top-1 source hit: {metrics.top1_source_hit_rate:.1%}")
    print(f"- Top-k source hit: {metrics.topk_source_hit_rate:.1%}")
    print(f"- Citation correctness: {metrics.citation_correctness_rate:.1%}")
    print(f"- No-answer correctness: {metrics.no_answer_correctness_rate:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
