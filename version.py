"""Single source of the application version.

`app.py` re-exports it, so `from app import __version__` keeps working.  The
dashboards import it from here instead: they cannot import `app`, which
imports them.  The figure exporter stamps it into every exported figure, so a
graphic in an article can be traced to the build that drew it.

Keep in step with `CITATION.cff` and `.zenodo.json`, which cannot import.
"""

# A `.dev0` suffix marks the working tree between releases: the code already
# differs from the last release, so a figure exported now must not carry that
# release's number.  An `rcN` suffix marks a release candidate, tagged on
# GitHub (`v2.1.0-rc.1`) but not deposited on Zenodo.  Both are dropped when
# the version is released (CHANGELOG).
__version__ = "2.1.0rc2"

__all__ = ["__version__"]
