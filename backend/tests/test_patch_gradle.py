"""stdlib tests for tools/patch_gradle.py against representative `flutter create` Gradle templates (fixtures written from the
public Flutter templates; real generated files may differ: BUILD_STATUS.md lists this as unverified)."""
import importlib.util, os, pathlib, tempfile, unittest
spec = importlib.util.spec_from_file_location("pg", os.path.join(os.path.dirname(__file__), "..", "..", "tools", "patch_gradle.py"))
pg = importlib.util.module_from_spec(spec); spec.loader.exec_module(pg)

KTS_APP = '''plugins {
    id("com.android.application")
    id("kotlin-android")
    id("dev.flutter.flutter-gradle-plugin")
}
android {
    namespace = "com.nexora.nexora"
    compileSdk = flutter.compileSdkVersion
    defaultConfig {
        applicationId = "com.nexora.nexora"
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
    }
}
flutter { source = "../.." }
'''
KTS_SETTINGS = '''pluginManagement { }
plugins {
    id("dev.flutter.flutter-plugin-loader") version "1.0.0"
    id("com.android.application") version "8.7.0" apply false
    id("org.jetbrains.kotlin.android") version "1.8.22" apply false
}
include(":app")
'''
GROOVY_APP = '''plugins {
    id "com.android.application"
    id "kotlin-android"
    id "dev.flutter.flutter-gradle-plugin"
}
android {
    namespace "com.nexora.nexora"
    defaultConfig {
        applicationId "com.nexora.nexora"
        minSdkVersion flutter.minSdkVersion
        targetSdkVersion flutter.targetSdkVersion
    }
}
'''
GROOVY_SETTINGS = '''plugins {
    id "dev.flutter.flutter-plugin-loader" version "1.0.0"
    id "com.android.application" version "7.3.0" apply false
}
include ":app"
'''
LEGACY_ROOT = '''buildscript {
    dependencies {
        classpath 'com.android.tools.build:gradle:7.1.2'
        classpath "org.jetbrains.kotlin:kotlin-gradle-plugin:$kotlin_version"
    }
}
'''
LEGACY_APP = '''apply plugin: 'com.android.application'
android {
    defaultConfig {
        minSdkVersion 21
    }
}
'''

ROOT_KTS = '''allprojects {
    repositories {
        google()
        mavenCentral()
    }
}

val newBuildDir: Directory = rootProject.layout.buildDirectory.dir("../../build").get()
rootProject.layout.buildDirectory.value(newBuildDir)

subprojects {
    val newSubprojectBuildDir: Directory = newBuildDir.dir(project.name)
    project.layout.buildDirectory.value(newSubprojectBuildDir)
}
subprojects {
    project.evaluationDependsOn(":app")
}

tasks.register<Delete>("clean") {
    delete(rootProject.layout.buildDirectory)
}
'''
ROOT_GROOVY = '''allprojects {
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.buildDir = "../build"
subprojects {
    project.buildDir = "${rootProject.buildDir}/${project.name}"
}
subprojects {
    project.evaluationDependsOn(':app')
}
tasks.register("clean", Delete) {
    delete rootProject.buildDir
}
'''

def project(files):
    d = pathlib.Path(tempfile.mkdtemp()) / "android"; (d / "app").mkdir(parents=True)
    for name, text in files.items(): (d / name).write_text(text)
    return d

class TestPatcher(unittest.TestCase):
    def run_pg(self, d): return pg.main(["x", str(d)])
    def test_kotlin_dsl_template(self):
        d = project({"app/build.gradle.kts": KTS_APP, "settings.gradle.kts": KTS_SETTINGS}); self.assertEqual(self.run_pg(d), 0)
        app, st = (d / "app/build.gradle.kts").read_text(), (d / "settings.gradle.kts").read_text()
        self.assertIn("minSdk = 26", app); self.assertNotIn("flutter.minSdkVersion", app); self.assertIn("targetSdk = flutter.targetSdkVersion", app)
        self.assertEqual(app.count("firebase-messaging"), 1); self.assertIn('file("google-services.json").exists()', app)
        self.assertIn('id("com.google.gms.google-services") version "4.4.2" apply false', st)
        self.assertTrue((d / "app/build.gradle.kts.nexora.bak").exists())
    def test_groovy_plugins_dsl_template(self):
        d = project({"app/build.gradle": GROOVY_APP, "settings.gradle": GROOVY_SETTINGS}); self.assertEqual(self.run_pg(d), 0)
        app, st = (d / "app/build.gradle").read_text(), (d / "settings.gradle").read_text()
        self.assertIn("minSdk = 26", app); self.assertIn("targetSdkVersion flutter.targetSdkVersion", app); self.assertIn("apply plugin: 'com.google.gms.google-services'", app)
        self.assertIn('id "com.google.gms.google-services" version "4.4.2" apply false', st)
    def test_legacy_buildscript_template(self):
        d = project({"app/build.gradle": LEGACY_APP, "build.gradle": LEGACY_ROOT}); self.assertEqual(self.run_pg(d), 0)
        self.assertIn("minSdk = 26", (d / "app/build.gradle").read_text()); self.assertIn("classpath 'com.google.gms:google-services:4.4.2'", (d / "build.gradle").read_text())
    def test_idempotent_and_never_lowers_an_existing_higher_setting_twice(self):
        d = project({"app/build.gradle.kts": KTS_APP, "settings.gradle.kts": KTS_SETTINGS}); self.run_pg(d); first = (d / "app/build.gradle.kts").read_text()
        self.assertEqual(self.run_pg(d), 0); self.assertEqual((d / "app/build.gradle.kts").read_text(), first)
    def test_missing_android_project_is_reported(self):
        self.assertEqual(pg.main(["x", tempfile.mkdtemp()]), 2)

