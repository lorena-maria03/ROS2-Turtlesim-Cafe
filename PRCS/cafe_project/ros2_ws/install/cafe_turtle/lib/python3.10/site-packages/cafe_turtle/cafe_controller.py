import math
import rclpy
from rclpy.node import Node

from turtlesim.msg import Pose
from geometry_msgs.msg import Twist
from turtlesim.srv import Spawn, Kill, SetPen

from cafe_turtle.client_manager import ClientManager
from cafe_turtle.task_planner import TaskPlanner


class CafeController(Node):
    def __init__(self):
        super().__init__("cafe_controller")

        # =============================
        # LOGIC COMPONENTS
        # =============================
        self.client_manager = ClientManager()
        self.task_planner = TaskPlanner(max_batch_size=3)

        self.pose = None
        self.base = (5.5, 5.5)

        self.state = "IDLE"
        self.batch = []          # listă de ID-uri
        self.batch_index = 0

        # =============================
        # ROS INTERFACES
        # =============================
        self.create_subscription(Pose, "/turtle1/pose", self.pose_cb, 10)
        self.cmd_pub = self.create_publisher(Twist, "/turtle1/cmd_vel", 10)

        self.create_timer(0.1, self.loop)
        self.create_timer(5.0, self.spawn)

        # turtlesim services
        self.spawn_srv = self.create_client(Spawn, "/spawn")
        self.kill_srv = self.create_client(Kill, "/kill")
        self.pen_srv = self.create_client(SetPen, "/turtle1/set_pen")

        # tracking
        self.spawned_clients = set()
        self.pen_disabled = False

        # BARISTA (static)
        self.barista_name = "barista"
        self.barista_spawned = False

        self.get_logger().info("Cafe controller started")

    # callbacks 

    def pose_cb(self, msg):
        self.pose = msg

        # dezactivăm pen-ul chelnerului o singură dată
        if not self.pen_disabled:
            self.disable_waiter_pen()
            self.pen_disabled = True

    def spawn(self):
        self.client_manager.spawn_clients()

    # FSM - main loop

    def loop(self):
        if self.pose is None:
            return

        # barista statică în centru
        self.ensure_barista()

        # spawn vizual pentru clienți
        for c in self.client_manager.clients:
            self.ensure_client_turtle(c)

        if self.state == "IDLE":
            waiting = self.client_manager.get_waiting_clients()
            if waiting:
                selected = self.task_planner.select_batch(waiting)
                self.batch = [c["id"] for c in selected]
                self.batch_index = 0
                self.state = "TAKE_ORDER"
                self.get_logger().info(
                    f"New batch with {len(self.batch)} clients"
                )
            else:
                self.move_to(self.base)

        elif self.state == "TAKE_ORDER":
            if self.serve_batch(take_order=True):
                self.batch_index = 0
                self.state = "GO_BASE"

        elif self.state == "GO_BASE":
            if self.move_to(self.base):
                self.batch_index = 0
                self.state = "DELIVER"

        elif self.state == "DELIVER":
            if self.serve_batch(take_order=False):
                self.batch = []
                self.state = "IDLE"
                self.get_logger().info("Batch completed")

    # batch handling

    def serve_batch(self, take_order: bool):
        if self.batch_index >= len(self.batch):
            return True

        client_id = self.batch[self.batch_index]
        client = self.client_manager.get_client_by_id(client_id)

        if client is None:
            self.batch_index += 1
            return False

        target = (client["x"], client["y"])

        if not self.move_to(target):
            return False

        if take_order:
            self.client_manager.mark_order_taken(client)
            self.get_logger().info(
                f"Order taken from client {client['id']}"
            )
        else:
            self.get_logger().info(
                f"Order delivered to client {client['id']}"
            )

            # ștergere individuală
            self.client_manager.mark_served(client)
            self.client_manager.cleanup_served()
            self.remove_client_turtle(client["turtle_name"])

        self.batch_index += 1
        return False

    # visual turtles

    def ensure_client_turtle(self, client):
        name = client["turtle_name"]

        if name in self.spawned_clients:
            return

        if not self.spawn_srv.wait_for_service(timeout_sec=0.1):
            return

        req = Spawn.Request()
        req.x = client["x"]
        req.y = client["y"]
        req.theta = 0.0
        req.name = name
        self.spawn_srv.call_async(req)

        self.spawned_clients.add(name)

    def remove_client_turtle(self, name):
        if not self.kill_srv.wait_for_service(timeout_sec=0.1):
            return

        req = Kill.Request()
        req.name = name
        self.kill_srv.call_async(req)

        self.spawned_clients.discard(name)

    def ensure_barista(self):
        if self.barista_spawned:
            return

        if not self.spawn_srv.wait_for_service(timeout_sec=1.0):
            return

        req = Spawn.Request()
        req.x = self.base[0]
        req.y = self.base[1]
        req.theta = 0.0
        req.name = self.barista_name
        self.spawn_srv.call_async(req)

        self.barista_spawned = True

    # pen control

    def disable_waiter_pen(self):
        if not self.pen_srv.wait_for_service(timeout_sec=1.0):
            return

        req = SetPen.Request()
        req.off = 1
        self.pen_srv.call_async(req)

    # motion

    def normalize(self, angle):
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

    def move_to(self, target):
        dx = target[0] - self.pose.x
        dy = target[1] - self.pose.y
        dist = math.hypot(dx, dy)

        angle_to_target = math.atan2(dy, dx)
        angle_error = self.normalize(angle_to_target - self.pose.theta)

        cmd = Twist()

        if dist <= 0.25:
            self.cmd_pub.publish(Twist())
            return True

        if abs(angle_error) > 0.3:
            cmd.angular.z = 2.0 * angle_error
            cmd.linear.x = 0.0
            self.cmd_pub.publish(cmd)
            return False

        cmd.linear.x = 1.5
        cmd.angular.z = 4.0 * angle_error
        self.cmd_pub.publish(cmd)
        return False


def main():
    rclpy.init()
    rclpy.spin(CafeController())
    rclpy.shutdown()
