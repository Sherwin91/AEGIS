# Recovery

1. Stop the affected loopback instance. Record its version, profile and generic error status. Exclude cookies and message contents.
2. Use a trusted copy of scripts/release.py and an independently distributed public key to verify the candidate before executing it. On mismatch, preserve the suspect directory and stage a fresh copy into another directory.
3. Reinstall pinned dependencies or rebuild with scripts/clean-build. Validate policy with .venv/bin/python -m scripts.owner diagnostics. Restore the previously approved configuration if validation fails.
4. Restore the private profile directory from an authorized offline backup only when retained synthetic reports are required. Back up a stopped instance, including SQLite sidecar files if present. Restrict permissions on both media and restored directory. Restoring report ownership requires the original signing key and the original unexpired browser identity.
5. Restart, grant fresh consent in a new session, replay Outgoing disclosure, and confirm warning, held reply and export. Verify a second browser sees only its own sessions.

In-memory turns cannot be recovered after restart. Clock changes affect timed cookies. Replacing the signing key revokes identities and can orphan metadata. No automatic migration grants access to legacy unowned data. The application never deletes files during integrity verification. The documented backup procedure has not been validated against a damaged or partially written filesystem.

On 2026-12-19 a stopped synthetic profile was copied to a fresh private state directory and reopened in a fresh process. The restored cookie and signing key retrieved the original retained report. A separate browser identity saw no reports, and the prior in-memory session was absent.

The local 0.3.0 baseline is bc79f09, with a separately verified recovery bundle in .artifacts/aegis-0.3.0. The 0.2.0 bundle remains at its original location. To inspect a prior version without changing the active working tree, use git worktree add --detach /new/inspection/path bc79f09. The 0.4 tests verify that a temporary incident-storage outage can be repaired and retried without losing the active session.

For 0.6, semantic provider state and Olostep pending guidance are outside report recovery. Cancelled or stale semantic tasks are discarded on disconnect, pause, withdrawal or session deletion. Reopening a process loses semantic state and sessions. Curated public advisories remain available from the reviewed seed; pending or approved cache is profile-private under XDG state. Restore the profile's signing key and intelligence directory together if approved retained guidance must be retained. Missing or corrupt Olostep cache data fails back to the curated seed.

SNOOP DOGS transient investigation events and active tasks are lost on process restart. Explicitly retained investigation cases are stored in the same local SQLite database as incident metadata and can be restored with the owning browser principal. Back up a stopped profile with SQLite sidecar files; deletion removes the selected case from SQLite. Raw submitted investigation content is not stored.
