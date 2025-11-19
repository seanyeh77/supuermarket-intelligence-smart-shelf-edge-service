import logging
import threading
import time
from abc import ABC, abstractmethod
from typing import Optional, Type, Dict, Any, Callable, List
from dataclasses import dataclass, field

from logger import ApplicationLogger


class BaseSensor(ABC):
    """Abstract interface for all sensor types."""

    name: str = "generic-sensor"
    default_interval: float = 0.3

    def __init__(self):
        self._enabled = False  # Master switch status

    @property
    def is_enabled(self) -> bool:
        """Check if the sensor is logically enabled."""
        return self._enabled

    def enable(self) -> None:
        """Enable the sensor (allow it to function)."""
        self._enabled = True

    def disable(self) -> None:
        """Disable the sensor (shut down hardware, stop threads)."""
        self._enabled = False
        self.close()  # Force hardware close on disable

    @abstractmethod
    def read(self) -> Dict[str, Any]:
        """Return the latest sensor measurement."""
        pass

    def is_available(self) -> bool:
        """Check if the sensor hardware is available."""
        print("BaseSensor is_available called - should be overridden")
        return False

    def open(self) -> None:
        """Open hardware connection."""
        return None

    def close(self) -> None:
        """Close hardware connection."""
        return None

    def run_loop(
        self,
        update_callback: Callable[[Dict[str, Any]], None],
        stop_event: threading.Event,
        interval: Optional[float] = None,
    ) -> None:
        print(f"Running loop for sensor {self.name} with interval {interval}")
        if interval is None:
            interval = self.default_interval

        while not stop_event.is_set():
            if not self._enabled:
                stop_event.wait(timeout=1.0)
                continue

            try:
                # In streaming/background mode, we assume the sensor should be open
                sensor_data = self.read()
                update_callback(sensor_data)
            except Exception as e:
                logging.error(f"Error reading {self.name}: {e}")

            stop_event.wait(timeout=interval)


@dataclass
class SensorContext:
    """
    Context for each sensor, managing its state and threading.
    """

    instance: BaseSensor  # Sensor instance
    available: bool = False  # Is the sensor hardware available
    thread: Optional[threading.Thread] = None  # Background thread for sensor reading
    stop_event: threading.Event = field(
        default_factory=threading.Event
    )  # Event to stop the sensor thread
    latest_reading: Dict[str, Any] = field(default_factory=dict)  # Latest sensor data
    lock: threading.Lock = field(
        default_factory=threading.Lock
    )  # Lock for thread-safe access


class SensorController:
    """Handle multiple sensors of any type using a unified context."""

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self._sensors: Dict[str, Optional[SensorContext]] = {}
        self.logger = logger or logging.getLogger(__name__)

    def get_sensors_name(self) -> List[str]:
        return list(self._sensors.keys())

    def get_sensors_status(self) -> Dict[str, bool]:
        """Return a dict of sensor_id: availability."""
        return {
            sid: (ctx.available if ctx else False) for sid, ctx in self._sensors.items()
        }

    def add_sensor(
        self,
        sensor_id: str,
        sensor_cls: Type[BaseSensor],
        **sensor_kwargs,
    ) -> bool:
        sensor_name = getattr(sensor_cls, "name", sensor_cls.__name__)

        if sensor_id in self._sensors:
            self.logger.warning("Sensor id %s already registered", sensor_id)
            return False

        self.logger.info("Initializing %s (id=%s)...", sensor_name.upper(), sensor_id)

        try:
            sensor_instance = sensor_cls(**sensor_kwargs)
            sensor_instance.enable()

            # create context
            ctx = SensorContext(instance=sensor_instance)

            # Initial test read (if enabled by default)
            if sensor_instance.is_available():
                self.logger.info("Sensor %s initialized OK", sensor_id)
                ctx.available = True
            else:
                self.logger.warning("Sensor %s not available", sensor_id)
                ctx.available = False

            # Save Context
            self._sensors[sensor_id] = ctx
            return ctx.available

        except Exception as e:
            self.logger.warning(
                "%s (id=%s) init failed: %s", sensor_name.upper(), sensor_id, e
            )
            self._sensors[sensor_id] = None
            return False

    def get_sensor_instance(self, sensor_id: str) -> Optional[BaseSensor]:
        ctx: SensorContext | None = self._sensors.get(sensor_id)
        return ctx.instance if ctx else None

    def start_sensor_thread(
        self, sensor_id: str, interval: Optional[float] = None
    ) -> None:
        ctx = self._sensors.get(sensor_id)
        if not ctx or not ctx.available:
            return

        # Clean up existing if any
        self.stop_sensor_thread(sensor_id)

        # Reset stop event for new run
        ctx.stop_event.clear()

        def callback(data: Dict[str, Any]) -> None:
            self._handle_sensor_data(ctx, data)

        thread = threading.Thread(
            target=self._run_sensor_thread,
            args=(sensor_id, ctx, callback, interval),
            daemon=True,
        )
        ctx.thread = thread
        thread.start()
        self.logger.info("Sensor thread started for %s", sensor_id)

    def _handle_sensor_data(self, ctx: SensorContext, data: Dict[str, Any]) -> None:
        # Use the lock inside Context for finer granularity and better performance
        with ctx.lock:
            ctx.latest_reading = data

    def _run_sensor_thread(self, sensor_id: str, ctx: SensorContext, cb, interval):
        try:
            # Pass ctx.stop_event so the sensor loop knows when to stop
            ctx.instance.run_loop(cb, ctx.stop_event, interval)
        except Exception as e:
            self.logger.exception("Sensor thread for %s crashed: %s", sensor_id, e)
            ctx.available = False
        finally:
            self.logger.info("Sensor thread stopping (%s)", sensor_id)

    def stop_sensor_thread(self, sensor_id: str) -> None:
        ctx = self._sensors.get(sensor_id)
        if not ctx:
            return

        if ctx.thread and ctx.thread.is_alive():
            ctx.stop_event.set()
            ctx.thread.join(timeout=2.0)
            ctx.thread = None

    def stop_all(self) -> None:
        for sid in list(self._sensors.keys()):
            self.stop_sensor_thread(sid)

        # Close all sensors hardware
        for ctx in self._sensors.values():
            if ctx and ctx.instance:
                ctx.instance.close()

    def get_latest_reading(self, sensor_id: str) -> Dict[str, Any]:
        ctx = self._sensors.get(sensor_id)
        if not ctx:
            return {}

        with ctx.lock:
            # Return a copy to avoid external modification affecting internal state (Optional but recommended)
            return ctx.latest_reading.copy()

    def is_sensor_available(self, sensor_id: str) -> bool:
        ctx = self._sensors.get(sensor_id)
        return ctx.available if ctx else False
