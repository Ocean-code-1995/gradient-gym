"""Run-directory independent, staged MBPP preparation."""

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile

from .contracts import DatasetSplits, PreparedDataset, ResolvedSource, ValidationReport
from .loaders import mbpp
from .preprocessing.sft import SFTPreprocessor
from .validation.traces import validate as validate_traces


class DataPipeline:
    """Coordinate one active source. Loading again invalidates prior stages."""

    def __init__(
        self,
        recipe: Recipe,
        profile: EffectiveProfile,
        *,
        reviewed_groups: int | None = None,
    ) -> None:
        self._recipe = recipe.model_copy(deep=True)
        self._profile = profile
        self._reviewed_groups = reviewed_groups
        self._source: ResolvedSource | None = None
        self._report: ValidationReport | None = None
        self._splits: DatasetSplits | None = None
        self._source_key = ""
        self._report_key = ""

    def load(self) -> ResolvedSource:
        """Pin revisions without modifying the caller's recipe."""
        source = mbpp.source(self._recipe)
        self._source = source
        self._source_key = self._fingerprint(source)
        self._report = None
        self._splits = None
        return source

    def _fingerprint(self, source: ResolvedSource) -> str:
        return digest(
            [source.recipe.model_dump(), self._profile.model_dump(), source.rows]
        )

    def _check_source(self, source: ResolvedSource) -> None:
        if (
            not isinstance(source, ResolvedSource)
            or source is not self._source
            or self._fingerprint(source) != self._source_key
        ):
            raise ValueError("Stale or mismatched source; load again")

    def validate(self, source: ResolvedSource) -> ValidationReport:
        """Collect rejection details and check provisional groups for leakage."""
        self._check_source(source)
        report = ValidationReport(
            validate_traces(source.rows, source.recipe, self._profile)
        )
        self._report = report
        self._report_key = digest(report.manifest)
        self._splits = None
        return report

    def _check_report(self, report: ValidationReport) -> None:
        if (
            not isinstance(report, ValidationReport)
            or report is not self._report
            or digest(report.manifest) != self._report_key
        ):
            raise ValueError("Stale or mismatched report; validate again")
        report.require_valid()

    def split(self, source: ResolvedSource, report: ValidationReport) -> DatasetSplits:
        """Accept audited assignments only after checking reviewed source identity."""
        self._check_source(source)
        self._check_report(report)
        if self._reviewed_groups is not None and (
            source.recipe.data.revision != self._recipe.data.revision
            or report.manifest["unique_tasks"] != self._reviewed_groups
        ):
            raise ValueError(
                "Training revision or task count differs from the reviewed split"
            )
        self._splits = DatasetSplits(source, report, report.manifest["assignments"])
        return self._splits

    def prepare(
        self, splits: DatasetSplits, preprocessor: SFTPreprocessor | None = None
    ) -> PreparedDataset:
        """Encode approved rows and join original validation questions by task ID."""
        if not isinstance(splits, DatasetSplits) or splits is not self._splits:
            raise ValueError("Stale or mismatched splits; validate and split again")
        self._check_source(splits.source)
        self._check_report(splits.report)
        recipe = splits.source.recipe
        if preprocessor is None:
            from transformers import AutoTokenizer

            preprocessor = SFTPreprocessor(
                AutoTokenizer.from_pretrained(
                    recipe.model.name, revision=recipe.model.revision
                )
            )
        raw: dict[str, list[Row]] = {}
        partitions: dict[str, list[Row]] = {}
        for name in ("train", "validation"):
            selected = set(splits.assignments[name])
            rows = [row for row in splits.source.rows if row["task_id"] in selected]
            raw[name], partitions[name] = preprocessor.transform(
                rows, recipe.training.max_length
            )
        tasks = mbpp.questions(
            splits.assignments["validation"], recipe.data.benchmark_revision
        )
        payload = {
            "raw": raw,
            "partitions": partitions,
            "tasks": tasks,
            "tools": splits.source.rows[0]["tools"],
        }
        report = {
            **splits.report.manifest,
            **preprocessor.metrics(partitions),
            "prepared_hash": digest(payload),
        }
        return PreparedDataset(recipe, payload, report)

    def run(self, preprocessor: SFTPreprocessor | None = None) -> PreparedDataset:
        """Run the same gates without writing experiment artifacts."""
        source = self.load()
        return self.prepare(self.split(source, self.validate(source)), preprocessor)
