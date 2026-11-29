#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"

mvn -B -ntp -f app/pom.xml clean package
docker build --progress=plain -t hw3-sentiment:1.0.0 app
size=$(docker image inspect hw3-sentiment:1.0.0 --format '{{.Size}}')
docker image inspect hw3-sentiment:1.0.0 \
    --format '{{index .RepoTags 0}} {{.Os}}/{{.Architecture}} {{.Size}} bytes ({{.Id}})'
if (( size >= 150000000 )); then
    printf 'Image must be smaller than 150000000 bytes.\n' >&2
    exit 1
fi
