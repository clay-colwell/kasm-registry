#!/usr/bin/env bash
(
    /usr/bin/desktop_ready || exit
    # Root hook stages the CSV, restricts the template, and runs the importer.
    # Avoid holding Console startup forever if an administrator overrides it.
    for ((attempt=0; attempt<90; attempt++)); do
        [[ -f /run/forescout-startup-complete ]] && break
        sleep 1
    done
    if [[ ! -f /run/forescout-startup-complete ]]; then
        echo 'Forescout startup hook did not complete; check the root hook configuration.' >&2
    fi
    eval "$(grep '^Exec=' "$HOME/Desktop/forescout.desktop" | tail -1 | sed 's/^Exec=//' | sed 's/%[fFuU]//g')"
) &
