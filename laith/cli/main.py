import click
from rich.console import Console
from rich.panel import Panel
import os
import sys
from laith.compiler.errors import CompileError
from laith.compiler.frontend.analyzer import SemanticAnalyzer, Parser
from laith.compiler.ir.builder import IRBuilder
from laith.compiler.backend.kotlin.emitter import KotlinEmitter
from laith.compiler.backend.native.emitter import CPPEmitter
from laith.compiler.backend.native.jni_emitter import JNIEmitter
from laith.compiler.optimizer.base import Optimizer
from laith.compiler.optimizer.dce import DCEPass
from laith.compiler.optimizer.const_fold import ConstantFoldingPass
from laith.compiler.optimizer.inliner import InlinerPass

console = Console()

@click.group()
def main():
    """Laith: Python to Native Android Compiler Platform."""
    pass

from laith.utils.project import ProjectGenerator

from laith.utils.config import ConfigManager, AppConfig
from laith.utils.gradle import GradleOrchestrator
from laith.utils.adb import ADBOrchestrator
...
@main.command()
@click.argument("name")
def init(name: str):
    """Initialize a new Laith project."""
    console.print(Panel(f"Initializing project: [bold green]{name}[/bold green]"))
    
    # Create project directory first
    os.makedirs(name, exist_ok=True)
    
    # Robust name sanitization for package/ID (only alphanumeric and underscores)
    import re
    safe_name = re.sub(r'[^a-zA-Z0-9_]', '_', name.lower())
    # Ensure it doesn't start with a number and has no double underscores
    safe_name = re.sub(r'^[^a-zA-Z]+', '', safe_name)
    safe_name = re.sub(r'_+', '_', safe_name).strip('_')
    
    # Generate default config
    config_obj = AppConfig(
        name=os.path.basename(name).replace("/", "_").replace("\\", "_"),
        namespace=f"com.example.{safe_name}"
    )
    config_obj.identity.id = f"com.example.{safe_name}"
    
    # Write laith.toml
    toml_path = os.path.join(name, "laith.toml")
    with open(toml_path, "w") as f:
        f.write(f"""# Laith Project Configuration
version = "1.0"

[app]
name = "{config_obj.name}"
namespace = "{config_obj.namespace}"

[app.identity]
id = "{config_obj.identity.id}"
version_code = 1
version_name = "1.0.0"

[sdk]
min = 24
target = 34
compile = 34

[features]
compose = true
native = true

# Product flavors — uncomment and customize as needed:
# [flavors.dev]
# application_id = "com.example.{safe_name}.dev"
# version_name = "1.0.0-dev"
# 
# [flavors.prod]
# application_id = "com.example.{safe_name}"
# version_name = "1.0.0"
""")

    gen = ProjectGenerator(name, config_obj.to_dict())
    gen.generate()
    
    # Inject Gradle Wrapper
    gradle = GradleOrchestrator(name)
    gradle.inject_wrapper()
    
    # Create default source
    os.makedirs(os.path.join(name, "src"), exist_ok=True)
    with open(os.path.join(name, "src", "main.py"), "w") as f:
        f.write('from laith import Column, Text\n\ndef main_ui():\n    Column(\n        Text("Hello from Laith!")\n    )\n')
    
    console.print(f"Created complete Android project structure for {name}")
    console.print(f"Project configuration written to [bold cyan]{name}/laith.toml[/bold cyan]")
    console.print("\n[bold]Next steps:[/bold]")
    console.print(f"  1. [cyan]cd {name}[/cyan]")
    console.print("  2. [cyan]laith build[/cyan]")
    console.print("  3. [cyan]laith run[/cyan] (or [cyan]laith android[/cyan])\n")

