"""Tests for tools/apply_android_overlay.sh (python -m unittest tests.test_apply_overlay).

IMPORTANT: no Flutter SDK is used. A FAKE `flutter` executable (written below) imitates `flutter create` by writing a template that
resembles Flutter's Kotlin-DSL Android template, plus DECOY files (lib/main.dart, test/widget_test.dart, pubspec.yaml) that the real tool
also creates, so the tests can prove those never reach the project. The real template may differ; these tests verify the script's path
handling, safety checks and idempotence, not compatibility with a particular Flutter release."""
import os, pathlib, shutil, stat, subprocess, tempfile, unittest
from tests.test_patch_gradle import KTS_APP, KTS_SETTINGS

REPO = pathlib.Path(__file__).resolve().parents[2]
SHIM = '''#!/usr/bin/env python3
import os, pathlib, sys
a = sys.argv[1:]
if a[:1] != ["create"]: sys.exit("fake flutter: only 'create' is emulated")
assert "--platforms=android" in a and "--no-pub" in a and ("--org" in a and "com.nexora" in a), a
d = pathlib.Path(a[-1]); (d / "lib").mkdir(parents=True); (d / "test").mkdir()
(d / "lib/main.dart").write_text("// DECOY counter app: must never reach the project\\n"); (d / "test/widget_test.dart").write_text("// DECOY MyApp test\\n")
(d / "pubspec.yaml").write_text("name: decoy\\n")
m = d / "android"; k = m / "app/src/main/kotlin/com/nexora/nexora"; k.mkdir(parents=True)
(m / "app/src/main/res/mipmap-mdpi").mkdir(parents=True); (m / "app/src/main/res/mipmap-mdpi/ic_launcher.png").write_bytes(b"png")
(m / "app/src/main/res/values").mkdir(parents=True); (m / "app/src/main/res/values/styles.xml").write_text("<resources/>")
(m / "app/src/main/AndroidManifest.xml").write_text("<manifest>TEMPLATE</manifest>"); (k / "MainActivity.kt").write_text("// TEMPLATE MainActivity\\n")
(m / "app/build.gradle.kts").write_text(%r); (m / "settings.gradle.kts").write_text(%r); (m / "build.gradle.kts").write_text("// root\\n")
(m / "gradle/wrapper").mkdir(parents=True); (m / "gradle/wrapper/gradle-wrapper.properties").write_text("distributionUrl=x\\n")
(m / "gradlew").write_text("#!/bin/sh\\n"); (m / "local.properties").write_text("flutter.sdk=/tmp/other-machine\\n")
''' % (KTS_APP, KTS_SETTINGS)

def tree_hash(root: pathlib.Path, skip=("android", "build", ".dart_tool")):
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and rel.parts[0] not in skip: out[str(rel)] = p.read_bytes()
    return out

