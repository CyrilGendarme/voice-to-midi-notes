class LoopService:
    """
    Service for loop save/load/delete operations. No GUI dependencies.
    """
    def __init__(self, storage_manager, categories_manager):
        self._storage = storage_manager
        self._categories = categories_manager

    def get_category_names(self):
        return self._categories.get_category_names()

    def save_loop(self, name, category, mode, events, loop_metadata):
        return self._storage.save_loop(name, category, mode, events, loop_metadata)

    def load_loop(self, loop_id):
        return self._storage.load_loop(loop_id)

    def delete_loop(self, loop_id):
        return self._storage.delete_loop(loop_id)

    def get_all_loops(self):
        return self._storage.get_all_loops()
