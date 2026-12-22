#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 -B setup_pet.py
rc=$?
printf 'Press Return to close. '
read -r line
exit "$rc"
