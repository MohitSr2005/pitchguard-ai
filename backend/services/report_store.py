"""Process-local storage for completed MVP analysis reports."""

from threading import RLock

from backend.schemas.upload import AnalysisReport


class AnalysisReportStore:
    """Thread-safe in-memory report lookup for a single running API process."""

    def __init__(self) -> None:
        self._reports: dict[str, AnalysisReport] = {}
        self._lock = RLock()

    def save(self, report: AnalysisReport) -> None:
        with self._lock:
            self._reports[report.analysis_id] = report

    def get(self, analysis_id: str) -> AnalysisReport | None:
        with self._lock:
            return self._reports.get(analysis_id)


report_store = AnalysisReportStore()
