# Release consumer audit

The release Markdown documentation was checked as a consumer layer, not as a
source-of-truth layer. The offline checker resolves every local Markdown link
relative to the document, ignores external URLs and anchors, and rejects links
to missing files.

Current result: 25 local links checked, 0 broken. This proves navigation and
component references inside the release slice, but it does not prove signing,
device installation, hardware behavior, or the validity of placeholder paths
such as `/path/to/...` in example commands. Those remain explicit manual and
coordinator boundaries.
