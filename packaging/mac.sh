#!/bin/sh
ROOT="$(cd "$(dirname "$0")/../Resources" && pwd -P)" || exit 1
exec /usr/bin/open -a Terminal "$ROOT/Voiceland.command"
