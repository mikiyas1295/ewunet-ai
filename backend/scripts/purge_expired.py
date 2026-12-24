"""Delete uploads older than each user's retention setting.  Schedule daily: python -m scripts.purge_expired"""
from app.core import db as dbm
from app.services.retention import purge_expired

if __name__ == "__main__":
    dbm.init_engine()
    print("files purged:", purge_expired())
