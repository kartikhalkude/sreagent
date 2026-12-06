from app.deployment import deploy_v2, rollback_v1, get_deployment

def test_real_deployment_state_transitions():
    rollback_v1()
    initial = get_deployment()
    assert initial["current_version"] == "v1"
    faulty = deploy_v2()
    assert faulty["current_version"] == "v2"
    assert faulty["database_config"]["valid"] is False
    recovered = rollback_v1()
    assert recovered["current_version"] == "v1"
    assert recovered["database_config"]["valid"] is True