@main.command()
@click.option("--release", is_flag=True, help="Build in release mode")
@click.option("--bundle", is_flag=True, help="Build AAB bundle instead of APK")
@click.option("--project", "-p", help="Project directory")
@click.option("--flavor", "-f", help="Product flavor to build (e.g. dev, prod)")
def compile(release: bool, bundle: bool, project: str, flavor: str):
    """Compile the generated project into an Android APK/AAB."""
    # 0. Detect project
    config, project_path = ConfigManager.find_and_load(project or ".")
    
    if not project_path:
        console.print("[bold red]Error:[/bold red] No Laith project found. Run this inside a project or use --project.")
        sys.exit(1)

    mode = "release" if release else "debug"
    if flavor:
        if flavor not in config.flavors:
            console.print(f"[bold red]Error:[/bold red] Flavor '{flavor}' not found in laith.toml. Available: {', '.join(config.flavors.keys())}")
            sys.exit(1)
        config.active_flavor = flavor
        console.print(f"[bold yellow]Building flavor: {flavor}[/bold yellow]")
    console.print(f"[bold yellow]Compiling Android app ({mode} mode)...[/bold yellow]")
    
    gradle = GradleOrchestrator(project_path)
    
    if release:
        gradle.generate_signing_config()
        
    task = f"assemble{flavor.capitalize() if flavor else ''}{mode.capitalize()}"
    if bundle:
        task = f"bundle{flavor.capitalize() if flavor else ''}{mode.capitalize()}"
        
    if gradle.run_task(task):
        if bundle:
             path = os.path.join(project_path, "app", "build", "outputs", "bundle", mode, f"app-{mode}.aab")
             console.print(f"\n[bold green]Build Successful![/bold green]")
             console.print(f"AAB located at: [bold cyan]{path}[/bold cyan]")
        else:
             apk_path = gradle.get_apk_path(mode)
             console.print(f"\n[bold green]Build Successful![/bold green]")
             console.print(f"APK located at: [bold cyan]{apk_path}[/bold cyan]")
    else:
        console.print("\n[bold red]Build Failed.[/bold red]")
        sys.exit(1)

