"""Validate a built Storybook output: story index and fixture scene metadata."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent

EXPECTED_STORY_IDS = {
    'demo-scenes-title--result',
    'demo-scenes-agenda--result',
    'demo-scenes-terminal--input',
    'demo-scenes-terminal--result',
    'demo-scenes-terminal-long-output--overview',
    'demo-scenes-terminal-long-output--focus',
    'demo-scenes-api--input',
    'demo-scenes-api--result',
    'demo-scenes-api-long-body--overview',
    'demo-scenes-api-long-body--focus',
    'demo-scenes-browser--input',
    'demo-scenes-browser--action',
    'demo-scenes-browser--result',
    'demo-scenes-diff--before',
    'demo-scenes-diff--after',
    'demo-scenes-closing--result',
}

FORBIDDEN_STORY_IDS = {'demo-scenes-terminal--action', 'demo-scenes-api--action'}

FIXTURE_MANIFEST = HERE / 'fixtures' / 'manifest.json'
THEMES = ('dark', 'light')


def fail(message):
    print(f'FAIL: {message}', file=sys.stderr)
    sys.exit(1)


def check_index(index_path):
    if not index_path.is_file():
        fail(f'story index not found: {index_path}')
    try:
        index = json.loads(index_path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        fail(f'story index is not valid JSON: {index_path} ({exc})')
    entries = index.get('entries')
    if not isinstance(entries, dict):
        fail(f'story index has no entries object: {index_path}')
    forbidden = FORBIDDEN_STORY_IDS & set(entries)
    if forbidden:
        fail(f'unexpected action stories present: {", ".join(sorted(forbidden))}')
    missing = EXPECTED_STORY_IDS - set(entries)
    if missing:
        fail(f'missing expected stories: {", ".join(sorted(missing))}')
    unexpected = set(entries) - EXPECTED_STORY_IDS
    if unexpected:
        fail(f'unexpected stories present: {", ".join(sorted(unexpected))}')
    non_story = sorted(
        story_id for story_id, entry in entries.items()
        if not isinstance(entry, dict) or entry.get('type') != 'story'
    )
    if non_story:
        fail(f'entries without type "story": {", ".join(non_story)}')


def check_metadata(static_root):
    try:
        manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f'cannot read fixture manifest {FIXTURE_MANIFEST}: {exc}')
    expected_ids = {scene['id'] for scene in manifest['scenes']}
    if len(expected_ids) != len(manifest['scenes']):
        fail('fixture manifest contains duplicate scene ids')
    for theme in THEMES:
        theme_dir = static_root / 'demo-fixture' / theme
        metadata_path = theme_dir / 'scene-metadata.json'
        if not metadata_path.is_file():
            fail(f'scene metadata not found: {metadata_path}')
        try:
            metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
        except json.JSONDecodeError as exc:
            fail(f'scene metadata is not valid JSON: {metadata_path} ({exc})')
        scenes = metadata.get('scenes')
        if not isinstance(scenes, list):
            fail(f'scene metadata has no scenes list: {metadata_path}')
        found_ids = {scene.get('id') for scene in scenes if isinstance(scene, dict)}
        missing = expected_ids - found_ids
        if missing:
            fail(f'{theme}: missing fixture scenes: {", ".join(sorted(missing))}')
        for scene in scenes:
            composition = scene.get('composition') if isinstance(scene, dict) else None
            if not isinstance(composition, str) or not composition:
                fail(f'{theme}: scene {scene.get("id")!r} has no composition file')
                continue
            composition_path = theme_dir / composition
            if not composition_path.is_file():
                fail(f'{theme}: composition file missing: {composition_path}')


def main(argv):
    if len(argv) > 2:
        print('usage: check_build.py [index.json]', file=sys.stderr)
        return 2
    index_path = Path(argv[1]).resolve() if len(argv) == 2 else HERE / 'storybook-static' / 'index.json'
    static_root = index_path.parent
    check_index(index_path)
    check_metadata(static_root)
    print(f'OK: {len(EXPECTED_STORY_IDS)} stories and {len(THEMES)} theme metadata sets validated ({index_path})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
