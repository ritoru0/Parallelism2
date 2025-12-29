import threading
import queue
import time
import random
from typing import List


NUM_WORKERS = 4    # Количество потоков-работников
MAX_CONCURRENT = 3 # Максимум заказов, обрабатываемых одновременно
NUM_ORDERS = 20        

class Order:

    def __init__(self, order_id: int, complexity: int):
        self.order_id = order_id
        self.complexity = complexity
        self.processing_time = complexity * random.uniform(0.5, 1.5)
        self.status = "pending"
        self.worker_id = None

    def __str__(self):
        return (
            f"Заказ №{self.order_id} (сложность {self.complexity}, "
            f"время {self.processing_time:.1f}с)"
        )


class Worker(threading.Thread):

    def __init__(self, worker_id: int, order_queue: queue.Queue,
                 resource_semaphore: threading.Semaphore,
                 queue_lock: threading.Lock):
        super().__init__()
        self.worker_id = worker_id
        self.order_queue = order_queue
        self.resource_semaphore = resource_semaphore
        self.queue_lock = queue_lock

    def run(self):
        print(f"[Работник {self.worker_id}] Запустился")

        while True:
            self.resource_semaphore.acquire()  # Ограничиваем число активных потоков

            try:

                order = self.order_queue.get_nowait()

                with self.queue_lock:
                    order.status = "processing"
                    order.worker_id = self.worker_id
                    print(f"[Работник {self.worker_id}] Взял {order}")

                # Имитация обработки
                time.sleep(order.processing_time)

                with self.queue_lock:
                    order.status = "completed"
                    print(f"[Работник {self.worker_id}] Завершил {order}")
                    self.order_queue.task_done()

            except queue.Empty:

                print(f"[Работник {self.worker_id}] Очередь пуста")
                break

            finally:
                
                self.resource_semaphore.release()


def simulate_order_processing():
    """Функция симуляции обработки заказов."""
    order_queue = queue.Queue()
    queue_lock = threading.Lock()
    resource_semaphore = threading.Semaphore(MAX_CONCURRENT)

    print("Генерация заказов:")
    for i in range(1, NUM_ORDERS + 1):
        complexity = random.randint(1, 10)
        order = Order(i, complexity)
        order_queue.put(order)
        print(f"  Добавлен {order}")

    workers: List[Worker] = []
    for i in range(1, NUM_WORKERS + 1):
        worker = Worker(i, order_queue, resource_semaphore, queue_lock)
        worker.start()
        workers.append(worker)

    order_queue.join()

    for worker in workers:
        worker.join()

    print("\nВсе заказы обработаны.")


if __name__ == "__main__":
    print("Симуляция обработки заказов\n")
    simulate_order_processing()
