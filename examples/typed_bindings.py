"""
Example: Typed Android SDK bindings

Generate editor-friendly `laith.android.*` stub packages from the Android SDK:

    laith generate-bindings
    laith generate-bindings --platform 34 --packages android.content,android.os
    laith generate-bindings --classes Intent,Uri,Build

By default stubs go to `.laith/bindings` inside the project. Add that folder
to your editor's extra Python paths (or PYTHONPATH) for autocomplete and type
hints. Generated modules include Android fields, nested classes and typed
method signatures.

You can then import classes explicitly in Laith code:

    from laith.android.content import Intent
    from laith.android.net import Uri
    from laith.android.os import Build

The existing dynamic bridge still works, so `Intent(...)` without an import
continues to compile unchanged. Explicit imports simply make the source
clearer and remove the discovery guesswork.
"""

from laith.android.content import Intent
from laith.android.net import Uri
from laith.android.os import Build


def open_docs():
    intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://laith.dev"))
    context.startActivity(intent)


def main_ui():
    Column(
        Text(f"Device: {Build.MANUFACTURER} {Build.MODEL}"),
        Button("Open docs", on_click=lambda: open_docs()),
    )
