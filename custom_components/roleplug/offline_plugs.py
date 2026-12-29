"""Which offline plugs are worth a warning, and which to stay quiet about.  (pure: no Home Assistant imports)

WHAT THIS DOES
    Only plugs of virtual switches in service are watched. One that has been offline for a day gets
    a warning; anything shorter is nobody's business. If every watched plug of one integration is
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

OFFLINE_FOR = timedelta(days=1)
"""Long enough for a router update, a power cut, or borrowing the plug for an afternoon."""
SEVERAL = 2

PLUG_OFFLINE = "plug_offline"
INTEGRATION_OFFLINE = "integration_offline"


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
    ignored: set[str] = field(default_factory=set)

    def look(self, watched: set[str], offline: set[str], now: datetime) -> None:
        """Which plugs matter now, and which of those are offline."""
        self.offline_since = {plug: self.offline_since.get(plug, now) for plug in watched & offline}
        self.ignored &= watched

    def next_due(self, now: datetime) -> datetime | None:
        """When the next plug will have been offline for long enough."""
        return min((since + OFFLINE_FOR for since in self.offline_since.values() if since + OFFLINE_FOR > now), default=None)

    def warnings(self, integration_of: dict[str, str | None], now: datetime) -> list[Warning]:
        """integration_of: every watched plug's integration, None if unknown."""
        due = {plug for plug, since in self.offline_since.items() if now - since >= OFFLINE_FOR}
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
