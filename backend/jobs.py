import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from .media import Cancelled
from .store import ACTIVE, Store


class Jobs:
    def __init__(self, store: Store):
        self.store = store
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='cliploom')
        self.events: dict[str, threading.Event] = {}
        self.lock = threading.RLock()

    def submit(self, project_id: str, kind: str, operation):
        with self.lock:
            project = self.store.get(project_id)
            if project['status'] in ACTIVE:
                raise ValueError('This project already has a running job. Cancel it or wait.')
            cancel = threading.Event()
            self.events[project_id] = cancel
            job = dict(id=uuid.uuid4().hex, kind=kind, state='queued', progress=0, message='Waiting for the local processor')
            self.store.update(project_id, status='queued', job=job)

            def update(state: str, progress: float, message: str):
                with self.lock:
                    if self.events.get(project_id) is not cancel:
                        return
                    job.update(state=state, progress=progress, message=message)
                    self.store.update(project_id, status=state, job=job)

            def execute():
                try:
                    if cancel.is_set():
                        raise Cancelled()
                    update(kind, .02, {'importing': 'Downloading video', 'transcribing': 'Loading local speech model', 'rendering': 'Rendering MP4 on this computer', 'analyzing': 'Analyzing transcript moments', 'tracking': 'Loading local face tracking model'}[kind])
                    operation(cancel, update)
                    if cancel.is_set():
                        raise Cancelled()
                    update('completed', 1, 'Ready')
                except Cancelled:
                    update('cancelled', 0, 'Cancelled. Your existing media and exports are safe.')
                except Exception as exc:
                    update('failed', 0, str(exc)[:2000] or 'Processing failed. You can retry.')
                finally:
                    with self.lock:
                        if self.events.get(project_id) is cancel:
                            self.events.pop(project_id, None)
            self.executor.submit(execute)
            return self.store.get(project_id)

    def publish(self, project_id: str, cancel, *, expected_transcript=None, **changes):
        """Publish successful work while cancellation and transcript edits are excluded."""
        with self.lock, self.store.lock:
            if cancel.is_set() or self.events.get(project_id) is not cancel:
                raise Cancelled()
            project = self.store.get(project_id)
            if expected_transcript is not None and project['transcript'] != expected_transcript:
                raise ValueError('Transcript changed during analysis. Retry; previous results are safe.')
            job = dict(project['job'], state='completed', progress=1, message='Ready')
            result = self.store.update(project_id, **changes, status='completed', job=job)
            # A cancellation received after publication belongs to already finished work.
            self.events.pop(project_id, None)
            return result

    def cancel(self, project_id: str):
        with self.lock:
            event = self.events.get(project_id)
            if event:
                event.set()

    def close(self):
        with self.lock:
            for event in self.events.values():
                event.set()
        self.executor.shutdown(wait=True, cancel_futures=False)
