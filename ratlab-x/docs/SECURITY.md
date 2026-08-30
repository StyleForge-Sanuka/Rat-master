# Security Notes

- Backend binds to `127.0.0.1` by default.
- Dashboard API calls require `X-Lab-Token` except `/api/health`.
- Commands are allow-listed.
- Device IDs are app-generated UUIDs, not hardware identifiers.
- The client manifest intentionally avoids camera, microphone, SMS, contacts, accessibility, and device-admin permissions.
