from pathlib import Path
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py as _build_py


class build_py(_build_py):
    """Stage canonical skills only in the transient build tree (never tracked)."""

    def run(self):
        super().run()
        repository = Path(__file__).resolve().parent
        source = repository / "skills"
        if not source.is_dir():
            raise SystemExit("Canonical skills/ directory is required to build a wheel")
        for entry in source.rglob("*"):
            if entry.is_symlink():
                raise SystemExit(f"Canonical skills must not contain symlinks: {entry}")
        build_lib = Path(self.build_lib)
        destination = build_lib / "devloop" / "skill_assets"
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(source, destination, symlinks=False)
        engine = build_lib / "devloop" / "_install_skills_engine.py"
        shutil.copy2(repository / "scripts" / "install_skills.py", engine)
        skills_module = build_lib / "devloop" / "skills.py"
        text = skills_module.read_text(encoding="utf-8")
        marker = "_PACKAGED_WHEEL = False"
        if text.count(marker) != 1:
            raise SystemExit(
                f"Expected exactly one {marker!r} flag in {skills_module}"
            )
        # Only the transient build output is changed; canonical source keeps
        # the default False flag and extracted sdists retain source behavior.
        skills_module.write_text(
            text.replace(marker, "_PACKAGED_WHEEL = True", 1),
            encoding="utf-8",
        )


setup(cmdclass={"build_py": build_py})
