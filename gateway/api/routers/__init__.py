from . import health, json

routers = tuple(area.router for area in (health, json))

__all__ = ("routers",)
