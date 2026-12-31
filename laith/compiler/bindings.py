"""Generate typed Python stub packages for the Android SDK.

The dynamic bridge resolves Android classes while compiling.  This module
also lets developers generate ``laith.android.*`` stub packages from the
platform ``android.jar`` so editors and type checkers can show the same API
with type hints.
"""

from __future__ import annotations

import keyword
import os
import re
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple


BINDINGS_PACKAGE = "laith.android"
DEFAULT_PACKAGES = ("android",)


@dataclass
class BindingMethod:
    name: str
    return_type: str
    params: List[str] = field(default_factory=list)
    is_static: bool = False
    is_constructor: bool = False
    is_abstract: bool = False
    raw_signature: str = ""


@dataclass
class BindingField:
    name: str
    type: str
    is_static: bool = False
    is_final: bool = False
    raw_signature: str = ""


@dataclass
class BindingClass:
    fqn: str
    package: str
    name: str
    kind: str = "class"
    fields: List[BindingField] = field(default_factory=list)
    methods: List[BindingMethod] = field(default_factory=list)
    raw_header: str = ""


@dataclass
class BindingGenerationResult:
    output_dir: str
    jar_path: str
    platform: str
    class_count: int
    file_count: int
    packages: List[str]


class JavapParser:
    """Parse the public signatures printed by ``javap``."""

    MODIFIERS = (
        "public", "protected", "private", "static", "final", "abstract",
        "synchronized", "native", "default", "strictfp", "bridge",
        "synthetic", "varargs", "volatile", "transient",
    )

    def parse(self, output: str) -> Dict[str, BindingClass]:
        classes: Dict[str, BindingClass] = {}
        current: Optional[BindingClass] = None

        for raw_line in output.splitlines():
            line = raw_line.rstrip()
            if not line or line.startswith("Compiled from"):
                continue
            if line == "}":
                current = None
                continue
            if line.endswith("{") and line.startswith("public "):
                header = line[:-1].strip()
                parsed = self._parse_header(header)
                if parsed is None:
                    current = None
                    continue
                current = parsed
                classes[current.fqn] = current
                continue
            if current is not None and line.startswith("  ") and line.strip().endswith(";"):
                member = line.strip()[:-1].strip()
                if not member or member in ("static",):
                    continue
                if "(" in member:
                    method = self._parse_method(member, current.fqn)
                    if method is not None:
                        current.methods.append(method)
                else:
                    bfield = self._parse_field(member)
                    if bfield is not None:
                        current.fields.append(bfield)

        return classes

    def _parse_header(self, header: str) -> Optional[BindingClass]:
        match = re.match(
            r"^public\s+(?:(?:abstract|final|sealed|non-sealed|static)\s+)*"
            r"(class|interface|enum|@interface)\s+([^\s<{]+)",
            header,
        )
        if not match:
            return None
        kind = match.group(1).replace("@", "")
        fqn = match.group(2)
        if "." in fqn:
            package, name = fqn.rsplit(".", 1)
        else:
            package, name = "", fqn
        return BindingClass(fqn=fqn, package=package, name=name, kind=kind, raw_header=header)

    @staticmethod
    def _strip_modifiers(text: str) -> Tuple[str, Set[str]]:
        found: Set[str] = set()
        rest = text.strip()
        while True:
            match = re.match(r"^(\w+)\s+", rest)
            if not match or match.group(1) not in JavapParser.MODIFIERS:
                break
            found.add(match.group(1))
            rest = rest[match.end():].strip()
        return rest, found

    @staticmethod
    def _strip_leading_generic(text: str) -> str:
        if not text.startswith("<"):
            return text
        depth = 0
        for idx, ch in enumerate(text):
            if ch == "<":
                depth += 1
            elif ch == ">":
                depth -= 1
                if depth == 0:
                    return text[idx + 1:].strip()
        return text

    @staticmethod
    def _split_top_level(text: str, delimiter: str = ",") -> List[str]:
        parts: List[str] = []
        depth = 0
        start = 0
        for idx, ch in enumerate(text):
            if ch in "<([":
                depth += 1
            elif ch in ">)]":
                depth = max(0, depth - 1)
            elif ch == delimiter and depth == 0:
                parts.append(text[start:idx].strip())
                start = idx + 1
        tail = text[start:].strip()
        if tail or parts:
            parts.append(tail)
        return [p for p in parts if p]

    @staticmethod
    def _split_type_and_name(text: str) -> Optional[Tuple[str, str]]:
        depth = 0
        split_at = -1
        for idx, ch in enumerate(text):
            if ch in "<([":
                depth += 1
            elif ch in ">)]":
                depth = max(0, depth - 1)
            elif ch.isspace() and depth == 0:
                split_at = idx
        if split_at < 0:
            return None
        left = text[:split_at].strip()
        right = text[split_at:].strip()
        if not left or not right or " " in right:
            return None
        return left, right

    @staticmethod
    def _extract_parenthesized(text: str, open_idx: int) -> Tuple[str, int]:
        depth = 0
        for idx in range(open_idx, len(text)):
            ch = text[idx]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[open_idx + 1:idx], idx
        return text[open_idx + 1:], len(text) - 1

    def _parse_method(self, member: str, class_fqn: str) -> Optional[BindingMethod]:
        method_text = re.split(r"\s+throws\s+", member, maxsplit=1)[0].strip()
        rest, modifiers = self._strip_modifiers(method_text)
        rest = self._strip_leading_generic(rest)
        open_idx = rest.find("(")
        if open_idx < 0:
            return None
        before = rest[:open_idx].strip()
        inside, close_idx = self._extract_parenthesized(rest, open_idx)
        if not before:
            return None

        pieces = before.rsplit(None, 1)
        if len(pieces) == 1:
            name = pieces[0]
            return_type = ""
        else:
            return_type, name = pieces[0].strip(), pieces[1].strip()

        is_constructor = name == class_fqn or name.replace("$", ".") == class_fqn
        if is_constructor:
            return_type = "void"
            name = "__init__"

        params: List[str] = []
        for idx, raw_param in enumerate(self._split_top_level(inside)):
            param = raw_param.strip()
            if not param:
                continue
            pair = self._split_type_and_name(param)
            if pair is not None and not pair[0].startswith("?"):
                param_type = pair[0]
            else:
                param_type = param
            params.append(param_type)

        return BindingMethod(
            name=name,
            return_type=return_type,
            params=params,
            is_static="static" in modifiers,
            is_constructor=is_constructor,
            is_abstract="abstract" in modifiers,
            raw_signature=member,
        )

    def _parse_field(self, member: str) -> Optional[BindingField]:
        field_text = member.split("=", 1)[0].strip()
        rest, modifiers = self._strip_modifiers(field_text)
        pair = self._split_type_and_name(rest)
        if pair is None:
            return None
        field_type, name = pair
        return BindingField(
            name=name,
            type=field_type,
            is_static="static" in modifiers,
            is_final="final" in modifiers,
            raw_signature=member,
        )


