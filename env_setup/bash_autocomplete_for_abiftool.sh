# Bash completion for abiftool.py.
# Source env_setup/bash_autocomplete_for_abiftool.sh to enable it.

_abiftool_autocomplete() {
    local candidates
    COMPREPLY=()
    candidates=$(command "$1" --complete "$COMP_CWORD" "$2" "${COMP_WORDS[@]}" 2>/dev/null) || return 0
    if [[ $candidates == :files ]]; then
        compopt -o default
    elif [[ -n $candidates ]]; then
        mapfile -t COMPREPLY <<< "$candidates"
    fi
}

complete -F _abiftool_autocomplete abiftool.py
