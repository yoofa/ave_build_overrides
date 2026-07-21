# AVE Build Overrides

This repository contains build configuration overrides and top-level workspace GN files for the `ave` project.
It provides:
- `.gn`: Workspace root GN dotfile (symlinked to workspace root `.gn`)
- `BUILD.gn`: Workspace top-level BUILD.gn (symlinked to workspace root `BUILD.gn`)
- `project.gni`: Global workspace configuration args (symlinked to workspace root `project.gni`)
- `build.gni`: Build overrides for Chromium toolchain integration
- `gtest.gni`: Test configuration overrides
