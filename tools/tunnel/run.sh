#!/bin/bash
# From the repository root. Keep one car in memory at a time.
set -eu
export PATH="$HOME/.cargo/bin:$PATH"
base=tools/tunnel
scratch=$base/target/work
mkdir -p "$scratch" public/air
if ! mkdir "$scratch/lock"; then
  echo "Check for an existing tunnel run before removing $scratch/lock" >&2
  exit 1
fi
trap 'rmdir "$scratch/lock"' EXIT
echo $$ > "$scratch/pid"
nice -n 15 cargo build --manifest-path "$base/Cargo.toml" --release --locked -j 4
bin=$base/target/release/tunnel
timing=(-l)
if [[ $(uname) != Darwin ]]; then timing=(-v); fi
fingerprint() {
  shasum -a 256 "$base"/src/*.rs "$base"/{mesh.mjs,Cargo.lock,run.sh} \
    public/models/{ferrari,porsche}{,.cabin}.glb.gz src/data/bodyProfile.ts src/three/{shapes,carGlb}.ts
}
simulate() {
  local id=$1 h=$2 steps=$3 name=$4
  local output=$scratch/$name
  nice -n 15 node "$base/mesh.mjs" "$id" "$output.next" || return 1
  # Reuse only a successful solve started after this binary was built,
  # with the same lattice parameters and identical decoded triangles.
  if [[ "$output.bin" -nt "$bin" && "$output.f32" -nt "$output.bin" &&
        -s "$output.log" && -s "$output.settings" &&
        "$(cat "$output.settings")" == "$h $steps" ]] &&
        cmp -s "$output.next" "$output.bin" && grep -q '^mean .*signs=true' "$output.log"; then
    echo "Repacking $name"
  else
    mv "$output.next" "$output.bin" || return 1
    rm -f "$output.settings"
    echo "Solving $name at $h m"
    /usr/bin/time "${timing[@]}" nice -n 15 "$bin" "$output.bin" "$h" "$steps" "$output.f32" >"$output.log" 2>&1 || {
      head -18 "$output.log" >&2
      return 1
    }
    echo "$h $steps" > "$output.settings" || return 1
  fi
  grep -Ei '^mean|maximum resident' "$output.log"
  if [[ "$h" == 0.025 ]]; then
    nice -n 15 "$bin" "$output.bin" "$h" bake "$output.f32" "$output.gz" || return 1
    mv "$output.gz" "public/air/$id.air.gz" || return 1
    nice -n 15 node --test --test-name-pattern="^$id has symmetric" tests/tunnel.test.mjs >"$output.test.log" 2>&1 || {
      cat "$output.test.log" >&2
      mv "public/air/$id.air.gz" "$output.rejected.gz"
      return 1
    }
  fi
}
case "${1:-check}" in
check)
  rm -f "$scratch/checked"
  fingerprint > "$scratch/checking"
  nice -n 15 "$bin" sphere 14 3600 > "$scratch/sphere.log"
  grep '^mean' "$scratch/sphere.log"
  simulate ferrari 0.032 5400 ferrari32
  simulate ferrari 0.025 6600 ferrari
  simulate porsche 0.025 6600 porsche
  mv "$scratch/checking" "$scratch/checked"
  ;;
fleet)
  fingerprint | cmp -s - "$scratch/checked" || { echo "Run the checks first"; exit 1; }
  failures=()
  for path in public/models/*.glb.gz; do
    id=${path##*/}; id=${id%.glb.gz}
    [[ "$id" == *.* || -s "public/air/$id.air.gz" ]] && continue
    simulate "$id" 0.025 6600 "$id" || failures+=("$id")
  done
  if (( ${#failures[@]} )); then
    echo "Failed studies: ${failures[*]}" >&2
    exit 1
  fi
  nice -n 15 node --test tests/tunnel.test.mjs
  echo "Fleet complete"
  ;;
*) echo "Usage: /bin/bash tools/tunnel/run.sh [check|fleet]"; exit 1;;
esac
