from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


class AgentRole(str, Enum):
    ANALYZER = "analyzer"
    CODER = "coder"
    TESTER = "tester"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentMessage:
    sender: AgentRole
    receiver: AgentRole
    content: str
    status: AgentStatus = AgentStatus.IDLE

    message_id: str = None
    timestamp: str = None

    def __post_init__(self):
        if not self.message_id:
            self.message_id = str(uuid4())

        if not self.timestamp:
            self.timestamp = datetime.now(
                timezone.utc
            ).isoformat()