_PRIMITIVES = {
    "void": "None",
    "boolean": "bool",
    "byte": "int",
    "short": "int",
    "int": "int",
    "long": "int",
    "char": "str",
    "float": "float",
    "double": "float",
}

_STRING_TYPES = {
    "java.lang.String",
    "java.lang.CharSequence",
    "java.lang.StringBuilder",
    "java.lang.StringBuffer",
}

_BOXED_PRIMITIVES = {
    "java.lang.Boolean": "bool",
    "java.lang.Byte": "int",
    "java.lang.Short": "int",
    "java.lang.Integer": "int",
    "java.lang.Long": "int",
    "java.lang.Float": "float",
    "java.lang.Double": "float",
    "java.lang.Character": "str",
    "java.lang.Void": "None",
}

_COLLECTION_BASES = {
    "java.util.List",
    "java.util.ArrayList",
    "java.util.LinkedList",
    "java.util.Set",
    "java.util.HashSet",
    "java.util.LinkedHashSet",
    "java.util.Collection",
    "java.util.Iterable",
    "java.util.Queue",
    "java.util.Deque",
    "java.util.ArrayDeque",
    "java.util.Vector",
    "java.util.Stack",
}


def _split_generic(java_type: str) -> Tuple[str, List[str]]:
    if "<" not in java_type:
        return java_type.strip(), []
    idx = java_type.find("<")
    if not java_type.endswith(">"):
        return java_type.strip(), []
    base = java_type[:idx].strip()
    inner = java_type[idx + 1:-1]
    return base, JavapParser._split_top_level(inner)


