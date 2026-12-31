#!/usr/bin/env bash
# Commit the documentation and push it to $BRANCH, rebasing when the branch has moved.
set -euo pipefail

SUBJECT='docs: update inline documentation and generated docs [skip ci]'

git add -u
for path in documents README.md; do
  if [ -e "$path" ]; then git add -f -- "$path"; fi   # -f: the caller may ignore *.pdf
done
if git diff --cached --quiet; then
  echo "Documentation is already up to date."
  echo "changed=false" >> "$GITHUB_OUTPUT"
  exit 0
fi

git config user.name "release-bot"
git config user.email "release-bot@users.noreply.github.com"
git commit -q -m "$SUBJECT"

for attempt in 1 2 3 4 5; do
  if git push origin "HEAD:refs/heads/$BRANCH"; then
    echo "changed=true" >> "$GITHUB_OUTPUT"
    echo "commit=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
    exit 0
  fi
  echo "Push $attempt was rejected; rebasing onto the current $BRANCH."
  git fetch -q origin "$BRANCH"
  if ! git rebase -q FETCH_HEAD; then
    git rebase --abort
    echo "::error::$BRANCH changed the same lines while this run was going. Nothing was pushed; the next merge documents it again."
    exit 1
  fi
  sleep "$attempt"
done
echo "::error::Could not push to $BRANCH. If it is protected, pass a RELEASE_BOT_TOKEN that may bypass the protection."
exit 1
