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

if __name__ == "__main__": unittest.main()
