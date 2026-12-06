#!/usr/bin/env bash
# Development and maintenance tasks for this project.
#
# Usage:
#   ./dev.sh test              run all tests
#   ./dev.sh test -v           any extra options are passed on to pytest
#   ./dev.sh gimp-install      install the GIMP 3 plug-in (copy to GIMP's plug-ins folder)
#   ./dev.sh gimp-package      make a zip of the plug-in for other computers (dist/)
#   ./dev.sh help              show this help

# Stop on the first error.
set -e

# Always work from the project directory, wherever the script is called from.
cd "$(dirname "$0")"

VENV_PYTHON=".venv/bin/python"

PLUGIN_NAME="id-photo-print-sheet"

show_help() {
    echo "Usage: ./dev.sh <command> [options]"
    echo
    echo "Commands:"
    echo "  test [pytest options]   run the tests, e.g. ./dev.sh test -v"
    echo "  gimp-install            copy the GIMP 3 plug-in to GIMP's plug-ins folder"
    echo "                          (override the folder with GIMP_PLUGIN_DIR=...)"
    echo "  gimp-package            make dist/$PLUGIN_NAME-gimp-<version>.zip to install"
    echo "                          on Windows, macOS or Linux (see the plug-in's README)"
    echo "  help                    show this help"
}

check_venv() {
    if [ ! -x "$VENV_PYTHON" ]; then
        echo "Error: no virtual environment in .venv/ - see Installation in README.md" >&2
        exit 1
    fi
}

# Copy everything the plug-in needs into one folder (given as the first argument).
# The same folder is used to install here and to make the zip for other computers.
copy_plugin() {
    local target="$1"
    # Start from an empty folder, so files deleted in the project disappear too.
    rm -rf "$target"
    mkdir -p "$target/core" "$target/templates" "$target/models" "$target/images"
    cp "gimp-plugin/$PLUGIN_NAME/"*.py "gimp-plugin/$PLUGIN_NAME/README.md" LICENSE "$target/"
    # The screenshot shown in the plug-in's README.md.
    cp "gimp-plugin/$PLUGIN_NAME/images/"*.jpg "$target/images/"
    cp core/*.py "$target/core/"
    # Head outline templates (only the .json files the plug-in reads).
    cp templates/*.json "$target/templates/"
    # Face and eye detection data (OpenCV cascades, with their license inside).
    cp models/*.xml models/README.md "$target/models/"
    # GIMP on Linux and macOS only runs plug-ins that are executable.
    chmod +x "$target/$PLUGIN_NAME.py"
}

# The first argument is the command; "shift" removes it, so "$@" holds the rest.
command="${1:-help}"
shift || true

case "$command" in
    test)
        check_venv
        # date +%s%N = current time in nanoseconds; we measure the whole run,
        # including starting Python (pytest's own time leaves that out).
        start=$(date +%s%N)
        # "|| status=$?" keeps the script going when tests fail (despite set -e),
        # so the time is printed either way, and remembers pytest's exit code.
        status=0
        "$VENV_PYTHON" -m pytest "$@" || status=$?
        end=$(date +%s%N)
        elapsed_ms=$(( (end - start) / 1000000 ))
        echo "Total time: ${elapsed_ms} ms"
        exit "$status"
        ;;
    gimp-install)
        # The plug-in is COPIED, not linked: GIMP from snap/flatpak cannot read
        # files outside the home directory (this project lives in /data_local).
        # Default: the newest ~/.config/GIMP/3.x folder ("sort -V" sorts versions).
        if [ -z "$GIMP_PLUGIN_DIR" ]; then
            gimp_config=$(ls -d "$HOME"/.config/GIMP/3.* 2>/dev/null | sort -V | tail -n 1)
            if [ -z "$gimp_config" ]; then
                echo "Error: no ~/.config/GIMP/3.x folder - start GIMP 3 once first," >&2
                echo "or give the folder: GIMP_PLUGIN_DIR=/path/to/plug-ins ./dev.sh gimp-install" >&2
                exit 1
            fi
            GIMP_PLUGIN_DIR="$gimp_config/plug-ins"
        fi
        target="$GIMP_PLUGIN_DIR/$PLUGIN_NAME"
        copy_plugin "$target"
        echo "Installed to: $target"
        echo "Restart GIMP if it was running. Menu: Filters > Documents > Print Sheet..."
        echo "(Polish GIMP: Filtry > Dokumenty > Arkusz do druku...)"
        ;;
    gimp-package)
        # The version is the VERSION = "..." line in the plug-in file.
        version=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "gimp-plugin/$PLUGIN_NAME/$PLUGIN_NAME.py")
        if [ -z "$version" ]; then
            echo "Error: no VERSION = \"...\" line in the plug-in file" >&2
            exit 1
        fi
        zip_file="dist/$PLUGIN_NAME-gimp-$version.zip"
        # Build the folder in a temporary place: the zip holds the folder itself,
        # ready to be put into GIMP's plug-ins folder.
        build=$(mktemp -d)
        copy_plugin "$build/$PLUGIN_NAME"
        mkdir -p dist
        rm -f "$zip_file"
        # zip keeps the "executable" mark (needed on Linux and macOS);
        # -r = with subfolders, -q = quiet. $OLDPWD = the project folder (before cd).
        (cd "$build" && zip -r -q "$OLDPWD/$zip_file" "$PLUGIN_NAME")
        rm -rf "$build"
        echo "Created: $zip_file"
        echo "Install: unzip it into GIMP's plug-ins folder (see the plug-in's README.md)."
        ;;
    help|-h|--help)
        show_help
        ;;
    *)
        echo "Unknown command: $command" >&2
        echo >&2
        show_help >&2
        exit 1
        ;;
esac
