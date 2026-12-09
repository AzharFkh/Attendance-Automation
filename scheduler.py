from __future__ import annotations

import logging
import signal
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from src.config import AppConfig
from src.data_loader import is_workday, load_attendance_for_date, today_in_timezone
from src.logging_setup import cleanup_old_logs, setup_logging
from src.presensi_bot import run_attendance

logger = logging.getLogger(__name__)


def scheduled_job() -> None:
    config = AppConfig.from_env()
    cleanup_old_logs(config.logs_dir, retention_days=config.log_retention_days)
    target_date = today_in_timezone(config.timezone)
    if not is_workday(target_date):
        logger.info("Hari libur akhir pekan (%s), job dilewati.", target_date.isoformat())
        return

    logger.info("Memulai jadwal presensi harian untuk %s...", target_date.isoformat())
    run_attendance(config, target_date=target_date)


def should_run_startup_catchup(now: datetime, schedule_hour: int, schedule_minute: int) -> bool:
    """Return True if today is a workday and current time has passed the scheduled run time."""
    if not is_workday(now.date()):
        return False
    return (now.hour, now.minute) >= (schedule_hour, schedule_minute)


def main() -> None:
    config = AppConfig.from_env()
    setup_logging(config.logs_dir, filename="presensi.log", retention_days=config.log_retention_days)

    tz = ZoneInfo(config.timezone)
    now_tz = datetime.now(tz)

    if should_run_startup_catchup(now_tz, config.schedule_hour, config.schedule_minute):
        if load_attendance_for_date(config.data_file, now_tz.date()) is not None:
            logger.info(
                "Container menyala melewati jadwal %02d:%02d (%s). Menjalankan catch-up presensi hari ini...",
                config.schedule_hour,
                config.schedule_minute,
                now_tz.strftime("%Y-%m-%d %H:%M"),
            )
            scheduled_job()

    scheduler = BlockingScheduler(timezone=tz)
    trigger = CronTrigger(
        day_of_week="mon-fri",
        hour=config.schedule_hour,
        minute=config.schedule_minute,
        timezone=tz,
    )
    scheduler.add_job(
        scheduled_job,
        trigger=trigger,
        id="maganghub_presensi",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=10800,
    )

    def _shutdown(signum, _frame) -> None:
        logger.info("Menerima sinyal %s, menghentikan scheduler...", signum)
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    logger.info(
        "Scheduler aktif: Senin-Jumat pukul %02d:%02d (%s). DRY_RUN=%s | Next run: %s",
        config.schedule_hour,
        config.schedule_minute,
        config.timezone,
        config.dry_run,
        trigger.get_next_fire_time(None, datetime.now(tz)),
    )
    scheduler.start()


if __name__ == "__main__":
    main()
