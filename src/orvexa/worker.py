"""Single background catalog owner; commands never execute on the GTK thread."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from orvexa.catalog import Catalog
from orvexa.conversations import Conversations


class WorkspaceWorker:
    def __init__(self, path: Path):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="catalog")
        self.ready = self.executor.submit(Catalog, path)

    def submit(self, operation, *args):
        def run():
            catalog = self.ready.result()
            if operation in ("history", "author"):
                return getattr(Conversations(catalog), operation)(*args)
            return getattr(catalog, operation)(*args)
        return self.executor.submit(run)

    def close(self):
        self.executor.shutdown(wait=True)

