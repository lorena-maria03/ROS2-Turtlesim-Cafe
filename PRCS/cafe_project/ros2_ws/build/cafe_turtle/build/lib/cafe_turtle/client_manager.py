import random
import math


class ClientManager:
    def __init__(self, max_clients=10):
        self.max_clients = max_clients
        self.clients = []
        self.next_id = 0

        # cmap config
        self.base = (5.5, 5.5)
        self.min_dist_from_base = 2.5
        self.min_dist_between_clients = 3.0

    def spawn_clients(self):
        # upper limit of clients on map
        if len(self.clients) >= self.max_clients:
            return

        # probabilitate să nu apară nimeni
        if random.random() < 0.5:
            return

        # how many clients appear at once
        num_new = random.randint(1, 3)

        for _ in range(num_new):
            if len(self.clients) >= self.max_clients:
                break

            pos = self._generate_valid_position()
            if pos is None:
                continue

            x, y = pos

            self.clients.append({
                "id": self.next_id,
                "x": x,
                "y": y,
                "state": "WAITING",
                "turtle_name": f"client_{self.next_id}"
            })

            self.next_id += 1

    # valid positions

    def _generate_valid_position(self):
        MAX_TRIES = 30

        for _ in range(MAX_TRIES):
            x = random.uniform(2.0, 9.0)
            y = random.uniform(2.0, 9.0)

            # distance from base
            if math.dist((x, y), self.base) < self.min_dist_from_base:
                continue

            # ddistance from other clients
            too_close = False
            for c in self.clients:
                if math.dist((x, y), (c["x"], c["y"])) < self.min_dist_between_clients:
                    too_close = True
                    break

            if too_close:
                continue

            return (x, y)

        # if no valid position were found
        return None

    # states of clients

    def get_waiting_clients(self):
        return [c for c in self.clients if c["state"] == "WAITING"]

    def mark_order_taken(self, client):
        client["state"] = "ORDER_TAKEN"

    def mark_served(self, client):
        client["state"] = "SERVED"

    def cleanup_served(self):
        self.clients = [c for c in self.clients if c["state"] != "SERVED"]

    def get_client_by_id(self, client_id):
        for c in self.clients:
            if c["id"] == client_id:
                return c
        return None
