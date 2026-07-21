#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import subprocess
import shutil

def run_command(cmd, cwd=None, ignore_errors=False):
    print(f"==> Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=cwd)
    if res.returncode != 0 and not ignore_errors:
        print(f"Error executing command: {' '.join(cmd)}", file=sys.stderr)
        sys.exit(res.returncode)

def main(**kwargs):
    # Workspace root (where repo executes this hook from, i.e., ave/ root)
    workspace_dir = kwargs.get("repo_topdir", os.getcwd())
    
    print(f"Starting post-sync setup in {workspace_dir}...")

    # 1. CIPD package extraction
    ensure_file = os.path.join(workspace_dir, ".repo", "manifests", "cipd_manifest.ensure")
    cipd_bin = shutil.which("cipd")
    if not cipd_bin:
        # Check standard depot_tools location
        home_depot_tools = os.path.expanduser("~/.dotfiles/tools/depot_tools/cipd")
        if os.path.exists(home_depot_tools):
            cipd_bin = home_depot_tools
        elif os.path.exists("third_party/depot_tools/cipd"):
            cipd_bin = os.path.abspath("third_party/depot_tools/cipd")

    if cipd_bin and os.path.exists(ensure_file):
        print(f"Using CIPD binary: {cipd_bin}")
        run_command([cipd_bin, "ensure", "-ensure-file", ensure_file, "-root", workspace_dir])
    else:
        print(f"Warning: CIPD binary or ensure file ({ensure_file}) not found. Skipping CIPD packages.", file=sys.stderr)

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

    # 4. Install Linux sysroot if on Linux
    if sys.platform.startswith("linux"):
        sysroot_script = os.path.join(workspace_dir, "build", "linux", "sysroot_scripts", "install-sysroot.py")
        if os.path.exists(sysroot_script):
            run_command([sys.executable, sysroot_script, "--arch=amd64"])

    # 5. Generate build/config/gclient_args.gni for Chromium build system compatibility
    gclient_args_path = os.path.join(workspace_dir, "build", "config", "gclient_args.gni")
    if not os.path.exists(gclient_args_path):
        os.makedirs(os.path.dirname(gclient_args_path), exist_ok=True)
        with open(gclient_args_path, "w", encoding="utf-8") as f:
            f.write("# Generated for repo build compatibility\ngenerate_location_tags = true\n")
        print(f"Generated {gclient_args_path}")

    # 6. Generate dummy .gclient and .gclient_entries to satisfy depot_tools wrapper scripts (like ninja, gn)
    gclient_path = os.path.join(workspace_dir, ".gclient")
    with open(gclient_path, "w", encoding="utf-8") as f:
        f.write('solutions = [{"name": "avp", "url": "https://github.com/yoofa/avp.git", "deps_file": "DEPS", "managed": False}]\n')
    
    # Collect dynamic entries from repo list and cipd manifest
    entries_dict = {
        ".": "https://github.com/yoofa/avp.git",
        "out": "https://github.com/yoofa/avp.git"
    }

    # A. Add Git project paths from 'repo list'
    try:
        res = subprocess.run(["repo", "list"], capture_output=True, text=True)
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if " : " in line:
                    path = line.split(" : ")[0].strip()
                    if path:
                        entries_dict[path] = "https://github.com/yoofa/" + path
    except Exception as e:
        print(f"Warning: Failed to run repo list: {e}", file=sys.stderr)

    # B. Add CIPD subdirectories from cipd_manifest.ensure
    if os.path.exists(ensure_file):
        try:
            with open(ensure_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("@Subdir "):
                        subdir = line.split("@Subdir ")[1].strip()
                        if subdir:
                            entries_dict[subdir] = "cipd_package"
        except Exception as e:
            print(f"Warning: Failed to parse cipd_manifest.ensure: {e}", file=sys.stderr)

    # Write dynamically generated entries to .gclient_entries
    gclient_entries_path = os.path.join(workspace_dir, ".gclient_entries")
    with open(gclient_entries_path, "w", encoding="utf-8") as f:
        f.write("entries = {\n")
        for k, v in sorted(entries_dict.items()):
            f.write(f"  {repr(k)}: {repr(v)},\n")
        f.write("}\n")
    print(f"Dynamically generated .gclient_entries with {len(entries_dict)} entries.")

    print("✅ Post-sync hooks completed successfully!")

if __name__ == "__main__":
    main()
