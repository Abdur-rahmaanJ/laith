---
hide:
  - navigation
  - toc
---

<div class="l-hero">
  <div class="l-hero__copy">
    <div class="l-hero__eyebrow"><span class="l-pulse"></span> Python &rarr; Native Android</div>
    <h1>Write Python.<br><span class="l-gradient-text">Ship real Android.</span></h1>
    <p class="l-hero__lead">Laith compiles a statically typed Python subset directly into readable Kotlin, Jetpack Compose, coroutines and optional NDK C++ — no embedded CPython, no runtime bridge.</p>
    <div class="l-hero__actions">
      <a class="l-btn l-btn--primary" href="getting-started/">Get started <span aria-hidden="true">&rarr;</span></a>
      <a class="l-btn l-btn--ghost" href="https://github.com/Abdur-rahmaanJ/laith">View on GitHub</a>
    </div>
    <div class="l-hero__meta">
      <span>Python 3.10+</span>
      <span>Android API 24+</span>
      <span>Native APK &amp; AAB</span>
    </div>
  </div>

  <div class="l-hero__visual" aria-hidden="true">
    <div class="l-code-window">
      <div class="l-code-window__bar">
        <span class="l-dot l-dot--red"></span>
        <span class="l-dot l-dot--amber"></span>
        <span class="l-dot l-dot--green"></span>
        <span class="l-code-window__title">app.py</span>
        <span class="l-chip">Laith</span>
      </div>
      <pre><code><span class="tok-kw">from</span> laith <span class="tok-kw">import</span> Column, Text, Button, state
<span class="tok-kw">from</span> laith.android.widget <span class="tok-kw">import</span> Toast

<span class="tok-kw">def</span> <span class="tok-fn">main_ui</span>():
    count = <span class="tok-fn">state</span>(<span class="tok-num">0</span>)

    <span class="tok-fn">Column</span>(
        <span class="tok-fn">Text</span>(<span class="tok-str">f"Tapped {count.value} times"</span>),
        <span class="tok-fn">Button</span>(
            <span class="tok-str">"Tap me"</span>,
            on_click=<span class="tok-kw">lambda</span>: count.<span class="tok-fn">set</span>(count.value + <span class="tok-num">1</span>),
        ),
    )</code></pre>
      <div class="l-code-window__output">
        <div class="l-code-window__output-label">
          <span class="l-arrow">&darr;</span> Compiled Kotlin
        </div>
        <pre><code><span class="tok-ann">@Composable</span>
<span class="tok-kw">fun</span> <span class="tok-fn">mainUi</span>() {
    <span class="tok-kw">val</span> count = <span class="tok-fn">remember</span> { <span class="tok-fn">mutableStateOf</span>(<span class="tok-num">0</span>) }
    <span class="tok-fn">Column</span> {
        <span class="tok-fn">Text</span>(<span class="tok-str">"Tapped ${count.value} times"</span>)
        <span class="tok-fn">Button</span>(onClick = { count.value++ }) {
            <span class="tok-fn">Text</span>(<span class="tok-str">"Tap me"</span>)
        }
    }
}</code></pre>
      </div>
    </div>
  </div>
</div>

<div class="l-stat-grid">
  <div class="l-stat">
    <strong>0</strong>
    <span>embedded CPython runtimes</span>
  </div>
  <div class="l-stat">
    <strong>40+</strong>
    <span>Material 3 Compose widgets</span>
  </div>
  <div class="l-stat">
    <strong>4,200+</strong>
    <span>Android SDK classes bridged</span>
  </div>
  <div class="l-stat">
    <strong>1</strong>
    <span>readable Kotlin output</span>
  </div>
</div>

## Explore the documentation

<p class="l-section-lead">Start building an app, discover the Android bridge, or dive into the compiler pipeline.</p>

<div class="grid cards l-doc-grid" markdown>

-   :material-rocket-launch-outline:{ .lg .middle } **Getting started**

    ---

    Install Laith, scaffold a project, and build your first real Android app.

    [:octicons-arrow-right-24: Quick start](getting-started.md)

-   :material-api:{ .lg .middle } **API reference**

    ---

    Every composable, state primitive, networking helper, and Android interop builtin.

    [:octicons-arrow-right-24: Browse the API](api.md)

-   :material-bridge:{ .lg .middle } **Dynamic Android bridge**

    ---

    Call any Android SDK class directly from Python with compile-time resolution.

    [:octicons-arrow-right-24: How the bridge works](features/dynamic_bridge.md)

