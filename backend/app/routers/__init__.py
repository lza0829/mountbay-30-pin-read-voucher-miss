from app.routers.核心 import api as 核心路由
from app.routers.钉 import api as 钉路由

api = 核心路由
api.include_router(钉路由)
