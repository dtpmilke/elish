#!/usr/bin/env bash
# Qwen Code status line - mirrors the Git Bash default PS1
# from /etc/profile.d/git-prompt.sh:
#   green user@host, purple $MSYSTEM, yellow \w, cyan git branch
# (window-title escape, newlines, and trailing "$ " are omitted)

input=$(cat)

# Parse JSON with node (jq is not installed on this system)
cwd=$(printf '%s' "$input" | node -e '
try {
  const j = JSON.parse(require("fs").readFileSync(0, "utf8"));
  process.stdout.write((j.workspace && j.workspace.current_dir) || j.cwd || "");
} catch (e) {}
' 2>/dev/null)
[ -z "$cwd" ] && cwd=$(pwd)

# Display path in POSIX form like \w does in Git Bash (e.g. /c/elish-pc)
disp="$cwd"
if command -v cygpath >/dev/null 2>&1; then
  disp=$(cygpath -u "$cwd" 2>/dev/null) || disp="$cwd"
fi
# ~ abbreviation for home, like \w
case "$disp" in
  "$HOME") disp="~" ;;
  "$HOME"/*) disp="~${disp#"$HOME"}" ;;
esac

user=$(whoami)
host=$(hostname)
host=${host%%.*}
msystem=${MSYSTEM:-MINGW64}

# Cyan git branch, like __git_ps1 -> " (branch)"; skip optional locks
branch=$(git --no-optional-locks -C "$cwd" symbolic-ref --quiet --short HEAD 2>/dev/null)
if [ -z "$branch" ]; then
  sha=$(git --no-optional-locks -C "$cwd" rev-parse --short HEAD 2>/dev/null)
  [ -n "$sha" ] && branch="$sha"
fi
gitpart=""
[ -n "$branch" ] && gitpart=$(printf ' \033[36m(%s)' "$branch")

printf '\033[32m%s@%s \033[35m%s \033[33m%s%s\033[0m' \
  "$user" "$host" "$msystem" "$disp" "$gitpart"
