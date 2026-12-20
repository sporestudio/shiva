"""Gunicorn, which serves the API in containers. ``WEB_CONCURRENCY`` sets the processes."""

bind = "0.0.0.0:8000"
# A download keeps its thread until the reader has the whole file.
worker_class = "gthread"
threads = 8
# The heartbeat of the workers: in memory, because the disk is read-only.
worker_tmp_dir = "/dev/shm"  # noqa: S108 - only for the heartbeat, which gunicorn names at random
# On SIGTERM, the time to finish what is being answered. Less than the 30
# seconds that Kubernetes waits before it kills the container.
graceful_timeout = 25
# No access log: it would keep the addresses of the readers and what they search.
