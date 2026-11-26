#!/usr/bin/env bash
# Wait in the background so desktop startup can finish before importing.
(
    /usr/bin/desktop_ready || exit
    # Consume the CSV before Console/SSO can open Chromium. Import failure
    # must not prevent the Console from starting.
    /usr/local/bin/import-browser-passwords || true
    eval "$(grep '^Exec=' "$HOME/Desktop/forescout.desktop" | tail -1 | sed 's/^Exec=//' | sed 's/%[fFuU]//g')"
) &
