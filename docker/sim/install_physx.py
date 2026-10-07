"""Install SAPIEN's official, checksum-pinned PhysX GPU runtime at image build."""

import hashlib
import io
import json
from pathlib import Path
import urllib.request
import zipfile

VERSION = "105.1-physx-5.3.1.patch0"
SHA256 = "167a01aad7381afef963b89169968c289e7b653880a7a823c116d87ee5c00fc6"
URL = f"https://github.com/sapien-sim/physx-precompiled/releases/download/{VERSION}/linux-so.zip"

with urllib.request.urlopen(URL, timeout=120) as response:
    data = response.read()
if hashlib.sha256(data).hexdigest() != SHA256:
    raise RuntimeError("PhysX GPU archive checksum mismatch")
destination = Path("/opt/sim/physx") / VERSION
destination.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(io.BytesIO(data)) as archive:
    archive.extractall(destination)
library = destination / "libPhysXGpu_64.so"
if not library.is_file():
    raise RuntimeError("PhysX GPU library missing in verified archive")
Path("/opt/sim/physx-runtime.json").write_text(json.dumps(dict(
    version=VERSION, url=URL, archive_sha256=SHA256,
    library_sha256=hashlib.sha256(library.read_bytes()).hexdigest()), indent=2) + "\n")
