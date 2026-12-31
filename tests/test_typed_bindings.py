import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from click.testing import CliRunner

from laith.compiler.bindings import (
    BindingGenerator,
    JavapParser,
    StubRenderer,
    android_import_to_fqn,
    generate_bindings,
    map_java_type_to_python,
    parse_javap_output,
)
from laith.compiler.frontend.analyzer import Parser, SemanticAnalyzer
from laith.compiler.frontend.symbols import SymbolKind
from laith.compiler.ir.builder import IRBuilder
from laith.compiler.backend.kotlin.emitter import KotlinEmitter


SAMPLE_JAVAP = """
Compiled from "Intent.java"
public class android.content.Intent implements android.os.Parcelable {
  public static final java.lang.String ACTION_VIEW;
  public static final int FLAG_ACTIVITY_NEW_TASK;
  public android.content.Intent();
  public android.content.Intent(java.lang.String, android.net.Uri);
  public java.lang.String getAction();
  public android.content.Intent setAction(java.lang.String);
  public static android.content.Intent parseUri(java.lang.String, int);
  public java.util.List<android.content.Intent> getIntents();
  public android.content.Intent$ShortcutIconResource getIcon();
}
Compiled from "Intent.java"
public class android.content.Intent$ShortcutIconResource {
  public java.lang.String packageName;
  public android.content.Intent$ShortcutIconResource();
}
Compiled from "Build.java"
public class android.os.Build {
  public static final java.lang.String MODEL;
  public static java.lang.String getSerial();
}
Compiled from "Build.java"
public class android.os.Build$VERSION {
  public static final java.lang.String RELEASE;
  public static final int SDK_INT;
}
"""


class TestJavapParser:
    def test_parses_classes_fields_methods(self):
        classes = parse_javap_output(SAMPLE_JAVAP)
        assert set(classes) == {
            "android.content.Intent",
            "android.content.Intent$ShortcutIconResource",
            "android.os.Build",
            "android.os.Build$VERSION",
        }
        intent = classes["android.content.Intent"]
        assert intent.package == "android.content"
        assert intent.name == "Intent"
        assert [f.name for f in intent.fields] == ["ACTION_VIEW", "FLAG_ACTIVITY_NEW_TASK"]
        assert any(m.name == "__init__" and m.is_constructor for m in intent.methods)
        assert any(m.name == "parseUri" and m.is_static for m in intent.methods)
        assert any(m.name == "getAction" and m.return_type == "java.lang.String" for m in intent.methods)

    def test_modifiers_on_fields(self):
        output = """
Compiled from "Sample.java"
public class android.test.Fields {
  public static volatile int COUNT;
  public transient java.lang.String name;
}
"""
        fields = parse_javap_output(output)["android.test.Fields"].fields
        assert fields[0].type == "int" and fields[1].type == "java.lang.String"

    def test_varargs_and_generic_parameters(self):
        output = """
Compiled from "Sample.java"
public class android.test.Sample {
  public void log(java.lang.String, java.lang.Object...);
  public void map(java.util.Map<java.lang.String, java.util.List<android.content.Intent>>);
  public <T extends android.view.View> T find(int);
}
"""
        classes = parse_javap_output(output)
        sample = classes["android.test.Sample"]
        assert sample.methods[0].params == ["java.lang.String", "java.lang.Object..."]
        assert len(sample.methods[1].params) == 1
        find = sample.methods[2]
        assert find.name == "find"
        assert find.return_type == "T"


class TestTypeMapping:
    @pytest.mark.parametrize(
        "java_type,expected",
        [
            ("void", "None"),
            ("boolean", "bool"),
            ("int", "int"),
            ("long", "int"),
            ("float", "float"),
            ("double", "float"),
            ("java.lang.String", "str"),
            ("java.lang.String[]", "list[str]"),
            ("java.lang.Object", "Any"),
            ("java.util.List<android.content.Intent>", "list[laith.android.content.Intent]"),
            ("java.util.Map<java.lang.String, java.lang.Integer>", "dict[str, int]"),
            ("java.lang.Boolean", "bool"),
            ("java.lang.Double", "float"),
            ("android.os.Build$VERSION", "laith.android.os.Build.VERSION"),
            ("? extends android.view.View", "laith.android.view.View"),
            ("java.lang.Object...", "list[Any]"),
        ],
    )
    def test_mapping(self, java_type, expected):
        assert map_java_type_to_python(java_type) == expected


class TestStubRenderer:
    def test_renders_typed_stub_with_nested_class(self):
        classes = parse_javap_output(SAMPLE_JAVAP)
        content = StubRenderer(platform_label="34").render_package(
            "android.content",
            [c for c in classes.values() if c.package == "android.content"],
        )
        assert "from __future__ import annotations" in content
        assert "class Intent:" in content
        assert 'ACTION_VIEW: str = ...' in content
        assert "def getAction(self) -> str:" in content
        assert "@staticmethod" in content
        assert "def parseUri(arg0: str, arg1: int) -> laith.android.content.Intent:" in content
        assert "class ShortcutIconResource:" in content
        compile(content, "content.py", "exec")

    def test_nested_build_version_is_inside_build(self):
        classes = parse_javap_output(SAMPLE_JAVAP)
        content = StubRenderer(platform_label="34").render_package(
            "android.os",
            [c for c in classes.values() if c.package == "android.os"],
        )
        assert "class Build:" in content
        assert "    class VERSION:" in content
        assert 'RELEASE: str = ...' in content
        assert "Build_VERSION = Build.VERSION" in content
        compile(content, "os.py", "exec")


