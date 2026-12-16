from okx_pump.evaluate import run
from test_engine_loader import write_tree


def test_deterministic_synthetic_report_bytes(tmp_path):
    snapshot = tmp_path/"snapshot"
    snapshot.mkdir()
    write_tree(snapshot, 1_685_481_600_000)
    out = tmp_path/"result"
    run(snapshot, out, n_usdt=1000)
    first = (out/"report.json").read_bytes(), (out/"report.md").read_bytes()
    run(snapshot, out, n_usdt=1000)
    assert first == ((out/"report.json").read_bytes(), (out/"report.md").read_bytes())
    info = run(snapshot, out, n_usdt=10_000, informational=True, seeds=range(2))
    assert "selected" not in info and "verdict" not in info
    assert (out/"report.json").read_bytes() == first[0]
