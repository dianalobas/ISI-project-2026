"""Testy API we Flasku (komunikacja frontend ↔ backend)."""

import io

DATASET = "przyklad_mini.json"


def process(client, dataset=DATASET, **params):
    return client.post(f"/api/datasets/{dataset}/process", json=params)


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_frontend_is_served(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Trzy klastry" in response.data
    assert client.get("/js/app.js").mimetype in {"application/javascript", "text/javascript"}


def test_datasets_list(client):
    payload = client.get("/api/datasets").get_json()

    assert [dataset["id"] for dataset in payload["datasets"]] == [DATASET]
    assert payload["datasets"][0]["format"] == "json"
    assert payload["active"] is None
    assert payload["defaults"]["max_features"] == 5000


def test_summary_and_documents_require_processed_dataset(client):
    for url in ("/api/summary", "/api/documents", "/api/documents/space-01"):
        response = client.get(url)

        assert response.status_code == 404
        assert response.get_json()["error"]["code"] == "no_active_dataset"


def test_process_returns_summary_and_sets_active_dataset(client):
    response = process(client, min_df=1)

    assert response.status_code == 200
    summary = response.get_json()["summary"]
    assert summary["counts"]["documents"] == 30
    assert summary["params"]["min_df"] == 1
    assert client.get("/api/datasets").get_json()["active"] == DATASET
    assert client.get("/api/summary").get_json()["summary"]["tfidf"] == summary["tfidf"]


def test_process_without_body_uses_defaults(client):
    response = client.post(f"/api/datasets/{DATASET}/process")

    assert response.status_code == 200
    assert response.get_json()["summary"]["params"]["stop_words"] == "english"


def test_process_rejects_bad_requests(client):
    assert process(client, dataset="missing.csv").status_code == 404
    assert process(client, max_df=7).get_json()["error"]["code"] == "invalid_params"
    assert process(client, min_df=1000).get_json()["error"]["code"] == "vectorization_failed"

    broken = client.post(f"/api/datasets/{DATASET}/process", data="{oops", content_type="application/json")
    assert broken.status_code == 400
    assert broken.get_json()["error"]["code"] == "invalid_json"


def test_dataset_id_cannot_escape_data_directory(client):
    for dataset in ("..%2F..%2Frun.py", "%2E%2E%5Crequirements.txt", "..%2Fprzyklad_mini.json"):
        # 404 – nie ma takiego zbioru; 405 – adres z ukośnikiem nie trafia w ogóle do API
        assert client.post(f"/api/datasets/{dataset}/process").status_code in {404, 405}
    assert client.get("/api/datasets").get_json()["active"] is None


def test_documents_pagination(client):
    process(client)

    first = client.get("/api/documents?per_page=12").get_json()
    last = client.get("/api/documents?per_page=12&page=3").get_json()

    assert (first["total"], first["pages"], len(first["documents"])) == (30, 3, 12)
    assert len(last["documents"]) == 6
    assert set(first["documents"][0]) == {"id", "title", "category", "snippet", "clean_snippet", "n_words", "n_tokens"}
    assert client.get("/api/documents?page=0").status_code == 400
    assert client.get("/api/documents?per_page=1000").status_code == 400
    assert client.get("/api/documents?page=abc").status_code == 400


def test_documents_filtering(client):
    process(client)

    cooking = client.get("/api/documents?category=cooking&per_page=50").get_json()
    search = client.get("/api/documents?q=GOALKEEPER").get_json()
    nothing = client.get("/api/documents?q=no-such-phrase").get_json()

    assert cooking["total"] == 10
    assert {document["category"] for document in cooking["documents"]} == {"cooking"}
    assert search["total"] == 3
    assert (nothing["total"], nothing["pages"], nothing["documents"]) == (0, 1, [])


def test_single_document(client):
    process(client)

    document = client.get("/api/documents/space-02").get_json()["document"]

    assert document["title"] == "Mars rover"
    assert document["text"].startswith("The rover landed on Mars")
    assert "rover" in document["clean_text"].split()
    assert document["top_terms"][0]["tfidf"] >= document["top_terms"][-1]["tfidf"]
    assert client.get("/api/documents/nope").get_json()["error"]["code"] == "document_not_found"


def test_upload_valid_dataset(client):
    content = "text,category\nRockets fly to orbit,space\nBake the bread in the oven,cooking\n".encode()

    response = client.post("/api/datasets", data={"file": (io.BytesIO(content), "moje dane.csv")})

    assert response.status_code == 201
    dataset = response.get_json()["dataset"]
    assert (dataset["id"], dataset["source"], dataset["n_documents"]) == ("moje_dane.csv", "upload", 2)
    assert "moje_dane.csv" in [item["id"] for item in client.get("/api/datasets").get_json()["datasets"]]
    assert process(client, dataset="moje_dane.csv", min_df=1, max_df=1).status_code == 200


def test_upload_does_not_overwrite_existing_dataset(client):
    content = b'[{"text": "first"}]'

    response = client.post("/api/datasets", data={"file": (io.BytesIO(content), DATASET)})

    assert response.get_json()["dataset"]["id"] == "przyklad_mini-2.json"
    assert process(client).get_json()["summary"]["counts"]["documents"] == 30


def test_upload_rejects_invalid_files(client):
    cases = [
        ({}, "missing_file"),
        ({"file": (io.BytesIO(b"hello"), "notes.txt")}, "unsupported_format"),
        ({"file": (io.BytesIO(b"id,title\n1,x\n"), "bad.csv")}, "invalid_dataset"),
        ({"file": (io.BytesIO(b"{broken"), "bad.json")}, "invalid_dataset"),
    ]
    for data, code in cases:
        response = client.post("/api/datasets", data=data, content_type="multipart/form-data")

        assert response.status_code == 400
        assert response.get_json()["error"]["code"] == code
    # odrzucone pliki nie zostają na serwerze
    assert len(client.get("/api/datasets").get_json()["datasets"]) == 1


def test_unknown_api_path_returns_json_error(client):
    response = client.get("/api/nope")

    assert response.status_code == 404
    assert "error" in response.get_json()
