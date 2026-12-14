"""Bounded fixed-horizon orchestration using the Native/Vanilla learner."""
from dataclasses import dataclass
from pathlib import Path

from cardx.recording import checkpoint_link
from cardx.resources import current_attempt
from cardx.run import train, validate


def absolute_train_until(session: "LearnerSession", stop_at: int):
    """H2-facing absolute-boundary helper.

    Preserves existing LearnerSession.train_until semantics. H1 callers continue to
    pass their full scientific horizon (config.steps). This helper does not enable
    live H2 execution by itself and performs no policy decisions.
    """
    return session.train_until(stop_at)


@dataclass(frozen=True)
class LearnerSession:
    root: Path
    config_file: Path
    panels: object
    reward_file: Path | None = None

    def train_until(self, boundary):
        self._require_budget()
        if self.root.exists():
            return self.resume(boundary)
        return train(self.root, config_file=self.config_file, reward_file=self.reward_file,
                     until=boundary, panels=self.panels)

    def resume(self, boundary):
        self._require_budget()
        return train(self.root, resume=True, until=boundary, panels=self.panels)

    def evaluate_fixed(self, *, frozen=True, event_sink=None):
        self._require_budget()
        return validate(self.root, frozen=frozen, panels=self.panels, event_sink=event_sink)

    def save(self):
        """Return the checkpoint already written at the last completed train boundary."""
        return checkpoint_link(self.root)

    def close(self):
        """Session operations own and close their environments before returning."""

    @staticmethod
    def _require_budget():
        if current_attempt() is None:
            raise RuntimeError("LearnerSession requires a journaled simulator reservation")
