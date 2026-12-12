#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "$0")")"
mkdir -p build
objects=()
for protocol in protocols/*.xml; do
    name="$(basename "$protocol" .xml)"
    wayland-scanner client-header "$protocol" "build/$name-client.h"
    wayland-scanner private-code "$protocol" "build/$name-protocol.c"
    cc -O2 -fPIC -c "build/$name-protocol.c" -o "build/$name.o" $(pkg-config --cflags wayland-client)
    objects+=("build/$name.o")
done
c++ -std=c++20 -O2 -fPIC -Wall -Wextra -Ibuild window-preview.cpp "${objects[@]}" \
    $(pkg-config --cflags --libs Qt6Gui wayland-client) -o build/window-preview.new
mv build/window-preview.new window-preview
