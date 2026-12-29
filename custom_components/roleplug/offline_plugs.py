"""Which offline plugs are worth a warning, and which to stay quiet about.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Only plugs of virtual switches in service are watched. One that has been offline for as long as
    its switch says (settings_keys.WARN_OFFLINE_AFTER) gets a warning. If every watched plug of one integration is
    offline, that's one warning about the integration: probably its hub, not eight broken plugs.
    A plug whose warning was ignored stays ignored, also when it comes back and drops out again,
    until it's out of service. Putting it back in service is a fresh start.
READS
    What's passed in.
WRITES
    Nothing. Returns answers.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .settings_keys import NEVER

SEVERAL = 2

PLUG_OFFLINE = "plug_offline"
INTEGRATION_OFFLINE = "integration_offline"


def wait_of(setting: str) -> timedelta | None:
    """None: never warn."""
    return None if setting == NEVER else timedelta(hours=int(setting))


@dataclass(frozen=True)
class Warning:
    kind: str
    about: str
    """The plug's entity id, or the integration."""
    plugs: tuple[str, ...]
    ignored: bool = False

    @property
    def issue_id(self) -> str:
        return f"{self.kind}_{self.about}"


@dataclass
class OfflinePlugs:
    offline_since: dict[str, datetime] = field(default_factory=dict)
    due_after: dict[str, timedelta] = field(default_factory=dict)
    """How long each watched plug may be offline."""
    ignored: set[str] = field(default_factory=set)

    def look(self, watched: dict[str, timedelta], offline: set[str], now: datetime) -> None:
        """Which plugs matter now, how long each may be offline, and which of them are."""
        self.due_after = watched
        self.offline_since = {plug: self.offline_since.get(plug, now) for plug in watched if plug in offline}
        self.ignored &= set(watched)

    def _due(self) -> dict[str, datetime]:
        return {plug: since + self.due_after[plug] for plug, since in self.offline_since.items()}

    def next_due(self, now: datetime) -> datetime | None:
        """When the next plug will have been offline for long enough."""
        return min((due for due in self._due().values() if due > now), default=None)

    def warnings(self, integration_of: dict[str, str | None], now: datetime) -> list[Warning]:
        """integration_of: every watched plug's integration, None if unknown."""
        due = {plug for plug, due_at in self._due().items() if due_at <= now}
        by_integration: dict[str, list[str]] = defaultdict(list)
        for plug, integration in integration_of.items():
            if integration and plug not in self.ignored:
                by_integration[integration].append(plug)
        together = {
            integration: tuple(sorted(plugs))
            for integration, plugs in by_integration.items()
            if len(plugs) >= SEVERAL and due.issuperset(plugs)
        }
        in_one = {plug for plugs in together.values() for plug in plugs}
        return [
            *(Warning(INTEGRATION_OFFLINE, integration, plugs) for integration, plugs in sorted(together.items())),
            *(Warning(PLUG_OFFLINE, plug, (plug,), plug in self.ignored) for plug in sorted(due - in_one)),
        ]
