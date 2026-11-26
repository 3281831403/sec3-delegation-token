import deleg


def test_parse_token_keeps_empty_chain():
    token = deleg.parse_token(
        "delegator=alice;delegatee=bob;scope=read;depth=1;chain="
    )
    assert token["delegator"] == "alice"
    assert token["delegatee"] == "bob"
    assert token["scope"] == ["read"]
    assert token["depth"] == 1
    assert token["chain"] == []
    assert deleg.check_chain(token, "root") is False


def test_check_parties_matches_expected_pair():
    token = {"delegator": "alice", "delegatee": "bob"}
    assert (
        deleg.check_parties(token, {"delegator": "alice", "delegatee": "bob"})
        is True
    )
    assert (
        deleg.check_parties(token, {"delegator": "alice", "delegatee": "carol"})
        is False
    )


def test_check_scope_requires_exact_tokens():
    parent = {"scope": ["read"]}
    assert deleg.check_scope({"scope": ["read"]}, parent) is True
    assert deleg.check_scope({"scope": ["read:all"]}, parent) is False


def test_check_depth_respects_limit():
    policy = {"max_depth": 3}
    assert deleg.check_depth({"depth": 2}, policy) is True
    assert deleg.check_depth({"depth": 5}, policy) is False


def test_deleg_batch_checks_tokens_independently():
    tokens = [
        {
            "delegator": "alice",
            "delegatee": "bob",
            "scope": ["read"],
            "depth": 1,
            "chain": ["root", "alice", "bob"],
        },
        {
            "delegator": "carol",
            "delegatee": "bob",
            "scope": ["read"],
            "depth": 1,
            "chain": [],
        },
    ]
    result = deleg.deleg_batch(tokens, "root", {"max_depth": 3})
    assert result["ok"] is False
    assert [item["ok"] for item in result["results"]] == [True, False]