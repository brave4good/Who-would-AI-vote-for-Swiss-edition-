import os

from swiss_vote.envfiles import load_env_files


def test_load_env_files(tmp_path, monkeypatch):
    (tmp_path / "a.env").write_text("# c\nexport SV_A='1'\nSV_B=2\n\nSV_KEEP=new\n")
    (tmp_path / "ignored.txt").write_text("SV_C=3\n")
    monkeypatch.setenv("SV_KEEP", "old")
    for k in ("SV_A", "SV_B", "SV_C"):
        monkeypatch.delenv(k, raising=False)
    assert [p.name for p in load_env_files(tmp_path)] == ["a.env"]
    assert os.environ["SV_A"] == "1" and os.environ["SV_B"] == "2"
    assert os.environ["SV_KEEP"] == "old" and "SV_C" not in os.environ