class TestCompileSdk(unittest.TestCase):
    """flutter_webrtc declares compileSdk 31 while its AndroidX dependencies need >= 34: the PLUGIN module must be raised, not only the app."""
    def run_pg(self, d): return pg.main(["x", str(d)])
    def test_kts_app_keeps_flutter_style_and_is_at_least_35(self):
        d = project({"app/build.gradle.kts": KTS_APP, "settings.gradle.kts": KTS_SETTINGS, "build.gradle.kts": ROOT_KTS}); self.run_pg(d)
        app = (d / "app/build.gradle.kts").read_text()
        self.assertIn("compileSdk = maxOf(flutter.compileSdkVersion, 35)", app); self.assertIn("minSdk = 26", app); self.assertIn("targetSdk = flutter.targetSdkVersion", app)
    def test_groovy_app(self):
        d = project({"app/build.gradle": GROOVY_APP.replace("namespace", "compileSdkVersion flutter.compileSdkVersion\n    namespace"), "settings.gradle": GROOVY_SETTINGS, "build.gradle": ROOT_GROOVY}); self.run_pg(d)
        self.assertIn("compileSdk = Math.max(flutter.compileSdkVersion, 35)", (d / "app/build.gradle").read_text())
    def test_numeric_values(self):
        for before, after in (("compileSdk = 31", "compileSdk = 35"), ("compileSdkVersion 34", "compileSdk = 35"), ("compileSdk = 35", "compileSdk = 35"), ("compileSdk = 36", "compileSdk = 36")):
            t, _ = pg.bump_compile_sdk("android {\n    %s\n}\n" % before, True); self.assertIn(after, t, before); self.assertNotIn(before if before != after else "@@", t if before != after else "")
    def test_kts_root_block_comes_before_evaluationDependsOn(self):
        d = project({"app/build.gradle.kts": KTS_APP, "settings.gradle.kts": KTS_SETTINGS, "build.gradle.kts": ROOT_KTS}); self.run_pg(d)
        r = (d / "build.gradle.kts").read_text()
        self.assertEqual(r.count(pg.MARKER), 1)
        self.assertLess(r.index("newSubprojectBuildDir"), r.index(pg.MARKER)); self.assertLess(r.index(pg.MARKER), r.index("evaluationDependsOn"))   # else: "project already evaluated"
        self.assertIn("setCompileSdk", r); self.assertIn("compileSdkVersion", r); self.assertEqual(r.count("{"), r.count("}"))
        self.assertIn('tasks.register<Delete>("clean")', r)                                                                                      # template untouched
    def test_groovy_root_block(self):
        d = project({"app/build.gradle": GROOVY_APP, "settings.gradle": GROOVY_SETTINGS, "build.gradle": ROOT_GROOVY}); self.run_pg(d)
        r = (d / "build.gradle").read_text(); self.assertLess(r.index(pg.MARKER), r.index("evaluationDependsOn")); self.assertIn("p.android.compileSdkVersion 35", r); self.assertEqual(r.count("{"), r.count("}"))
    def test_root_without_evaluationDependsOn_gets_block_appended(self):
        d = project({"app/build.gradle.kts": KTS_APP, "build.gradle.kts": "// bare\n"}); self.run_pg(d); r = (d / "build.gradle.kts").read_text(); self.assertTrue(r.startswith("// bare")); self.assertIn(pg.MARKER, r)
    def test_idempotent_including_root(self):
        d = project({"app/build.gradle.kts": KTS_APP, "settings.gradle.kts": KTS_SETTINGS, "build.gradle.kts": ROOT_KTS}); self.run_pg(d)
        snap = {n: (d / n).read_text() for n in ("app/build.gradle.kts", "settings.gradle.kts", "build.gradle.kts")}; self.assertEqual(self.run_pg(d), 0)
        self.assertEqual({n: (d / n).read_text() for n in snap}, snap)
    def test_missing_root_file_is_not_fatal(self):
        d = project({"app/build.gradle.kts": KTS_APP}); self.assertEqual(self.run_pg(d), 0)

if __name__ == "__main__": unittest.main()
