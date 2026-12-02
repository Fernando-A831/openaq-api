"""parameter_dependency_from_model must keep Path params as Path params.

On pydantic >= 2.12 a field like `x: Int32 = Path(...)` is merged into a
plain FieldInfo, which used to make the app fail at startup with
"Cannot use `Query` for path param".
"""

import inspect

import fastapi.params
from fastapi import Path, Query

from openaq_api.v3.models.queries import Int32, QueryBaseModel


class PathAndQuery(QueryBaseModel):
    things_id: Int32 = Path(..., description="path id")
    limit: int = Query(100, description="page size")


def test_int32_path_field_stays_a_path_param():
    params = inspect.signature(PathAndQuery.depends()).parameters
    assert isinstance(params["things_id"].default, fastapi.params.Path)
    assert isinstance(params["limit"].default, fastapi.params.Query)
    assert params["limit"].default.default == 100


def test_app_routes_build():
    from openaq_api.main import app

    assert any(r.path == "/v3/parameters/{parameters_id}/latest" for r in app.routes)
