from uuid import uuid4

import pytest

from orvexa.turns import TurnEvent, project_turn


def test_turn_projection_and_uncertainty():
    ids = dict(session=uuid4(), turn=uuid4(), authored=uuid4())
    def event(kind, text=""):
        return TurnEvent(id=uuid4(), kind=kind, text=text, **ids)
    start = [event("intent"), event("dispatch"), event("chunk", "  λ\n"), event("chunk", "日本語  ")]
    assert project_turn(start).text == "  λ\n日本語  "
    assert project_turn(start + [event("unknown")]).state == "unknown"
    assert project_turn(start + [event("completed")]).state == "completed"
    assert project_turn(start + [event("cancelled")]).text == "  λ\n日本語  "
    with pytest.raises(ValueError, match="transition"):
        project_turn(start + [event("failed")])
    with pytest.raises(ValueError, match="transition"):
        project_turn(start + [event("unknown"), event("dispatch")])
    with pytest.raises(ValueError, match="duplicate"):
        project_turn(start + [start[-1]])
    with pytest.raises(ValueError, match="foreign"):
        project_turn(start + [event("chunk").model_copy(update={"session": uuid4()})])
    with pytest.raises(ValueError, match="transition"):
        project_turn([start[0], event("chunk", "unobserved")])
    assert project_turn([start[0], event("failed")]).state == "failed"