-   :material-code-braces:{ .lg .middle } **Typed SDK bindings**

    ---

    Generate `laith.android.*` stubs for autocomplete, type hints, and explicit imports.

    [:octicons-arrow-right-24: Generate bindings](features/typed_bindings.md)

-   :material-sitemap-outline:{ .lg .middle } **Architecture**

    ---

    Follow Python through semantic analysis, SSA IR, optimization, and native backends.

    [:octicons-arrow-right-24: See the pipeline](ARCHITECTURE.md)

-   :material-list-status:{ .lg .middle } **Implementation status**

    ---

    What is complete today, what is next, and where each feature lives.

    [:octicons-arrow-right-24: View status](STATUS.md)

</div>

## A real app, in real Python

Write familiar Python. Laith turns it into idiomatic Compose and Kotlin that you can read, debug, and ship.

=== "Python"

    ```python
    from laith import Column, Text, Button, state
    from laith.android.content import Intent
    from laith.android.net import Uri
    from laith.android.widget import Toast

    def open_docs():
        intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://laith.dev"))
        context.startActivity(intent)
        Toast.makeText(context, "Opening docs", Toast.LENGTH_SHORT).show()

    def main_ui():
        count = state(0)
        Column(
            Text(f"Tapped {count.value} times"),
            Button("Open docs", on_click=lambda: open_docs()),
            Button("Increment", on_click=lambda: count.set(count.value + 1)),
        )
    ```

=== "Generated Kotlin"

    ```kotlin
    fun openDocs(): Unit {
        val context = laith.runtime.LaithContext.current
        val v_1 = "https://laith.dev"
        val v_2 = android.net.Uri.parse(v_1)
        val v_3 = android.content.Intent(android.content.Intent.ACTION_VIEW, v_2)
        val v_4 = context?.startActivity(v_3)
        val v_5 = android.widget.Toast.makeText(
            context, "Opening docs", android.widget.Toast.LENGTH_SHORT
        )
        val v_6 = v_5.show()
    }

    @Composable
    fun mainUi(): Unit {
        val count = remember { mutableStateOf<Any?>(0) }
        Column {
            Text("Tapped ${(count.value)} times")
            Button(onClick = { openDocs() }) { Text("Open docs") }
            Button(onClick = { count.value = (count.value as? Number)?.toInt() + 1 }) {
                Text("Increment")
            }
        }
    }
    ```

## Built for the whole Android stack

<div class="l-pillar-grid">
  <div class="l-pillar">
    <div class="l-pillar__icon">⚡</div>
    <h3>No interpreter overhead</h3>
    <p>Your Python is compiled ahead of time into JVM bytecode and optional C++ through the NDK. Apps start fast and stay fast.</p>
  </div>
  <div class="l-pillar">
    <div class="l-pillar__icon">🧩</div>
    <h3>Native Compose UI</h3>
    <p>Laith emits real Jetpack Compose — Material 3 widgets, navigation, reactive state, lifecycle hooks, and lazy lists.</p>
  </div>
  <div class="l-pillar">
    <div class="l-pillar__icon">🔌</div>
    <h3>Android SDK access</h3>
    <p>Use the dynamic bridge for instant discovery, or generate typed <code>laith.android.*</code> bindings for IDE autocomplete.</p>
  </div>
  <div class="l-pillar">
    <div class="l-pillar__icon">🛠️</div>
    <h3>One inner loop</h3>
    <p><code>laith run</code>, hot reload, source maps that point to Python lines, and release builds with signing and R8.</p>
  </div>
</div>

<div class="l-chip-row" aria-label="Supported features">
  <span>Jetpack Compose</span>
  <span>Coroutines</span>
  <span>WorkManager</span>
  <span>Navigation</span>
  <span>SQLite</span>
  <span>Preferences</span>
  <span>SecureStorage</span>
  <span>HTTP client</span>
  <span>NDK / JNI</span>
  <span>Deep links</span>
  <span>Runtime permissions</span>
  <span>Flavors</span>
</div>

<div class="l-cta">
  <div>
    <h2>Ready to build your next Android app in Python?</h2>
    <p>Scaffold a project in one command and compile it straight to a native Android APK.</p>
  </div>
  <div class="l-cta__actions">
    <a class="l-btn l-btn--primary" href="getting-started/">Start building <span aria-hidden="true">&rarr;</span></a>
    <a class="l-btn l-btn--ghost" href="api/">Read the API</a>
  </div>
</div>
