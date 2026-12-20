"""OpenAPI contracts for the migrated studio client. No second schema."""

from kural.main import create_app


def test_studio_openapi_exposes_migrated_response_models():
    spec = create_app().openapi()
    schemas = spec["components"]["schemas"]
    for name in (
        "ProjectOut",
        "ProjectDetailOut",
        "AssetOut",
        "VersionOut",
        "JobOut",
        "IdeaOut",
        "DeliveryOut",
        "CapabilitiesOut",
        "HealthReadyOut",
    ):
        assert name in schemas
        assert schemas[name]["properties"]
    project = spec["paths"]["/api/projects"]["get"]["responses"]["200"]["content"]
    project_schema = project["application/json"]["schema"]
    assert project_schema["items"]["$ref"].endswith("/ProjectOut")
    asset = spec["paths"]["/api/assets/{asset_id}"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]
    assert asset["schema"]["$ref"].endswith("/AssetOut")
