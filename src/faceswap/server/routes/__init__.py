from faceswap.server.routes import jobs, live, media, status

ROUTERS = (status.router, media.router, jobs.router, live.router)

__all__ = ["ROUTERS"]
