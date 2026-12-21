#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
mkdir -p bin
g++ -O3 -march=native -std=c++17 src/triwalk.cpp -o bin/triwalk &
g++ -O3 -march=native -std=c++17 src/opt.cpp -o bin/opt3 &
(cd third_party/wangjakie && g++ -O3 -std=c++17 anneal.cpp -o anneal && g++ -O3 -std=c++17 anneal_seeded.cpp -o anneal_seeded && g++ -O3 -std=c++17 incremental_seeded.cpp -o incremental_seeded) &
(cd third_party/rosswade && g++ -O3 -std=c++17 -pthread sa.cpp -o sa_engine) &
wait
echo built