@main.command()
@click.option("--device", "-d", help="Target device ID")
@click.option("--project", "-p", help="Project directory")
@click.option("--flavor", "-f", help="Product flavor to run (e.g. dev, prod)")
@click.pass_context
def run(ctx, device: str, project: str, flavor: str):
    """Build, install, and run the app on a device."""
    # 1. Load config for package name
    if project:
        if not os.path.exists(os.path.join(project, "laith.toml")):
             if os.path.basename(os.path.abspath(".")) == project and os.path.exists("laith.toml"):
                 project = "."
             else:
                 console.print(f"[bold red]Error:[/bold red] '{project}' is not a Laith project.")
                 sys.exit(1)
        config = ConfigManager.load_from_file(os.path.join(project, "laith.toml"))
    else:
        config, project = ConfigManager.find_and_load()
    
    if not project:
        console.print("[bold red]Error:[/bold red] No Laith project found.")
        sys.exit(1)

    if flavor:
        if flavor not in config.flavors:
            console.print(f"[bold red]Error:[/bold red] Flavor '{flavor}' not found in laith.toml. Available: {', '.join(config.flavors.keys())}")
            sys.exit(1)
        config.active_flavor = flavor
        console.print(f"[bold yellow]Running flavor: {flavor}[/bold yellow]")

    package_name = config.identity.id
    if flavor and config.active_flavor:
        f = config.flavors.get(flavor)
        if f and f.application_id:
            package_name = f.application_id
    
    # 2. Device Discovery (Fail fast if no device before building)
    adb = ADBOrchestrator()
    try:
        devices = adb.list_devices()
    except Exception:
        sys.exit(1)
    
    if not devices:
        console.print("[bold red]No devices found.[/bold red] Connect a device or start an emulator.")
        sys.exit(1)
    
    target_device = device
    if not target_device:
        if len(devices) > 1:
            console.print(f"[yellow]Multiple devices detected. Using first one: {devices[0]}[/yellow]")
            console.print(f"[dim]Available: {', '.join(devices)}[/dim]")
        target_device = devices[0]
    elif target_device not in devices:
        console.print(f"[bold red]Device {target_device} not found.[/bold red]")
        sys.exit(1)

    # 3. Build Kotlin code first
    console.print("[bold yellow]Compiling Python to Kotlin...[/bold yellow]")
    src_dir = os.path.join(project, "src")
    if os.path.exists(os.path.join(src_dir, "main.py")):
        try:
            ctx.invoke(build, file=os.path.join(src_dir, "main.py"), project=project, flavor=flavor)
        except Exception as e:
            console.print(f"[bold red]Build failed:[/bold red] {str(e)}")
            sys.exit(1)

    # 4. Build & Install via Gradle (React Native style)
    gradle = GradleOrchestrator(project)
    
    # PERFORMANCE OPTIMIZATION: Detect device ABI to build ONLY what we need
    device_abi = adb.get_device_abi(target_device)
    console.print(f"Targeting device ABI: [bold magenta]{device_abi}[/bold magenta]")
    
    env = {"ANDROID_SERIAL": target_device}
    # Industry-standard performance flags used by high-end frameworks
    perf_args = [
        "-Pandroid.injected.build.abi.only=true",
        f"-Pandroid.injected.abi={device_abi}",
        "--parallel",
        "--configuration-cache",
        "--build-cache"
    ]
    
    task_suffix = f"{flavor.capitalize() if flavor else ''}Debug"
    console.print(f"[bold yellow]Building and installing to {target_device} ({device_abi})...[/bold yellow]")
    if not gradle.run_task(f"install{task_suffix}", args=perf_args, env_overrides=env):
        console.print("[bold red]Build/Install failed. Aborting run.[/bold red]")
        sys.exit(1)
    
    # 5. Start Activity
    try:
        adb.start_activity(target_device, package_name)
        
        # 6. Telemetry
        adb.stream_logs(target_device, package_name, project_path=project)
    except Exception as e:
        console.print(f"[bold red]Run failed:[/bold red] {str(e)}")
        sys.exit(1)

@main.command()
@click.option("--device", "-d", help="Target device ID")
@click.option("--project", "-p", help="Project directory")
@click.option("--hot", is_flag=True, help="Use hot reload (apply changes without full restart)")
def watch(device: str, project: str, hot: bool):
    """Watch for changes and live-reload on device."""
    import time
    from pathlib import Path
    
    # 0. Load Configuration
    config, project_path = ConfigManager.find_and_load(project or ".")
    if not project_path:
        console.print("[bold red]Error:[/bold red] No Laith project found.")
        sys.exit(1)
        
    src_dir = Path(project_path) / "src"
    console.print(f"Watching [bold cyan]{src_dir}[/bold cyan] for changes...")
    
    last_mtime = {}
    
    def get_mtimes():
        return {f: f.stat().st_mtime for f in src_dir.glob("**/*.py")}
    
    last_mtimes = get_mtimes()
    
    package_name = config.identity.id
    adb = ADBOrchestrator()
    gradle = GradleOrchestrator(project_path)
    
    try:
        while True:
            time.sleep(1)
            curr_mtimes = get_mtimes()
            
            changed_files = []
            for f, mtime in curr_mtimes.items():
                if f not in last_mtimes or mtime > last_mtimes[f]:
                    changed_files.append(f)
            
            if changed_files:
                console.print(f"\n[bold yellow]Change detected in {len(changed_files)} file(s), rebuilding...[/bold yellow]")
                try:
                    ctx = click.get_current_context()
                    # Compile all changed files
                    for f in changed_files:
                        ctx.invoke(build, file=str(f), project=project_path)
                    
                    if hot:
                        # Hot reload: push Kotlin and trigger applyChanges
                        device_id = device or adb.list_devices()[0]
                        adb.hot_reload(device_id, package_name, project_path)
                        console.print("[bold green]Hot reload applied.[/bold green]")
                    else:
                        # Full rebuild and run
                        ctx.invoke(run, device=device, project=project_path)
                        console.print("[bold green]Live Preview Updated.[/bold green]")
                except Exception as e:
                    console.print(f"[bold red]Rebuild failed:[/bold red] {str(e)}")
                
                last_mtimes = curr_mtimes
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Stopping Live Preview...[/bold yellow]")

