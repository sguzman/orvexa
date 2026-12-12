"""Single background catalog owner; commands never execute on the GTK thread."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from orvexa.catalog import Catalog
from orvexa.conversations import Conversations
from orvexa.turn_store import TurnStore


class WorkspaceWorker:
    def __init__(self, path: Path):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="catalog")
        self.ready = self.executor.submit(self.open_workspace, path)

    @staticmethod
    def open_workspace(path):
        catalog = Catalog(path)
        TurnStore(catalog).recover_turns()
        return catalog

    def submit(self, operation, *args):
        def run():
            catalog = self.ready.result()
            if operation == "transcript":
                project, session, query = args
                service = Conversations(catalog)
                messages = service.search(project, session, query) if query.strip() else service.history(project, session)
                return messages, TurnStore(catalog).list_turns(project, session)
            if operation in ("append_turn", "turn_view", "list_turns"):
                return getattr(TurnStore(catalog), operation)(*args)
            if operation in ("history", "author", "submit_draft", "recover_authors", "search", "export_history"):
                return getattr(Conversations(catalog), operation)(*args)
            if operation == "seed":
                Conversations(catalog).recover_authors()
            return getattr(catalog, operation)(*args)
        return self.executor.submit(run)

    def close(self):
        self.executor.shutdown(wait=True)

