# Typed Android SDK Bindings

Laith's dynamic bridge can already resolve Android classes at compile time.
Typed bindings add generated Python stub packages under `laith.android.*`
so editors can provide autocomplete and type hints for the same SDK APIs.

## Generate stubs

```bash
laith generate-bindings
```

The command reads the platform `android.jar` from `ANDROID_HOME` and writes
stub packages to `.laith/bindings/laith/android/` in the current project.

Useful options:

```bash
# Pick a platform (defaults to the project's compile SDK)
laith generate-bindings --platform 34

# Limit generated packages
laith generate-bindings --packages android.content,android.os

# Limit generated classes (nested classes are included automatically)
laith generate-bindings --classes Intent,Uri,Build

# Write somewhere else
laith generate-bindings --output ./stubs

# Override the SDK location
laith generate-bindings --sdk /path/to/Android/Sdk
```

Generated packages look like this:

```text
.laith/bindings/
└── laith/
    └── android/
        ├── __init__.py
        ├── content/
        │   └── __init__.py      # Intent, Context, ...
        ├── net/
        │   └── __init__.py      # Uri, ...
        └── os/
            └── __init__.py      # Build, Bundle, ...
```

Add `.laith/bindings` to your IDE's extra Python paths (for example
`python.analysis.extraPaths` in VS Code) or to `PYTHONPATH` to enable
autocomplete and type checking.

## Use typed imports in code

```python
from laith.android.content import Intent
from laith.android.net import Uri
from laith.android.os import Build

def open_docs():
    intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://laith.dev"))
    context.startActivity(intent)

def main_ui():
    Text(f"Device: {Build.MANUFACTURER} {Build.MODEL}")
```

The compiler maps those imports directly to their Android classes and
generates the same Kotlin calls as the dynamic bridge:

```kotlin
val v_1 = "https://laith.dev"
val v_2 = android.net.Uri.parse(v_1)
val v_3 = android.content.Intent(android.content.Intent.ACTION_VIEW, v_2)
```

## Gradual migration

Existing code that uses the dynamic bridge does not need to change.
`Intent(...)`, `Uri.parse(...)` and `Build.MODEL` still resolve without
imports. You can add explicit `from laith.android... import ...` imports
screen by screen or file by file.

Imports also work with aliases:

```python
from laith.android.content import Intent as AndroidIntent
from laith.android.os import Build_VERSION
```

Generated stubs include:

- class fields with their Python-mapped types
- methods with typed parameters and return annotations
- static methods with `@staticmethod`
- overloaded constructors and methods
- nested Android classes
- docstrings preserving the original Java signature for reference
