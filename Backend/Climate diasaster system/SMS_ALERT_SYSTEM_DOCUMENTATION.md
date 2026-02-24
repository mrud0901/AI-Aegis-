# SMS Alert System - Complete Documentation

## Overview
The SMS Alert System enables administrators to send disaster alerts to all users via SMS using Twilio. Users can opt-in to receive SMS notifications and manage their alert preferences through the dashboard.

## Features Implemented

### 1. Admin SMS Broadcast System
- **Broadcast alerts to all users** who have SMS enabled
- **Test SMS functionality** to admin's phone before broadcasting
- **Real-time status monitoring** showing:
  - Total users
  - Users with SMS enabled
  - Twilio configuration status
- **Alert customization** with:
  - Alert type (General, Cyclone, Flood, Rainfall, Emergency)
  - Risk level (Low, Moderate, High, Critical)
  - City/Region
  - Custom message (160 char limit for SMS)
  - Live preview of formatted message
- **Alert history tracking** in the admin panel

### 2. User SMS Preferences
- Users can enable/disable SMS alerts in their dashboard
- Warning notification if SMS is enabled but no phone number provided
- Preferences saved per user with minimum risk level threshold

## Backend Implementation

### New API Endpoints

#### 1. `/admin/send-alert` (POST)
Send SMS alert to all users with SMS enabled.

**Authorization**: Admin only

**Request Body**:
```json
{
  "message": "Heavy rainfall expected in Mumbai. Stay alert!",
  "alert_type": "rainfall",
  "city": "Mumbai",
  "risk_level": "HIGH"
}
```

**Response**:
```json
{
  "status": "success",
  "message": "Alert broadcast initiated",
  "results": {
    "total_users": 150,
    "sent": 145,
    "failed": 5,
    "details": [...]
  }
}
```

#### 2. `/admin/send-test-alert` (POST)
Send a test SMS to admin's phone.

**Authorization**: Admin only

**Request Body**:
```json
{
  "message": "This is a test alert"
}
```

**Response**:
```json
{
  "status": "success",
  "message": "Test alert sent to +1234567890",
  "sid": "SM..."
}
```

#### 3. `/admin/alert-status` (GET)
Get SMS alert system status.

**Authorization**: Admin only

**Response**:
```json
{
  "status": "success",
  "alert_system": {
    "twilio_configured": true,
    "total_users": 200,
    "users_with_sms_enabled": 85,
    "twilio_number": "+1 734 540 2257"
  }
}
```

### Backend Functions Added

#### `send_sms_to_phone(phone_number, message_body)`
Sends SMS to a specific phone number.

**Parameters**:
- `phone_number`: Recipient's phone number (E.164 format)
- `message_body`: SMS message content

**Returns**:
```python
{
    "success": True/False,
    "sid": "SM...",  # Twilio message SID
    "phone": "+1234567890"
}
```

#### `broadcast_sms_to_all_users(message_body, alert_type)`
Broadcasts SMS to all users with SMS alerts enabled.

**Parameters**:
- `message_body`: Message to broadcast
- `alert_type`: Type of alert (optional)

**Returns**:
```python
{
    "total_users": 150,
    "sent": 145,
    "failed": 5,
    "details": [
        {
            "user_id": 1,
            "username": "john_doe",
            "phone": "+1234567890",
            "status": "sent",
            "sid": "SM..."
        },
        ...
    ]
}
```

### Database Functions Added

#### `get_all_users_with_sms_enabled()`
Retrieves all users who:
- Have `sms_alerts = 1` in `user_alert_preferences`
- Have a phone number
- Are active (`is_active = 1`)

**Returns**: List of user dictionaries with id, username, email, phone_number, etc.

## Frontend Implementation

### Admin Panel - New "SMS Alerts" Tab

#### Features:
1. **System Status Dashboard**
   - Displays total users
   - Shows count of SMS-enabled users
   - Twilio connection status with phone number

2. **Alert Composer**
   - Alert type dropdown
   - Risk level selection
   - Optional city/region field
   - Message textarea with character counter (160 limit)
   - Live preview of formatted message
   - Warning about irreversibility

