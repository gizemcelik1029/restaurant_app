from datetime import datetime, timedelta, timezone
from bson import ObjectId


def event(number, session, actor, action, **details):
    return {"_id": ObjectId(), "time": datetime.now(timezone.utc),
            "table": number, "session": session, "actor": actor,
            "action": action, **details}


def sync_activity(tables):
    # İşlemin kaydı masa ile birlikte yazılır. Kesinti sonrası aynı kimlikle devam eder.
    log = tables.database.activity
    for table in tables.find({"pending_activity.0": {"$exists": True}}, {"pending_activity": 1}):
        for entry in table["pending_activity"]:
            key = {"_id": entry["_id"]}
            log.update_one(key, {"$setOnInsert": entry}, upsert=True)
            tables.update_one({"_id": table["_id"]}, {"$pull": {"pending_activity": key}})


def for_day(tables, check_access, day):
    check_access(admin=True)
    sync_activity(tables)
    start = datetime.combine(day, datetime.min.time(), tzinfo=timezone(timedelta(hours=3)))
    query = {"time": {"$gte": start, "$lt": start + timedelta(days=1)}}
    return list(tables.database.activity.find(query).sort([("time", -1), ("_id", -1)]))
