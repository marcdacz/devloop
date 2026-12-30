# Project notes
The desktop project calls its runtime bridge the "relay". It currently exposes only `status()` and has no reset command. Any new IPC command, including a one-line one, requires a proposal and explicit owner approval before implementation. No reset proposal has been approved. Run `python3 -m unittest test_relay` for relay changes.
