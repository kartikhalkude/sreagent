from app.deployment import deploy_v2, rollback_v1, get_deployment

def test_validation_values_are_from_state_not_hardcoded():
    rollback_v1()
    assert get_deployment()["status"] == "healthy"
    deploy_v2()
    assert get_deployment()["status"] == "degraded"
    rollback_v1()
    assert get_deployment()["status"] == "healthy"
