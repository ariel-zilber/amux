# Session name limit not indicated to the user

## Status
Open.

## Problem
The new-session form enforces a 20-character name limit (`_NAME_MAX = 20` in `input.py:27`) but the visible name field is 22 characters wide (`_NAME_FIELD_INNER = 22`). A user typing a name sees it render inside a 22-char bracket but the 21st and 22nd characters can never be entered. No counter or indicator tells the user the limit exists or how many characters remain.

## Expected Behavior
- The visible field width matches the enforced limit (both should be 20), OR
- A character counter such as `14/20` appears next to the name field while typing.

## Notes
- `_NAME_MAX = 20` and `_NAME_FIELD_INNER = 22` are both defined in `input.py` lines 27–28.
- The validation message "NAME REQUIRED" and "ALREADY EXISTS" appear but no "NAME TOO LONG" is possible because truncation is silent.
- tmux itself enforces its own session name length limit; keeping `_NAME_MAX` conservative is correct, just needs surfacing.
