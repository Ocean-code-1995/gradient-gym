from gradient_gym.selection.preview import preview


def test_family_quota() -> None:
    rows = [
        {"name": str(i), "count": 2, "rank": i, "family": "q"} for i in range(1, 29)
    ]
    scan = {
        "identity": {"inventory": "test"},
        "modules": rows
        + [{"name": "model.embed_tokens.weight", "family": None, "count": 10}],
    }
    assert preview(scan, 25, True)["trainable"] == 24
    assert preview(scan, 50, False)["trainable"] == 28
