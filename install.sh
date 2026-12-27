#!/bin/sh
# Install UltimateHarness with uv, which also provides the Python it runs on.
#
#   curl -LsSf https://raw.githubusercontent.com/himanchalkaushale/UltimateHarness/main/install.sh | sh
#
# UltimateHarness is built from its source on GitHub. Run it again to upgrade.
set -eu

spec="git+https://github.com/himanchalkaushale/UltimateHarness"
caller_path="$PATH"     # the PATH of the shell that ran this, which is where `ultimateharness` is typed next

if ! command -v uv >/dev/null 2>&1; then
    echo "Installing uv (https://docs.astral.sh/uv/), which manages UltimateHarness's Python environment..."
    if command -v curl >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    elif command -v wget >/dev/null 2>&1; then
        wget -qO- https://astral.sh/uv/install.sh | sh
    else
        echo "error: neither curl nor wget is available to download uv" >&2
        exit 1
    fi
    PATH="${XDG_BIN_HOME:-$HOME/.local/bin}:$HOME/.cargo/bin:$PATH"
    export PATH
fi

uv tool install --upgrade --python 3.12 "$spec"     # warns, with the fix, if the command directory is not on PATH

bin_dir="$(uv tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
echo
echo "UltimateHarness is installed. Next:"
case ":$caller_path:" in
    *":$bin_dir:"*) ;;
    *)
        # uv's own installer adds the directory to the shell's startup files, which only new shells read
        if [ -f "$bin_dir/env" ]; then
            echo "  . \"$bin_dir/env\"     # or open a new terminal: $bin_dir is not on this shell's PATH yet"
        else
            echo "  uv tool update-shell   # then open a new terminal: $bin_dir is not on PATH yet"
        fi ;;
esac
echo "  ultimate                   # start the web interface and print its address"
echo "  ultimateharness login      # save an API key: ultimateharness login openai | anthropic"