@main.command()
@click.option("--device", "-d", help="Target device ID")
@click.option("--project", "-p", help="Project directory")
@click.pass_context
def hot_reload(ctx, device: str, project: str):
    """Hot reload the app without full restart using applyChanges."""
    config, project_path = ConfigManager.find_and_load(project or ".")
    if not project_path:
        console.print("[bold red]Error:[/bold red] No Laith project found.")
        sys.exit(1)
    
    package_name = config.identity.id
    src_dir = os.path.join(project_path, "src")
    
    console.print("[bold yellow]Hot reloading...[/bold yellow]")
    
    # 1. Recompile Python to Kotlin
    try:
        ctx.invoke(build, file=os.path.join(src_dir, "main.py"), project=project_path)
    except Exception as e:
        console.print(f"[bold red]Compilation failed:[/bold red] {str(e)}")
        sys.exit(1)
    
    # 2. Incremental build via Gradle
    gradle = GradleOrchestrator(project_path)
    if not gradle.run_task("compileDebugKotlin", args=["--parallel"]):
        console.print("[bold red]Kotlin compilation failed.[/bold red]")
        sys.exit(1)
    
    # 3. Apply changes via ADB
    adb = ADBOrchestrator()
    try:
        devices = adb.list_devices()
        target = device or devices[0]
        adb.hot_reload(target, package_name, project_path)
        console.print("[bold green]Hot reload complete![/bold green]")
    except Exception as e:
        console.print(f"[bold red]Hot reload failed:[/bold red] {str(e)}")
        sys.exit(1)

@main.command(name="android")
@click.option("--device", "-d", help="Target device ID")
@click.option("--project", "-p", help="Project directory")
@click.pass_context
def android_cmd(ctx, device: str, project: str):
    """Alias for 'laith run'. (npm run android style)"""
    ctx.invoke(run, device=device, project=project)

