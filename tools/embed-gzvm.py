"""Replace only usr/bin/crosvm, preserving the pinned Android runtime libraries."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

src, assets = map(Path, sys.argv[1:])
expected = '013a933564bf12409c6e567b9d6ddf4f605104ed'
if (src / 'source.txt').read_text().strip() != expected:
    sys.exit('Unexpected crosvm source revision')
binary = (src / 'crosvm').read_bytes()
if (binary[:6] != b'\x7fELF\x02\x01' or binary[18:20] != b'\xb7\0'
        or b'GZVM_IDLE_AP_MS' not in binary
        or b'GZVM_PHONE_PLACEMENT' not in binary or b'/system/bin/linker64' not in binary):
    sys.exit('Expected a Bionic AArch64 build with phone placement')
manifest = assets / 'prebuilt-arm64-v8a.json'
tar = assets / 'prebuilt-arm64-v8a.tar.xz'
temp = tar.with_suffix('.tmp')
data = json.loads(manifest.read_text())
target = 'usr/bin/crosvm'
entry, = [e for e in data['hash'] if e['file'] == target and e['source'] == 'prebuilt']
count = 0
with tarfile.open(tar, 'r:xz') as old, tarfile.open(temp, 'w:xz', preset=4) as new:
    for member in old:
        stream = old.extractfile(member) if member.isfile() else None
        if member.name.removeprefix('./') == target:
            if stream is None or hashlib.sha256(stream.read()).hexdigest() != entry['sha256']:
                sys.exit('Original crosvm does not match manifest')
            count += 1
            stream = io.BytesIO(binary)
            member.size = len(binary)
            member.pax_headers.pop('size', None)
        new.addfile(member, stream)
if count != 1:
    sys.exit('Expected one crosvm')
entry['sha256'] = hashlib.sha256(binary).hexdigest()
with tarfile.open(temp) as check:
    item, = [m for m in check if m.name.removeprefix('./') == target]
    if check.extractfile(item).read() != binary:
        sys.exit('Archive verification failed')
temp.replace(tar)
manifest.write_text(json.dumps(data, indent=2) + '\n')
print(target, expected, entry['sha256'])
