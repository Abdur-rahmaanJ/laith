# Getting started

Laith compiles a statically analyzed subset of Python into Kotlin, Jetpack Compose, and native C++. This guide gets you from zero to a running Android app.

## Prerequisites

- Python **3.10+**
- JDK **17**
- Android SDK with platform **34** and build tools
- Android SDK Platform-Tools (`adb`)
- An emulator or Android device

Check your setup at any time:

```bash
laith doctor
```

## Install

```bash
pip install laith
```

For a local checkout of this repository:

```bash
pip install -e .
```

## Create a project

```bash
laith init myapp
cd myapp
```

This creates a complete Android project with a Gradle wrapper, Compose setup, `laith.toml`, and the Laith runtime files.

## Write your app

Edit `src/main.py`:

```python
from laith import Column, Text, Button, state

def main_ui():
    count = state(0)
    Column(
        Text(f"Tapped {count.value} times"),
        Button("Tap me", on_click=lambda: count.set(count.value + 1)),
    )
```

`main_ui()` is the Compose entry point. Every `Text`, `Button`, and `Column` becomes a real Jetpack Compose call.

## Build and run

```bash
# Compile Python to Kotlin
laith build

# Build the debug APK
laith compile

# Build, install, launch, and stream logs
laith run
```

You can also target a specific device:

```bash
laith run --device emulator-5554
```

## Project configuration

Laith reads `laith.toml` at the project root:

```toml
version = "1.0"

[app]
name = "MyApp"
namespace = "com.example.myapp"

[app.identity]
id = "com.example.myapp"
version_code = 1
version_name = "1.0.0"

[sdk]
min = 24
target = 34
compile = 34

[features]
compose = true
native = true
```

## Call Android APIs

Any Android SDK class can be used directly with the [dynamic bridge](features/dynamic_bridge.md):

```python
from laith.android.os import Build

def main_ui():
    Text(f"Running on {Build.MANUFACTURER} {Build.MODEL}")
```

Generate typed stubs for editor autocomplete and explicit imports:

```bash
laith generate-bindings
```

Then add `.laith/bindings` to your IDE's extra Python paths. See [Typed SDK bindings](features/typed_bindings.md) for all options.

## Next steps

- [API reference](api.md) — UI widgets, state, navigation, networking, and builtins
- [Architecture](ARCHITECTURE.md) — how the compiler turns Python into Kotlin and C++
- [Features](features/dynamic_bridge.md) — deep dives into the Android bridge, lifecycle, storage, and more
- [Implementation status](STATUS.md) — what is complete and what is coming next
