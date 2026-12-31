#!/usr/bin/env bash
# Install the documentation tools for the languages in $LANGUAGES_FOUND (a JSON array) on an Ubuntu runner.
# Python packages go to $VENV and npm packages to $NODE_TOOLS.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)

needs() { for language in "$@"; do [[ $LANGUAGES_FOUND == *"\"$language\""* ]] && return 0; done; return 1; }

python -m venv "$VENV"
"$VENV/bin/pip" install -q -r "$here/requirements.txt"

if needs python c cpp; then
  packages=(latexmk texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended)
  if needs python; then packages+=(texlive-xetex fonts-freefont-otf); fi
  if needs c cpp; then packages+=(doxygen texlive-font-utils ghostscript); fi
  sudo apt-get update -qq
  sudo apt-get install -y -qq --no-install-recommends "${packages[@]}" > /dev/null
fi

if needs c cpp javascript; then
  mkdir -p "$NODE_TOOLS"
  cp "$here/package.json" "$here/package-lock.json" "$NODE_TOOLS/"
  npm ci --prefix "$NODE_TOOLS" --no-audit --no-fund --ignore-scripts
fi

if needs csharp; then
  dotnet tool install --global docfx --version 2.82.0
  echo "$HOME/.dotnet/tools" >> "$GITHUB_PATH"
fi
