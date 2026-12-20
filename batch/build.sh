#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p bin
g++ -O2 -std=c++20 src/engine.cpp -o bin/engine
echo built
