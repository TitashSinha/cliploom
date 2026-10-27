"""Small, atomic, thread-safe project store. All media lives in UUID directories."""
import copy
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path


ACTIVE = {'queued', 'importing', 'transcribing', 'suggesting', 'analyzing', 'tracking', 'rendering'}


class Store:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    def directory(self, project_id: str) -> Path:
        if not re.fullmatch(r'[a-f0-9]{32}', project_id):
            raise ValueError('Invalid project ID')
        return self.root / project_id

    def create(self, name: str) -> dict:
        project_id = uuid.uuid4().hex
        project = dict(id=project_id, name=name[:180], createdAt=datetime.now(timezone.utc).isoformat(),
                       duration=0, width=0, height=0, source=None, transcript=[], candidates=[], renders=[],
                       job=None, status='empty', revision=0, preview=None)
        with self.lock:
            self.directory(project_id).mkdir()
            self._write(project)
        return project

    def _write(self, project: dict):
        target = self.directory(project['id']) / 'project.json'
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(project, ensure_ascii=False, allow_nan=False), encoding='utf-8')
        temp.replace(target)

    def get(self, project_id: str) -> dict:
        with self.lock:
            path = self.directory(project_id) / 'project.json'
            if not path.exists():
                raise KeyError('Project not found')
            return json.loads(path.read_text(encoding='utf-8'))

    def update(self, project_id: str, **changes) -> dict:
        with self.lock:
            project = self.get(project_id)
            project.update(copy.deepcopy(changes))
            project['revision'] = project.get('revision', 0) + 1
            self._write(project)
            return project

    def list(self) -> list[dict]:
        with self.lock:
            result = []
            for path in self.root.glob('*/project.json'):
                try:
                    result.append(self.get(path.parent.name))
                except (ValueError, KeyError):
                    continue
            return sorted(result, key=lambda p: p['createdAt'], reverse=True)

    def recover(self):
        for project in self.list():
            if project['status'] in ACTIVE:
                job = project.get('job') or {}
                job.update(state='failed', message='Processing was interrupted by a restart. You can retry.')
                self.update(project['id'], status='failed', job=job)
