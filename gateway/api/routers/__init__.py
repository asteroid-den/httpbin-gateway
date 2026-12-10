from . import health, html, json

routers = tuple(area.router for area in (health, json, html))

__all__ = ("routers",)
