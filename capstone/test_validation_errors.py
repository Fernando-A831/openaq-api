"""Invalid query params must return 422 with a JSON error body, never a 500."""

import pytest
from fastapi.testclient import TestClient

from openaq_api.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    "url",
    [
        # custom validator errors (#388) -> were 500
        "/v3/locations?bbox=10,10,0,0",  # xmin > xmax
        "/v3/locations?bbox=-200,0,0,10",  # longitude out of range
        "/v3/locations?coordinates=foo",
        "/v3/locations?coordinates=95,10&radius=1000",  # latitude out of range
        "/v3/locations?coordinates=1,1",  # coordinates without radius
        # pattern errors -> already 422, keep them that way
        "/v3/locations?bbox=1,2,3",
    ],
)
def test_invalid_query_returns_422(url):
    response = client.get(url)
    assert response.status_code == 422, response.text
    assert isinstance(response.json()["detail"], list)


def test_type_error_returns_json_not_string():
    # #328: request validation errors come back as a python repr string
    response = client.get("/v3/locations?limit=abc")
    assert response.status_code == 422
    assert isinstance(response.json(), dict), response.text
