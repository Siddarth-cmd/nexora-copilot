from app.services.ai_gateway import Choice
from app.services.copilot_conversation import accept_conversation


def test_followup_is_grounded_and_indexes_are_independent():
    options = [{"id": "C0", "focus": "practice"}, {"id": "C1", "focus": "gaps"}]
    pick = Choice(field="choice", index=1, value="C1")
    advice = Choice(field="guidance", index=0, value="Allocate one hour to SQL and one to testing.")
    assert accept_conversation([pick, advice], options) == {"focus": "gaps", "guidance": [advice.value]}
    for invalid in [advice.model_copy(update={"index": 1}),
                    advice.model_copy(update={"value": "Review SQL. You have completed the interview."}),
                    advice.model_copy(update={"value": "I submitted the application."})]:
        assert accept_conversation([pick, invalid], options) is None
    assert accept_conversation([pick.model_copy(update={"value": "C0"}), advice], options) is None
