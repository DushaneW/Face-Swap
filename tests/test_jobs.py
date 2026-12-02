import threading
import time

from faceswap.core.errors import NoFaceError
from faceswap.server.state import Job, JobManager


def _wait(job: Job) -> None:
    while job.state == "running":
        time.sleep(0.01)


def test_only_one_exclusive_job_at_a_time():
    jobs = JobManager()
    release = threading.Event()
    first = jobs.start(Job("photo"), lambda job: release.wait(5), exclusive=True)
    assert first is not None
    assert jobs.start(Job("video"), lambda job: None, exclusive=True) is None
    release.set()
    _wait(first)
    assert jobs.start(Job("video"), lambda job: None, exclusive=True) is not None


def test_concurrent_starts_never_both_win():
    jobs = JobManager()
    release = threading.Event()
    results: list[Job | None] = []
    barrier = threading.Barrier(8)

    def attempt():
        barrier.wait()
        results.append(jobs.start(Job("photo"), lambda job: release.wait(5), exclusive=True))

    threads = [threading.Thread(target=attempt) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    release.set()
    assert sum(r is not None for r in results) == 1


def test_model_downloads_do_not_block_gpu_jobs():
    jobs = JobManager()
    release = threading.Event()
    jobs.start(Job("models"), lambda job: release.wait(5))
    assert jobs.start(Job("photo"), lambda job: None, exclusive=True) is not None
    release.set()


def test_errors_are_reported_by_code():
    jobs = JobManager()

    def fail(job):
        raise NoFaceError("target")

    job = jobs.start(Job("photo"), fail)
    _wait(job)
    assert (job.state, job.error) == ("error", "no_target_face")


def test_cancel_without_result_is_cancelled():
    jobs = JobManager()

    def work(job):
        job.cancel = True

    job = jobs.start(Job("video"), work)
    _wait(job)
    assert job.state == "cancelled"