def map_java_type_to_python(java_type: str) -> str:
    """Map a Java type from javap to a Python type annotation expression."""
    raw = java_type.strip()
    if not raw:
        return "Any"
    if raw.endswith("..."):
        raw = raw[:-3] + "[]"
    dims = 0
    while raw.endswith("[]"):
        dims += 1
        raw = raw[:-2].strip()

    if raw.startswith("?"):
        rest = raw[1:].strip()
        if not rest:
            mapped = "Any"
        else:
            mapped = map_java_type_to_python(re.sub(r"^(extends|super)\s+", "", rest))
    elif raw in _PRIMITIVES:
        mapped = _PRIMITIVES[raw]
    else:
        base, args = _split_generic(raw)
        if base in _PRIMITIVES:
            mapped = _PRIMITIVES[base]
        elif base in _STRING_TYPES:
            mapped = "str"
        elif base == "java.lang.Object":
            mapped = "Any"
        elif base in _BOXED_PRIMITIVES:
            mapped = _BOXED_PRIMITIVES[base]
        elif base in ("java.lang.Class", "java.lang.Class<"):
            mapped = f"type[{map_java_type_to_python(args[0])}]" if args else "type"
        elif base.startswith("android."):
            mapped = "laith." + base.replace("$", ".")
        elif base.startswith("laith."):
            mapped = base
        elif base in _COLLECTION_BASES:
            mapped = f"list[{map_java_type_to_python(args[0])}]" if args else "list[Any]"
        elif base in ("java.util.Map", "java.util.HashMap", "java.util.LinkedHashMap", "java.util.TreeMap"):
            if len(args) >= 2:
                mapped = f"dict[{map_java_type_to_python(args[0])}, {map_java_type_to_python(args[1])}]"
            else:
                mapped = "dict[Any, Any]"
        else:
            mapped = "Any"

    for _ in range(dims):
        mapped = f"list[{mapped}]"
    return mapped


def _python_identifier(name: str) -> str:
    cleaned = re.sub(r"\W", "_", name)
    if not cleaned:
        cleaned = "_"
    if cleaned[0].isdigit():
        cleaned = "_" + cleaned
    if keyword.iskeyword(cleaned):
        cleaned += "_"
    return cleaned