3. **Action Buttons**
   - "Send Test to My Phone" - Tests SMS with admin's number
   - "Send to All Users" - Broadcasts to everyone (requires double confirmation)

4. **Alert History**
   - Shows last 10 alerts sent
   - Displays timestamp, message, city, risk level
   - Success/failure counts

#### JavaScript Functions:
- `loadAlertStatus()` - Loads system status on tab open
- `updateAlertPreview()` - Updates live preview as user types
- `sendTestAlert()` - Sends test SMS to admin
- `sendBroadcastAlert()` - Broadcasts alert with double confirmation
- `addAlertToHistory()` - Adds alert to history display

### User Dashboard - Enhanced Alert Preferences

#### Features:
1. **SMS Alerts Toggle**
   - Checkbox to enable/disable SMS notifications
   - Linked with phone number validation

2. **Phone Number Warning**
   - Yellow warning banner appears if:
     - SMS is enabled
     - But no phone number in profile
   - Reminds user to add phone number

3. **Preference Persistence**
   - All preferences saved to database
   - Automatically loads on dashboard open

#### JavaScript Functions:
- `checkPhoneNumber()` - Validates phone number for SMS
- `updatePreferences()` - Saves all alert preferences

## Usage Guide

### For Administrators

#### Sending a Broadcast Alert:

1. **Navigate to Admin Panel**
   - Log in with admin credentials
   - Click "SMS Alerts" tab

2. **Check System Status**
   - Verify Twilio is configured (green checkmark)
   - Note how many users will receive the alert

3. **Compose Alert**
   ```
   Alert Type: Cyclone Warning
   Risk Level: CRITICAL
   City: Mumbai
   Message: "Severe cyclone approaching Mumbai coast. 
            Evacuate low-lying areas immediately. 
            Wind speeds 150+ km/h expected."
   ```

4. **Preview & Test**
   - Review the formatted message in preview box
   - Click "Send Test to My Phone" to verify
   - Wait for test SMS to arrive

5. **Broadcast**
   - Click "Send to All Users"
   - Confirm twice (safety measure)
   - Wait for results (may take 1-2 minutes for large user base)

6. **Review Results**
   - Check success/failure counts
   - Alert appears in history section

#### Testing the System:

```bash
# Test with curl (from admin account)
curl -X POST http://127.0.0.1:5000/admin/send-test-alert \
  -H "Authorization: YOUR_SESSION_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "Test alert from API"}'
```

### For Users

#### Enabling SMS Alerts:

1. **Navigate to Dashboard**
   - Log in to your account
   - Go to "User Dashboard"

2. **Update Profile (if needed)**
   - Ensure phone number is added to profile
   - Use international format: +[country code][number]
   - Example: +919876543210 (India)

3. **Enable SMS Alerts**
   - Find "Alert Preferences" section
   - Check the "SMS Alerts 📱" checkbox
   - If warning appears, add phone number to profile

4. **Set Risk Level**
   - Choose minimum risk level for alerts:
     - Low (30%+): Get all alerts
     - Medium (50%+): Only moderate and high risk
     - High (70%+): Only critical situations

5. **Save & Test**
   - Preferences save automatically
   - Wait for next admin broadcast to test

## Configuration

### Twilio Setup
Current configuration in `app.py`:
```python
TWILIO_ACCOUNT_SID = "YOUR_TWILIO_ACCOUNT_SID"
TWILIO_AUTH_TOKEN = "YOUR_TWILIO_AUTH_TOKEN"
TWILIO_PHONE_NUMBER = "your_twilio_phone_number"  # e.g., +1 734 540 2257
```

### SMS Message Format
```
🚨 DISASTER ALERT - [City]
Risk Level: [LEVEL]
[Custom Message]
```

**Example**:
```
🚨 DISASTER ALERT - Chennai
Risk Level: HIGH
Heavy rainfall expected. 
Avoid flood-prone areas.
```

## Database Schema

### Tables Modified:

#### `user_alert_preferences`
```sql
CREATE TABLE user_alert_preferences (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    email_alerts BOOLEAN DEFAULT 1,
    sms_alerts BOOLEAN DEFAULT 0,      -- New: SMS toggle
    push_notifications BOOLEAN DEFAULT 1,
    min_risk_level REAL DEFAULT 0.5,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id)
);
```

