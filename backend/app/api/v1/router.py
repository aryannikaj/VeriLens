from fastapi import APIRouter
from app.api.v1 import text_detection, video_detection, image_detection, detection, health, modules, validation, auth, users, history, analytics
from app.schemas.error import Error

router = APIRouter(responses={500: {"model": Error}})
router.include_router(health.router)
for group in (auth, users, history, analytics):
    router.include_router(group.router, responses={
        code: {"model": Error} for code in (400, 401, 403, 404, 409, 422, 503)
    })
router.include_router(modules.router)
router.include_router(validation.router, responses={
    status: {"model": Error} for status in (400, 413, 415, 422)
})
router.include_router(image_detection.router, responses={
    status: {"model": Error} for status in (400,401,403,413,415,422,503)
})
router.include_router(video_detection.router, responses={
    status: {"model": Error} for status in (400,401,403,413,415,422,503)
})
router.include_router(text_detection.router, responses={
    status: {"model": Error} for status in (400,401,403,413,422,503)
})
router.include_router(detection.router, responses={404: {"model": Error}, 422: {"model": Error}})
