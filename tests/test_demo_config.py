import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from devloop.demo_config import ConfigError, resolve


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "music.mp3").write_bytes(b"ID3")
        (self.root / "narration.wav").write_bytes(b"RIFF")

    def write(self, name, data):
        path = self.root / name
        path.write_text(data)
        return path

    def test_layering_and_safe_defaults(self):
        project = self.write("project.toml", '[demo]\nfps=24\n[demo.music]\nvolume=0.4\n')
        task = self.write("task.toml", '[demo]\nfps=30\ntheme_preset="light"\n[demo.theme]\nviolet="#112233"\n')
        config = resolve(project, task, artifact_root=self.root)
        self.assertEqual(config["fps"], 30)
        self.assertEqual(config["theme_preset"], "light")
        self.assertEqual(config["music"]["volume"], 0.4)
        self.assertEqual(config["theme"]["violet"], "#112233")
        self.assertFalse(config["music"]["enabled"])
        self.assertFalse(config["narration"]["enabled"])

    def test_invalid_and_unlicensed_audio_are_rejected(self):
        for body in ('[demo]\nfps=0\n', '[demo]\nunknown=1\n',
                     '[demo.music]\nenabled=true\npath="../secret"\nlicense="x"\n'):
            with self.subTest(body=body):
                path = self.write("task.toml", body)
                with self.assertRaises(ConfigError):
                    resolve(task=path, artifact_root=self.root)
        path = self.write("task.toml", '[demo.narration]\nenabled=true\n')
        with patch('devloop.demo_config.sys.platform', 'linux'):
            with self.assertRaises(ConfigError):
                resolve(task=path, artifact_root=self.root)

    def test_defaults_when_both_configs_omitted(self):
        config = resolve(None, None, artifact_root=self.root)
        self.assertEqual(config["width"], 1920)
        self.assertEqual(config["height"], 1080)
        self.assertEqual(config["fps"], 30)
        self.assertIs(config["cache"], True)
        self.assertEqual(config["theme_preset"], "dark")
        self.assertEqual(config["theme"], {})
        self.assertFalse(config["music"]["enabled"])
        self.assertFalse(config["narration"]["enabled"])
        self.assertEqual(config["music"]["volume"], 0.2)
        self.assertEqual(config["ducking"], 0.5)

    def test_defaults_are_not_shared_between_resolves(self):
        first = resolve(None, None, artifact_root=self.root)
        first["music"]["volume"] = 0.99
        first["theme"]["violet"] = "#000000"
        second = resolve(None, None, artifact_root=self.root)
        self.assertEqual(second["music"]["volume"], 0.2)
        self.assertEqual(second["theme"], {})

    def test_full_precedence_project_then_task(self):
        project = self.write("project.toml", """
[demo]
fps = 24
width = 1280
height = 720
ducking = 0.5
theme_preset = "dark"

[demo.theme]
violet = "#334455"

[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"
volume = 0.3

[demo.narration]
enabled = true
voice = "echo"
path = "narration.wav"
volume = 0.8
""")
        cases = [
            ("[demo]\nfps = 30\n", {
                "fps": 30}),
            ("[demo]\nheight = 1080\nducking = 0.75\n", {
                "height": 1080, "ducking": 0.75}),
            ("[demo]\nfps = 30\n[demo.music]\nvolume = 0.9\n", {
                "fps": 30,
                "music": {"enabled": True, "path": "music.mp3",
                          "license": "CC-BY-4.0", "volume": 0.9}}),
            ("[demo.music]\nenabled = false\n", {
                "music": {"enabled": False, "path": "music.mp3",
                          "license": "CC-BY-4.0", "volume": 0.3}}),
            ("[demo.theme]\nviolet = \"#667788\"\n", {
                "theme": {"violet": "#667788"}}),
            ("[demo]\nfps = 30\n[demo.narration]\nvoice = \"shimmer\"\n", {
                "fps": 30,
                "narration": {"enabled": True, "voice": "shimmer",
                              "path": "narration.wav", "volume": 0.8}}),
        ]
        for task_body, overrides in cases:
            with self.subTest(task=task_body.strip().splitlines()[0]):
                task = self.write("task.toml", task_body)
                config = resolve(project, task, artifact_root=self.root)
                expected = {
                    "width": 1280, "height": 720, "fps": 24, "cache": True,
                    "theme": {"violet": "#334455"}, "theme_preset": "dark",
                    "music": {"enabled": True, "path": "music.mp3",
                              "license": "CC-BY-4.0", "volume": 0.3},
                    "narration": {"enabled": True, "voice": "echo",
                                  "path": "narration.wav", "volume": 0.8},
                    "ducking": 0.5,
                }
                for key, value in overrides.items():
                    if isinstance(value, dict):
                        expected[key] = {**expected[key], **value}
                    else:
                        expected[key] = value
                self.assertEqual(config, expected)

    def test_audio_settings_inherited_intact_when_task_overrides_unrelated_field(self):
        project = self.write("project.toml", """
[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"
volume = 0.35

[demo.narration]
enabled = true
voice = "echo"
path = "narration.wav"
volume = 0.9

[demo]
ducking = 0.4
""")
        task = self.write("task.toml", "[demo]\nfps = 60\n")
        config = resolve(project, task, artifact_root=self.root)
        self.assertEqual(config["fps"], 60)
        self.assertEqual(config["music"], {"enabled": True, "path": "music.mp3",
                                           "license": "CC-BY-4.0", "volume": 0.35})
        self.assertEqual(config["narration"], {"enabled": True, "voice": "echo",
                                               "path": "narration.wav", "volume": 0.9})
        self.assertEqual(config["ducking"], 0.4)

    def test_task_disables_music_only_and_narration_persists(self):
        project = self.write("project.toml", """
[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"
volume = 0.35

[demo.narration]
enabled = true
voice = "echo"
path = "narration.wav"
volume = 0.9
""")
        task = self.write("task.toml", "[demo.music]\nenabled = false\n")
        config = resolve(project, task, artifact_root=self.root)
        self.assertFalse(config["music"]["enabled"])
        self.assertEqual(config["music"]["path"], "music.mp3")
        self.assertEqual(config["music"]["license"], "CC-BY-4.0")
        self.assertEqual(config["music"]["volume"], 0.35)
        self.assertTrue(config["narration"]["enabled"])
        self.assertEqual(config["narration"]["voice"], "echo")

    def test_task_overrides_volumes_and_keeps_other_audio_fields(self):
        project = self.write("project.toml", """
[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"
volume = 0.35

[demo.narration]
enabled = true
voice = "echo"
path = "narration.wav"
volume = 0.9
""")
        task = self.write("task.toml", """
[demo.music]
volume = 0.7

[demo.narration]
volume = 0.5
""")
        config = resolve(project, task, artifact_root=self.root)
        self.assertEqual(config["music"]["volume"], 0.7)
        self.assertEqual(config["music"]["enabled"], True)
        self.assertEqual(config["music"]["path"], "music.mp3")
        self.assertEqual(config["music"]["license"], "CC-BY-4.0")
        self.assertEqual(config["narration"]["volume"], 0.5)
        self.assertEqual(config["narration"]["enabled"], True)
        self.assertEqual(config["narration"]["voice"], "echo")
        self.assertEqual(config["narration"]["path"], "narration.wav")

    def test_invalid_settings_raise_config_error(self):
        cases = {
            "width zero": '[demo]\nwidth = 0\n',
            "width negative": '[demo]\nwidth = -2\n',
            "width above max": '[demo]\nwidth = 3841\n',
            "width odd": '[demo]\nwidth = 1921\n',
            "width odd below default": '[demo]\nwidth = 1919\n',
            "width bool": '[demo]\nwidth = true\n',
            "width string": '[demo]\nwidth = "1920"\n',
            "height zero": '[demo]\nheight = 0\n',
            "height odd": '[demo]\nheight = 1081\n',
            "height above max": '[demo]\nheight = 3841\n',
            "height bool": '[demo]\nheight = true\n',
            "height string": '[demo]\nheight = "1080"\n',
            "fps zero": '[demo]\nfps = 0\n',
            "fps above max": '[demo]\nfps = 61\n',
            "fps negative": '[demo]\nfps = -1\n',
            "fps bool": '[demo]\nfps = true\n',
            "fps float": '[demo]\nfps = 29.5\n',
            "cache string": '[demo]\ncache = "yes"\n',
            "cache int": '[demo]\ncache = 1\n',
            "unknown preset": '[demo]\ntheme_preset = "neon"\n',
            "unknown theme token": '[demo.theme]\nwobble = "#112233"\n',
            "invalid theme colour": '[demo.theme]\nviolet = "rainbow"\n',
            "non-string theme value": '[demo.theme]\nviolet = 5\n',
            "ducking below zero": '[demo]\nducking = -0.1\n',
            "ducking above one": '[demo]\nducking = 1.1\n',
            "ducking nan": '[demo]\nducking = nan\n',
            "ducking inf": '[demo]\nducking = inf\n',
            "ducking string": '[demo]\nducking = "quiet"\n',
            "music volume below zero": '[demo.music]\nvolume = -0.1\n',
            "music volume above one": '[demo.music]\nvolume = 1.1\n',
            "music volume nan": '[demo.music]\nvolume = nan\n',
            "music volume bool": '[demo.music]\nvolume = true\n',
            "narration volume below zero": '[demo.narration]\nvolume = -0.1\n',
            "narration volume above one": '[demo.narration]\nvolume = 1.1\n',
            "narration volume inf": '[demo.narration]\nvolume = inf\n',
            "music enabled without license":
                '[demo.music]\nenabled = true\npath = "music.mp3"\n',
            "music blank license":
                '[demo.music]\nenabled = true\npath = "music.mp3"\nlicense = "   "\n',
            "music empty license":
                '[demo.music]\nenabled = true\npath = "music.mp3"\nlicense = ""\n',
            "music without path": '[demo.music]\nenabled = true\nlicense = "CC-BY-4.0"\n',
            "narration voice int": '[demo.narration]\nvoice = 42\n',
            "narration voice blank": '[demo.narration]\nvoice = "   "\n',
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                path = self.write("task.toml", body)
                with self.assertRaises(ConfigError):
                    resolve(task=path, artifact_root=self.root)

    def test_unsafe_audio_paths_are_rejected(self):
        os.symlink(self.root / "music.mp3", self.root / "link.mp3")
        (self.root / "folder").mkdir()
        cases = {
            "absolute path": f'[demo.music]\npath = "{self.root / "music.mp3"}"\n',
            "parent traversal": '[demo.music]\npath = "../music.mp3"\n',
            "symlink": '[demo.music]\npath = "link.mp3"\n',
            "missing file": '[demo.music]\npath = "missing.mp3"\n',
            "directory": '[demo.music]\npath = "folder"\n',
            "non-string path": '[demo.music]\npath = 5\n',
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                path = self.write("task.toml", body)
                with self.assertRaises(ConfigError):
                    resolve(task=path, artifact_root=self.root)

    def test_safe_audio_paths_are_accepted(self):
        project = self.write("project.toml", """
[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"

[demo.narration]
enabled = true
path = "narration.wav"
""")
        config = resolve(project, None, artifact_root=self.root)
        self.assertEqual(config["music"]["path"], "music.mp3")
        self.assertEqual(config["narration"]["path"], "narration.wav")

    def test_narration_platform_rules(self):
        without_path = self.write("without_path.toml", "[demo.narration]\nenabled = true\n")
        with_path = self.write("with_path.toml", """
[demo.narration]
enabled = true
path = "narration.wav"
""")
        with patch('devloop.demo_config.sys.platform', 'linux'):
            with self.subTest(case="linux without path"):
                with self.assertRaises(ConfigError):
                    resolve(task=without_path, artifact_root=self.root)
            with self.subTest(case="linux with confined path"):
                config = resolve(task=with_path, artifact_root=self.root)
                self.assertTrue(config["narration"]["enabled"])
                self.assertEqual(config["narration"]["path"], "narration.wav")

    def test_recording_consent_keys_are_rejected_as_unknown(self):
        for key in ("recording", "record", "capture"):
            with self.subTest(key=key):
                body = f'[demo]\n{key} = true\n'
                path = self.write("task.toml", body)
                with self.assertRaises(ConfigError):
                    resolve(task=path, artifact_root=self.root)

    def test_invalid_utf8_config_raises_config_error(self):
        path = self.root / "task.toml"
        path.write_bytes(b'[demo]\n\xff\xfe')
        with self.assertRaises(ConfigError):
            resolve(task=path, artifact_root=self.root)

    def test_resolve_never_prompts_or_authorises_capture(self):
        def forbidden(*args, **kwargs):
            raise AssertionError("resolve must not prompt for consent")

        with patch("builtins.input", side_effect=forbidden), \
                patch("builtins.open", side_effect=AssertionError("no prompts")):
            config = resolve(None, None, artifact_root=self.root)
        for key in ("recording", "record", "capture", "consent"):
            self.assertNotIn(key, config)
        self.assertEqual(set(config), {"width", "height", "fps", "cache", "theme",
                                       "theme_preset", "music", "narration", "ducking"})


class _ExplodingStdin:
    """Any read from stdin fails the test loudly."""

    def read(self, *args):
        raise AssertionError("demo_cli must not read stdin")

    def readline(self, *args):
        raise AssertionError("demo_cli must not read stdin")

    def readlines(self, *args):
        raise AssertionError("demo_cli must not read stdin")


class NoPromptCliTests(unittest.TestCase):
    RESULT = {"status": "ok", "output": "video.mp4", "scenes": [], "media_verified": True,
              "result": "result.json"}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "music.mp3").write_bytes(b"ID3")
        (self.root / "narration.wav").write_bytes(b"RIFF")
        (self.root / "manifest.json").write_text('{"scenes": []}', encoding="utf-8")
        (self.root / "project.toml").write_text("""
[demo]
ducking = 0.4

[demo.music]
enabled = true
path = "music.mp3"
license = "CC-BY-4.0"
volume = 0.35

[demo.narration]
enabled = true
voice = "echo"
path = "narration.wav"
volume = 0.9
""", encoding="utf-8")
        (self.root / "task.toml").write_text("[demo]\nfps = 60\n", encoding="utf-8")

    def test_cli_resolves_audio_config_without_reading_stdin(self):
        from devloop.demo_cli import main

        stdout = io.StringIO()
        with patch("devloop.demo_cli.render", return_value=dict(self.RESULT)) as render_mock, \
                patch("sys.stdin", _ExplodingStdin()), \
                patch("builtins.input", side_effect=AssertionError("no prompting")):
            with redirect_stdout(stdout):
                code = main(["render", "--manifest", str(self.root / "manifest.json"),
                             "--output", "video.mp4",
                             "--project-config", str(self.root / "project.toml"),
                             "--task-config", str(self.root / "task.toml")])
        self.assertEqual(code, 0, stdout.getvalue())
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload, self.RESULT)
        config = render_mock.call_args.kwargs["config"]
        self.assertEqual(config["fps"], 60)
        self.assertEqual(config["music"], {"enabled": True, "path": "music.mp3",
                                           "license": "CC-BY-4.0", "volume": 0.35})
        self.assertEqual(config["narration"], {"enabled": True, "voice": "echo",
                                               "path": "narration.wav", "volume": 0.9})
        self.assertEqual(config["ducking"], 0.4)


if __name__ == "__main__":
    unittest.main()
