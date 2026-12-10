from . import health

routers = tuple(area.router for area in (health,))

__all__ = ("routers",)
