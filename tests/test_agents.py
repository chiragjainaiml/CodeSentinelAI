from app.agents.contracts import (
    AgentMessage,
    AgentRole,
    AgentStatus
)


def test_agent_message_creation():
    message = AgentMessage(
        sender=AgentRole.ANALYZER,
        receiver=AgentRole.CODER,
        content="Potential bug detected"
    )

    assert message.sender == AgentRole.ANALYZER
    assert message.receiver == AgentRole.CODER
    assert message.status == AgentStatus.IDLE
    assert message.message_id
    assert message.timestamp


def test_agent_message_unique_ids():
    first = AgentMessage(
        AgentRole.ANALYZER,
        AgentRole.CODER,
        "Bug one"
    )

    second = AgentMessage(
        AgentRole.ANALYZER,
        AgentRole.CODER,
        "Bug two"
    )

    assert first.message_id != second.message_id