class StubRenderer:
    """Render parsed Android classes as Python package stubs."""

    def __init__(self, platform_label: str = ""):
        self.platform_label = platform_label

    def render_package(self, package: str, classes: Sequence[BindingClass]) -> str:
        header = [
            "# Generated by `laith generate-bindings`. Do not edit.",
            f'"""Typed Android SDK bindings for {package or "android"}'
            + (f" (API {self.platform_label})" if self.platform_label else "")
            + '."""',
            "from __future__ import annotations",
            "",
            "from typing import Any",
            "",
        ]
        if not classes:
            return "\n".join(header)

        by_name: Dict[str, BindingClass] = {c.name: c for c in classes}
        children: Dict[str, List[str]] = {}
        roots: List[str] = []
        for cls in classes:
            if "$" in cls.name:
                parent = cls.name.rsplit("$", 1)[0]
                children.setdefault(parent, []).append(cls.name)
                if parent not in by_name:
                    synthetic = BindingClass(
                        fqn=f"{cls.package}.{parent}" if cls.package else parent,
                        package=cls.package,
                        name=parent,
                        kind="class",
                    )
                    by_name[parent] = synthetic
                    roots.append(parent)
            else:
                roots.append(cls.name)

        rendered: List[str] = list(header)
        for root_name in sorted(set(roots)):
            cls = by_name.get(root_name)
            if cls is not None:
                rendered.extend(self._render_class(cls, by_name, children, 0))
                rendered.append("")

        aliases: List[str] = []
        for cls in sorted(classes, key=lambda c: c.name):
            if "$" not in cls.name:
                continue
            parts = [_python_identifier(p) for p in cls.name.split("$")]
            alias = "_".join(parts)
            aliases.append(f"{alias} = {'.'.join(parts)}")
        if aliases:
            rendered.extend(aliases)
            rendered.append("")
        return "\n".join(rendered).rstrip() + "\n"

    def _render_class(
        self,
        cls: BindingClass,
        by_name: Dict[str, BindingClass],
        children: Dict[str, List[str]],
        indent: int,
    ) -> List[str]:
        pad = "    " * indent
        simple = _python_identifier(cls.name.rsplit("$", 1)[-1])
        lines: List[str] = []
        lines.append(f"{pad}class {simple}:")
        doc = f'    {pad}"""{cls.raw_header or cls.fqn}"""' if (cls.raw_header or cls.fqn) else ""
        if doc:
            lines.append(doc)
        lines.append(f'{pad}    __laith_android_fqn__ = "{cls.fqn}"')
        lines.append("")

        wrote_member = False
        for bfield in cls.fields:
            py_type = map_java_type_to_python(bfield.type)
            field_name = _python_identifier(bfield.name)
            lines.append(f"{pad}    {field_name}: {py_type} = ...")
            wrote_member = True

        if cls.fields and (cls.methods or children.get(cls.name)):
            lines.append("")

        for bmethod in cls.methods:
            py_params: List[str] = []
            if not bmethod.is_static:
                py_params.append("self")
            for idx, param_type in enumerate(bmethod.params):
                py_params.append(f"arg{idx}: {map_java_type_to_python(param_type)}")
            return_type = "None" if bmethod.is_constructor else map_java_type_to_python(bmethod.return_type)
            decorators: List[str] = []
            if bmethod.is_static:
                decorators.append("@staticmethod")
            for dec in decorators:
                lines.append(f"{pad}    {dec}")
            method_name = bmethod.name if bmethod.is_constructor else _python_identifier(bmethod.name)
            lines.append(
                f"{pad}    def {method_name}({', '.join(py_params)}) -> {return_type}:"
            )
            signature = (bmethod.raw_signature or bmethod.name).replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'{pad}        """{signature}"""')
            lines.append(f"{pad}        ...")
            wrote_member = True

        child_names = sorted(set(children.get(cls.name, [])))
        if child_names and wrote_member:
            lines.append("")
        for idx, child_name in enumerate(child_names):
            child = by_name.get(child_name)
            if child is None:
                continue
            lines.extend(self._render_class(child, by_name, children, indent + 1))
            if idx != len(child_names) - 1:
                lines.append("")

        if not wrote_member and not child_names:
            lines.append(f"{pad}    ...")
        return lines


