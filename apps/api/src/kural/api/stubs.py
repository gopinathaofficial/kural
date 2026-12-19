"""Helpers for S0 stub routers that later workstreams fill in."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException


def empty_list_router(name: str, path: str) -> APIRouter:
    router = APIRouter(tags=[name])

    @router.get(path)
    def _list() -> list[object]:
        return []

    return router


def not_implemented_router(name: str, path: str) -> APIRouter:
    router = APIRouter(tags=[name])

    @router.api_route(path, methods=["GET", "POST", "PATCH", "PUT", "DELETE"])
    def _nyi() -> None:
        raise HTTPException(501, f"{name} is not implemented yet")

    return router
