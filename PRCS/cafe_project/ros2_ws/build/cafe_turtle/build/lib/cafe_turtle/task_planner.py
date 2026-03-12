class TaskPlanner:
    def __init__(self, max_batch_size=3):
        self.max_batch_size = max_batch_size

    def select_batch(self, waiting_clients):
        return waiting_clients[:self.max_batch_size]
