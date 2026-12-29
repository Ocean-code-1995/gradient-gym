"""Prepare training and evaluation inputs without requiring a run directory.

DataPipeline coordinates source loading, trace validation, grouped splitting
and SFT preprocessing. The experiment adapter in pipeline.preparation persists
the resulting PreparedDataset for training and evaluation workers.
"""

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.config.profiles import EffectiveProfile

from .contracts import DatasetSplits, PreparedDataset, ResolvedSource, ValidationReport
from .loaders import mbpp
from .preprocessing.sft import SFTPreprocessor
from .validation.traces import validate as validate_traces


class DataPipeline:
    """Coordinate reproducible preparation for one active source at a time.

    Use the stages individually to inspect rejected rows before tokenization,
    or call run for the same checks in one pass. Reloading invalidates prior
    reports and splits; revalidating invalidates the previous split.

    Args:
        recipe: Experiment settings copied before resolving source revisions.
        profile: Effective limits on the number of distinct tasks per split.
        reviewed_groups: Expected count of distinct source tasks for a reviewed
            run. When supplied, the dataset revision must also match the recipe.
    """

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
        """Resolve pinned inputs and begin a new preparation without mutating the recipe."""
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
        """Collect rejection details and check provisional groups for leakage.

        Returns:
            A report that can be saved even if malformed rows prevent splitting.

        Raises:
            ValueError: If the source changed, the split is infeasible or identical
                conversations would appear in different selected partitions.
        """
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
        """Accept assignments only for this pipeline's current source and report.

        Raises:
            ValueError: If either input is stale, rows were rejected or the source
                differs from the reviewed revision or task count.
        """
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
        """Transform validated splits into training and evaluation inputs.

        Both training and validation traces supply SFT loss targets. For the
        separate benchmark comparison, join validation IDs to original MBPP
        questions and tests without exposing teacher solutions.

        Args:
            splits: Current assignments returned by this instance's split method.
            preprocessor: SFT transformation to use. By default, construct one
                with the tokenizer from the resolved model revision.

        Returns:
            Aligned conversations and token labels, benchmark tasks and tools,
            the resolved recipe and quality diagnostics. A training-only split
            has no validation questions.

        Raises:
            ValueError: If inputs changed, targets are invalid or benchmark
                questions cannot be matched unambiguously.
        """
        if not isinstance(splits, DatasetSplits) or splits is not self._splits:
            raise ValueError("Stale or mismatched splits; validate and split again")
        self._check_source(splits.source)
        self._check_report(splits.report)
        recipe = splits.source.recipe
        if preprocessor is None:
            from transformers import AutoTokenizer

            from gradient_gym.models.library import source as model_source

            preprocessor = SFTPreprocessor(
                AutoTokenizer.from_pretrained(
                    model_source(recipe.model.name, recipe.model.revision),
                    revision=recipe.model.revision,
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
        """Load and prepare a fresh source without writing experiment artifacts.

        Omit the preprocessor to defer tokenizer loading until validation and
        split checks pass.
        """
        source = self.load()
        return self.prepare(self.split(source, self.validate(source)), preprocessor)
