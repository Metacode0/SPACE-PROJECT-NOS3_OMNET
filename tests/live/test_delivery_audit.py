import importlib.util
import io
from pathlib import Path
import tarfile


MODULE = Path(__file__).resolve().parents[2] / "live_ot/tools/delivery_audit.py"
spec = importlib.util.spec_from_file_location("delivery_audit_test", MODULE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_missing_and_stale_dependencies_are_reported_without_extraction(tmp_path):
    repo = tmp_path / "repo"
    (repo / "console").mkdir(parents=True)
    (repo / "console/dbview.py").write_bytes(b"current")
    archive = tmp_path / "bundle.tar.gz"
    with tarfile.open(archive, "w:gz") as bundle:
        member = tarfile.TarInfo("bundle/SPACE_PROJECT/console/dbview.py")
        member.size = len(b"old")
        bundle.addfile(member, io.BytesIO(b"old"))
    result = audit.audit(archive, repo)
    row = next(r for r in result["dependencies"] if r["dependency"] == "console/dbview.py")
    assert row["archive_matches"] == 1
    assert row["matches_current_workspace"] is False
    assert "live_ot/scripts/assurance.sh" in result["missing_from_archive"]
    assert result["standalone_reproducibility_verified"] is False
    assert not (tmp_path / "bundle").exists()


def test_matching_dependency_does_not_imply_a_standalone_package(tmp_path):
    (tmp_path / "console").mkdir()
    (tmp_path / "console/dbview.py").write_bytes(b"same")
    archive = tmp_path / "bundle.tar.gz"
    with tarfile.open(archive, "w:gz") as bundle:
        member = tarfile.TarInfo("SPACE_PROJECT/console/dbview.py")
        member.size = 4
        bundle.addfile(member, io.BytesIO(b"same"))
    result = audit.audit(archive, tmp_path)
    row = next(r for r in result["dependencies"] if r["dependency"] == "console/dbview.py")
    assert row["matches_current_workspace"] is True
    assert result["status"] == "NEEDS_REVIEW"
