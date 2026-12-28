#!/usr/bin/env bash
# Monta build/pacote: dependências compiladas para Lambda ARM (arm64, Python 3.12) + app/.
# O Terraform compacta essa pasta (infra/lambdas.tf). O boto3 já vem no runtime da AWS.
set -euo pipefail
cd "$(dirname "$0")/.."

rm -rf build
mkdir -p build/pacote
python -m pip install -r requirements.txt --target build/pacote --quiet \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.12 --only-binary=:all:
cp -r app build/pacote/
find build/pacote -name '__pycache__' -type d -prune -exec rm -rf {} +
echo "pacote pronto em build/pacote ($(du -sh build/pacote | cut -f1))"
