#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p bin
g++ -O2 -std=c++17 src/engine.cpp -o bin/engine_walk
g++ -O2 -std=c++17 src/engine_tri.cpp -o bin/engine_tri
echo built
