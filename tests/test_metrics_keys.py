"""Phase 0 configuration contract checks."""

from heatscape.config import load_config


def test_phase0_config_loads_and_has_four_epochs():
    config = load_config()
    assert set(config["epochs"]) == {1995, 2005, 2015, 2025}
    assert len(config["lulc"]["classes"]) == 5
    assert config["grid"]["cell_size_m"] == 500


def test_phase0_metric_log_roundtrip(tmp_path, monkeypatch):
    from heatscape import metrics

    monkeypatch.setattr(metrics, "p", lambda *parts: tmp_path.joinpath(*parts))
    metrics.log_metric("smoke.test", 1, "test value")
    assert '"value": 1' in tmp_path.joinpath("results", "metrics.json").read_text()
