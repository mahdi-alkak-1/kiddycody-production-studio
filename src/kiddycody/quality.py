"""Foundation integrity checks only; perceptual and creative review is future work."""

import hashlib

from .domain import MediaAsset, QualityReview
from .workspace import Workspace


def review_asset(asset: MediaAsset, workspace: Workspace) -> QualityReview:
    path = workspace.resolve(asset.project_id, asset.relative_path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    valid = path.stat().st_size == asset.size_bytes and digest.hexdigest() == asset.sha256
    return QualityReview(project_id=asset.project_id, asset_id=asset.id, passed=valid,
                         reviewer="automatic-file-integrity", notes="Size and SHA-256 check; no creative quality assessment")
