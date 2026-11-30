import json

import pytest

from model_client.authorization import AuthorizationDenied, request_bytes
from model_client.projection_policy import authorize_projection, schema_sha, sha


@pytest.mark.parametrize("operation", ["plan", "answer", "repair"])
def test_dynamic_projection_and_restricted_field_denial(tmp_path, operation):
    policy = {
        "format": "visionq-application-projection-v1",
        "scope": "application-only",
        "generation_endpoint": "http://model.invalid/v1/chat/completions",
        "generation_model": "fixture",
        "embedding_endpoint": "http://model.invalid/v1/embeddings",
        "embedding_model": "fixture",
        "query_prefix": "",
        "document_prefix": "",
        "questions": {"q": "Generic application question"},
        "passages": {"p": sha("Approved application text")},
        "document_text_hashes": [],
        "prompt_hashes": {operation: sha("prompt")},
        "schema_hashes": {operation: schema_sha({})},
        "review_reference": "synthetic test only",
    }
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(policy))
    context = {"question_id": "q", "question": policy["questions"]["q"]}
    if operation != "plan":
        context["evidence"] = {
            "evidence_kind": "application-only",
            "facts": [],
            "passages": [{"reference": "p", "text": "Approved application text"}],
        }
    if operation == "repair":
        context["repair_requested"] = True

    def body():
        return request_bytes(
            {
                "model": "fixture",
                "temperature": 0,
                "max_tokens": 500,
                "messages": [
                    {"role": "system", "content": "prompt"},
                    {"role": "user", "content": json.dumps(context)},
                ],
                "structured_outputs": {"json": {}},
            }
        )

    authorize_projection(policy["generation_endpoint"], operation, body(), path)
    approved_id, approved_question = context["question_id"], context["question"]
    context["question_id"], context["question"] = "unknown-private-id", None
    with pytest.raises(AuthorizationDenied):
        authorize_projection(policy["generation_endpoint"], operation, body(), path)
    context["question_id"], context["question"] = approved_id, approved_question
    context["snapshot"] = {"detector": "private"}
    with pytest.raises(AuthorizationDenied):
        authorize_projection(policy["generation_endpoint"], operation, body(), path)
    del context["snapshot"]
    if operation != "plan":
        context["evidence"]["passages"][0]["text"] = "unapproved text"
        with pytest.raises(AuthorizationDenied):
            authorize_projection(policy["generation_endpoint"], operation, body(), path)


@pytest.mark.parametrize("operation", ["embed_queries", "embed_documents"])
def test_embedding_projection_only_allows_approved_exact_text(tmp_path, operation):
    policy = {
        "format": "visionq-application-projection-v1",
        "scope": "application-only",
        "generation_endpoint": "http://model.invalid/v1/chat/completions",
        "generation_model": "fixture",
        "embedding_endpoint": "http://model.invalid/v1/embeddings",
        "embedding_model": "fixture",
        "query_prefix": "q: ",
        "document_prefix": "d: ",
        "questions": {"q": "Approved question"},
        "passages": {},
        "document_text_hashes": [sha("Approved document")],
        "prompt_hashes": {},
        "schema_hashes": {},
        "review_reference": "synthetic test only",
    }
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(policy))
    text = (
        "q: Approved question"
        if operation == "embed_queries"
        else "d: Approved document"
    )
    authorize_projection(
        policy["embedding_endpoint"],
        operation,
        request_bytes({"model": "fixture", "input": [text]}),
        path,
    )
    for texts in [
        [text, "private"],
        [text + " changed"],
        [text.removeprefix("q: ").removeprefix("d: ")],
    ]:
        with pytest.raises(AuthorizationDenied):
            authorize_projection(
                policy["embedding_endpoint"],
                operation,
                request_bytes({"model": "fixture", "input": texts}),
                path,
            )
