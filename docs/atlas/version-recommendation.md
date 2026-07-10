# Version recommendation

Recommend **v1.0.0-rc.2** for this change.

Evidence from the repository at implementation time:

- no Git tag exists locally or on `origin`;
- the changelog labels v1.0.0 as a release candidate;
- later v1.1.0 and v1.2.0 headings are also explicitly unreleased development
  entries, not proof that stable v1.0.0 or v1.1.0 shipped;
- this work materially expands the candidate with a packaged native CLI,
  autonomous lifecycle, and session inspection.

Using v1.1.0 or v1.2.0 would imply an earlier stable release that repository
history does not prove. Calling the expanded surface final v1.0.0 without a
release-candidate review would also overstate readiness. Python package
metadata uses the PEP 440 equivalent `1.0.0rc2`; the CLI and layer manifest use
SemVer `1.0.0-rc.2`.

This is a recommendation only. No tag, GitHub release, or package publication
is part of this change.
