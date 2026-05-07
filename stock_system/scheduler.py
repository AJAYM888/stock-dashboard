# ─────────────────────────────────────────────
#  scheduler.py
#  Runs the data pipeline every evening at 6:30 PM IST
#  after NSE market close (3:30 PM).
#  Run this as a long-running background process.
# ─────────────────────────────────────────────

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
from pipeline import run_daily_update
from config import SCHEDULE_HOUR, SCHEDULE_MINUTE

scheduler = BlockingScheduler(timezone="Asia/Kolkata")


@scheduler.scheduled_job(
    CronTrigger(
        hour=SCHEDULE_HOUR,
        minute=SCHEDULE_MINUTE,
        day_of_week="mon-fri",       # only on trading days
        timezone="Asia/Kolkata"
    )
)
def daily_job():
    print(f"\n[Scheduler] Triggered at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    run_daily_update()
    print(f"[Scheduler] Done at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    print(f"[Scheduler] Started — will run daily at {SCHEDULE_HOUR:02d}:{SCHEDULE_MINUTE:02d} IST (Mon–Fri)")
    print("[Scheduler] Press Ctrl+C to stop")
    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\n[Scheduler] Stopped")
