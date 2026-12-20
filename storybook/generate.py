"""Generate both Storybook themes from the canonical scene renderer."""
from pathlib import Path
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'src'))
from devloop.demo_theme import build_composition

public = HERE / 'public'
public.mkdir(exist_ok=True)
(public / '.demoignore').write_text('', encoding='utf-8')
shutil.copytree(HERE / 'fixtures' / 'captures', public / 'captures', dirs_exist_ok=True)
manifest = json.loads((HERE / 'fixtures' / 'manifest.json').read_text(encoding='utf-8'))
for preset in ('dark', 'light'):
    output = public / preset
    result = build_composition(manifest, artifact_root=public, output_dir=output, preset=preset)
    result.pop('composition_dir', None)
    (output / 'scene-metadata.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
