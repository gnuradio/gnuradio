#!/usr/bin/env bash
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Run clang-tidy on the C/C++ source files that changed compared to a base
# revision and print the results as GitHub Actions warning annotations.
# Only files that are part of the build (listed in compile_commands.json) are
# checked. The script only warns: it exits with 0 even if clang-tidy finds
# something.
#
# usage: clang-tidy-changed.bash <build dir> <base revision>
# example: clang-tidy-changed.bash /build origin/main

set -u -o pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: $0 <build dir> <base revision>" >&2
    exit 2
fi

build_dir=$(realpath "$1")
base=$2
compile_db="${build_dir}/compile_commands.json"

if [[ ! -f "${compile_db}" ]]; then
    echo "::warning::No ${compile_db}, skipping clang-tidy"
    exit 0
fi
if ! command -v clang-tidy > /dev/null; then
    echo "::warning::clang-tidy is not installed, skipping"
    exit 0
fi

src_dir=$(git rev-parse --show-toplevel)
cd "${src_dir}" || exit 2
tmp=$(mktemp -d)
trap 'rm -rf "${tmp}"' EXIT

# Source files compiled in this build
jq -r '.[].file' "${compile_db}" | sort -u > "${tmp}/compiled"

# Source files added, copied, modified or renamed compared to the base
git diff --name-only --diff-filter=ACMR "${base}...HEAD" -- '*.c' '*.cc' '*.cpp' \
    | sed "s;^;${src_dir}/;" | sort -u > "${tmp}/changed"

# Files that are in both lists
comm -12 "${tmp}/compiled" "${tmp}/changed" > "${tmp}/files"

if [[ ! -s "${tmp}/files" ]]; then
    echo "No changed C/C++ source files in this build, nothing to check"
    exit 0
fi

echo "::group::Running clang-tidy on $(wc -l < "${tmp}/files") changed file(s)"
sed "s;^${src_dir}/;;" "${tmp}/files"
echo "::endgroup::"

nwarnings=0
while IFS= read -r file; do
    rel=${file#"${src_dir}"/}
    # --header-filter='^$' matches no header, so only warnings in the changed
    # file itself are shown, not the ones in every header it includes
    clang-tidy -p "${build_dir}" --quiet --header-filter='^$' "${file}" \
        > "${tmp}/out" 2> /dev/null

    # clang-tidy lines look like: /src/dir/file.cc:12:5: warning: text [check-name]
    while IFS=$'\t' read -r line col msg; do
        # GitHub needs % in annotation messages written as %25
        msg=${msg//%/%25}
        printf '::warning file=%s,line=%s,col=%s::%s\n' "${rel}" "${line}" "${col}" "${msg}"
        nwarnings=$((nwarnings + 1))
    done < <(sed -n -E "s;^${file}:([0-9]+):([0-9]+): (warning|error): (.*)$;\1\t\2\t\4;p" \
        "${tmp}/out")
done < "${tmp}/files"

if [[ ${nwarnings} -gt 0 ]]; then
    echo "clang-tidy found ${nwarnings} warning(s) in the changed files"
else
    echo "clang-tidy found no warnings in the changed files"
fi
exit 0
