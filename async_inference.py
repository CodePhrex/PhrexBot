"""Bounded asynchronous inference with private execution feedback."""
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event, Thread, Lock
from time import monotonic
from uuid import uuid4
import requests
from inference_admission import ResourceBusy
from execution_registry import ExecutionRegistry

registry = ExecutionRegistry()
from retry_policy import RetryPolicy
retry_policy = RetryPolicy()
from private_presentation import final_payload
from execution_deadline import check_deadline, ExecutionCancelled
from execution_telemetry import record_execution
from queue_analytics import admissions

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="phrex-inference")
_slots = BoundedSemaphore(3)

def submit_inference(router, question, body, respond, audit, root_id=None):
    request_id = uuid4().hex[:12]
    accepted = monotonic()
    def rollback():
        if root_id:
            retry_policy.rollback(root_id)
    if not _slots.acquire(blocking=False):
        admissions.record(body.get('team_id'), body.get('user_id'), False)
        rollback()
        respond(text="Phrex intelligence queue is full. Please retry shortly.", response_type="ephemeral")
        return
    try:
        registry.remove_finished()
        registry.register(request_id, body.get('team_id'), body.get('user_id'))
    except Exception:
        rollback()
        _slots.release()
        respond(text='Request registration unavailable.', response_type='ephemeral')
        return
    admissions.record(body.get('team_id'), body.get('user_id'), True)
    def checkpoint():
        check_deadline(registry.inspect(request_id, body.get('team_id'), body.get('user_id')))
    def work():
        started = monotonic()
        done = Event()
        stage_lock = Lock()
        current = ['Processing intelligence']
        delivery_lock = Lock()
        remaining = 3
        def notify(message):
            nonlocal remaining
            with delivery_lock:
                if done.is_set() or remaining <= 0:
                    return
                remaining -= 1
                respond(text=message, response_type='ephemeral')
        def heartbeat():
            for interval in (15, 15, 30, 30):
                if done.wait(interval):
                    return
                with stage_lock:
                    stage = current[0]
                try:
                    notify(f':phrex-pending: *Still processing* | {stage} | Request `{request_id}` | Elapsed: {monotonic()-accepted:.1f}s')
                except Exception:
                    audit.warning('natural progress delivery unavailable')
                    return
        pulse = Thread(target=heartbeat, daemon=True, name='phrex-heartbeat')
        outcome = 'failed'
        retryable = False
        failure_code = 'internal'
        try:
            registry.transition(request_id, 'executing')
            pulse.start()
            try:
                notify(f":phrex-ai: *Processing intelligence* | Request `{request_id}`\nAnalyzing your request. Queue wait: {started-accepted:.1f}s.")
            except Exception:
                audit.warning("natural progress delivery unavailable")
            def progress(stage):
                checkpoint()
                with stage_lock:
                    current[0] = stage
                try:
                    notify(f':phrex-ai: *{stage}* | Request `{request_id}` | Elapsed: {monotonic()-accepted:.1f}s')
                except Exception:
                    audit.warning('natural progress delivery unavailable')
            first_token = False
            def on_chunk(chunk):
                nonlocal first_token
                checkpoint()
                if not first_token:
                    first_token = True
                    registry.transition(request_id, 'generating')
                    progress('Generating response')
            try:
                checkpoint()
                answer = router.answer(question, body, progress=progress, on_chunk=on_chunk)
                checkpoint()
                outcome = 'completed'
                failure_code = None
            except ExecutionCancelled:
                outcome = 'cancelled'
                failure_code = 'cancelled'
                answer = 'Your intelligence request was cancelled.'
            except ResourceBusy:
                failure_code = "resource_busy"
                answer = "Local intelligence deferred due to resource pressure or another active inference. Please retry shortly."
            except PermissionError:
                failure_code = 'authorization'
                answer = "Administrator access required."
            except (TimeoutError, requests.exceptions.Timeout):
                failure_code = 'timeout'
                retryable = True
                audit.warning("natural intelligence unavailable")
                answer = "The local intelligence request timed out. Please retry with a narrower question."
            except requests.exceptions.ConnectionError:
                failure_code = 'connection'
                retryable = True
                audit.warning("natural intelligence unavailable")
                answer = "The local intelligence service could not be reached. Check Ollama availability."
            except Exception:
                audit.warning("natural intelligence unavailable")
                answer = "Local intelligence unavailable. Check model and host."
            if retryable:
                if not root_id and retry_policy.remember_failure(request_id, body.get('team_id'), body.get('user_id'), question):
                    answer += f' Retry: /phrex retry {request_id}'
                elif root_id:
                    answer += f' Original request: {root_id}'
            done.set()
            with delivery_lock:
                try:
                    respond(**final_payload(answer, request_id, monotonic()-accepted))
                except Exception:
                    failure_code = 'delivery'
                    raise
        except Exception:
            outcome = 'failed'
            audit.warning("natural response delivery unavailable")
        finally:
            done.set()
            try:
                registry.transition(request_id, outcome)
                if root_id:
                    retry_policy.finish(root_id, not retryable)
            finally:
                _slots.release()
            record_execution(request_id, body.get('team_id'), body.get('user_id'), outcome, started-accepted, monotonic()-started, audit, failure_code)
            audit.info("Inference elapsed seconds: %.2f", monotonic()-started)
    try:
        _pool.submit(work)
    except Exception:
        rollback()
        try:
            registry.transition(request_id, 'failed')
        finally:
            _slots.release()
        raise