class BindingGenerator:
    """Generate ``laith.android.*`` stub modules from an Android SDK jar."""

    def __init__(
        self,
        sdk_path: Optional[str] = None,
        platform: Optional[str] = None,
        jar_path: Optional[str] = None,
    ):
        self.sdk_path = sdk_path or os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
        self.platform = self._normalize_platform(platform)
        self.jar_path = jar_path or self._resolve_jar_path()

    @staticmethod
    def _normalize_platform(platform: Optional[str]) -> str:
        if platform is None:
            return ""
        platform = str(platform).strip()
        if not platform:
            return ""
        if platform.isdigit():
            return f"android-{platform}"
        if not platform.startswith("android-"):
            return f"android-{platform}"
        return platform

    def _resolve_jar_path(self) -> str:
        if not self.sdk_path:
            raise RuntimeError(
                "Android SDK not found. Set ANDROID_HOME or pass --sdk."
            )
        platforms_dir = os.path.join(self.sdk_path, "platforms")
        platform = self.platform
        if not platform:
            platform = self._detect_platform(platforms_dir)
            if not platform:
                raise RuntimeError(
                    f"No Android platforms found in {platforms_dir}. Run `sdkmanager 'platforms;android-34'`."
                )
            self.platform = platform
        jar = os.path.join(platforms_dir, platform, "android.jar")
        if not os.path.exists(jar):
            raise RuntimeError(
                f"Android platform jar not found: {jar}. Install SDK platform {platform}."
            )
        return jar

    @staticmethod
    def _detect_platform(platforms_dir: str) -> str:
        if not os.path.isdir(platforms_dir):
            return ""
        candidates: List[Tuple[int, str]] = []
        for name in os.listdir(platforms_dir):
            if not name.startswith("android-"):
                continue
            suffix = name.split("-", 1)[1]
            jar = os.path.join(platforms_dir, name, "android.jar")
            if os.path.exists(jar):
                try:
                    candidates.append((int(suffix), name))
                except ValueError:
                    candidates.append((0, name))
        if not candidates:
            return ""
        candidates.sort()
        return candidates[-1][1]

    def discover_classes(
        self,
        packages: Optional[Iterable[str]] = None,
        class_names: Optional[Iterable[str]] = None,
    ) -> List[str]:
        if not os.path.exists(self.jar_path):
            raise RuntimeError(f"Android platform jar not found: {self.jar_path}")

        names: List[str] = []
        with zipfile.ZipFile(self.jar_path) as jar:
            for entry in jar.namelist():
                if not entry.endswith(".class"):
                    continue
                if entry.startswith("META-INF/") or entry.endswith("module-info.class"):
                    continue
                fqn = entry[:-6].replace("/", ".")
                names.append(fqn)

        selected = list(packages) if packages else list(DEFAULT_PACKAGES)
        package_prefixes = tuple(f"{p.strip()}" for p in selected if p and p.strip())
        if package_prefixes:
            names = [
                n for n in names
                if any(n == p or n.startswith(p + ".") or n.startswith(p + "$") for p in package_prefixes)
            ]

        if class_names:
            requested = [c.strip() for c in class_names if c and c.strip()]
            wanted: Set[str] = set()
            available = set(names)
            for item in requested:
                py_safe = item.replace("$", ".")
                candidates = {
                    item,
                    f"android.{item}",
                    f"android.widget.{item}",
                    f"android.view.{item}",
                    f"android.content.{item}",
                    f"android.os.{item}",
                }
                match = next((c for c in candidates if c in available), None)
                if match is None:
                    # Try the requested fully-qualified name even when packages filtered it out.
                    if item in available:
                        match = item
                if match:
                    wanted.add(match)
                    prefix = match + "$"
                    wanted.update(n for n in available if n.startswith(prefix))
            # If package filter hid a fully-qualified class, look it up in the jar.
            if not wanted:
                with zipfile.ZipFile(self.jar_path) as jar:
                    all_names = {
                        e[:-6].replace("/", ".")
                        for e in jar.namelist()
                        if e.endswith(".class") and not e.startswith("META-INF/")
                    }
                for item in requested:
                    if item in all_names:
                        wanted.add(item)
                        wanted.update(n for n in all_names if n.startswith(item + "$"))
                    elif f"android.{item}" in all_names:
                        base = f"android.{item}"
                        wanted.add(base)
                        wanted.update(n for n in all_names if n.startswith(base + "$"))
            names = sorted(wanted)

        return sorted(set(names))

    def _run_javap(self, class_names: Sequence[str]) -> str:
        if not class_names:
            return ""
        chunks: List[str] = []
        batch_size = 500
        for start in range(0, len(class_names), batch_size):
            batch = list(class_names[start:start + batch_size])
            try:
                result = subprocess.run(
                    ["javap", "-classpath", self.jar_path, "-public", *batch],
                    capture_output=True,
                    text=True,
                    check=False,
                )
            except FileNotFoundError as exc:
                raise RuntimeError(
                    "javap not found. Install a JDK (17+) and make sure javap is on PATH."
                ) from exc
            if result.returncode != 0 and not result.stdout:
                raise RuntimeError(
                    f"javap failed for Android platform jar: {result.stderr.strip()}"
                )
            chunks.append(result.stdout)
        return "\n".join(chunks)

    def generate(
        self,
        output_dir: str,
        packages: Optional[Iterable[str]] = None,
        class_names: Optional[Iterable[str]] = None,
    ) -> BindingGenerationResult:
        selected_packages = list(packages) if packages else None
        names = self.discover_classes(selected_packages, class_names)
        if not names:
            raise RuntimeError(
                "No Android classes matched the requested filters in "
                f"{self.jar_path}."
            )
        javap_output = self._run_javap(names)
        classes = JavapParser().parse(javap_output)

        package_groups: Dict[str, List[BindingClass]] = {}
        for cls in classes.values():
            package_groups.setdefault(cls.package, []).append(cls)

        platform_label = self.platform.split("-", 1)[-1] if self.platform else ""
        renderer = StubRenderer(platform_label=platform_label)
        output_root = Path(output_dir)
        laith_dir = output_root / "laith"
        android_dir = laith_dir / "android"
        android_dir.mkdir(parents=True, exist_ok=True)

        files_written = 0
        laith_init = laith_dir / "__init__.py"
        files_written += self._write_if_changed(
            laith_init,
            '"""Generated Android SDK bindings. Import from laith.android.*."""\n',
        )

        # Ensure every package directory (including empty parents) is importable.
        package_dirs: Set[str] = set()
        for package in package_groups:
            rel = package
            if rel.startswith("android"):
                rel = rel[len("android"):].lstrip(".")
            parts = rel.split(".") if rel else []
            current = android_dir
            for part in parts:
                current = current / part
                package_dirs.add(str(current))

        root_classes = package_groups.get("android", [])
        root_init = android_dir / "__init__.py"
        files_written += self._write_if_changed(
            root_init,
            renderer.render_package("android", root_classes),
        )
        package_counts = {p: len(cs) for p, cs in package_groups.items()}

        for package, package_classes in sorted(package_groups.items()):
            if package == "android":
                continue
            rel = package[len("android."):] if package.startswith("android.") else package
            pkg_dir = android_dir / Path(*rel.split("."))
            pkg_dir.mkdir(parents=True, exist_ok=True)
            init_file = pkg_dir / "__init__.py"
            files_written += self._write_if_changed(
                init_file,
                renderer.render_package(package, package_classes),
            )

        for pkg_dir_str in sorted(package_dirs):
            pkg_dir = Path(pkg_dir_str)
            init_file = pkg_dir / "__init__.py"
            if not init_file.exists():
                pkg_dir.mkdir(parents=True, exist_ok=True)
                files_written += self._write_if_changed(
                    init_file,
                    renderer.render_package(
                        pkg_dir.relative_to(android_dir).as_posix().replace("/", "."),
                        [],
                    ),
                )

        return BindingGenerationResult(
            output_dir=str(output_root),
            jar_path=self.jar_path,
            platform=self.platform,
            class_count=len(classes),
            file_count=files_written,
            packages=sorted(package_counts.keys()),
        )

    @staticmethod
    def _write_if_changed(path: Path, content: str) -> int:
        if path.exists():
            try:
                if path.read_text(encoding="utf-8") == content:
                    return 0
            except OSError:
                pass
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return 1


