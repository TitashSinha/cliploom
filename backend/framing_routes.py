"""Framing routes keep optional local vision separate from basic editing."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import framing, media
from .store import ACTIVE


class Framing(BaseModel):
    model_config = ConfigDict(extra='forbid')
    start: float = Field(ge=0,allow_inf_nan=False,strict=True)
    end: float = Field(gt=0,allow_inf_nan=False,strict=True)
    mode: Literal['face','speaker'] = 'face'
    aspect: Literal['vertical','square'] = 'vertical'
    crop: float = Field(default=.5,ge=0,le=1,allow_inf_nan=False,strict=True)


def register(app, store, jobs, models):
    router = APIRouter()

    @router.get('/api/framing/status')
    def get_status():
        return framing.status(models)

    @router.post('/api/projects/{project_id}/framing',status_code=202)
    def track_project(project_id: str,payload: Framing):
        with jobs.lock, store.lock:
            project = store.get(project_id)
            if project['status'] in ACTIVE:
                raise HTTPException(409,'Wait for the current job or cancel it first.')
            if not project['source']:
                raise HTTPException(409,'The source video is not ready yet.')
            source = store.directory(project_id)/project['source']
            if not source.is_file():
                raise HTTPException(404,'The source file is missing from this computer.')
            media.validate_range(payload.start,payload.end,project['duration'])
            # Check stored rotation before probing, also protecting projects imported with old metadata.
            framing.check_orientation(project)
            info = media.probe(source)
            framing.check_orientation(info)
            available = framing.status(models)
            if not available['available'] or not available['modelReady']:
                raise HTTPException(409,available['error'])
            def operation(cancel,update):
                result = framing.analyze(source,info,payload.start,payload.end,payload.mode,payload.aspect,payload.crop,models,
                                         cancel=cancel,update=update)
                jobs.publish(project_id,cancel,framing=result)
            return jobs.submit(project_id,'tracking',operation)

    app.include_router(router)
