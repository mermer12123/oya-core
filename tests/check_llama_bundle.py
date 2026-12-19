"""Verify that the frozen OYA distribution contains llama-cpp-python's native library folder."""
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("Usage: python tests/check_llama_bundle.py <PyInstaller onedir folder>")

dist = Path(sys.argv[1]).resolve()
candidates = [
    dist / "_internal" / "llama_cpp" / "lib",  # PyInstaller 6 default layout
    dist / "llama_cpp" / "lib",                # legacy onedir layout
]
lib_dir = next((p for p in candidates if p.is_dir()), None)
if lib_dir is None:
    checked = "\\n".join(str(p) for p in candidates)
    raise SystemExit(f"FAIL: llama_cpp/lib folder missing. Checked:\\n{checked}")

native_files = [
    p for p in lib_dir.rglob("*")
    if p.is_file() and p.suffix.lower() in {".dll", ".pyd"}
]
if not native_files:
    raise SystemExit(f"FAIL: {lib_dir} exists but contains no DLL/PYD native libraries.")

print(f"PASS: found {lib_dir}")
for path in native_files:
    print(f"  {path.relative_to(dist)} ({path.stat().st_size} bytes)")
