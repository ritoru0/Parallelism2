import threading
import time
import random
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta

MAX_CONCURRENT_BOOKINGS = 5          # Максимум одновременных бронирований
BOOKING_TIMEOUT_SECONDS = 300        # Время жизни брони
SEATS_PER_ROW = 20
ROWS_PER_HALL = 12

class Seat:
    def __init__(self, row: int, number: int):
        self.row = row
        self.number = number
        self.booked = False
        self.booked_by = None
        self.booked_until = None
    
    @property
    def is_available(self) -> bool:
        if not self.booked:
            return True
        if self.booked_until and datetime.now() > self.booked_until:
            return True 
        return False
    
    def __str__(self):
        return f"Ряд {self.row + 1:2d} | Место {self.number + 1:2d}"

class Showtime:
    def __init__(self, movie: str, time_str: str):
        self.movie = movie
        self.time_str = time_str
        self.total_seats = ROWS_PER_HALL * SEATS_PER_ROW
        self.seats = [
            Seat(row, col)
            for row in range(ROWS_PER_HALL)
            for col in range(SEATS_PER_ROW)
        ]
        self.available_count = self.total_seats
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)

    def get_available_count(self) -> int:
        with self._lock:
            self._cleanup_expired_bookings()
            return self.available_count

    def _cleanup_expired_bookings(self):
        """Освобождает истёкшие брони"""
        now = datetime.now()
        released = 0
        for seat in self.seats:
            if seat.booked and seat.booked_until and now > seat.booked_until:
                seat.booked = False
                seat.booked_by = None
                seat.booked_until = None
                released += 1
        if released > 0:
            self.available_count += released
            print(f"[{self.movie} {self.time_str}] Автоматически освобождено {released} мест")

    def try_book(self, count: int, user_id: str) -> Tuple[bool, List[Seat]]:
        """Атомарное бронирование с проверкой доступности"""
        with self._cond:
            self._cleanup_expired_bookings()
            
            # Собираем все доступные места атомарно
            free_seats = [s for s in self.seats if s.is_available]
            
            if len(free_seats) < count:
                return False, []
            
            booked_seats = free_seats[:count]
            booked_until = datetime.now() + timedelta(seconds=BOOKING_TIMEOUT_SECONDS)
            
            for seat in booked_seats:
                seat.booked = True
                seat.booked_by = user_id
                seat.booked_until = booked_until
            
            self.available_count -= count
            print(f"[{self.movie} {self.time_str}] {user_id} → +{count} мест (до {booked_until:%H:%M:%S})")
            self._cond.notify_all()
            return True, booked_seats

    def release_seats(self, user_id: str) -> int:
        """Освобождает все места пользователя"""
        with self._cond:
            released = 0
            for seat in self.seats:
                if seat.booked and seat.booked_by == user_id:
                    seat.booked = False
                    seat.booked_by = None
                    seat.booked_until = None
                    released += 1
            if released > 0:
                self.available_count += released
                print(f"[{self.movie} {self.time_str}] {user_id} отменил {released} мест")
                self._cond.notify_all()
            return released

class Cinema:
    def __init__(self):
        self.showtimes: Dict[str, Showtime] = {}
        self.global_semaphore = threading.Semaphore(MAX_CONCURRENT_BOOKINGS)
        self.print_lock = threading.Lock()

    def add_showtime(self, movie: str, time_str: str):
        key = f"{movie} - {time_str}"
        if key not in self.showtimes:
            self.showtimes[key] = Showtime(movie, time_str)
            with self.print_lock:
                print(f"Добавлен сеанс: {key} ({self.showtimes[key].total_seats} мест)")

    def book_tickets(self, movie: str, time_str: str, user_id: str, count: int) -> bool:
        key = f"{movie} - {time_str}"
        show = self.showtimes.get(key)
        if not show:
            with self.print_lock:
                print(f"[Ошибка] Сеанс {key} не найден")
            return False

        with self.global_semaphore:
            with self.print_lock:
                print(f"[{user_id}] Запрос: {count} билет(ов) → {movie} {time_str}")
            
            success, booked_seats = show.try_book(count, user_id)
            
            if success:
                with self.print_lock:
                    seats_str = ", ".join(str(s) for s in booked_seats)
                    print(f"[{user_id}] Успешно забронировано: {seats_str}")
            else:
                with self.print_lock:
                    avail = show.get_available_count()
                    print(f"[{user_id}] Не удалось: доступно только {avail} мест")
            
            return success

def user_behavior(cinema: Cinema, user_id: str, barrier: threading.Barrier):
    """Поведение пользователя с обработкой исключений и барьером"""
    try:
        time.sleep(random.uniform(0.5, 4.0))
        
        movies = list(cinema.showtimes.keys())
        if not movies:
            barrier.wait()
            return
        
        show_key = random.choice(movies)
        count = random.randint(1, 6)
        
        success = cinema.book_tickets(
            movie=show_key.split(" - ")[0],
            time_str=show_key.split(" - ")[1],
            user_id=user_id,
            count=count
        )
        
        if success and random.random() < 0.25:
            time.sleep(random.uniform(10, 60))
            show = cinema.showtimes.get(show_key)
            if show:
                released = show.release_seats(user_id)
                if released > 0:
                    with cinema.print_lock:
                        print(f"[{user_id}] Отменил бронь")
        
        print(f"[{user_id}] Завершил работу")
        
    except Exception as e:
        with cinema.print_lock:
            print(f"[{user_id}] Ошибка: {e}")
    
    finally:
        barrier.wait() 
        
def main():
    print("Многопоточная система бронирования кинотеатра")
    cinema = Cinema()
    
    sessions = [
        ("Ститч: Часть вторая", "18:00"),
        ("Ститч: Часть вторая", "21:15"),
        ("F1", "19:40"),
        ("Барби", "17:10"),
        ("Барби", "20:30"),
        ("Головоломка", "16:50"),
    ]
    
    for movie, time_str in sessions:
        cinema.add_showtime(movie, time_str)
    
    # Барьер для синхронизации 40 потоков
    barrier = threading.Barrier(40)
    
    threads = []
    print(f"\nЗапуск 40 пользователей (семафор: {MAX_CONCURRENT_BOOKINGS})")
    print("-" * 70)
    
    for i in range(40):
        t = threading.Thread(
            target=user_behavior,
            args=(cinema, f"U{i+1:03d}", barrier),
            name=f"User-{i+1:03d}"
        )
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    print("\n" + "=" * 70)
    print("Финальное состояние сеансов")
    print("=" * 70)
    for key, show in sorted(cinema.showtimes.items()):
        avail = show.get_available_count()
        booked = show.total_seats - avail
        print(f"{key:40} | Свободно: {avail:3d} | Забронировано: {booked:3d}")
    print("=" * 70)
    print("Все потоки успешно завершились!")

if __name__ == "__main__":
    main()