@main.command()
@click.argument("file", type=click.Path(exists=True), required=False)
@click.option("--output", "-o", help="Output Kotlin file (optional if --project is used)")
@click.option("--project", "-p", help="Target Laith project directory")
@click.option("--flavor", "-f", help="Product flavor to build for")
def build(file: str, output: str, project: str, flavor: str):
    """Compile a Python file to Kotlin."""
    if not file:
        file = "src/main.py"
        if not os.path.exists(file):
            console.print("[bold red]Error:[/bold red] No source file specified and 'src/main.py' not found.")
            sys.exit(1)

    console.print(f"Compiling [bold cyan]{file}[/bold cyan]...")
    
    # 0. Load Configuration
    if project:
        if not os.path.exists(os.path.join(project, "laith.toml")):
             if os.path.basename(os.path.abspath(".")) == project and os.path.exists("laith.toml"):
                 project = "."
        config = ConfigManager.load_from_file(os.path.join(project, "laith.toml"))
    else:
        config, project = ConfigManager.find_and_load(os.path.dirname(os.path.abspath(file)))
    
    if flavor:
        if flavor not in config.flavors:
            console.print(f"[bold red]Error:[/bold red] Flavor '{flavor}' not found in laith.toml. Available: {', '.join(config.flavors.keys())}")
            sys.exit(1)
        config.active_flavor = flavor

    with open(file, "r") as f:
        source = f.read()
    
    try:
        # 1. Parse & Analyze
        tree = Parser.parse(source)
        # Pass SDK path to analyzer for Phase 7 Dynamic Bridging
        sdk_path = os.environ.get("ANDROID_HOME") or "/home/appinv/Android/Sdk"
        analyzer = SemanticAnalyzer(sdk_path=sdk_path)
        global_scope = analyzer.analyze(tree)
        
        # 2. Build IR
        builder = IRBuilder(global_scope)
        module = builder.build(tree)
        
        # 3. Optimize
        optimizer = Optimizer()
        optimizer.add_pass(ConstantFoldingPass())
        optimizer.add_pass(DCEPass())
        optimizer.add_pass(InlinerPass())
        optimizer.optimize(module)
        
        # 4. Emit Kotlin
        emitter = KotlinEmitter()
        kotlin_code = emitter.emit(module)
        
        # 5. Emit Native (if needed)
        native_emitter = CPPEmitter()
        native_code = native_emitter.emit(module)
        
        # 6. Handle output destination
        final_output = output or "out.kt"
        config_dict = config.to_dict()
        package_name = config_dict["namespace"]

        if project:
            # Re-run generator to keep native project in sync with laith.toml
            config_dict = config.to_dict()
            # Ensure app_name is always valid (basename) even if project path is complex
            config_dict["app_name"] = os.path.basename(os.path.abspath(project))
            
            # Pass inferred permissions to the generator
            config_dict["inferred_permissions"] = global_scope.metadata.get("required_permissions", [])

            # Pass deep link routes for intent-filter generation
            config_dict["deep_links"] = emitter.get_deep_link_routes()
            
            gen = ProjectGenerator(project, config_dict)
            gen.generate()
            
            # Ensure Gradle Wrapper is present
            gradle = GradleOrchestrator(project)
            gradle.inject_wrapper()
            
            package_path = package_name.replace(".", "/")
            dest_dir = os.path.join(project, "app", "src", "main", "kotlin", package_path)
            os.makedirs(dest_dir, exist_ok=True)
            
            # Map input filename to output filename (main.py -> main.kt)
            filename = os.path.basename(file).replace(".py", ".kt")
            final_output = os.path.join(dest_dir, filename)
            
            # Prepend package name
            kotlin_code = f"package {package_name}\n\n{kotlin_code}"

        with open(final_output, "w") as f:
            f.write(kotlin_code)
            
        # 6.5 Save Source Map (Phase 8)
        if project:
            map_dir = os.path.join(project, ".laith", "maps")
            os.makedirs(map_dir, exist_ok=True)
            map_name = os.path.basename(file) + ".map"
            map_path = os.path.join(map_dir, map_name)
            
            # Simple line-to-line mapping
            source_map = emitter.get_source_map()
            with open(map_path, "w") as f:
                for out_l, in_l in source_map:
                    f.write(f"{out_l}:{in_l}\n")
            console.print(f"Source map saved to [bold green]{map_path}[/bold green]")

        if native_code:
            if project:
                native_dir = os.path.join(project, "app", "src", "main", "cpp")
            else:
                native_dir = os.path.dirname(final_output) or "."
            
            os.makedirs(native_dir, exist_ok=True)
            native_filename = os.path.basename(file).replace(".py", ".cpp")
            native_output = os.path.join(native_dir, native_filename)
            with open(native_output, "w") as f:
                f.write(native_code)
            
            if project:
                # Update CMakeLists if it exists
                cmake_path = os.path.join(native_dir, "CMakeLists.txt")
                if os.path.exists(cmake_path):
                    with open(cmake_path, "r") as f:
                        cmake_content = f.read()
                    if native_filename not in cmake_content:
                        # Simple append for now
                        cmake_content = cmake_content.replace("{{ native_sources }}", f"{native_filename}\n    {{{{ native_sources }}}}")
                        with open(cmake_path, "w") as f:
                            f.write(cmake_content)
                
            console.print(f"[bold green]Native code written to {native_output}[/bold green]")

        # Always update JNI Bridge if native is enabled, to keep it in sync with package name
        if config.features.get("native"):
            if project:
                native_dir = os.path.join(project, "app", "src", "main", "cpp")
            else:
                native_dir = os.path.dirname(final_output) or "."
            
            os.makedirs(native_dir, exist_ok=True)
            jni_emitter = JNIEmitter(package_name=package_name)
            jni_code = jni_emitter.emit(module)
            jni_output = os.path.join(native_dir, "jni_bridge.cpp")
            with open(jni_output, "w") as f:
                f.write(jni_code)
            console.print(f"[bold green]JNI bridge updated at {jni_output}[/bold green]")
            
        console.print(f"[bold green]Success![/bold green] Output written to {final_output}")
        
    except CompileError as e:
        console.print(f"[bold red]Compilation Error:[/bold red] {e.message}")
        if e.location:
            loc = e.location
            lines = source.split("\n")
            start = max(0, loc.line - 3)
            end = min(len(lines), loc.line + 2)
            for i in range(start, end):
                marker = ">" if i == loc.line - 1 else " "
                console.print(f"  {marker} {i+1:4d} | {lines[i]}")
                if i == loc.line - 1:
                    console.print(f"       {' ' * loc.col}^")
        if e.hint:
            console.print(f"[yellow]Hint:[/yellow] {e.hint}")
        sys.exit(1)
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