def parse_javap_output(output: str) -> Dict[str, BindingClass]:
    """Public helper used by tests and tooling."""
    return JavapParser().parse(output)


def generate_bindings(
    output_dir: str,
    sdk_path: Optional[str] = None,
    platform: Optional[str] = None,
    packages: Optional[Iterable[str]] = None,
    classes: Optional[Iterable[str]] = None,
    jar_path: Optional[str] = None,
) -> BindingGenerationResult:
    """Generate typed stub packages in ``output_dir``."""
    generator = BindingGenerator(sdk_path=sdk_path, platform=platform, jar_path=jar_path)
    return generator.generate(output_dir, packages=packages, class_names=classes)


def android_import_to_fqn(module: str, name: str) -> Optional[str]:
    """Map ``laith.android.content`` + ``Intent`` to ``android.content.Intent``."""
    if module == BINDINGS_PACKAGE:
        package = "android"
    elif module.startswith(BINDINGS_PACKAGE + "."):
        package = "android." + module[len(BINDINGS_PACKAGE) + 1:]
    else:
        return None
    if "." in name:
        nested = name.replace(".", "$")
        return f"{package}.{nested}"
    if "_" in name and not name.isupper():
        # Generated stubs flatten nested class imports with an underscore.
        return f"{package}.{name.replace('_', '$')}"
    return f"{package}.{name}"