class TestBindingsGeneration:
    def test_generate_writes_package_modules(self, tmp_path, monkeypatch):
        gen = BindingGenerator(sdk_path="/fake/sdk", platform="34", jar_path="/fake/android.jar")
        monkeypatch.setattr(gen, "discover_classes", lambda packages=None, class_names=None: [
            "android.content.Intent",
            "android.content.Intent$ShortcutIconResource",
            "android.os.Build",
        ])
        monkeypatch.setattr(gen, "_run_javap", lambda names: SAMPLE_JAVAP)

        result = gen.generate(str(tmp_path))

        assert result.class_count == 4
        assert result.platform == "android-34"
        assert (tmp_path / "laith" / "android" / "content" / "__init__.py").exists()
        assert (tmp_path / "laith" / "android" / "os" / "__init__.py").exists()
        content = (tmp_path / "laith" / "android" / "content" / "__init__.py").read_text()
        assert "class Intent:" in content
        assert "ACTION_VIEW: str = ..." in content

    def test_generate_from_javap_public_api(self, tmp_path, monkeypatch):
        monkeypatch.setattr(BindingGenerator, "discover_classes", lambda self, packages=None, class_names=None: [
            "android.content.Intent"
        ])
        monkeypatch.setattr(BindingGenerator, "_run_javap", lambda self, names: SAMPLE_JAVAP)
        result = generate_bindings(str(tmp_path), jar_path="/fake/android.jar")
        assert result.class_count == 4
        assert os.path.exists(tmp_path / "laith" / "android" / "content" / "__init__.py")


class TestTypedImportsInCompiler:
    def emit(self, code):
        tree = Parser.parse(code)
        analyzer = SemanticAnalyzer()
        scope = analyzer.analyze(tree)
        builder = IRBuilder(scope)
        module = builder.build(tree)
        return KotlinEmitter().emit(module), scope

    def test_import_maps_to_android_class(self):
        code = """
from laith.android.content import Intent
from laith.android.net import Uri

def open_docs():
    url = "https://laith.dev"
    intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
    context.startActivity(intent)
"""
        kotlin, scope = self.emit(code)
        symbol = scope.lookup("Intent")
        assert symbol is not None
        assert symbol.kind == SymbolKind.CLASS
        assert symbol.type.name == "android.content.Intent"
        assert "android.content.Intent.ACTION_VIEW" in kotlin
        assert "android.net.Uri.parse(" in kotlin
        assert "val v_" in kotlin and "= android.content.Intent(" in kotlin

    def test_import_alias(self):
        code = """
from laith.android.os import Build as AndroidBuild

def version():
    return AndroidBuild.MODEL
"""
        kotlin, scope = self.emit(code)
        assert scope.lookup("AndroidBuild").type.name == "android.os.Build"
        assert "android.os.Build.MODEL" in kotlin

    def test_import_from_package_root(self):
        code = """
from laith.android import Manifest

def permission():
    return Manifest.permission.INTERNET
"""
        kotlin, scope = self.emit(code)
        assert scope.lookup("Manifest").type.name == "android.Manifest"
        assert "android.Manifest.permission.INTERNET" in kotlin
        assert "val v_0 = android.Manifest.permission" not in kotlin

    def test_nested_class_static_chain(self):
        code = """
from laith.android.os import Build

def sdk():
    return Build.VERSION.SDK_INT
"""
        kotlin, _ = self.emit(code)
        assert "android.os.Build.VERSION.SDK_INT" in kotlin
        assert "val v_0 = android.os.Build.VERSION" not in kotlin

    def test_nested_class_alias_import(self):
        code = """
from laith.android.os import Build_VERSION

def release():
    return Build_VERSION.RELEASE
"""
        kotlin, scope = self.emit(code)
        assert scope.lookup("Build_VERSION").type.name == "android.os.Build$VERSION"
        assert "android.os.Build.VERSION.RELEASE" in kotlin

    def test_type_annotation_resolves_imported_class(self):
        code = """
from laith.android.content import Intent

def handle(intent: Intent) -> Intent:
    return intent
"""
        _, scope = self.emit(code)
        fn_scope = next(s for s in scope.children if s.name == "handle")
        assert fn_scope.lookup("intent").type.name == "android.content.Intent"

    def test_android_import_to_fqn(self):
        assert android_import_to_fqn("laith.android.content", "Intent") == "android.content.Intent"
        assert android_import_to_fqn("laith.android", "Manifest") == "android.Manifest"
        assert android_import_to_fqn("laith.android.os", "Build_VERSION") == "android.os.Build$VERSION"
        assert android_import_to_fqn("somewhere.else", "Intent") is None


class TestGenerateBindingsCLI:
    def test_cli_generates_bindings(self, tmp_path, monkeypatch):
        from laith.cli.main import main

        def fake_generate(output_dir, sdk_path=None, platform=None, packages=None, classes=None, **kwargs):
            from laith.compiler.bindings import BindingGenerationResult

            os.makedirs(os.path.join(output_dir, "laith", "android", "content"), exist_ok=True)
            with open(os.path.join(output_dir, "laith", "android", "content", "__init__.py"), "w") as f:
                f.write("class Intent:\n    ...\n")
            return BindingGenerationResult(
                output_dir=output_dir,
                jar_path="/fake/android.jar",
                platform="android-34",
                class_count=1,
                file_count=1,
                packages=["android.content"],
            )

        monkeypatch.setattr("laith.compiler.bindings.generate_bindings", fake_generate)
        runner = CliRunner()
        result = runner.invoke(
            main,
            ["generate-bindings", "--output", str(tmp_path), "--packages", "android.content"],
        )
        assert result.exit_code == 0, result.output
        assert "Generated typed bindings" in result.output
        assert "from laith.android.content import Intent" in result.output
        assert (tmp_path / "laith" / "android" / "content" / "__init__.py").exists()
