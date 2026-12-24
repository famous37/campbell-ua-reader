# Manual of Internal Fixation — Ukrainian reader

Standalone route: `/manual/ao/` (redirect `/manual/`). This route is separate from the Campbell reader at `/ao/`; it uses the same AO 7.2.2 interaction model but independent storage keys. Source edition: 707 pages, 505 bookmarks, 1,913 links, SHA-256 `bfaea66d7a53976f2baab4bed1858c08a4d5c50db6209af377a4d94018a478d9`.

The published book is split into 30 native PDF blocks. No full master PDF is published. The staging copy used by the build workflow is now restricted; obtain owner approval before any further access change. Future full Campbell rebuilds must retain `/manual/` unchanged using `preserve_manual_release.py`, which verifies SHA-256 against the deployed `manual/assets-index.json`. Do not rerun earlier deployment workflows that restore a pre-Manual artifact; use the latest verified Pages artifact or invoke preservation before deploying.

Build files: `build_manual_data.py`, `build_manual_ao.py`, `test_manual_ao.py`. The workflow `publish-manual.yml` restores the verified Campbell artifact and adds only the Manual reader; tests mobile/desktop, copyright label, navigation and touch gestures.