class TestOverlayScript(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp()); self.repo = self.tmp / "My Repo"   # a space in the path on purpose
        shutil.copytree(REPO, self.repo, ignore=shutil.ignore_patterns(".git", "build-logs", ".venv", "__pycache__", "build", ".dart_tool", "android"), symlinks=True)
        self.bin = self.tmp / "bin"; self.bin.mkdir(); f = self.bin / "flutter"; f.write_text(SHIM); f.chmod(f.stat().st_mode | stat.S_IEXEC)
        self.app = self.repo / "android_app"; self.script = self.repo / "tools/apply_android_overlay.sh"
        self.before = tree_hash(self.app)
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, *args, cwd=None, path=None, script=None):
        env = {**os.environ, "PATH": path if path is not None else f"{self.bin}:{os.environ['PATH']}"}
        return subprocess.run(["bash", str(script or self.script), *args], cwd=cwd or self.repo, env=env, capture_output=True, text=True)

    def assert_ok(self, r): self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_runs_from_repo_root_and_applies_everything(self):
        r = self.run_script(); self.assert_ok(r)
        k = self.app / "android/app/src/main/kotlin/com/nexora/nexora"
        for n in ("MainActivity", "NativeBridge", "CallConnectionService", "NexoraFcmService", "AudioRouter"): self.assertTrue((k / f"{n}.kt").exists(), n)
        self.assertNotIn("TEMPLATE", (k / "MainActivity.kt").read_text()); self.assertIn("CallConnectionService", (self.app / "android/app/src/main/AndroidManifest.xml").read_text())
        g = (self.app / "android/app/build.gradle.kts").read_text(); self.assertIn("minSdk = 26", g); self.assertEqual(g.count("firebase-messaging"), 1)
        self.assertFalse((self.app / "android/app/src/main/res/mipmap-mdpi").exists()); self.assertTrue((self.app / "android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml").exists())
        self.assertFalse((self.app / "android/local.properties").exists())

    def test_flutter_create_never_touches_project_files(self):
        self.assert_ok(self.run_script())
        self.assertEqual(tree_hash(self.app), self.before)                                    # byte-identical outside android/
        self.assertFalse((self.app / "test/widget_test.dart").exists()); self.assertNotIn("DECOY", (self.app / "lib/main.dart").read_text())
        self.assertNotIn("decoy", (self.app / "pubspec.yaml").read_text())

    def test_works_from_any_working_directory_and_relative_invocation(self):
        self.assert_ok(self.run_script(cwd=self.tmp))                                          # absolute script path, unrelated cwd
        shutil.rmtree(self.app / "android"); self.assert_ok(subprocess.run(["bash", "./apply_android_overlay.sh"], cwd=self.repo / "tools", env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}"}, capture_output=True, text=True))
        shutil.rmtree(self.app / "android"); self.assert_ok(subprocess.run(["bash", "tools/apply_android_overlay.sh"], cwd=self.repo, env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}"}, capture_output=True, text=True))
        shutil.rmtree(self.app / "android"); self.assert_ok(subprocess.run(["bash", "../tools/apply_android_overlay.sh"], cwd=self.app, env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}"}, capture_output=True, text=True))

    def test_second_run_does_not_regenerate_and_is_idempotent(self):
        self.assert_ok(self.run_script()); first = (self.app / "android/app/build.gradle.kts").read_text()
        r = self.run_script(path="/usr/bin:/bin"); self.assert_ok(r)                          # flutter is NOT on PATH: must not be needed
        self.assertIn("not regenerating", r.stdout); self.assertEqual((self.app / "android/app/build.gradle.kts").read_text(), first)

    def test_missing_flutter_when_android_must_be_generated(self):
        r = self.run_script(path="/usr/bin:/bin"); self.assertNotEqual(r.returncode, 0); self.assertIn("'flutter' is not on PATH", r.stderr); self.assertFalse((self.app / "android").exists())

    def test_incomplete_android_directory_is_not_silently_overwritten(self):
        (self.app / "android").mkdir(); (self.app / "android/keep.txt").write_text("mine")
        r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("no app/build.gradle", r.stderr); self.assertEqual((self.app / "android/keep.txt").read_text(), "mine")

    def test_missing_inputs_fail_fast_with_a_clear_message(self):
        (self.repo / "tools/patch_gradle.py").unlink(); r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("missing", r.stderr); self.assertIn("patch_gradle.py", r.stderr); self.assertFalse((self.app / "android").exists())
    def test_missing_overlay_source_fails_fast(self):
        (self.app / "android_overlay/app/src/main/kotlin/com/nexora/nexora/NativeBridge.kt").unlink(); r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("NativeBridge.kt", r.stderr)
    def test_missing_pubspec_fails_fast(self):
        (self.app / "pubspec.yaml").unlink(); r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("pubspec.yaml", r.stderr)

    def test_modifying_a_project_file_is_detected_and_fails(self):
        real = self.repo / "tools/patch_gradle.py"; shutil.copy(real, self.repo / "tools/_real_patch.py")      # keep the real patching, add a stray write
        real.write_text("import pathlib, runpy, sys\npathlib.Path(sys.argv[1]).parent.joinpath('lib/evil.dart').write_text('x')\nrunpy.run_path(str(pathlib.Path(__file__).with_name('_real_patch.py')), run_name='__main__')\n")
        r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("existing project files were modified", r.stderr)

    def test_unpatched_gradle_is_detected(self):
        (self.repo / "tools/patch_gradle.py").write_text("print('does nothing')\n"); r = self.run_script(); self.assertNotEqual(r.returncode, 0); self.assertIn("Gradle patch not applied", r.stderr)

    def test_optional_flags(self):
        self.assert_ok(self.run_script("--with-hms")); self.assertTrue((self.app / "android/app/src/main/kotlin/com/nexora/nexora/HmsRegistrar.kt").exists())
        r = self.run_script("--bogus"); self.assertNotEqual(r.returncode, 0); self.assertIn("unknown option", r.stderr)

if __name__ == "__main__": unittest.main()
