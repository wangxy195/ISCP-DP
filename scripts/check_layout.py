"""Check numbered source paths and the corresponding Java packages."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
features = []
for base in ('frontend/src/features', 'backend/src/main/java/com/iscp/dp'):
    codes = set()
    for file in (root / base).glob('DP-*/**/*'):
        if not file.is_file() or file.name.startswith('.'):
            continue
        level, code, module, name = file.relative_to(root / base).parts
        if not re.fullmatch(r'DP-\d{2}-\d{3}', code) or level != code[:5]:
            raise ValueError(file)
        prefix = code.replace('-', '').lower()
        if not name.startswith(prefix.capitalize()) or not re.fullmatch('[a-z]+', module):
            raise ValueError(file)
        if file.suffix == '.java':
            package = f'package com.iscp.dp.{prefix[:4]}.{prefix}.{module};'
            if package not in file.read_text().splitlines():
                raise ValueError(file)
        if file.suffix in {'.java', '.ts', '.vue'}:
            codes.add(code)
    features.append(codes)
if not features[0] or features[0] != features[1]:
    raise ValueError(features[0] ^ features[1])
print('Matched', len(features[0]), 'features:', *sorted(features[0]))
