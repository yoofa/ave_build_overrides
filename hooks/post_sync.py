#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import subprocess
import shutil
import ast


def run_command(cmd, cwd=None, ignore_errors=False):
    print(f"==> Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=cwd)
    if res.returncode != 0 and not ignore_errors:
        print(f"Error executing command: {' '.join(cmd)}", file=sys.stderr)
        sys.exit(res.returncode)


def ensure_out_gclient_entry(workspace_dir):
    """Make depot_tools wrappers recognize an out/ directory below a url=None root."""
    entries_path = os.path.join(workspace_dir, ".gclient_entries")
    if not os.path.exists(entries_path):
        return
    try:
        with open(entries_path, encoding="utf-8") as input_file:
            statements = ast.parse(
                input_file.read(), filename=entries_path
            ).body
        assignment = next(
            statement for statement in statements
            if isinstance(statement, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "entries"
                    for target in statement.targets)
        )
        entries = ast.literal_eval(assignment.value)
        if entries.get("out") is None and "out" in entries:
            return
        entries["out"] = None
        with open(entries_path, "w", encoding="utf-8") as output_file:
            output_file.write("entries = {\n")
            for path, url in sorted(entries.items()):
                output_file.write(f"  {path!r}: {url!r},\n")
            output_file.write("}\n")
    except (OSError, StopIteration, SyntaxError, ValueError) as error:
        print(f"Warning: failed to update {entries_path}: {error}", file=sys.stderr)


def main(**kwargs):
    # Workspace root (where repo executes this hook from, i.e., ave/ root)
    workspace_dir = kwargs.get("repo_topdir", os.getcwd())

    print(f"Starting post-sync setup in {workspace_dir}...")

    # 1. Install Chromium/WebRTC-pinned non-Git dependencies through gclient.
    # Git dependencies remain exclusively managed by repo.
    manifest_dir = os.path.join(workspace_dir, ".repo", "manifests")
    generated_deps = os.path.join(manifest_dir, "tools", "chromium_webrtc.DEPS")
    workspace_deps = os.path.join(workspace_dir, "DEPS")
    gclient_path = shutil.which("gclient")
    if not gclient_path:
        home_gclient = os.path.expanduser("~/.dotfiles/tools/depot_tools/gclient")
        if os.path.exists(home_gclient):
            gclient_path = home_gclient
        else:
            depot_tools_gclient = os.path.join(
                workspace_dir, "third_party", "depot_tools", "gclient"
            )
            if os.path.exists(depot_tools_gclient):
                gclient_path = depot_tools_gclient

    gclient_config = os.path.join(workspace_dir, ".gclient")
    if os.path.exists(generated_deps) and gclient_path:
        shutil.copyfile(generated_deps, workspace_deps)
        with open(gclient_config, "w", encoding="utf-8") as output_file:
            output_file.write(
                'solutions = [{"name": ".", '
                '"url": None, '
                '"deps_file": "DEPS", "managed": False}]\n'
                'target_os = ["android", "linux"]\n'
            )
        run_command([gclient_path, "sync"], cwd=workspace_dir)
        ensure_out_gclient_entry(workspace_dir)
    else:
        print(
            "Warning: generated DEPS file or gclient not found. "
            "Skipping Chromium/WebRTC non-Git dependencies.",
            file=sys.stderr,
        )

    # 2. Update Clang toolchain
    clang_update = os.path.join(workspace_dir, "tools", "clang", "scripts", "update.py")
    if os.path.exists(clang_update):
        run_command([sys.executable, clang_update])
    else:
        print("Warning: tools/clang/scripts/update.py not found.", file=sys.stderr)

    # 3. Generate LASTCHANGE version file
    lastchange_script = os.path.join(workspace_dir, "build", "util", "lastchange.py")
    lastchange_out = os.path.join(workspace_dir, "build", "util", "LASTCHANGE")
    if os.path.exists(lastchange_script):
        run_command([sys.executable, lastchange_script, "-o", lastchange_out])

    # 4. gclient sync runs DEPS hooks and generates GN arguments and entries.
    gclient_args_path = os.path.join(
        workspace_dir, "build", "config", "gclient_args.gni"
    )
    if os.path.exists(gclient_args_path):
        print(f"Using gclient-generated GN arguments: {gclient_args_path}")
    else:
        print(
            f"Warning: gclient did not generate {gclient_args_path}.", file=sys.stderr
        )

    print("✅ Post-sync hooks completed successfully!")


if __name__ == "__main__":
    main()
