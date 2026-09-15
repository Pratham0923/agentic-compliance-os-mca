"""Mentor-friendly Phase G orchestration demo using synthetic fixtures."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.orchestration_models import OrchestrationRequest
from services.orchestration_service import orchestrate
from tests.aoc4_fixtures import valid_context as aoc4_context
from scripts.run_compliance_demo import annual_return_context
from domains.mca.compliance.mgt7.schema import AnnualReturnForm
from tests.adt1_pipeline_fixtures import ready_case as adt1_case
from tests.agm_pipeline_fixtures import ready_case as agm_case
from tests.moa_fixtures import valid_private as moa_context
from tests.aoa_fixtures import ordinary_private, ready_ordinary


def build_demo_request(directory):
    directory = Path(directory)
    (directory / "adt1").mkdir(parents=True, exist_ok=True)
    (directory / "mgt7").mkdir(parents=True, exist_ok=True)
    mgt = annual_return_context(directory / "mgt7", AnnualReturnForm.MGT7)
    # A declared/evidenced identity conflict produces an actual pipeline FAIL.
    mgt.declared.company.cin = "U62000MH2018PLC999999"
    adt, _, _, _ = adt1_case(directory / "adt1")
    agm, agm_review = agm_case(directory / "agm", special=True)
    contexts = {
        "AGM": agm,
        "AOC4": aoc4_context(),
        "MGT7": mgt,
        "ADT1": adt,
        "MOA": moa_context(),
        "AOA": ready_ordinary(ordinary_private),
    }
    return OrchestrationRequest(
        company_context={"name": "Synthetic Phase G Demonstration Company"},
        module_contexts=contexts,
        requested_compliances=("AGM", "AOC4", "MGT7", "ADT1", "MOA", "AOA"),
        module_options={"AGM": {"case_review": agm_review}},
    )


def format_assessment(assessment):
    lines = ["Company: Synthetic Phase G Demonstration Company", "", "Modules considered:"]
    for execution in assessment.module_results:
        status = execution.plan.applicability_status.value
        lines.append(f"{execution.module_id:<6} {status:<14} {execution.readiness}")
    lines.extend(["", "Overall:", assessment.overall_readiness, "", "Blocking findings:"])
    lines.extend([f"- {f.compliance} / {f.rule_id}: {f.message}"
                  for f in assessment.blocking_findings] or ["- None"])
    lines.extend(["", "Review findings:"])
    lines.extend([f"- {f.compliance} / {f.rule_id}: {f.message}"
                  for f in assessment.review_findings] or ["- None"])
    lines.extend([f"- {w.code}: {w.message}" for w in assessment.cross_module_findings])
    lines.extend(["", f"Audit events: {len(assessment.audit_trail)}",
                  f"Input fingerprint: {assessment.input_fingerprint[:16]}..."])
    return "\n".join(lines)


def main():
    with TemporaryDirectory(prefix="orchestration_demo_") as directory:
        assessment = orchestrate(build_demo_request(directory))
        print(format_assessment(assessment))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
