def test_deanonymize_round_trip(client):
    # Anonymize first to get a mapping.
    a = client.post(
        "/api/anonymize",
        json={
            "text": "Jan Kowalski i Anna Nowak, PESEL: 92010212345",
            "return_mapping": True,
        },
    ).get_json()
    masked = a["anonymized_text"]
    mapping = a["mapping"]

    # Deanonymize back to original.
    d = client.post(
        "/api/deanonymize",
        json={"anonymized_text": masked, "mapping": mapping},
    )
    assert d.status_code == 200
    body = d.get_json()
    assert body["original_text"] == "Jan Kowalski i Anna Nowak, PESEL: 92010212345"
    assert body["replacements_made"] == 3


def test_deanonymize_400_when_mapping_missing(client):
    resp = client.post("/api/deanonymize", json={"anonymized_text": "[OSOBA]"})
    assert resp.status_code == 400


def test_deanonymize_400_when_mapping_not_dict(client):
    resp = client.post(
        "/api/deanonymize",
        json={"anonymized_text": "[OSOBA]", "mapping": ["nope"]},
    )
    assert resp.status_code == 400


def test_deanonymize_long_mask_replaced_before_short(client):
    """Bug guard: [OSOBA_10] must not be partially matched as [OSOBA_1]."""
    resp = client.post(
        "/api/deanonymize",
        json={
            "anonymized_text": "X [OSOBA_10] Y [OSOBA_1] Z",
            "mapping": {"[OSOBA_1]": "Adam", "[OSOBA_10]": "Zofia"},
        },
    )
    body = resp.get_json()
    assert body["original_text"] == "X Zofia Y Adam Z"
