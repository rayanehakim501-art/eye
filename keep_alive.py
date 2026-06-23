"""
Lightweight health-check web server for Render deployment.
Prevents the free-tier web service from going to sleep.
"""

import os
import asyncio
import logging

from aiohttp import web

log = logging.getLogger("godseye.keepalive")

routes = web.RouteTableDef()


@routes.get("/")
@routes.get("/health")
async def health(request: web.Request) -> web.Response:
    """Health-check endpoint — returns 200 to keep Render awake."""
    return web.json_response({"status": "alive", "service": "GodsEyeBot"})


async def start_keepalive() -> None:
    """Start the health-check server on the Render-assigned port."""
    port = int(os.environ.get("PORT", 8080))
    app = web.Application()
    app.add_routes(routes)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    log.info(f"Health server running on 0.0.0.0:{port}")
