"""Verify the published evidence files against the upload manifest."""
import hashlib, json, pathlib
base = pathlib.Path(__file__).resolve().parents[2]
folder = base / "validation/step5"
manifest = json.loads((folder / "UPLOAD_MANIFEST.json").read_text())
# Files removed or edited for the public release are listed, with their
# original and new SHA-256, in tools/RELEASE_CHANGES.json.
release = json.loads((base / "tools/RELEASE_CHANGES.json").read_text())
removed = set(release["removed"])
edited = {k: v["release_sha256"] for k, v in release["edited"].items()}
restored = set(release["restored_by_fetch"])
checked = skipped = 0
for entry in manifest["files"]:
    path = entry["path"]
    if path in removed:
        skipped += 1
        continue
    if path in restored and not (base / path).exists():
        raise SystemExit(f"{path} is missing: run python3 tools/fetch_third_party.py first")
    data = (base / path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == edited.get(path, entry["sha256"]), path
    checked += 1
print(f"PASS: {checked} published files ({skipped} third-party archives not redistributed)")
