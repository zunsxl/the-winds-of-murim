"""Shared UE 5.8 Editor Python asset directory, creation, and save helpers."""

from __future__ import annotations

import unreal


def ensure_dir(pkg_dir: str) -> None:
    """Create a UE content directory if it does not already exist."""
    eal = unreal.EditorAssetLibrary
    if not eal.does_directory_exist(pkg_dir):
        eal.make_directory(pkg_dir)


def load_or_create_asset(pkg_dir: str, asset_name: str, asset_class, factory):
    """Load an existing UE asset of matching class, or replace/create it cleanly."""
    eal = unreal.EditorAssetLibrary
    ensure_dir(pkg_dir)
    full_path = f"{pkg_dir}/{asset_name}"
    existing = eal.load_asset(full_path) if eal.does_asset_exist(full_path) else None
    if existing is not None and isinstance(existing, asset_class):
        return existing
    if eal.does_asset_exist(full_path):
        eal.delete_asset(full_path)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    created = asset_tools.create_asset(asset_name, pkg_dir, asset_class, factory)
    if created is None:
        raise RuntimeError(f"Failed to create asset {full_path}")
    return created


def save_asset(asset, label: str) -> None:
    """Force-save a loaded UE asset and fail loudly if saving fails."""
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Failed to save asset: {label}")