@main.command(name="generate-bindings")
@click.option("--project", "-p", help="Project directory")
@click.option("--sdk", "--sdk-path", "sdk_path", help="Android SDK path (defaults to ANDROID_HOME)")
@click.option("--platform", help="Android platform (e.g. 34 or android-34)")
@click.option("--output", "-o", help="Output directory (default: <project>/.laith/bindings)")
@click.option("--packages", "--package", "packages", multiple=True, help="Android package filter (repeatable or comma-separated)")
@click.option("--classes", "--class", "classes", multiple=True, help="Class name filter (repeatable or comma-separated)")
def generate_bindings_cmd(project: str, sdk_path: str, platform: str, output: str, packages, classes):
    """Generate typed laith.android.* stubs from the Android SDK."""
    from laith.compiler.bindings import generate_bindings
    from pathlib import Path

    config, found_project = ConfigManager.find_and_load(project or ".")
    target_project = project or found_project
    if platform is None and found_project:
        platform = f"android-{config.sdk.compile}"
    output_dir = output or os.path.join(target_project or os.getcwd(), ".laith", "bindings")

    package_list = []
    for item in packages:
        package_list.extend(p.strip() for p in item.split(",") if p.strip())
    class_list = []
    for item in classes:
        class_list.extend(c.strip() for c in item.split(",") if c.strip())

    try:
        result = generate_bindings(
            output_dir=output_dir,
            sdk_path=sdk_path,
            platform=platform,
            packages=package_list or None,
            classes=class_list or None,
        )
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        sys.exit(1)

    console.print(f"[bold green]Generated typed bindings[/bold green] for [cyan]{result.class_count}[/cyan] classes")
    console.print(f"Platform jar: [dim]{result.jar_path}[/dim]")
    console.print(f"Output: [bold cyan]{Path(result.output_dir).resolve()}[/bold cyan]")
    if result.packages:
        shown = ", ".join(result.packages[:8])
        more = f" (+{len(result.packages) - 8} more)" if len(result.packages) > 8 else ""
        console.print(f"Packages: {shown}{more}")
    console.print("Import with: [cyan]from laith.android.content import Intent[/cyan]")
    console.print(f"Add [cyan]{Path(result.output_dir).resolve()}[/cyan] to your IDE/PYTHONPATH for autocomplete.")


@main.command()
@click.option("--project", "-p", help="Project directory to check")
def doctor(project: str):
    """Check environment for Laith development."""
    from laith.cli.doctor import run_doctor
    run_doctor(project or ".")

if __name__ == "__main__":
    main()
