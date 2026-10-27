"""API boundary for local-first analysis and explicit optional paid text processing."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import captions, intelligence
from .store import ACTIVE


class Analyze(BaseModel):
    model_config = ConfigDict(extra='forbid')
    engine: Literal['local','api','basic'] = 'local'
    model: str | None = Field(default=None, max_length=128)
    goal: str = Field(default='Find useful, complete standalone moments.', max_length=1000)
    minDuration: float = Field(default=20, ge=1, le=180, allow_inf_nan=False, strict=True)
    maxDuration: float = Field(default=60, ge=1, le=180, allow_inf_nan=False, strict=True)
    apiConsent: bool = Field(default=False, strict=True)


def register(app, store, jobs):
    router=APIRouter()

    @router.get('/api/intelligence/status')
    def get_status():
        return intelligence.status()

    @router.post('/api/projects/{project_id}/analyze', status_code=202)
    def analyze_project(project_id: str, payload: Analyze):
        if payload.minDuration>payload.maxDuration:
            raise ValueError('Minimum clip duration must not exceed the maximum.')
        if payload.engine=='api' and not payload.apiConsent:
            raise ValueError('Select API analysis and explicitly consent to sending transcript text and the goal to the configured provider; usage may incur charges.')
        with jobs.lock, store.lock:
            project=store.get(project_id)
            if project['status'] in ACTIVE:
                raise HTTPException(409,'Wait for the current job or cancel it first.')
            source=captions.validate_segments(project['transcript'],project['duration'])
            if not source:
                raise ValueError('Add or transcribe captions before analyzing moments.')
            if payload.engine=='basic':
                candidates=intelligence.basic_candidates(source,project['duration'])
                candidates=[c for c in candidates if payload.minDuration<=c['end']-c['start']<=payload.maxDuration]
                if not candidates:
                    raise ValueError('No basic suggestions matched the duration range. Adjust the range and retry.')
                result=store.update(project_id,candidates=candidates,analysis=intelligence.provenance('basic',None,payload.goal,payload.minDuration,payload.maxDuration))
                return JSONResponse(result,status_code=200)
            intelligence.chunk_segments(source,payload.maxDuration)
            config=None
            if payload.engine=='local':
                model=intelligence.safe_model(payload.model or intelligence.default_model())
                if model not in intelligence.local_models():
                    raise ValueError('Choose an installed local text model in Ollama. Cloud models are unsupported; use basic suggestions if needed.')
            else:
                config=intelligence.api_config()
                model=config['model']
                if payload.model is not None and payload.model!=model:
                    raise ValueError('API analysis uses the model configured in the server environment.')
            def operation(cancel,update):
                candidates=intelligence.analyze(source,engine=payload.engine,model=model,goal=payload.goal,
                    min_duration=payload.minDuration,max_duration=payload.maxDuration,cancel=cancel,update=update,config=config)
                jobs.publish(project_id,cancel,expected_transcript=project['transcript'],candidates=candidates,
                    analysis=intelligence.provenance(payload.engine,model,payload.goal,payload.minDuration,payload.maxDuration))
            return jobs.submit(project_id,'analyzing',operation)

    app.include_router(router)
