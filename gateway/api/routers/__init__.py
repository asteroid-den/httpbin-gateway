from . import health, html, json, stream

routers = tuple(area.router for area in (health, json, html, stream))

__all__ = ("routers",)
