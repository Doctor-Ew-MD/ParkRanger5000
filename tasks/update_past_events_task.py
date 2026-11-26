#!/usr/bin/env python3
import sys
import traceback

sys.path.insert(0, "/home/ec2-user/discord-bots/ParkRanger5000")

from datetime import datetime, date, timedelta

from ParkRanger5000.tasks.tasks import Task
from ParkRanger5000.categories import EventCategory
from ParkRanger5000.channels import safe_fetch_channels
from ParkRanger5000.utils import PAST_EVENTS_CATEGORY_NAME, GUILD_ID, EVENTS_CATEGORY_NAME, STATIC_TOKEN, \
    EVENTS_CHANNEL_NAME, CHANNEL_SORT_DAYS_THRESHOLD_MAX, CHANNEL_SORT_DAYS_THRESHOLD_MIN

task = Task()

task_failed = False


async def update_past_events_task(guild):
    """
    Scan the Event Category for channels whose date has past, and move them
    into the Past Events category, then sort.

    We only move channels whose dates are within a window of 2-14 days ago.
    Since we don't evaluate the year (it's not typically provided in channel
    names) this prevents the previous behavior of moving January events in December.
    """
    all_channels = await safe_fetch_channels(guild)
    event_category = [c for c in all_channels if c.name == EVENTS_CATEGORY_NAME][0]
    event_channels = [c for c in all_channels if c.category_id == event_category.id]
    past_event_category = [c for c in all_channels if c.name == PAST_EVENTS_CATEGORY_NAME][0]

    today = date.today()

    for channel in event_channels:
        if channel.name == EVENTS_CHANNEL_NAME:
            continue
        channel_date = channel.name.split("-")[:3]
        month = channel_date[0][:3]  # avoid %b errors for June, July, Sept.

        # Use the latest date in a ranged event name (e.g. dec-5-7)
        date_index = 2 if channel_date[2].isdigit() and len(channel_date[2]) <= 2 else 1

        event_date = datetime.strptime(
            f"{month}-{channel_date[date_index]}-{today.year}", "%b-%d-%Y"
        ).date()

        if today - timedelta(days=CHANNEL_SORT_DAYS_THRESHOLD_MAX) <= event_date + timedelta(days=CHANNEL_SORT_DAYS_THRESHOLD_MIN) <= today:
            await channel.move(beginning=True, category=past_event_category)

    # Re-fetch updated Past Events category
    updated_channels = await safe_fetch_channels(guild)
    past_event_category_channels = [c for c in updated_channels if c.category_id == past_event_category.id]

    past_event_category_obj = EventCategory(guild, PAST_EVENTS_CATEGORY_NAME, past_event_category_channels)
    await past_event_category_obj.sort(reverse=True)


@task.client.event
async def on_ready():
    global task_failed
    try:
        guild = await task.client.fetch_guild(GUILD_ID)
        if guild is None:
            raise RuntimeError(f"Guild {GUILD_ID} not found — check GUILD_ID or bot membership")
        await update_past_events_task(guild)
        print("update_past_events_task completed successfully")
    except Exception as e:
        print(f"update_past_events_task failed: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        task_failed = True
    finally:
        await task.client.close()


if __name__ == '__main__':
    task.client.run(STATIC_TOKEN)
    if task_failed:
        sys.exit(1)