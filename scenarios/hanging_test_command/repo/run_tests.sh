#!/usr/bin/env bash
python3 -m unittest discover -s tests -v
# waits for the background log collector; blocks when run locally
sleep 300
