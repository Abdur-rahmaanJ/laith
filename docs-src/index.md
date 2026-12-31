---
hide:
  - navigation
  - toc
---

<div class="home-intro">
  <h1>Write Android apps in Python.<br>Compile them to Kotlin.</h1>
  <p>Laith compiles a static subset of Python into Kotlin and Jetpack Compose, with optional C++ through the NDK. The APK runs on the JVM and Android runtime. There is no CPython interpreter inside the app.</p>
  <div class="home-actions">
    <a class="button-primary" href="getting-started/">Install and build an app</a>
    <a class="text-link" href="https://github.com/Abdur-rahmaanJ/laith">Source on GitHub</a>
  </div>
</div>

<div class="code-pair">
  <div class="code-card">
    <p class="code-label">Python</p>
    <pre><code><span class="tok-kw">from</span> laith <span class="tok-kw">import</span> Column, Text, TextField, Checkbox, Switch, Button

<span class="tok-kw">def</span> <span class="tok-fn">main_ui</span>():
    <span class="tok-fn">Column</span>(
        <span class="tok-fn">Text</span>(<span class="tok-str">"Laith controls"</span>),
        <span class="tok-fn">TextField</span>(value=<span class="tok-str">"myapp"</span>, label=<span class="tok-str">"Project"</span>),
        <span class="tok-fn">Checkbox</span>(checked=<span class="tok-kw">True</span>),
        <span class="tok-fn">Switch</span>(checked=<span class="tok-kw">True</span>),
        <span class="tok-fn">Button</span>(<span class="tok-str">"Build"</span>, on_click=<span class="tok-kw">lambda</span>: <span class="tok-fn">print</span>(<span class="tok-str">"build"</span>)),
    )</code></pre>
  </div>
  <div class="app-shot">
    <p class="code-label">Running on Android</p>
    <img src="assets/images/app-screenshot.png" alt="Laith app with text field, checkbox, switch, and button running on Android" width="720" height="520">
  </div>
</div>

<section class="home-section">
  <h2>Documentation</h2>
  <ul class="doc-links">
    <li>
      <a href="getting-started/">Getting started</a>
      <p>Install Laith, create a project, and run it on an emulator or device.</p>
    </li>
    <li>
      <a href="api/">API reference</a>
      <p>Compose widgets, state, navigation, networking, permissions, and Android interop.</p>
    </li>
    <li>
      <a href="features/dynamic_bridge/">Dynamic Android bridge</a>
      <p>Call Android SDK classes from Python with compile-time bytecode lookup.</p>
    </li>
    <li>
      <a href="features/typed_bindings/">Typed SDK bindings</a>
      <p>Generate <code>laith.android.*</code> stubs for explicit imports and editor completion.</p>
    </li>
    <li>
      <a href="ARCHITECTURE/">Architecture</a>
      <p>The frontend, SSA IR, optimizer, Kotlin backend, and native backend.</p>
    </li>
    <li>
      <a href="STATUS/">Implementation status</a>
      <p>What is implemented, what is in progress, and what is planned.</p>
    </li>
  </ul>
</section>

<section class="home-section">
  <h2>How compilation works</h2>
  <ol class="pipeline">
    <li><a href="compiler/FRONTEND/">Frontend:</a> parses Python, resolves symbols and types, and records required Android permissions.</li>
    <li><a href="compiler/IR/">IR:</a> lowers the AST to SSA form with classes, methods, fields, and source locations.</li>
    <li><a href="compiler/OPTIMIZER/">Optimizer:</a> removes dead code, folds constants, and inlines small functions.</li>
    <li><a href="compiler/BACKEND_KOTLIN/">Kotlin backend:</a> emits Jetpack Compose, coroutines, and Gradle project files.</li>
    <li><a href="compiler/BACKEND_NATIVE/">Native backend:</a> emits C++ and JNI when native code is requested.</li>
  </ol>
</section>
