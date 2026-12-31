"""MkDocs hooks for the Laith documentation site."""

from pathlib import Path


def on_post_build(config, **kwargs):
    """Disable Jekyll processing on GitHub Pages branch deployments."""
    site_dir = Path(getattr(config, "site_dir", None) or config["site_dir"])
    (site_dir / ".nojekyll").touch()
