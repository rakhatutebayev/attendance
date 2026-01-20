# Integration Notes - Analysis of docs/ Folder

## Summary

Analyzed existing implementation in `docs/` folder and integrated proven solutions into the main system.

## Key Findings from docs/

### 1. Web Connector is More Stable

**Finding**: `zkteco_web_connector.py` uses HTTP (port 80) instead of ZK protocol (port 4370)

**Why**: 
- pyzk can hang/freeze
- "Unauthenticated" errors (Comm Key issues)
- Web interface is more reliable for SA40

**Integration**: 
- Created `backend/app/services/zkteco_web_connector.py`
- Used as primary method in `DeviceSyncService`
- pyzk kept as fallback

### 2. Differential Sync Pattern

**Finding**: `app.py` implements differential sync via `sync_state` table

**Algorithm**:
1. Store `last_timestamp` per device
2. Request logs from `last_timestamp[:10]` (date) to today
3. Filter: only insert `timestamp >= last_timestamp`
4. Update cursor to `max(timestamp)`

**Integration**:
- Added `DeviceSyncState` model
- Implemented in `DeviceSyncService.sync_device()`
- Prevents duplicates, enables efficient sync

### 3. Paginated User List

**Finding**: `/csl/download` is paginated (20 users per page)

**Critical Issue**: If only first page is fetched, some users/logs are missed

**Solution**: Iterate through all pages until no new UIDs appear

**Integration**: 
- `ZktecoWebConnector.list_uids()` iterates all pages
- `list_users_overview()` also paginated correctly

### 4. Background Sync Jobs

**Finding**: `app.py` uses `multiprocessing` for non-blocking sync

**Why**: 
- Device may respond slowly
- UI shouldn't freeze
- Timeout protection needed

**Integration**:
- FastAPI `BackgroundTasks` for non-blocking sync
- Job status tracking via `/sync/status/{job_id}`
- Timeout protection (45 seconds)

### 5. User Creation via Web Interface

**Finding**: Users created via `/csl/user?action=save&id=add`

**Fields**:
- `upin2`: PIN (ID Number)
- `uname`: Name
- Auto-generate PIN via `get_next_pin()`

**Integration**:
- `DeviceSyncService.create_user_on_device()`
- `DeviceSyncService.sync_employees_to_device()`
- API endpoint: `POST /api/v1/devices/users/{device_id}`

### 6. Name Backfilling

**Finding**: Names may be empty in raw logs, but available in HTML reports

**Solution**: Update names for existing records when available

**Integration**: 
- Name update logic in `sync_device()`
- Updates `raw_payload['name']` for existing transactions

## Architecture Decisions

### Primary: Web Connector
- More stable for SA40
- Better error handling
- Supports user management

### Fallback: pyzk
- Kept for compatibility
- Used if web connector fails
- May work better for other ZKTeco models

### Database: PostgreSQL
- Migrated from SQLite in docs/
- Better for production
- Supports timezone-aware timestamps

### Sync State: Separate Table
- `DeviceSyncState` model
- Tracks `last_timestamp` per device
- Enables differential sync

## Migration Path

### From docs/ SQLite to PostgreSQL

1. **Export sync_state**:
   ```python
   import sqlite3
   conn = sqlite3.connect('docs/attendance.db')
   c = conn.cursor()
   c.execute("SELECT device_id, last_timestamp FROM sync_state")
   states = c.fetchall()
   ```

2. **Import to PostgreSQL**:
   ```python
   from app.models.device import DeviceSyncState
   for device_id, last_ts in states:
       sync_state = DeviceSyncState(device_id=device_id, last_timestamp=last_ts)
       db.add(sync_state)
   db.commit()
   ```

3. **Migrate logs** (optional):
   - Map `pin` → `employee_code`
   - Recalculate `transaction_hash`
   - Import with proper timestamps

## Testing Checklist

- [ ] Web connector login works
- [ ] Paginated user list fetches all users
- [ ] Differential sync only adds new records
- [ ] Name backfilling works
- [ ] User creation on device works
- [ ] Auto PIN generation works
- [ ] Fallback to pyzk works if web fails
- [ ] Background sync doesn't block API
- [ ] Timeout protection works
- [ ] Sync state is updated correctly

## Known Issues & Solutions

### Issue: Device responds slowly
**Solution**: Background jobs + timeout protection

### Issue: Missing users in logs
**Solution**: Paginate user list correctly

### Issue: Duplicate records
**Solution**: Differential sync + transaction_hash

### Issue: Empty names
**Solution**: Backfill names from HTML reports

### Issue: Sync hangs
**Solution**: Timeout + background process

## Next Steps

1. Test with real SA40 device
2. Implement Celery for production background jobs
3. Add monitoring/alerting for sync failures
4. Implement PUSH mode (ADMS) if device supports
5. Add retry logic for failed syncs
6. Implement sync scheduling (periodic)
