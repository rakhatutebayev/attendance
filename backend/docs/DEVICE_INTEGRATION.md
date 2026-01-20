# Device Integration Documentation

## ZKTeco BioPro SA40 Integration

Based on real-world experience from `docs/` folder, the system uses **Web Connector (HTTP)** as primary method, with pyzk as fallback.

## Why Web Connector?

### Issues with pyzk (ZK Protocol, port 4370):
- Frequent "Unauthenticated" errors (usually Comm Key related, not web password)
- Can hang/freeze on reading
- Slow responses
- May only work with UDP or without ping

### Advantages of Web Connector (HTTP, port 80):
- More stable for SA40 devices
- Built-in web server on device
- Reliable pagination support
- Better error handling
- Supports user creation via web interface

## Integration Flow

### 1. Login Process

```
GET http://DEVICE_IP/              → Get SessionID cookie
GET http://DEVICE_IP/csl/login     → Open login page
POST http://DEVICE_IP/csl/check    → Login (username, userpwd)
```

**Important**: SessionID cookie is required, otherwise requests redirect to login.

### 2. Get User List (Paginated)

**CRITICAL**: Must iterate through all pages to get complete list.

```
GET /csl/download?first=0&last=20
GET /csl/download?first=20&last=40
...
```

Stop when no new UIDs appear on page.

### 3. Fetch Attendance Logs

```
POST /csl/query?action=run
Body:
  sdate=YYYY-MM-DD
  edate=YYYY-MM-DD
  period=0
  uid=<list of UIDs>
```

Response: HTML table with columns:
- Date | ID Number | Name | Time | Status | Verification

### 4. Create User on Device

```
GET /csl/user?action=add           → Open form
POST /csl/user?action=save&id=add → Save user
Body:
  upin=NULL
  upin2=<PIN>
  uname=<Name>
  ucard=0
  upwd=
  uprivilege=0
  ugroup=1
```

Response contains `alert('Set Successfully!')` or `alert('Failed:...')`

## Differential Sync Algorithm

### Problem
Device doesn't support "give me events after timestamp X" directly.

### Solution
1. Store `last_timestamp` in `device_sync_states` table
2. Request logs from `last_timestamp[:10]` (date) to today
3. Filter locally: only insert records where `timestamp >= last_timestamp`
4. Update `last_timestamp` to `max(timestamp)` from device

### Benefits
- No duplicates
- Efficient (only processes new records)
- Handles same-timestamp events correctly
- Can backfill names for existing records

## Implementation

### Service: `DeviceSyncService`

**Primary Method**: `sync_device(device_id)`
1. Try Web Connector first
2. If fails, fallback to pyzk
3. Implement differential sync
4. Update sync state

**Employee Sync**: `sync_employees_to_device(device_id)`
1. Get active employees from database
2. Get existing users from device
3. Create missing users via web interface
4. Skip duplicates

### API Endpoints

- `POST /api/v1/devices/sync/{device_id}` - Start sync (non-blocking)
- `GET /api/v1/devices/sync/status/{job_id}` - Check sync status
- `POST /api/v1/devices/sync/employees/{device_id}` - Sync employees to device
- `POST /api/v1/devices/users/{device_id}` - Create user on device
- `GET /api/v1/devices/users/next-pin/{device_id}` - Get next available PIN

## Configuration

Device settings in database:
- `ip_address`: Device IP (e.g., 192.168.11.148)
- `port`: Device port (4370 for pyzk, 80 for web)
- `password`: Web interface password (default: 3868)
- `connection_mode`: PUSH / PULL

## Error Handling

- Web login failures → Try pyzk fallback
- Timeout protection (45 seconds default)
- Background jobs don't block API
- Full error logging with structlog

## Best Practices

1. **Always use Web Connector first** for SA40 devices
2. **Paginate user lists** - don't assume single page
3. **Store sync state** - enables differential sync
4. **Non-blocking sync** - use background tasks
5. **Update names** - backfill names for existing records
6. **Handle timeouts** - device may respond slowly

## Troubleshooting

### "Unauthenticated" Error
- Usually means Comm Key issue (not web password)
- Try Web Connector instead
- Check device web interface access

### Sync Hangs
- Implement timeout (45 seconds)
- Use background process
- Check device network connectivity

### Missing Users in Logs
- Ensure all pages of user list are fetched
- Check pagination logic
- Verify UIDs are passed to query

### Duplicate Records
- Check transaction_hash uniqueness
- Verify differential sync logic
- Ensure last_timestamp is updated correctly

## Migration from Old System

If migrating from SQLite-based system in `docs/`:

1. Export sync_state from old DB:
   ```sql
   SELECT device_id, last_timestamp FROM sync_state;
   ```

2. Import to new PostgreSQL:
   ```python
   from app.models.device import DeviceSyncState
   sync_state = DeviceSyncState(device_id=device_id, last_timestamp=last_ts)
   db.add(sync_state)
   ```

3. Migrate attendance logs (if needed):
   - Map old `pin` to `employee_code`
   - Recalculate `transaction_hash`
   - Import with proper timestamps