#### `users`
```sql
-- phone_number field must be populated for SMS
CREATE TABLE users (
    ...
    phone_number TEXT,  -- E.164 format recommended
    ...
);
```

## Security Considerations

### Rate Limiting
- Consider adding rate limiting to prevent SMS spam
- Twilio has built-in rate limits (1 message/second default)

### Cost Management
- Each SMS costs money (varies by country)
- Monitor broadcast frequency
- Consider implementing approval workflow for large broadcasts

### Authentication
- All admin endpoints require admin role verification
- Session tokens validated on every request
- Double confirmation required for broadcasts

### Phone Number Validation
- Recommend storing phone numbers in E.164 format
- Example: +1234567890 (no spaces or special characters)
- Frontend should validate format before saving

## Error Handling

### Common Errors:

#### "Admin access required"
**Cause**: Non-admin user trying to access admin endpoints
**Solution**: Ensure user has `role='admin'` in database

#### "No users have SMS alerts enabled"
**Cause**: No users opted in to SMS alerts
**Solution**: Ask users to enable SMS in preferences

#### "Twilio authentication failed"
**Cause**: Invalid Twilio credentials
**Solution**: Verify `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN`

#### "Invalid phone number"
**Cause**: Phone number not in correct format
**Solution**: Use E.164 format (+[country code][number])

## Testing Checklist

- [ ] Admin can access SMS Alerts tab
- [ ] System status displays correctly
- [ ] Test alert sends to admin's phone
- [ ] Character counter works (160 limit)
- [ ] Preview updates in real-time
- [ ] Broadcast requires double confirmation
- [ ] Broadcast sends to all SMS-enabled users
- [ ] Alert history updates after broadcast
- [ ] User can toggle SMS alerts in dashboard
- [ ] Warning appears if no phone number
- [ ] Preferences save correctly
- [ ] Non-admin users cannot access admin endpoints

## Future Enhancements

### Suggested Features:
1. **Scheduled Alerts** - Queue alerts for future sending
2. **Location-Based Targeting** - Send alerts only to specific regions
3. **Alert Templates** - Pre-defined message templates
4. **Analytics Dashboard** - Track SMS delivery rates, costs
5. **Multi-Language Support** - Send alerts in user's preferred language
6. **Alert Priorities** - Queue system for high-priority alerts
7. **Batch Processing** - Send alerts in batches to avoid rate limits
8. **SMS Credits Dashboard** - Track Twilio balance and usage
9. **User Feedback** - Let users confirm receipt or report issues
10. **Integration with Weather APIs** - Auto-trigger alerts based on weather data

## Troubleshooting

### SMS Not Sending

1. **Check Twilio Console**
   - Log in to https://console.twilio.com
   - Check error logs under "Programmable Messaging"
   - Verify account balance

2. **Check Phone Number Format**
   ```python
   # Correct:
   +919876543210   # India
   +12025551234    # USA
   
   # Incorrect:
   9876543210      # Missing country code
   +91 98765 43210 # Has spaces
   ```

3. **Check User Database**
   ```sql
   SELECT COUNT(*) FROM users 
   WHERE phone_number IS NOT NULL 
   AND phone_number != '';
   ```

4. **Test Twilio Directly**
   ```python
   from twilio.rest import Client
   client = Client(ACCOUNT_SID, AUTH_TOKEN)
   message = client.messages.create(
       body="Test",
       from_=TWILIO_NUMBER,
       to="+1234567890"
   )
   print(message.sid)
   ```

### Performance Issues

**Problem**: Broadcast takes too long
**Solution**: Implement async processing with Celery or threading

**Problem**: Database queries slow
**Solution**: Add indexes on frequently queried columns:
```sql
CREATE INDEX idx_user_sms_alerts 
ON user_alert_preferences(sms_alerts, user_id);

CREATE INDEX idx_user_phone 
ON users(phone_number);
```

## Support

For issues or questions:
1. Check error logs in backend console
2. Review Twilio error codes: https://www.twilio.com/docs/api/errors
3. Verify database connection and schema
4. Test with curl or Postman before debugging frontend

## Date Implemented
November 13, 2025

## Implemented By
GitHub Copilot & Development Team
