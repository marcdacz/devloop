import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from devloop.demo_audio import (AudioError, build_audio_filter, build_audio_plan,
                                probe_audio_duration, synthesize_narrations)
from devloop.demo_config import DEFAULTS


SCENES = [{"id": "s1", "start": 2.0, "duration": 3.0, "narration": "Scene one narration."},
          {"id": "s2", "start": 5.0, "duration": 4.0, "narration": None}]


def config_with(**overrides):
    config = copy.deepcopy(DEFAULTS)
    config.update(overrides)
    return config


class AudioPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()

    def plan(self, config, **kwargs):
        options = {"scenes": SCENES, "total_duration": 12.0,
                   "artifact_root": self.root, "temp_dir": self.run_dir, "env": {}}
        options.update(kwargs)
        return build_audio_plan(config, **options)

    def test_audio_is_off_by_default(self):
        self.assertFalse(DEFAULTS["music"]["enabled"])
        self.assertFalse(DEFAULTS["narration"]["enabled"])
        self.assertEqual(DEFAULTS["music"]["volume"], 0.2)
        self.assertEqual(DEFAULTS["ducking"], 0.5)
        self.assertEqual(self.plan(config_with()), [])

    def test_music_only_plan_and_filter(self):
        (self.root / "music.mp3").write_bytes(b"fake")
        config = config_with(music={"enabled": True, "path": "music.mp3",
                                    "license": "CC0", "volume": 0.3})
        tracks = self.plan(config)
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track["kind"], "music")
        self.assertEqual(track["path"], self.root / "music.mp3")
        self.assertTrue(track["loop"])
        self.assertEqual(track["gain"], 0.3)
        self.assertEqual(track["intervals"], [])
        graph = build_audio_filter(tracks, base_index=3, total_duration=12.0, ducking=0.25)
        self.assertIn("[3:a:0]atrim=start=0:end=12.000000", graph)
        self.assertIn("volume=0.300000", graph)
        self.assertIn("afade=t=in:st=0:d=0.800000", graph)
        self.assertIn("afade=t=out:st=10.500000:d=1.500000", graph)
        self.assertNotIn("between(", graph)
        self.assertNotIn("adelay", graph)
        self.assertTrue(graph.endswith("anull[outa]"))
        self.assertNotIn("apad", graph)

    def test_music_requires_confined_licensed_file(self):
        for path in ("../evil.mp3", "/tmp/evil.mp3", "missing.mp3"):
            with self.subTest(path=path):
                config = config_with(music={"enabled": True, "path": path,
                                            "license": "CC0", "volume": 0.3})
                with self.assertRaises(AudioError):
                    self.plan(config)
        (self.root / "music.mp3").write_bytes(b"fake")
        os.symlink(self.root / "music.mp3", self.root / "link.mp3")
        config = config_with(music={"enabled": True, "path": "link.mp3",
                                    "license": "CC0", "volume": 0.3})
        with self.assertRaises(AudioError):
            self.plan(config)

    def test_narration_supplied_path_trimmed_to_video(self):
        (self.root / "voice.wav").write_bytes(b"fake")
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": "voice.wav", "volume": 0.9})
        with mock.patch("devloop.demo_audio.probe_audio_duration", return_value=20.0):
            tracks = self.plan(config, total_duration=12.0)
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track["kind"], "narration")
        self.assertEqual(track["start"], 0.0)
        self.assertEqual(track["end"], 12.0)
        self.assertFalse(track["loop"])
        graph = build_audio_filter(tracks, base_index=1, total_duration=12.0, ducking=0.25)
        self.assertIn("apad=whole_dur=12.000000", graph)
        self.assertIn("volume=0.900000", graph)
        self.assertNotIn("adelay", graph)
        self.assertNotIn("afade", graph)

    def test_narration_supplied_path_keeps_shorter_duration(self):
        (self.root / "voice.wav").write_bytes(b"fake")
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": "voice.wav", "volume": 0.9})
        with mock.patch("devloop.demo_audio.probe_audio_duration", return_value=8.0):
            tracks = self.plan(config, total_duration=12.0)
        self.assertEqual(tracks[0]["end"], 8.0)

    def test_narration_say_planning_on_macos(self):
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"), \
                mock.patch("devloop.demo_audio.subprocess.run") as run_mock, \
                mock.patch("devloop.demo_audio.probe_audio_duration", return_value=2.5):
            run_mock.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            tracks = self.plan(config)
        self.assertEqual(len(tracks), 1)
        track = tracks[0]
        self.assertEqual(track["path"], self.run_dir / "narration-0.aiff")
        self.assertEqual(track["start"], 2.0)
        self.assertEqual(track["end"], 4.5)
        self.assertEqual(track["gain"], 1.0)
        args = run_mock.call_args.args[0]
        self.assertEqual(args, ["/usr/bin/say", "-o", str(self.run_dir / "narration-0.aiff"),
                                "Scene one narration."])

    def test_narration_say_passes_voice_when_set(self):
        config = config_with(narration={"enabled": True, "voice": "Samantha",
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="say"), \
                mock.patch("devloop.demo_audio.subprocess.run") as run_mock, \
                mock.patch("devloop.demo_audio.probe_audio_duration", return_value=2.5):
            run_mock.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            tracks = self.plan(config)
        args = run_mock.call_args.args[0]
        self.assertEqual(args[:3], ["say", "-v", "Samantha"])
        self.assertEqual(tracks[0]["end"], 4.5)

    def test_narration_say_synthesis_failure_is_safe(self):
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"), \
                mock.patch("devloop.demo_audio.subprocess.run",
                           side_effect=subprocess.CalledProcessError(1, "say")):
            with self.assertRaises(AudioError) as caught:
                self.plan(config)
        self.assertNotIn("Scene one narration.", str(caught.exception))

    def test_narration_without_text_is_rejected(self):
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"):
            with self.assertRaises(AudioError):
                self.plan(config, scenes=[{"id": "s1", "start": 0.0, "duration": 2.0,
                                           "narration": "  "}])

    def test_narration_native_requires_macos(self):
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "linux"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"):
            with self.assertRaises(AudioError):
                self.plan(config)

    def test_narration_exceeding_scene_duration_is_rejected(self):
        config = config_with(narration={"enabled": True, "voice": None,
                                        "path": None, "volume": 1.0})
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"), \
                mock.patch("devloop.demo_audio.subprocess.run") as run_mock, \
                mock.patch("devloop.demo_audio.probe_audio_duration", return_value=3.16):
            run_mock.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            with self.assertRaises(AudioError) as caught:
                self.plan(config)
        self.assertIn("exceeds", str(caught.exception))
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value="/usr/bin/say"), \
                mock.patch("devloop.demo_audio.subprocess.run") as run_mock, \
                mock.patch("devloop.demo_audio.probe_audio_duration", return_value=3.15):
            run_mock.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            tracks = self.plan(config)
        self.assertEqual(tracks[0]["end"], 5.15)

    def test_music_and_narration_apply_ducking_intervals(self):
        (self.root / "music.mp3").write_bytes(b"fake")
        (self.root / "voice.wav").write_bytes(b"fake")
        config = config_with(
            music={"enabled": True, "path": "music.mp3", "license": "CC0", "volume": 0.3},
            narration={"enabled": True, "voice": None, "path": "voice.wav", "volume": 0.9},
            ducking=0.25)
        with mock.patch("devloop.demo_audio.probe_audio_duration", return_value=8.0):
            tracks = self.plan(config, total_duration=12.0)
        self.assertEqual([t["kind"] for t in tracks], ["music", "narration"])
        self.assertEqual(tracks[0]["intervals"], [(0.0, 8.0)])
        graph = build_audio_filter(tracks, base_index=2, total_duration=12.0, ducking=0.25)
        self.assertIn("volume=volume='if(between(t,0.000000,8.000000),0.075000,0.300000)'"
                      ":eval=frame", graph)
        self.assertIn("[track0][track1]amix=inputs=2:duration=first:normalize=0[outa]", graph)
        self.assertIn("volume=0.900000", graph)

    def test_default_ducking_gains_are_quiet(self):
        tracks = [{"kind": "music", "path": self.root / "m.mp3",
                   "gain": DEFAULTS["music"]["volume"], "loop": True,
                   "intervals": [(2.0, 5.0)]},
                  {"kind": "narration", "path": self.root / "n.aiff", "gain": 1.0,
                   "loop": False, "start": 2.0, "end": 5.0}]
        graph = build_audio_filter(tracks, base_index=0, total_duration=16.8,
                                   ducking=DEFAULTS["ducking"])
        self.assertIn("volume=volume='if(between(t,2.000000,5.000000),0.100000,0.200000)'"
                      ":eval=frame", graph)

    def test_music_only_and_music_with_narration_get_fades(self):
        (self.root / "music.mp3").write_bytes(b"fake")
        (self.root / "voice.wav").write_bytes(b"fake")
        config = config_with(
            music={"enabled": True, "path": "music.mp3", "license": "CC0", "volume": 0.4},
            narration={"enabled": True, "voice": None, "path": "voice.wav", "volume": 0.9},
            ducking=DEFAULTS["ducking"])
        with mock.patch("devloop.demo_audio.probe_audio_duration", return_value=8.0):
            tracks = self.plan(config, total_duration=16.8)
        mixed = build_audio_filter(tracks, base_index=2, total_duration=16.8, ducking=0.6)
        self.assertIn("afade=t=in:st=0:d=0.800000", mixed)
        self.assertIn("afade=t=out:st=15.300000:d=1.500000", mixed)
        self.assertEqual(mixed.count("afade"), 2)
        music_only = build_audio_filter([tracks[0]], base_index=2,
                                        total_duration=16.8, ducking=0.6)
        self.assertIn("afade=t=in:st=0:d=0.800000", music_only)
        self.assertIn("afade=t=out:st=15.300000:d=1.500000", music_only)
        narration_only = build_audio_filter([tracks[1]], base_index=3,
                                            total_duration=16.8, ducking=0.6)
        self.assertNotIn("afade", narration_only)

    def test_music_fades_are_clamped_for_short_videos(self):
        tracks = [{"kind": "music", "path": self.root / "m.mp3", "gain": 0.4,
                   "loop": True, "intervals": []}]
        graph = build_audio_filter(tracks, base_index=0, total_duration=2.0, ducking=0.6)
        self.assertIn("afade=t=in:st=0:d=0.500000", graph)
        self.assertIn("afade=t=out:st=1.500000:d=0.500000", graph)

    def test_multitrack_filter_connects_track_labels_to_amix(self):
        tracks = [{"kind": "music", "path": self.root / "m.mp3", "gain": 0.3,
                   "loop": True, "intervals": [(2.0, 5.0), (6.0, 9.0)]},
                  {"kind": "narration", "path": self.root / "n1.aiff", "gain": 1.0,
                   "loop": False, "start": 2.0, "end": 5.0},
                  {"kind": "narration", "path": self.root / "n2.aiff", "gain": 1.0,
                   "loop": False, "start": 6.0, "end": 8.5}]
        graph = build_audio_filter(tracks, base_index=0, total_duration=12.0, ducking=0.25)
        self.assertIn("[track0][track1][track2]amix=inputs=3:duration=first:normalize=0[outa]", graph)
        single = build_audio_filter([tracks[1]], base_index=0, total_duration=12.0, ducking=0.25)
        self.assertIn("[track0]anull[outa]", single)
        self.assertNotIn("amix", single)

    def test_narration_start_is_delayed_before_atrim(self):
        tracks = [{"kind": "narration", "path": self.root / "n0.aiff", "gain": 1.0,
                   "loop": False, "start": 2.0, "end": 4.5}]
        graph = build_audio_filter(tracks, base_index=1, total_duration=12.0, ducking=0.25)
        self.assertIn("[1:a:0]adelay=2000:all=1,atrim=start=0:end=12.000000", graph)
        zero = build_audio_filter([dict(tracks[0], start=0.0)], base_index=1,
                                  total_duration=12.0, ducking=0.25)
        self.assertNotIn("adelay", zero)

    def test_multiple_narrations_get_their_own_delays(self):
        tracks = [{"kind": "music", "path": self.root / "m.mp3", "gain": 0.3,
                   "loop": True, "intervals": [(2.0, 5.0), (6.0, 8.5)]},
                  {"kind": "narration", "path": self.root / "n1.aiff", "gain": 1.0,
                   "loop": False, "start": 2.0, "end": 5.0},
                  {"kind": "narration", "path": self.root / "n2.aiff", "gain": 1.0,
                   "loop": False, "start": 6.0, "end": 8.5}]
        graph = build_audio_filter(tracks, base_index=0, total_duration=12.0, ducking=0.25)
        self.assertIn("[0:a:0]atrim=start=0:end=12.000000", graph)
        self.assertIn("[1:a:0]adelay=2000:all=1,atrim=start=0:end=12.000000", graph)
        self.assertIn("[2:a:0]adelay=6000:all=1,atrim=start=0:end=12.000000", graph)

    def test_invalid_narration_start_is_rejected(self):
        base = {"kind": "narration", "path": self.root / "n0.aiff", "gain": 1.0,
                "loop": False, "end": 4.5}
        for start in (-1.0, float("inf"), float("nan")):
            with self.subTest(start=start):
                with self.assertRaises(AudioError):
                    build_audio_filter([dict(base, start=start)], base_index=0,
                                       total_duration=12.0, ducking=0.25)

    def test_filter_numbers_are_sanitized(self):
        tracks = [{"kind": "narration", "path": self.root / "v.wav", "gain": 1.0,
                   "loop": False, "start": 0.0, "end": 2.0}]
        with self.assertRaises(AudioError):
            build_audio_filter(tracks, base_index=0, total_duration=float("inf"), ducking=0.25)
        with self.assertRaises(AudioError):
            build_audio_filter([dict(tracks[0], gain=float("nan"))], base_index=0,
                               total_duration=10.0, ducking=0.25)
        self.assertIsNone(build_audio_filter([], base_index=0, total_duration=10.0, ducking=0.25))

    def test_probe_audio_duration_fails_closed(self):
        with self.assertRaises(AudioError):
            probe_audio_duration(self.root / "missing.aiff", {})
        (self.root / "empty.aiff").write_bytes(b"")
        for payload in ({"format": {"duration": "N/A"}}, {"format": {}}, {}, {"format": {"duration": "0"}}):
            with self.subTest(payload=payload):
                with mock.patch("devloop.demo_audio.subprocess.run",
                                return_value=subprocess.CompletedProcess([], 0, json.dumps(payload).encode(), b"")):
                    with self.assertRaises(AudioError):
                        probe_audio_duration(self.root / "empty.aiff", {})
        with mock.patch("devloop.demo_audio.subprocess.run",
                        return_value=subprocess.CompletedProcess([], 0, b'{"format": {"duration": "2.5"}}', b"")):
            self.assertEqual(probe_audio_duration(self.root / "empty.aiff", {}), 2.5)


class NarrationSynthesisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_say_missing_tool_is_rejected(self):
        with mock.patch("devloop.demo_audio.sys.platform", "darwin"), \
                mock.patch("devloop.demo_audio.shutil.which", return_value=None), \
                mock.patch("devloop.demo_audio.Path.is_file", return_value=False):
            with self.assertRaises(AudioError):
                synthesize_narrations(SCENES, voice=None, volume=1.0,
                                      temp_dir=self.root, env={})


class BundledAudioAssetTests(unittest.TestCase):
    SKILL = Path(__file__).resolve().parents[1] / "skills" / "devloop-demo"

    def test_bundled_jazz_loop_and_metadata_are_present(self):
        asset = self.SKILL / "assets" / "audio" / "jazz-piano-loop.ogg"
        self.assertTrue(asset.is_file(), "bundled music asset is missing")
        with open(asset, "rb") as stream:
            self.assertEqual(stream.read(4), b"OggS")
        self.assertTrue((self.SKILL / "assets" / "audio" / "PROVENANCE.md").is_file())
        self.assertTrue((self.SKILL / "assets" / "audio" / "LICENSE-CC0.txt").is_file())
        generator = self.SKILL / "scripts" / "generate_jazz_loop.py"
        self.assertTrue(generator.is_file())
        self.assertTrue(os.access(generator, os.X_OK))


if __name__ == "__main__":
    unittest.main()
